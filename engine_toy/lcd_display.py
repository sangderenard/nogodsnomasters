"""A square pixel display, and the 2U FFT analyser that shows a rolling
spectrogram on it.

The display (`lcd_module`) is an insert like the tone cell: any machine can
seat it in a cutout of its panel. Its parts:
  * the bezel, a black moulded frame proud of the panel, and its four
    screws;
  * the screen: one flat part whose material is `display-screen` and whose
    `display` declaration says what it shows: its pixels (cols x rows), their
    pitch, the stripe layout (RGB stripes, a dark gap: a composite LED
    screen), the column that feeds it, and the two ways it can be drawn:
    "texture" (fft_spectrogram.SpectrogramScreen's picture, enlarged
    nearest-neighbour so the pixel pitch shows) or "mono" (one emissive
    colour kept at the picture's average, where a texture cannot be drawn
    fast enough);
  * behind the panel, its driver board with the controller chip and the
    flex ribbon to the host's board.

The analyser (`fft_analyser`) is a 2U rack unit: the display at the left of
its panel, the SIZE dial (FFT sizes, powers of two from 64 to 16384), the
WINDOW and OVERLAP switches and an INPUT level knob, the input BNC on the
front and a through on the back. Its board's law declares the Nodus row that
does the transform: `nodus.fftfree`, configured by the U64[40] tensor
fft_spectrogram.fftfree_config writes from the dial.
"""
from __future__ import annotations

import fft_spectrogram as fs
import lab_instrument as lab
import synth_rack_parts as synth
import tone_generator_parts as tone
from light_table_parts import AXIS, _contact, _machine
from machines import MachinePart

#: the display: its active area's half side, the bezel's border and height
#: proud of the panel, its pixels
SCREEN_HALF, BEZEL_BORDER, BEZEL_PROUD = 0.0300, 0.0045, 0.0025
PIXELS = (64, 64)


def _part(identity, centre, half, material, role, mass=0.002, **attrs):
    return MachinePart(identity, "structural-member", tuple(float(v) for v in centre),
                       tuple(float(v) for v in half), mass_kg=mass, material=material,
                       part_role=role, attributes=attrs)


