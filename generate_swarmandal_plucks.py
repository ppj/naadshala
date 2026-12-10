#!/usr/bin/env python3
"""
Generate swarmandal-like plucks for training mode using Karplus-Strong algorithm.
Based on generate_reference_plucks.py but with longer sustain.
"""

import numpy as np
from pathlib import Path
import soundfile as sf
from scipy.signal import lfilter

# Audio configuration
SAMPLE_RATE = 44100
MAX_DURATION = 5.0  # seconds; each file ends where its note has died away
FADE_OUT_FRACTION = 0.25  # fade over the last quarter, ~45 dB down already
NOISE_SEED = 0  # same burst every run, so regenerated files are identical

BRIGHTNESS = 0.95  # Very bright/sharp (guitar plucks use 0.4)

# Sustain: time for each note's fundamental to fall 60 dB (T60). Shorter
# strings ring for less time, so T60 falls gently with pitch, following a power
# law between the lowest note (gs2 Sa) and the highest (as3 ati-taar Sa).
LOWEST_FREQUENCY = 103.83
LOWEST_T60 = 4.0
HIGHEST_FREQUENCY = 932.32
HIGHEST_T60 = 2.0

# Just Intonation ratios for all 12 swars
SWARS = [
    ("S", 1.0),
    ("r", 16.0 / 15.0),
    ("R", 9.0 / 8.0),
    ("g", 6.0 / 5.0),
    ("G", 5.0 / 4.0),
    ("m", 4.0 / 3.0),
    ("M", 45.0 / 32.0),
    ("P", 3.0 / 2.0),
    ("d", 8.0 / 5.0),
    ("D", 5.0 / 3.0),
    ("n", 16.0 / 9.0),
    ("N", 15.0 / 8.0),
]

# All 15 Sa values from G#2 to A#3
SA_FREQUENCIES = {
    "gs2": 103.83,
    "a2": 110.00,
    "as2": 116.54,
    "b2": 123.47,
    "c3": 130.81,
    "cs3": 138.59,
    "d3": 146.83,
    "ds3": 155.56,
    "e3": 164.81,
    "f3": 174.61,
    "fs3": 185.00,
    "g3": 196.00,
    "gs3": 207.65,
    "a3": 220.00,
    "as3": 233.08,
}


def target_t60(frequency):
    """Seconds for a note at `frequency` to fall 60 dB."""
    exponent = np.log(HIGHEST_T60 / LOWEST_T60) / np.log(HIGHEST_FREQUENCY / LOWEST_FREQUENCY)
    return LOWEST_T60 * (frequency / LOWEST_FREQUENCY) ** exponent


def noise_burst(length):
    """One string length of noise with every harmonic at the same level and
    only the phases random. Plain white noise has the same tone on average, but
    by chance about 1 note in 5 would start with a fundamental 10 dB or more
    weaker than its other harmonics."""
    rng = np.random.default_rng(NOISE_SEED)
    num_bins = length // 2 + 1
    spectrum = np.exp(2j * np.pi * rng.uniform(size=num_bins))
    spectrum[0] = 0.0  # no DC offset
    burst = np.fft.irfft(spectrum, n=length)
    return burst / np.max(np.abs(burst))


