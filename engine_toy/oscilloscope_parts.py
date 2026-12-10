"""CRT products as modular machines: a chassis and the modules seated in it.

Each module is a field-replaceable unit, an ordinary Machine with real
parts, and declares its boundary (modular_assembly): the seat it sits on,
the signal contacts it carries (each one law column, in or out), the law
stages its parts run, and the panel controls it brings.

  electrostatic tube   gun, Y and X plates inside the neck, funnel,
                       aluminised faceplate, phosphor; the plates' pins
                       come out on the neck
  magnetic tube        the same envelope with no plates; its neck has a
                       seat for a yoke
  yoke                 ferrite-backed saddle pair, seated on the neck,
                       its two coil leads
  HV supply            the anode supply, its lead to the anode cap
  scope amplifier      triggered timebase, plate amplifiers, X-Y switch,
                       CH1 and CH2 jacks
  TV receiver board    sync separator, holds, video drive, video jack
  deflection board     flyback line stage, frame amplifier, centring
  chassis              case, bezel, fascia with one knob per control of
                       the modules installed, a seat for each module

A product places modules on their seats and runs a harness between their
contacts: the lab scope is an electrostatic tube on a scope amplifier; the
TV set is a magnetic tube with a yoke on a receiver and deflection board.
What it runs follows from what is installed (modular_assembly.law_chain).

The tube is drawn from the numbers its laws run on (`crt_scope_panel.PARAMS`):
neck radius, gun to lens, the plate pairs, the yoke's bore, outer radius,
length and z, the faceplate at `screen_z` with its thickness and radius of
curvature. The law's z runs from the cathode (0) to the screen; here it
runs along +Z to the front of the case, so the screen faces the viewer.
Every module is authored in the chassis frame, so each seat lands where
the chassis's seat is.

Nothing here runs a law, and this module must not import the laws: the
yoke's runs `sp.solve` at import, and the Studio catalogue imports this
module. Approximations of the drawing only: the funnel is a stack of drums
(the mesh has no cone), and glass parts are drawn solid.
"""
from __future__ import annotations

import math

import numpy as np

import crt_scope_panel as panel
import modular_assembly as modular
import signal_ports
from assembly_ports import PartPort
from light_table_parts import (AXIS, DOWN, UP, _box_mass, _contact, _drum_mass, _machine,
                               _port)
from machines import MachinePart

GLASS = "crt-glass"
GLASS_KG_M3 = 3000.0
STEEL_KG_M3 = 7850.0
COPPER_KG_M3 = 8960.0
BOARD = "fr4-laminate"
BOARD_KG_M3 = 1850.0
PANEL = "black_matte_paint"

#: the faceplate's drawn radius (round tube) or half side (rectangular tube):
#: the screen span with a margin for the bezel
FACE_RADIUS = 0.075
#: the tube's faceplate: a round tube, or a rectangular one whose window shows
#: the whole raster
FACES = ("round", "rectangular")
#: the bezel's rim outside the faceplate; the window is the bezel's outer
#: radius (round) or half side (rectangular)
BEZEL_RIM = 0.012
WINDOW_HALF = FACE_RADIUS + BEZEL_RIM
#: the front's one margin: from the front panel's border bevel to the bezel
#: and to the fascia, and between the bezel and the fascia
PANEL_MARGIN = 0.023
#: the fascia's grid: six columns of cells, each a knob (or jack) with a
#: region under it for its label; a knob sits in a white scale ring and
#: carries a white pointer
KNOB_COLUMNS = 6
KNOB_RADIUS, KNOB_HEIGHT = 0.0075, 0.012
SCALE_RING = (KNOB_RADIUS + 0.0008, KNOB_RADIUS + 0.0028, 0.0006)
CELL_PITCH = (0.028, 0.032)
LABEL_HALF = (0.012, 0.0035)
LABEL_GAP = 0.002
FASCIA_INSET = 0.010
FASCIA_HALF = (0.5 * KNOB_COLUMNS * CELL_PITCH[0] + FASCIA_INSET, WINDOW_HALF, 0.002)
#: the hull: folded sheet. An aluminium front panel with a raised border
#: bevel (BORDER wide, round corners) and a lip folded back over the
#: wrapper, which it overhangs by OVERHANG; the wrapper (top and sides, one
#: folded sheet in beige wrinkle paint) is screwed through flanges folded
#: in at the back to the aluminium back panel; an aluminium bottom pan.
SHEET = 0.0012
BORDER, BORDER_RADIUS, OVERHANG, LIP_DEPTH = 0.008, 0.014, 0.003, 0.008
WRAPPER_BEND, FLANGE, SCREW_PITCH = 0.004, 0.012, 0.07
#: the control panel's raised bevel: tighter corners, round the fascia
CONTROL_BEVEL = dict(width=0.005, height=0.006, radius=0.003, outside=0.001)
#: the front panel's half extents: margin, window, margin, fascia, margin
#: across inside the border; margin, window, margin up
FRONT_HALF = (0.5 * (3 * PANEL_MARGIN + 2 * WINDOW_HALF + 2 * FASCIA_HALF[0]) + BORDER,
              WINDOW_HALF + PANEL_MARGIN + BORDER)
