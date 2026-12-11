"""A single incandescent moving-coil VU meter as a Machine document.

The dial, moving needle, cover, filament and input belong to the graph. The
needle's pose is the existing crt_amplifier law's deflection (0..VU_PIN); the
part is rebuilt from that absolute state for each Phong bake key.
"""
from __future__ import annotations

import math

import crt_amplifier
import lab_instrument as lab
from light_table_parts import AXIS, _contact, _machine, _port
from machines import MachineLine, MachinePart

HALF = (0.030, 0.0135)
BEZEL = 0.0025
SWEEP_DEG = 90.0
FILAMENT_K = 2800.0


def meter_insert(deflection: float = 0.0, channel: str = "left", lamp_count: int = 1):
    """A replaceable illuminated movement seated in the receiver face, showing
    `channel`'s needle (crt_amplifier's needle_<channel>). Its lamp board
    carries the filament law (incandescent_law) standing for `lamp_count`
    bulbs on one supply (each shows the law's temperature), or none when
    `lamp_count` is 0: another insert's law stands for its bulb. The law's
    lamp_port publishes those bulbs' admittance on their supply.

    Local origin is the fascia opening's centre. The dial is recessed behind
    its bezel and cover; the magnet, former and spring sit behind its plate.
    The tungsten wire lies inside the cavity and lights a transmissive orange
    acrylic pointer plus the white scale, all from real scene triangles.
    """
    if not math.isfinite(deflection) or not 0 <= deflection <= float(crt_amplifier.VU_PIN):
        raise ValueError("Needle deflection exceeds its physical stops")
    m = _machine("incandescent-vu", "Incandescent moving-coil VU insert",
                 "Recessed dial, scale, pivot, coil, magnet, hairspring, glass, tungsten lamp and acrylic pointer")
    frame = MachinePart("meter.frame", "structural-member", (0, 0, 0),
                        (HALF[0] + BEZEL, HALF[1] + BEZEL, 0.002),
                        mass_kg=0.009, material="black_matte_paint", part_role="meter-bezel",
                        attributes={"shape": "rounded-loft", "loft_normal": list(AXIS),
                                    "loft_u": [1, 0, 0], "loft_half_m": [HALF[0] + BEZEL,
                                                                         HALF[1] + BEZEL],
                                    "loft_radius_m": 0.002, "loft_hole_m": [0, 0, HALF[0], HALF[1], 0.001],
                                    "loft_profile_m": [[-0.002, 0], [0.001, 0], [0.003, 0.001]]})
    _port(frame, "seat", "structural-mount", (0, 0, 0), AXIS, 0.004, role=f"seat:meter_{channel}")
    dial = MachinePart("meter.dial", "structural-member", (0, 0, -0.003),
                       (HALF[0] - 0.001, HALF[1] - 0.001, 0.00035), mass_kg=0.005,
                       material="vu-dial-card", part_role="vu-meter",
                       attributes={"meter": {"column": f"needle_{channel}", "zero": float(crt_amplifier.VU_ZERO),
                                              "sweep_deg": SWEEP_DEG, "label": "VU"}})
    cavity = [MachinePart(f"meter.cavity_{side}", "structural-member", centre, half,
                          mass_kg=0.0007, material="black_matte_paint", part_role="meter-cavity")
              for side, centre, half in (
                  ("left", (-HALF[0], 0, -0.001), (0.0006, HALF[1], 0.002)),
                  ("right", (HALF[0], 0, -0.001), (0.0006, HALF[1], 0.002)),
                  ("top", (0, HALF[1], -0.001), (HALF[0], 0.0006, 0.002)),
                  ("bottom", (0, -HALF[1], -0.001), (HALF[0], 0.0006, 0.002)))]
    magnet = MachinePart("meter.magnet", "structural-member", (0, -0.008, -0.008),
                         (0.004, 0.004, 0.002), mass_kg=0.003, material="blackened_steel",
                         part_role="permanent-magnet", attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                           "outer_radius_m": 0.004, "inner_radius_m": 0.0015, "thickness_m": 0.004})
    coil = MachinePart("meter.coil", "structural-member", (0, -0.008, -0.005),
                       (0.0018, 0.0018, 0.0007), mass_kg=0.0002, material="copper",
                       part_role="moving-coil", attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                         "outer_radius_m": 0.0018, "inner_radius_m": 0.0008, "thickness_m": 0.0014})
    pivot = MachinePart("meter.pivot", "structural-member", (0, -0.008, -0.001),
                        (0.001, 0.001, 0.0005), mass_kg=0.0002, material="copper",
                        part_role="jewel-bearing", attributes={"shape": "drum", "drum_axis": list(AXIS),
                           "drum_radius_m": 0.001, "drum_length_m": 0.001})
    angle = math.radians(-SWEEP_DEG / 2 + SWEEP_DEG * deflection / float(crt_amplifier.VU_PIN))
    tip = MachinePart("meter.pointer_tip", "structural-member",
                      (0.019 * math.sin(angle), -0.008 + 0.019 * math.cos(angle), -0.0004),
                      (0.0004, 0.0004, 0.0004), mass_kg=0.00001,
                      material="orange-dyed-glass", part_role="pointer-tip")
    lamp_y = -0.0105
    lamp_a = MachinePart("meter.lamp_terminal_a", "structural-member", (-0.004, lamp_y, -0.001),
                         (0.00045, 0.00045, 0.00045), mass_kg=0.00001,
                         material="copper", part_role="lamp-terminal")
    lamp_b = MachinePart("meter.lamp_terminal_b", "structural-member", (0.004, lamp_y, -0.001),
                         (0.00045, 0.00045, 0.00045), mass_kg=0.00001,
                         material="copper", part_role="lamp-terminal")
    bulb = MachinePart("meter.bulb_envelope", "structural-member", (0, lamp_y, -0.001),
                       (0.00525, 0.002, 0.002), mass_kg=0.0003,
                       material="crt-glass", part_role="lamp-envelope",
                       attributes={"shape": "drum", "drum_axis": [1, 0, 0],
                                   "drum_radius_m": 0.002, "drum_length_m": 0.0105})
    bulb_left = MachinePart("meter.bulb_socket_left", "structural-member", (-0.00525, lamp_y, -0.001),
                            (0.00055, 0.0021, 0.0021), mass_kg=0.0001,
                            material="copper", part_role="lamp-socket",
                            attributes={"shape": "drum", "drum_axis": [1, 0, 0],
                                        "drum_radius_m": 0.0021, "drum_length_m": 0.0011})
    bulb_right = MachinePart("meter.bulb_socket_right", "structural-member", (0.00525, lamp_y, -0.001),
                             (0.00055, 0.0021, 0.0021), mass_kg=0.0001,
                             material="copper", part_role="lamp-socket",
                             attributes={"shape": "drum", "drum_axis": [1, 0, 0],
                                         "drum_radius_m": 0.0021, "drum_length_m": 0.0011})
    reflector = MachinePart("meter.lamp_reflector", "structural-member", (0, -0.013, -0.001),
                            (0.0065, 0.0003, 0.002), mass_kg=0.0005,
                            material="aluminum_mirror", part_role="lamp-reflector")
    shield = MachinePart("meter.lamp_shield", "structural-member", (0, lamp_y, 0.0015),
                         (0.007, 0.002, 0.00025), mass_kg=0.0004,
                         material="black_matte_paint", part_role="lamp-shield")
    glass = MachinePart("meter.cover_glass", "structural-member", (0, 0, 0.0036),
                        (HALF[0], HALF[1], 0.00035), mass_kg=0.004,
                        material="crt-glass", part_role="meter-cover")
    board = MachinePart("meter.lamp_board", "structural-member", (0, 0, -0.014),
                        (0.009, 0.003, 0.0008), mass_kg=0.0007,
                        material="fr4-laminate", part_role="circuit-board",
                        attributes={"law": {"module": "incandescent_law", "stages": ["lamp_port", "lamp"],
                                            "rows": "sample", "parameters": {"lamp_count": float(lamp_count)}}}
                        if lamp_count else {})
    m.parts = [frame, dial, *cavity, magnet, coil, pivot, tip,
               lamp_a, lamp_b, bulb, bulb_left, bulb_right, reflector, shield, glass, board]
    m.lines = [MachineLine("meter.pointer", pivot.identity, tip.identity, "pinned-joint",
                           radius=0.00065, circuit_identity="movement", material="orange-dyed-glass"),
               MachineLine("meter.filament", lamp_a.identity, lamp_b.identity, "bolted-flange",
                           radius=0.00028, circuit_identity="lamp", material="tungsten-filament",
                           attributes={"temperature_k": FILAMENT_K})]
    for i in range(11):
        a = math.radians(-45 + i * 9)
        points = []
        for end, radius in (("inner", 0.020), ("outer", 0.022 if i % 5 == 0 else 0.021)):
            point = MachinePart(f"meter.scale_{i}_{end}", "structural-member",
                (radius * math.sin(a), -0.008 + radius * math.cos(a), -0.00235),
                (0.00006, 0.00006, 0.00006), mass_kg=0.000001,
                material="blackened_steel", part_role="scale-mark")
            points.append(point)
        m.parts.extend(points)
        m.lines.append(MachineLine(f"meter.scale_{i}", points[0].identity, points[1].identity,
                                   "bolted-flange", radius=0.00009, circuit_identity="dial",
                                   material="blackened_steel"))
    m.lines.extend(_contact(f"meter.mount_{p.identity.rsplit('.',1)[-1]}", frame.identity, p.identity)
                   for p in (dial, *cavity, magnet, bulb, bulb_left, bulb_right,
                             reflector, shield, glass, board))
    return m


