"""The 195 swarmandal notes, shared by the tuning and sustain tests."""

from pathlib import Path

from generate_swarmandal_plucks import SA_FREQUENCIES, SWARS

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output" / "swarmandal"


def all_notes():
    """(file stem, target Hz) for all 195 files: 15 Sa x 12 swars + ati-taar Sa."""
    for sa_name, sa_freq in SA_FREQUENCIES.items():
        for index, (swar, ratio) in enumerate(SWARS, start=1):
            yield f"{sa_name}_{index}_{swar}", sa_freq * ratio
        yield f"{sa_name}_S2", sa_freq * 4.0


NOTES = list(all_notes())
