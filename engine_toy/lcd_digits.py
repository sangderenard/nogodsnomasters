"""Segmented LCD objects for the tone generator's frequency window.

Five large whole-number slots and two smaller fractional slots share one
illuminated glass. The fixed Hz mark and switchable k annunciator are authored
strokes, so the digit atlas only has to cover decimal numerals.
"""
from __future__ import annotations

import math

from machines import MachinePart

# Standard seven-segment order: top, upper right, lower right, bottom,
# lower left, upper left, centre.
SEGMENTS = {
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd",
    "4": "fgbc", "5": "afgcd", "6": "afgecd", "7": "abc",
    "8": "abcdefg", "9": "abcdfg", " ": "",
}
SLOT_X_M = (-0.024, -0.018, -0.012, -0.006, 0.0, 0.009, 0.014)
SLOT_COUNT = len(SLOT_X_M)
K_X_M = 0.0195
SEGMENT_Z_M = 0.0013


def frequency_state(frequency: float) -> tuple[str, bool]:
    """Choose Hz or kHz and return seven glyphs plus the k annunciator."""
    if not math.isfinite(frequency) or not 0 <= frequency <= 99999.99:
        raise ValueError("The LCD frequency is outside its range")
    kilo = frequency >= 1000.0
    shown = frequency / 1000.0 if kilo else frequency
    return f"{shown:08.2f}".replace(".", ""), kilo


def frequency_glyphs(frequency: float) -> str:
    return frequency_state(frequency)[0]


def frequency_keys(channel: str, frequency: float) -> dict[str, int]:
    """Select the baked per-slot glyph and k-annunciator keys for one display."""
    glyphs, kilo = frequency_state(frequency)
    return {**{f"{channel}/lcd_digit_{slot}": int(glyph)
               for slot, glyph in enumerate(glyphs)},
            f"{channel}/lcd_k": int(kilo)}


def _stroke(identity, center, a, b, width, face_z, *, annunciator=None):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy)
    along = (dx / length, dy / length, 0.0)
    across = (dy / length, -dx / length, 0.0)
    attrs = {"box_axes": [list(across), list(along), [0.0, 0.0, 1.0]]}
    if annunciator:
        attrs["annunciator"] = annunciator
    return MachinePart(identity, "structural-member",
                       (center[0] + 0.5 * (ax + bx), center[1] + 0.5 * (ay + by),
                        face_z + SEGMENT_Z_M),
                       (0.5 * width, 0.5 * length, 0.00010),
                       mass_kg=0.000001, material="lcd-segment-ink",
                       part_role="display-segment", attributes=attrs)


def digit_parts(identity: str, x: float, y: float, face_z: float, glyphs: str):
    if len(glyphs) != SLOT_COUNT or any(g not in SEGMENTS for g in glyphs):
        raise ValueError("LCD glyphs must be seven decimal digits or blanks")
    parts = []
    for slot, glyph in enumerate(glyphs):
        cx = x + SLOT_X_M[slot]
        scale = 1.0 if slot < 5 else 0.65
        cy = y if slot < 5 else y - 0.0015
        for segment in SEGMENTS[glyph]:
            if segment in "adg":
                py = cy + {"a": 0.0042, "g": 0.0, "d": -0.0042}[segment] * scale
                px = cx
                half = (0.00155 * scale, 0.00030 * scale, 0.00010)
            else:
                px = cx + (0.00175 if segment in "bc" else -0.00175) * scale
                py = cy + (0.00215 if segment in "bf" else -0.00215) * scale
                half = (0.00028 * scale, 0.00172 * scale, 0.00010)
            parts.append(MachinePart(
                f"{identity}.readout_digit_{slot}_{segment}", "structural-member",
                (px, py, face_z + SEGMENT_Z_M), half,
                mass_kg=0.000002, material="lcd-segment-ink", part_role="display-segment",
                attributes={"digit_slot": slot, "segment": segment}))
    parts.append(MachinePart(
        f"{identity}.readout_decimal", "structural-member",
        (x + 0.0044, y - 0.0042, face_z + SEGMENT_Z_M),
        (0.00032, 0.00032, 0.00010), mass_kg=0.000001,
        material="lcd-segment-ink", part_role="display-segment",
        attributes={"digit_slot": 4, "segment": "decimal"}))
    return parts


def unit_parts(identity: str, x: float, y: float, face_z: float, *, kilo: bool):
    """Physical fixed Hz strokes and the independently switchable k mark."""
    strokes = [
        ("H_left", (0.024, -0.0042), (0.024, 0.0012), None),
        ("H_right", (0.027, -0.0042), (0.027, 0.0012), None),
        ("H_bar", (0.024, -0.0015), (0.027, -0.0015), None),
        ("z_top", (0.0295, 0.0012), (0.033, 0.0012), None),
        ("z_slant", (0.033, 0.0012), (0.0295, -0.0042), None),
        ("z_bottom", (0.0295, -0.0042), (0.033, -0.0042), None),
    ]
    if kilo:
        strokes += [
            ("k_stem", (0.018, -0.0042), (0.018, 0.0012), "k"),
            ("k_upper", (0.018, -0.0014), (0.021, 0.0012), "k"),
            ("k_lower", (0.018, -0.0014), (0.021, -0.0042), "k"),
        ]
    return [_stroke(f"{identity}.readout_unit_{name}", (x, y), a, b, 0.00042, face_z,
                    annunciator=annunciator)
            for name, a, b, annunciator in strokes]
