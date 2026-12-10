"""Swarmandal plucks ring for a short time that falls gently with pitch:
every string's decay time (T60) must be within ±15% of the target curve.

A pluck is two strings beating against each other, so its fundamental's level
dips and recovers over a few seconds and has no single clean decay to measure.
The curve is therefore checked on one string before mixing."""

import numpy as np
import pytest
import soundfile as sf

from decay_measure import measure_t60
from generate_swarmandal_plucks import SAMPLE_RATE, karplus_strong_pluck, ring_string, target_t60
from harmonic_levels import harmonic_levels_db
from notes import NOTES, OUTPUT_DIR

TOLERANCE = 0.15
MAX_LENGTH_S = 5.0


def single_string(frequency):
    t60 = target_t60(frequency)
    return ring_string(frequency, t60, int(SAMPLE_RATE * min(t60, MAX_LENGTH_S)))


def assert_t60(audio, frequency, target):
    measured = measure_t60(audio, SAMPLE_RATE, frequency)
    assert measured == pytest.approx(target, rel=TOLERANCE), (
        f"{frequency:.2f} Hz rings for {measured:.2f} s, target {target:.2f} s"
    )


# The two ends of the curve, written out by hand.
@pytest.mark.parametrize(
    "frequency,target",
    [
        (103.83, 4.0),  # gs2 Sa, lowest note
        (932.32, 2.0),  # as3 ati-taar Sa, highest note
    ],
)
def test_string_rings_for_target_time_at_ends_of_range(frequency, target):
    assert_t60(single_string(frequency), frequency, target)


def curve_t60(frequency):
    """The target curve: a straight line on log-log axes through the two
    hand-written ends above (4 s at 103.83 Hz, 2 s at 932.32 Hz)."""
    return 4.0 * (frequency / 103.83) ** (np.log(2.0 / 4.0) / np.log(932.32 / 103.83))


@pytest.mark.parametrize("stem,frequency", NOTES, ids=[stem for stem, _ in NOTES])
def test_every_swarmandal_string_follows_the_curve(stem, frequency):
    assert_t60(single_string(frequency), frequency, curve_t60(frequency))


TAIL_S = 0.05


def assert_ends_where_note_dies(audio, frequency):
    length = len(audio) / SAMPLE_RATE
    assert length <= min(MAX_LENGTH_S, 1.1 * curve_t60(frequency)), (
        f"{length:.2f} s long, but the note is 60 dB down by {curve_t60(frequency):.2f} s"
    )
    tail = audio[-int(TAIL_S * SAMPLE_RATE):]
    tail_db = 20 * np.log10(np.sqrt(np.mean(tail**2)) / np.max(np.abs(audio)))
    assert tail_db < -60, f"last {TAIL_S * 1000:.0f} ms is only {tail_db:.0f} dB below the peak"


@pytest.mark.parametrize("stem,frequency", NOTES, ids=[stem for stem, _ in NOTES])
def test_every_swarmandal_note_ends_where_it_dies_away(stem, frequency):
    assert_ends_where_note_dies(karplus_strong_pluck(frequency), frequency)


def test_regenerating_a_pluck_gives_identical_audio():
    first = karplus_strong_pluck(164.81)
    second = karplus_strong_pluck(164.81)

    np.testing.assert_array_equal(first, second)


@pytest.mark.parametrize("stem,frequency", NOTES, ids=[stem for stem, _ in NOTES])
def test_every_swarmandal_note_starts_with_a_strong_fundamental(stem, frequency):
    # A plain white-noise burst leaves ~1 note in 5 with a fundamental 10 dB or
    # more below its loudest harmonic, purely by chance. The deliberately
    # uneven harmonics and the room's echo leave it up to about 6 dB down,
    # which is fine.
    fundamental_db = harmonic_levels_db(karplus_strong_pluck(frequency), frequency)[0]
    assert fundamental_db > -6, f"fundamental is {fundamental_db:.0f} dB below the loudest harmonic"


@pytest.mark.parametrize("stem,frequency", NOTES, ids=[f"ogg-{stem}" for stem, _ in NOTES])
def test_every_generated_ogg_file_ends_where_the_note_dies(stem, frequency):
    path = OUTPUT_DIR / f"{stem}.ogg"
    if not path.exists():
        pytest.skip(f"{path.name} not generated; run generate_swarmandal_plucks.py")
    audio, sample_rate = sf.read(path)
    assert sample_rate == SAMPLE_RATE
    assert_ends_where_note_dies(audio, frequency)
