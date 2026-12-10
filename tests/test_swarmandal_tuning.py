"""Every swarmandal pluck must be within ±2 cents of its
just-intonation target."""

import pytest
import soundfile as sf

from generate_swarmandal_plucks import SAMPLE_RATE, karplus_strong_pluck
from notes import NOTES, OUTPUT_DIR
from pitch_measure import cents_between, measure_fundamental

TOLERANCE_CENTS = 2.0


def assert_in_tune(audio, target):
    measured = measure_fundamental(audio, SAMPLE_RATE, expected=target)
    error = cents_between(measured, target)
    assert abs(error) <= TOLERANCE_CENTS, f"{measured:.3f} Hz is {error:+.1f} cents from {target:.3f} Hz"


# Hand-computed targets, independent of the generator's tables.
@pytest.mark.parametrize(
    "frequency",
    [
        51.915,  # gs2 mandra Sa, lowest note: 103.83 / 2
        103.83,  # gs2 Sa
        196.215,  # c3 Pa: 130.81 x 3/2
        437.025,  # as3 Ni: 233.08 x 15/8
        659.24,  # e3 ati-taar Sa: 164.81 x 4
        874.05,  # as3 taar Ni: 233.08 x 15/8 x 2
        932.32,  # as3 ati-taar Sa, highest note
    ],
)
def test_pluck_hits_hand_computed_frequency(frequency):
    assert_in_tune(karplus_strong_pluck(frequency), frequency)


@pytest.mark.parametrize("stem,target", NOTES, ids=[stem for stem, _ in NOTES])
def test_every_swarmandal_note_is_in_tune(stem, target):
    assert_in_tune(karplus_strong_pluck(target), target)


@pytest.mark.parametrize("stem,target", NOTES, ids=[f"ogg-{stem}" for stem, _ in NOTES])
def test_every_generated_ogg_file_is_in_tune(stem, target):
    path = OUTPUT_DIR / f"{stem}.ogg"
    if not path.exists():
        pytest.skip(f"{path.name} not generated; run generate_swarmandal_plucks.py")
    audio, sample_rate = sf.read(path)
    assert sample_rate == SAMPLE_RATE
    assert_in_tune(audio, target)
