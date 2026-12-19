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


#: the back's groups, left to right as seen from behind: (group title, [(socket
#: name, its label)]); the column and flow each socket carries come from
#: BACK_SOCKETS
REAR_GROUPS = (("AUDIO IN", [("audio_1_left", "1 L"), ("audio_1_right", "1 R"),
                             ("audio_2_left", "2 L"), ("audio_2_right", "2 R")]),
               ("TAPE", [("rec_left", "REC L"), ("rec_right", "REC R"),
                         ("monitor_in_left", "MON L"), ("monitor_in_right", "MON R")]),
               ("PRE OUT", [("pre_left", "L"), ("pre_right", "R")]),
               ("VIDEO 1", [(f"video_1_{w}", WIRE_LABEL[w]) for w in crt_video.WIRES]),
               ("VIDEO 2", [(f"video_2_{w}", WIRE_LABEL[w]) for w in crt_video.WIRES]),
               ("VIDEO OUT", [*((f"video_output_{w}", WIRE_LABEL[w]) for w in crt_video.WIRES),
                              ("y_output", "Y")]))


def rear_sockets():
    """The back's sockets for connector_grid.rear_grid: each RCA in its
    group and colour, MONITOR IN read a frame late; then the speaker clips."""
    spec = {name: (column, flow) for name, _label, column, flow in BACK_SOCKETS}
    out = []
    for title, members in REAR_GROUPS:
        for name, label in members:
            column, flow = spec[name]
            out.append((name, label, column, flow, title, f"rca:{rca_colour(name)}",
                        MONITOR_DELAY_FRAMES if name.startswith("monitor_in") else 0))
    out += [(f"speaker_{c}", m, f"speaker_{c}", "out", "SPEAKERS", "speaker") for c, m in (("left", "L"), ("right", "R"))]
    return out


def rca_colour(name):
    """An RCA socket's colour by what it carries (lab_instrument.RCA_COLOURS)."""
    if name.endswith("_left"):
        return "white"
    if name.endswith("_right"):
        return "red"
    if name == "y_output":
        return "yellow"
    return lab.RCA_COLOURS[name.rsplit("_", 1)[1]]


#: the power amplifier inside: a two-channel class AB board along the back,
#: its output devices (TO-3P, two a channel) on an upright finned aluminium
#: bar, the reservoir capacitors, the speaker protection relay; its toroidal
#: transformer on the pan beside it
AMP_BOARD = (0.17, 0.075)                # across, front to back
AMP_SINK = (0.15, 0.045, 0.004, 0.018)   # length, height, base thickness, fin depth
AMP_TOROID = (0.045, 0.030)              # radius, height


