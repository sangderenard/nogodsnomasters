"""The rack's earth as a law: its network, solved in the compiled law.

The rack's earth at mains frequency, a phasor network (circuit_law's
complex_nodal_law: one linear_solve, which Turing lowers to AbstractTensor's
LU, every admittance a column, so nothing is solved ahead of the law and
nothing is re-solved outside it):

    wall earth (the reference)
      <- the strip's own cord's earth core            strip_cord_earth_s
    strip_earth, the strip's earth bus
      <- the bond lead from the bar's main stud       earth_bond_s
    rack_bar, the rack's earth bar
    chassis_<k>, the instrument on outlet k:
      <- its cord's earth core and its inside bond    outlet_<k>_earth_s
      <- its strap to the bar, if fitted              strap_<k>_s * strap_<k>_fitted
    common_<k>, its signal common, on its chassis through its ground mode,
      the setting chassis_<k>_mode: 0 linked (the link, 2 mohm), 1 lifted
      (100 ohm || 47 nF), 2 floating (10 Mohm || 100 pF) -- the admittance
      lab_instrument.ground_common_components gives, at mains frequency
    junction_<j>, an instrument with no ground terminals (the A/B switch's
      shells), patch cables' shields meeting there
    shields: between any two of the commons and junctions, the patched
      cables' braid conductance (shield_<a>__<b>_s, 0 unpatched)

and every node's insulation to the room (INSULATION_S) so a node nothing
reaches is held, not singular. What drives it is current into each chassis:
its line filter's Y-capacitance leaking the outlet's volts in, j w C V
(chassis_<k>_leak_s = w C, outlet_<k>_v the strip's live outlet volts, the
same placement's column, the phase reference), and any live-to-chassis
fault (chassis_<k>_fault_a, in phase with the line).

A mode flipped, a strap taken off or a cable patched is a new value in a
column: the next ground row solves the network as it now is. The outputs
are RMS volts: each chassis, common and junction, the bar, the strip's
bus, and each shield pair's hum (`hum_<a>__<b>_v`, the voltage between
the two commons a cable's shield joins: the ground loop's, riding on its
signal). rack_ground builds the network's values from the placed
conductors (`wire_ground`) and solves the same network directly
(`solve_earth`), the reference this law is checked against.

It runs on the rack's power canvas at its own speed, apart from the signal
bench, its rows "ground".
"""
import math

import sympy as sp

from circuit_law import complex_nodal_law, phi_im, phi_re
from crt_law_kit import s
from power_strip_law import OUTLETS

#: the canvas: the rack's power, beside the signal bench
CANVAS = "power"

#: instruments without ground terminals a shield may meet at
JUNCTIONS = 2
MAINS_HZ = 60.0
OMEGA = 2.0 * math.pi * MAINS_HZ
#: each node's insulation to the room (1 Gohm)
INSULATION_S = 1e-9
#: the ground modes' components (lab_instrument.ground_common_components)
LINK_OHM, LIFT_OHM, LIFT_F, FLOAT_OHM, FLOAT_F = 0.002, 100.0, 47e-9, 1e7, 100e-12
MODES = ("linked", "lifted", "floating")

SHIELD_NODES = (*(f"common_{k}" for k in range(OUTLETS)), *(f"junction_{j}" for j in range(JUNCTIONS)))
PAIRS = tuple((a, b) for i, a in enumerate(SHIELD_NODES) for b in SHIELD_NODES[i + 1:])
NODES = (*(f"chassis_{k}" for k in range(OUTLETS)), *SHIELD_NODES, "rack_bar", "strip_earth")

PARAMS = {"strip_cord_earth_s": 1.0 / (2.0 * 0.00828), "earth_bond_s": 0.0,
          **{f"outlet_{k}_earth_s": 0.0 for k in range(OUTLETS)},
          **{f"strap_{k}_s": 0.0 for k in range(OUTLETS)},
          **{f"strap_{k}_fitted": 0.0 for k in range(OUTLETS)},
          **{f"chassis_{k}_mode": 0.0 for k in range(OUTLETS)},
          **{f"chassis_{k}_leak_s": 0.0 for k in range(OUTLETS)},
          **{f"chassis_{k}_fault_a": 0.0 for k in range(OUTLETS)},
          **{f"shield_{a}__{b}_s": 0.0 for a, b in PAIRS}}


def mode_admittance(mode):
    """(G, B) between a common and its chassis for the setting `mode`."""
    linked, lifted = mode < sp.Rational(1, 2), mode < sp.Rational(3, 2)
    g = sp.Piecewise((1 / LINK_OHM, linked), (1 / LIFT_OHM, lifted), (1 / FLOAT_OHM, True))
    b = sp.Piecewise((0.0, linked), (OMEGA * LIFT_F, lifted), (OMEGA * FLOAT_F, True))
    return g, b


def circuit():
    """(branches, sources, reference, outputs) for complex_nodal_law."""
    branches = [("strip_cord_earth", "wall_earth", "strip_earth", s("strip_cord_earth_s"), 0),
                ("earth_bond", "strip_earth", "rack_bar", s("earth_bond_s"), 0)]
    sources = []
    for k in range(OUTLETS):
        chassis, common = f"chassis_{k}", f"common_{k}"
        g, b = mode_admittance(s(f"chassis_{k}_mode"))
        branches += [(f"outlet_{k}_earth", chassis, "strip_earth", s(f"outlet_{k}_earth_s"), 0),
                     (f"strap_{k}", chassis, "rack_bar", s(f"strap_{k}_s") * s(f"strap_{k}_fitted"), 0),
                     (f"common_{k}_mode", common, chassis, g, b)]
        sources.append((chassis, s(f"chassis_{k}_fault_a"), s(f"chassis_{k}_leak_s") * s(f"outlet_{k}_v")))
    branches += [(f"shield_{a}__{b}", a, b, s(f"shield_{a}__{b}_s"), 0) for a, b in PAIRS]
    branches += [(f"{n}_insulation", n, "wall_earth", INSULATION_S, 0) for n in NODES]
    mag = lambda re, im: sp.sqrt(re ** 2 + im ** 2)  # noqa: E731
    outputs = {f"{n}_v": mag(phi_re(n), phi_im(n)) for n in NODES}
    outputs.update({f"hum_{a}__{b}_v": mag(phi_re(a) - phi_re(b), phi_im(a) - phi_im(b)) for a, b in PAIRS})
    return branches, sources, "wall_earth", outputs


def stage_laws():
    return {"earth": complex_nodal_law(*circuit())}
