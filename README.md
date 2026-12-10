# Naadshala

Audio generation tools for Hindustani classical music applications.

**Naadshala** (नादशाला) means "sound workshop" in Sanskrit - a place where sonic artifacts are crafted.

## Scripts

### generate_tanpura_files_v2.py _(primary)_

Generates loopable tanpura drone sounds using additive jawari synthesis.

- **Output:** OGG Vorbis → `output/tanpura_ogg/` (Android); CAF/ALAC → `output/tanpura_caf/` (iOS)
- **Coverage:** 15 Sa values (G#2 to A#3) × 3 String 1 options (P, m, N) = 45 files per format
- **Harmonic structure:** Derived from real Calcutta-standard tanpura spectral template
- **Key feature:** Per-string jawari buzz via asymmetric waveshaping + modal pluck transient
- **Looping:** Renders 6 cycles, extracts cycle 4, applies 150ms crossfade for seamless looping
- **Requirement:** CAF output requires macOS (`afconvert`, pre-installed); OGG output works on any platform
- **Sample rate:** 48 kHz stereo, ~3.6 seconds per file

> `generate_tanpura_files.py` is the previous Karplus-Strong waveguide implementation, kept for reference.

### generate_reference_plucks.py

Generates guitar-like reference pluck sounds using Karplus-Strong algorithm.

- **Output:** OGG Vorbis files (~1 second each)
- **Coverage:** 15 Sa values × 12 swars = 180 files
- **Use case:** Training mode reference notes for pitch matching

### generate_swarmandal_plucks.py

Generates swarmandal-like pluck sounds using Karplus-Strong algorithm.

- **Output:** OGG Vorbis files, 2–5 seconds each (each file ends where its note has died away)
- **Coverage:** 15 Sa values × 12 swars × 3 octaves (mandra, madhya, taar), plus 15 ati-taar Sa = 555 files. Every string has its own file at its own pitch, so the apps never pitch-shift one, which would change its sustain and timbre
- **Character:** Brighter and longer sustain than reference plucks
- **Sustain:** each note rings for a set time (to −60 dB): 4 s at gs2 Sa (103.83 Hz), falling gently to 2 s at the highest note, as shorter strings ring for less time. The curve continues below gs2 Sa for the mandra notes, up to a 5 s cap (checked by the tests)
- **Tuning:** exact. An allpass filter in the Karplus-Strong loop supplies the fraction of a sample that a whole-number delay can't, so every note is within ±2 cents of its target (checked by the tests)

## Setup

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Usage

```bash
# Generate tanpura files
python generate_tanpura_files_v2.py

# Generate pluck files
python generate_reference_plucks.py

# Generate swarmandal files
python generate_swarmandal_plucks.py
```

Output files are written to `./output/tanpura_ogg/`, `./output/tanpura_caf/`, `./output/plucks/`, and `./output/swarmandal/` by default.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

A note-list test checks that the generator makes exactly the 555 expected files, with the right names and pitches. The swarmandal tuning tests synthesise all 555 notes in memory and check each is within ±2 cents of its just-intonation target. The sustain tests check that each note's decay time (T60) is within ±15% of the target curve and that each file ends cleanly where its note has died away. Both also check the generated files in `output/swarmandal/` and skip that part for any file not yet generated.

## Audio Configuration

All scripts use:
- **Format:** OGG Vorbis (compressed, good quality)
- **Tuning:** Just Intonation ratios (not equal temperament)
- **Sample rate:** 48 kHz (tanpura v2); 44.1 kHz (plucks, swarmandal)

### Just Intonation Ratios

| Swar | Ratio |
|------|-------|
| S | 1/1 |
| r | 16/15 |
| R | 9/8 |
| g | 6/5 |
| G | 5/4 |
| m | 4/3 |
| M | 45/32 |
| P | 3/2 |
| d | 8/5 |
| D | 5/3 |
| n | 16/9 |
| N | 15/8 |

## License

MIT