def amp_board(m):
    """The power amplifier's parts inside `m` (the receiver's chassis), in
    place: board, heatsink and fins, output devices, caps, relay, toroid."""
    from cooling_parts import _box, _drum, interior, _contact_all, _hull, BOARD_STANDOFF, BOARD_T
    import fasteners
    room = interior(m)
    ident = m.identity
    bw, bd = AMP_BOARD
    x0 = -room["x"] + 0.006
    z0 = room["z_back"] + 0.010
    cx, cz = x0 + 0.5 * bw, z0 + 0.5 * bd
    by = room["y0"] + BOARD_STANDOFF + 0.5 * BOARD_T
    top = by + 0.5 * BOARD_T
    height = room["y1"] - top - 0.002
    parts = [_box(f"{ident}.amp_board", (cx, by, cz), (0.5 * bw, 0.5 * BOARD_T, 0.5 * bd), "fr4-laminate",
                  "amplifier-board", amplifier={"channels": 2, "class": "AB", "rated_w_per_channel": 50.0,
                                                "load_ohm": 8.0})]
    for k, (sx, sz) in enumerate(((x0 + 0.004, z0 + 0.004), (x0 + bw - 0.004, z0 + 0.004),
                                  (x0 + 0.004, z0 + bd - 0.004), (x0 + bw - 0.004, z0 + bd - 0.004))):
        parts.append(_drum(f"{ident}.amp_standoff_{k}", (sx, room["y0"] + 0.5 * BOARD_STANDOFF, sz),
                           (0.0, 1.0, 0.0), 0.0025, BOARD_STANDOFF, "nickel-plate", "amplifier-dress"))
    sl, sh, sb, sf = AMP_SINK
    sh = min(sh, height)
    sz = z0 + 0.010
    parts.append(_box(f"{ident}.amp_heatsink", (cx, top + 0.5 * sh, sz), (0.5 * sl, 0.5 * sh, 0.5 * sb),
                      "aluminium", "heatsink", thermal={"heat_w": 2 * 50.0 * 0.35}))
    fins = 12
    for k in range(fins):
        fx = cx - 0.5 * sl + (k + 0.5) * sl / fins
        parts.append(_box(f"{ident}.amp_heatsink_fin_{k}", (fx, top + 0.5 * sh, sz - 0.5 * sb - 0.5 * sf),
                          (0.0008, 0.5 * sh - 0.001, 0.5 * sf), "aluminium", "heatsink-dress"))
    # the output devices on the bar's front face, a channel's pair each side
    for k, dx in enumerate((-0.055, -0.025, 0.025, 0.055)):
        at = (cx + dx, top + 0.012, sz + 0.5 * sb + 0.00125)
        parts.append(_box(f"{ident}.amp_output_{k}", at, (0.0078, 0.010, 0.00125), "black_matte_paint",
                          "amplifier-dress", package="TO-3P"))
        parts.append(fasteners.fastener(f"{ident}.amp_output_screw_{k}", (at[0], at[1] + 0.004, at[2] + 0.00125),
                                        (0.0, 0.0, 1.0), thread="M3", head="pan", material="steel-plate",
                                        mass_kg=0.001))
        for j in range(3):
            parts.append(_drum(f"{ident}.amp_output_{k}_lead_{j}", (at[0] + (j - 1) * 0.0054, top + 0.001, at[2]),
                               (0.0, 1.0, 0.0), 0.0004, 0.004, "tinned-copper", "amplifier-dress"))
    cap_h = min(0.040, height)
    for k in range(2):
        parts.append(_drum(f"{ident}.amp_reservoir_{k}", (x0 + 0.030 + 0.026 * k, top + 0.5 * cap_h, z0 + bd - 0.016),
                           (0.0, 1.0, 0.0), 0.011, cap_h, "black_matte_paint", "amplifier-dress",
                           capacitance_f=0.010))
    parts.append(_box(f"{ident}.amp_relay", (x0 + bw - 0.030, top + 0.0075, z0 + bd - 0.014), (0.009, 0.0075, 0.006),
                      "black_matte_paint", "amplifier-dress", role_note="speaker protection relay"))
    parts.append(_box(f"{ident}.amp_rectifier", (x0 + 0.090, top + 0.004, z0 + bd - 0.014), (0.007, 0.004, 0.007),
                      "black_matte_paint", "amplifier-dress"))
    r, h = AMP_TOROID
    h = min(h, room["y1"] - room["y0"] - 0.004)
    tx, tz = x0 + bw + 0.008 + r, z0 + r + 0.004
    parts.append(_box(f"{ident}.amp_transformer", (tx, room["y0"] + 0.5 * h, tz), (r, 0.5 * h, r), "copper",
                      "transformer", shape="lathe", lathe_axis=[0.0, 1.0, 0.0], lathe_u=[1.0, 0.0, 0.0],
                      lathe_segments=36,
                      lathe_profile_m=[[-0.5 * h, 0.28 * r], [-0.5 * h, 0.85 * r], [-0.35 * h, r], [0.35 * h, r],
                                       [0.5 * h, 0.85 * r], [0.5 * h, 0.28 * r], [0.35 * h, 0.2 * r],
                                       [-0.35 * h, 0.2 * r], [-0.5 * h, 0.28 * r]],
                      thermal={"heat_w": 6.0}))
    parts.append(_drum(f"{ident}.amp_transformer_bolt", (tx, room["y0"] + h + 0.001, tz), (0.0, 1.0, 0.0),
                       0.004, 0.002, "steel-plate", "amplifier-dress"))
    _contact_all(m, _hull(m, "bottom-pan"), parts)
    # the law board keeps clear: cut back to in front of the amplifier
    board = next((p for p in m.parts if p.part_role == "circuit-board"), None)
    if board is not None:
        (bx, byy, bz), (hx, hy, hz) = board.position, board.half_extent_m
        front = bz + hz
        back = max(bz - hz, z0 + bd + 0.004)
        board.position, board.half_extent_m = (bx, byy, 0.5 * (front + back)), (hx, hy, 0.5 * (front - back))
    return parts