#: the front panel stands on the bottom (y 0), its centre FRONT_Y up; it
#: overhangs the wrapper at the top and sides only
FRONT_Y = FRONT_HALF[1]
#: the case body (wrapper, back panel, bottom pan): half extents (m), from the
#: bottom (y 0) to the front panel's face (z = CASE_HALF[2])
CASE_HALF = (FRONT_HALF[0] - OVERHANG, FRONT_HALF[1] - 0.5 * OVERHANG, 0.27)
TUBE_X = -FRONT_HALF[0] + BORDER + PANEL_MARGIN + WINDOW_HALF
FASCIA_X = FRONT_HALF[0] - BORDER - PANEL_MARGIN - FASCIA_HALF[0]
FUNNEL_STEPS = 4
#: where each bay's module seats in the chassis (the centre of its seat)
BOARD_HALF = (0.07, 0.001, 0.09)
BAYS = {"drive_a": (0.10, 0.011, 0.10), "drive_b": (TUBE_X, 0.011, -0.12),
        "hv": (0.11, 0.01, -0.15)}
YOKE_DRIVER_STAGES = ("yoke_vertical_amp", "hout_edge", "hout_newton_1", "hout_newton_2",
                      "hout_newton_3", "hout_newton_4", "hout_advance")


def _params(params):
    return {**panel.PARAMS, **(params or {})}


def _face(face):
    if face not in FACES:
        raise ValueError(f"unknown faceplate {face!r}; known: {FACES}")
    return face


# ---------------------------------------------------------------------
#  THE FRONT PANEL'S GRID
# ---------------------------------------------------------------------
def cell_x(column):
    """The centre x of the fascia's grid column."""
    return FASCIA_X - FASCIA_HALF[0] + FASCIA_INSET + (column + 0.5) * CELL_PITCH[0]


def knob_y(row):
    """The centre y of the knob in grid row `row`, counted from the top."""
    return FRONT_Y + FASCIA_HALF[1] - FASCIA_INSET - SCALE_RING[1] - row * CELL_PITCH[1]


#: the jacks' row: along the fascia's bottom, their labels under them
JACK_RADIUS = 0.006
JACK_Y = (FRONT_Y - FASCIA_HALF[1] + FASCIA_INSET + 2 * LABEL_HALF[1] + LABEL_GAP
          + JACK_RADIUS)
FACE_Z = CASE_HALF[2] + 2 * FASCIA_HALF[2]


def label_region(x, y, radius):
    """The panel region under a control, kept clear for its label: centre on
    the fascia's face, half extents across and up, and the face's normal."""
    return {"center_m": [x, y - radius - LABEL_GAP - LABEL_HALF[1], FACE_Z],
            "half_extent_m": list(LABEL_HALF), "normal": [0.0, 0.0, 1.0]}


