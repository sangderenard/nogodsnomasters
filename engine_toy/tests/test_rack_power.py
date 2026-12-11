"""The rack's mains: a cord to every inlet, one solved bus."""
from __future__ import annotations

import functools
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import crt_bench  # noqa: E402
import incandescent_law  # noqa: E402
import rack_power  # noqa: E402


@functools.lru_cache(maxsize=1)
def _doc():
    return crt_bench.whole_bench().build_graph()


def test_every_inlet_has_its_own_routed_cord():
    doc = _doc()
    inlets, cords = rack_power.inlets(doc), rack_power.cords(doc)
    assert set(cords) == set(inlets) and len(inlets) == 8
    assert len({c["identity"] for c in cords.values()}) == len(cords)
    for c in cords.values():
        assert c["transport_domain"] == "electrical"
        assert {k["role"] for k in c["conductors"]} == {"line", "neutral", "protective-earth"}
        assert all(k["resistance_ohm"] > 0.0 for k in c["conductors"])


def test_the_bus_sags_with_load_and_a_switched_off_instrument_draws_nothing():
    doc = _doc()
    on = rack_power.solve_rack_power(doc)
    off = rack_power.solve_rack_power(doc, power={"receiver": 0})
    assert on["strip_v"] < off["strip_v"] < rack_power.WALL_V
    assert off["instruments"]["receiver"]["inlet_a"] == 0.0 or abs(off["instruments"]["receiver"]["inlet_a"]) < 1e-9
    assert off["instruments"]["receiver"]["columns"]["lamp_voltage_v"] == 0.0
    # the receiver at its nameplate within a cord's drop of the bus
    receiver = on["instruments"]["receiver"]
    assert 0.0 < receiver["cord_drop_v"] < 0.1


def test_cold_lamps_draw_an_inrush_and_the_winding_follows_the_inlet():
    doc = _doc()
    cold = rack_power.solve_rack_power(doc)["instruments"]["receiver"]
    hot = rack_power.solve_rack_power(
        doc, filament_k={"receiver": incandescent_law.PARAMS["lamp_rated_temperature_k"]})["instruments"]["receiver"]
    assert cold["inlet_a"] > hot["inlet_a"]
    rated = incandescent_law.PARAMS["lamp_rated_voltage_v"]
    for r in (cold, hot):
        assert abs(r["columns"]["lamp_voltage_v"] - r["inlet_v"] * rated / 120.0) < 1e-12
