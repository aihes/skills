# Setup, Dependency Pins, Bilingual Phonemes & Benchmark Pitfalls

## 1. Five-Iteration Benchmark Comparison (Real Measurements)

Tested on Apple Silicon (M5 Pro, 48GB unified memory) using a 36.30s Mandarin ballad chorus (G minor, original median `391.8 Hz / G4`) and a 20s cleaned male baritone speaking voice memo (`130 Hz / C3`):

| Iteration | Pipeline | Melody Fidelity (RMVPE / F0 corr) | Lyric Clarity (Whisper 12 lines) | Speaker Likeness (CAMPPlus) | Verdict |
|---|---|---|---|---|---|
| V1 (Discarded) | Parody TTS + Original F0 into Seed-VC | Off-key / unnatural | Robotic speech cadence | `0.8260` | **Do not use**: speech timing mismatches sung vowels. |
| V2 (Discarded) | Text-to-Music API + HTDemucs + Seed-VC | **0% original tune** | 12/12 clear | `0.7307` | **Wrong melody**: composes a brand-new song. |
| V3 (Intermediate) | ACE-Step 1.5 SFT Flow-Edit (`n_max=1.0, CFG=10`) + Seed-VC `-12st` | `0.9643` (`0.40 st`) | Slurred English & several Chinese syllables | `0.7775` | Old words remain in latent; `n_max=1.0` skips target denoising. |
| V4 (Intermediate) | Pure-ZH rewrite + ACE-Step SFT Flow-Edit (`n_max=0.75, CFG=15`) + Seed-VC `-12st` | `0.9356` (`0.52 st`) | Cleaner, still 2–3 slurred lines | `0.7927` | Ceiling of audio-latent lyric editing. |
| **V5 A (Smooth Melody)** | **ROSVOT MIDI + Smoothed F0 → SoulX-Singer (`melody`, `-12st`) → Seed-VC (`0st`)** | **`0.9761` (`0.22 st`)** | 12/12 clear (incl. Cursor/Agent) | `0.8104` | Best micro-vibrato & expressive phrasing. |
| **V5 B / B+ (Selected Winner)** | **ROSVOT MIDI → SoulX-Singer (`score`, `-12st`) → Seed-VC (`0st`) → `+8.0 dB` vocal-pocket mix** | **`0.9158` (`0.47 st`)** | **12/12 sharpest studio diction** | **`0.8185`** | **Best overall clarity + speaker likeness.** |

---

## 2. Minimal Environment Setup (macOS Apple Silicon & Linux CUDA)

Keep `SoulX-Singer` and `Seed-VC` in separate virtual environments (`uv venv --python 3.11`) to avoid `transformers` version conflicts.

### A. SoulX-Singer Environment
```bash
git clone --depth 1 https://github.com/Soul-AILab/SoulX-Singer.git
cd SoulX-Singer
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python \
  torch torchaudio accelerate beartype einops funasr g2p_en g2pM \
  huggingface_hub librosa loralib matplotlib mido ml_collections \
  nltk numba "numpy<2.0.0" omegaconf packaging praat-parselmouth \
  pretty_midi pyloudnorm pyworld rotary_embedding_torch scikit-learn \
  scipy six scikit-image soundfile ToJyutping tqdm \
  "transformers==4.41.2" "setuptools==81.0.0" webrtcvad modelscope
```

**Critical version pins & gotchas:**
- **`transformers==4.41.2`**: Newer `transformers` (`>=4.50`) change `LlamaAttention.forward()` to require `position_embeddings`, crashing `SoulX-Singer`.
- **`setuptools==81.0.0`**: `setuptools>=82` removed `pkg_resources`, which breaks `pyworld` import inside `NoteTranscriber` (silently setting `NoteTranscriber = None`).
- **No `sageattention` or `nemo_toolkit` needed** on macOS for Mandarin/bilingual score synthesis (`en_model` is lazy-loaded only when transcribing English audio).
- **NLTK data**: Download `cmudict`, `averaged_perceptron_tagger`, and `averaged_perceptron_tagger_eng`. If downloading behind a local HTTP proxy, set `NLTK_ALLOW_PROXIED_URLOPEN=1`.
- **Minimal weights download (~4.4 GB instead of 11.7 GB)**:
  - From `Soul-AILab/SoulX-Singer`: only `model.pt`, `config.yaml`, `configuration.json` (skip `model-svc.pt` if using `Seed-VC`).
  - From `Soul-AILab/SoulX-Singer-Preprocess`: only `rmvpe/*`, `rosvot/*`, `speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch/*` (skip `parakeet` 2.4 GB and `mel-band-roformer` 2.5 GB when using `HTDemucs` + `--vocal_sep False`).
  - Users in Mainland China can download via `modelscope.snapshot_download` (20–30 MB/s CDN) instead of Hugging Face.