def grid_rows():
    """How many knob rows fit above the jacks' row."""
    top = FRONT_Y + FASCIA_HALF[1] - FASCIA_INSET
    floor = JACK_Y + JACK_RADIUS + LABEL_GAP
    return int((top - floor) // CELL_PITCH[1])


def _tube_frame(p):
    """(axis height, law z -> chassis z) for the tube in this case: its axis
    at the front panel's centre."""
    _hx, _hy, hz = CASE_HALF
    z0 = hz - 0.004 - (p["screen_z"] + p["faceplate_thickness"])
    return FRONT_Y, (lambda z_law: z0 + z_law)


def _law(module, *stages, rows="sample"):
    """A part's law: its stages, and what one row of them is (a beam sample,
    or a phosphor texel)."""
    return {"module": module, "stages": list(stages), "rows": rows}


def _seat(part, bay, position, direction):
    _port(part, f"seat_{bay}", "structural-mount", position, direction, 0.004,
          role=f"seat:{bay}")


def _contact_pin(part, column, flow, position, direction, *, closure=""):
    """A signal contact: a pin or lead carrying one law column."""
    part.ports.append(PartPort(
        identity=f"{part.identity}.{flow}_{column}", part=part.identity, kind="signal-contact",
        position=np.asarray(position, np.float64), direction=np.asarray(direction, np.float64),
        radius_m=0.0005, mating=False, fluid="signal", closure=closure,
        role=f"signal-{flow}", column=column, flow=flow))


# ---------------------------------------------------------------------
#  THE TUBE
# ---------------------------------------------------------------------
def crt_tube(kind: str = "electrostatic", params: dict | None = None, face: str = "round"):
    """A monochrome tube: `electrostatic` (plates inside the neck, their pins
    out on it) or `magnetic` (no plates; a seat on the neck for a yoke).
    `face` is its faceplate: round, or rectangular over the whole raster. The
    laws see only the faceplate's curvature and the screen's square span."""
    if kind not in ("electrostatic", "magnetic"):
        raise ValueError(f"unknown tube {kind!r}")
    shape = _face(face)
    p = _params(params)
    axis_y, at = _tube_frame(p)
    ID = f"{kind}_tube"

    def drum(name, z_lo, z_hi, radius, material, density, role, **attributes):
        length = z_hi - z_lo
        return MachinePart(f"{ID}.{name}", "structural-member",
                           (TUBE_X, axis_y, at(0.5 * (z_lo + z_hi))), (radius, radius, 0.5 * length),
                           mass_kg=_drum_mass(radius, length, density), material=material,
                           part_role=role,
                           attributes={"shape": "drum", "drum_axis": list(AXIS),
                                       "drum_radius_m": radius, "drum_length_m": length,
                                       **attributes})

    m = _machine(ID, f"{kind} CRT",
                 "A monochrome cathode-ray tube: gun, "
                 + ("Y and X deflection plates, " if kind == "electrostatic" else "")
                 + "aluminised phosphor screen; drawn from its laws' parameters.")
    neck_r = p["neck_radius"]
    neck_end = p["yoke_z"] + p["yoke_length"]
    neck = drum("neck", -0.02, neck_end, neck_r, GLASS, GLASS_KG_M3, "vacuum-envelope")
    # the gun runs the emitter: its triode and the coatings' filter capacitor,
    # and its focus; the base pins feed its grid
    gun = drum("gun", 0.0, p["lens_z"] + 0.01, 0.5 * neck_r, "steel-plate", STEEL_KG_M3,
               "electron-gun", law=_law("crt_emitter", "crt_supply", "crt_optics"),
               lens_z_m=p["lens_z"], cathode_z_m=0.0,
               controls=["grid_voltage", "focus_voltage", "astigmatism_voltage"])
    base = (TUBE_X, axis_y, at(-0.02))
    _contact_pin(neck, "blank", "in", base, (0.0, 0.0, -1.0))
    # g1 is normalled to the INTENSITY knob: a video drive takes it over
    _contact_pin(neck, "grid_voltage", "in", (TUBE_X + 0.003, axis_y, at(-0.02)), (0.0, 0.0, -1.0),
                 closure="grid_voltage")
    m.parts += [neck, gun]

    if kind == "electrostatic":
        for key, gap, length, z, across in (
                ("y_plates", p["y_plate_gap"], p["y_plate_length"], p["y_plate_z"], 1),
                ("x_plates", p["x_plate_gap"], p["x_plate_length"], p["x_plate_z"], 0)):
            thin, wide = 0.00025, 0.004
            for sign in (-1.0, 1.0):
                centre = [TUBE_X, axis_y, at(z + 0.5 * length)]
                centre[across] += sign * (0.5 * gap + thin)
                half = [wide, wide, 0.5 * length]
                half[across] = thin
                m.parts.append(MachinePart(
                    f"{ID}.{key}_{'minus' if sign < 0 else 'plus'}", "structural-member",
                    tuple(centre), tuple(half), mass_kg=_box_mass(half, STEEL_KG_M3),
                    material="steel-plate", part_role="deflection-plate",
                    # the pair runs one stage: it is declared once
                    attributes={"plate_pair": key, "plate_gap_m": gap, "plate_length_m": length,
                                **({"law": _law("crt_plates", f"crt_{key}")} if sign > 0 else {})}))
            # the pair's drive comes out through the neck beside it
            pin = [TUBE_X, axis_y, at(z + 0.5 * length)]
            pin[across] += neck_r
            _contact_pin(neck, f"{key[0]}_deflection_voltage", "in", pin,
                         tuple(1.0 if i == across else 0.0 for i in range(3)))
    else:
        # the yoke's seat on top of the neck, over the length it covers
        _seat(neck, "yoke", (TUBE_X, axis_y + neck_r, at(p["yoke_z"] + 0.5 * p["yoke_length"])), UP)

    screen_z, face_t = p["screen_z"], p["faceplate_thickness"]
    edges = np.linspace(neck_end, screen_z, FUNNEL_STEPS + 1)
    radii = np.linspace(neck_r, FACE_RADIUS, FUNNEL_STEPS + 1)[1:]
    for k, (lo, hi, radius) in enumerate(zip(edges[:-1], edges[1:], radii)):
        extra = {"law": _law("crt_envelope", "crt_flight", "crt_hit"),
                 "controls": ["rotation_current", "shield_factor"]} if k == 0 else {}
        funnel = drum(f"funnel_{k}", float(lo), float(hi), float(radius), GLASS, GLASS_KG_M3,
                      "vacuum-envelope", **extra)
        if k == FUNNEL_STEPS // 2:
            # the anode cap on the funnel's wall
            _contact_pin(funnel, "supply_voltage", "in",
                         (TUBE_X, axis_y + float(radius), at(0.5 * float(lo + hi))), UP)
        m.parts.append(funnel)
    def plate(name, z_lo, z_hi, half, material, density, role, **attributes):
        """The rectangular faceplate's slab: a box across the tube's axis."""
        extent = (half, half, 0.5 * (z_hi - z_lo))
        return MachinePart(f"{ID}.{name}", "structural-member",
                           (TUBE_X, axis_y, at(0.5 * (z_lo + z_hi))), extent,
                           mass_kg=_box_mass(extent, density), material=material,
                           part_role=role, attributes={"faceplate": shape, **attributes})

    slab = drum if shape == "round" else plate
    face_part = slab("faceplate", screen_z, screen_z + face_t, FACE_RADIUS, GLASS, GLASS_KG_M3,
                     "screen", law=_law("crt_envelope", "crt_landing", "crt_aluminium", "crt_spot"),
                     screen={"face_normal": [0.0, 0.0, 1.0], "tangent": [1.0, 0.0, 0.0],
                             "span_m": panel.SPAN, "grid": panel.GRID,
                             "radius_of_curvature_m": p["faceplate_radius"], "emits": "luminance"})
    face = face_part
    _port(face, "face", "optical-screen", (TUBE_X, axis_y, at(screen_z + face_t)), AXIS,
          0.5 * panel.SPAN, mating=False, role="screen-face")
    # the tube rests in the chassis's cradle under its faceplate rim
    _seat(face, "tube", (TUBE_X, axis_y - FACE_RADIUS, at(screen_z + 0.5 * face_t)), DOWN)
    m.parts.append(face)
    # the screen: the phosphor coat on the faceplate's inner face
    coat = 2e-5
    m.parts.append(slab("phosphor", screen_z - coat, screen_z, FACE_RADIUS - 0.002,
                        "crt-phosphor", 4000.0, "phosphor-screen",
                        law=_law("crt_screen", "crt_texel", "crt_phosphor", rows="texel"),
                        controls=["fast_lifetime"]))
    for part in m.parts[1:]:
        m.lines.append(_contact(f"{ID}.neck_to_{part.identity.rsplit('.', 1)[1]}",
                                neck.identity, part.identity))
    return m


def deflection_yoke(params: dict | None = None):
    """A ferrite-backed saddle yoke, seated on a magnetic tube's neck."""
    p = _params(params)
    axis_y, at = _tube_frame(p)
    yoke_r, ferrite_r, yoke_l = p["yoke_radius"], p["ferrite_radius"], p["yoke_length"]
    z_mid = at(p["yoke_z"] + 0.5 * yoke_l)
    m = _machine("deflection_yoke", "deflection yoke",
                 "A cos-theta saddle pair on a ferrite ring, slid onto a CRT neck.")
    yoke = MachinePart("deflection_yoke.coils", "structural-member", (TUBE_X, axis_y, z_mid),
                       (ferrite_r, ferrite_r, 0.5 * yoke_l),
                       mass_kg=math.pi * (ferrite_r ** 2 - yoke_r ** 2) * yoke_l * COPPER_KG_M3,
                       material="copper", part_role="deflection-yoke",
                       attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                   "outer_radius_m": ferrite_r, "inner_radius_m": yoke_r,
                                   "thickness_m": yoke_l,
                                   "law": _law("crt_yoke", "crt_yoke_field", "crt_yoke_entry",
                                               "crt_yoke_turn", "crt_yoke_solve",
                                               "crt_yoke_angle", "crt_yoke_exit"),
                                   "controls": ["yoke_roll", "yoke_pitch", "yoke_yaw", "yoke_dz"],
                                   "h_turns": p["h_turns"], "v_turns": p["v_turns"],
                                   "ferrite_mu": p["ferrite_mu"]})
    _seat(yoke, "yoke", (TUBE_X, axis_y + p["neck_radius"], z_mid), DOWN)
    back = at(p["yoke_z"])
    _contact_pin(yoke, "h_current", "in", (TUBE_X + ferrite_r, axis_y, back), (1.0, 0.0, 0.0))
    _contact_pin(yoke, "v_current", "in", (TUBE_X, axis_y + ferrite_r, back), UP)
    m.parts = [yoke]
    return m


