"""The beat pattern machine's law: eight tracks of sixteen trigger steps, stepped by the master clock, each hit
thinned by its track's PROB and shaped by spectral-analyzer's improv ornaments (improv_engine: GraceParams,
EchoParams) as they fall on a trigger line.

Clocking as the step sequencer's (sequencer_law): CLOCK IN at 24 PPQN, DIV pulses a step, RESET IN (rising) back
to step 1. A step's sub-pulses count 1 .. DIV-1, then 0 for the last one before the next step.

At each step, for each track, from the machine's own generator (Park and Miller's minimal standard):
  hit    the step's button is in, and a draw falls under the track's PROB
  echo   a hit, and a draw under ECHO: the hit repeats in the step's tail (the sub-pulse past half the step),
         at DECAY of its height (improv's compressed replay, one echo on a trigger line)
  grace  the NEXT step's button is in, and a draw under GRACE: a low strike on the last sub-pulse before that
         step (a flam; improv's pre-grace, at GRACE_LEVEL of the track's height)

TRIG t OUT is TRIG_HIGH x the track's LEVEL for one clock pulse on a hit, less for its echo and grace. The two
automation lanes (the back's DE-9, controller side): each carries one track's hit height for the step (0 .. 1,
its LEVEL on a hit, else 0), the track and the channel each on a recessed DIP switch.
"""
import sympy as sp

from crt_law_kit import LawSystem, s
from sequencer_law import A, DIVS, M, THRESHOLD, _chance, _mod, _pick

TRACKS, STEPS, LANES = 8, 16, 2
TRIG_HIGH = 10.0
GRACE_LEVEL = 0.4
NAMES = ("KICK", "SNARE", "CL HAT", "OP HAT", "CLAP", "TOM LO", "TOM HI", "RIM")


def stage_laws():
    law = LawSystem()
    # the inputs' comparators, latched each step (1 above THRESHOLD): an edge is high now, low before
    rising = sp.Piecewise((1, sp.And(s("clock_in") >= THRESHOLD, s("clock_prev") < sp.Rational(1, 2))), (0, True))
    reset = sp.Piecewise((1, sp.And(s("reset_in") >= THRESHOLD, s("reset_prev") < sp.Rational(1, 2))), (0, True))
    div = _pick(s("div"), [sp.Integer(d) for d in DIVS])
    length = sp.Min(sp.Max(s("length"), 0), STEPS - 1) + 1
    stepping = rising * sp.Piecewise((1, sp.Eq(s("pulse_count"), 0)), (0, True)) * (1 - reset)
    law.let("stepping", stepping)

    pos = sp.Piecewise((0, sp.Eq(reset, 1)), (s("pos"), True))          # the step played now
    after = sp.Piecewise((0, pos + 1 >= length), (pos + 1, True))        # the step after it
    x, nexts = s("rng"), {}
    for t in range(1, TRACKS + 1):
        cells = [s(f"track_{t}_step_{k + 1}") for k in range(STEPS)]
        on_now = sp.Piecewise((1, _pick(pos, cells) >= sp.Rational(1, 2)), (0, True))
        on_after = sp.Piecewise((1, _pick(after, cells) >= sp.Rational(1, 2)), (0, True))
        u = []
        for _ in range(3):
            x = _mod(A * x, M)
            u.append(x / M)
        hit = on_now * _chance(u[0], s(f"track_{t}_prob"))
        nexts[f"hit_{t}_next"] = hit
        nexts[f"echo_{t}_next"] = hit * _chance(u[1], s("p_echo"))
        nexts[f"grace_{t}_next"] = on_after * _chance(u[2], s("p_grace"))
    for name, value in nexts.items():
        law.let(name, sp.Piecewise((value, sp.Eq(stepping, 1)), (0, sp.Eq(reset, 1)), (s(name[:-5]), True)))
    law.let("step_next", sp.Piecewise((pos, sp.Eq(stepping, 1)), (-1, sp.Eq(reset, 1)), (s("step"), True)))
    law.let("pos_next", sp.Piecewise((after, sp.Eq(stepping, 1)), (0, sp.Eq(reset, 1)), (s("pos"), True)))
    law.let("rng_next", sp.Piecewise((x, sp.Eq(stepping, 1)), (s("rng"), True)))
    law.let("pulse_count_next", (1 - reset) * _mod(s("pulse_count") + rising, div))
    law.let("clock_prev_next", sp.Piecewise((1, s("clock_in") >= THRESHOLD), (0, True)))
    law.let("reset_prev_next", sp.Piecewise((1, s("reset_in") >= THRESHOLD), (0, True)))

    # the triggers, from this sample's state: the hit on the step's first pulse, its echo past half the step,
    # the grace on the last pulse before the next step
    pc = s("pulse_count")
    w_hit = sp.Piecewise((1, sp.Eq(pc, 1)), (0, True))
    w_echo = sp.Piecewise((1, sp.Eq(pc, sp.floor(div / 2) + 1)), (0, True))
    w_grace = sp.Piecewise((1, sp.Eq(pc, 0)), (0, True))
    heights = []
    for t in range(1, TRACKS + 1):
        level = sp.Min(sp.Max(s(f"track_{t}_level"), 0), 1)
        heights.append(level * s(f"hit_{t}"))
        law.let(f"trig_{t}_out", TRIG_HIGH * level * (s(f"hit_{t}") * w_hit
                                                      + s(f"echo_{t}") * s("echo_decay") * w_echo
                                                      + s(f"grace_{t}") * GRACE_LEVEL * w_grace))
    for k in range(1, LANES + 1):
        law.let(f"lane_{k}_value", _pick(s(f"lane_{k}_track_setting"), heights))
        law.let(f"lane_{k}_channel", s(f"lane_{k}_channel_setting"))
    state = [*nexts, "step_next", "pos_next", "rng_next", "pulse_count_next", "clock_prev_next", "reset_prev_next"]
    outs = [*(f"trig_{t}_out" for t in range(1, TRACKS + 1)),
            *(f"lane_{k}_{w}" for k in range(1, LANES + 1) for w in ("value", "channel"))]
    return law.stage_laws((("pattern", state), ("triggers", outs)))


#: a starting pattern: four on the floor, backbeat, eighth hats, an open hat on the off-beat, a clap on 4
DEFAULT_PATTERN = {1: (0, 4, 8, 12), 2: (4, 12), 3: (0, 2, 4, 6, 8, 10, 12, 14), 4: (6, 14), 5: (12,), 6: (), 7: (),
                   8: (3, 11)}

PARAMS = {"clock_in": 0.0, "reset_in": 0.0, "clock_prev": 0.0, "reset_prev": 0.0, "pulse_count": 0.0,
          "div": 2.0, "length": 15.0, "pos": 0.0, "step": -1.0, "rng": 20251212.0,
          "p_grace": 0.0, "p_echo": 0.0, "echo_decay": 0.5,
          **{f"{w}_{t}": 0.0 for t in range(1, TRACKS + 1) for w in ("hit", "echo", "grace")},
          **{f"track_{t}_level": 0.8 for t in range(1, TRACKS + 1)},
          **{f"track_{t}_prob": 1.0 for t in range(1, TRACKS + 1)},
          **{f"track_{t}_step_{k + 1}": 1.0 if k in DEFAULT_PATTERN[t] else 0.0
             for t in range(1, TRACKS + 1) for k in range(STEPS)},
          **{f"lane_{k}_track_setting": float(k - 1) for k in range(1, LANES + 1)},
          **{f"lane_{k}_channel_setting": 0.0 for k in range(1, LANES + 1)}}
