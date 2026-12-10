"""Measure the levels of a pluck's harmonics: just after the attack, and how
they move as the note rings."""

import numpy as np
from scipy.signal import stft

from generate_swarmandal_plucks import SAMPLE_RATE


def harmonic_levels_db(audio, frequency, harmonics=6):
    """Level of each of the first `harmonics` harmonics just after the attack,
    in dB relative to the loudest of them."""
    segment = audio[int(0.05 * SAMPLE_RATE):int(0.25 * SAMPLE_RATE)]
    spectrum = np.abs(np.fft.rfft(segment * np.hanning(len(segment)), 2**18))
    bin_hz = SAMPLE_RATE / 2**18
    # Search a quarter of the fundamental either side of each multiple: wide
    # enough for stretched overtones, well clear of the neighbouring harmonics.
    search = int(0.25 * frequency / bin_hz)
    peaks = np.array([
        spectrum[int(k * frequency / bin_hz) - search:int(k * frequency / bin_hz) + search].max()
        for k in range(1, harmonics + 1)
    ])
    return 20 * np.log10(peaks / peaks.max())


WOBBLE_START_S = 0.1
WOBBLE_END_S = 1.5
WOBBLE_FRAME = 8192  # ~0.19 s: resolves harmonics, follows beats of a few Hz
WOBBLE_HOP = 441  # 10 ms


def harmonic_wobble_db(audio, frequency, harmonic):
    """How far one harmonic's level wanders (standard deviation, dB) around a
    steady exponential fade (a straight line in dB) while the note rings."""
    frequencies, times, frames = stft(
        audio[:int((WOBBLE_END_S + 0.1) * SAMPLE_RATE)], SAMPLE_RATE,
        nperseg=WOBBLE_FRAME, noverlap=WOBBLE_FRAME - WOBBLE_HOP)
    ringing = (times >= WOBBLE_START_S) & (times <= WOBBLE_END_S)
    nearest = np.argmin(np.abs(frequencies - harmonic * frequency))
    level_db = 20 * np.log10(np.abs(frames[nearest - 2:nearest + 3]).max(axis=0)[ringing] + 1e-12)
    fade = np.polyval(np.polyfit(times[ringing], level_db, 1), times[ringing])
    return np.std(level_db - fade)
