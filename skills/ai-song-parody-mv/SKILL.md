---
name: ai-song-parody-mv
description: Produce an original-melody parody song cover and matching MV in a user's own voice without requiring them to sing. Use when the user asks to rewrite lyrics to an existing song while keeping its exact melody and accompaniment, sing Mandarin or Mandarin+English parody lyrics with their own voice timbre (from a short speaking voice memo), fix slurred/off-key AI singing covers, balance vocal vs BGM loudness on a cover, or package a parody cover into a snow/scenery MV with slanted calligraphy subtitles and a non-black Frame-0 cover. Triggers: 改词翻唱, 原调翻唱, 保留原曲调子换歌词, 用我的音色唱, SoulX-Singer, Seed-VC, 改词 MV, parody song cover, singing voice synthesis, vocal pocket mix.
---

# AI Original-Melody Parody Song & MV (`SoulX-Singer` + `Seed-VC` + `FFmpeg`)

Produce a crystal-clear, studio-mixed parody cover that keeps an existing song's **exact melody and original accompaniment**, sings **rewritten Mandarin or bilingual Mandarin+English lyrics** without old-word slurring, matches the **user's real voice timbre** from a 15–35s speaking memo, and optionally packages it into a polished MV with slanted calligraphy subtitles and a non-black thumbnail.

## Why This Architecture (Avoid Dead Ends)

Do **not** waste time on these three failure modes (see [references/setup-and-pitfalls.md](references/setup-and-pitfalls.md) for full benchmark data):

1. **TTS + Original F0 into Seed-VC** — Fails badly: spoken syllable durations mismatch singing sustain, causing robotic/off-key phrasing.
2. **Text-to-Music APIs (e.g., AI song generators)** — Re-compose a brand-new melody; completely lose the original song's tune.
3. **Audio Latent Lyric Editing (e.g., ACE-Step Flow-Edit)** — Preserves melody (`~0.96`), but old lyrics remain baked into the latent, causing persistent consonant slurring especially on bilingual words.

**Winning two-stage audio architecture (zero old-lyric bleed + studio timbre):**

```text
Original Song ──▶ HTDemucs ──┬──▶ vocals.wav ──▶ RMVPE + Paraformer + ROSVOT (10ms MIDI score)
                             │                         │
                             │                         ▼ (1:1 syllable-to-note lyric swap: zh_ + en_)
                             │                   SoulX-Singer SVS (control=score, pitch_shift=-12)
                             │                         │ (24kHz dry vocal, 12/12 crisp diction)
                             │                         ▼
                             │                   Seed-VC 44.1kHz (target=user 20s voice memo, shift=0)
                             │                         │ (44.1kHz studio vocal, CAMPPlus ~0.82)
                             │                         ▼
                             └──▶ no_vocals.wav ─▶ Vocal-Pocket Mix (+8.0 dB vocal lead, -13.5 LUFS)
                                                       │
                                                       ▼
                                                 Final Song (.m4a) + Optional MV (.mp4, attached_pic)
```

## Prerequisites & Environment

- Python 3.11 (Apple Silicon MPS/CPU or NVIDIA CUDA) + `ffmpeg` / `ffprobe`.
- Local installs of `HTDemucs`, `SoulX-Singer` (+ `SoulX-Singer-Preprocess`: `rmvpe`, `rosvot`, `paraformer`), and `Seed-VC` (44.1kHz F0 singing model).
- Exact dependency pins, ModelScope/Hugging Face download snippets, and macOS MPS patches live in [references/setup-and-pitfalls.md](references/setup-and-pitfalls.md). Read it before first-time setup.

## End-to-End 6-Step Workflow

### Step 1: Isolate Chorus & Separate Stems
1. Clip the target chorus (typically 30–45s) at 44.1kHz stereo (`chorus.wav`).
2. Run **HTDemucs** (`demucs --two-stems=vocals -n htdemucs`) to get:
   - `vocals.wav` — for automatic MIDI score extraction.
   - `no_vocals.wav` — **keep untouched** as the final studio backing track.
3. Measure the original vocal's median F0 (`librosa.pyin` or `RMVPE`) and key.

### Step 2: Prepare Personal Voice Reference
1. Clean the user's 15–35s speaking voice memo: trim silences, resample to 48kHz mono, normalize to `-16 LUFS` (`user_ref_clean.wav`). Measure median speaking F0 (e.g., `~120–140 Hz` for male baritone).
2. Determine octave shift: if original is female/high (`~350–420 Hz`, MIDI `65–69`) and user is male baritone, set **`pitch_shift = -12`** (exact one-octave transposition preserves 100% harmonic compatibility with `no_vocals.wav`).
3. Optional singing prompt (recommended): run `Seed-VC` (`--semi-tone-shift -12`) once on 15s of original `vocals.wav` using `user_ref_clean.wav`. Feeding this 15s singing prompt into `SoulX-Singer` yields more natural breath and phrasing than a speaking-only prompt.

