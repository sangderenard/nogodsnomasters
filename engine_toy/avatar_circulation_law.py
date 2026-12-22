"""Normalized fictional avatar circulation, using the existing fluid transport law."""
from pathlib import Path
import sys
import sympy as sp
from fluid_circuit_laws import hagen_poiseuille_mass_flow_kg_s


def circulation_equations():
    (volume_a, volume_b, capacity_a, capacity_b, pump_head, radius, length,
     step_seconds, one_way, system_volume, core_volume, core_capacity,
     pressure_threshold, viscosity) = sp.symbols(
        "volume_a volume_b capacity_a capacity_b pump_head radius length "
        "step_seconds one_way system_volume core_volume core_capacity pressure_threshold viscosity")
    flow = hagen_poiseuille_mass_flow_kg_s(volume_a / capacity_a + pump_head,
                                           volume_b / capacity_b, radius, length, viscosity, 1)
    transfer = step_seconds * sp.Piecewise((sp.Max(0, flow), one_way > 0), (flow, True))
    pressure = sp.Min(sp.Max(0, system_volume), sp.Max(0, core_volume / core_capacity))
    return [sp.Eq(sp.Symbol("transfer"), transfer),
            sp.Eq(sp.Symbol("system_pressure"), pressure),
            sp.Eq(sp.Symbol("is_unconscious"), sp.Piecewise((1, pressure < pressure_threshold), (0, True)))]


def compile_law(destination):
    root = str(Path(__file__).resolve().parents[1] / "turing")
    if root not in sys.path:
        sys.path.insert(0, root)
    from tools.build_law_nodus_row import build
    equations = circulation_equations()
    inputs = sorted({str(symbol) for eq in equations for symbol in eq.rhs.free_symbols})
    return build("avatar_circulation", equations, {}, inputs, {}, Path(destination), batch=64)
