"""The light table's drive as a law (light_table_drive_law): the same circuit
the settled reference solve (light_table_scene.programmed_steady_gains) builds,
with the placed cables' copper written into its parameters (wire_drive); and
the table's controls on the machine page's knob contract."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import sympy as sp

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import light_table_drive_law as drive  # noqa: E402
import light_table_parts as ltp  # noqa: E402
import light_table_scene as lts  # noqa: E402
from src.common.tensors.symbolic_linalg import LinearSolve, LinearSolveComponent  # noqa: E402

EQUATIONS = drive.stage_laws()["drive"]


def law(doc, pot_fractions, remote=None):
    """The law's outputs at the parameters wire_drive writes from `doc`."""
    values = {**drive.PARAMS, **lts.wire_drive(doc, pot_fractions, remote)["law"]["parameters"]}
    sub = {sp.Symbol(k, real=True): v for k, v in values.items()}
    solve = next(iter(EQUATIONS[0].rhs.atoms(LinearSolve)))
    x = np.linalg.solve(np.array(solve.matrix.subs(sub).tolist(), dtype=float),
                        np.array(solve.rhs.subs(sub).tolist(), dtype=float).ravel())
    component = {c: x[c.index] for e in EQUATIONS for c in e.rhs.atoms(LinearSolveComponent)}
    return {str(e.lhs): float(e.rhs.xreplace(component).subs(sub)) for e in EQUATIONS}


def agree(doc, pot_fractions, remote=None):
    currents, gains = lts.programmed_steady_gains(doc, pot_fractions, remote)
    outputs = law(doc, pot_fractions, remote)
    for channel in doc["programmed_lasers"]:
        assert abs(outputs[f"laser_{channel}_current_a"] - currents[channel]) < 1e-9
        assert abs(outputs[f"laser_{channel}_gain"] - gains[channel]) < 1e-9
    return outputs


def two_lasers(supply=None):
    return [lts.Placement("supply", supply or ltp.bench_supply(), (-0.5, 1, 0)),
            lts.Placement("programmer", ltp.stage_programmer(), (0.5, 1, 0)),
            lts.Placement("green", ltp.laser_module(), (0, 1, 1)),
            lts.Placement("violet", ltp.laser_module(profile="laser_405nm_violet"), (0.25, 1, 1))]


def test_the_law_is_the_settled_drive_circuit_with_shared_feed():
    doc = lts.compose_programmed_lasers(two_lasers(), {0: "green", 1: "violet"}, floor_y_m=0)
    both = agree(doc, {0: 1.0, 1: 0.5})
    one = agree(doc, {0: 0.0, 1: 0.5})
    assert one["laser_0_gain"] == 0.0 and one["laser_1_gain"] > both["laser_1_gain"]
    # channels with no lead carry nothing
    assert abs(both["laser_2_current_a"]) < 1e-12 and abs(both["laser_3_current_a"]) < 1e-12


def test_the_remote_pot_divides_the_channel_setting():
    placements = [lts.Placement("supply", ltp.bench_supply(), (-.5, 1, 0)),
                  lts.Placement("programmer", ltp.stage_programmer(1), (.5, 1, 0)),
                  lts.Placement("green", ltp.laser_module(), (0, 1, 1)),
                  lts.Placement("trim", ltp.convenience_pot(.35), (.2, 1, .4))]
    doc = lts.compose_programmed_lasers(placements, {0: "green"}, pot_channels={0: "trim"}, floor_y_m=0)
    placed = agree(doc, {0: 1.0})
    turned = agree(doc, {0: 1.0}, {0: .7})
    assert .34 < placed["laser_0_gain"] < .36 and .69 < turned["laser_0_gain"] < .71


def test_the_supply_switch_turns_every_channel_off():
    doc = lts.compose_programmed_lasers(two_lasers(ltp.bench_supply(output_enabled=False)),
                                        {0: "green", 1: "violet"}, floor_y_m=0)
    off = agree(doc, {0: 1.0, 1: 1.0})
    assert off["laser_0_gain"] == 0.0 == off["laser_1_gain"]


def test_the_table_controls_are_on_the_knob_contract():
    import machine_obj
    import studio_parts
    for key, machine in (("convenience-pot", ltp.convenience_pot(.35)), ("stage-programmer", ltp.stage_programmer()),
                         ("bench-supply", ltp.bench_supply())):
        regions = machine_obj.part_regions(studio_parts.studio_part(key, machine))
        controls = [r for r in regions if r["role"] == "control"]
        assert controls and all(r.get("setting") for r in controls), key
        for label in (r for r in regions if r["role"] == "label"):
            # a top-mounted control's label lies flat on the face it sits on
            assert len({round(p[1], 9) for p in label["points_m"]}) == 1, key
            assert label["normal_m"] == [0.0, 1.0, 0.0]
    pot = next(r for r in machine_obj.part_regions(studio_parts.studio_part("convenience-pot", ltp.convenience_pot(.35)))
               if r["role"] == "control")
    assert pot["setting"] == "pot_fraction" and abs(pot["pointer_angle_deg"] + 45.0) < 1e-9


def test_the_supply_holds_its_current_limit():
    """Below the draw, the supply is constant voltage; set under it, the whole network scales to the limit."""
    p = dict(drive.PARAMS, laser_0_fitted=1.0, laser_1_fitted=1.0)

    def solve(**kw):
        sub = {sp.Symbol(k, real=True): v for k, v in dict(p, **kw).items()}
        ls = next(iter(EQUATIONS[0].rhs.atoms(LinearSolve)))
        x = np.linalg.solve(np.array(ls.matrix.subs(sub).tolist(), dtype=float),
                            np.array(ls.rhs.subs(sub).tolist(), dtype=float).ravel())
        component = {c: x[c.index] for e in EQUATIONS for c in e.rhs.atoms(LinearSolveComponent)}
        return {str(e.lhs): float(e.rhs.xreplace(component).subs(sub)) for e in EQUATIONS}
    free = solve()
    assert free["supply_cv"] == 1.0 and free["supply_cc"] == 0.0
    limit = 0.5 * free["supply_amps_out"]
    held = solve(current_limit=limit)
    assert abs(held["supply_amps_out"] - limit) < 1e-9 and held["supply_cc"] == 1.0 and held["supply_cv"] == 0.0
    assert abs(held["laser_0_current_a"] - 0.5 * free["laser_0_current_a"]) < 1e-9
    assert abs(held["supply_volts_out"] - 0.5 * free["supply_volts_out"]) < 1e-9
