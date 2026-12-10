"""The generator makes a file for every swarmandal string at its own pitch,
so the apps never need to pitch-shift one octave's file into another."""

import pytest

from generate_swarmandal_plucks import swarmandal_notes
from notes import NOTES


def test_generator_makes_all_555_notes():
    assert len(swarmandal_notes()) == 555


def test_generator_makes_exactly_the_expected_notes():
    generated = dict(swarmandal_notes())

    assert generated.keys() == dict(NOTES).keys()
    for stem, frequency in NOTES:
        assert generated[stem] == pytest.approx(frequency), stem


# Hand-written, independent of both note tables.
@pytest.mark.parametrize(
    "stem,frequency",
    [
        ("gs2_mandra_1_S", 51.915),  # lowest note: 103.83 / 2
        ("c3_mandra_8_P", 98.1075),  # 130.81 x 3/2 / 2
        ("c3_1_S", 130.81),  # madhya names are unchanged
        ("c3_taar_1_S", 261.62),
        ("c3_taar_12_N", 490.5375),  # 130.81 x 15/8 x 2
        ("as3_taar_12_N", 874.05),  # highest swar: 233.08 x 15/8 x 2
        ("c3_S2", 523.24),  # ati-taar Sa name is unchanged
    ],
)
def test_generator_names_and_pitches_match_hand_written_examples(stem, frequency):
    assert dict(swarmandal_notes())[stem] == pytest.approx(frequency)
