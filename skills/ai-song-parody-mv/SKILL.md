---
name: ai-song-parody-mv
description: Produce an original-melody parody song cover (or original-lyrics voice-only cover) and matching photorealistic real-motion MV in a user's own voice without requiring them to sing. Use when the user asks to rewrite lyrics to an existing song while keeping its exact melody and accompaniment, sing Mandarin or Mandarin+English parody lyrics (including high-vibrato classical ballads) with their own voice timbre from a short speaking voice memo, fix slurred/off-key AI singing covers, balance vocal vs BGM loudness on a cover, or package a cover into a photorealistic Image-to-Video MV with high-contrast slanted calligraphy subtitles and a non-black Frame-0 cover. Triggers: 改词翻唱, 原调翻唱, 保留原曲调子换歌词, 用我的音色唱, SoulX-Singer, Seed-VC, 改词 MV, parody song cover, singing voice synthesis, vocal pocket mix.
---

# AI Original-Melody Parody Song & MV v2 (`SoulX-Singer` + `Seed-VC` + Real-Motion MV)

Produce a crystal-clear, studio-mixed cover that keeps an existing song's **exact melody and original accompaniment**, sings **rewritten Mandarin or bilingual Mandarin+English lyrics** (from crisp pop-rap to high-vibrato classical ballads) without old-word slurring, matches the **user's real voice timbre** from a 15–35s speaking memo, and optionally packages it into a photorealistic Image-to-Video MV with high-contrast slanted calligraphy subtitles and a non-black thumbnail.

## Why This Architecture (Avoid Dead Ends)

Do **not** waste time on these three failure modes (see [references/setup-and-pitfalls.md](references/setup-and-pitfalls.md) for full benchmark data):

1. **TTS + Original F0 into Seed-VC** — Fails badly: spoken syllable durations mismatch singing sustain, causing robotic/off-key phrasing.
2. **Text-to-Music APIs (e.g., AI song generators)** — Re-compose a brand-new melody; completely lose the original song's tune.
3. **Audio Latent Lyric Editing (e.g., ACE-Step Flow-Edit)** — Preserves melody (`~0.96`), but old lyrics remain baked into the latent, causing persistent consonant slurring especially on bilingual words.

**Winning two-stage parody audio architecture (zero old-lyric bleed + studio timbre):**

```text
Original Song ──▶ HTDemucs ──┬──▶ vocals.wav ──▶ RMVPE + Paraformer + ROSVOT (10ms MIDI score)
                             │                         │
                             │                         ▼ (1:1 syllable-to-note swap + voiced <SP> slur fix)
                             │                   SoulX-Singer SVS (score or melody+smooth-f0, pitch_shift=-12)
                             │                         │ (prepend preprocess leading-trim silence!)
                             │                         ▼
                             │                   Seed-VC 44.1kHz (target=user 20s voice memo, shift=0)
                             │                         │ (44.1kHz studio vocal, CAMPPlus ~0.78–0.82)
                             │                         ▼
                             └──▶ no_vocals.wav ─▶ Vocal-Pocket Mix (+8.0 dB vocal lead, -13.5 LUFS)
                                                       │
                                                       ▼
                                                 Final Song (.m4a) + Optional Real-Motion MV (.mp4, attached_pic)
```

### Fast Path: Original-Lyrics Voice-Only Cover (Skip `SoulX-Singer`)

If the user wants to **keep the original lyrics** and only convert the voice to their own timbre, skip Steps 3–4 completely:

```text
Original Song ──▶ HTDemucs ──▶ vocals.wav ──▶ Seed-VC 44.1kHz (--semi-tone-shift -12 or -5) ──▶ Vocal-Pocket Mix
```

**Pitch-shift strategy for high-tenor / female sources sung by a baritone (applies to both Fast Path and Parody):**
- **`-12st` (exact octave down — recommended default)**: Keeps `no_vocals.wav` **100% untouched** with zero pitch-shift artifacts and achieves the highest baritone speaker likeness (`CAMPPlus 0.74–0.78` on direct Seed-VC; `0.78–0.82` after SoulX-Singer).
- **Non-octave shift (e.g., `-5st` for brighter pop-ballad presence)**: You **must** pitch-shift `no_vocals.wav` by the exact same number of semitones using sample-accurate stereo `librosa.effects.pitch_shift(..., n_fft=4096)` (preserving exact sample count) so there is zero timing drift and perfect harmonic lock.