def lcd_module(identity, x, y, face_z, *, pixels=PIXELS, half=SCREEN_HALF, source="spectrogram",
               column="spectrogram", mode="texture", touch=False, frame=None, layout="rgb-stripe"):
    """A display seated in a panel whose front face is at `face_z`,
    centred at (x, y): (parts, lines). `half`: the active area's half side,
    or (half width, half height) for a wide panel. Its screen part carries
    the `display` declaration a page draws it from; `frame` names the
    columns of an RGB frame a row draws ({"red", "green", "blue"}), for a
    screen fed a picture rather than a column. `touch`: a projected-
    capacitive touch layer over the screen (a cover glass bonded to it) and
    its controller on the driver board, reporting TOUCHED, TOUCH_X and
    TOUCH_Y (0 .. 1) to the host's law. `layout`: "rgb-stripe" (an old
    composite LED or segment panel: each pixel drawn as its three stripes and
    a dark gap, enlarged nearest-neighbour) or "tft" (a modern colour panel at
    its own resolution: one texel a pixel, filtered smooth)."""
    cols, rows = pixels
    hx, hy = (half, half) if not isinstance(half, (tuple, list)) else half
    outer_x, outer_y = hx + BEZEL_BORDER, hy + BEZEL_BORDER
    z = face_z
    bezel = _part(f"{identity}.display", (x, y, z + 0.5 * BEZEL_PROUD), (outer_x, outer_y, 0.5 * BEZEL_PROUD),
                  "black_matte_paint", "display-bezel", 0.02,
                  shape="rounded-loft", loft_normal=list(AXIS), loft_u=[1.0, 0.0, 0.0],
                  loft_half_m=[outer_x, outer_y], loft_radius_m=0.003,
                  loft_profile_m=[[0.0, -0.5 * BEZEL_PROUD], [0.0008, 0.5 * BEZEL_PROUD],
                                  [BEZEL_BORDER - 0.0006, 0.5 * BEZEL_PROUD],
                                  [BEZEL_BORDER, -0.5 * BEZEL_PROUD + 0.0004]],
                  loft_cap=False)
    screen = _part(f"{identity}.display_screen", (x, y, z + 0.0006), (hx, hy, 0.0006),
                   "display-screen", "display-screen", 0.01,
                   display={"pixels": [cols, rows], "pitch_m": 2.0 * hx / cols,
                            **({"frame": dict(frame)} if frame else {}),
                            "layout": layout, **({"subpixel_texels": fs.SUBPIXEL} if layout == "rgb-stripe" else {}),
                            "source": source, "column": column, "modes": ["texture", "mono"],
                            "mode": mode, "filter": "nearest", "face_normal": list(AXIS)})
    parts = [bezel, screen]
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(_part(f"{identity}.display_screw_{'l' if sx < 0 else 'r'}{'b' if sy < 0 else 't'}",
                               (x + sx * (outer_x - 0.0022), y + sy * (outer_y - 0.0022), z + BEZEL_PROUD + 0.0004),
                               (0.0011, 0.0011, 0.0004), "black_matte_paint", "fastener", 0.0005,
                               shape="drum", drum_axis=list(AXIS), drum_radius_m=0.0011,
                               drum_length_m=0.0008))
    # behind the panel: the driver board, its controller, the flex to the host
    board_z = z - 0.004 - 0.0008
    parts.append(_part(f"{identity}.display_driver", (x, y, board_z), (outer_x, outer_y, 0.0008), "fr4-laminate",
                       "circuit-board", 0.02, in_view=True))
    parts.append(_part(f"{identity}.display_controller", (x - 0.008, y - 0.010, board_z - 0.0014),
                       (0.007, 0.007, 0.0006), "black_matte_paint", "ic-package", 0.001))
    parts.append(_part(f"{identity}.display_flex", (x, y - outer_y - 0.006, board_z - 0.0004),
                       (0.010, 0.006, 0.0001), "kapton", "flex-ribbon", 0.0005))
    lines = [_contact(f"{identity}.display_holds_screen", bezel.identity, screen.identity),
             _contact(f"{identity}.display_on_driver", screen.identity, f"{identity}.display_driver"),
             _contact(f"{identity}.driver_holds_controller", f"{identity}.display_driver",
                      f"{identity}.display_controller"),
             _contact(f"{identity}.driver_to_flex", f"{identity}.display_driver", f"{identity}.display_flex")]
    if touch:
        glass = _part(f"{identity}.touch_glass", (x, y, z + 0.0014), (hx + 0.001, hy + 0.001, 0.00035),
                      "clear-glass", "touch-glass", 0.004,
                      touch={"kind": "projected-capacitive", "points": 1, "reports": ["touched", "touch_x",
                                                                                       "touch_y"],
                             "rate_hz": 100.0, "face_normal": list(AXIS)})
        chip = _part(f"{identity}.touch_controller", (x + 0.010, y - 0.010, board_z - 0.0012),
                     (0.0025, 0.0025, 0.0004), "black_matte_paint", "ic-package", 0.0003,
                     chip={"part": "FT5316", "bus": "I2C", "reports": ["touched", "touch_x", "touch_y"]})
        parts += [glass, chip]
        lines += [_contact(f"{identity}.screen_holds_touch_glass", screen.identity, glass.identity),
                  _contact(f"{identity}.driver_holds_touch_controller", f"{identity}.display_driver",
                           chip.identity)]
    return parts, lines


def lcd_display(*, pixels=PIXELS):
    """The display on its own, catalogued for a close look."""
    m = _machine("lcd-display", "Square pixel display",
                 "A 64 x 64 composite LED pixel display in its bezel, with its driver board behind.")
    m.parts, m.lines = lcd_module("lcd-display", 0.0, 0.05, 0.0, pixels=pixels)
    return m


SIZE_LABELS = tuple(str(n) for n in fs.FFT_SIZES)
OVERLAPS = ("50", "75", "87.5")


