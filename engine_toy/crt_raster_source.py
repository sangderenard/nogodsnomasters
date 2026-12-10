"""The raster video source: a frame store and its scan generator, an external
instrument that turns a lab scope into a picture monitor through its X-Y
inputs and its Z axis.

A picture is read from a floppy disk into the frame store: `raster_pixels`
by `raster_lines` brightness values (0 black .. 1 white). The scan walks it
line by line, top line first, at `raster_pixel_rate` pixels a second; each
line is followed by a horizontal retrace of `raster_h_retrace` pixel times,
each frame by a vertical retrace of `raster_v_retrace` line times.

Outputs, volts at the instrument's BNCs:
  raster_x     the line ramp: -raster_x_amplitude at a line's first pixel to
               +raster_x_amplitude at its last, swinging back through the
               retrace (a real sawtooth's flyback, not a jump);
  raster_y     the frame ramp: +raster_y_amplitude on the top line down to
               -raster_y_amplitude on the bottom, back up through the
               vertical retrace;
  raster_z     the brightness for a scope's Z axis, positive to blank (a lab
               scope's polarity, crt_emitter): `raster_z_black` volts for
               black, `raster_z_white` for white, `raster_z_blank` through
               both retraces;
  raster_sync  `raster_sync_level` volts through the horizontal retrace,
               0 otherwise (a line sync for EXT TRIG).

X IN and Y IN (`raster_x_input`, `raster_y_input`, volts) are summed into
the X and Y outputs: a tone generator patched in wobbles the picture. The
SCAN switch (`raster_scan`, 1 RUN, 0 OFF) stops the frame store: then the
instrument is a pass-through, X OUT and Y OUT are its inputs and Z OUT is
0 V (the beam on), so the bench draws whatever the inputs carry (two tones:
a Lissajous figure).

`raster_video` is the frame store's value at this step's position: the
caller's lookup, from the last step's `raster_pixel` and `raster_line` (the
same rule as the TV station's `station_video`, crt_tv_board). The disk is
data, not law.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

LAW = LawSystem()
let = LAW.let

px, ln = s("raster_pixel"), s("raster_line")
n_px, n_ln = s("raster_pixels"), s("raster_lines")
line_len = n_px + s("raster_h_retrace")
frame_len = n_ln + s("raster_v_retrace")

# ---- the scan position: advance, wrap the line, step the frame
x_adv = px + s("dt")*s("raster_pixel_rate")
wrap = x_adv >= line_len
let("raster_pixel_next", sp.Piecewise((x_adv - line_len, wrap), (x_adv, True)))
let("raster_line_next", sp.Piecewise(
    (sp.Piecewise((0, ln + 1 >= frame_len), (ln + 1, True)), wrap), (ln, True)))

# ---- the ramps, from the position this step reads
h_trace = px < n_px
v_trace = ln < n_ln
h_unit = sp.Piecewise((px/n_px, h_trace), (1 - (px - n_px)/s("raster_h_retrace"), True))
v_unit = sp.Piecewise((ln/n_ln, v_trace), (1 - (ln - n_ln)/s("raster_v_retrace"), True))
# the SCAN switch: RUN plays the frame store, OFF stops it and the
# instrument passes X IN and Y IN straight through, its Z output at 0 V
scan = s("raster_scan") > 0
on = sp.Piecewise((1, scan), (0, True))
let("raster_x_next", on*s("raster_x_amplitude")*(2*h_unit - 1) + s("raster_x_input"))
let("raster_y_next", on*s("raster_y_amplitude")*(1 - 2*v_unit) + s("raster_y_input"))

# ---- brightness and sync
video = sp.Min(sp.Max(s("raster_video"), 0), 1)
let("raster_z_next", sp.Piecewise(
    (0, sp.Not(scan)),
    (s("raster_z_black") + (s("raster_z_white") - s("raster_z_black"))*video, sp.And(h_trace, v_trace)),
    (s("raster_z_blank"), True)))
let("raster_sync_next", sp.Piecewise((s("raster_sync_level"), sp.Not(h_trace)), (0, True)))

STAGES = (
    ("raster_scan", ["raster_x_next", "raster_y_next", "raster_z_next", "raster_sync_next",
                     "raster_pixel_next", "raster_line_next"]),
)

#: the panel's defaults: a 64 x 48 frame, the size the scope draws in real
#: time, about 12 frames a second at 48 kHz
PARAMS = dict(
    raster_pixel=0.0, raster_line=0.0, raster_video=0.0,
    raster_pixels=64.0, raster_lines=48.0, raster_h_retrace=8.0, raster_v_retrace=4.0,
    raster_pixel_rate=48000.0, raster_scan=1.0, raster_x_input=0.0, raster_y_input=0.0, raster_x_amplitude=0.5, raster_y_amplitude=0.4,
    raster_z_black=5.0, raster_z_white=-1.0, raster_z_blank=8.0, raster_sync_level=1.0,
)


def stage_laws():
    return LAW.stage_laws(STAGES)


#: the caller's lookup (data, not law): `raster_video` is the frame store's
#: brightness at the scan position. The floppy's picture is resampled to the
#: frame store's raster_pixels by raster_lines, 0 black .. 1 white.
LOOKUPS = {
    "raster_video": {"media": "frame_store", "kind": "image",
                     "at": ["raster_pixel", "raster_line"], "grid": ["raster_pixels", "raster_lines"]},
}
MEDIA_SETS = {}


def test_card(path, width=128, height=96):
    """A test card for the frame store: a grey ramp, a white circle, bars."""
    from PIL import Image, ImageDraw
    image = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(image)
    for x in range(width):
        draw.line([(x, 0), (x, height // 4)], fill=int(255 * x / (width - 1)))
    for k in range(8):
        draw.rectangle([k * width // 8, 3 * height // 4, (k + 1) * width // 8 - 1, height - 1],
                       fill=255 if k % 2 == 0 else 0)
    r = height // 4
    draw.ellipse([width // 2 - r, height // 2 - r, width // 2 + r, height // 2 + r], outline=255, width=3)
    image.save(path)


#: what a medium holds before anything is loaded: {media: (file name, writer(path))}
MEDIA_START = {"frame_store": ("test_card.png", test_card)}
