"""Swarmandal plucks sound like stiff wire strings, not a guitar: their
overtones run slightly sharp, their harmonics are uneven and wobble as they
ring, and the pluck starts without a hiss."""

import numpy as np
import pytest

from generate_swarmandal_plucks import SAMPLE_RATE, dry_pluck, karplus_strong_pluck
from harmonic_levels import harmonic_levels_db, harmonic_wobble_db
from notes import NOTES
from pitch_measure import cents_between, measure_fundamental

# A stiff string's harmonic n sits sqrt(1 + B n^2) times above n x fundamental.
# B = 1e-4 puts harmonic 10 this far sharp: 1200 * log2(sqrt(1.01)).
HARMONIC_10_STRETCH_CENTS = 8.6
STRETCH_TOLERANCE_CENTS = 2.0


@pytest.mark.parametrize("stem,frequency", NOTES, ids=[stem for stem, _ in NOTES])
def test_every_swarmandal_note_has_stretched_overtones(stem, frequency):
    audio = karplus_strong_pluck(frequency)
    fundamental = measure_fundamental(audio, SAMPLE_RATE, frequency)
    harmonic_10 = measure_fundamental(audio, SAMPLE_RATE, 10 * fundamental)

    stretch = cents_between(harmonic_10, 10 * fundamental)

    assert stretch == pytest.approx(HARMONIC_10_STRETCH_CENTS, abs=STRETCH_TOLERANCE_CENTS), (
        f"harmonic 10 is {stretch:+.1f} cents from 10 x fundamental"
    )


# Real swarmandal plucks centre their energy around 2-3 kHz as they start; a
# hissy white-noise pluck centres it at 6-10 kHz.
ATTACK_S = 0.1
MAX_ATTACK_CENTROID_HZ = 5000


def spectral_centroid_hz(audio):
    segment = audio[:int(ATTACK_S * SAMPLE_RATE)]
    power = np.abs(np.fft.rfft(segment * np.hanning(len(segment)))) ** 2
    frequencies = np.fft.rfftfreq(len(segment), 1 / SAMPLE_RATE)
    return np.sum(frequencies * power) / np.sum(power)


@pytest.mark.parametrize("stem,frequency", NOTES, ids=[stem for stem, _ in NOTES])
def test_every_swarmandal_note_starts_without_a_hiss(stem, frequency):
    centroid = spectral_centroid_hz(karplus_strong_pluck(frequency))

    assert centroid < MAX_ATTACK_CENTROID_HZ, f"attack centred at {centroid:.0f} Hz"


# Real swarmandal plucks have very uneven harmonics, some much quieter than
# their neighbours; evenly sloping harmonics sound smooth, like a guitar.
# Measured as the average level jump between neighbouring harmonics, on the
# string before the room: the room's echo of the attack partly fills in the
# quietest harmonics for the first moments.
UNEVEN_HARMONICS = 12
MIN_AVERAGE_JUMP_DB = 3.75


@pytest.mark.parametrize("stem,frequency", NOTES, ids=[stem for stem, _ in NOTES])
def test_every_swarmandal_note_has_uneven_harmonics(stem, frequency):
    levels = harmonic_levels_db(dry_pluck(frequency), frequency, UNEVEN_HARMONICS)

    average_jump = np.mean(np.abs(np.diff(levels)))

    assert average_jump > MIN_AVERAGE_JUMP_DB, (
        f"neighbouring harmonics differ by only {average_jump:.1f} dB on average"
    )


# Real swarmandal harmonics wobble 1-5 dB around a steady fade, rising and
# falling a few times a second; a single ideal string fades perfectly smoothly,
# which sounds static.
WOBBLE_HARMONICS = range(2, 9)
MIN_MEDIAN_WOBBLE_DB = 0.75


@pytest.mark.parametrize("stem,frequency", NOTES, ids=[stem for stem, _ in NOTES])
def test_every_swarmandal_note_wobbles_as_it_rings(stem, frequency):
    audio = karplus_strong_pluck(frequency)

    wobble = np.median([harmonic_wobble_db(audio, frequency, n) for n in WOBBLE_HARMONICS])

    assert wobble > MIN_MEDIAN_WOBBLE_DB, f"harmonics wobble only {wobble:.2f} dB"
