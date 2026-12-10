"""An A/V receiver, two rack units tall: on the front a VU meter and a
LEVEL knob for each channel, the SOURCE and VIDEO source switches and the
MONITOR switch; on the back two stereo audio inputs, MONITOR IN (a tape
monitor's return, read a frame late) and two video inputs, PRE OUT (the
SOURCE, or on MONITOR the MONITOR IN, at the LEVEL knobs, for powered
speakers), REC OUT (the SOURCE at its own level, never MONITOR IN), VIDEO
OUT (the selected video, for a screen), Y OUT, the mains
inlet and its rocker. Built as a lab instrument (lab_instrument); its law is
crt_amplifier.

What it declares for a page:

  meter     a VU meter's face under its glass: `meter` = {"column": the
            needle's deflection (a share of full scale), "zero": where 0 VU
            stands on it, "sweep_deg": the needle's arc, "label"}. The page
            draws the needle. The receiver plays nothing itself: its PRE
            OUT drives the speakers.
  level     a knob on `level_<c>`, stepping by a factor.
  select    AUDIO and VIDEO, two-position switches (1 or 2).
"""
from __future__ import annotations

import lab_instrument as lab
from light_table_parts import AXIS, _contact, _machine, _port
from machines import MachinePart
import modular_assembly as modular
import vu_meter_parts
import tone_generator_parts as tone
import crt_amplifier
import crt_video

#: a VU meter's window, its bezel, and the arc its needle swings through
METER_HALF, METER_BEZEL, METER_SWEEP_DEG = vu_meter_parts.HALF, vu_meter_parts.BEZEL, vu_meter_parts.SWEEP_DEG
PANEL_MARGIN, GAP = 0.006, 0.03
ITEM_HALF_WIDTHS = (*(METER_HALF[0] + METER_BEZEL,) * 2,
                    *(max(lab.SCALE_RING[1], tone.LABEL_HALF[0]),) * 5)
#: the source switches' positions and throw; the monitor switch's
SOURCE_POSITIONS, SOURCE_SWEEP_DEG = ("1", "2"), 60.0
MONITOR_POSITIONS = ("SOURCE", "MONITOR")
#: MONITOR IN reads its cable a frame late: the tape monitor's return
MONITOR_DELAY_FRAMES = 1
#: the back's audio row, left to right: (name, label, column, flow)
AUDIO_SOCKETS = (("audio_1_left", "AUDIO 1 L", "audio_1_left", "in"),
                 ("audio_1_right", "AUDIO 1 R", "audio_1_right", "in"),
                 ("audio_2_left", "AUDIO 2 L", "audio_2_left", "in"),
                 ("audio_2_right", "AUDIO 2 R", "audio_2_right", "in"),
                 ("rec_left", "REC OUT L", "rec_left", "out"),
                 ("rec_right", "REC OUT R", "rec_right", "out"),
                 ("monitor_in_left", "MONITOR IN L", "monitor_in_left", "in"),
                 ("monitor_in_right", "MONITOR IN R", "monitor_in_right", "in"),
                 ("pre_left", "PRE OUT L", "drive_left", "out"),
                 ("pre_right", "PRE OUT R", "drive_right", "out"))
#: the video row: VIDEO 1, VIDEO 2 and VIDEO OUT, each R, G, B and KEY
#: (crt_video), then Y OUT
WIRE_LABEL = {"r": "R", "g": "G", "b": "B", "key": "KEY"}
VIDEO_SOCKETS = (*((f"video_{k}_{w}", f"VIDEO {k} {WIRE_LABEL[w]}", f"video_{k}_{w}", "in")
                   for k in (1, 2) for w in crt_video.WIRES),
                 *((f"video_output_{w}", f"VIDEO OUT {WIRE_LABEL[w]}", f"video_output_{w}", "out")
                   for w in crt_video.WIRES),
                 ("y_output", "Y OUT", "video_y", "out"))
#: the two rows' heights on the back, from the front's centre line
AUDIO_ROW_DY, VIDEO_ROW_DY = 0.016, -0.016
BACK_SOCKETS = AUDIO_SOCKETS + VIDEO_SOCKETS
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