### Step 3: Extract Exact MIDI Score & Map Parody Lyrics 1:1
1. Run `SoulX-Singer`'s `preprocess.pipeline` on `vocals.wav` (and on the prompt wav) with `--vocal_sep False --midi_transcribe True --device cpu`.
2. Inspect the extracted `metadata.json` note-by-note (`text`, `duration`, `note_pitch`, `note_type`, `f0`) and fix common transcriber quirks before substituting lyrics:
   - Clear any stray intro/outro tail words into pure rests (`<SP>`, `midi=0`, `note_type=1`).
   - Fix rare missed `midi=0` notes on real syllables by matching parallel phrases.
   - Match syllable counts strictly 1:1 to original notes, preserving slur continuations (`note_type=3`).
3. **Bilingual Mandarin + English mapping**: `SoulX-Singer` mixes `zh_<pinyin><tone>` and `en_<ARPAbet>` seamlessly inside one song. Split multi-syllable English words across consecutive notes matching the melody:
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
  --control score \
  --pitch-shift -12 \
  --output /path/to/svs_score.wav
```

**Choosing `--control`:**
- **`score` (Recommended default — sharpest diction)**: Synthesizes cleanly from MIDI notes (`note_pitch`, `note_type`, `duration`). Achieves 12/12 crystal-clear bilingual articulation with zero old-consonant dips (`RMVPE corr ~0.92`, `CAMPPlus ~0.82` after Step 5).
- **`melody` + `--smooth-f0` (Optional A/B — maximum original vibrato)**: Interpolates across short unvoiced consonant dips inside active notes before passing `f0`, preserving micro-vibrato (`RMVPE corr ~0.98`, median error `0.22 st`) with slightly softer consonant edges.

### Step 5: Upgrade to 44.1kHz & Lock Real Voice Timbre (`Seed-VC`)
`SoulX-Singer` outputs 24kHz with moderate zero-shot likeness (`~0.62`). Run **Seed-VC** at `--semi-tone-shift 0` (already in the user's octave!) targeting the user's **raw speaking memo** (`user_ref_clean.wav`):

```bash
python inference.py \
  --source /path/to/svs_score.wav \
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

This boosts audio bandwidth to 44.1kHz (BigVGAN v2) and lifts speaker similarity from `~0.62` to **`~0.81–0.82`** without degrading articulation.

### Step 6: Vocal-Forward Studio Mix & Optional MV Assembly
Use [scripts/mix_vocal_and_bgm.py](scripts/mix_vocal_and_bgm.py) to mix the 44.1kHz converted vocal back onto the original `no_vocals.wav`:

```bash
python scripts/mix_vocal_and_bgm.py \
  --vocal /path/to/vc_out/vc_svs_score_*.wav \
  --bgm /path/to/stems/htdemucs/chorus/no_vocals.wav \
  --out-m4a /path/to/final_song.m4a \
  --vocal-lufs -13.2 \
  --bgm-lufs -21.2 \
  --master-lufs -13.5 \
  --mute-before 0.85 \
  --fade-after 33.2
```

**Why these mix defaults matter:**
- A `+4.7 dB` vocal lead (`-14.5` vs `-19.2 LUFS`) gets buried by dense pop chorus strings on phone speakers.
- Carving a **`-2.2 dB` vocal pocket at `1.8 kHz` (`Q=0.9`)** on the accompaniment plus setting **`+8.0 dB` vocal lead** (`-13.2` vs `-21.2 LUFS`) makes every parody punchline cut through cleanly while keeping a warm, cohesive studio blend.

**Optional MV Packaging:**
- For slanted cursive subtitles without `libass`, render 2×-supersampled RGBA PNGs with [scripts/render_slanted_subtitles.py](scripts/render_slanted_subtitles.py) and overlay via `ffmpeg`.
- To prevent black thumbnails when sharing MP4s, start Frame 0 with a title cover image dissolving into Shot 1 **and** pass `--video-in` + `--cover-jpg` + `--out-mp4` to `mix_vocal_and_bgm.py` (which embeds `-disposition:v:1 attached_pic` **without** `-shortest` so the video is never truncated to 1 frame).

## Mandatory Objective QA Gates Before Delivering

Verify every deliverable quantitatively before presenting to the user:
1. **Lyric Intelligibility (Whisper ASR)**: Transcribe the post-Seed-VC dry vocal (`whisper --model small --language zh --fp16 False`). Confirm all lines—including English loanwords—are clearly recognizable with zero dropped phrases.
2. **Melody Fidelity (RMVPE)**: Compare post-Seed-VC F0 against original `vocals.wav` shifted by `pitch_shift`. Target correlation `>= 0.90` and median pitch error `<= 0.50 st`.
3. **Speaker Likeness (CAMPPlus)**: Cosine similarity vs `user_ref_clean.wav` should be `>= 0.75` (typical: `0.78–0.82`).
4. **Broadcast Mix & Container Integrity**: Master `-13.5 ± 0.5 LUFS`, peak `< 0.90` (zero clipping); `ffprobe` confirms expected duration, 44.1kHz stereo AAC, and valid `attached_pic` stream; visually inspect `0.0s` + mid/end frames.
