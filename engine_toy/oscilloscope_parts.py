"""The CRT oscilloscope as a Machine: case, tube, yoke, panel and probe jack.

The tube is drawn from the numbers its law runs on (`crt_scope_panel.PARAMS`,
the operating point of `crt_scope_law`): neck radius, gun to lens, the two
plate pairs at their z, gaps and lengths, the yoke's bore, outer radius,
length and z, and the faceplate at `screen_z` with its thickness and radius
of curvature. The law's z runs from the cathode (0) to the screen; here it
runs along +Z to the front of the case, so the screen faces the viewer.

Every part that carries physics names the stages of the law it runs
(`law_stages`): together they are exactly `crt_scope_law.STAGES` and
`crt_yoke_driver.STAGES`, each stage once. Nothing here runs a law. The
signal reaches the amplifier through a normalled insert jack
(`signal_ports.build_signal_jack`) switched to its pass-through, so the probe
voltage is the amplifier's `signal`; the path runs on a Nodus canvas or a
compiled law batch, not in the machine sim. This module must not import
`crt_scope_law`: that import builds the SymPy system and runs `sp.solve`,
and the Studio catalogue imports this module.

The front-panel knobs are `crt_scope_panel.CONTROLS`, one drum each, with
the control's name as `control_role`. A knob declares which column it sets;
it holds no value. The value is the law column's (PARAMS) until a runtime
sets it.

Approximations of the drawing only: the funnel is a stack of drums (the
mesh has no cone), and glass parts are drawn solid.
"""
from __future__ import annotations

import math

import numpy as np

