"""The raster scan generator: it turns an RGB video signal (crt_video) into
X, Y and Z, so a lab scope in X-Y mode with its Z axis driven becomes a
picture monitor, and a colour tube's three guns can be driven from the one
scan. It holds no picture of its own: whatever drives R, G and B IN (the A/V
sampler, through the receiver) is the picture.

The sync separator slices G IN (sync on green) at `crt_video.SYNC_SLICE`:
below it the signal is in sync. `raster_sync_time` is how long it has been in sync. When
a sync ends, the line ramp restarts; when a sync that lasted more than
`raster_v_sync_min` seconds (a vertical sync: whole lines of it) ends, the
frame ramp restarts too. Between syncs both ramps run on their own and
restart by themselves after `raster_line_period` and `raster_frame_period`
(set a little longer than the source's line and frame, as a monitor's hold
controls are, so the sync, not the free run, restarts them): with nothing on
G IN (0 V, blank, no sync) the raster free-runs, blank.

Outputs, volts at the instrument's BNCs:
  raster_x     the line ramp: -raster_x_amplitude at the line's start to
               +raster_x_amplitude `raster_trace_time` later, swinging back
               through the line sync (a sawtooth's flyback);
  raster_y     the frame ramp: +raster_y_amplitude at the frame's start to
               -raster_y_amplitude `raster_frame_trace` later, back up
               through the vertical sync;
  raster_z_<c> colour c's brightness for its gun of a colour tube (Z R, Z G
               and Z B OUT, on the back), positive to blank (a lab scope's
               polarity, crt_emitter): `raster_z_black` volts for black,
               `raster_z_white` for the colour at full, `raster_z_blank` in
               sync and past either trace; the three guns fire together;
  raster_z     a mono tube's Z (Z OUT): the same, for the channel the
               CHANNEL switch picks (`raster_channel`: 0 Y, the luma,
               crt_video.LUMA; 1 R; 2 G; 3 B);
  raster_sync  `raster_sync_level` volts while G IN is in sync, 0
               otherwise (a sync for EXT TRIG).

X IN and Y IN (`raster_x_input`, `raster_y_input`, volts) are summed into
the X and Y outputs: a tone generator patched in wobbles the picture. The
SCAN switch (`raster_scan`, 1 RUN, 0 OFF) stops the ramps: then X OUT and
Y OUT are the inputs and Z OUT is 0 V (the beam on), so the bench draws
whatever the inputs carry (two tones: a Lissajous figure).
"""
import sympy as sp

from crt_law_kit import LawSystem, s
import crt_video

LAW = LawSystem()
let = LAW.let

wires = {c: s(f"raster_video_{c}") for c in crt_video.COLOURS}
dt = s("dt")
in_sync = crt_video.in_sync(wires["g"])
sync_t = s("raster_sync_time")
ended = sp.And(sp.Not(in_sync), sync_t > 0)
long_ended = sp.And(ended, sync_t > s("raster_v_sync_min"))

# ---- the ramps' times this step: a sync's end restarts them
t_line = sp.Piecewise((0, ended), (s("raster_line_t"), True))
t_frame = sp.Piecewise((0, long_ended), (s("raster_frame_t"), True))
let("raster_sync_time_next", sp.Piecewise((sync_t + dt, in_sync), (0, True)))
line_on = t_line + dt
let("raster_line_t_next", sp.Piecewise((line_on - s("raster_line_period"), line_on >= s("raster_line_period")),
                                       (line_on, True)))
frame_on = t_frame + dt
let("raster_frame_t_next", sp.Piecewise((frame_on - s("raster_frame_period"), frame_on >= s("raster_frame_period")),
                                        (frame_on, True)))

# ---- the ramps: trace, then the flyback through the sync
def unit(x):
    return sp.Min(sp.Max(x, 0), 1)


h_unit = sp.Piecewise((1 - unit(sync_t/s("raster_h_flyback")), in_sync),
                      (unit(t_line/s("raster_trace_time")), True))
v_sync = sp.And(in_sync, sync_t > s("raster_v_sync_min"))
v_unit = sp.Piecewise((1 - unit((sync_t - s("raster_v_sync_min"))/s("raster_v_flyback")), v_sync),
                      (unit(t_frame/s("raster_frame_trace")), True))
scan = s("raster_scan") > 0
on = sp.Piecewise((1, scan), (0, True))
let("raster_x_next", on*s("raster_x_amplitude")*(2*h_unit - 1) + s("raster_x_input"))
let("raster_y_next", on*s("raster_y_amplitude")*(1 - 2*v_unit) + s("raster_y_input"))

# ---- brightness and sync
levels = {c: crt_video.level(w) for c, w in wires.items()}
traced = sp.And(sp.Not(in_sync), t_line < s("raster_trace_time"), t_frame < s("raster_frame_trace"))


def z(level):
    return sp.Piecewise(
        (0, sp.Not(scan)),
        (s("raster_z_black") + (s("raster_z_white") - s("raster_z_black"))*level, traced),
        (s("raster_z_blank"), True))


for c in crt_video.COLOURS:
    let(f"raster_z_{c}_next", z(levels[c]))
channel = s("raster_channel")
luma = sum(w*levels[c] for w, c in zip(crt_video.LUMA, crt_video.COLOURS))
mono = sp.Piecewise((luma, channel < sp.Rational(1, 2)), (levels["r"], channel < sp.Rational(3, 2)),
                    (levels["g"], channel < sp.Rational(5, 2)), (levels["b"], True))
let("raster_z_next", z(mono))
let("raster_sync_next", sp.Piecewise((s("raster_sync_level"), in_sync), (0, True)))

STAGES = (
    ("raster_scan", ["raster_x_next", "raster_y_next", "raster_z_next",
                     *(f"raster_z_{c}_next" for c in crt_video.COLOURS), "raster_sync_next",
                     "raster_sync_time_next", "raster_line_t_next", "raster_frame_t_next"]),
)

#: the panel's defaults, matched to the A/V sampler's picture (64 x 48 pixels
#: at 48 000 a second, 8 pixel times of line retrace, 4 lines of frame
#: retrace): the trace is 64 pixel times, the frame 48 lines of 72; the hold
#: periods 2 % longer than the source's line (1.5 ms) and frame (78 ms)
PARAMS = dict(
    **{f"raster_video_{c}": 0.0 for c in crt_video.COLOURS}, raster_channel=0.0,
    **{f"raster_z_{c}": 0.0 for c in crt_video.COLOURS}, raster_sync_time=0.0, raster_line_t=0.0, raster_frame_t=0.0,
    raster_trace_time=64.0/48000.0, raster_frame_trace=48.0*72.0/48000.0,
    raster_line_period=1.02*72.0/48000.0, raster_frame_period=1.02*52.0*72.0/48000.0,
    raster_h_flyback=8.0/48000.0, raster_v_flyback=3.0*72.0/48000.0, raster_v_sync_min=0.5e-3,
    raster_scan=1.0, raster_x_input=0.0, raster_y_input=0.0, raster_x_amplitude=0.5, raster_y_amplitude=0.4,
    raster_z_black=5.0, raster_z_white=-1.0, raster_z_blank=8.0, raster_sync_level=1.0,
)


def stage_laws():
    return LAW.stage_laws(STAGES)


LOOKUPS = {}
MEDIA_SETS = {}
