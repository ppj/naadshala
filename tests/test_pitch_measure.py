"""The pitch measurer must be far more accurate than the ±2 cent tuning
tolerance it is used to enforce, or the tuning tests can't be trusted."""

import numpy as np
import pytest

from pitch_measure import cents_between, measure_fundamental

SAMPLE_RATE = 44100


@pytest.mark.parametrize("frequency", [103.83, 196.215, 437.025, 932.32])
def test_measures_decaying_sine_within_a_fifth_of_a_cent(frequency):
    t = np.arange(int(SAMPLE_RATE * 3.0)) / SAMPLE_RATE
    tone = np.sin(2 * np.pi * frequency * t) * np.exp(-t / 1.5)

    # Give a deliberately wrong "expected" pitch (17 cents off) to prove the
    # measurer finds the real peak rather than echoing its hint back.
    measured = measure_fundamental(tone, SAMPLE_RATE, expected=frequency * 1.01)

    assert abs(cents_between(measured, frequency)) < 0.2


def test_cents_between_one_semitone():
    assert cents_between(440.0 * 2 ** (1 / 12), 440.0) == pytest.approx(100.0)