### B. Seed-VC & HTDemucs Environment
```bash
git clone --depth 1 https://github.com/Plachtaa/seed-vc.git
uv venv --python 3.11 .venv-svc
uv pip install --python .venv-svc/bin/python \
  torch torchaudio demucs librosa soundfile pyloudnorm \
  transformers diffusers huggingface_hub hf_transfer munch pyyaml einops
```

**macOS Apple Silicon Seed-VC patches:**
- Cast `F0_ori` and `F0_alt` to `.float().to(device)` in `seed-vc/inference.py` to avoid MPS `float64` runtime errors.
- Replace `torchaudio.save` with `soundfile.write` if `torchcodec` is absent.
- When downloading from Hugging Face behind a proxy, set `HF_HUB_DISABLE_XET=1 HF_HUB_ENABLE_HF_TRANSFER=1`. Once cached locally, run with `HF_HUB_OFFLINE=1`.

---

## 3. Bilingual Score Mapping Cheat Sheet (`SoulX-Singer`)

`SoulX-Singer` accepts space-separated parallel arrays in `target_parody.json`:
- `duration`: note durations in seconds (`0.22 0.24 ...`), summing to the exact clip length.
- `text`: display tokens (`<SP>`, single Hanzi, or English syllable chunks).
- `phoneme`: `<SP>`, `zh_<pinyin><1-5>`, or `en_<PH1-PH2-...>` (ARPAbet phonemes joined by `-`, validated against `soulxsinger/utils/phoneme/phone_set.json`).
- `note_pitch`: integer MIDI pitch (`0` for `<SP>`).
- `note_type`: `1` = rest (`<SP>`), `2` = note onset, `3` = slur continuation (repeat the same syllable/phoneme on the next pitch).

**Example bilingual line mapping (7 original notes → 7 parody syllables):**
```json
{
  "text":       "去 年 Cur sor 刚 上 线",
  "phoneme":    "zh_qu4 zh_nian2 en_K-ER1 en_S-ER0 zh_gang1 zh_shang4 zh_xian4",
  "duration":   "0.28 0.22 0.26 0.20 0.26 0.22 0.48",
  "note_pitch": "61 60 58 60 58 60 55",
  "note_type":  "2 2 2 2 2 2 2"
}
```

**Important prompt alignment rule:** Always pass `prompt_*/long_cut_wavs/<index>.wav` (NOT the uncropped source file) as `--prompt-wav`, so the audio start matches `metadata.json`'s `[start_ms, end_ms]` slice.

---

## 4. Video & Subtitle Pitfalls

- **Never use `-shortest` with `attached_pic`**: Mapping a single-frame cover image with `-disposition:v:1 attached_pic` alongside `-shortest` truncates the entire MP4 to 1 frame. Always omit `-shortest` when embedding an `attached_pic` stream.
- **Avoid black Frame 0**: Social apps often pick Frame 0 as the video thumbnail when `attached_pic` is ignored. Overlay a 720p title cover at `t=0.00s` that fades out (`fade=t=out:st=0.65:d=0.70:alpha=1`) into Shot 1.
- **Missing `libass` in Homebrew FFmpeg**: Render 2×-supersampled RGBA PNGs with `scripts/render_slanted_subtitles.py` (e.g., macOS `Xingkai.ttc` index `2` for thin cursive calligraphy) and composite with FFmpeg `overlay` + `alpha=1` fades.
