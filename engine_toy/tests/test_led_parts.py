"""The lit parts: LEDs, bar meters, illuminated buttons, their machines and
their laws."""
import math

import pytest

import fasteners
import led_meter_law
import led_parts
import signal_router_law
import studio_materials
from crt_law_kit import s


def _law(module, stage):
    return {str(eq.lhs): eq.rhs for eq in module.stage_laws()[stage]}


def _eval(law, name, values):
    return float(law[name].subs({s(k): v for k, v in values.items()}))


def _nodes(machine):
    return machine.build_graph()["nodes"]


@pytest.mark.parametrize("key", sorted(led_parts.LED_PARTS))
def test_every_lit_machine_builds_and_its_lenses_reach_a_studio_emitter(key):
    nodes = _nodes(led_parts.LED_PARTS[key]())
    lit = [n for n in nodes if n.get("part_role") == "indicator"]
    assert lit
    for n in lit:
        assert n["indicator"]["column"]
        assert studio_materials.BRIDGE[n["material"]]["studio"].startswith("rack_l")


def test_meter_segments_climb_through_green_amber_red():
    nodes = _nodes(led_parts.led_meter())
    for c in ("left", "right"):
        segs = sorted((n for n in nodes if n.get("indicator", {}).get("column") == f"meter_{c}_db"),
                      key=lambda n: n["reference_position"][0])
        db = [n["indicator"]["threshold"] for n in segs]
        assert db == sorted(db) and len(db) == len(led_parts.METER_SCALE)
        colours = [n["material"] for n in segs]
        for d, m in zip(db, colours):
            assert m == ("led-lens-red" if d >= 0 else "led-lens-amber" if d >= -6 else "led-lens-green")


def test_router_buttons_are_a_radio_row_on_route():
    nodes = _nodes(led_parts.signal_router())
    windows = sorted((n for n in nodes if n.get("indicator", {}).get("column") == "route"),
                     key=lambda n: n["reference_position"][0])
    assert len(windows) == signal_router_law.INPUTS
    for k, n in enumerate(windows):
        assert n["indicator"]["threshold"] < k < n["indicator"]["below"]
    buttons = sorted((n for n in nodes if n.get("law_column") == "route"),
                     key=lambda n: n["reference_position"][0])
    assert [b["control_value"] for b in buttons] == list(range(signal_router_law.INPUTS))


def test_ppm_attacks_fast_and_falls_twenty_db_in_its_fall_time():
    law = _law(led_meter_law, "ppm")
    v = {**led_meter_law.PARAMS, "dt": 1 / 48000}
    env = 0.0
    for _ in range(int(0.05 * 48000 / 50)):   # 50 ms at a coarse step
        env = _eval(law, "ppm_left_next", {**v, "dt": 50 / 48000, "in_left": 1.228, "ppm_left": env})
    # five attack times in: within 0.1 dB of the input (a PPM's 10 ms
    # integration reads a 10 ms burst about 1 dB low, by design)
    assert _eval(law, "meter_left_db", {**v, "ppm_left": env}) == pytest.approx(0.0, abs=0.1)
    t, dt = 0.0, 0.001
    while t < led_meter_law.FALL_20DB_S:
        env = _eval(law, "ppm_left_next", {**v, "dt": dt, "in_left": 0.0, "ppm_left": env})
        t += dt
    assert _eval(law, "meter_left_db", {**v, "ppm_left": env}) == pytest.approx(-20.0, abs=0.2)
    assert _eval(law, "meter_left_db", {**v, "ppm_left": 0.0}) == led_meter_law.FLOOR_DB


