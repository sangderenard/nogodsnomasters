"""The envelope unit: a 2U rack ADSR envelope generator, the first machine with a high-resolution colour touch
screen.

Front, left to right:
  * a 4.3-inch 480 x 272 colour TFT behind a projected-capacitive touch glass (lcd_display.lcd_module, touch=True),
    showing the envelope (envelope_rows draws it from the knobs, 30 frames a second) with its four handles;
  * ATTACK, DECAY, SUSTAIN and RELEASE, CURVE and PEAK: motorised knobs (automation.fit servos them, as every
    control);
  * the stage lamps: ATTACK, DECAY, SUSTAIN, RELEASE;
  * GATE IN and ENV OUT on BNC.
Back: GATE IN and ENV OUT again, END OUT and a STAGE output on the connector grid, the mains end, and the
automation port.

The screen and the dials are one control: a drag on the screen grabs the nearest handle and envelope_law turns it
into targets for the knobs it moves (TARGET_k, DRIVE_k), sent to the servo card as the SET and RELEASE frames the
automation port carries, so the knob turns under the finger; the screen draws from the knobs. Whichever is used,
the knobs hold the setting, and the machine does not care which moved them.
"""
from __future__ import annotations

import envelope_law
import envelope_rows
import lab_instrument as lab
import lcd_display
import led_parts
import synth_rack_parts as synth
import tone_generator_parts as tone
from light_table_parts import AXIS, _contact

#: the 4.3-inch TFT's active area (95.04 x 53.86 mm)
SCREEN_HALF = (0.04752, 0.02693)
STAGES = ("attack", "decay", "sustain", "release")


def envelope_unit(*, attack=0.010, decay=0.200, sustain=0.6, release=0.400, curve=0.0, rack=True):
    identity = "envelope-unit"
    law = {"module": "envelope_law", "stages": ["envelope", "touch"], "rows": "frame",
           "nodus_row": {"row": "envelope_rows.envelope_screen_row", "rate_hz": envelope_rows.FRAME_HZ,
                         "request": "envelope_rows.row_request()",
                         "reads": [*envelope_law.KNOBS, "curve", "play", "grab"],
                         "writes": {"red": "screen_red", "green": "screen_green", "blue": "screen_blue"},
                         "work": "one 480 x 272 frame: the envelope drawn from the knobs"},
           "internal_automation": {"source": "touch screen", "frames": "SET while DRIVE_k, RELEASE after",
                                   "lanes": {k: {"target": f"target_{k}", "drive": f"drive_{k}"}
                                             for k in envelope_law.KNOBS}},
           "parameters": {"attack": attack, "decay": decay, "sustain": sustain, "release": release,
                          "curve": curve}}
    host, (cx, cy), face = synth.rack_chassis(identity, "Envelope unit",
                                              "An ADSR envelope on a colour touch screen: drag the curve's "
                                              "handles or turn the motorised knobs, one control either way.",
                                              units=2, depth=0.18, law=law, rated_w=12.0, rack=rack)
    left = -synth.PANEL_ROOM_HALF_WIDTH + 0.012
    dx = left + SCREEN_HALF[0] + lcd_display.BEZEL_BORDER
    parts, lines = lcd_display.lcd_module(
        identity, dx, cy, face, pixels=(envelope_rows.COLS, envelope_rows.ROWS), half=SCREEN_HALF,
        source="envelope", column="screen", touch=True, layout="tft",
        frame={"red": "screen_red", "green": "screen_green", "blue": "screen_blue"})
    host.parts += parts
    host.lines += [*lines, _contact(f"{identity}.case_holds_display", host.parts[0].identity, parts[0].identity)]
    # the knobs, on a fascia to the screen's right
    knobs = [synth._level("attack", "ATTACK"), synth._level("decay", "DECAY"),
             synth._level("sustain", "SUSTAIN"), synth._level("release", "RELEASE"),
             synth._level("curve", "CURVE"), synth._level("peak", "PEAK")]
    room = synth.panel_room(2)
    pitch = 2 * synth.KNOB_ITEM + 0.016
    x0 = dx + SCREEN_HALF[0] + lcd_display.BEZEL_BORDER + 0.014
    fascia_half = (0.5 * len(knobs) * pitch + 0.004, room - lab.CONTROL_BEVEL["width"] - 0.001)
    fx = x0 + fascia_half[0] - 0.004
    fascia, bevel = lab.control_area(identity, "fascia", (fx, cy), fascia_half, face)
    host.parts += [fascia, bevel]
    host.lines += [_contact(f"{identity}.case_to_fascia", host.parts[0].identity, fascia.identity),
                   _contact(f"{identity}.case_to_fascia_bevel", host.parts[0].identity, bevel.identity)]
    fface = face + lab.FASCIA_THICKNESS
    row_y = cy + 0.5 * tone.LABEL_BAND
    label_y = row_y - lab.KNOB_RADIUS - tone.LABEL_GAP - tone.LABEL_HALF[1] - 0.004
    for k, (name, text, extra, angle) in enumerate(knobs):
        x = x0 + (k + 0.5) * pitch
        kp, kl = lab.knob(identity, name, x, row_y, fface, {
            "control_role": name, "control_label": text,
            "label_region": synth._label(x, label_y, fface), **extra}, angle_deg=angle)
        host.parts += kp
        host.lines += [*kl, _contact(f"{identity}.fascia_holds_{name}", fascia.identity, kp[0].identity)]
    # the stage lamps, a column right of the fascia; GATE IN and ENV OUT right of them
    lx = fx + fascia_half[0] + 0.016
    for k, stage in enumerate(STAGES):
        y = cy + 0.021 - k * 0.014
        host.parts.append(led_parts.led(identity, f"{stage}_lamp", lx, y, face, "green",
                                        {"column": f"{stage}_lamp", "threshold": 0.5}, label=stage.upper()))
    jx = lx + 0.040
    host.parts.append(lab.bnc_jack(identity, "gate_input", jx, cy + 0.014, face, AXIS, label="GATE IN",
                                   carries="gate_in", flow="in"))
    host.parts.append(lab.bnc_jack(identity, "env_output", jx, cy - 0.016, face, AXIS, label="ENV OUT",
                                   carries="env_out", flow="out"))
    host.parts += synth.connector_grid.rear_grid(host, identity, [
        ("gate_rear", "GATE IN", "gate_in", "in", "IN"),
        ("env_rear", "ENV OUT", "env_out", "out", "OUT"),
        ("end", "END", "end_out", "out", "OUT"),
        ("stage", "STAGE", "stage", "out", "OUT")])
    return host


ENVELOPE_PARTS = {"envelope-unit": envelope_unit}
