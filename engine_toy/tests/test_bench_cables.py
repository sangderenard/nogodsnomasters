"""A BNC patch cable given its two sockets routes itself."""
import math

import numpy as np
import pytest

import lab_instrument as lab
import oscilloscope_parts as scope
import tone_generator_parts as tone
from bench_cables import PLUG_LENGTH, RELIEF_LENGTH, bnc_cable
from engine_mesh import build_engine_mesh
from hardware_construction import route_length_m


def _ports(doc, offset=(0.0, 0.0, 0.0)):
    out = {}
    for node in doc["nodes"]:
        for p in node.get("ports", ()):
            out[p["identity"]] = {**p, "position": (np.asarray(p["position"]) + offset).tolist()}
    return out


def _stack_offset(lower_doc, upper_doc):
    """Where the upper instrument goes so its stand lands on the lower's seat."""
    seat = next(p for p in _ports(lower_doc).values() if p.get("port_role") == "instrument-seat")
    stand = next(p for p in _ports(upper_doc).values() if p.get("port_role") == "ground-anchor")
    return np.asarray(seat["position"]) - np.asarray(stand["position"])


def test_a_generator_stacked_on_the_scope_patches_into_ch1():
    lower, upper = scope.oscilloscope().build_graph(), tone.tone_generator().build_graph()
    offset = _stack_offset(lower, upper)
    assert offset[1] == pytest.approx(2 * scope.CASE_HALF[1] + lab.FOOT_HEIGHT)
    gen = _ports(upper, offset)
    out = gen["tone-generator.output.centre"]
    ch1 = next(p for p in _ports(lower).values() if p["identity"].endswith("ch1_jack.centre"))
    cable = bnc_cable("patch-1", {**out, "role": out["port_role"]}, {**ch1, "role": ch1["port_role"]},
                      slack_fraction=0.3)
    doc = cable.build_graph()
    run = doc["edges"][0]
    a, b = (np.asarray(p) for p in (run["waypoints"][0], run["waypoints"][-1]))
    stand = PLUG_LENGTH + RELIEF_LENGTH
    # each plug leaves its socket straight out of the panel
    assert a == pytest.approx(np.asarray(out["position"]) + np.asarray(out["direction"]) * stand)
    assert b == pytest.approx(np.asarray(ch1["position"]) + np.array([0, 0, stand]))
    assert run["cable_length_m"] == pytest.approx(math.dist(a, b) * 1.3, rel=1e-9)
    assert run["cable_length_m"] == pytest.approx(route_length_m(run["waypoints"]))
    assert min(p[1] for p in run["waypoints"]) >= 0.0
    assert run["connects"] == [out["identity"], ch1["identity"]]
    visible, _ = build_engine_mesh(doc)
    assert visible.n_triangles > 0

    from light_table_scene import Placement, compose, yaw
    rack = Placement("rack", cable, (29., 1., 12.), yaw(math.pi/2))
    placed = compose([rack])
    mounted = next(e for e in placed["edges"] if e["identity"] == "rack/"+run["identity"])
    expected = np.asarray(run["waypoints"]) @ rack.matrix().T + rack.at_m
    np.testing.assert_allclose(mounted["waypoints"], expected)
    assert route_length_m(mounted["waypoints"]) == pytest.approx(run["cable_length_m"])


def test_a_cable_only_plugs_into_bnc_sockets():
    gen = _ports(tone.tone_generator().build_graph())
    post = gen["tone-generator.ground_chassis_screw.contact"]
    out = gen["tone-generator.output.centre"]
    with pytest.raises(ValueError, match="BNC"):
        bnc_cable("bad", {**out, "role": out["port_role"]}, {**post, "role": post["port_role"]})