def hv_supply():
    """The anode supply: its lead to the tube's anode cap."""
    m = _machine("hv_supply", "HV supply", "The CRT anode supply and its output resistance.")
    x, y, z = BAYS["hv"]
    half = (0.05, 0.04, 0.07)
    box = MachinePart("hv_supply.case", "structural-member", (x, y + half[1], z), half,
                      mass_kg=0.9, material="steel-plate", part_role="power-supply",
                      attributes={"controls": ["supply_resistance"]})
    _seat(box, "hv", (x, y, z), DOWN)
    _contact_pin(box, "supply_voltage", "out", (x, y + 2 * half[1], z), UP)
    m.parts = [box]
    return m


# ---------------------------------------------------------------------
#  THE BOARDS
# ---------------------------------------------------------------------
def _board(identity, label, note, bay, law, controls):
    m = _machine(identity, label, note)
    x, y, z = BAYS[bay]
    board = MachinePart(f"{identity}.board", "structural-member", (x, y + BOARD_HALF[1], z),
                        BOARD_HALF, mass_kg=_box_mass(BOARD_HALF, BOARD_KG_M3), material=BOARD,
                        part_role="circuit-board", attributes={"law": law, "controls": controls})
    _seat(board, bay, (x, y, z), DOWN)
    m.parts = [board]
    return m, board


def _edge(board, k):
    """The k-th contact along the board's rear edge."""
    x, y, z = board.position
    return (x - BOARD_HALF[0] + 0.01 + 0.012 * k, y, z - BOARD_HALF[2]), (0.0, 0.0, -1.0)


