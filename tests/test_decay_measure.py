"""The decay measurer must be far more accurate than the ±15% sustain
tolerance it is used to enforce, or the sustain tests can't be trusted."""

import numpy as np
import pytest

from decay_measure import measure_t60

SAMPLE_RATE = 44100


def plucked_tone(frequency, t60):
    """A tone whose fundamental falls 60 dB in `t60` seconds, with upper
    harmonics that die faster (as in Karplus-Strong), ending at t60 with a
    fade over its last quarter."""
    t = np.arange(int(SAMPLE_RATE * t60)) / SAMPLE_RATE
    tone = np.zeros_like(t)
    for harmonic in range(1, 9):
        harmonic_t60 = t60 / harmonic
        tone += np.sin(2 * np.pi * frequency * harmonic * t) * 10 ** (-3 * t / harmonic_t60) / harmonic
    fade = int(len(t) * 0.25)
    tone[-fade:] *= np.linspace(1.0, 0.0, fade)
    return tone


@pytest.mark.parametrize("frequency,t60", [(103.83, 2.0), (437.025, 1.4), (932.32, 1.0)])
def test_measures_fundamental_t60_within_3_percent(frequency, t60):
    measured = measure_t60(plucked_tone(frequency, t60), SAMPLE_RATE, frequency)

    assert measured == pytest.approx(t60, rel=0.03)


def test_measures_long_decay_from_a_short_clip():
    # Today's low notes ring for ~20 s but files stop at 3 s: the measurer must
    # extrapolate from whatever decay the clip contains.
    t = np.arange(int(SAMPLE_RATE * 3.0)) / SAMPLE_RATE
    tone = np.sin(2 * np.pi * 103.83 * t) * 10 ** (-3 * t / 20.0)

    assert measure_t60(tone, SAMPLE_RATE, 103.83) == pytest.approx(20.0, rel=0.03)
