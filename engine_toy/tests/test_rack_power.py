"""The rack's mains: a cord to every inlet, the strip's circuit as its law,
and the inlets' law ports meeting it on the cords."""
from __future__ import annotations

import functools
import sys
from pathlib import Path

import numpy as np
import pytest
import sympy as sp

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import bench_laws  # noqa: E402
import crt_bench  # noqa: E402
import incandescent_law  # noqa: E402
import power_strip_law  # noqa: E402
import rack_power  # noqa: E402
from src.common.tensors.symbolic_linalg import LinearSolve, LinearSolveComponent  # noqa: E402


@functools.lru_cache(maxsize=1)
def _bench():
    return crt_bench.whole_bench()


def _doc():
    return _bench().build_graph()


def _strip_law(doc, power=None, filament_k=None, *, scalar=False):
    """The strip law's outputs at the admittances the inlets' laws publish."""
    power, filament_k = power or {}, filament_k or {}
    values = {**power_strip_law.PARAMS, **rack_power.wire_strip(doc)["law"]["parameters"]}
    nodes = rack_power._inlet_nodes(doc)
    for placement, (k, _run) in rack_power.plugged(doc).items():
        values[f"outlet_{k}_admittance_s"] = (rack_power.inlet_admittance(nodes[placement]["law"],
                                                                          filament_k.get(placement))
                                              if power.get(placement, 1) else 0.0)
    sub = {sp.Symbol(k, real=True): v for k, v in values.items()}
    if scalar:
        return {str(e.lhs): float(e.rhs.subs(sub)) for e in power_strip_law.scalar_mains_law()}
    equations = power_strip_law.stage_laws()["mains"]
    solve = next(iter(equations[0].rhs.atoms(LinearSolve)))
    x = np.linalg.solve(np.array(solve.matrix.subs(sub).tolist(), dtype=float),
                        np.array(solve.rhs.subs(sub).tolist(), dtype=float).ravel())
    component = {c: x[c.index] for e in equations for c in e.rhs.atoms(LinearSolveComponent)}
    return {str(e.lhs): float(e.rhs.xreplace(component).subs(sub)) for e in equations}


def test_every_inlet_is_plugged_into_its_own_outlet_by_a_routed_three_core_cord():
    doc = _doc()
    plugged = rack_power.plugged(doc)
    assert set(plugged) == set(rack_power.inlets(doc)) and len(plugged) == 6   # the speakers are passive
    assert len({k for k, _ in plugged.values()}) == len(plugged)
    for _k, run in plugged.values():
        assert run["transport_domain"] == "electrical"
        assert {c["role"] for c in run["conductors"]} == {"line", "neutral", "protective-earth"}
        assert all(c["resistance_ohm"] > 0.0 for c in run["conductors"])


def test_the_strip_law_solves_the_circuit_the_placed_conductors_make():
    doc = _doc()
    for kwargs in ({}, {"filament_k": {"receiver": 2800.0}}, {"power": {"receiver": 0, "scope": 0}}):
        law = _strip_law(doc, **kwargs)
        assert _strip_law(doc, scalar=True, **kwargs) == pytest.approx(law, rel=1e-10, abs=1e-10)
        reference = rack_power.solve_rack_power(doc, **kwargs)
        assert abs(law["strip_v"] - reference["strip_v"]) < 1e-9
        for r in reference["instruments"].values():
            assert abs(law[f"outlet_{r['outlet']}_v"] - r["inlet_v"]) < 1e-9


def test_the_strip_sags_with_load_and_cold_lamps_draw_an_inrush():
    doc = _doc()
    on = _strip_law(doc)["strip_v"]
    off = _strip_law(doc, power={"receiver": 0})["strip_v"]
    hot = _strip_law(doc, filament_k={"receiver": incandescent_law.PARAMS["lamp_rated_temperature_k"]})["strip_v"]
    assert on < hot < off < power_strip_law.PARAMS["wall_v"]
    inlet = rack_power._inlet_nodes(doc)["receiver"]["law"]
    assert rack_power.inlet_admittance(inlet) > rack_power.inlet_admittance(inlet, 2800.0)


def test_each_cord_carries_its_inlet_and_outlet_law_ports():
    composed = bench_laws.bench_laws(_bench())
    assert not composed["missing"]
    plugged = rack_power.plugged(_doc())
    for placement, (k, _run) in plugged.items():
        cord = [c for c in composed["cables"] if c["cable"] == f"cord_{placement}"]
        assert {"from": f"{placement}__inlet_admittance_s", "to": f"power_strip__outlet_{k}_admittance_s",
                "cable": f"cord_{placement}"} in cord
        assert {"from": f"power_strip__outlet_{k}_v", "to": f"{placement}__mains_inlet_v",
                "cable": f"cord_{placement}", "delay_frames": 1} in cord
    receiver = [s for s in composed["stages"] if s[0] == "receiver"]
    assert receiver.index(("receiver", "mains_inlet_law", "winding")) < receiver.index(
        ("receiver", "incandescent_law", "lamp"))


def test_the_breaker_carries_the_racks_draw_and_its_budget_adds_up():
    # the strip law's current through its breaker is what the outlets' loads
    # draw (to the copper's loss), and the nameplate budget sits well inside
    # the 15 A breaker's 12 A continuous rating
    doc = _doc()
    law = _strip_law(doc)
    drawn = sum(law[f"outlet_{k}_v"] ** 2 * a for k, a in
                ((k, v) for k, v in _admittances(doc).items()))
    assert law["strip_a"] > 0.0 and abs(law["strip_a"] * law["strip_v"] - drawn) / drawn < 0.02
    assert abs(law["breaker_load"] - law["strip_a"] / 15.0) < 1e-12
    budget = rack_power.power_budget(doc)
    assert budget["total_w"] == sum(budget["instruments_w"].values()) and budget["load_fraction"] < 1.0


def _admittances(doc):
    nodes = rack_power._inlet_nodes(doc)
    return {k: rack_power.inlet_admittance(nodes[p]["law"]) for p, (k, _run) in rack_power.plugged(doc).items()}


def test_every_cord_is_moulded_at_both_ends():
    # a C14 plug home on the strip's outlet, a C13 connector home in the inlet
    doc = _doc()
    ids = {n["identity"] for n in doc["nodes"]}
    for name in (f"cord_{p}" for p in rack_power.inlets(doc)):
        assert any(i.endswith(f"{name}.plug_strip") for i in ids) and any(i.endswith(f"{name}.plug_inlet") for i in ids)
    assert any(i.endswith("power-strip.breaker") for i in ids) and any(i.endswith("power-strip.wall_plug") for i in ids)