def _front_jack(m, board, identity, column, k):
    """A panel jack in the fascia's bottom row (grid column k), its path to
    the board's input."""
    jack, path = signal_ports.build_signal_jack(
        identity, (cell_x(k), JACK_Y, FACE_Z + 0.006),
        device_part=board.identity, device_input=column, load_resistance_ohm=1.0e6,
        # an input with no gain stage of its own: the probe voltage is the column
        insert=signal_ports.PASS_THROUGH)
    jack.attributes["label_region"] = label_region(cell_x(k), JACK_Y, JACK_RADIUS)
    m.parts.append(jack)
    m.lines += [path, _contact(f"{identity}.to_board", board.identity, jack.identity)]


def scope_amplifier(bay: str = "drive_a"):
    """The lab scope's drive: triggered timebase, Y and X plate amplifiers,
    the X-Y switch; CH1 (Y) and CH2 (X) on the panel."""
    m, board = _board("scope_amplifier", "scope amplifier board",
                      "Triggered timebase and plate deflection amplifiers with an X-Y switch.",
                      bay, _law("crt_scope_board", "crt_timebase", "crt_amplifiers"),
                      ["sweep_time", "trigger_level", "trigger_slope", "xy_mode", "y_gain",
                       "y_position_voltage", "x_gain", "x_position_voltage", "slew_limit",
                       "ringing_frequency", "decay_rate"])
    for k, column in enumerate(("x_deflection_voltage", "y_deflection_voltage", "blank")):
        _contact_pin(board, column, "out", *_edge(board, k))
    _front_jack(m, board, "scope_amplifier.ch1_jack", "signal", 0)
    _front_jack(m, board, "scope_amplifier.ch2_jack", "x_signal", 1)
    return m


def tv_receiver(bay: str = "drive_a"):
    """Sync separator, line and frame holds, video drive to the tube's grid."""
    m, board = _board("tv_receiver", "TV receiver board",
                      "Sync separator, free-running line and frame holds, video drive.",
                      bay, _law("crt_tv_board", "tv_receiver"),
                      ["tv_h_hold", "tv_v_hold", "tv_brightness", "tv_contrast",
                       "tv_sync_threshold"])
    for k, column in enumerate(("blank", "grid_voltage", "h_drive_edge_time", "v_input")):
        _contact_pin(board, column, "out", *_edge(board, k))
    _front_jack(m, board, "tv_receiver.video_jack", "tv_input", 0)
    return m


def deflection_board(bay: str = "drive_b"):
    """The flyback line stage and the linear frame amplifier, and the
    centring network that adds each coil's DC."""
    m, board = _board("deflection_board", "deflection board",
                      "Flyback line output stage and linear frame amplifier.",
                      bay, _law("crt_yoke_driver", *YOKE_DRIVER_STAGES),
                      ["s_cap_voltage", "tv_height"])
    for k, column in enumerate(("h_drive_edge_time", "v_input")):
        _contact_pin(board, column, "in", *_edge(board, k))
    x, y, z = board.position
    half = (0.01, 0.006, 0.01)
    centring = MachinePart("deflection_board.centring", "structural-member",
                           (x + 0.04, y + BOARD_HALF[1] + half[1], z), half, mass_kg=0.02,
                           material=BOARD, part_role="circuit-board",
                           attributes={"law": _law("crt_tv_board", "tv_yoke_coupling"),
                                       "controls": ["h_centre_current", "v_centre_current"]})
    for k, column in enumerate(("h_current", "v_current")):
        _contact_pin(centring, column, "out", (x + 0.04 + 0.006 * k, y + 2 * half[1], z), UP)
    m.parts.append(centring)
    m.lines.append(_contact("deflection_board.board_to_centring", board.identity,
                            centring.identity))
    return m


