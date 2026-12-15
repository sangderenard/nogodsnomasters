"""The rack power strip's law: its circuit, solved as one nodal law.

The strip is a circuit board (circuit_law): the wall's branch circuit (its
EMF behind its source resistance, as a Norton source) and the strip's own
cord feed the strip's line and neutral buses; each outlet's cord carries
line and neutral copper to the instrument plugged into it, whose load
across its inlet is the admittance its own law publishes on the cord
(mains_inlet_law: `inlet_admittance_s`, wired here as
`outlet_<k>_admittance_s`). The solve gives each outlet's inlet volts,
`outlet_<k>_v`, wired back to the instrument's `mains_inlet_v` (a frame
late: the loop instrument -> strip -> instrument is primed by its delayed
input). An empty outlet has zero admittance and draws nothing.

The cords' copper is each outlet's `outlet_<k>_line_ohm` /
`outlet_<k>_neutral_ohm`, set from the routed cord's conductor records when
the rack is assembled (rack_power); the wall's and the strip cord's are
parameters here.
"""
import sympy as sp

from circuit_law import nodal_law, phi
from crt_law_kit import s

#: the canvas these laws run on: the rack's power, its own canvas at its own
#: speed, apart from the signal bench (bench_canvas)
CANVAS = "power"

#: outlets on the strip
OUTLETS = 10

PARAMS = dict(wall_v=120.0, wall_ohm=0.25, breaker_a=15.0, strip_line_ohm=0.0248, strip_neutral_ohm=0.0248,
              **{f"outlet_{k}_{c}_ohm": 0.01 for k in range(OUTLETS) for c in ("line", "neutral")},
              **{f"outlet_{k}_admittance_s": 0.0 for k in range(OUTLETS)})


def circuit():
    """(branches, sources, reference, outputs) for circuit_law.nodal_law."""
    feed = 1 / (s("wall_ohm") + s("strip_line_ohm"))
    branches = [("wall_and_strip_line", "wall_neutral", "strip_line", feed),
                ("strip_neutral", "strip_neutral", "wall_neutral", 1 / s("strip_neutral_ohm"))]
    outputs = {"strip_v": phi("strip_line") - phi("strip_neutral"),
               # the current the wall feeds through the strip's breaker, and
               # that as a fraction of the breaker's rating (a thermal
               # breaker trips past 1 held long enough)
               "strip_a": (s("wall_v") - phi("strip_line")) * feed,
               "breaker_load": (s("wall_v") - phi("strip_line")) * feed / s("breaker_a")}
    for k in range(OUTLETS):
        line, neutral = f"outlet_{k}_line", f"outlet_{k}_neutral"
        branches += [(f"outlet_{k}_line_copper", "strip_line", line, 1 / s(f"outlet_{k}_line_ohm")),
                     (f"outlet_{k}_neutral_copper", neutral, "strip_neutral",
                      1 / s(f"outlet_{k}_neutral_ohm")),
                     (f"outlet_{k}_load", neutral, line, s(f"outlet_{k}_admittance_s"))]
        outputs[f"outlet_{k}_v"] = phi(line) - phi(neutral)
    return branches, [("strip_line", s("wall_v") * feed)], "wall_neutral", outputs


def stage_laws():
    return {"mains": nodal_law(*circuit())}


def scalar_mains_law():
    """The same nodal equations with the series outlet nodes eliminated.

    Each outlet branch has only one path between the two strip buses. Its
    equivalent admittance and the two bus potentials are evaluated at runtime
    from the current branch parameters. The outlet voltages use the individual
    conductor drops. An open outlet has no drop and draws no current.
    """
    branches = []
    for k in range(OUTLETS):
        load = s(f"outlet_{k}_admittance_s")
        resistance = s(f"outlet_{k}_line_ohm") + s(f"outlet_{k}_neutral_ohm")
        branches.append((load, 1 + resistance * load))
    y = sum(load / drop for load, drop in branches)
    feed_resistance = s("wall_ohm") + s("strip_line_ohm") + s("strip_neutral_ohm")
    strip_v = s("wall_v") / (1 + feed_resistance * y)
    strip_a = strip_v * y
    outputs = {"strip_v": strip_v, "strip_a": strip_a, "breaker_load": strip_a / s("breaker_a")}
    outputs.update({f"outlet_{k}_v": strip_v / drop for k, (_, drop) in enumerate(branches)})
    return [sp.Eq(s(name), value, evaluate=False) for name, value in outputs.items()]
