"""Current-driven tungsten filament for the receiver's lighted meter.

The lamp's provisional rated values are parameters. Its rated voltage and hot
resistance establish rated power; heat loss balances that power at rated
temperature. The loss is radiation (T^4) and conduction through the leads and
supports (linear in T - ambient): `lamp_conduction_share` is conduction's share
of the loss at rated temperature. Radiation dominates a hot filament; once it
has cooled, conduction does, so a switched-off lamp goes dark instead of
lingering at a dull glow. Current and temperature remain state/outputs of the
dt law.

    lamp_port  the lamp's port on its supply's circuit: the admittance its
               `lamp_count` filaments present at their present temperature,
               `winding_admittance_s` (mains_inlet_law reflects it to the mains)
    lamp       the filament's current, power and next temperature
"""
import sympy as sp
from crt_law_kit import s

PARAMS = dict(lamp_voltage_v=6.3, lamp_rated_voltage_v=6.3,
              lamp_resistance_cold_ohm=2.0, lamp_resistance_hot_ohm=21.0,
              lamp_ambient_k=293.15, lamp_rated_temperature_k=2800.0,
              lamp_heat_capacity_j_k=0.0006, filament_temperature_k=293.15,
              # provisional: a small low-voltage lamp's leads and supports carry about
              # a sixth of its loss at rated temperature
              lamp_conduction_share=0.15,
              # filaments on the one supply this law's temperature stands for
              lamp_count=1.0)


def _resistance():
    t, ambient = s("filament_temperature_k"), s("lamp_ambient_k")
    rated = s("lamp_rated_temperature_k")
    cold, hot = s("lamp_resistance_cold_ohm"), s("lamp_resistance_hot_ohm")
    return cold + (hot - cold) * sp.Min(1, sp.Max(0, (t - ambient) / (rated - ambient)))


def stage_laws():
    t, ambient = s("filament_temperature_k"), s("lamp_ambient_k")
    rated = s("lamp_rated_temperature_k")
    cold, hot = s("lamp_resistance_cold_ohm"), s("lamp_resistance_hot_ohm")
    resistance = _resistance()
    current = s("lamp_voltage_v") / resistance
    power = s("lamp_voltage_v") * current
    rated_power = s("lamp_rated_voltage_v")**2 / hot
    share = s("lamp_conduction_share")
    cooling = rated_power * ((1 - share) * (t**4 - ambient**4) / (rated**4 - ambient**4)
                             + share * (t - ambient) / (rated - ambient))
    return {"lamp_port": [sp.Eq(s("winding_admittance_s"), s("lamp_count") / resistance, evaluate=False)],
            "lamp": [sp.Eq(s("lamp_current_a"), current, evaluate=False),
                     sp.Eq(s("lamp_power_w"), power, evaluate=False),
                     sp.Eq(s("filament_temperature_k_next"),
                           sp.Max(ambient, t + s("dt") * (power - cooling) / s("lamp_heat_capacity_j_k")),
                           evaluate=False)]}