import crt_scope_panel as panel
import signal_ports
from light_table_parts import (AXIS, DOWN, _box_mass, _contact, _drum_mass, _machine,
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

#: which law stages each part runs (crt_scope_law / crt_yoke_driver)
LAW_STAGES = {
    "amplifier": ("crt_timebase", "crt_amplifiers"),
    "hv_supply": ("crt_supply",),
    "gun": ("crt_optics",),
    "y_plates": ("crt_y_plates",),
    "x_plates": ("crt_x_plates",),
    "yoke": ("crt_yoke_field", "crt_yoke_entry", "crt_yoke_turn", "crt_yoke_solve",
             "crt_yoke_angle", "crt_yoke_exit"),
    "funnel": ("crt_flight", "crt_hit"),
    "faceplate": ("crt_landing", "crt_aluminium", "crt_spot", "crt_texel", "crt_phosphor"),
}
YOKE_DRIVER_STAGES = ("yoke_vertical_amp", "hout_edge", "hout_newton_1", "hout_newton_2",
                      "hout_newton_3", "hout_newton_4", "hout_advance")


def _law(key):
    return {"module": "crt_scope_law", "stages": list(LAW_STAGES[key])}


def oscilloscope(params: dict | None = None) -> "Machine":
    """The scope at an operating point (default: the launcher's PARAMS)."""
    p = {**panel.PARAMS, **(params or {})}
    hx, hy, hz = CASE_HALF
    axis_y = hy
    front = hz
    face_t = p["faceplate_thickness"]
    # law z -> part z: the faceplate's outer face 4 mm behind the case front
    z0 = front - 0.004 - (p["screen_z"] + face_t)

    def at(z_law):
        return z0 + z_law

    def drum(identity, z_lo, z_hi, radius, material, density, role, **attributes):
        length = z_hi - z_lo
        return MachinePart(identity, "structural-member", (TUBE_X, axis_y, at(0.5 * (z_lo + z_hi))),
                           (radius, radius, 0.5 * length),
                           mass_kg=_drum_mass(radius, length, density), material=material,
                           part_role=role,
                           attributes={"shape": "drum", "drum_axis": list(AXIS),
                                       "drum_radius_m": radius, "drum_length_m": length,
                                       **attributes})

    m = _machine("crt-oscilloscope", "CRT oscilloscope",
                 "A single-beam CRT scope: electrostatic plates and a magnetic yoke, "
                 "aluminised phosphor screen; the tube is drawn from its law's parameters.")
    case = MachinePart("oscilloscope.case", "structural-member", (0.0, hy, 0.0), CASE_HALF,
                       mass_kg=_box_mass((hx, hy, 0.002), STEEL_KG_M3) * 6.0,
                       material="steel-plate", part_role="structure")
    _port(case, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, hz, role="ground-anchor")
    for sign, pole in ((-1.0, "negative"), (1.0, "positive")):
        _port(case, f"input_{pole}", "electrical-contact", (sign * 0.03, 0.05, -hz),
              (0.0, 0.0, -1.0), 2e-3, mating=False, role=f"supply-input-{pole}")
    m.parts = [case]

    # ---- the tube, cathode to screen
    neck_r = p["neck_radius"]
    neck_end = p["yoke_z"] + p["yoke_length"]
    neck = drum("oscilloscope.tube.neck", -0.02, neck_end, neck_r, GLASS, GLASS_KG_M3,
                "vacuum-envelope")
    gun = drum("oscilloscope.tube.gun", 0.0, p["lens_z"] + 0.01, 0.5 * neck_r, "steel-plate",
               STEEL_KG_M3, "electron-gun", law=_law("gun"),
               lens_z_m=p["lens_z"], cathode_z_m=0.0)
    m.parts += [neck, gun]

    def plates(key, gap, length, z, across):
        out = []
        thin, wide = 0.00025, 0.004
        for sign in (-1.0, 1.0):
            centre = [TUBE_X, axis_y, at(z + 0.5 * length)]
            centre[across] += sign * (0.5 * gap + thin)
            half = [wide, wide, 0.5 * length]
            half[across] = thin
            out.append(MachinePart(f"oscilloscope.tube.{key}_{'minus' if sign < 0 else 'plus'}",
                                   "structural-member", tuple(centre), tuple(half),
                                   mass_kg=_box_mass(half, STEEL_KG_M3), material="steel-plate",
                                   part_role="deflection-plate",
                                   attributes={"plate_pair": key, "plate_gap_m": gap,
                                               "plate_length_m": length,
                                               # the pair runs one stage: it is declared once
                                               **({"law": _law(key)} if sign > 0 else {})}))
        return out

    m.parts += plates("y_plates", p["y_plate_gap"], p["y_plate_length"], p["y_plate_z"], 1)
    m.parts += plates("x_plates", p["x_plate_gap"], p["x_plate_length"], p["x_plate_z"], 0)

    screen_z = p["screen_z"]
    edges = np.linspace(neck_end, screen_z, FUNNEL_STEPS + 1)
    radii = np.linspace(neck_r, FACE_RADIUS, FUNNEL_STEPS + 1)[1:]
    for k, (lo, hi, radius) in enumerate(zip(edges[:-1], edges[1:], radii)):
        extra = {"law": _law("funnel")} if k == 0 else {}
        m.parts.append(drum(f"oscilloscope.tube.funnel_{k}", float(lo), float(hi), float(radius),
                            GLASS, GLASS_KG_M3, "vacuum-envelope", **extra))
    face = drum("oscilloscope.tube.faceplate", screen_z, screen_z + face_t, FACE_RADIUS, GLASS,
                GLASS_KG_M3, "screen", law=_law("faceplate"),
                screen={"face_normal": [0.0, 0.0, 1.0], "tangent": [1.0, 0.0, 0.0],
                        "span_m": panel.SPAN, "grid": panel.GRID,
                        "radius_of_curvature_m": p["faceplate_radius"],
                        "emits": "luminance"})
    _port(face, "face", "optical-screen", (TUBE_X, axis_y, at(screen_z + face_t)), AXIS,
          0.5 * panel.SPAN, mating=False, role="screen-face")
    m.parts.append(face)

    # ---- the yoke over the neck: a ferrite-backed saddle pair
    yoke_r, ferrite_r, yoke_l = p["yoke_radius"], p["ferrite_radius"], p["yoke_length"]
    yoke = MachinePart("oscilloscope.yoke", "structural-member",
                       (TUBE_X, axis_y, at(p["yoke_z"] + 0.5 * yoke_l)),
                       (ferrite_r, ferrite_r, 0.5 * yoke_l),
                       mass_kg=math.pi * (ferrite_r ** 2 - yoke_r ** 2) * yoke_l * COPPER_KG_M3,
                       material="copper", part_role="deflection-yoke",
                       attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                   "outer_radius_m": ferrite_r, "inner_radius_m": yoke_r,
                                   "thickness_m": yoke_l, "law": _law("yoke"),
                                   "h_turns": p["h_turns"], "v_turns": p["v_turns"],
                                   "ferrite_mu": p["ferrite_mu"]})
    m.parts.append(yoke)

    # ---- bezel round the screen, the panel, the boards inside
    bezel = MachinePart("oscilloscope.bezel", "structural-member",
                        (TUBE_X, axis_y, front + 0.003), (FACE_RADIUS + 0.012,) * 2 + (0.003,),
                        mass_kg=0.05, material=PANEL, part_role="structure",
                        attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                    "outer_radius_m": FACE_RADIUS + 0.012,
                                    "inner_radius_m": 0.5 * panel.SPAN * math.sqrt(2.0) * 0.98,
                                    "thickness_m": 0.006})
    panel_half = (0.085, hy - 0.006, 0.002)
    front_panel = MachinePart("oscilloscope.fascia", "structural-member",
                              (hx - panel_half[0] - 0.006, hy, front + panel_half[2]),
                              panel_half, mass_kg=_box_mass(panel_half, 2700.0),
                              material=PANEL, part_role="structure")
    hv = MachinePart("oscilloscope.hv_supply", "structural-member", (0.11, 0.05, -0.15),
                     (0.05, 0.04, 0.07), mass_kg=0.9, material="steel-plate",
                     part_role="power-supply", attributes={"law": _law("hv_supply")})
    board_half = (0.07, 0.001, 0.09)
    amplifier = MachinePart("oscilloscope.amplifier_board", "structural-member",
                            (0.10, 0.012, 0.10), board_half,
                            mass_kg=_box_mass(board_half, BOARD_KG_M3), material=BOARD,
                            part_role="circuit-board", attributes={"law": _law("amplifier")})
    yoke_driver = MachinePart("oscilloscope.yoke_driver_board", "structural-member",
                              (TUBE_X, 0.012, -0.12), board_half,
                              mass_kg=_box_mass(board_half, BOARD_KG_M3), material=BOARD,
                              part_role="circuit-board",
                              attributes={"law": {"module": "crt_yoke_driver",
                                                  "stages": list(YOKE_DRIVER_STAGES)},
                                          "drives": {"part": yoke.identity,
                                                     "columns": ["h_current", "v_current"]}})
    m.parts += [bezel, front_panel, hv, amplifier, yoke_driver]

    # ---- knobs: one drum per launcher control, four columns from the top
    radius, height = 0.0075, 0.012
    face_z = front + 2 * panel_half[2]
    x0 = front_panel.position[0] - panel_half[0] + 0.02
    for index, (name, step, multiplicative, label) in enumerate(panel.CONTROLS):
        column, row = index % 4, index // 4
        knob = MachinePart(f"oscilloscope.knob_{name}", "structural-member",
                           (x0 + 0.04 * column, 2 * hy - 0.025 - 0.026 * row, face_z + 0.5 * height),
                           (radius, radius, 0.5 * height),
                           mass_kg=_drum_mass(radius, height, 2700.0), material="aluminium",
                           part_role="control-knob",
                           attributes={"shape": "drum", "drum_axis": list(AXIS),
                                       "drum_radius_m": radius, "drum_length_m": height,
                                       "control_role": name, "control_label": label,
                                       "control_step": step,
                                       "control_multiplicative": multiplicative,
                                       "law_column": name if name in p else None})
        m.parts.append(knob)
        m.lines.append(_contact(f"oscilloscope.fascia_holds_{name}", front_panel.identity,
                                knob.identity))

    # ---- CH1: the probe plugs in here, straight to the amplifier's `signal`
    jack, path = signal_ports.build_signal_jack(
        "oscilloscope.ch1_jack", (x0 + 0.02, 0.025, face_z + 0.006),
        device_part=amplifier.identity, device_input="signal", load_resistance_ohm=1.0e6,
        # a scope input has no gain stage of its own: the probe voltage is `signal`
        insert=signal_ports.PASS_THROUGH)
    m.parts.append(jack)
    m.lines.append(path)

    for part in m.parts[1:]:
        if part.part_role != "control-knob":
            m.lines.append(_contact(f"oscilloscope.case_to_{part.identity.rsplit('.', 1)[1]}",
                                    case.identity, part.identity))
    return m


OSCILLOSCOPE_PARTS = {"crt-oscilloscope": oscilloscope}
