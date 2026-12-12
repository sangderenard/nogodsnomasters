"""Big LED seven-segment readouts behind a smoked window, the kind a UPS or a
bench supply wears on its face.

A readout is a FIELD: a row of digits, each a moulded carrier with its seven
hexagonal segments and decimal point, the segments in one LED colour (blue,
red or green, `COLOURS`), lit or dark by the text the field shows. A field
names the law column it reads and its format (`field["column"]`,
`field["format"]`), so whatever runs the machine can re-light it as the
value moves; a BAR is a row of segments lit up to a fraction. The window is
a thin smoked panel in front of them all, its legends printed beside each
field (label_region on the field's first digit).

The segments are drawn as the LCD-style numerals of a 7-segment LED module:
slanted a few degrees, their ends mitred to points, a hair of gap between
neighbours.
"""
from __future__ import annotations

import math

import numpy as np

import led_parts
from machines import MachinePart

COLOURS = ("blue", "red", "green")
#: a digit's width and its segments' stroke as fractions of its height, the
#: gap between neighbouring segments, its slant
WIDTH, STROKE, GAP, SLANT_DEG = 0.56, 0.13, 0.012, 7.0
#: which segments each character lights
GLYPHS = {
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
    "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g", " ": "", "A": "abcefg", "b": "cdefg", "C": "adef",
    "c": "deg", "d": "bcdeg", "E": "adefg", "F": "aefg", "H": "bcefg", "h": "cefg", "L": "def", "n": "ceg",
    "o": "cdeg", "P": "abefg", "r": "eg", "t": "defg", "U": "bcdef", "u": "cde", "y": "bcdfg",
}


def _segments(h):
    """{letter: hexagon corners (x, y) about the digit's centre, counter-
    clockwise seen from the front} for a digit `h` tall, slanted."""
    w, s, g = WIDTH * h, STROKE * h, GAP * h
    x0, x1 = -0.5 * w + 0.5 * s, 0.5 * w - 0.5 * s
    y_top, y_bot = 0.5 * h - 0.5 * s, -0.5 * h + 0.5 * s

    def run(p, q):
        p, q = np.asarray(p, float), np.asarray(q, float)
        e = (q - p) / np.linalg.norm(q - p)
        n = np.array((-e[1], e[0]))
        p, q = p + e * g, q - e * g
        hs = 0.5 * s
        return [p, p + e * hs - n * hs, q - e * hs - n * hs, q, q - e * hs + n * hs, p + e * hs + n * hs]

    out = {"a": run((x0, y_top), (x1, y_top)), "g": run((x0, 0.0), (x1, 0.0)), "d": run((x0, y_bot), (x1, y_bot)),
           "f": run((x0, 0.0), (x0, y_top)), "b": run((x1, 0.0), (x1, y_top)),
           "e": run((x0, y_bot), (x0, 0.0)), "c": run((x1, y_bot), (x1, 0.0))}
    k = math.tan(math.radians(SLANT_DEG))
    slant = lambda q: (q[0] + k * q[1], q[1])                     # noqa: E731
    fixed = {}
    for name, poly in out.items():
        poly = [slant(q) for q in poly]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
        fixed[name] = poly if area > 0 else poly[::-1]
    return fixed


def _lens(colour, lit):
    m = led_parts.LENS[colour]
    return m if lit else m + "-off"


def _segment(identity, centre, poly, face_z, material, **attrs):
    c = np.array((centre[0], centre[1], face_z))
    corners = [(q[0], q[1], 0.0) for q in poly]
    pts = np.array(corners)
    half = np.maximum(0.5 * (pts.max(0) - pts.min(0)), 0.0004)
    mid = 0.5 * (pts.max(0) + pts.min(0))
    return MachinePart(identity, "structural-member", tuple((c + mid).tolist()), tuple(half.tolist()),
                       mass_kg=0.00005, material=material, part_role="indicator",
                       attributes={"shape": "panel", "panel_corners_m": (pts - mid).tolist(),
                                   "panel_thickness_m": 0.0006, **attrs})


