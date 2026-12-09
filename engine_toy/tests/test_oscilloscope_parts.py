"""The CRT oscilloscope Machine: drawn from its law, every stage owned once."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import crt_scope_panel as panel  # noqa: E402
import oscilloscope_parts as scope  # noqa: E402
import signal_ports  # noqa: E402
import studio_parts  # noqa: E402

LAW_STAGES = ("crt_timebase", "crt_amplifiers", "crt_supply", "crt_optics", "crt_y_plates",
              "crt_x_plates", "crt_yoke_field", "crt_yoke_entry", "crt_yoke_turn",
              "crt_yoke_solve", "crt_yoke_exit", "crt_flight", "crt_hit", "crt_landing",
              "crt_aluminium", "crt_spot", "crt_texel", "crt_phosphor")


@pytest.fixture(scope="module")
def graph():
    return scope.oscilloscope().build_graph()


def _node(graph, identity):
    return next(n for n in graph["nodes"] if n["identity"] == identity)


def test_every_law_stage_is_run_by_exactly_one_part(graph):
    # crt_scope_law builds its SymPy system on import; the stage names are
    # pinned here so the parts test does not need it
    owned = {}
    for n in graph["nodes"]:
        law = n.get("law")
        if law:
            for stage in law["stages"]:
                assert (law["module"], stage) not in owned, stage
                owned[(law["module"], stage)] = n["identity"]
    assert {s for m, s in owned if m == "crt_scope_law"} == set(LAW_STAGES)
    assert {s for m, s in owned if m == "crt_yoke_driver"} == set(scope.YOKE_DRIVER_STAGES)


def test_tube_is_drawn_from_the_law_parameters(graph):
    p = panel.PARAMS
    face = _node(graph, "oscilloscope.tube.faceplate")
    yoke = _node(graph, "oscilloscope.yoke")
    neck = _node(graph, "oscilloscope.tube.neck")
    gun = _node(graph, "oscilloscope.tube.gun")
    # law z differences survive the placement exactly
    face_z = face["reference_position"][2] - 0.5 * face["drum_length_m"]
    yoke_z = yoke["reference_position"][2] - 0.5 * yoke["thickness_m"]
    cathode_z = gun["reference_position"][2] - 0.5 * gun["drum_length_m"]
    assert face_z - cathode_z == pytest.approx(p["screen_z"], abs=1e-12)
    assert yoke_z - cathode_z == pytest.approx(p["yoke_z"], abs=1e-12)
    assert face["drum_length_m"] == pytest.approx(p["faceplate_thickness"])
    assert neck["drum_radius_m"] == pytest.approx(p["neck_radius"])
    assert (yoke["inner_radius_m"], yoke["outer_radius_m"], yoke["thickness_m"]) == \
        pytest.approx((p["yoke_radius"], p["ferrite_radius"], p["yoke_length"]))
    assert face["screen"]["radius_of_curvature_m"] == p["faceplate_radius"]
    for key, axis in (("y_plates", 1), ("x_plates", 0)):
        a = _node(graph, f"oscilloscope.tube.{key}_minus")
        b = _node(graph, f"oscilloscope.tube.{key}_plus")
        inner = (b["reference_position"][axis] - b["body_half_extent_m"][axis]) - \
                (a["reference_position"][axis] + a["body_half_extent_m"][axis])
        assert inner == pytest.approx(p[key[0] + "_plate_gap"], abs=1e-12)


def test_one_knob_per_launcher_control(graph):
    knobs = {n["control_role"]: n for n in graph["nodes"] if n.get("part_role") == "control-knob"}
    assert list(knobs) == [c[0] for c in panel.CONTROLS]
    for name, knob in knobs.items():
        assert knob["law_column"] == (name if name in panel.PARAMS else None)


def test_probe_jack_feeds_the_amplifier_signal_column(graph):
    (jack,) = signal_ports.signal_jacks(graph)
    assert jack["device_part"] == "oscilloscope.amplifier_board"
    assert jack["device_input"] == "signal"
    assert "crt_amplifiers" in _node(graph, jack["device_part"])["law"]["stages"]


def test_scope_is_a_studio_instrument_not_an_optic():
    catalog = studio_parts.studio_part_catalog()
    (entry,) = catalog["instruments"]
    assert entry["key"] == "crt-oscilloscope"
    assert entry["key"] not in {p["key"] for p in catalog["parts"]}
    t = entry["triangles"]
    assert len(t["vertices_m"]) == 9 * len(t["body"])
    screens = [b for b in entry["bodies"] if b.get("screen")]
    assert [b["identity"] for b in screens] == ["oscilloscope.tube.faceplate"]
    drawn = set(t["body"])
    assert all(i in drawn for i, b in enumerate(entry["bodies"]) if b["role"] == "control-knob")
    v = np.asarray(t["vertices_m"]).reshape(-1, 3)
    assert v[:, 1].min() == pytest.approx(0.0, abs=1e-9)
