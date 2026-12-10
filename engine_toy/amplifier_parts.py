"""A stereo power amplifier, two rack units tall: a VU meter and a LEVEL
knob for each channel on the front; the line inputs, the mains inlet and
its rocker on the back. Built as a lab instrument (lab_instrument); its law
is crt_amplifier.

What it declares for a page:

  meter     a VU meter's face under its glass: `meter` = {"column": the
            needle's deflection (a share of full scale), "zero": where 0 VU
            stands on it, "sweep_deg": the needle's arc, "label", "audio":
            {"column", "channel"}: what the channel's output plays on the
            computer's speaker on that side}. The page draws the needle.
  level     a knob on `level_<c>`, stepping by a factor.
  back      IN L and IN R, BNCs carrying "left_input" and "right_input".
"""
from __future__ import annotations

import lab_instrument as lab
from light_table_parts import AXIS, _contact, _machine
from machines import MachinePart
import tone_generator_parts as tone
import crt_amplifier

#: a VU meter's window, its bezel, and the arc its needle swings through
METER_HALF, METER_BEZEL, METER_SWEEP_DEG = (0.030, 0.0135), 0.0025, 90.0
PANEL_MARGIN, GAP = 0.006, 0.03
ITEM_HALF_WIDTHS = (*(METER_HALF[0] + METER_BEZEL,) * 2,
                    *(max(lab.SCALE_RING[1], tone.LABEL_HALF[0]),) * 2)
ROW_HALF_HEIGHT = METER_HALF[1] + METER_BEZEL
FASCIA_HALF, ITEM_X = lab.control_strip(ITEM_HALF_WIDTHS, row_half_height=ROW_HALF_HEIGHT,
                                        label_band=tone.LABEL_BAND, gap=GAP,
                                        inset=tone.FASCIA_INSET)
FRONT_HALF = (FASCIA_HALF[0] + PANEL_MARGIN + lab.BORDER, FASCIA_HALF[1] + PANEL_MARGIN + lab.BORDER)
DEPTH = 0.15
FRONT_Y = lab.front_y(FRONT_HALF)
FACE_Z = DEPTH + lab.FASCIA_THICKNESS
ROW_Y = FRONT_Y


def label_region(x, radius):
    half = tone.LABEL_HALF
    return {"center_m": [x, ROW_Y - radius - tone.LABEL_GAP - half[1], FACE_Z + 0.0002],
            "half_extent_m": list(half), "normal": list(AXIS)}


def amplifier(mount=None):
    """The stereo amplifier; in its rack form with `mount` (lab_instrument.mounted)."""
    identity = "stereo-amplifier"
    m = _machine(identity, "Stereo amplifier",
                 "A two-channel power amplifier with a VU meter and a level control on each "
                 "channel; line inputs on the back.")
    case, *hull = lab.hull(identity, FRONT_HALF, DEPTH)
    fascia, bevel = lab.control_area(identity, "fascia", (0.0, FRONT_Y), FASCIA_HALF, DEPTH)
    m.parts = [case, *hull, fascia, bevel,
               lab.law_board(identity, FRONT_HALF, DEPTH, {"module": "crt_amplifier",
                             "stages": ["amplifier"], "rows": "sample"})]
    zero = float(crt_amplifier.VU_ZERO)
    for k, (channel, mark) in enumerate((("left", "L"), ("right", "R"))):
        x = ITEM_X[k]
        face = MachinePart(
            f"{identity}.meter_{channel}", "structural-member", (x, ROW_Y, FACE_Z + 0.0005),
            (*METER_HALF, 0.0005), mass_kg=0.006, material="white-enamel", part_role="vu-meter",
            attributes={"meter": {"column": f"needle_{channel}", "zero": zero,
                                  "sweep_deg": METER_SWEEP_DEG, "label": f"VU {mark}",
                                  "audio": {"column": f"drive_{channel}", "channel": channel}},
                        "label_region": label_region(x, ROW_HALF_HEIGHT)})
        glass = MachinePart(
            f"{identity}.meter_{channel}_glass", "structural-member", (x, ROW_Y, FACE_Z + 0.0015),
            (*METER_HALF, 0.0005), mass_kg=0.004, material="crt-glass", part_role="structure")
        rim_half = [METER_HALF[0] + METER_BEZEL, METER_HALF[1] + METER_BEZEL]
        rim = MachinePart(
            f"{identity}.meter_{channel}_bezel", "structural-member", (x, ROW_Y, FACE_Z),
            (*rim_half, 0.002), mass_kg=0.004, material="black_matte_paint", part_role="structure",
            attributes={"shape": "rounded-loft", "loft_normal": list(AXIS), "loft_u": [1.0, 0.0, 0.0],
                        "loft_half_m": rim_half, "loft_radius_m": 0.002,
                        "loft_profile_m": [[0.0, 0.0], [0.001, 0.002], [0.0025, 0.002]]})
        m.parts += [face, glass, rim]
        m.lines += [_contact(f"{identity}.fascia_holds_meter_{channel}", fascia.identity, rim.identity),
                    _contact(f"{identity}.meter_{channel}_stack", rim.identity, face.identity),
                    _contact(f"{identity}.meter_{channel}_cover", face.identity, glass.identity)]
        kx = ITEM_X[2 + k]
        parts, lines = lab.knob(identity, f"level_{channel}", kx, ROW_Y, FACE_Z, {
            "control_role": f"level_{channel}", "control_label": f"LEVEL {mark}",
            "law_column": f"level_{channel}", "control_step": 1.25, "control_multiplicative": True,
            "label_region": label_region(kx, lab.SCALE_RING[1])})
        m.parts += parts
        m.lines += [*lines, _contact(f"{identity}.fascia_holds_level_{channel}", fascia.identity,
                                     parts[0].identity)]
    hx, _hy, _hz = lab.case_half(FRONT_HALF, DEPTH)
    back = [lab.bnc_jack(identity, "left_input", -hx + 0.03, FRONT_Y, -DEPTH, (0.0, 0.0, -1.0),
                         label="IN L", carries="left_input", flow="in"),
            lab.bnc_jack(identity, "right_input", -hx + 0.06, FRONT_Y, -DEPTH, (0.0, 0.0, -1.0),
                         label="IN R", carries="right_input", flow="in"),
            *lab.power_inlet(identity, hx - 0.03, FRONT_Y, DEPTH)]
    m.parts += back
    for part in (*hull, *back, fascia, bevel):
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                case.identity, part.identity))
    return lab.mounted(m, mount)


AMPLIFIER_PARTS = {"stereo-amplifier": amplifier}
