# Setup, Dependency Pins, Bilingual Phonemes & v2 Benchmark Pitfalls

## 1. Benchmark Comparisons (Real Production Measurements)

### A. Pop / Bilingual Parody Architecture Comparison (5 Iterations)

Tested on Apple Silicon (M5 Pro, 48GB unified memory) using a 36.30s Mandarin ballad chorus (G minor, original median `391.8 Hz / G4`) and a 20s cleaned male baritone speaking voice memo (`130 Hz / C3`):

| Iteration | Pipeline | Melody Fidelity (RMVPE / F0 corr) | Lyric Clarity (Whisper 12 lines) | Speaker Likeness (CAMPPlus) | Verdict |
|---|---|---|---|---|---|
| V1 (Discarded) | Parody TTS + Original F0 into Seed-VC | Off-key / unnatural | Robotic speech cadence | `0.8260` | **Do not use**: speech timing mismatches sung vowels. |
| V2 (Discarded) | Text-to-Music API + HTDemucs + Seed-VC | **0% original tune** | 12/12 clear | `0.7307` | **Wrong melody**: composes a brand-new song. |
| V3 (Intermediate) | ACE-Step 1.5 SFT Flow-Edit (`n_max=1.0, CFG=10`) + Seed-VC `-12st` | `0.9643` (`0.40 st`) | Slurred English & several Chinese syllables | `0.7775` | Old words remain in latent; `n_max=1.0` skips target denoising. |
| V4 (Intermediate) | Pure-ZH rewrite + ACE-Step SFT Flow-Edit (`n_max=0.75, CFG=15`) + Seed-VC `-12st` | `0.9356` (`0.52 st`) | Cleaner, still 2–3 slurred lines | `0.7927` | Ceiling of audio-latent lyric editing. |
| **V5 A (Smooth Melody)** | **ROSVOT MIDI + Smoothed F0 → SoulX-Singer (`melody`, `-12st`) → Seed-VC (`0st`)** | **`0.9761` (`0.22 st`)** | 12/12 clear (incl. Cursor/Agent) | `0.8104` | Best micro-vibrato & expressive phrasing. |
| **V5 B / B+ (Pop Winner)** | **ROSVOT MIDI → SoulX-Singer (`score`, `-12st`) → Seed-VC (`0st`) → `+8.0 dB` vocal-pocket mix** | **`0.9158` (`0.47 st`)** | **12/12 sharpest studio diction** | **`0.8185`** | **Best for crisp pop / bilingual diction.** |

### B. High-Vibrato Classical Ballad Benchmark (`score` vs `melody + --smooth-f0` on 《一剪梅》)

Tested on Fei Yu-ching's 《一剪梅》 (high-tenor classical ballad with wide melodic leaps, heavy vibrato, and multi-second phrase-ending melisma; 42 parody characters, `-12st` baritone target):

| Control Mode | Median Pitch Error (RMVPE) | Opening-Hook F0 Corr (0–7s window) | Climax F0 Corr | Lyric Clarity (Whisper) | Speaker Likeness (CAMPPlus) | Verdict |
|---|---|---|---|---|---|---|
| `--control score` | `0.60 st` | `0.118` (flat / flattened wide glide) | Good | 42/42 clear | Lower | Discrete MIDI steps flatten classical opening glides & vibrato. |
| **`--control melody --smooth-f0`** | **`0.30 st` (halved)** | **`0.680` (+0.562)** | **`0.983`** | **42/42 clean** | **`0.7824`** | **Clear winner for classical / high-vibrato / wide-glide ballads.** |

> **QA Lesson:** Always evaluate **per-phrase (6–7s window)** F0 correlation and median absolute error alongside the full-clip average—an unconvincing opening hook (`0.118`) can easily hide behind a strong climax average.

### C. Pitch-Shift Strategy for High-Tenor / Female Sources → Male Baritone (`0st` vs `-5st` vs `-12st`)

Tested on original-lyrics direct `Seed-VC` (`HTDemucs → Seed-VC 44.1kHz → Vocal-Pocket Mix`) and parody runs:

| Shift | Accompaniment (`no_vocals.wav`) Handling | Baritone CAMPPlus | Vocal & Harmonic Quality | Recommended Use |
|---|---|---|---|---|
| `0st` (original key) | Untouched | Low (`< 0.65`) | Forced falsetto / thin timbre; loses baritone identity | Avoid for baritone voices on high-tenor or female sources. |
| **`-5st`** (down a fourth) | **Must pitch-shift `no_vocals.wav` by exact `-5st`** using stereo `librosa.effects.pitch_shift(..., n_fft=4096)` | Moderate–High (`~0.68–0.73`) | Brighter pop-ballad register; minor phase softness on dense strings if shifted | Use only when user explicitly wants brighter pop-ballad energy rather than deep baritone. |
| **`-12st`** (exact octave) | **100% untouched** (zero pitch-shift artifacts) | **Highest (`0.74–0.78` direct Seed-VC; `0.78–0.82` post-SVS)** | Warm, natural baritone resonance; 100% harmonic lock with original studio stems | **Recommended default** for both Fast Path voice covers and parody covers. |

