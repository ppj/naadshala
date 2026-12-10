"""The 555 swarmandal notes, shared by the note-list, tuning and sustain tests:
every swar in the mandra, madhya and taar octaves, plus ati-taar Sa."""

from pathlib import Path

from generate_swarmandal_plucks import SA_FREQUENCIES, SWARS

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output" / "swarmandal"

# File-name prefix for each octave, and its multiple of madhya.
OCTAVES = [("mandra_", 0.5), ("", 1.0), ("taar_", 2.0)]


def all_notes():
    """(file stem, target Hz) for all 555 files: 15 Sa x 12 swars x 3
    octaves, plus ati-taar Sa."""
    for sa_name, sa_freq in SA_FREQUENCIES.items():
        for prefix, multiple in OCTAVES:
            for index, (swar, ratio) in enumerate(SWARS, start=1):
                yield f"{sa_name}_{prefix}{index}_{swar}", sa_freq * ratio * multiple
        yield f"{sa_name}_S2", sa_freq * 4.0


NOTES = list(all_notes())