# ---------------------------------------------------------------------
#  THE CHASSIS AND THE PRODUCTS
# ---------------------------------------------------------------------
def chassis(identity, label, note, controls, bays, params: dict | None = None,
            face: str = "round"):
    """The case, bezel and fascia with one knob per control, and a seat for
    each bay named (the tube's cradle among them). The bezel fits the tube's
    faceplate (`face`)."""
    _face(face)
    p = _params(params)
    hx, hy, hz = CASE_HALF
    axis_y, at = _tube_frame(p)
    front = hz
    m = _machine(identity, label, note)
    # ---- the hull, folded sheet: the bottom pan carries the case's mounts
    case = MachinePart(f"{identity}.case", "structural-member", (0.0, 0.5 * SHEET, 0.0),
                       (hx, 0.5 * SHEET, hz), mass_kg=_box_mass((hx, 0.5 * SHEET, hz), 2700.0),
                       material="aluminium", part_role="structure",
                       attributes={"hull": "bottom-pan"})
    hull = _hull(identity, face, axis_y)
    _port(case, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, hz, role="ground-anchor")
    for sign, pole in ((-1.0, "negative"), (1.0, "positive")):
        _port(case, f"input_{pole}", "electrical-contact", (sign * 0.03, 0.05, -hz),
              (0.0, 0.0, -1.0), 2e-3, mating=False, role=f"supply-input-{pole}")
    seats = {"tube": (TUBE_X, axis_y - FACE_RADIUS,
                      at(p["screen_z"] + 0.5 * p["faceplate_thickness"])), **BAYS}
    for bay in bays:
        _seat(case, bay, seats[bay], UP)
    # ---- the screen's bezel: a ring round a round faceplate, a frame of four
    # bars round a rectangular one; either way its window is WINDOW_HALF
    if face == "round":
        bezels = [MachinePart(f"{identity}.bezel", "structural-member",
                              (TUBE_X, axis_y, front + 0.003), (WINDOW_HALF, WINDOW_HALF, 0.003),
                              mass_kg=0.05, material=PANEL, part_role="structure",
                              attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                          "outer_radius_m": WINDOW_HALF,
                                          "inner_radius_m": FACE_RADIUS - 0.002,
                                          "thickness_m": 0.006, "bezel_window_half_m": WINDOW_HALF})]
    else:
        inner = 0.5 * panel.SPAN + 0.002
        rim = 0.5 * (WINDOW_HALF - inner)
        bars = {"top": ((0.0, inner + rim), (WINDOW_HALF, rim)),
                "bottom": ((0.0, -inner - rim), (WINDOW_HALF, rim)),
                "left": ((-inner - rim, 0.0), (rim, inner)),
                "right": ((inner + rim, 0.0), (rim, inner))}
        bezels = [MachinePart(f"{identity}.bezel_{side}", "structural-member",
                              (TUBE_X + dx, axis_y + dy, front + 0.003), (hx_, hy_, 0.003),
                              mass_kg=_box_mass((hx_, hy_, 0.003), 2700.0), material=PANEL,
                              part_role="structure", attributes={"bezel_window_half_m": WINDOW_HALF})
                  for side, ((dx, dy), (hx_, hy_)) in bars.items()]
    fascia = MachinePart(f"{identity}.fascia", "structural-member",
                         (FASCIA_X, FRONT_Y, front + FASCIA_HALF[2]), FASCIA_HALF,
                         mass_kg=_box_mass(FASCIA_HALF, 2700.0), material=PANEL,
                         part_role="structure")
    m.parts = [case, *hull, *bezels, fascia]
    # ---- knobs: one drum per control of the installed modules, six columns
    # from the top, each with the region under it kept for its label
    if len(controls) > KNOB_COLUMNS * grid_rows():
        raise ValueError(f"{identity}: {len(controls)} controls; the fascia holds "
                         f"{KNOB_COLUMNS * grid_rows()}")
    rows = {name: row for name, *row in panel.CONTROLS}
    for index, name in enumerate(controls):
        step, multiplicative, label_ = rows[name]
        column, row = index % KNOB_COLUMNS, index // KNOB_COLUMNS
        x, y = cell_x(column), knob_y(row)
        knob = MachinePart(f"{identity}.knob_{name}", "structural-member",
                           (x, y, FACE_Z + 0.5 * KNOB_HEIGHT),
                           (KNOB_RADIUS, KNOB_RADIUS, 0.5 * KNOB_HEIGHT),
                           mass_kg=_drum_mass(KNOB_RADIUS, KNOB_HEIGHT, 2700.0), material="aluminium",
                           part_role="control-knob",
                           attributes={"shape": "drum", "drum_axis": list(AXIS),
                                       "drum_radius_m": KNOB_RADIUS, "drum_length_m": KNOB_HEIGHT,
                                       "control_role": name, "control_label": label_,
                                       "control_step": step,
                                       "control_multiplicative": multiplicative,
                                       "law_column": name, "pointer_angle_deg": 0.0,
                                       "label_region": label_region(x, y, SCALE_RING[1])})
        ring, pointer = _knob_dial(identity, name, x, y, 0.0)
        m.parts += [knob, ring, pointer]
        # the pointer rides the knob; the scale ring is the knob's, on the fascia
        m.lines += [_contact(f"{identity}.knob_carries_pointer_{name}", knob.identity, pointer.identity),
                    _contact(f"{identity}.knob_scale_{name}", knob.identity, ring.identity)]
        m.lines.append(_contact(f"{identity}.fascia_holds_{name}", fascia.identity,
                                knob.identity))
    for part in (*hull, *bezels, fascia):
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                case.identity, part.identity))
    return m


