"""The master clock's law: where the bar is, warped the way a player would push it, and the pulses that tell
every other machine.

The warp is spectral-analyzer's rhythm_tree.WarpCurve, built from the same parameters and the same shapes, written
as one closed expression so it compiles: no anchor table, no Python at run time.

  bar_pos         0 .. 1 through the bar in straight time: the state, advanced by tempo while RUN is in, and
                  sent back to 0 by RESET (bar_count with it)
  warped          rhythm_tree.WarpCurve of bar_pos, step for step: on the home grid (a sixteenth a step, four a
                  beat) each odd anchor pushed late by SWING (0 .. 0.5 of a step), shifted by POCKET (beats,
                  -0.25 .. 0.25, as a fraction of the bar and held to it), through the rubato phase (RUBATO:
                  off, sine, troughs, slow-go, go-slow, by RUBATO amount 0 .. 0.95), the anchors renormalised to
                  run 0 .. 1 and the position interpolated between its two (warp_lo, warp_hi)
  beat_phase      warped x the meter's beats: the beat number and how far through it
  clock_out       24 pulses a quarter note, 5 V square (DIN sync's rate and level)
  beat_out        a 5 V gate the first GATE of each beat; bar_out the same on the bar's first beat
  run_out         5 V while running; reset_out 5 V while RESET is held

The meter: METER's positions are whole beats in the bar, 2 .. 9 (rhythm_tree also takes fractional meters, its
remainder absorbed by the warp; a fractional METER is for when a meter knob is added, not this switch).
"""
import sympy as sp

from crt_law_kit import LawSystem, s

METERS = (2, 3, 4, 5, 6, 7, 8, 9)
RUBATO_SHAPES = ("off", "sine", "troughs", "slow-go", "go-slow")
TEMPO_RANGE = (30.0, 300.0)
PPQN = 24
GATE = 0.1                   # a beat or bar gate's length, a fraction of a beat
HIGH = 5.0
STEPS_PER_BEAT = 4           # the home grid: sixteenths


def _frac(x):
    return x - sp.floor(x)


def stage_laws():
    law = LawSystem()
    beats = 2 + s("meter")                                  # METER's position 0 .. 7 is 2 .. 9 beats
    tempo = sp.Min(sp.Max(s("tempo_bpm"), TEMPO_RANGE[0]), TEMPO_RANGE[1])
    running = sp.Min(sp.Max(s("run"), 0), 1)
    held = sp.Min(sp.Max(s("reset"), 0), 1)
    # straight time: a bar is `beats` beats at the tempo
    advanced = s("bar_pos") + running * tempo / 60 / beats * s("dt")
    wrapped = sp.floor(advanced)
    law.let("bar_pos_next", (1 - held) * _frac(advanced))
    law.let("bar_count_next", (1 - held) * (s("bar_count") + wrapped))

    # the warp (rhythm_tree.WarpCurve, the same steps): at each anchor i of the home grid (n of them a bar), push
    # an odd one late by SWING of a step, shift by POCKET (as a fraction of the bar, held to it), take the rubato
    # phase of that; renormalise the anchors to run 0 .. 1; between two anchors, straight-line interpolation
    n = STEPS_PER_BEAT * beats
    a = sp.Min(sp.Max(s("rubato_amount"), 0), sp.Float(0.95))
    sw = sp.Min(sp.Max(s("swing"), 0), sp.Float(0.5))
    pf = sp.Min(sp.Max(s("pocket"), sp.Float(-0.25)), sp.Float(0.25)) / beats
    shape = s("rubato_shape")

    def rubato(u):
        return sp.Piecewise(
            (u + a * sp.sin(2 * sp.pi * u) / (2 * sp.pi), sp.Eq(shape, 1)),
            (u + a * sp.sin(4 * sp.pi * u) / (4 * sp.pi), sp.Eq(shape, 2)),
            ((1 - a) * u + a * u ** 2, sp.Eq(shape, 3)),
            ((1 - a) * u + a * (1 - (1 - u) ** 2), sp.Eq(shape, 4)),
            (u, True))

    def raw(i):
        odd = (i - 2 * sp.floor(i / 2)) * sp.Piecewise((1, i < n), (0, True))
        return rubato(sp.Min(sp.Max(i / n + odd * sw / n + pf, 0), 1))

    i0 = sp.Min(sp.floor(s("bar_pos") * n), n - 1)
    t = s("bar_pos") * n - i0
    lo, hi = raw(sp.Integer(0)), raw(n)
    law.let("warp_lo", (raw(i0) - lo) / (hi - lo))
    law.let("warp_hi", (raw(i0 + 1) - lo) / (hi - lo))
    law.let("warped", s("warp_lo") + t * (s("warp_hi") - s("warp_lo")))
    law.let("beat_phase", s("warped") * beats)
    law.let("beat_index", sp.floor(s("beat_phase")))
    law.let("clock_out", running * HIGH * sp.Piecewise((1, _frac(s("beat_phase") * PPQN) < sp.Rational(1, 2)),
                                                         (0, True)))
    law.let("beat_out", running * HIGH * sp.Piecewise((1, _frac(s("beat_phase")) < GATE), (0, True)))
    law.let("bar_out", running * HIGH * sp.Piecewise((1, s("beat_phase") < GATE), (0, True)))
    law.let("run_out", running * HIGH)
    law.let("reset_out", held * HIGH)
    return law.stage_laws((("clock", ["bar_pos_next", "bar_count_next", "warp_lo", "warp_hi", "warped",
                                      "beat_phase", "beat_index", "clock_out", "beat_out", "bar_out",
                                      "run_out", "reset_out"]),))


PARAMS = {"tempo_bpm": 120.0, "meter": 2.0, "swing": 0.0, "pocket": 0.0, "rubato_shape": 0.0,
          "rubato_amount": 0.0, "run": 1.0, "reset": 0.0, "bar_pos": 0.0, "bar_count": 0.0}