def amplifier(mount=None, *, needle_left=0.0):
    """The A/V receiver; in its rack form with `mount` (lab_instrument.mounted)."""
    identity = "av-receiver"
    m = _machine(identity, "A/V receiver",
                 "Two stereo audio sources and two video sources, a switch for each; a tape "
                 "monitor loop (REC OUT carries the source, MONITOR IN returns, MONITOR picks "
                 "which the speakers hear); a VU meter and a level control on each channel; "
                 "PRE OUT for powered speakers, "
                 "VIDEO OUT (RGB and key) for a screen or a keyer, Y OUT for a mono monitor.")
    case, *hull = lab.hull(identity, FRONT_HALF, DEPTH)
    fascia, bevel = lab.control_area(identity, "fascia", (0.0, FRONT_Y), FASCIA_HALF, DEPTH)
    fascia.attributes.update({"shape": "rounded-loft", "loft_normal": list(AXIS),
                              "loft_u": [1.0, 0.0, 0.0],
                              "loft_half_m": list(FASCIA_HALF[:2]), "loft_radius_m": 0.002,
                              "loft_profile_m": [[-0.5 * lab.FASCIA_THICKNESS, 0],
                                                 [0.5 * lab.FASCIA_THICKNESS, 0]],
                              "loft_hole_m": [ITEM_X[0], 0, METER_HALF[0], METER_HALF[1], 0.001],
                              "loft_cap": True})
    m.parts = [case, *hull, fascia, bevel,
               lab.law_board(identity, FRONT_HALF, DEPTH, {"module": "crt_amplifier",
                             "stages": ["receiver"], "rows": "sample"})]
    _port(fascia, "meter_left_seat", "structural-mount", (ITEM_X[0], ROW_Y, FACE_Z),
          AXIS, 0.004, role="seat:meter_left")
    zero = float(crt_amplifier.VU_ZERO)
    for k, (channel, mark) in enumerate((("left", "L"), ("right", "R"))):
        x = ITEM_X[k]
        if channel == "left":
            continue  # the seated moving-coil machine owns its dial and lamp
        face = MachinePart(
            f"{identity}.meter_{channel}", "structural-member", (x, ROW_Y, FACE_Z + 0.0005),
            (*METER_HALF, 0.0005), mass_kg=0.006, material="white-enamel", part_role="vu-meter",
            attributes={"meter": {"column": f"needle_{channel}", "zero": zero,
                                  "sweep_deg": METER_SWEEP_DEG, "label": f"VU {mark}"},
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
    for k, (role, label, column, positions) in enumerate((
            ("audio_select", "SOURCE", "select_audio", SOURCE_POSITIONS),
            ("monitor", "MONITOR", "monitor", MONITOR_POSITIONS),
            ("video_select", "VIDEO", "select_video", SOURCE_POSITIONS))):
        sx = ITEM_X[4 + k]
        parts, lines = lab.knob(identity, role, sx, ROW_Y, FACE_Z, {
            "control_role": role, "control_label": label, "law_column": column,
            "control_step": 1.0, "control_multiplicative": False,
            "control_positions": list(positions), "control_sweep_deg": SOURCE_SWEEP_DEG,
            "label_region": label_region(sx, lab.SCALE_RING[1])}, angle_deg=-0.5 * SOURCE_SWEEP_DEG)
        m.parts += parts
        m.lines += [*lines, _contact(f"{identity}.fascia_holds_{role}", fascia.identity, parts[0].identity)]
    hx, _hy, _hz = lab.case_half(FRONT_HALF, DEPTH)
    left, right = -hx + 0.02, hx - 0.07
    back = []
    for row, dy in ((AUDIO_SOCKETS, AUDIO_ROW_DY), (VIDEO_SOCKETS, VIDEO_ROW_DY)):
        pitch = (right - left) / (len(VIDEO_SOCKETS) - 1)
        back += [lab.bnc_jack(identity, name, left + k * pitch, FRONT_Y + dy, -DEPTH, (0.0, 0.0, -1.0),
                              label=label, carries=column, flow=flow,
                              delay_frames=MONITOR_DELAY_FRAMES if name.startswith("monitor_in") else 0)
                 for k, (name, label, column, flow) in enumerate(row)]
    back += lab.power_inlet(identity, hx - 0.03, FRONT_Y, DEPTH)
    m.parts += back
    for part in (*hull, *back, fascia, bevel):
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                case.identity, part.identity))
    chassis = lab.mounted(m, mount)
    return modular.assemble(identity, m.label, m.note, ("chassis", chassis),
                            [modular.Fit("meter_left", vu_meter_parts.meter_insert(needle_left),
                                         "meter_left", "chassis")])


AMPLIFIER_PARTS = {"av-receiver": amplifier}