def field(identity, name, text, x, y, face_z, *, height=0.012, colour="blue", column=None, fmt=None,
          label=None, dot_at=None):
    """A readout of len(`text`) digits, its left digit's centre at (x, y)
    on a face at `face_z`: [carriers, segments, points]. `dot_at` lights
    that digit's decimal point."""
    if colour not in COLOURS:
        raise ValueError(f"a readout is {COLOURS}, not {colour!r}")
    segs = _segments(height)
    pitch = (WIDTH + 0.30) * height
    parts = []
    spec = {"field": name, "digits": len(text), "column": column, "format": fmt, "colour": colour,
            "height_m": height, "shows": text}
    for i, ch in enumerate(text):
        cx = x + i * pitch
        attrs = {"seven_segment": {**spec, "index": i}} if i else {"seven_segment": dict(spec, index=0)}
        if i == 0 and label:
            attrs["control_label"] = label
            attrs["label_region"] = {"centre": [x + 0.5 * (len(text) - 1) * pitch, y + 0.5 * height + 0.004,
                                                face_z + 0.0012],
                                     "half": [0.5 * len(text) * pitch, 0.002]}
        carrier = MachinePart(f"{identity}.{name}_digit_{i}", "structural-member", (cx, y, face_z + 0.0005),
                              (0.5 * pitch - 0.0004, 0.5 * height + 0.0015, 0.0005), mass_kg=0.001,
                              material="black_matte_paint", part_role="display-digit", attributes=attrs)
        parts.append(carrier)
        lit = GLYPHS.get(ch, "")
        for letter, poly in segs.items():
            parts.append(_segment(f"{identity}.{name}_digit_{i}_{letter}", (cx, y), poly, face_z + 0.0013,
                                  _lens(colour, letter in lit), segment=letter))
        r = 0.55 * STROKE * height
        dx = 0.5 * WIDTH * height + 0.12 * height - math.tan(math.radians(SLANT_DEG)) * 0.5 * height
        dot = [(dx + r * math.cos(t), -0.5 * height + 0.5 * STROKE * height + r * math.sin(t))
               for t in np.linspace(0, 2 * math.pi, 8, endpoint=False)]
        parts.append(_segment(f"{identity}.{name}_digit_{i}_dp", (cx, y), dot, face_z + 0.0013,
                              _lens(colour, dot_at == i), segment="dp"))
    return parts


def bar(identity, name, fraction, x, y, face_z, *, cells=10, length=0.040, height=0.004, colour="blue",
        column=None, label=None):
    """A horizontal bar of `cells` segments from (x, y) rightward, lit up to
    `fraction`."""
    pitch = length / cells
    lit = int(round(max(0.0, min(1.0, fraction)) * cells))
    parts = []
    for k in range(cells):
        cx = x + (k + 0.5) * pitch
        hw = 0.5 * pitch - 0.0004
        poly = [(-hw, -0.5 * height), (hw, -0.5 * height), (hw, 0.5 * height), (-hw, 0.5 * height)]
        attrs = {"bar": {"field": name, "cells": cells, "index": k, "column": column, "colour": colour}}
        if k == 0 and label:
            attrs["control_label"] = label
        parts.append(_segment(f"{identity}.{name}_cell_{k}", (cx, y), poly, face_z + 0.0013,
                              _lens(colour, k < lit), **attrs))
    return parts


def window(identity, centre, half, face_z):
    """The smoked window in front of the readouts: its black surround on the
    panel and the smoked pane over them."""
    cx, cy = centre
    return [MachinePart(f"{identity}.display_surround", "structural-member", (cx, cy, face_z + 0.0004),
                        (half[0] + 0.003, half[1] + 0.003, 0.0004), mass_kg=0.01, material="black_matte_paint",
                        part_role="structure"),
            MachinePart(f"{identity}.display_window", "structural-member", (cx, cy, face_z + 0.0024),
                        (half[0], half[1], 0.0006), mass_kg=0.02, material="smoked-glass",
                        part_role="display-window", attributes={"in_view": True})]