def test_router_passes_the_routed_input_and_holds_clip():
    law = _law(signal_router_law, "router")
    v = {**signal_router_law.PARAMS, "dt": 0.001, **{f"in_{k}": 0.1 * (k + 1) for k in range(8)}}
    for k in range(8):
        assert _eval(law, "out", {**v, "route": k}) == pytest.approx(0.1 * (k + 1))
    assert _eval(law, "clip_3_next", {**v, "in_3": 9.6}) == signal_router_law.CLIP_HOLD_S
    assert _eval(law, "clip_3_next", {**v, "clip_3": 0.2}) == pytest.approx(0.199)
    assert _eval(law, "clip_3_next", {**v, "clip_3": 0.0}) == 0.0
    sig = _eval(law, "sig_2_db", {**v, "sig_2": 1.0})
    assert sig == pytest.approx(-20.0)
    assert _eval(law, "out_db", {**v, "route": 2, "sig_2": 1.0}) == pytest.approx(sig)


def test_light_detail_is_idempotent_and_keeps_every_indicator():
    doc = led_parts.signal_router().build_graph()
    once = fasteners.detailed(doc)
    twice = fasteners.detailed(once)
    assert len(once["nodes"]) == len(twice["nodes"]) > len(doc["nodes"])
    ids = lambda d: {n["identity"] for n in d["nodes"] if n.get("part_role") == "indicator"}
    assert ids(doc) == ids(once)


def test_light_groups_reach_the_obj_under_each_placement():
    import machine_obj
    import studio_parts
    entry = studio_parts.studio_part("led-meter", led_parts.led_meter())
    obj, _ = machine_obj.part_obj(entry)
    groups = {line[len("g light:"):] for line in obj.splitlines() if line.startswith("g light:")}
    assert groups == {f"led-meter.ladder_{c}:{z}" for c in ("left", "right") for z in ("green", "amber", "red")}


def test_a_button_is_one_light_group_cap_crown_and_window():
    doc = fasteners.detailed(led_parts.signal_router().build_graph())
    members = [n for n in doc["nodes"] if n.get("light_group") == "signal-router.button_select_0"]
    assert {n["identity"].rsplit(".", 1)[1] for n in members} == {"button_select_0", "lamp_select_0", "crown"}
    assert len({n["material"] for n in members}) == 1


def test_case_off_lifts_the_covers_and_shares_the_air():
    import lab_instrument
    doc = fasteners.detailed(led_parts.signal_router().build_graph())
    assert lab_instrument.case_state(doc) == {"": "closed"}
    opened = lab_instrument.case_open(doc)
    assert lab_instrument.case_state(opened) == {"": "open"}
    left = {n["identity"] for n in opened["nodes"]}
    assert not any(n.get("hull") in lab_instrument.COVER_HULLS for n in opened["nodes"])
    assert not any(".back_screw_" in i for i in left)
    assert {"signal-router.front_panel", "signal-router.back_panel", "signal-router.case"} <= left
    assert next(n for n in opened["nodes"] if n.get("hull") == "bottom-pan")["air_volume"] == "shared"
    for e in opened["edges"]:
        assert e["a"] in left and e["b"] in left
    assert lab_instrument.case_open(opened)["nodes"] == opened["nodes"]


def test_no_rear_bnc_lands_in_the_mains_end():
    import synth_rack_parts as srp
    builders = {**srp.SYNTH_RACK_PARTS, **led_parts.LED_PARTS}
    checked = 0
    for key, build in builders.items():
        nodes = build().build_graph()["nodes"]
        unit = lambda n: n["identity"].rsplit("/", 1)[0] if "/" in n["identity"] else ""
        ends = [n for n in nodes if n.get("part_role") in srp.POWER_END_ROLES]
        jacks = [n for n in nodes if n.get("part_role") == "bnc-jack"]
        for j in jacks:
            for e in ends:
                if unit(j) != unit(e) or abs(j["reference_position"][2] - e["reference_position"][2]) > 0.02:
                    continue   # another unit's, or not on the same back
                checked += 1
                gap = (abs(j["reference_position"][0] - e["reference_position"][0])
                       - j["body_half_extent_m"][0] - e["body_half_extent_m"][0])
                assert gap > 0.003, (key, j["identity"], e["identity"], gap)
    assert checked
