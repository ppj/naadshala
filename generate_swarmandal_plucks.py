#!/usr/bin/env python3
"""
Generate swarmandal-like plucks for training mode using Karplus-Strong algorithm.
Based on generate_reference_plucks.py but with longer sustain.
"""

import functools

import numpy as np
from pathlib import Path
import soundfile as sf
from scipy.signal import fftconvolve, lfilter

# Audio configuration
SAMPLE_RATE = 44100
MAX_DURATION = 5.0  # seconds; each file ends where its note has died away
FADE_OUT_FRACTION = 0.25  # fade over the last quarter, ~45 dB down already
NOISE_SEED = 0  # same burst every run, so regenerated files are identical

BRIGHTNESS = 0.95  # Very bright/sharp (guitar plucks use 0.4)
# The noise burst is low-passed here (one pole) so the pluck starts without a
# hiss: real swarmandal plucks centre their energy around 2-3 kHz at the start.
ATTACK_CUTOFF_HZ = 3000.0

# Sustain: time for each note's fundamental to fall 60 dB (T60). Shorter
# strings ring for less time, so T60 falls gently with pitch, following a power
# law between the lowest note (gs2 Sa) and the highest (as3 ati-taar Sa).
LOWEST_FREQUENCY = 103.83
LOWEST_T60 = 4.0
HIGHEST_FREQUENCY = 932.32
HIGHEST_T60 = 2.0

# Stiffness: on a wire string, harmonic n sits sqrt(1 + B n^2) times above
# n x fundamental, so the overtones run slightly sharp. That stretch is a large
# part of why a swarmandal doesn't sound like a guitar. Two allpass filters in
# the loop make it, with their setting solved per note so harmonic 10 lands
# where this B puts it; higher harmonics stretch a little less than B predicts.
STIFFNESS = 1e-4
DISPERSION_STAGES = 2
STRETCH_HARMONIC = 10

# Shimmer: a real string vibrates in two directions at very slightly different
# pitches, so each harmonic's level rises and falls as the two beat. Each pluck
# is a string plus a copy BEAT_CENTS sharp at BEAT_MIX of the level. 2 cents
# beats about as fast as real swarmandal harmonics; 4 sounded artificial and
# 1 was barely audible.
BEAT_CENTS = 2.0
BEAT_MIX = 0.3

# Room: bone-dry plucks sounded electronic on headphones, so each pluck gets a
# small room's echo: decaying noise that dies away 60 dB in ROOM_RT60_S, added
# at ROOM_LEVEL (echo of unit energy, relative to the dry pluck). Seeded, so
# regenerated files are identical.
ROOM_RT60_S = 0.35
ROOM_LEVEL = 0.22  # 0.43 sounded good but dipped some fundamentals ~13 dB
ROOM_ONSET_S = 0.004  # the echo builds up over the first few milliseconds
ROOM_SEED = 69  # of 300 echoes tried, the one that dips fundamentals least

# Just Intonation ratios for all 12 swars
SWARS = [
    ("S", 1.0),
    ("r", 16.0 / 15.0),
    ("R", 9.0 / 8.0),
    ("g", 6.0 / 5.0),
    ("G", 5.0 / 4.0),
    ("m", 4.0 / 3.0),
    ("M", 45.0 / 32.0),
    ("P", 3.0 / 2.0),
    ("d", 8.0 / 5.0),
    ("D", 5.0 / 3.0),
    ("n", 16.0 / 9.0),
    ("N", 15.0 / 8.0),
]

# All 15 Sa values from G#2 to A#3
SA_FREQUENCIES = {
    "gs2": 103.83,
    "a2": 110.00,
    "as2": 116.54,
    "b2": 123.47,
    "c3": 130.81,
    "cs3": 138.59,
    "d3": 146.83,
    "ds3": 155.56,
    "e3": 164.81,
    "f3": 174.61,
    "fs3": 185.00,
    "g3": 196.00,
    "gs3": 207.65,
    "a3": 220.00,
    "as3": 233.08,
}


def target_t60(frequency):
    """Seconds for a note at `frequency` to fall 60 dB."""
    exponent = np.log(HIGHEST_T60 / LOWEST_T60) / np.log(HIGHEST_FREQUENCY / LOWEST_FREQUENCY)
    return LOWEST_T60 * (frequency / LOWEST_FREQUENCY) ** exponent


