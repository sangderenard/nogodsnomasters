"""The tiny print's font prints text as written, and a label region on a top face gets its legend there."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import light_table_parts as ltp  # noqa: E402
import print_labels as pl  # noqa: E402
from light_table_scene import Placement, compose  # noqa: E402
from ups_parts import ups  # noqa: E402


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


def test_reference_designator_stays_on_its_placed_board():
    nodes = []
    for rack, board_y in (("rack_a", 0.2), ("rack_b", 0.8)):
        nodes.append({"identity": f"{rack}/unit.board", "part_role": "circuit-board", "board": "control",
                      "reference_position": [0.0, board_y, 0.0], "body_half_extent_m": [0.05, 0.001, 0.05]})
        nodes.append({"identity": f"{rack}/unit.pin", "reference_position": [0.0, board_y + 0.004, 0.0],
                      "body_half_extent_m": [0.002, 0.002, 0.002], "circuit": {"board": "control", "ref": "J1"}})
    prints = {part.identity: part for _, part in pl._decals({"nodes": nodes})}
    for rack, board_y in (("rack_a", 0.2), ("rack_b", 0.8)):
        assert np.isclose(prints[f"{rack}/unit.pin.refdes"].position[1], board_y + 0.00104)


def test_ups_readout_legend_moves_with_the_rack():
    machine = ups("ups-1000-lfp")
    original = next(n for n in machine.build_graph()["nodes"] if n.get("control_label") == "INPUT V")
    offset = np.array([3.0, 0.20, 0.50])
    placed = pl.printed(compose([Placement("rack", machine, tuple(offset))]))
    legend = next(n for n in placed["nodes"] if n["identity"] == f"rack/{original['identity']}.legend")
    expected = offset + original["label_region"]["centre"] + np.array([0.0, 0.0, 0.0003])
    assert np.allclose(legend["reference_position"], expected)