def karplus_strong_pluck(frequency, brightness=BRIGHTNESS):
    """
    Generate a pluck using Karplus-Strong algorithm.
    Based on the guitar pluck algorithm, with exact tuning and a decay time
    set per note by target_t60.

    The pitch is set by the total delay around the feedback loop, which must be
    SAMPLE_RATE / frequency samples, usually not a whole number. The loop is a
    whole-number delay line, the brightness low-pass filter, and a first-order
    allpass filter that supplies the remaining fraction of a sample. The allpass
    changes timing only, not loudness, so it leaves brightness and decay alone.
    """
    t60 = target_t60(frequency)
    num_samples = int(SAMPLE_RATE * min(t60, MAX_DURATION))
    period = SAMPLE_RATE / frequency
    omega = 2.0 * np.pi * frequency / SAMPLE_RATE

    # Brightness low-pass: H(z) = a + c z^-1, i.e. brightness * current
    # + (1 - brightness) * average(current, previous). Gain 1 at DC.
    a = (1.0 + brightness) / 2.0
    c = (1.0 - brightness) / 2.0
    lowpass_delay = np.arctan2(c * np.sin(omega), a + c * np.cos(omega)) / omega

    # Split the rest of the period into a whole-number delay plus an allpass
    # delay in [0.5, 1.5) samples, where the allpass is well behaved.
    delay_length = int(period - lowpass_delay - 0.5)
    allpass_delay = period - lowpass_delay - delay_length
    # Allpass A(z) = (eta + z^-1) / (1 + eta z^-1), with eta chosen so its
    # phase delay at the note's frequency is exactly allpass_delay.
    eta = np.sin((1.0 - allpass_delay) * omega / 2.0) / np.sin((1.0 + allpass_delay) * omega / 2.0)

    # Each trip around the loop scales the fundamental by decay * |H|, and the
    # note makes `frequency` trips per second. Choose decay so that after
    # target_t60 seconds the fundamental is down 60 dB (a factor of 10^-3).
    lowpass_gain = np.sqrt(a * a + c * c + 2.0 * a * c * np.cos(omega))
    decay = 10.0 ** (-3.0 / (t60 * frequency)) / lowpass_gain

    # Feedback loop Y = X + decay * H(z) * A(z) * z^-N * Y, as one IIR filter.
    # Multiplying through by (1 + eta z^-1):
    #   numerator   = 1 + eta z^-1
    #   denominator = 1 + eta z^-1 - decay * (a + c z^-1)(eta + z^-1) z^-N
    numerator = np.array([1.0, eta])
    denominator = np.zeros(delay_length + 3)
    denominator[0] = 1.0
    denominator[1] = eta
    denominator[delay_length] -= decay * a * eta
    denominator[delay_length + 1] -= decay * (a + c * eta)
    denominator[delay_length + 2] -= decay * c

    # Excite the loop with one string length of noise (the classic
    # Karplus-Strong initial delay line contents).
    excitation = np.zeros(num_samples)
    excitation[:delay_length] = noise_burst(delay_length)
    output = lfilter(numerator, denominator, excitation)

    # Fade in/out to avoid clicks
    fade_in_samples = int(SAMPLE_RATE * 0.01)
    fade_out_samples = int(num_samples * FADE_OUT_FRACTION)
    output[:fade_in_samples] *= np.linspace(0.0, 1.0, fade_in_samples)
    output[-fade_out_samples:] *= np.linspace(1.0, 0.0, fade_out_samples)

    # Normalize
    max_amp = np.max(np.abs(output))
    if max_amp > 0:
        output = output / max_amp * 0.8

    return output


# Every string gets a file generated at its own pitch, so the apps never
# pitch-shift one octave's file into another: that gave strings the wrong
# sustain and timbre. File-name prefix for each octave, and its multiple of
# madhya; madhya file names have no prefix.
OCTAVES = [
    ("mandra_", 0.5),
    ("", 1.0),
    ("taar_", 2.0),
]


def swarmandal_notes():
    """(file stem, frequency in Hz) for every file: each swar in the mandra,
    madhya and taar octaves for each Sa, plus ati-taar Sa (two octaves above
    Sa), e.g. c3_mandra_1_S, c3_1_S, c3_taar_1_S and c3_S2."""
    notes = []
    for sa_name, sa_freq in SA_FREQUENCIES.items():
        for prefix, multiple in OCTAVES:
            for swar_index, (swar_name, swar_ratio) in enumerate(SWARS, start=1):
                notes.append((f"{sa_name}_{prefix}{swar_index}_{swar_name}", sa_freq * swar_ratio * multiple))
        notes.append((f"{sa_name}_S2", sa_freq * 4.0))
    return notes


def main():
    """Generate all swarmandal pluck files."""
    output_dir = Path(__file__).parent / "output" / "swarmandal"
    output_dir.mkdir(parents=True, exist_ok=True)

    notes = swarmandal_notes()
    print(f"Generating {len(notes)} swarmandal files in: {output_dir}")
    print(f"({len(SA_FREQUENCIES)} Sa x {len(SWARS)} swars x {len(OCTAVES)} octaves + {len(SA_FREQUENCIES)} ati-taar Sa)")
    print()

    for file_count, (stem, frequency) in enumerate(notes, start=1):
        filename = f"{stem}.ogg"
        print(f"[{file_count}/{len(notes)}] {filename} ({frequency:.2f} Hz)")
        audio_data = karplus_strong_pluck(frequency)
        sf.write(output_dir / filename, audio_data, SAMPLE_RATE, format="OGG", subtype="VORBIS")

    print(f"\nDone! {len(notes)} files in {output_dir}")


if __name__ == "__main__":
    main()
