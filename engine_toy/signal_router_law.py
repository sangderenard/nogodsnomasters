"""An eight-way signal router's law: one of eight inputs to the output, and
each input's activity.

The SELECT buttons are a radio row: `route` (0..7) is the input passed to
`out`. Each input has a signal-present follower (fast attack, a 150 ms
fall: the SIG LED's flicker follows the programme) and a clip hold: once
the input reaches CLIP_FRACTION of `router_full_scale_v` its CLIP LED
holds lit for CLIP_HOLD_S. An input's SIG LED is lit while its level is
over SIG_THRESHOLD_DB (led_parts declares the thresholds).

    columns, per input k (0..7): in_<k>, sig_<k> (the follower), sig_<k>_db,
    clip_<k> (seconds of hold left); route, out, out_db (the
    routed input's level, OUT's SIG LED)
"""

import sympy as sp

from crt_law_kit import LawSystem, s

INPUTS = 8
ATTACK_S, FALL_S = 0.002, 0.150
CLIP_FRACTION, CLIP_HOLD_S = 0.95, 0.5
SIG_THRESHOLD_DB = -40.0
FLOOR_DB = -80.0

LAW = LawSystem()
LAW.let("out", sum(sp.Piecewise((s(f"in_{k}"), sp.Abs(s("route") - k) < sp.Rational(1, 2)), (0, True))
                   for k in range(INPUTS)))
for k in range(INPUTS):
    x, env = sp.Abs(s(f"in_{k}")), s(f"sig_{k}")
    rise = env + (x - env) * sp.Min(1, s("dt") / ATTACK_S)
    fall = env * sp.exp(-s("dt") / FALL_S)
    LAW.let(f"sig_{k}_next", sp.Piecewise((rise, x > env), (sp.Max(x, fall), True)))
    LAW.let(f"sig_{k}_db", sp.Max(FLOOR_DB, 20 * sp.log(sp.Max(env, 1e-9) / s("router_full_scale_v"), 10)))
    LAW.let(f"clip_{k}_next", sp.Piecewise((CLIP_HOLD_S, x >= CLIP_FRACTION * s("router_full_scale_v")),
                                           (sp.Max(0, s(f"clip_{k}") - s("dt")), True)))

LAW.let("out_db", sum(sp.Piecewise((s(f"sig_{k}_db"), sp.Abs(s("route") - k) < sp.Rational(1, 2)), (0, True))
                      for k in range(INPUTS)))

STAGES = (("router", ["out", "out_db"] + [f"{c}_{k}{t}" for k in range(INPUTS)
                                for c, t in (("sig", "_next"), ("sig", "_db"), ("clip", "_next"))]),)

PARAMS = dict(route=0.0, router_full_scale_v=10.0, **{f"in_{k}": 0.0 for k in range(INPUTS)},
              **{f"sig_{k}": 0.0 for k in range(INPUTS)}, **{f"clip_{k}": 0.0 for k in range(INPUTS)})


def stage_laws():
    return LAW.stage_laws(STAGES)
