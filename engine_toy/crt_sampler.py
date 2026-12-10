"""The stereo sampler's law: a sample loaded from a floppy disk, played out
of the L and R outputs while PLAY is latched, looping.

  position   seconds into the sample; it advances by dt while playing and
             wraps at `length` (0 s, nothing loaded: it stays at 0);
  left, right
             `level` times the sample's value at this step's position
             while playing, 0 V stopped. The sample's values are the
             caller's lookup at `position` (`left_sample`, `right_sample`,
             -1 .. 1), the same rule as the raster source's frame store.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

LAW = LawSystem()
playing = s("play") > sp.Rational(1, 2)
advanced = s("position") + s("dt")
LAW.let("position_next", sp.Piecewise(
    (0, s("length") <= 0),
    (sp.Piecewise((advanced - s("length"), advanced >= s("length")), (advanced, True)), playing),
    (s("position"), True)))
LAW.let("left_next", sp.Piecewise((s("level")*s("left_sample"), playing), (0, True)))
LAW.let("right_next", sp.Piecewise((s("level")*s("right_sample"), playing), (0, True)))

STAGES = (("sampler", ["left_next", "right_next", "position_next"]),)

PARAMS = dict(position=0.0, length=0.0, play=0.0, level=0.5, left_sample=0.0, right_sample=0.0,
              left=0.0, right=0.0)


def stage_laws():
    return LAW.stage_laws(STAGES)