def noise_burst(length):
    """One string length of noise with every harmonic at the same level and
    only the phases random. Plain white noise has the same tone on average, but
    by chance about 1 note in 5 would start with a fundamental 10 dB or more
    weaker than its other harmonics."""
    rng = np.random.default_rng(NOISE_SEED)
    num_bins = length // 2 + 1
    spectrum = np.exp(2j * np.pi * rng.uniform(size=num_bins))
    spectrum[0] = 0.0  # no DC offset
    burst = np.fft.irfft(spectrum, n=length)
    return burst / np.max(np.abs(burst))


def allpass_phase_delay(eta, omega):
    """Delay in samples, at angular frequency omega, of the first-order
    allpass A(z) = (eta + z^-1) / (1 + eta z^-1)."""
    z_inv = np.exp(-1j * omega)
    return -np.angle((eta + z_inv) / (1.0 + eta * z_inv)) / omega


def design_loop(frequency, brightness, dispersion, delay_length):
    """Fine-tuning allpass coefficient that makes the loop exactly one period
    long at `frequency`, given a delay line of `delay_length` samples, the
    brightness low-pass and DISPERSION_STAGES allpasses of coefficient
    `dispersion`.

    Returns (eta, a, c) and a function giving the loop's total delay in samples
    at any angular frequency."""
    period = SAMPLE_RATE / frequency
    omega = 2.0 * np.pi * frequency / SAMPLE_RATE
    a, c = lowpass_taps(brightness)
    tuning_delay = period - fixed_delay(omega, a, c, dispersion) - delay_length
    # Tuning allpass coefficient: its delay at the note's frequency is exactly
    # tuning_delay.
    eta = np.sin((1.0 - tuning_delay) * omega / 2.0) / np.sin((1.0 + tuning_delay) * omega / 2.0)

    def loop_delay(w):
        return delay_length + fixed_delay(w, a, c, dispersion) + allpass_phase_delay(eta, w)

    return (eta, a, c), loop_delay


def lowpass_taps(brightness):
    """Brightness low-pass H(z) = a + c z^-1, i.e. brightness * current
    + (1 - brightness) * average(current, previous). Gain 1 at DC."""
    return (1.0 + brightness) / 2.0, (1.0 - brightness) / 2.0


def fixed_delay(omega, a, c, dispersion):
    """Delay in samples of the brightness low-pass and dispersion allpasses."""
    lowpass = np.arctan2(c * np.sin(omega), a + c * np.cos(omega)) / omega
    return lowpass + DISPERSION_STAGES * allpass_phase_delay(dispersion, omega)


def stretch_cents(frequency, loop_delay, harmonic):
    """Cents above harmonic x frequency at which a loop whose delay (samples)
    at angular frequency w is loop_delay(w) rings its `harmonic`th overtone:
    where the loop holds exactly `harmonic` whole periods."""
    nominal = 2.0 * np.pi * frequency * harmonic / SAMPLE_RATE
    ring = bisect(lambda w: w * loop_delay(w) - 2.0 * np.pi * harmonic,
                  nominal, min(1.1 * nominal, 0.999 * np.pi))
    return 1200.0 * np.log2(ring / nominal)


def bisect(function, low, high, iterations=40):
    """x in [low, high] where `function` crosses zero, rising."""
    for _ in range(iterations):
        middle = (low + high) / 2.0
        if function(middle) < 0:
            low = middle
        else:
            high = middle
    return (low + high) / 2.0


# The tuning allpass's own delay varies with frequency, so it stretches or
# squeezes the overtones a little too, by an amount that jumps whenever the
# delay line gains or loses a sample. Allowing it 0.1-1.9 samples (rather than
# the usual one-sample span) gives every note some delay-line length that hits
# the stretch exactly.
TUNING_DELAY_RANGE = (0.1, 1.9)
SCAN_POINTS = 16