def _hull(identity, face, axis_y):
    """The case's folded sheet-metal hull round its bottom pan: the front
    panel (aluminium, a raised round-cornered border bevel, a lip folded back
    over the wrapper, an opening behind the screen's bezel), the raised
    tighter-cornered bevel round the control fascia, the wrapper (top and
    sides, one folded sheet in beige wrinkle paint) tucked under the front
    panel's lip, its flanges folded in at the back and screwed to the
    aluminium back panel."""
    hx, hy, hz = CASE_HALF
    fx, fy = FRONT_HALF
    window = WINDOW_HALF - 0.004
    hole = ((TUBE_X, axis_y - FRONT_Y, window, window, window) if face == "round"
            else (TUBE_X, axis_y - FRONT_Y, window, window, 0.002))
    front = MachinePart(
        f"{identity}.front_panel", "structural-member", (0.0, FRONT_Y, hz), (fx, fy, 0.5 * LIP_DEPTH),
        mass_kg=_box_mass((fx, fy, 0.001), 2700.0), material="aluminium", part_role="structure",
        attributes={"hull": "front-panel", "shape": "rounded-loft", "loft_normal": list(AXIS),
                    "loft_u": [1.0, 0.0, 0.0], "loft_half_m": [fx, fy], "loft_radius_m": BORDER_RADIUS,
                    # lip back over the wrapper, out to the edge, up the border bevel and down
                    "loft_profile_m": [[0.0015, -LIP_DEPTH], [0.0, -LIP_DEPTH], [0.0, 0.0],
                                       [0.002, 0.003], [0.006, 0.003], [BORDER, 0.0]],
                    "loft_cap": True, "loft_hole_m": list(hole)})
    b = CONTROL_BEVEL
    bevel = MachinePart(
        f"{identity}.control_bevel", "structural-member", (FASCIA_X, FRONT_Y, hz),
        (FASCIA_HALF[0] + b["outside"], FASCIA_HALF[1] + b["outside"], 0.5 * b["height"]),
        mass_kg=0.02, material="aluminium", part_role="structure",
        attributes={"hull": "control-bevel", "shape": "rounded-loft", "loft_normal": list(AXIS),
                    "loft_u": [1.0, 0.0, 0.0],
                    "loft_half_m": [FASCIA_HALF[0] + b["outside"], FASCIA_HALF[1] + b["outside"]],
                    "loft_radius_m": b["radius"],
                    # up from the panel, across, down onto the fascia's face
                    "loft_profile_m": [[0.0, 0.0], [0.0015, b["height"]], [0.0035, b["height"]],
                                       [b["width"], 2 * FASCIA_HALF[2]]]})
    # the wrapper's section: up the right side, a bend, across the top, a
    # bend, down the left side (its outer surface; the sheet lies inside)
    r = WRAPPER_BEND
    path = [(hx, SHEET), (hx, 2 * hy - r)]
    path += [(hx - r + r * math.cos(math.radians(a)), 2 * hy - r + r * math.sin(math.radians(a)))
             for a in (15, 30, 45, 60, 75, 90)]
    path += [(-hx + r + r * math.cos(math.radians(a)), 2 * hy - r + r * math.sin(math.radians(a)))
             for a in (90, 105, 120, 135, 150, 165, 180)]
    path += [(-hx, SHEET)]
    back, front_z = -hz, hz - 0.001
    wrapper = MachinePart(
        f"{identity}.wrapper", "structural-member", (0.0, 0.0, 0.5 * (back + front_z)),
        (hx, 2 * hy, 0.5 * (front_z - back)), mass_kg=_box_mass((hx + hy, SHEET, hz), 7850.0),
        material="beige-wrinkle-paint", part_role="structure",
        attributes={"hull": "wrapper", "shape": "folded-sheet", "sheet_path_m": [list(q) for q in path],
                    "sheet_thickness_m": SHEET, "sheet_axis": list(AXIS),
                    "sheet_half_length_m": 0.5 * (front_z - back),
                    "sheet_u": [1.0, 0.0, 0.0], "sheet_v": [0.0, 1.0, 0.0]})
    plate = MachinePart(
        f"{identity}.back_panel", "structural-member", (0.0, hy, back + 0.001),
        (hx - SHEET, hy - SHEET, 0.001), mass_kg=_box_mass((hx, hy, 0.001), 2700.0),
        material="aluminium", part_role="structure", attributes={"hull": "back-panel"})
    z = back - 0.5 * SHEET
    flanges = [MachinePart(f"{identity}.wrapper_flange_{side}", "structural-member", centre, half,
                           mass_kg=_box_mass(half, 7850.0), material="beige-wrinkle-paint",
                           part_role="structure", attributes={"hull": "wrapper-flange"})
               for side, centre, half in (
                   ("top", (0.0, 2 * hy - 0.5 * FLANGE, z), (hx, 0.5 * FLANGE, 0.5 * SHEET)),
                   ("left", (-hx + 0.5 * FLANGE, hy, z), (0.5 * FLANGE, hy - FLANGE, 0.5 * SHEET)),
                   ("right", (hx - 0.5 * FLANGE, hy, z), (0.5 * FLANGE, hy - FLANGE, 0.5 * SHEET)))]
    # screws through the flanges into the back panel, round its edge
    head_z = back - SHEET - 0.001
    across = int((2 * hx - 2 * FLANGE) // SCREW_PITCH)
    up = int((2 * hy - 2 * FLANGE) // SCREW_PITCH)
    spots = [(-hx + FLANGE + (2 * hx - 2 * FLANGE) * k / across, 2 * hy - 0.5 * FLANGE)
             for k in range(across + 1)]
    spots += [(side * (hx - 0.5 * FLANGE), FLANGE + (2 * hy - 3 * FLANGE) * k / max(up, 1))
              for side in (-1, 1) for k in range(up + 1)]
    screws = [MachinePart(f"{identity}.back_screw_{k}", "structural-member", (x, y, head_z),
                          (0.0035, 0.0035, 0.001), mass_kg=0.002, material="steel-plate",
                          part_role="fastener",
                          attributes={"shape": "drum", "drum_axis": [0.0, 0.0, -1.0],
                                      "drum_radius_m": 0.0035, "drum_length_m": 0.002})
              for k, (x, y) in enumerate(spots)]
    return [front, bevel, wrapper, plate, *flanges, *screws]


def _knob_dial(identity, name, x, y, angle_deg):
    """A knob's white scale ring on the fascia and the white pointer raised on
    its top, turned to `angle_deg` (0 is twelve o'clock)."""
    inner, outer, thick = SCALE_RING
    ring = MachinePart(f"{identity}.scale_{name}", "structural-member", (x, y, FACE_Z + 0.5 * thick),
                       (outer, outer, 0.5 * thick), mass_kg=0.0005, material="white-enamel",
                       part_role="control-scale",
                       attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                   "outer_radius_m": outer, "inner_radius_m": inner,
                                   "thickness_m": thick})
    a = math.radians(angle_deg)
    along, across = (math.sin(a), math.cos(a), 0.0), (math.cos(a), -math.sin(a), 0.0)
    reach = 0.5 * (0.15 + 0.9) * KNOB_RADIUS
    half = (0.0006, 0.5 * (0.9 - 0.15) * KNOB_RADIUS, 0.0004)
    pointer = MachinePart(f"{identity}.pointer_{name}", "structural-member",
                          (x + along[0] * reach, y + along[1] * reach,
                           FACE_Z + KNOB_HEIGHT + half[2]), half, mass_kg=0.0001,
                          material="white-enamel", part_role="control-pointer",
                          attributes={"box_axes": [list(across), list(along), [0.0, 0.0, 1.0]],
                                      "pointer_angle_deg": angle_deg})
    return [ring, pointer]


#: panel controls no module carries: the page's display and the TV station's clock
DISPLAY_CONTROLS = ("exposure", "station_pixel_rate")

#: the identity and label of each product, and what it is built from
PRODUCTS = {
    "lab_scope": dict(
        identity="crt-oscilloscope", label="CRT oscilloscope",
        note="A single-beam lab scope: an electrostatic tube on a triggered timebase and "
             "plate amplifiers with an X-Y switch, aluminised phosphor screen; the tube is "
             "drawn from its laws' parameters."),
    "tv_set": dict(
        identity="crt-tv-set", label="CRT television",
        note="A monochrome receiver: a magnetic tube and yoke on a flyback line stage and a "
             "linear frame amplifier, sync separator and holds; the tube is drawn from its "
             "laws' parameters."),
}


def product_modules(product: str, params: dict | None = None, face: str = "round"):
    """[(placement name, module, bay, host)] for a product, and the harness
    columns its builder wires."""
    if product == "lab_scope":
        return ([("tube", crt_tube("electrostatic", params, face), "tube", "chassis"),
                 ("hv", hv_supply(), "hv", "chassis"),
                 ("drive", scope_amplifier(), "drive_a", "chassis")],
                ("x_deflection_voltage", "y_deflection_voltage", "blank", "supply_voltage"))
    if product == "tv_set":
        return ([("tube", crt_tube("magnetic", params, face), "tube", "chassis"),
                 ("yoke", deflection_yoke(params), "yoke", "tube"),
                 ("hv", hv_supply(), "hv", "chassis"),
                 ("receiver", tv_receiver(), "drive_a", "chassis"),
                 ("deflection", deflection_board(), "drive_b", "chassis")],
                ("blank", "grid_voltage", "h_drive_edge_time", "v_input", "h_current",
                 "v_current", "supply_voltage"))
    raise KeyError(f"unknown CRT product {product!r}; known: {sorted(PRODUCTS)}")


def crt_machine(product: str = "lab_scope", params: dict | None = None, face: str = "round"):
    """A CRT product at an operating point (default: the panel's PARAMS), its
    tube's faceplate round or rectangular (`face`)."""
    modules, columns = product_modules(product, params, face)
    info = PRODUCTS[product]
    controls = modular.controls_of([m for _n, m, _b, _h in modules])
    bays = [bay for _n, _m, bay, host in modules if host == "chassis"]
    root = chassis(info["identity"], info["label"], info["note"], controls, bays, params, face)
    return modular.assemble(info["identity"], info["label"], info["note"], ("chassis", root),
                            [modular.Fit(name, m, bay, host) for name, m, bay, host in modules],
                            columns)


def oscilloscope(params: dict | None = None):
    """The lab scope (`crt_machine("lab_scope")`)."""
    return crt_machine("lab_scope", params)


def tv_set(params: dict | None = None):
    return crt_machine("tv_set", params)


#: the Studio's bench instruments: the lab scope with each faceplate
OSCILLOSCOPE_PARTS = {"crt-oscilloscope": oscilloscope,
                      "crt-oscilloscope/rectangular-tube":
                          lambda: crt_machine("lab_scope", face="rectangular")}
