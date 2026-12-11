"""An instrument's mains inlet as a law port on the rack's circuit.

The inlet is where the instrument's laws meet the strip's circuit
(power_strip_law). Across the cord it publishes its load's tangent: the
admittance its laws present at the inlet, `inlet_admittance_s` (its
nameplate draw as a conductance, plus any winding's load reflected through
the winding's turns: G_primary = G_secondary * (V_secondary / V_primary)^2),
and it reads back its inlet volts, `mains_inlet_v`, a frame late. A switched
off instrument runs no laws, so it publishes nothing and draws nothing.

    inlet     inlet_admittance_s, supply_fraction (inlet volts over rated)
    winding   lamp_voltage_v: a secondary winding's volts, the lamp law's
              supply (installed on an instrument whose winding feeds lamps)

`winding_admittance_s` is the winding's load, published by the law it feeds
(incandescent_law's `lamp_port`); an instrument with no winding keeps it 0.
"""
import sympy as sp

from crt_law_kit import s

#: the canvas these laws run on: the rack's power, its own canvas at its own
#: speed, apart from the signal bench (bench_canvas)
CANVAS = "power"

PARAMS = dict(mains_volts=120.0, mains_rated_w=0.0, mains_inlet_v=120.0,
              winding_volts=0.0, winding_admittance_s=0.0)


def stage_laws():
    turns = s("winding_volts") / s("mains_volts")
    return {"inlet": [sp.Eq(s("inlet_admittance_s"),
                            s("mains_rated_w") / s("mains_volts")**2 + s("winding_admittance_s") * turns**2,
                            evaluate=False),
                      sp.Eq(s("supply_fraction"), s("mains_inlet_v") / s("mains_volts"), evaluate=False)],
            "winding": [sp.Eq(s("lamp_voltage_v"), s("supply_fraction") * s("winding_volts"),
                              evaluate=False)]}
