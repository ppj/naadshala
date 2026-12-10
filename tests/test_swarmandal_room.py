"""Swarmandal plucks are heard in a small room rather than bone dry, which
sounded electronic on headphones. The room keeps the plucked sound itself and
adds a short echo tail that dies away 60 dB in about 0.35 s."""

import numpy as np
import pytest

from generate_swarmandal_plucks import SAMPLE_RATE, small_room

ROOM_RT60_S = 0.35
RT60_TOLERANCE = 0.15


def click():
    audio = np.zeros(SAMPLE_RATE)
    audio[0] = 1.0
    return audio


def reverberation_time_s(tail):
    """Time for the tail's energy to fall 60 dB, from the slope of its
    backward-integrated energy (Schroeder) between -5 and -35 dB."""
    energy = np.cumsum(tail[::-1] ** 2)[::-1]
    energy_db = 10 * np.log10(energy / energy[0])
    fit = (energy_db <= -5) & (energy_db >= -35)
    times = np.arange(len(tail))[fit] / SAMPLE_RATE
    slope = np.polyfit(times, energy_db[fit], 1)[0]
    return -60 / slope


def test_room_keeps_the_plucked_sound_at_full_level():
    assert small_room(click())[0] == pytest.approx(1.0)


def test_room_echo_dies_away_in_a_third_of_a_second():
    tail = small_room(click())[1:]

    assert reverberation_time_s(tail) == pytest.approx(ROOM_RT60_S, rel=RT60_TOLERANCE)
