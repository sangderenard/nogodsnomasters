"""The receiver's two illuminated meters and the fascia openings they sit in."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import amplifier_parts
from mesh_primitives import rounded_rect_loft_mesh


def _face_area(hole):
    profile = [[0.0, 0.0], [0.0, 0.0]]
    v, _n = rounded_rect_loft_mesh([0, 0, 0], [0, 0, 1], [1, 0, 0], 0.12, 0.03, 0.003, profile,
                                   cap=True, hole=hole)
    t = v.reshape(-1, 3, 3)
    return sum(0.5 * np.linalg.norm(np.cross(a[1] - a[0], a[2] - a[0])) for a in t)


def test_several_openings_each_take_their_area_out_of_the_face():
    plate = _face_area([0, 0, 1e-6, 1e-6, 0])
    one = _face_area([-0.05, 0, 0.02, 0.01, 0.0])
    two = _face_area([[-0.05, 0, 0.02, 0.01, 0.0], [0.05, 0, 0.02, 0.01, 0.0]])
    assert abs((plate - one) - 0.0008) < 1e-9
    assert abs((plate - two) - 0.0016) < 1e-9


def test_both_meters_are_seated_inserts_sharing_one_lamp_law():
    graph = amplifier_parts.amplifier(needle_left=0.2, needle_right=0.7).build_graph()
    nodes = graph["nodes"]
    dials = {n["identity"]: n["meter"]["column"] for n in nodes if n.get("meter")}
    assert sorted(dials.values()) == ["needle_left", "needle_right"]
    assert all(i.split("/")[0] in ("meter_left", "meter_right") for i in dials)
    lamps = [n["identity"] for n in nodes if (n.get("law") or {}).get("module") == "incandescent_law"]
    assert len(lamps) == 1 and lamps[0].startswith("meter_left/")
    fascia = next(n for n in nodes if n["identity"].endswith(".fascia"))
    assert len(fascia["loft_hole_m"]) == 2
