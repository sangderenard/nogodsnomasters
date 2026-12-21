"""Slow envelope of an S55 high-pressure sodium luminaire.

The spectral shape is Spectral Analyzer's sodium_vapor_hps LightSpec. The
ballast and arc determine its power, while the peanut photocontrol measures
local illuminance. The warm-up and dusk thresholds are engineering estimates.
"""
import sympy as sp

from crt_law_kit import s

# S55 150 W, 55 V arc, 16,000 lm. Venture V90D1435 HX-HPF has a 14 uF
# capacitor and BVS-006-A ignitor. The effective ballast impedance below is
# inferred from the nominal lamp operating point, not a transient winding model.
PARAMS = {
    "dt": 1.0, "supply_v": 0.0, "local_illuminance_lux": 0.0,
    "mean_lux": 0.0, "photocontrol_closed": 0.0, "arc_lit": 0.0,
    "warm_fraction": 0.0, "rated_supply_v": 120.0, "rated_arc_v": 55.0,
    "rated_power_w": 150.0, "rated_lumens": 16000.0,
    "ballast_loss_w": 20.0, "capacitance_f": 14e-6,
    "ignitor_v": 2500.0, "strike_v": 1800.0, "restrike_fraction": .15,
    "dusk_lux": 15.0, "dawn_lux": 45.0, "sensor_tau_s": 30.0,
    "warm_tau_s": 120.0, "cool_tau_s": 90.0,
}


def stage_laws():
    dt = s("dt")
    mean = s("local_illuminance_lux") + (s("mean_lux")-s("local_illuminance_lux"))*sp.exp(-dt/s("sensor_tau_s"))
    closed = sp.Piecewise((1, s("mean_lux") <= s("dusk_lux")),
                          (0, s("mean_lux") >= s("dawn_lux")),
                          (s("photocontrol_closed"), True))
    powered = sp.Piecewise((1, s("supply_v") >= .85*s("rated_supply_v")), (0, True))*s("photocontrol_closed")
    strike = sp.Piecewise((1, sp.And(s("ignitor_v")*s("supply_v")/s("rated_supply_v") >= s("strike_v"),
                                   s("warm_fraction") <= s("restrike_fraction"))), (0, True))
    lit = s("powered")*sp.Max(s("arc_lit"), strike)
    voltage = s("rated_arc_v")*(.6+.4*s("warm_fraction"))
    impedance = sp.sqrt(s("rated_supply_v")**2-s("rated_arc_v")**2)/(s("rated_power_w")/s("rated_arc_v"))
    current = s("arc_lit")*sp.sqrt(sp.Max(0, s("supply_v")**2-voltage**2))/impedance
    warm = s("arc_lit")+(s("warm_fraction")-s("arc_lit"))*sp.exp(-dt/sp.Piecewise((s("warm_tau_s"), s("arc_lit")>0), (s("cool_tau_s"), True)))
    relative = s("arc_power_w")/s("rated_power_w")*s("warm_fraction")
    # The native row ABI exposes separate next-state columns. Their feeds
    # return to the corresponding state fields between stages.
    eq = lambda name, expr: sp.Eq(s(name), expr, evaluate=False)
    return {
        "sensor": [eq("mean_lux_next", mean)],
        "relay": [eq("photocontrol_closed_next", closed)],
        "supply": [eq("powered", powered)],
        "ignition": [eq("arc_lit_next", lit)],
        "discharge": [eq("arc_current_a", current), eq("arc_power_w", voltage*current),
                      eq("capacitor_current_a", 2*sp.pi*60*s("capacitance_f")*s("supply_v")*s("powered")),
                      eq("warm_fraction_next", warm)],
        "beam": [eq("light_relative", relative), eq("lumens", s("rated_lumens")*relative),
                 eq("input_power_w", s("arc_power_w")+s("powered")*s("ballast_loss_w"))],
    }


def step_equations():
    """Compose the existing serial stages into a single native transition."""
    latest = {}
    result = []
    for equations in stage_laws().values():
        stage = [sp.Eq(eq.lhs, eq.rhs.xreplace(latest), evaluate=False) for eq in equations]
        result.extend(stage)
        for equation in stage:
            name = str(equation.lhs).removesuffix("_next")
            latest[s(name)] = equation.rhs
    return result