@functools.lru_cache(maxsize=None)
def design_dispersion(frequency, brightness):
    """Dispersion allpass coefficient and delay-line length that put
    STRETCH_HARMONIC where STIFFNESS says, with the tuning allpass delay as
    near 1 sample (where it adds no stretch of its own) as possible. More
    negative coefficients stretch more and add delay."""
    target = 1200.0 * np.log2(np.sqrt(1.0 + STIFFNESS * STRETCH_HARMONIC**2))
    period = SAMPLE_RATE / frequency
    omega = 2.0 * np.pi * frequency / SAMPLE_RATE
    a, c = lowpass_taps(brightness)

    def fixed(dispersion):
        return fixed_delay(omega, a, c, dispersion)

    # First, ignoring the tuning allpass's own stretch (as if it were an ideal
    # fractional delay), find roughly which delay-line length is needed.
    def ideal_stretch(dispersion):
        return stretch_cents(
            frequency, lambda w: period - fixed(dispersion) + fixed_delay(w, a, c, dispersion), STRETCH_HARMONIC)

    rough = bisect(lambda d: target - ideal_stretch(d), -0.95, 0.0)
    rough_length = int(period - fixed(rough) - 0.5)

    # Then, for lengths near it, find every coefficient that hits the target
    # exactly with the real tuning allpass. Stretch need not change steadily
    # with the coefficient, so scan for crossings before bisecting.
    solutions = []
    for delay_length in range(rough_length - 2, rough_length + 3):
        def tuning_delay(dispersion):
            return period - fixed(dispersion) - delay_length

        def excess(dispersion):
            return target - stretch_cents(
                frequency, design_loop(frequency, brightness, dispersion, delay_length)[1], STRETCH_HARMONIC)

        # Tuning delay rises with the coefficient.
        low = bisect(lambda d: tuning_delay(d) - TUNING_DELAY_RANGE[0], -0.95, 0.5)
        high = bisect(lambda d: tuning_delay(d) - TUNING_DELAY_RANGE[1], -0.95, 0.5)
        scan = np.linspace(low, high, SCAN_POINTS)
        excesses = [excess(d) for d in scan]
        for left, right, e_left, e_right in zip(scan, scan[1:], excesses, excesses[1:]):
            if (e_left <= 0) != (e_right <= 0):
                sign = 1.0 if e_right > e_left else -1.0
                dispersion = bisect(lambda d: sign * excess(d), left, right)
                solutions.append((abs(tuning_delay(dispersion) - 1.0), dispersion, delay_length))
    _, dispersion, delay_length = min(solutions)
    return dispersion, delay_length


def ring_string(frequency, t60, num_samples, brightness=BRIGHTNESS):
    """
    One ideal string plucked and left to ring (Karplus-Strong), exactly in
    tune, with its fundamental falling 60 dB in `t60` seconds and its
    overtones slightly sharp, like a wire string's.

    The feedback loop is a whole-number delay line, the brightness low-pass
    filter, two dispersion allpasses that stretch the overtones, and a tuning
    allpass that supplies the remaining fraction of a sample so the total
    delay at the note's frequency is exactly SAMPLE_RATE / frequency. Allpass
    filters change timing only, not loudness, so they leave brightness and
    decay alone.
    """
    omega = 2.0 * np.pi * frequency / SAMPLE_RATE
    dispersion, delay_length = design_dispersion(frequency, brightness)
    (eta, a, c), _ = design_loop(frequency, brightness, dispersion, delay_length)

    # Each trip around the loop scales the fundamental by decay * |H|, and the
    # note makes `frequency` trips per second. Choose decay so that after
    # target_t60 seconds the fundamental is down 60 dB (a factor of 10^-3).
    lowpass_gain = np.sqrt(a * a + c * c + 2.0 * a * c * np.cos(omega))
    decay = 10.0 ** (-3.0 / (t60 * frequency)) / lowpass_gain

    # Feedback loop Y = X + L(z) Y with loop filter
    #   L = decay * H(z) * A_tuning(z) * A_dispersion(z)^stages * z^-N = P / Q,
    # so Y = Q / (Q - P) X: one IIR filter.
    loop_numerator = decay * np.array([a, c])
    loop_denominator = np.array([1.0])
    for coefficient in [eta] + [dispersion] * DISPERSION_STAGES:
        loop_numerator = np.convolve(loop_numerator, [coefficient, 1.0])
        loop_denominator = np.convolve(loop_denominator, [1.0, coefficient])
    loop_numerator = np.concatenate([np.zeros(delay_length), loop_numerator])
    loop_denominator = np.pad(loop_denominator, (0, len(loop_numerator) - len(loop_denominator)))
    numerator = loop_denominator
    denominator = loop_denominator - loop_numerator

    # Excite the loop with one delay line of noise (the classic Karplus-Strong
    # initial string contents). The allpasses make the loop a few samples
    # longer than the line, so the burst's evenly spaced harmonics fall just
    # off the note's: some harmonics start much quieter than their neighbours.
    # That unevenness is deliberate; it sounds fuller and more like a real
    # swarmandal than a burst exactly one period long, whose harmonics slope
    # smoothly.
    burst_length = delay_length
    excitation = np.zeros(num_samples)
    pole = np.exp(-2.0 * np.pi * ATTACK_CUTOFF_HZ / SAMPLE_RATE)
    burst = lfilter([1.0 - pole], [1.0, -pole], noise_burst(burst_length))
    excitation[:burst_length] = burst / np.max(np.abs(burst))
    return lfilter(numerator, denominator, excitation)


