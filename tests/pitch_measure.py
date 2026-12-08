"""Measure the fundamental frequency of a plucked note, for tuning tests."""

import numpy as np

# Skip the noisy attack; analyse the ringing part of the note.
ANALYSIS_START_S = 0.1
ANALYSIS_LENGTH_S = 1.9
FFT_SIZE = 2**20  # heavy zero-padding: ~0.04 Hz bins at 44.1 kHz
SEARCH_CENTS = 60  # only look for the peak this close to the expected pitch


def cents_between(frequency, reference):
    return 1200.0 * np.log2(frequency / reference)


def measure_fundamental(audio, sample_rate, expected):
    """Return the frequency (Hz) of the strongest spectral peak within
    ±SEARCH_CENTS of `expected`, refined by parabolic interpolation on the
    log-magnitude spectrum."""
    start = int(ANALYSIS_START_S * sample_rate)
    segment = np.asarray(audio, dtype=float)[start:start + int(ANALYSIS_LENGTH_S * sample_rate)]
    spectrum = np.abs(np.fft.rfft(segment * np.hanning(len(segment)), FFT_SIZE))
    bin_hz = sample_rate / FFT_SIZE

    low = int(expected * 2 ** (-SEARCH_CENTS / 1200) / bin_hz)
    high = int(expected * 2 ** (SEARCH_CENTS / 1200) / bin_hz) + 1
    peak = low + int(np.argmax(spectrum[low:high]))

    a, b, c = np.log(spectrum[peak - 1:peak + 2] + 1e-300)
    offset = 0.5 * (a - c) / (a - 2 * b + c)
    return (peak + offset) * bin_hz
