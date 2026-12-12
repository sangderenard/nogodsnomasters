"""The A/V sampler's law: the bench's one machine that reads files. A floppy
disk loads a sound, a picture, or a video (its frames into the frame store,
its soundtrack into the sound); the sound plays out of L and R while PLAY is
latched, looping, each channel with an amplitude and a frequency modulation
input; the picture plays out of VIDEO R, G, B and KEY as an RGB video signal
with its alpha (crt_video, sync on green; KEY the picture's alpha, its
"fill and key") all the time, as a player shows its still frame.

For each channel c (left, right):
  position_c  seconds into the sound; it advances by dt times the channel's
              playback rate while playing and wraps at `length` (0 s,
              nothing loaded: it stays at 0); stopped, it holds;
  rate        1 + `fm_depth` per volt at the channel's FM input, never
              below 0 (a varispeed: FM bends the pitch, the sound's
              position follows it);
  c           `level` times (1 + `am_depth` per volt at the channel's AM
              input) times the sound's value at this step's position while
              playing, 0 V stopped. The sound's values are the caller's
              lookup at `position_c` (`c_sample`, -1 .. 1).

The picture: `video_pixel` and `video_line` scan the frame store (crt_video
.scan_laws, 64 x 48 pixels at 48 000 a second: about 12.8 frames a second),
`video_r`, `video_g`, `video_b` and `video_key` are the signal's wires;
`video_picture_<w>` is the frame store's channel w (R, G, B, alpha) at the
scan position (the caller's lookup, 0 .. 1).

The R inputs are normalled to the L ones (half_width_parts: the R jack's
`closure`): with nothing in an R jack, its channel reads the L input.
"""
import sympy as sp

from crt_law_kit import LawSystem, s
import crt_video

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
# Recording: with REC latched, REC IN L and R (RCA, line level) go to the disk as they arrive, the take a
# host writes out (the drive's write head: its `take_left`, `take_right` law ports). REC IN R is normalled
# to REC IN L (nothing in R: a mono take on both channels).
recording = s("rec") > sp.Rational(1, 2)
for c in ("left", "right"):
    LAW.let(f"take_{c}", sp.Piecewise((s(f"rec_{c}"), recording), (0, True)))
# REC IN VIDEO (yellow RCA, composite): the take records frames only when the input carries video. Its sync
# detector holds `rec_video_sync` at 1 on each sync tip (below crt_video.SYNC_SLICE) and lets it fall over
# `rec_sync_hold` seconds (a few lines); above half, video is present and `take_video` records the input.
_tip = s("rec_video") < crt_video.SYNC_SLICE
LAW.let("rec_video_sync_next", sp.Piecewise(
    (1, _tip), (sp.Max(0, s("rec_video_sync") - s("dt")/s("rec_sync_hold")), True)))
video_seen = s("rec_video_sync") > sp.Rational(1, 2)
LAW.let("take_video", sp.Piecewise((s("rec_video"), recording & video_seen), (0, True)))
LAW.let("take_video_present", sp.Piecewise((1, recording & video_seen), (0, True)))
VIDEO = crt_video.scan_laws(LAW, "video", {w: s(f"video_picture_{w}") for w in crt_video.WIRES}, "video")

# Playback reads the loaded audio sample at each step. The indicator follows
# that read with asymmetric LED rise/fall; led_supply is the caller's measured
# supply fraction, allowing a brownout or contact flicker in the same dt path.
LAW.let("disk_read", sp.Piecewise((1, (playing & (s("length") > 0)) | recording), (0, True)))
_target = s("disk_read") * sp.Min(1, sp.Max(0, s("power"))) * sp.Min(1, sp.Max(0, s("led_supply")))
_tau = sp.Piecewise((sp.Rational(25, 1000), _target > s("disk_led_level")),
                    (sp.Rational(80, 1000), True))
LAW.let("disk_led_level_next", sp.Min(1, sp.Max(0,
    s("disk_led_level") + s("dt") * (_target - s("disk_led_level")) / _tau)))

STAGES = (("sampler", ["left_next", "right_next", "position_left_next", "position_right_next",
                       *VIDEO, "disk_read", "take_left", "take_right",
                       "take_video", "take_video_present", "rec_video_sync_next"]),
          ("led", ["disk_led_level_next"]))

PARAMS = dict(position_left=0.0, position_right=0.0, length=0.0, play=0.0, level=0.5,
              rec=0.0, rec_left=0.0, rec_right=0.0, rec_video=0.0, rec_video_sync=0.0,
              rec_sync_hold=0.0005,
              power=1.0, led_supply=1.0, disk_read=0.0, disk_led_level=0.0,
              left_sample=0.0, right_sample=0.0, left=0.0, right=0.0,
              am_left=0.0, am_right=0.0, am_depth=1.0, fm_left=0.0, fm_right=0.0, fm_depth=0.5,
              video_r=0.0, video_g=0.0, video_b=0.0, video_key=0.0, video_pixel=0.0, video_line=0.0,
              video_picture_r=0.0, video_picture_g=0.0, video_picture_b=0.0, video_picture_key=0.0,
              video_pixels=64.0, video_lines=48.0, video_h_retrace=8.0, video_v_retrace=4.0,
              video_pixel_rate=48000.0)


def stage_laws():
    return LAW.stage_laws(STAGES)


#: the caller's lookups (data, not law): each column is the loaded medium's
#: value where the step reads it. `sample` is the disk's sound, its channels
#: in seconds (a mono sound serves both); loading it sets `length`.
#: `frame_store` is its picture, its channels R, G, B and alpha (an image
#: without alpha is opaque),
#: resampled to video_pixels by video_lines.
LOOKUPS = {
    "left_sample": {"media": "sample", "kind": "audio", "channel": 0, "at": ["position_left"]},
    "right_sample": {"media": "sample", "kind": "audio", "channel": 1, "at": ["position_right"]},
    **{f"video_picture_{c}": {"media": "frame_store", "kind": "image", "channel": k,
                              "at": ["video_pixel", "video_line"], "grid": ["video_pixels", "video_lines"]}
       for k, c in enumerate(crt_video.WIRES)},
}
MEDIA_SETS = {"sample": {"length": "duration"}}
#: what a medium holds before anything is loaded: {media: (file name, writer(path))}
MEDIA_START = {"frame_store": ("test_card.png", crt_video.test_card)}