## Prerequisites & Environment

- Python 3.11 (Apple Silicon MPS/CPU or NVIDIA CUDA) + `ffmpeg` / `ffprobe`.
- Local installs of `HTDemucs`, `SoulX-Singer` (+ `SoulX-Singer-Preprocess`: `rmvpe`, `rosvot`, `paraformer`), and `Seed-VC` (44.1kHz F0 singing model).
- Exact dependency pins, ModelScope/Hugging Face download snippets, v2 benchmark tables, and macOS MPS patches live in [references/setup-and-pitfalls.md](references/setup-and-pitfalls.md). Read it before first-time setup.

## End-to-End 6-Step Workflow

### Step 1: Isolate Chorus & Separate Stems
1. Clip the target chorus (typically 30–48s) at 44.1kHz stereo (`chorus.wav`).
2. Run **HTDemucs** (`demucs --two-stems=vocals -n htdemucs`) to get:
   - `vocals.wav` — for automatic MIDI score extraction (or direct Seed-VC on the Fast Path).
   - `no_vocals.wav` — **keep untouched** when using `-12st` (or pitch-shift stereophonically with `librosa.effects.pitch_shift(..., n_fft=4096)` if using a non-octave shift like `-5st`).
3. Measure the original vocal's median F0 (`librosa.pyin` or `RMVPE`) and key.

### Step 2: Prepare Personal Voice Reference
1. Clean the user's 15–35s speaking voice memo: trim silences, resample to 48kHz mono, normalize to `-16 LUFS` (`user_ref_clean.wav`). Measure median speaking F0 (e.g., `~120–140 Hz` for male baritone).
2. Choose `pitch_shift`:
   - High-tenor or female original (`~350–420 Hz`, MIDI `65–69`) + male baritone target → **`-12`** (exact one-octave transposition; untouched `no_vocals.wav`, best speaker likeness).
   - If brighter pop-ballad register (`-5st`) is explicitly preferred, transpose both the vocal and `no_vocals.wav` by `-5st` (via stereo `librosa.effects.pitch_shift(..., n_fft=4096)`).
3. Optional singing prompt (recommended): run `Seed-VC` (`--semi-tone-shift -12`) once on 15s of original `vocals.wav` using `user_ref_clean.wav`. Feeding this 15s singing prompt into `SoulX-Singer` yields more natural breath and phrasing than a speaking-only prompt.

