# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Naadshala ("sound workshop" in Sanskrit) generates audio assets for Hindustani classical music applications. It produces tanpura drone sounds and reference pluck notes using digital synthesis.

## Commands

```bash
# Setup
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Generate tanpura files (45 OGG → output/tanpura_ogg/, 45 CAF → output/tanpura_caf/)
python generate_tanpura_files_v2.py

# Generate pluck files (180 OGG files → output/plucks/)
python generate_reference_plucks.py

# Generate swarmandal files (555 OGG files → output/swarmandal/)
python generate_swarmandal_plucks.py

# Tests (pytest is in requirements-dev.txt)
pip install -r requirements-dev.txt
python -m pytest
```

## Architecture

**Three independent audio generators:**

1. **generate_tanpura_files_v2.py** - Additive jawari synthesis for tanpura drones (primary generator)
   - Creates 45 files per format: 15 Sa frequencies × 3 String 1 options (P, m, N)
   - Dual output: OGG Vorbis → `output/tanpura_ogg/` (Android); CAF/ALAC → `output/tanpura_caf/` (iOS)
   - CAF conversion uses macOS `afconvert` (pre-installed on Mac, not available on Linux)
   - Harmonic amplitudes derived from real Calcutta-standard tanpura spectral template
   - Jawari buzz via asymmetric waveshaping + modal pluck transient per string
   - Renders 6 cycles, extracts cycle 4, applies 150ms crossfade for seamless looping
   - Stereo output at 48 kHz, ~3.6 seconds per file
   - **generate_tanpura_files.py** is the previous waveguide-based implementation (kept for reference)

2. **generate_reference_plucks.py** - Karplus-Strong algorithm for guitar-like plucks
   - Creates 180 files: 15 Sa frequencies × 12 swars
   - Mono output, ~1 second per file

3. **generate_swarmandal_plucks.py** - Karplus-Strong algorithm for swarmandal-like plucks
   - Creates 555 files: 15 Sa frequencies × 12 swars × 3 octaves (mandra, madhya, taar) + 15 ati-taar Sa; `swarmandal_notes()` lists them
   - Every string has its own file at its own pitch, so the apps never pitch-shift one (that changed its sustain and timbre)
   - Brighter (0.95) than guitar plucks
   - Sustain: decay set per note from a target T60 curve (4 s at gs2 Sa, 103.83 Hz → 2 s at the highest note, a power law that continues below for mandra, capped at `MAX_DURATION` = 5 s); `LOWEST_T60`/`HIGHEST_T60` tune it
   - Noise burst has every harmonic at the same level with seeded random phases, so output is reproducible and no note starts with a weak fundamental
   - Exact tuning: whole-number delay + first-order allpass for the fractional sample, solved per note; loop runs as one `scipy.signal.lfilter` call
   - `tests/test_swarmandal_notes.py` checks the generator makes exactly the expected 555 files; `tests/test_swarmandal_tuning.py` enforces ±2 cents on all 555 notes, and `tests/test_swarmandal_sustain.py` enforces T60 within ±15% of the curve (both in memory and on generated OGGs)
   - Mono output; each file is as long as its note's T60 (2–5 s), fading over the last quarter

**Audio conventions:**
- Sample rate: 44.1 kHz (plucks/swarmandal); 48 kHz (tanpura v2)
- Format: OGG Vorbis
- Tuning: Just Intonation ratios (not equal temperament)
- Sa range: G#2 (103.83 Hz) to A#3 (233.08 Hz)

**Filename patterns:**
- Tanpura: `{sa}_{string1}.ogg` (e.g., `c3_P.ogg`)
- Plucks/Swarmandal (madhya): `{sa}_{swar_number}_{swar}.ogg` (e.g., `c3_1_S.ogg`)
- Swarmandal taar and mandra: `{sa}_taar_{swar_number}_{swar}.ogg`, `{sa}_mandra_{swar_number}_{swar}.ogg` (e.g., `c3_taar_1_S.ogg`, `c3_mandra_1_S.ogg`)
- Swarmandal ati-taar Sa: `{sa}_S2.ogg` (e.g., `c3_S2.ogg`)

## Domain Knowledge

- **Swars** are named using case to indicate komal/shuddh variants: lowercase = komal (flat), uppercase = shuddh (natural) or teevra (sharp for Ma)
- **Jawari** is the characteristic buzzing timbre of tanpura created by the bridge; H7 harmonic is dominant
- Both scripts are designed for pre-generating assets to commit (fast builds, no Python needed at runtime)
