"""A tungsten studio head's beam: what its filament gives the set.

The filament itself is incandescent_law (its resistance rising with heat,
its temperature carried as state at the law's dt); this stage reads that
filament's power and temperature and gives the beam:

    light_relative   lumens over rated. Power over rated times the luminous
                     efficacy's climb with temperature, (T / T_rated)^4.3:
                     together lumens ~ V^3.4 at steady state (power ~ V^1.6,
                     T ~ V^0.42), the photometric rule for tungsten
    colour_k         the beam's correlated colour temperature: a halogen
                     filament's CCT follows its temperature within a few
                     per cent, so the filament's own
"""
import sympy as sp

from crt_law_kit import s

import incandescent_law

#: a 650 W, 120 V tungsten-halogen fresnel lamp (ANSI FRK class, 3200 K)
RATED_W, RATED_V, RATED_K = 650.0, 120.0, 3200.0
EFFICACY_EXPONENT = 4.3


def params(rated_w=RATED_W, rated_v=RATED_V):
    hot = rated_v**2 / rated_w
    # a halogen filament's cold resistance is about a fifteenth of its hot
    # one; its heat capacity gives a ~0.2 s thermal time at rated temperature
    tau = 0.2
    slope = 4.0 * rated_w / RATED_K          # dP/dT of a radiating filament near rated
    return {**incandescent_law.PARAMS,
            "lamp_voltage_v": 0.0, "lamp_rated_voltage_v": rated_v,
            "lamp_resistance_cold_ohm": hot / 15.0, "lamp_resistance_hot_ohm": hot,
            "lamp_rated_temperature_k": RATED_K, "lamp_heat_capacity_j_k": tau * slope,
            "lamp_conduction_share": 0.03, "lamp_rated_power_w": rated_w,
            "dt": 0.004}


PARAMS = params()


def stage_laws():
    rated_power = s("lamp_rated_power_w")
    t, rated = s("filament_temperature_k"), s("lamp_rated_temperature_k")
    # the filament's power from its inputs (a row's outputs cannot feed another output in the same step)
    power = s("lamp_voltage_v")**2 / incandescent_law._resistance()
    beam = [sp.Eq(s("light_relative"),
                  sp.Max(0, power) / rated_power * (t / rated)**EFFICACY_EXPONENT, evaluate=False),
            sp.Eq(s("colour_k"), t, evaluate=False)]
    return {**incandescent_law.stage_laws(), "beam": beam}