def label_region(x, radius):
    half = tone.LABEL_HALF
    return {"center_m": [x, ROW_Y - radius - tone.LABEL_GAP - half[1], FACE_Z + 0.0002],
            "half_extent_m": list(half), "normal": list(AXIS)}


def amplifier(mount=None, *, needle_left=0.0, needle_right=0.0):
    """The A/V receiver; in its rack form with `mount` (lab_instrument.mounted)."""
    identity = "av-receiver"
    m = _machine(identity, "A/V receiver",
                 "Two stereo audio sources and two video sources, a switch for each; a tape "
                 "monitor loop (REC OUT carries the source, MONITOR IN returns, MONITOR picks "
                 "which the speakers hear); a VU meter and a level control on each channel; "
                 "a two-channel power amplifier on spring-clip speaker terminals, PRE OUT for "
                 "powered speakers, line sockets on RCA, "
                 "VIDEO OUT (RGB and key) for a screen or a keyer, Y OUT for a mono monitor.")
    case, *hull = lab.hull(identity, FRONT_HALF, DEPTH)
    fascia, bevel = lab.control_area(identity, "fascia", (0.0, FRONT_Y), FASCIA_HALF, DEPTH)
    fascia.attributes.update({"shape": "rounded-loft", "loft_normal": list(AXIS),
                              "loft_u": [1.0, 0.0, 0.0],
                              "loft_half_m": list(FASCIA_HALF[:2]), "loft_radius_m": 0.002,
                              "loft_profile_m": [[-0.5 * lab.FASCIA_THICKNESS, 0],
                                                 [0.5 * lab.FASCIA_THICKNESS, 0]],
                              "loft_hole_m": [[ITEM_X[k], 0, METER_HALF[0], METER_HALF[1], 0.001] for k in (0, 1)],
                              "loft_cap": True})
    m.parts = [case, *hull, fascia, bevel,
               lab.law_board(identity, FRONT_HALF, DEPTH, {"module": "crt_amplifier",
                             "stages": ["receiver"], "rows": "sample"})]
    # each channel's meter is a seated illuminated moving-coil insert (vu_meter_parts), which owns its dial and lamp
    for k, channel in enumerate(("left", "right")):
        _port(fascia, f"meter_{channel}_seat", "structural-mount", (ITEM_X[k], ROW_Y, FACE_Z),
              AXIS, 0.004, role=f"seat:meter_{channel}")
    for k, (channel, mark) in enumerate((("left", "L"), ("right", "R"))):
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
    back = []
    back += lab.power_inlet(identity, hx - 0.03, FRONT_Y, DEPTH, rated_w=150.0, winding_volts=6.3)
    m.parts += back
    amp_board(m)
    # the line sockets (RCA, packed, in the colour code) and the speaker
    # clips in titled groups across the rest of the back (connector_grid)
    import connector_grid
    grid = connector_grid.rear_grid(m, identity, rear_sockets())
    m.parts += grid
    back += grid
    for part in (*hull, *back, fascia, bevel):
        m.lines.append(_contact(f"{identity}.case_to_{part.identity[len(identity) + 1:].replace('.', '_')}",
                                case.identity, part.identity))
    chassis = lab.mounted(m, mount)
    return modular.assemble(identity, m.label, m.note, ("chassis", chassis),
                            # both bulbs on the receiver's one lamp supply: the left insert carries the
                            # filament law, the right one shows the same filament temperature
                            [modular.Fit(f"meter_{channel}", vu_meter_parts.meter_insert(needle, channel, lamps),
                                         f"meter_{channel}", "chassis")
                             for channel, needle, lamps in (("left", needle_left, 2),
                                                            ("right", needle_right, 0))])


AMPLIFIER_PARTS = {"av-receiver": amplifier}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("amplifier", AMPLIFIER_PARTS, make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                               made_by=manufacture.FABRICATOR["assembler"])
