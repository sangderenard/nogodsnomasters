"""The stereo sampler's law: a sample loaded from a floppy disk, played out
of the L and R outputs while PLAY is latched, looping, each channel with an
amplitude and a frequency modulation input.

For each channel c (left, right):
  position_c  seconds into the sample; it advances by dt times the channel's
              playback rate while playing and wraps at `length` (0 s,
              nothing loaded: it stays at 0); stopped, it holds;
  rate        1 + `fm_depth` per volt at the channel's FM input, never
              below 0 (a varispeed: FM bends the pitch, the sample's
              position follows it);
  c           `level` times (1 + `am_depth` per volt at the channel's AM
              input) times the sample's value at this step's position while
              playing, 0 V stopped. The sample's values are the caller's
              lookup at `position_c` (`c_sample`, -1 .. 1), the same rule
              as the raster source's frame store.

The R inputs are normalled to the L ones (half_width_parts: the R jack's
`closure`): with nothing in an R jack, its channel reads the L input.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

LAW = LawSystem()
playing = s("play") > sp.Rational(1, 2)
for c in ("left", "right"):
    rate = sp.Max(1 + s("fm_depth")*s(f"fm_{c}"), 0)
    advanced = s(f"position_{c}") + rate*s("dt")
    LAW.let(f"position_{c}_next", sp.Piecewise(
        (0, s("length") <= 0),
        (sp.Piecewise((advanced - s("length"), advanced >= s("length")), (advanced, True)), playing),
        (s(f"position_{c}"), True)))
    LAW.let(f"{c}_next", sp.Piecewise(
        (s("level")*(1 + s("am_depth")*s(f"am_{c}"))*s(f"{c}_sample"), playing), (0, True)))

STAGES = (("sampler", ["left_next", "right_next", "position_left_next", "position_right_next"]),)

PARAMS = dict(position_left=0.0, position_right=0.0, length=0.0, play=0.0, level=0.5,
              left_sample=0.0, right_sample=0.0, left=0.0, right=0.0,
              am_left=0.0, am_right=0.0, am_depth=1.0, fm_left=0.0, fm_right=0.0, fm_depth=0.5)


def stage_laws():
    return LAW.stage_laws(STAGES)


#: the caller's lookups (data, not law): each column is the loaded medium's
#: value where the step reads it. `sample` is the floppy's sound file, its
#: channels in seconds (a mono file serves both); loading it sets `length`.
LOOKUPS = {
    "left_sample": {"media": "sample", "kind": "audio", "channel": 0, "at": ["position_left"]},
    "right_sample": {"media": "sample", "kind": "audio", "channel": 1, "at": ["position_right"]},
}
MEDIA_SETS = {"sample": {"length": "duration"}}
