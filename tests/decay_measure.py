"""Measure how fast a plucked note's fundamental dies away, for sustain tests."""

import numpy as np

# Skip the noisy attack.
FIT_START_S = 0.1
# Stop fitting once the fundamental is this far below its level at FIT_START_S
# (the noise floor and Vorbis artefacts take over below that)...
FIT_RANGE_DB = 35.0
# ...or at this fraction of the clip, so a fade-out over the last quarter is
# never mistaken for decay.
FIT_END_FRACTION = 0.75
ENVELOPE_PERIODS = 4  # smoothing window, in periods of the fundamental


def fundamental_envelope_db(audio, sample_rate, frequency):
    """Level (dB) of the component at `frequency`, sample by sample: shift it
    to 0 Hz, then average over a whole number of periods, which cancels the
    other harmonics (they land on multiples of `frequency`)."""
    audio = np.asarray(audio, dtype=float)
    t = np.arange(len(audio)) / sample_rate
    shifted = audio * np.exp(-2j * np.pi * frequency * t)
    window = int(round(ENVELOPE_PERIODS * sample_rate / frequency))
    smoothed = np.convolve(shifted, np.ones(window) / window, mode="same")
    return 20 * np.log10(np.abs(smoothed) + 1e-12)


def measure_t60(audio, sample_rate, frequency):
    """Return the time (s) the fundamental takes to fall 60 dB, from a
    straight-line fit to its level in dB."""
    level = fundamental_envelope_db(audio, sample_rate, frequency)
    start = int(FIT_START_S * sample_rate)
    end = int(FIT_END_FRACTION * len(level))
    below = np.nonzero(level[start:end] < level[start] - FIT_RANGE_DB)[0]
    if len(below):
        end = start + below[0]

    t = np.arange(start, end) / sample_rate
    slope_db_per_s = np.polyfit(t, level[start:end], 1)[0]
    return -60.0 / slope_db_per_s
