"""A stereo LED bar meter's law: a peak programme meter per channel.

Each channel rectifies its input and follows it with a PPM's ballistics:
a fast integrating attack (ATTACK_S) and a slow fall, 20 dB in
FALL_20DB_S (IEC 60268-10 type I's); its level in dB against
`meter_reference_v` (0 dB on the scale), floored at FLOOR_DB. A segment of
the meter is lit while its channel's level is at or over the segment's
threshold (led_parts.led_ladder declares each segment's).

    columns, per channel c (left, right): in_<c> (the rear input, volts),
    ppm_<c> (the follower's state), meter_<c>_db (the level the ladder shows)
"""
import math

import sympy as sp

from crt_law_kit import LawSystem, s

ATTACK_S = 0.010
FALL_20DB_S = 1.7
FALL_TAU_S = FALL_20DB_S / math.log(10.0)
FLOOR_DB = -60.0
CHANNELS = ("left", "right")

LAW = LawSystem()
for c in CHANNELS:
    x, env = sp.Abs(s(f"in_{c}")), s(f"ppm_{c}")
    rise = env + (x - env) * sp.Min(1, s("dt") / ATTACK_S)
    fall = env * sp.Max(0, 1 - s("dt") / FALL_TAU_S)
    LAW.let(f"ppm_{c}_next", sp.Piecewise((rise, x > env), (sp.Max(x, fall), True)))
    LAW.let(f"meter_{c}_db", sp.Max(FLOOR_DB, 20 * sp.log(sp.Max(env, 1e-9) / s("meter_reference_v"), 10)))

STAGES = (("ppm", [f"ppm_{c}_next" for c in CHANNELS] + [f"meter_{c}_db" for c in CHANNELS]),)

PARAMS = dict(meter_reference_v=1.228, **{f"in_{c}": 0.0 for c in CHANNELS},
              **{f"ppm_{c}": 0.0 for c in CHANNELS})


def stage_laws():
    return LAW.stage_laws(STAGES)