@functools.lru_cache(maxsize=None)
def room_echo():
    """The room's echo of a click, without the click itself: noise fading
    60 dB over ROOM_RT60_S, scaled to unit energy."""
    rng = np.random.default_rng(ROOM_SEED)
    t = np.arange(int(ROOM_RT60_S * SAMPLE_RATE)) / SAMPLE_RATE
    echo = rng.standard_normal(len(t)) * np.exp(-t * np.log(1000.0) / ROOM_RT60_S)
    echo *= 1.0 - np.exp(-t / ROOM_ONSET_S)
    return echo / np.sqrt(np.sum(echo**2))


def small_room(audio):
    """`audio` as heard in a small room: unchanged, plus the room's echo."""
    return audio + ROOM_LEVEL * fftconvolve(audio, room_echo())[:len(audio)]


def dry_pluck(frequency, brightness=BRIGHTNESS):
    """
    The plucked string before the room: a string at `frequency`, plus a
    quieter copy BEAT_CENTS sharp that beats against it, as a real string's
    two directions of vibration do. The pair is weighted so its centre pitch
    is exactly `frequency`. As long as the note's T60.
    """
    t60 = target_t60(frequency)
    num_samples = int(SAMPLE_RATE * min(t60, MAX_DURATION))
    below = frequency * 2.0 ** (-BEAT_MIX * BEAT_CENTS / 1200.0)
    above = frequency * 2.0 ** ((1.0 - BEAT_MIX) * BEAT_CENTS / 1200.0)
    return ((1.0 - BEAT_MIX) * ring_string(below, t60, num_samples, brightness)
            + BEAT_MIX * ring_string(above, t60, num_samples, brightness))


def karplus_strong_pluck(frequency, brightness=BRIGHTNESS):
    """Generate a swarmandal pluck: the dry pluck heard in a small room, faded
    in and out and normalised."""
    output = small_room(dry_pluck(frequency, brightness))
    num_samples = len(output)

    # Fade in/out to avoid clicks
    fade_in_samples = int(SAMPLE_RATE * 0.01)
    fade_out_samples = int(num_samples * FADE_OUT_FRACTION)
    output[:fade_in_samples] *= np.linspace(0.0, 1.0, fade_in_samples)
    output[-fade_out_samples:] *= np.linspace(1.0, 0.0, fade_out_samples)

    # Normalize
    max_amp = np.max(np.abs(output))
    if max_amp > 0:
        output = output / max_amp * 0.8

    return output


def main():
    """Generate all swarmandal pluck files."""
    output_dir = Path(__file__).parent / "output" / "swarmandal"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Generating swarmandal files in: {output_dir}")
    print(f"Total files: {len(SA_FREQUENCIES)} Sa x {len(SWARS)} swars + {len(SA_FREQUENCIES)} ati-taar Sa = {len(SA_FREQUENCIES) * len(SWARS) + len(SA_FREQUENCIES)}")
    print()

    file_count = 0
    total_files = len(SA_FREQUENCIES) * len(SWARS) + len(SA_FREQUENCIES)

    for sa_name, sa_freq in SA_FREQUENCIES.items():
        for swar_index, (swar_name, swar_ratio) in enumerate(SWARS, start=1):
            file_count += 1
            frequency = sa_freq * swar_ratio
            filename = f"{sa_name}_{swar_index}_{swar_name}.ogg"
            filepath = output_dir / filename

            print(f"[{file_count}/{total_files}] {filename} ({frequency:.2f} Hz)")

            audio_data = karplus_strong_pluck(frequency)
            sf.write(filepath, audio_data, SAMPLE_RATE, format="OGG", subtype="VORBIS")

    # Generate ati-taar Sa (two octaves above)
    for sa_name, sa_freq in SA_FREQUENCIES.items():
        file_count += 1
        frequency = sa_freq * 4.0  # Two octaves up
        filename = f"{sa_name}_S2.ogg"
        filepath = output_dir / filename

        print(f"[{file_count}/{total_files}] {filename} ({frequency:.2f} Hz)")

        audio_data = karplus_strong_pluck(frequency)
        sf.write(filepath, audio_data, SAMPLE_RATE, format="OGG", subtype="VORBIS")

    print(f"\nDone! {total_files} files in {output_dir}")


if __name__ == "__main__":
    main()
