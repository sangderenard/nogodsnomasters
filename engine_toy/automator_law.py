"""The automator's law: eight lanes, each a CV in volts scaled onto a control's
travel, slew limited, and sent down the automation port to the channel its
CHANNEL switch selects.

  lane_<k>_target      0 .. 1 along the control's travel: OFFSET (0.5, the
                       middle) plus DEPTH times the CV over 10 V (so +-5 V at
                       full depth sweeps the whole travel), held to the travel;
  lane_<k>_slew        the most the lane's value moves a second, in travels:
                       its rear SLEW trimmer (0..1 of its turns) on a log scale,
                       SLEW_RANGE[0] .. SLEW_RANGE[1];
  lane_<k>_value_next  the value stepped toward the target by at most
                       slew x dt (the state carried step to step);
  lane_<k>_channel     the channel it drives (1 .. CHANNELS; 0 is off).

The receiving machine's servo (automation.py) then moves that control
toward the value at its own rate.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

#: lanes on the front; channels a lane can select
LANES, CHANNELS = 8, 32
#: the SLEW trimmer's span, travels a second (fully counter-clockwise .. clockwise)
SLEW_RANGE = (0.05, 50.0)


def slew_rate(setting):
    """A SLEW trimmer at `setting` (0..1): travels a second."""
    lo, hi = SLEW_RANGE
    return lo * (hi / lo) ** setting


def stage_laws():
    law = LawSystem()
    outs = []
    lo, hi = SLEW_RANGE
    for k in range(1, LANES + 1):
        c = lambda name: s(f"lane_{k}_{name}")  # noqa: E731
        target = sp.Min(sp.Max(c("offset") + c("depth") * c("cv") / 10, 0), 1)
        slew = sp.Float(lo) * sp.Float(hi / lo) ** c("slew_setting")
        step = slew * s("dt")
        law.let(f"lane_{k}_target", target)
        law.let(f"lane_{k}_slew", slew)
        law.let(f"send_{k}_value_next", s(f"send_{k}_value") + sp.Min(sp.Max(target - s(f"send_{k}_value"), -step), step))
        law.let(f"send_{k}_channel", c("channel_setting"))
        outs += [f"lane_{k}_target", f"lane_{k}_slew", f"send_{k}_value_next", f"send_{k}_channel"]
    return law.stage_laws((("lanes", outs),))


PARAMS = {**{f"lane_{k}_offset": 0.5 for k in range(1, LANES + 1)},
          **{f"lane_{k}_depth": 1.0 for k in range(1, LANES + 1)},
          **{f"lane_{k}_cv": 0.0 for k in range(1, LANES + 1)},
          **{f"send_{k}_value": 0.5 for k in range(1, LANES + 1)},
          **{f"lane_{k}_slew_setting": 0.5 for k in range(1, LANES + 1)},
          **{f"lane_{k}_channel_setting": 0.0 for k in range(1, LANES + 1)}}