**Sample-accurate stereo BGM transposition snippet (for non-octave shifts like `-5st`):**
```python
import librosa
import numpy as np
import soundfile as sf

bgm, sr = sf.read("no_vocals.wav", always_2d=True)
shifted = np.stack(
    [librosa.effects.pitch_shift(bgm[:, ch], sr=sr, n_steps=-5, n_fft=4096) for ch in range(bgm.shape[1])],
    axis=1,
)
# Ensure exact sample count match to guarantee zero timing drift
shifted = shifted[: len(bgm)] if len(shifted) >= len(bgm) else np.pad(shifted, ((0, len(bgm) - len(shifted)), (0, 0)))
sf.write("no_vocals_-5st.wav", shifted, sr)
```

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

### High-Vibrato / Melisma Score & Alignment Pitfalls (v2)

1. **ROSVOT Voiced `<SP>` Slur Bug**:
   - On classical or heavily ornamented ballads (e.g., 《一剪梅》), ROSVOT frequently mislabels dramatic pitch leaps or extended vibrato tails as silence (`text="<SP>"`, `note_pitch=0`, `note_type=1`). Leaving these untouched causes `SoulX-Singer` to abruptly chop off sung vowels mid-phrase.
   - **Detection**: For every `<SP>` token in `metadata.json`, slice its frame range in `f0` (50 fps for 24kHz / hop 480) and compute `voiced_ratio = (seg > 50.0).mean()`. Any `<SP>` with `voiced_ratio > 0.15` is **actually sung audio**, not silence!
   - **Fix**:
     - **Mid-syllable voiced `<SP>`**: Replace `<SP>` with the preceding syllable's `text` and `phoneme`, set `note_type=3` (slur continuation), and set `note_pitch` to the rounded median voiced MIDI pitch of that span.
     - **Long phrase-ending voiced `<SP>` (e.g., `3.3s` covering a 2.1s sustained vibrato tail + 1.2s breath pause)**: Compute short-time RMS energy on `vocals.wav` over that span to find where the vocal decays into noise floor; split the single `<SP>` into two tokens — a sustain slur (`note_type=3`, median voiced MIDI) followed by a clean breath rest (`<SP>`, `midi=0`, `note_type=1`).

2. **`preprocess.pipeline` Leading Silence Trim Offset Alignment**:
   - `SoulX-Singer`'s `preprocess.pipeline` automatically trims leading silence before running transcription and encodes the crop timestamps in the `index` field: e.g., `vocal_760_47400` means **`760 ms` (`0.760s`)** was trimmed from the start of `vocals.wav` and audio ends at `47.400s`.
   - Because `SoulX-Singer` synthesizes starting from `t = 0.000s` of the cropped segment, mixing its raw output directly onto `no_vocals.wav` shifts the entire vocal **early by `0.760s`**!
   - **Fix**: Parse `start_ms` from `index` (`int(index.split("_")[-2]) / 1000.0`) and prepend exact `int(round(start_sec * sr))` zero samples to the synthesized 24kHz WAV **before** running `Seed-VC` and `mix_vocal_and_bgm.py`. Verify millisecond lock by cross-correlating the post-Seed-VC F0 envelope against original `vocals.wav`.

---

## 4. Video, Image-to-Video & Subtitle Pitfalls

- **Anti-"AI wallpaper" real-camera prompting (native 16:9 stills)**:
  - Avoid dramatic swirling fantasy fog, glowing bokeh orbs, hyper-saturated teal/orange LUTs, or generic "cinematic color grading" buzzwords on wide scenic shots — image models turn these into glossy, artificial AI wallpapers.
  - Anchor every keyframe (`Seedream 5.0 Pro` / `Nano Banana Pro`, native 16:9) in **eye-level candid DSLR documentary realism**: uneven snow footprints, dry winter reeds, wet dark tree bark, weathered mossy stone steps, and flat overcast daylight.
- **Real-motion Image-to-Video assembly (`Seedance 2.5`, `generate_audio=false`)**:
  - Replace static Ken Burns pan/zoom + synthetic particle snow overlays with real-motion Image-to-Video generated directly from your approved keyframes.
  - Keep motion prompts physically restrained (slow wind drift through dry reeds, subtle snowfall parallax, gentle camera drift) so the scene never warps or morphs; join adjacent clips with **`0.9s` cross-dissolves** timed to lyrical phrase breaths.
- **Bright-snow subtitle readability**:
  - Thin white calligraphy with only a subtle glow becomes illegible over sunlit white snow.
  - Use `scripts/render_slanted_subtitles.py` with a dark ink outline (`--stroke-width 3 --stroke-color 12,18,28,215`) + soft drop shadow + a smooth, borderless bottom dark gradient scrim (`--scrim-out bottom_scrim.png --scrim-height 300 --scrim-max-alpha 148`, yielding a `0 → ~58%` alpha curve with zero visible top edge). Composite the scrim at `x=0:y=H-h` beneath the subtitle overlay track.
- **Never use `-shortest` with `attached_pic`**: Mapping a single-frame cover image with `-disposition:v:1 attached_pic` alongside `-shortest` truncates the entire MP4 to 1 frame. Always omit `-shortest` when embedding an `attached_pic` stream.
- **Avoid black Frame 0**: Social apps often pick Frame 0 as the video thumbnail when `attached_pic` is ignored. Overlay a title cover at `t=0.00s` that fades out (`fade=t=out:st=0.65:d=0.70:alpha=1`) into Shot 1.
- **Missing `libass` in Homebrew FFmpeg**: Render 2×-supersampled RGBA PNGs with `scripts/render_slanted_subtitles.py` (e.g., macOS `Xingkai.ttc` index `2` for thin cursive calligraphy) and composite with FFmpeg `overlay` + `alpha=1` fades.
