"""COD-134: every swarmandal pluck must be within ±2 cents of its
just-intonation target."""

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from generate_swarmandal_plucks import (
    SA_FREQUENCIES,
    SAMPLE_RATE,
    SWARS,
    karplus_strong_pluck,
)
from pitch_measure import cents_between, measure_fundamental

TOLERANCE_CENTS = 2.0
DURATION = 2.1  # long enough for the pitch measurer's analysis window


def all_notes():
    """(file stem, target Hz) for all 195 files: 15 Sa x 12 swars + ati-taar Sa."""
    for sa_name, sa_freq in SA_FREQUENCIES.items():
        for index, (swar, ratio) in enumerate(SWARS, start=1):
            yield f"{sa_name}_{index}_{swar}", sa_freq * ratio
        yield f"{sa_name}_S2", sa_freq * 4.0


NOTES = list(all_notes())


@pytest.fixture(autouse=True)
def seeded_noise():
    np.random.seed(0)


def assert_in_tune(audio, target):
    measured = measure_fundamental(audio, SAMPLE_RATE, expected=target)
    error = cents_between(measured, target)
    assert abs(error) <= TOLERANCE_CENTS, f"{measured:.3f} Hz is {error:+.1f} cents from {target:.3f} Hz"


def test_note_table_covers_all_195_files():
    assert len(NOTES) == 195


# Hand-computed targets, independent of the generator's tables.
@pytest.mark.parametrize(
    "frequency",
    [
        103.83,  # gs2 Sa, lowest note
        196.215,  # c3 Pa: 130.81 x 3/2
        437.025,  # as3 Ni: 233.08 x 15/8
        659.24,  # e3 ati-taar Sa: 164.81 x 4
        932.32,  # as3 ati-taar Sa, highest note
    ],
)
def test_pluck_hits_hand_computed_frequency(frequency):
    assert_in_tune(karplus_strong_pluck(frequency, DURATION), frequency)


@pytest.mark.parametrize("stem,target", NOTES, ids=[stem for stem, _ in NOTES])
def test_every_swarmandal_note_is_in_tune(stem, target):
    assert_in_tune(karplus_strong_pluck(target, DURATION), target)


OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output" / "swarmandal"


@pytest.mark.parametrize("stem,target", NOTES, ids=[f"ogg-{stem}" for stem, _ in NOTES])
def test_every_generated_ogg_file_is_in_tune(stem, target):
    path = OUTPUT_DIR / f"{stem}.ogg"
    if not path.exists():
        pytest.skip(f"{path.name} not generated; run generate_swarmandal_plucks.py")
    audio, sample_rate = sf.read(path)
    assert sample_rate == SAMPLE_RATE
    assert_in_tune(audio, target)