def vu_meter(deflection: float = 0.0):
    if not math.isfinite(deflection) or not 0 <= deflection <= float(crt_amplifier.VU_PIN):
        raise ValueError("VU needle deflection must be between its physical stops")
    identity = "vu-meter"
    m = _machine(identity, "Incandescent VU meter",
                 "One moving-coil meter with a glass-covered dial and tungsten filament")
    front = (HALF[0] + BEZEL, HALF[1] + BEZEL)
    depth = 0.035
    case, *hull = lab.hull(identity, front, depth, opening=(0.0, lab.front_y(front), HALF[0], HALF[1], 0.002))
    y = lab.front_y(front)
    z = depth + lab.FASCIA_THICKNESS
    face = MachinePart(f"{identity}.dial", "structural-member", (0.0, y, z + 0.0005),
                       (HALF[0], HALF[1], 0.0005), mass_kg=0.006,
                       material="vu-dial-card", part_role="vu-meter",
                       attributes={"meter": {"column": "needle_left", "zero": float(crt_amplifier.VU_ZERO),
                                              "sweep_deg": SWEEP_DEG, "label": "VU"}})
    pivot = MachinePart(f"{identity}.pivot", "structural-member", (0.0, y - 0.009, z + 0.0012),
                        (0.00065, 0.00065, 0.0004), mass_kg=0.0001,
                        material="blackened_steel", part_role="needle-pivot")
    angle = math.radians(-SWEEP_DEG / 2 + SWEEP_DEG * deflection / float(crt_amplifier.VU_PIN))
    length = 0.020
    tip = MachinePart(f"{identity}.needle_tip", "structural-member",
                      (length * math.sin(angle), y - 0.009 + length * math.cos(angle), z + 0.0012),
                      (0.00025, 0.00025, 0.00025), mass_kg=0.00002,
                      material="copper", part_role="needle-tip")
    lamp_a = MachinePart(f"{identity}.lamp_a", "structural-member", (-0.004, y + 0.010, z + 0.001),
                         (0.0004, 0.0004, 0.0004), mass_kg=0.00002,
                         material="copper", part_role="lamp-terminal")
    lamp_b = MachinePart(f"{identity}.lamp_b", "structural-member", (0.004, y + 0.010, z + 0.001),
                         (0.0004, 0.0004, 0.0004), mass_kg=0.00002,
                         material="copper", part_role="lamp-terminal")
    glass = MachinePart(f"{identity}.glass", "structural-member", (0.0, y, z + 0.0025),
                        (HALF[0], HALF[1], 0.0005), mass_kg=0.004,
                        material="crt-glass", part_role="meter-glass")
    board = lab.law_board(identity, front, depth,
                          {"module": "vu_meter_law", "stages": ["movement", "lamp"], "rows": "sample"})
    input_jack = lab.bnc_jack(identity, "input", 0.0, y, -depth, (0, 0, -1),
                              label="SIGNAL IN", carries="audio_1_left", flow="in")
    lamp_jack = lab.bnc_jack(identity, "lamp_supply", 0.012, y, -depth, (0, 0, -1),
                             label="LAMP 6.3V", carries="lamp_voltage_v", flow="in")
    m.parts = [case, *hull, face, pivot, tip, lamp_a, lamp_b, glass, board, input_jack, lamp_jack]
    m.lines = [
        MachineLine(f"{identity}.needle", pivot.identity, tip.identity, "pinned-joint",
                    radius=0.00014, circuit_identity="movement", material="copper"),
        MachineLine(f"{identity}.filament", lamp_a.identity, lamp_b.identity, "bolted-flange",
                    radius=0.00012, circuit_identity="lamp", material="tungsten-filament",
                    attributes={"temperature_k": FILAMENT_K}),
        _contact(f"{identity}.dial_mount", case.identity, face.identity),
        _contact(f"{identity}.glass_mount", face.identity, glass.identity),
        _contact(f"{identity}.movement_mount", face.identity, pivot.identity),
        _contact(f"{identity}.board_mount", case.identity, board.identity),
    ]
    return m


VU_METER_PARTS = {"vu-meter": vu_meter}