### Step 3: Extract Exact MIDI Score, Fix Melisma `<SP>` Bugs & Map Parody Lyrics 1:1
1. Run `SoulX-Singer`'s `preprocess.pipeline` on `vocals.wav` (and on the prompt wav) with `--vocal_sep False --midi_transcribe True --device cpu`.
2. **Audit `metadata.json` note-by-note (`text`, `duration`, `note_pitch`, `note_type`, `f0`) before substituting lyrics** — especially critical on high-vibrato / melisma ballads (e.g., Fei Yu-ching's 《一剪梅》):
   - **Fix ROSVOT voiced `<SP>` slur bug**: Check every `<SP>` token against extracted `f0` voicing (`voiced_ratio > 0.15`). ROSVOT frequently mislabels dramatic pitch leaps or long melisma slurs as `note_type=1 <SP>`, which silently drops half a phrase!
     - Convert **mid-syllable voiced `<SP>`** spans into **slur continuations (`note_type=3`)** of the preceding syllable (with median voiced MIDI pitch).
     - Split **long phrase-ending `<SP>` sustains** (e.g., a `3.3s <SP>` covering a sustained vibrato tail + breath gap) using vocal RMS energy into a **sustain slur (`note_type=3`)** followed by a **clean breath rest (`<SP>`, `midi=0`, `note_type=1`)**.
   - Clear any stray intro/outro tail noise into pure rests (`<SP>`, `midi=0`, `note_type=1`) and fix rare missed `midi=0` notes on real syllables by matching parallel phrases.
   - Match syllable counts strictly 1:1 to original notes, preserving slur continuations (`note_type=3`).
3. **Record the leading silence trim offset from `preprocess.pipeline`**: Inspect the `index` field in `metadata.json` (e.g., `vocal_760_47400` means **`0.760s`** was trimmed from the front!). You **must** prepend exact `0.760s` of silence to the `SoulX-Singer` output before Seed-VC / mixing so vocals stay millisecond-locked to `no_vocals.wav`.
4. **Bilingual Mandarin + English mapping**: `SoulX-Singer` mixes `zh_<pinyin><tone>` and `en_<ARPAbet>` seamlessly inside one song. Split multi-syllable English words across consecutive notes matching the melody:
   - Example: `Cursor` (2 notes) → `en_K-ER1` + `en_S-ER0`
   - Example: `Agent` (2 notes) → `en_EY1` + `en_JH-AH0-N-T`
   - Always validate every phoneme against `soulxsinger/utils/phoneme/phone_set.json` before inference (handled automatically by `scripts/sing_from_score.py`).

### Step 4: Synthesize Clean Singing Vocal (`SoulX-Singer`)
Run [scripts/sing_from_score.py](scripts/sing_from_score.py) inside the `SoulX-Singer` venv:

```bash
python scripts/sing_from_score.py \
  --soulx-root /path/to/SoulX-Singer \
  --prompt-meta /path/to/prompt_sing/metadata.json \
  --prompt-wav /path/to/prompt_sing/long_cut_wavs/<index>.wav \
  --target-meta /path/to/target_parody.json \
  --control melody --smooth-f0 \
  --pitch-shift -12 \
  --output /path/to/svs_out.wav
```

**Genre-based `--control` selection rule:**
- **Crisp bilingual / pop-rap diction → `--control score`**: Synthesizes cleanly from discrete MIDI notes (`note_pitch`, `note_type`, `duration`). Best when punchy consonant clarity and English loanwords dominate (`RMVPE corr ~0.92`, `CAMPPlus ~0.82` after Step 5).
- **Classical / high-vibrato / wide-glide ballads → `--control melody --smooth-f0`**: Interpolates across short unvoiced consonant dips inside active notes while preserving the original singer's vibrato and wide portamento glides. On 《一剪梅》, switching from `score` to `melody --smooth-f0` **halved median pitch error (`0.60 st → 0.30 st`)**, lifted opening-hook F0 correlation from **`0.118 → 0.680`** and climax correlation to **`0.983`**, and raised CAMPPlus to **`0.7824`** while keeping **42/42** clean diction.

> **Don't forget:** Prepend the exact leading trim offset recorded in Step 3 (e.g., `0.760s` of zeros at 24kHz) to `svs_out.wav` before running Seed-VC / mixing!

### Step 5: Upgrade to 44.1kHz & Lock Real Voice Timbre (`Seed-VC`)
`SoulX-Singer` outputs 24kHz with moderate zero-shot likeness (`~0.62`). Run **Seed-VC** at `--semi-tone-shift 0` (already in the user's octave!) targeting the user's **raw speaking memo** (`user_ref_clean.wav`):

```bash
python inference.py \
  --source /path/to/svs_aligned.wav \
  --target /path/to/user_ref_clean.wav \
  --output /path/to/vc_out \
  --diffusion-steps 50 \
  --length-adjust 1.0 \
  --inference-cfg-rate 0.85 \
  --f0-condition True \
  --auto-f0-adjust False \
  --semi-tone-shift 0 \
  --fp16 False
```

This boosts audio bandwidth to 44.1kHz (BigVGAN v2) and lifts speaker similarity from `~0.62` to **`~0.78–0.82`** without degrading articulation.

### Step 6: Vocal-Forward Studio Mix & Optional v2 Photorealistic Real-Motion MV
Use [scripts/mix_vocal_and_bgm.py](scripts/mix_vocal_and_bgm.py) to mix the 44.1kHz converted vocal back onto `no_vocals.wav`:

```bash
python scripts/mix_vocal_and_bgm.py \
  --vocal /path/to/vc_out/vc_svs_aligned_*.wav \
  --bgm /path/to/stems/htdemucs/chorus/no_vocals.wav \
  --out-m4a /path/to/final_song.m4a \
  --vocal-lufs -13.2 \
  --bgm-lufs -21.2 \
  --master-lufs -13.5 \
  --mute-before 0.70 \
  --fade-after 44.5
```

**Why these mix defaults matter:**
- A `+4.7 dB` vocal lead (`-14.5` vs `-19.2 LUFS`) gets buried by dense chorus strings on phone speakers.
- Carving a **`-2.2 dB` vocal pocket at `1.8 kHz` (`Q=0.9`)** on the accompaniment plus setting **`+8.0 dB` vocal lead** (`-13.2` vs `-21.2 LUFS`) makes every parody punchline cut through cleanly while keeping a warm, cohesive studio blend.

**Optional v2 Photorealistic Real-Motion MV Packaging (replaces static Ken Burns + synthetic snow):**
1. **Anti-"AI wallpaper" keyframe stills (native 16:9 via `Seedream 5.0 Pro` / `Nano Banana Pro`)**:
   - **Avoid** wide-shot buzzwords like dramatic swirling fantasy fog, glowing bokeh, or over-stylized "cinematic color grading" — they produce plastic AI-wallpaper frames.
   - **Use** eye-level candid DSLR documentary anchors: uneven snow footprints, dry winter reeds, wet dark bark, mossy stone steps, and flat overcast daylight.
2. **Real-motion Image-to-Video animation (`Seedance 2.5`, `generate_audio=false`)**:
   - Animate each approved still with restrained, physically grounded slow-drift motion prompts (gentle snow drift, subtle branch sway, slow dolly push).
   - Join clips with **`0.9s` cross-dissolves** aligned to lyrical phrase breaths.
3. **Bright-snow subtitle legibility (no `libass` needed)**:
   - Render 2×-supersampled RGBA calligraphy PNGs (`Xingkai SC`) with a **dark ink stroke**, soft drop shadow, and a **smooth borderless bottom dark scrim (`0 → ~58%` alpha curve)** using [scripts/render_slanted_subtitles.py](scripts/render_slanted_subtitles.py):
     ```bash
     python scripts/render_slanted_subtitles.py \
       --lines-file lyrics.txt \
       --out-dir subs/ \
       --font /path/to/Xingkai.ttc \
       --stroke-width 3 \
       --stroke-color 12,18,28,215 \
       --scrim-out subs/bottom_scrim.png \
       --scrim-height 300 \
       --scrim-max-alpha 148
     ```
   - Composite `bottom_scrim.png` at `x=0:y=H-h` beneath the fading subtitle PNGs so white calligraphy pops effortlessly even over bright sunlit snow.
4. **Non-black Frame-0 cover & `attached_pic`**:
   - Start Frame 0 with a title cover image dissolving into Shot 1 **and** pass `--video-in` + `--cover-jpg` + `--out-mp4` to `mix_vocal_and_bgm.py` (which embeds `-disposition:v:1 attached_pic` **without** `-shortest` so the video is never truncated to 1 frame).

## Mandatory Objective QA Gates Before Delivering

Verify every deliverable quantitatively before presenting to the user:
1. **Lyric Intelligibility (Whisper ASR)**: Transcribe the post-Seed-VC dry vocal (`whisper --model small --language zh --fp16 False`). Confirm all lines—including English loanwords and melisma endings—are clearly recognizable with zero dropped phrases.
2. **Overall & Per-Phrase Melody Fidelity (RMVPE)**: Compare post-Seed-VC F0 against original `vocals.wav` shifted by `pitch_shift`:
   - **Overall**: correlation `>= 0.90` and median absolute pitch error `<= 0.50 st`.
   - **Per-phrase (6–7s windows)**: compute F0 correlation & median absolute error on every 6–7s window so a flat opening hook or broken melisma phrase cannot hide behind a strong overall average.
3. **Speaker Likeness (CAMPPlus)**: Cosine similarity vs `user_ref_clean.wav` should be `>= 0.75` (typical: `0.78–0.82`; `0.74–0.78` on `-12st` direct Seed-VC Fast Path).
4. **Broadcast Mix & Container Integrity**: Master `-13.5 ± 0.5 LUFS`, peak `< 0.90` (zero clipping); `ffprobe` confirms expected duration, 44.1kHz stereo AAC, and valid `attached_pic` stream; visually inspect `0.0s`, bright-snow subtitle contrast frames, and mid/end frames.
