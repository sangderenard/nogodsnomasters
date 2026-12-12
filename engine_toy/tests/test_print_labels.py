"""The tiny print's font prints text as written, and a label region on a top face gets its legend there."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import light_table_parts as ltp  # noqa: E402
import print_labels as pl  # noqa: E402


def test_lowercase_prints_as_written():
    assert all(c in pl.FONT for c in "abcdefghijklmnopqrstuvwxyz")
    z, Z = pl.bitmap("z"), pl.bitmap("Z")
    assert not np.array_equal(z, Z)
    assert np.array_equal(pl.bitmap("10 MHz")[:, -7:], z[:, -7:])   # "Hz" keeps its lowercase z
    assert np.array_equal(pl.bitmap("é"), pl.bitmap("?"))           # a missing glyph prints as '?'


def test_a_top_face_label_lies_on_the_top_face():
    doc = pl.printed(ltp.convenience_pot(.35).build_graph())
    legend = next(n for n in doc["nodes"] if n["identity"].endswith(".legend"))
    knob = next(n for n in doc["nodes"] if n["identity"] == "light_table.pot.knob")
    region = knob["label_region"]
    assert abs(legend["reference_position"][1] - region["center_m"][1]) < 1e-3
