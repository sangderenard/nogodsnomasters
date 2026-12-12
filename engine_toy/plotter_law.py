"""The four-pen strip-chart recorder's law: voice-coil pens on swinging arms over a moving paper web.

The paper runs from the supply spool on the right to the take-up spool on the left at `speed` (m/s), so the
newest ink is at the pens and the history scrolls away to the left.

Each pen k (1 .. 4) is a nib on an arm of length ARM_M swung by a voice coil about a pivot to the right of the
paper; the nib draws an arc, not a line. For each pen:
  target     the pen's input (`delayed_k`, its BNC IN after its compensating delay) times RANGE k (the paper's
             half-width per volt) plus OFFSET k, held to the paper: `y_target_k` (m from the chart's centre);
  angle      the arm angle that puts the nib at that height: asin(y / ARM_M), so the trace's height is true;
  coil       the arm swings as a voice coil does, a second-order mechanism (natural frequency COIL_HZ, damping
             COIL_ZETA) whose angular speed is held to SLEW_RAD_S: a pen driven at audio rate swings only as fast
             as a voice coil can, and its trace rounds off as a real recorder's does;
  bow        swung to angle theta the nib sits ARM_M (1 - cos theta) nearer the pivot than at the centre line;
  delay      so the four traces line up in time on the paper although the nibs are staggered PEN_STAGGER_M apart
             (so the arms can pass over one another) and bowed, each pen's input is delayed by the time the paper
             takes to carry its mark to the common time line: `delay_k` = (LEAD_M - stagger_k - bow_k) / speed
             seconds, from the pen's present angle. The pen delay row (plotter_rows.pen_delay_row) holds each
             input's history and reads it that far back.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

PENS = 4
ARM_M = 0.075
PEN_STAGGER_M = 0.006
HALF_SPAN_M = 0.036                       # the chart's half-width (the paper is 80 mm, its grid 72 mm)
COIL_HZ = 40.0
COIL_ZETA = 0.7
SLEW_RAD_S = 6.0
BOW_MAX_M = ARM_M * (1 - (1 - (HALF_SPAN_M / ARM_M) ** 2) ** 0.5)
LEAD_M = (PENS - 1) * PEN_STAGGER_M + BOW_MAX_M   # the common time line: the last nib's reach, fully bowed
SPEEDS_MM_S = (5.0, 10.0, 25.0, 50.0)

LAW = LawSystem()
w = 2 * sp.pi * COIL_HZ
for k in range(1, PENS + 1):
    y = sp.Max(-HALF_SPAN_M, sp.Min(HALF_SPAN_M, s(f"range_{k}") * s(f"delayed_{k}") + s(f"offset_{k}")))
    LAW.let(f"y_target_{k}", y)
    target = sp.asin(y / ARM_M)
    accel = w ** 2 * (target - s(f"theta_{k}")) - 2 * COIL_ZETA * w * s(f"omega_{k}")
    omega = sp.Max(-SLEW_RAD_S, sp.Min(SLEW_RAD_S, s(f"omega_{k}") + s("dt") * accel))
    LAW.let(f"omega_{k}_next", omega)
    LAW.let(f"theta_{k}_next", s(f"theta_{k}") + s("dt") * omega)
    LAW.let(f"nib_y_{k}", ARM_M * sp.sin(s(f"theta_{k}")))
    bow = ARM_M * (1 - sp.cos(s(f"theta_{k}")))
    LAW.let(f"nib_x_{k}", (k - 1) * PEN_STAGGER_M + bow)        # from the first nib's centre-line position
    LAW.let(f"delay_{k}", (LEAD_M - (k - 1) * PEN_STAGGER_M - bow) / s("speed"))
LAW.let("paper_next", s("paper") + s("dt") * s("speed"))

PEN_COLUMNS = [c for k in range(1, PENS + 1)
               for c in (f"y_target_{k}", f"omega_{k}_next", f"theta_{k}_next", f"nib_y_{k}", f"nib_x_{k}",
                         f"delay_{k}")]
STAGES = (("pens", [*PEN_COLUMNS, "paper_next"]),)

PARAMS = dict(speed=0.010, paper=0.0,
              **{f"{c}_{k}": v for k in range(1, PENS + 1)
                 for c, v in (("range", 0.036 / 5.0), ("offset", 0.0), ("delayed", 0.0), ("theta", 0.0),
                              ("omega", 0.0), ("y_target", 0.0), ("nib_y", 0.0), ("nib_x", 0.0), ("delay", 0.0),
                              ("in", 0.0))})


def stage_laws():
    return LAW.stage_laws(STAGES)
