#!/usr/bin/env python3
"""Run SoulX-Singer zero-shot SVS from a score JSON with phoneme validation and optional F0 smoothing."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
import torchaudio


def _patch_torchaudio_load() -> None:
    """Use soundfile directly so torchaudio.load works without torchcodec."""
    def _sf_load(path, *args, **kwargs):
        data, sr = sf.read(str(path), dtype="float32", always_2d=True)
        return torch.from_numpy(data.T.copy()), sr

    torchaudio.load = _sf_load


def validate_phonemes(phonemes: list[str], phoneset: set[str]) -> None:
    """Fail fast if any zh_ or en_ phoneme token is missing from phone_set.json."""
    for ph in phonemes:
        if ph in ("<SP>", "<AP>"):
            continue
        if ph.startswith("en_"):
            for sub in ph[3:].split("-"):
                token = f"en_{sub}"
                if token not in phoneset:
                    raise ValueError(f"Unknown English phoneme '{token}' in '{ph}'")
        elif ph not in phoneset:
            raise ValueError(f"Unknown phoneme '{ph}' (not in phone_set.json)")


def smooth_target_f0(meta: dict, sample_rate: int = 24000, hop_size: int = 480) -> dict:
    """Interpolate F0 over unvoiced old-consonant gaps inside active singing notes."""
    f0_raw = np.array([float(x) for x in meta["f0"].split()], dtype=np.float64)
    durs = [float(x) for x in meta["duration"].split()]
    texts = meta["text"].split()
    pitches = [int(x) for x in meta["note_pitch"].split()]

    fps = sample_rate / hop_size
    f0_clean = np.zeros_like(f0_raw)
    t = 0.0
    for txt, dur, midi in zip(texts, durs, pitches):
        i0 = int(round(t * fps))
        i1 = min(len(f0_raw), int(round((t + dur) * fps)))
        t += dur
        if txt in ("<SP>", "<AP>") or midi <= 0 or i1 <= i0:
            continue
        seg = f0_raw[i0:i1].copy()
        valid = seg > 50.0
        if valid.sum() >= 2:
            idx = np.arange(len(seg))
            seg = np.interp(idx, idx[valid], seg[valid])
        else:
            seg[:] = 440.0 * (2.0 ** ((midi - 69) / 12.0))
        f0_clean[i0:i1] = seg

    out = dict(meta)
    out["f0"] = " ".join(f"{x:.1f}" for x in f0_clean)
    return out


def pick_device(requested: str) -> str:
    if requested != "auto":
        return requested
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize singing vocal from MIDI score JSON using SoulX-Singer.")
    parser.add_argument("--soulx-root", required=True, help="Path to cloned SoulX-Singer repository")
    parser.add_argument("--model-path", default="pretrained_models/SoulX-Singer/model.pt", help="Model checkpoint path (relative to --soulx-root or absolute)")
    parser.add_argument("--config", default="soulxsinger/config/soulxsinger.yaml", help="Config YAML path")
    parser.add_argument("--phoneset", default="soulxsinger/utils/phoneme/phone_set.json", help="phone_set.json path")
    parser.add_argument("--prompt-meta", required=True, help="Prompt metadata JSON (from preprocess.pipeline)")
    parser.add_argument("--prompt-wav", required=True, help="Prompt cropped WAV matching --prompt-meta segment")
    parser.add_argument("--target-meta", required=True, help="Target parody score metadata JSON")
    parser.add_argument("--control", choices=("score", "melody"), default="score", help="'score' for sharpest diction, 'melody' for F0 vibrato")
    parser.add_argument("--smooth-f0", action="store_true", help="Interpolate old-consonant F0 dips when --control melody")
    parser.add_argument("--pitch-shift", type=int, default=-12, help="Semitone transposition (e.g. -12 for female->male octave)")
    parser.add_argument("--auto-shift", action="store_true", help="Enable SoulX-Singer auto_shift (disable to lock exact octave)")
    parser.add_argument("--device", default="auto", choices=("auto", "cuda", "mps", "cpu"))
    parser.add_argument("--output", required=True, help="Output 24kHz dry vocal WAV path")
    args = parser.parse_args()

    _patch_torchaudio_load()

    soulx_root = Path(args.soulx_root).resolve()
    sys.path.insert(0, str(soulx_root))
    os.chdir(str(soulx_root))

    from soulxsinger.models.soulxsinger import SoulXSinger
    from soulxsinger.utils.data_processor import DataProcessor
    from soulxsinger.utils.file_utils import load_config

    phoneset_path = Path(args.phoneset)
    if not phoneset_path.is_absolute():
        phoneset_path = soulx_root / phoneset_path
    phoneset = set(json.loads(phoneset_path.read_text(encoding="utf-8")))

    prompt_meta_list = json.loads(Path(args.prompt_meta).read_text(encoding="utf-8"))
    target_meta_list = json.loads(Path(args.target_meta).read_text(encoding="utf-8"))
    prompt_meta = dict(prompt_meta_list[0])
    target_meta = dict(target_meta_list[0])

    validate_phonemes(target_meta["phoneme"].split(), phoneset)

    config = load_config(args.config)
    if args.control == "melody" and args.smooth_f0:
        target_meta = smooth_target_f0(target_meta, config.audio.sample_rate, config.audio.hop_size)

    device = pick_device(args.device)
    t0 = time.time()
    model = SoulXSinger(config).to(device)
    ckpt = torch.load(args.model_path, weights_only=False, map_location="cpu")
    model.load_state_dict(ckpt["state_dict"], strict=True)
    model.eval().to(device)
    print(f"Loaded SoulX-Singer on {device} in {time.time() - t0:.1f}s")

    dp = DataProcessor(
        hop_size=config.audio.hop_size,
        sample_rate=config.audio.sample_rate,
        phoneset_path=str(phoneset_path),
        device=device,
    )

    t1 = time.time()
    infer_prompt = dp.process(dict(prompt_meta), str(Path(args.prompt_wav).resolve()))
    infer_target = dp.process(dict(target_meta), None)
    with torch.no_grad():
        audio = model.infer(
            {"prompt": infer_prompt, "target": infer_target},
            auto_shift=args.auto_shift,
            pitch_shift=args.pitch_shift,
            n_steps=config.infer.n_steps,
            cfg=config.infer.cfg,
            control=args.control,
            use_fp16=(device == "cuda"),
        )
    wav_np = audio.squeeze().cpu().float().numpy()
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), wav_np, config.audio.sample_rate)
    dur = len(wav_np) / config.audio.sample_rate
    rms = float(np.sqrt(np.mean(wav_np ** 2)))
    print(f"Wrote {out_path} ({dur:.2f}s, {config.audio.sample_rate}Hz, rms={rms:.4f}) in {time.time() - t1:.1f}s")


if __name__ == "__main__":
    main()
