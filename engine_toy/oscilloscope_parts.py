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

#: the case: half extents (m); the tube sits left of centre, the panel right
CASE_HALF = (0.19, 0.11, 0.27)
TUBE_X = -0.075
#: the faceplate's drawn radius: the screen span with a margin for the bezel
FACE_RADIUS = 0.075
FUNNEL_STEPS = 4
#: where each bay's module seats in the chassis (the centre of its seat)
BOARD_HALF = (0.07, 0.001, 0.09)
BAYS = {"drive_a": (0.10, 0.011, 0.10), "drive_b": (TUBE_X, 0.011, -0.12),
        "hv": (0.11, 0.01, -0.15)}
YOKE_DRIVER_STAGES = ("yoke_vertical_amp", "hout_edge", "hout_newton_1", "hout_newton_2",
                      "hout_newton_3", "hout_newton_4", "hout_advance")


def _params(params):
    return {**panel.PARAMS, **(params or {})}


def _tube_frame(p):
    """(axis height, law z -> chassis z) for the tube in this case."""
    _hx, hy, hz = CASE_HALF
    z0 = hz - 0.004 - (p["screen_z"] + p["faceplate_thickness"])
    return hy, (lambda z_law: z0 + z_law)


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
def crt_tube(kind: str = "electrostatic", params: dict | None = None):
    """A monochrome tube: `electrostatic` (plates inside the neck, their pins
    out on it) or `magnetic` (no plates; a seat on the neck for a yoke)."""
    if kind not in ("electrostatic", "magnetic"):
        raise ValueError(f"unknown tube {kind!r}")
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
    face = drum("faceplate", screen_z, screen_z + face_t, FACE_RADIUS, GLASS, GLASS_KG_M3,
                "screen", law=_law("crt_envelope", "crt_landing", "crt_aluminium", "crt_spot"),
                screen={"face_normal": [0.0, 0.0, 1.0], "tangent": [1.0, 0.0, 0.0],
                        "span_m": panel.SPAN, "grid": panel.GRID,
                        "radius_of_curvature_m": p["faceplate_radius"], "emits": "luminance"})
    _port(face, "face", "optical-screen", (TUBE_X, axis_y, at(screen_z + face_t)), AXIS,
          0.5 * panel.SPAN, mating=False, role="screen-face")
    # the tube rests in the chassis's cradle under its faceplate rim
    _seat(face, "tube", (TUBE_X, axis_y - FACE_RADIUS, at(screen_z + 0.5 * face_t)), DOWN)
    m.parts.append(face)
    # the screen: the phosphor coat on the faceplate's inner face
    coat = 2e-5
    m.parts.append(drum("phosphor", screen_z - coat, screen_z, FACE_RADIUS - 0.002,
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
    """A panel jack on the board's front edge, its path to the board's input."""
    x, y, z = board.position
    _hx, hy, hz = CASE_HALF
    jack, path = signal_ports.build_signal_jack(
        identity, (0.10 - 0.07 + 0.02 + 0.025 * k, 0.025, hz + 0.004 + 0.006),
        device_part=board.identity, device_input=column, load_resistance_ohm=1.0e6,
        # an input with no gain stage of its own: the probe voltage is the column
        insert=signal_ports.PASS_THROUGH)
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
def chassis(identity, label, note, controls, bays, params: dict | None = None):
    """The case, bezel and fascia with one knob per control, and a seat for
    each bay named (the tube's cradle among them)."""
    p = _params(params)
    hx, hy, hz = CASE_HALF
    axis_y, at = _tube_frame(p)
    front = hz
    m = _machine(identity, label, note)
    case = MachinePart(f"{identity}.case", "structural-member", (0.0, hy, 0.0), CASE_HALF,
                       mass_kg=_box_mass((hx, hy, 0.002), STEEL_KG_M3) * 6.0,
                       material="steel-plate", part_role="structure")
    _port(case, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, hz, role="ground-anchor")
    for sign, pole in ((-1.0, "negative"), (1.0, "positive")):
        _port(case, f"input_{pole}", "electrical-contact", (sign * 0.03, 0.05, -hz),
              (0.0, 0.0, -1.0), 2e-3, mating=False, role=f"supply-input-{pole}")
    seats = {"tube": (TUBE_X, axis_y - FACE_RADIUS,
                      at(p["screen_z"] + 0.5 * p["faceplate_thickness"])), **BAYS}
    for bay in bays:
        _seat(case, bay, seats[bay], UP)
    bezel = MachinePart(f"{identity}.bezel", "structural-member",
                        (TUBE_X, axis_y, front + 0.003), (FACE_RADIUS + 0.012,) * 2 + (0.003,),
                        mass_kg=0.05, material=PANEL, part_role="structure",
                        attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                    "outer_radius_m": FACE_RADIUS + 0.012,
                                    "inner_radius_m": 0.5 * panel.SPAN * math.sqrt(2.0) * 0.98,
                                    "thickness_m": 0.006})
    panel_half = (0.085, hy - 0.006, 0.002)
    fascia = MachinePart(f"{identity}.fascia", "structural-member",
                         (hx - panel_half[0] - 0.006, hy, front + panel_half[2]), panel_half,
                         mass_kg=_box_mass(panel_half, 2700.0), material=PANEL,
                         part_role="structure")
    m.parts = [case, bezel, fascia]
    # ---- knobs: one drum per control of the installed modules, six columns
    # from the top
    radius, height = 0.0075, 0.012
    face_z = front + 2 * panel_half[2]
    x0 = fascia.position[0] - panel_half[0] + 0.02
    rows = {name: row for name, *row in panel.CONTROLS}
    for index, name in enumerate(controls):
        step, multiplicative, label_ = rows[name]
        column, row = index % 6, index // 6
        knob = MachinePart(f"{identity}.knob_{name}", "structural-member",
                           (x0 + 0.027 * column, 2 * hy - 0.025 - 0.025 * row,
                            face_z + 0.5 * height),
                           (radius, radius, 0.5 * height),
                           mass_kg=_drum_mass(radius, height, 2700.0), material="aluminium",
                           part_role="control-knob",
                           attributes={"shape": "drum", "drum_axis": list(AXIS),
                                       "drum_radius_m": radius, "drum_length_m": height,
                                       "control_role": name, "control_label": label_,
                                       "control_step": step,
                                       "control_multiplicative": multiplicative,
                                       "law_column": name})
        m.parts.append(knob)
        m.lines.append(_contact(f"{identity}.fascia_holds_{name}", fascia.identity,
                                knob.identity))
    for part in (bezel, fascia):
        m.lines.append(_contact(f"{identity}.case_to_{part.identity.rsplit('.', 1)[1]}",
                                case.identity, part.identity))
    return m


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


def product_modules(product: str, params: dict | None = None):
    """[(placement name, module, bay, host)] for a product, and the harness
    columns its builder wires."""
    if product == "lab_scope":
        return ([("tube", crt_tube("electrostatic", params), "tube", "chassis"),
                 ("hv", hv_supply(), "hv", "chassis"),
                 ("drive", scope_amplifier(), "drive_a", "chassis")],
                ("x_deflection_voltage", "y_deflection_voltage", "blank", "supply_voltage"))
    if product == "tv_set":
        return ([("tube", crt_tube("magnetic", params), "tube", "chassis"),
                 ("yoke", deflection_yoke(params), "yoke", "tube"),
                 ("hv", hv_supply(), "hv", "chassis"),
                 ("receiver", tv_receiver(), "drive_a", "chassis"),
                 ("deflection", deflection_board(), "drive_b", "chassis")],
                ("blank", "grid_voltage", "h_drive_edge_time", "v_input", "h_current",
                 "v_current", "supply_voltage"))
    raise KeyError(f"unknown CRT product {product!r}; known: {sorted(PRODUCTS)}")


def crt_machine(product: str = "lab_scope", params: dict | None = None):
    """A CRT product at an operating point (default: the panel's PARAMS)."""
    modules, columns = product_modules(product, params)
    info = PRODUCTS[product]
    controls = modular.controls_of([m for _n, m, _b, _h in modules])
    bays = [bay for _n, _m, bay, host in modules if host == "chassis"]
    root = chassis(info["identity"], info["label"], info["note"], controls, bays, params)
    return modular.assemble(info["identity"], info["label"], info["note"], ("chassis", root),
                            [modular.Fit(name, m, bay, host) for name, m, bay, host in modules],
                            columns)


def oscilloscope(params: dict | None = None):
    """The lab scope (`crt_machine("lab_scope")`)."""
    return crt_machine("lab_scope", params)


def tv_set(params: dict | None = None):
    return crt_machine("tv_set", params)


OSCILLOSCOPE_PARTS = {"crt-oscilloscope": oscilloscope}