def fft_analyser(*, size=2048, window="hann", overlap=0.75, rack=True):
    """The 2U FFT analyser: a rolling spectrogram on its square display, the
    SIZE dial turning the transform through powers of two."""
    identity = "fft-analyser"
    config = fs.fftfree_config(size, window=window, overlap=overlap)
    law = {"module": "fft_spectrogram", "stages": ["analyse"], "rows": "frame",
           "nodus_row": {"row": "nodus.fftfree", "config": config,
                         "config_from": {"fft_size": "words 1 and 17", "window": "word 31",
                                         "overlap": "word 18 (the hop)"},
                         "work": "real batched (operation 1), magnitudes out"},
           "parameters": {"fft_size": float(size), "overlap": float(overlap)}}
    host, (cx, cy), face = synth.rack_chassis(identity, "FFT analyser",
                                              "A rolling spectrogram on a square pixel display; the "
                                              "SIZE dial turns the transform through powers of two.",
                                              units=2, depth=0.20, law=law, rated_w=18.0, rack=rack)
    room = synth.panel_room(2)
    half = min(SCREEN_HALF, room - BEZEL_BORDER - 0.0015)
    left = -synth.PANEL_ROOM_HALF_WIDTH + 0.012
    dx = left + half + BEZEL_BORDER
    parts, lines = lcd_module(identity, dx, cy, face, half=half)
    host.parts += parts
    host.lines += [*lines, _contact(f"{identity}.case_holds_display", host.parts[0].identity, parts[0].identity)]
    # the controls: a fascia to the display's right
    knobs = [synth._switch("fft_size", "SIZE 2^n", SIZE_LABELS, 240.0),
             synth._switch("window", "WINDOW", fs.WINDOWS, 90.0),
             synth._switch("overlap", "OVERLAP %", OVERLAPS, 60.0),
             synth._level("input_level", "INPUT")]
    pitch = 2 * synth.KNOB_ITEM + 0.010
    x0 = dx + half + BEZEL_BORDER + 0.022
    fascia_half = (0.5 * len(knobs) * pitch + 0.006, room - lab.CONTROL_BEVEL["width"] - 0.001)
    fx = x0 + fascia_half[0] - 0.006
    fascia, bevel = lab.control_area(identity, "fascia", (fx, cy), fascia_half, face)
    host.parts += [fascia, bevel]
    host.lines += [_contact(f"{identity}.case_to_fascia", host.parts[0].identity, fascia.identity),
                   _contact(f"{identity}.case_to_fascia_bevel", host.parts[0].identity, bevel.identity)]
    fface = face + lab.FASCIA_THICKNESS
    row_y = cy + 0.5 * tone.LABEL_BAND
    label_y = row_y - lab.KNOB_RADIUS - tone.LABEL_GAP - tone.LABEL_HALF[1] - 0.004
    sizes = list(fs.FFT_SIZES)
    turned = {"fft_size": sizes.index(size), "window": list(fs.WINDOWS).index(window),
              "overlap": [0.5, 0.75, 0.875].index(overlap)}
    for k, (name, text, extra, angle) in enumerate(knobs):
        x = x0 + (k + 0.5) * pitch
        if name in turned:                           # the switch's pointer at its position
            n = len(extra["control_positions"])
            angle = angle + extra["control_sweep_deg"] * turned[name] / max(n - 1, 1)
        kp, kl = lab.knob(identity, name, x, row_y, fface, {
            "control_role": name, "control_label": text,
            "label_region": synth._label(x, label_y, fface), **extra}, angle_deg=angle)
        host.parts += kp
        host.lines += [*kl, _contact(f"{identity}.fascia_holds_{name}", fascia.identity, kp[0].identity)]
    # the input on the front, right of the controls; its through on the back
    jx = x0 + len(knobs) * pitch + 0.030
    host.parts.append(lab.bnc_jack(identity, "input", jx, cy + 0.006, face, AXIS, label="INPUT",
                                   carries="input", flow="in"))
    host.parts += synth.connector_grid.rear_grid(host, identity, [
        ("through", "THRU", "input", "out", "SIGNAL"),
        ("spectrum", "SPECTRUM", "spectrogram", "out", "SIGNAL")])
    host.attributes = {**getattr(host, "attributes", {}), "display_demo": {"size": size, "window": window}}
    return host


LCD_PARTS = {"lcd-display": lcd_display, "fft-analyser": fft_analyser}
