"""Rack form, the rack, the amplifier's meters and the rear power switch."""
import math

import pytest

import amplifier_parts
import crt_amplifier
import half_width_parts as half
import lab_instrument as lab
import rack_parts
import tone_generator_parts as tone


def _front(m):
    return next(p for p in m.parts if p.attributes.get("hull") == "front-panel")


def test_rack_form_fewest_units_no_feet_and_two_ears():
    m = tone.tone_generator({})
    front = _front(m)
    rack = front.attributes["rack"]
    assert rack["units"] == 2 and rack["width"] == 1.0
    assert front.attributes["loft_half_m"] == [pytest.approx(0.2413), pytest.approx(0.5 * (2 * lab.RACK_U - lab.RACK_CLEARANCE))]
    assert not [p for p in m.parts if p.part_role == "foot"]
    roles = [q.role for p in m.parts for q in p.ports]
    assert "ground-anchor" not in roles and "instrument-seat" not in roles
    ears = [q for q in front.ports if q.role == "rack-ear"]
    assert sorted(round(float(q.position[0]), 5) for q in ears) == [-0.23255, 0.23255]


def test_half_rack_has_one_ear_on_its_side_and_meets_at_the_centre_line():
    left = _front(half.ab_switch({"width": 0.5, "side": "left"}))
    ears = [q for q in left.ports if q.role == "rack-ear"]
    assert len(ears) == 1
    centre = left.attributes["rack"]["origin_m"][0]
    inner_edge = left.position[0] + left.half_extent_m[0]
    assert inner_edge == pytest.approx(centre - 0.5 * lab.HALF_RACK_GAP)
    assert float(ears[0].position[0]) == pytest.approx(centre - 0.5 * lab.RACK_HOLE_SPAN)


def test_rack_form_refuses_too_few_units_and_a_half_panel_without_a_side():
    with pytest.raises(ValueError, match="holds"):
        tone.tone_generator({"units": 1})
    with pytest.raises(ValueError, match="side"):
        tone.tone_generator({"width": 0.5})


def test_rack_rails_have_a_mount_per_unit_and_slots_climb_by_units():
    m = rack_parts.equipment_rack(4)
    mounts = [q for p in m.parts for q in p.ports if q.role == "rack-rail"]
    assert len(mounts) == 8
    assert rack_parts.slot(3)[1] - rack_parts.slot(0)[1] == pytest.approx(3 * lab.RACK_U)


def test_every_powered_unit_has_a_rear_rocker_on_power():
    for m in (tone.tone_generator(), half.stereo_sampler(), amplifier_parts.amplifier()):
        # read from its graph: a machine assembled of others (the amplifier and its meters) has no part list
        rocker = [n for n in m.build_graph()["nodes"] if n.get("power_switch")]
        assert len(rocker) == 1
        a = rocker[0]
        assert a["setting"] == "power" and a["control_positions"] == ["OFF", "ON"]
        assert a["face_normal"] == [0.0, 0.0, -1.0]


def test_amplifier_is_two_units_and_its_meter_reads_zero_vu_at_its_mark():
    front = [n for n in amplifier_parts.amplifier({}).build_graph()["nodes"] if n.get("hull") == "front-panel"]
    assert len(front) == 1 and front[0]["rack"]["units"] == 2
    # the law's needle, stepped by hand with a 0 VU sine: it settles on 0 VU
    p = crt_amplifier.PARAMS
    zero = float(crt_amplifier.VU_ZERO)
    mean = 2 * math.sqrt(2) / math.pi
    dt, n, v = 1 / 48000, 0.0, 0.0
    w, z, ref = p["vu_omega"], p["vu_damping"], p["vu_reference"]
    for k in range(int(1.0 / dt)):
        x = ref * math.sqrt(2) * math.sin(2 * math.pi * 1000 * k * dt)
        v += dt * (w * w * (abs(x) * zero / (mean * ref) - n) - 2 * z * w * v)
        n = min(1.05, max(0.0, n + dt * v))
    assert n == pytest.approx(zero, rel=0.01)
