#!/usr/bin/env python3
"""Studio vocal-forward mixer (with 1.8 kHz BGM vocal pocket) and optional lossless MP4 MV muxer."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

import librosa
import numpy as np
import pyloudnorm as pyln
import soundfile as sf


def find_ffmpeg() -> str:
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if not Path(ff).exists():
        raise FileNotFoundError("ffmpeg not found on PATH or /opt/homebrew/bin/ffmpeg")
    return ff


def load_stereo_44k(path: Path, sr: int = 44100) -> np.ndarray:
    data, orig_sr = sf.read(str(path), always_2d=True)
    if orig_sr != sr:
        data = np.stack(
            [librosa.resample(data[:, c], orig_sr=orig_sr, target_sr=sr) for c in range(data.shape[1])],
            axis=1,
        )
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    return data.astype(np.float64)


def main() -> None:
    parser = argparse.ArgumentParser(description="Mix 44.1kHz converted vocal with original backing track and optionally mux into MV.")
    parser.add_argument("--vocal", required=True, help="Seed-VC converted dry vocal WAV (44.1kHz preferred)")
    parser.add_argument("--bgm", required=True, help="Original studio accompaniment WAV (e.g. HTDemucs no_vocals.wav)")
    parser.add_argument("--out-m4a", required=True, help="Output stereo AAC .m4a path")
    parser.add_argument("--out-wav", default=None, help="Optional mastered .wav path")
    parser.add_argument("--vocal-lufs", type=float, default=-13.2, help="Vocal stem target LUFS (default -13.2)")
    parser.add_argument("--bgm-lufs", type=float, default=-21.2, help="Accompaniment target LUFS (default -21.2, +8.0 dB vocal lead)")
    parser.add_argument("--master-lufs", type=float, default=-13.5, help="Master mix target LUFS (default -13.5)")
    parser.add_argument("--bgm-pocket-db", type=float, default=-2.2, help="Accompaniment 1.8 kHz vocal-pocket EQ gain in dB (0 disables)")
    parser.add_argument("--mute-before", type=float, default=0.85, help="Mute vocal lead-in hum before this timestamp (seconds)")
    parser.add_argument("--fade-after", type=float, default=None, help="Optional timestamp (seconds) to fade vocal tail over 1.0s")
    parser.add_argument("--video-in", default=None, help="Optional pre-rendered MV video to remux losslessly (-c:v copy)")
    parser.add_argument("--cover-jpg", default=None, help="Optional 16:9 cover image embedded as MP4 attached_pic")
    parser.add_argument("--out-mp4", default=None, help="Output muxed MP4 path (requires --video-in)")
    args = parser.parse_args()

    ffmpeg = find_ffmpeg()
    sr = 44100

    with tempfile.TemporaryDirectory(prefix="parody_mix_") as tmp:
        tmp_dir = Path(tmp)

        bgm_path = Path(args.bgm).resolve()
        if args.bgm_pocket_db != 0.0:
            bgm_pocket = tmp_dir / "bgm_pocket.wav"
            subprocess.run(
                [
                    ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(bgm_path),
                    "-af", f"equalizer=f=1800:t=q:w=0.9:g={args.bgm_pocket_db}",
                    str(bgm_pocket),
                ],
                check=True,
            )
            acc = load_stereo_44k(bgm_pocket, sr)
        else:
            acc = load_stereo_44k(bgm_path, sr)

        voc = load_stereo_44k(Path(args.vocal).resolve(), sr)
        total_len = acc.shape[0]
        voc = voc[:total_len] if voc.shape[0] >= total_len else np.pad(voc, ((0, total_len - voc.shape[0]), (0, 0)))

        # Clean intro silence before singing starts
        if args.mute_before > 0:
            m_idx = min(total_len, int(args.mute_before * sr))
            fade_n = min(total_len - m_idx, int(0.15 * sr))
            voc[:m_idx] = 0.0
            if fade_n > 0:
                voc[m_idx : m_idx + fade_n] *= np.linspace(0.0, 1.0, fade_n)[:, None]

        # Optional clean outro fade
        if args.fade_after is not None:
            t0 = min(total_len, int(args.fade_after * sr))
            t1 = min(total_len, int((args.fade_after + 1.0) * sr))
            if t1 > t0:
                voc[t0:t1] *= np.linspace(1.0, 0.0, t1 - t0)[:, None]
                voc[t1:] = 0.0

        voc_raw = tmp_dir / "voc_raw.wav"
        voc_pol = tmp_dir / "voc_pol.wav"
        sf.write(str(voc_raw), voc, sr)

        # Studio vocal chain: HPF + mud cut + 3.2kHz presence + air shelf + gentle comp + subtle ballad reverb
        subprocess.run(
            [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(voc_raw),
                "-af", (
                    "highpass=f=85,"
                    "equalizer=f=260:t=q:w=1.2:g=-1.5,"
                    "equalizer=f=3200:t=q:w=1.1:g=2.5,"
                    "equalizer=f=8000:t=q:w=1.0:g=1.5,"
                    "acompressor=threshold=-18dB:ratio=2.8:attack=10:release=120,"
                    "aecho=0.86:0.76:42|72:0.15|0.08"
                ),
                str(voc_pol),
            ],
            check=True,
        )

        voc_p = load_stereo_44k(voc_pol, sr)
        voc_p = voc_p[:total_len] if voc_p.shape[0] >= total_len else np.pad(voc_p, ((0, total_len - voc_p.shape[0]), (0, 0)))

        meter = pyln.Meter(sr)
        acc_g = pyln.normalize.loudness(acc, meter.integrated_loudness(acc), args.bgm_lufs)
        voc_g = pyln.normalize.loudness(voc_p, meter.integrated_loudness(voc_p), args.vocal_lufs)

        mix = acc_g + voc_g
        peak = float(np.max(np.abs(mix)))
        if peak > 0.89:
            mix *= 0.89 / peak
        mix = pyln.normalize.loudness(mix, meter.integrated_loudness(mix), args.master_lufs)
        mix = np.clip(mix, -0.95, 0.95)

        final_lufs = float(meter.integrated_loudness(mix))
        final_peak = float(np.max(np.abs(mix)))
        print(
            f"Master mix: dur={total_len/sr:.3f}s, vocal={args.vocal_lufs:.1f} LUFS, "
            f"bgm={args.bgm_lufs:.1f} LUFS (lead={args.vocal_lufs - args.bgm_lufs:+.1f} dB), "
            f"master={final_lufs:.2f} LUFS, peak={final_peak:.4f}"
        )

        mix_wav = Path(args.out_wav).resolve() if args.out_wav else tmp_dir / "master_mix.wav"
        mix_wav.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(mix_wav), mix, sr)

        out_m4a = Path(args.out_m4a).resolve()
        out_m4a.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(mix_wav),
                "-c:a", "aac", "-b:a", "256k", "-ar", "44100", "-ac", "2",
                str(out_m4a),
            ],
            check=True,
        )
        print(f"Wrote audio: {out_m4a}")

        if args.video_in and args.out_mp4:
            out_mp4 = Path(args.out_mp4).resolve()
            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            # Never pass -shortest when embedding an attached_pic still image stream!
            cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(Path(args.video_in).resolve()), "-i", str(mix_wav)]
            if args.cover_jpg:
                cover_1080 = tmp_dir / "cover_1080.jpg"
                subprocess.run(
                    [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(Path(args.cover_jpg).resolve()), "-vf", "scale=1920:1080", "-q:v", "2", str(cover_1080)],
                    check=True,
                )
                cmd += [
                    "-i", str(cover_1080),
                    "-map", "0:v:0", "-map", "1:a:0", "-map", "2:v:0",
                    "-c:v:0", "copy",
                    "-c:a:0", "aac", "-b:a", "256k", "-ar", "44100", "-ac", "2",
                    "-c:v:1", "mjpeg", "-disposition:v:1", "attached_pic",
                    "-movflags", "+faststart",
                    str(out_mp4),
                ]
            else:
                cmd += [
                    "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "256k", "-ar", "44100", "-ac", "2",
                    "-movflags", "+faststart",
                    str(out_mp4),
                ]
            subprocess.run(cmd, check=True)
            print(f"Wrote MV: {out_mp4}")


if __name__ == "__main__":
    main()
