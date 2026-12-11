"""The rack's earth: its network, solved once, read every ground row.

The earth network is linear and its copper does not change while the rack
runs: wall earth (the reference) <- the strip's own cord's earth core <- the
strip's earth bus -> the bond lead -> the rack's earth bar; each instrument's
chassis on its cord's earth core (to the bus) and on its strap (to the bar);
each instrument's signal common on its chassis through its ground mode
(lab_instrument.ground_common_components: the link, the lift's R||C, or a
floating isolation's); the commons joined by every patch cable's shield.
What drives it is current into each chassis: the line filter's
Y-capacitance leaking the outlet's volts in (j w C V, in quadrature with the
line), and any live-to-chassis fault.

So the network is solved exactly once, when the rack is assembled
(rack_ground.wire_ground, with circuit_graph's nodal solver at mains
frequency): its transfer impedances, from current into chassis k to every
node's potential, complex, are this law's parameters
`z_<node>_<k>_re` / `_im`. The law itself is that matrix times its sources:

    V_node = sum_k z_node_k * (j * chassis_k_leak_s * outlet_k_v + chassis_k_fault_a)

with outlet_k_v the strip's live outlet volts (power_strip_law, the same
placement's column) as the phase reference; each output is the phasor's
magnitude (RMS volts). It runs on its own rows, "ground": a table of its own,
at its own pace, beside the mains frame. Nothing about it is reduced: a
mode, a strap or a cable changed is a new solve (rack_ground).

Nodes: chassis_<k> and common_<k> for the instrument on outlet k (k <
OUTLETS), rack_bar, strip_earth.
"""
import sympy as sp

from crt_law_kit import s
from power_strip_law import OUTLETS

NODES = (*(f"chassis_{k}" for k in range(OUTLETS)), *(f"common_{k}" for k in range(OUTLETS)),
         "rack_bar", "strip_earth")

PARAMS = {**{f"chassis_{k}_leak_s": 0.0 for k in range(OUTLETS)},
          **{f"chassis_{k}_fault_a": 0.0 for k in range(OUTLETS)},
          **{f"z_{n}_{k}_{part}": 0.0 for n in NODES for k in range(OUTLETS) for part in ("re", "im")}}


def outputs():
    """{column: expression} of the earth stage."""
    out = {}
    for n in NODES:
        re = im = sp.Integer(0)
        for k in range(OUTLETS):
            v = s(f"outlet_{k}_v")
            leak = s(f"chassis_{k}_leak_s") * v          # j * leak: the source's imaginary part
            fault = s(f"chassis_{k}_fault_a")
            zr, zi = s(f"z_{n}_{k}_re"), s(f"z_{n}_{k}_im")
            # (zr + j zi) (fault + j leak)
            re += zr * fault - zi * leak
            im += zi * fault + zr * leak
        out[f"{n}_v"] = sp.sqrt(re ** 2 + im ** 2)
    return out


def stage_laws():
    return {"earth": [sp.Eq(sp.Symbol(name, real=True), expr, evaluate=False)
                      for name, expr in outputs().items()]}
