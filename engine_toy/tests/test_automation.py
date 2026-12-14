"""Servo'd controls, the automation port, the automator and the synth bench run."""
import numpy as np
import sympy as sp

import automation
import automator_law
import automator_parts
import synth_rack_parts
import tone_generator_parts


def _roles(machine):
    return [p.part_role for p in machine.parts]


def test_every_control_gets_a_servo_and_a_channel_and_the_back_a_de9():
    m = automation.fit(tone_generator_parts.tone_generator())
    ctrls = automation.controls(m)
    assert ctrls and all(c.attributes.get("automation_channel") for c in ctrls)
    assert sorted(c.attributes["automation_channel"] for c in ctrls) == list(range(1, len(ctrls) + 1))
    port = [p for p in m.parts if p.part_role == "automation-port"]
    assert len(port) == 1 and port[0].attributes["protocol"].startswith("Sony 9-pin")
    # the power rocker is never automated
    assert not any(c.attributes.get("control_role") == "power" for c in ctrls)
    # fitting twice changes nothing
    n = len(m.parts)
    assert len(automation.fit(m).parts) == n


def test_an_assembly_names_its_channels_by_insert():
    osc = synth_rack_parts.triple_oscillator(rack=False)
    names = [c["control"] for c in osc.document["automation_channels"]]
    assert len(names) == len(set(names))
    assert "osc_3/knob_coarse" in names


def test_the_automator_is_a_controller_not_controlled():
    m = automator_parts.automator(rack=False)
    assert not any(p.attributes.get("servo") for p in m.parts)
    port = next(p for p in m.parts if p.part_role == "automation-port")
    assert port.attributes["flow"] == "out" and "controller" in port.attributes["protocol"]
    cvs = [p for p in m.parts if p.identity.startswith("automator.cv_") and p.part_role != "label"]
    assert len({p.identity.split(".")[1] for p in cvs}) == automator_law.LANES


def test_lane_target_spans_the_travel_and_the_slew_trimmer_limits_its_speed():
    eqs = {str(e.lhs): e.rhs for e in automator_law.stage_laws()["lanes"]}
    syms = [sp.Symbol(key, real=True) for key in
            ("lane_1_offset", "lane_1_depth", "lane_1_cv", "send_1_value", "lane_1_slew_setting", "dt")]
    target = sp.lambdify(syms, eqs["lane_1_target"])
    nxt = sp.lambdify(syms, eqs["send_1_value_next"])
    assert target(0.5, 1.0, 0.0, 0, 0, 0) == 0.5
    assert target(0.5, 1.0, 5.0, 0, 0, 0) == 1.0 and target(0.5, 1.0, -9.0, 0, 0, 0) == 0.0
    # from 0 toward a full-travel target in 10 ms: the trimmer sets how far it gets
    slow = nxt(0.5, 1.0, 5.0, 0.0, 0.0, 0.01)
    fast = nxt(0.5, 1.0, 5.0, 0.0, 1.0, 0.01)
    assert abs(slow - automator_law.slew_rate(0.0) * 0.01) < 1e-12
    assert abs(fast - automator_law.slew_rate(1.0) * 0.01) < 1e-12 and fast > 50 * slow


def test_the_automator_back_carries_a_recessed_slew_trimmer_a_lane_and_an_id_dip():
    m = automator_parts.automator(rack=False, device_id=5)
    trims = [p for p in m.parts if p.part_role == "control-trimmer"]
    assert len(trims) == automator_law.LANES
    assert all(p.attributes["adjust"] == "screwdriver" and p.attributes["recessed_m"] > 0 for p in trims)
    assert all(p.position[2] < 0 for p in trims)          # on the back
    dip = next(p for p in m.parts if p.part_role == "control-dip")
    assert dip.attributes["control_value"] == 5
    # set-and-forget: never servo'd, even fitted
    automation.fit(m)
    assert not any(p.attributes.get("servo") for p in m.parts)


def test_a_bench_of_servod_machines_still_writes_its_origin(tmp_path):
    """The automation port is a socket with a flow: the origin writer accepts it."""
    import pytest
    pytest.importorskip("src.compiler.machine_product")
    import machine_origin
    import studio_parts
    machine_origin.write_origin(studio_parts.instrument_builders()["crt-bench"](), tmp_path / "origin", [])
    assert (tmp_path / "origin" / "machine-product.json").exists()
