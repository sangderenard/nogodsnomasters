"""Expanded laboratory optical-bench machines with Machine Sim kinematic posing.

Each mechanism follows the exact conventions of ``light_table_parts.py``,
``studio_mounts.py`` and ``part_motion.py``:

  * Local frame: Y up, optical axis +Z, contact face at Y = 0 with a
    ``ground-anchor`` structural-mount port.
  * Every moving axis declares an explicit ``part_motion`` joint
    (``prismatic`` or ``revolute``, with ``parent`` chaining and
    ``drives``/``drives_deg_per_turn`` or ``drives_m_per_turn`` where a
    micrometer or worm screw actuates a stage) so posing follows real
    mechanical linkages without requiring full rigid-body simulation.
  * Every meshed body uses a material declared in ``studio_materials.BRIDGE``.
  * Optical surfaces, apertures and wave diffraction regions carry the exact
    ``optic``, ``apertures`` and ``context_spheres`` declarations consumed by
    Studio's T1-T5 ray transport and T4 wave route.
"""
from __future__ import annotations

import math
from typing import Iterable

import numpy as np

import connector_bin as cbin
from light_table_parts import (
    ALUMINIUM_KG_M3,
    AXIS,
    BENCH_MATERIAL,
    DOWN,
    INCH,
    KIT,
    STEEL_KG_M3,
    UP,
    _annulus_mass,
    _aperture,
    _box_mass,
    _contact,
    _context,
    _drum_mass,
    _machine,
    _port,
    kit,
    plano_convex,
)
from linkage import Linkage
from machines import Machine, MachinePart
from studio_mounts import _bar, _drum, _grip, _joined, _turn, _turned

BRASS_KG_M3 = 8500.0
GLASS_BK7_KG_M3 = 2510.0
GLASS_SF5_KG_M3 = 4070.0
NYLON_KG_M3 = 1150.0

#: Real laboratory optical-bench hardware dimensions (metres) with provenance.
LAB_KIT = {
    # Thorlabs MB-series honeycomb optical breadboard (metric M6 on 25 mm grid)
    "breadboard_thickness": (58.0e-3, "Thorlabs MB-series 58 mm honeycomb breadboard"),
    "breadboard_foot_h": (12.0e-3, "Thorlabs AV-series elastomer isolation foot height"),
    "breadboard_pitch_m6": (25.0e-3, "Metric optical breadboard M6 tap pitch (25 mm)"),
    # Thorlabs RLA-series 66 mm dovetail optical rail and RC-class carrier
    "rail_width": (66.0e-3, "Thorlabs RLA-series 66 mm dovetail optical rail"),
    "rail_height": (19.0e-3, "Thorlabs RLA-series 19 mm rail height"),
    "carrier_length": (50.0e-3, "Thorlabs RC1/RC2 class 50 mm rail carrier"),
    "carrier_deck_above_rail": (12.0e-3, "Carrier top deck thickness above rail"),
    # Foil double slits, and the film that holds one slit's wave back half a cycle
    "slit_width": (25.0e-6, "estimate: laser-cut slit in thin foil"),
    "slit_height": (0.24e-3, "estimate: short slit, so a wave window holds the whole pair"),
    "slit_spacing": (100.0e-6, "estimate: centre to centre"),
    "slit_pair_offset": (2.0e-3, "estimate: both pairs inside a 3.5 mm beam"),
    "slit_foil_t": (12.0e-6, "estimate: thin precision-slit foil"),
    "slit_film_wavelength": (488e-9, "the bench's cyan laser line"),
    # A chrome-on-glass ruling small enough for one wave window
    "ruled_film_t": (0.2e-6, "estimate: opaque chrome film"),
    "ruled_wave_grid": (1.0e-3 / 2400.0, "the wave window's sample spacing over a ruling"),
    "ruled_square": (0.08e-3, "authored: the ruled square one wave window holds"),
    # Closed-loop piezo flexure stage: the finest nudge on the table
    "piezo_travel": (20.0e-6, "authored: closed-loop flexure stage travel"),
    "piezo_volts": (150.0, "authored: full-travel drive of a 150 V stack"),
    "piezo_dac_bits": (16, "authored: 16-bit drive, 20 um / 65535 = 0.305 nm a step"),
    "bk7_n_488": (1.5224, "Schott N-BK7 data sheet, 486-488 nm"),
    # Thorlabs PT1/PT3 micrometer translation stage (25 mm travel, 0.5 mm/rev)
    "stage_footprint": (65.0e-3, "Thorlabs PT1/PT3 65 mm x 65 mm translation stage"),
    "stage_layer_h": (19.0e-3, "Single-axis micrometer stage stack height"),
    "stage_travel": (25.0e-3, "25 mm micrometer travel (+/-12.5 mm)"),
    "micrometer_lead": (0.5e-3, "Metric micrometer barrel pitch (0.5 mm/rev)"),
    # Thorlabs RP01/PR01 rotary stage
    "rotary_od": (68.0e-3, "Thorlabs PR01-class rotary stage diameter"),
    "rotary_h": (22.0e-3, "Thorlabs PR01-class rotary stage height"),
    # Thorlabs KM100 kinematic mirror mount (Ø1" optic, 100 TPI = 0.254 mm/rev)
    "km100_side": (38.1e-3, "Thorlabs KM100 1.5 in square kinematic mount"),
    "km100_plate_t": (8.0e-3, "KM100 back/front kinematic plate thickness"),
    "km100_gap": (6.0e-3, "KM100 plate separation on ball pivot"),
    "km100_adjuster_pitch": (0.254e-3, "100 TPI fine-pitch kinematic adjuster screw"),
    # 25.4 mm non-polarizing beamsplitter cube
    "cube_side": (25.4e-3, "Thorlabs BS013-class 25.4 mm N-BK7 beamsplitter cube"),
    # Thorlabs ID25 variable leaf iris diaphragm
    "iris_od": (37.0e-3, "Thorlabs ID25 outer housing diameter"),
    "iris_thickness": (6.5e-3, "Thorlabs ID25 housing thickness"),
    "iris_min_d": (1.5e-3, "ID25 minimum clear aperture"),
    "iris_max_d": (25.0e-3, "ID25 maximum clear aperture"),
    # Thorlabs BT610-class finned conical beam trap
    "beam_dump_od": (40.0e-3, "Conical beam trap outer body diameter"),
    "beam_dump_len": (65.0e-3, "Conical beam trap absorption cavity length"),
    "beam_dump_aperture": (22.0e-3, "Beam trap entrance clear aperture"),
}


def lab_kit(key: str) -> float:
    return LAB_KIT[key][0]


def _slide(axis, low_m: float, high_m: float, action: str, *, value_m: float = 0.0, **more) -> dict:
    """A prismatic joint in ``part_motion.py``'s explicit joint format."""
    return {
        "type": "prismatic",
        "axis": [float(v) for v in axis],
        "limit_m": [float(low_m), float(high_m)],
        "value_m": float(value_m),
        "action": action,
        **more,
    }


# ---------------------------------------------------------------------
#  1. HONEYCOMB OPTICAL BREADBOARD (M6 25 mm GRID)
# ---------------------------------------------------------------------
def optical_breadboard(
    width_m: float = 1.20,
    depth_m: float = 0.75,
    thickness_m: float | None = None,
    pitch_m: float | None = None,
) -> Machine:
    """Damped optical breadboard on four elastomer vibration-isolation feet.

    Stands on Y = 0; top working deck is at ``foot_h + thickness_m`` with a
    ``breadboard-deck`` port and M6 grid metadata so bench hardware snaps cleanly
    to hole coordinates via :func:`breadboard_hole`.
    """
    w, d = float(width_m), float(depth_m)
    t = float(thickness_m) if thickness_m is not None else lab_kit("breadboard_thickness")
    pitch = float(pitch_m) if pitch_m is not None else lab_kit("breadboard_pitch_m6")
    foot_h = lab_kit("breadboard_foot_h")
    if not all(math.isfinite(v) and v > 0.0 for v in (w, d, t, pitch)):
        raise ValueError("breadboard dimensions and hole pitch must be positive")
    if w < 4.0 * pitch or d < 4.0 * pitch:
        raise ValueError("breadboard must span at least four hole pitches on each axis")

    deck_y = foot_h + t
    nx = int(math.floor((w - 2.0 * pitch) / pitch)) + 1
    nz = int(math.floor((d - 2.0 * pitch) / pitch)) + 1

    name = "optical-breadboard"
    m = _machine(
        name,
        f"Optical breadboard ({w * 1e3:.0f} x {d * 1e3:.0f} mm, M6 {pitch * 1e3:.0f} mm)",
        "Honeycomb damped optical breadboard with M6 tapped grid and four elastomer isolation feet.",
    )
    # Four elastomer feet touch Y = 0 cleanly.
    foot_r = 0.024
    fx, fz = 0.5 * w - 0.06, 0.5 * d - 0.06
    for idx, (sx, sz) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        foot = _drum(
            f"{name}.foot_{idx}",
            (sx * fx, 0.0, sz * fz),
            UP,
            foot_h,
            foot_r,
            "elastomer",
            density=1200.0,
            role="isolation-foot",
        )
        if idx == 0:
            _port(foot, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, foot_r, role="ground-anchor")
        m.parts.append(foot)

    # Bottom skin, damped core, and matte-anodized ferromagnetic top plate.
    skin = 0.005
    bottom = _bar(f"{name}.bottom_skin", (-0.5 * w, foot_h, -0.5 * d), (0.5 * w, foot_h + skin, 0.5 * d),
                  "stainless-plate", density=STEEL_KG_M3)
    core = _bar(f"{name}.core", (-0.5 * w + 0.004, foot_h + skin, -0.5 * d + 0.004),
                (0.5 * w - 0.004, deck_y - skin, 0.5 * d - 0.004),
                "black_anodize", density=420.0, role="honeycomb-core")
    top = _bar(
        f"{name}.top_plate",
        (-0.5 * w, deck_y - skin, -0.5 * d),
        (0.5 * w, deck_y, 0.5 * d),
        BENCH_MATERIAL,
        density=STEEL_KG_M3,
        role="optical-deck",
        breadboard={
            "width_m": w,
            "depth_m": d,
            "deck_y_m": deck_y,
            "pitch_m": pitch,
            "thread": "M6",
            "cols": nx,
            "rows": nz,
        },
    )
    _port(top, "deck", "structural-mount", (0.0, deck_y, 0.0), UP, min(0.5 * w, 0.5 * d), role="breadboard-deck")
    # Perimeter edge rails in anodized aluminium.
    rail_t = 0.004
    for side, x0, x1, z0, z1 in (
        ("west", -0.5 * w, -0.5 * w + rail_t, -0.5 * d, 0.5 * d),
        ("east", 0.5 * w - rail_t, 0.5 * w, -0.5 * d, 0.5 * d),
        ("north", -0.5 * w + rail_t, 0.5 * w - rail_t, -0.5 * d, -0.5 * d + rail_t),
        ("south", -0.5 * w + rail_t, 0.5 * w - rail_t, 0.5 * d - rail_t, 0.5 * d),
    ):
        m.parts.append(_bar(f"{name}.trim_{side}", (x0, foot_h + skin, z0), (x1, deck_y - skin, z1),
                            "aluminium", density=ALUMINIUM_KG_M3))

    m.parts.extend([bottom, core, top])
    return _joined(m, first=top.identity)


def breadboard_hole(board: Machine, ix: int, iz: int) -> tuple[float, float, float]:
    """Return the local (x, deck_y, z) coordinate of M6 hole index (ix, iz) from board centre."""
    top = next(p for p in board.parts if "breadboard" in p.attributes)
    meta = top.attributes["breadboard"]
    pitch = float(meta["pitch_m"])
    x = ix * pitch
    z = iz * pitch
    if abs(x) > 0.5 * meta["width_m"] - pitch or abs(z) > 0.5 * meta["depth_m"] - pitch:
        raise ValueError(f"breadboard hole ({ix}, {iz}) lies outside the tapped area")
    # an untapped opening in the deck (a sand well): no hole within a pitch of its edge
    for x0, z0, x1, z1 in meta.get("wells", ()):
        if x0 - pitch < x < x1 + pitch and z0 - pitch < z < z1 + pitch:
            raise ValueError(f"breadboard hole ({ix}, {iz}) lies in the deck's untapped well")
    return (x, float(meta["deck_y_m"]), z)


# ---------------------------------------------------------------------
#  2. DOVETAIL OPTICAL RAIL & SLIDING CARRIER (PRISMATIC LINKAGE)
# ---------------------------------------------------------------------
def optical_rail(length_m: float = 0.60) -> Machine:
    """A 66 mm dovetail optical rail (Thorlabs RLA-class) bolted along +Z."""
    length = float(length_m)
    if not (math.isfinite(length) and 0.10 <= length <= 2.0):
        raise ValueError("optical rail length must be between 0.10 and 2.0 m")
    w = lab_kit("rail_width")
    h = lab_kit("rail_height")
    name = "optical-rail"
    m = _machine(name, f"Dovetail optical rail ({length * 1e3:.0f} mm)",
                 "66 mm anodized dovetail rail for coaxial lens and mount carriers.")
    base_h = 0.007
    base = _bar(f"{name}.base", (-0.5 * w, 0.0, -0.5 * length), (0.5 * w, base_h, 0.5 * length),
                BENCH_MATERIAL, role="structure",
                rail={"length_m": length, "width_m": w, "height_m": h, "axis": list(AXIS)})
    _port(base, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, 0.5 * w, role="ground-anchor")
    # Raised dovetail crown + graduated scale strip along one edge.
    crown = _bar(f"{name}.dovetail_crown", (-0.36 * w, base_h, -0.5 * length),
                 (0.36 * w, h, 0.5 * length), BENCH_MATERIAL, role="rail-guide")
    _port(crown, "rail_seat", "structural-mount", (0.0, h, 0.0), UP, 0.36 * w,
          joint="single-axis-slider", joint_axis=AXIS, role="rail-seat")
    scale = _bar(f"{name}.scale_strip", (0.36 * w, base_h, -0.48 * length),
                 (0.47 * w, base_h + 0.001, 0.48 * length), "aluminium", role="graduated-scale")
    m.parts = [base, crown, scale]
    return _joined(m, first=base.identity)


def rail_carrier(rail_length_m: float = 0.60, position_m: float = 0.0) -> Machine:
    """Sliding dovetail carrier with prismatic rail travel and locking thumbscrew."""
    length = lab_kit("carrier_length")
    w = lab_kit("rail_width") + 0.012
    deck_t = lab_kit("carrier_deck_above_rail")
    half_travel = max(0.02, 0.5 * float(rail_length_m) - 0.5 * length)
    pos = float(position_m)
    if not -half_travel <= pos <= half_travel:
        raise ValueError("carrier initial position lies outside the rail travel")

    name = "rail-carrier"
    m = _machine(name, "Optical rail carrier",
                 "Sliding dovetail carriage with prismatic rail joint and thumbscrew lock.")
    # Static reference shoe at Y=0 so the carrier stands on the rail deck or table.
    shoe_h = 0.004
    shoe = _bar(f"{name}.shoe", (-0.5 * w, 0.0, -0.5 * length), (0.5 * w, shoe_h, 0.5 * length),
                BENCH_MATERIAL, role="rail-shoe")
    _port(shoe, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, 0.5 * length, role="ground-anchor")

    carriage = f"{name}.carriage"
    body = _bar(carriage, (-0.5 * w, shoe_h, -0.5 * length), (0.5 * w, shoe_h + deck_t, 0.5 * length),
                BENCH_MATERIAL, role="rail-carriage")
    body.attributes["joint"] = _slide(AXIS, -half_travel, half_travel, "slide", value_m=pos)
    _port(body, "deck", "structural-mount", (0.0, shoe_h + deck_t, 0.0), UP, 0.5 * length, role="deck")

    # Side clamp thumbscrew rides with the carriage via parent chain.
    screw_y = shoe_h + 0.5 * deck_t
    shaft = _drum(f"{carriage}.lock_shaft", (0.5 * w, screw_y, 0.0), (1.0, 0.0, 0.0),
                  0.012, 0.003, "steel-plate", density=STEEL_KG_M3)
    knob = _grip(f"{carriage}.lock_knob", (0.5 * w + 0.010, screw_y, 0.0), (1.0, 0.0, 0.0),
                 0.008, 0.014, role="clamp-knob")
    knob.attributes["joint"] = _turn((1.0, 0.0, 0.0), -180.0, 180.0, "clamp", parent=carriage)

    m.parts = [shoe, body, shaft, knob]
    return _joined(m, first=shoe.identity)


# ---------------------------------------------------------------------
#  3. THREE-AXIS MICROMETER TRANSLATION STAGE (NESTED RIGID-BODY CHAIN)
# ---------------------------------------------------------------------
def xyz_translation_stage(
    travel_m: float | None = None,
    x_m: float = 0.0,
    y_m: float = 0.0,
    z_m: float = 0.0,
) -> Machine:
    """Nested XYZ precision micrometer stage (Thorlabs PT3-class).

    Uses ``part_motion.py``'s exact parent/child chaining:
      base -> x_stage (prismatic X) -> z_stage (prismatic Z) -> y_stage (prismatic Y)
    with a knurled metric micrometer barrel (0.5 mm/rev) driving each axis.
    """
    travel = float(travel_m) if travel_m is not None else lab_kit("stage_travel")
    half_t = 0.5 * travel
    for axis_name, val in (("x", x_m), ("y", y_m), ("z", z_m)):
        if not (math.isfinite(val) and -half_t <= val <= half_t):
            raise ValueError(f"stage {axis_name}={val} outside [-{half_t}, {half_t}] m")

    side = lab_kit("stage_footprint")
    layer_h = lab_kit("stage_layer_h")
    lead = lab_kit("micrometer_lead")
    max_deg = (half_t / lead) * 360.0

    name = "xyz-translation-stage"
    m = _machine(name, "XYZ micrometer translation stage",
                 "Three-axis nested dovetail translation stage driven by 0.5 mm/rev micrometers.")

    base_h = 0.008
    base = _bar(f"{name}.base", (-0.5 * side, 0.0, -0.5 * side), (0.5 * side, base_h, 0.5 * side),
                BENCH_MATERIAL, role="structure")
    _port(base, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, 0.5 * side, role="ground-anchor")

    x_id = f"{name}.x_stage"
    z_id = f"{name}.x_stage.z_stage"
    y_id = f"{name}.x_stage.z_stage.y_stage"

    y0 = base_h
    x_plate = _bar(x_id, (-0.5 * side, y0, -0.5 * side), (0.5 * side, y0 + layer_h, 0.5 * side),
                   BENCH_MATERIAL, role="translation-stage-x")
    x_plate.attributes["joint"] = _slide((1.0, 0.0, 0.0), -half_t, half_t, "translate_x", value_m=x_m)
    x_mic = _drum(f"{name}.mic_x", (0.5 * side, y0 + 0.5 * layer_h, 0.0), (1.0, 0.0, 0.0),
                  0.042, 0.007, "nickel-plate", density=STEEL_KG_M3, role="micrometer-drum")
    x_mic.attributes["joint"] = _turn((1.0, 0.0, 0.0), -max_deg, max_deg, "turn_x",
                                      drives=x_id, drives_m_per_turn=lead)

    y1 = y0 + layer_h
    z_plate = _bar(z_id, (-0.48 * side, y1, -0.48 * side), (0.48 * side, y1 + layer_h, 0.48 * side),
                   BENCH_MATERIAL, role="translation-stage-z")
    z_plate.attributes["joint"] = _slide((0.0, 0.0, 1.0), -half_t, half_t, "translate_z",
                                         value_m=z_m, parent=x_id)
    z_mic = _drum(f"{x_id}.mic_z", (0.0, y1 + 0.5 * layer_h, -0.48 * side), (0.0, 0.0, -1.0),
                  0.042, 0.007, "nickel-plate", density=STEEL_KG_M3, role="micrometer-drum")
    z_mic.attributes["joint"] = _turn((0.0, 0.0, -1.0), -max_deg, max_deg, "turn_z",
                                      parent=x_id, drives=z_id, drives_m_per_turn=lead)

    y2 = y1 + layer_h
    y_plate = _bar(y_id, (-0.46 * side, y2, -0.46 * side), (0.46 * side, y2 + layer_h, 0.46 * side),
                   BENCH_MATERIAL, role="translation-stage-y")
    y_plate.attributes["joint"] = _slide(UP, -half_t, half_t, "translate_y",
                                         value_m=y_m, parent=z_id)
    y_mic = _drum(f"{z_id}.mic_y", (-0.46 * side, y2 + 0.5 * layer_h, 0.0), (-1.0, 0.0, 0.0),
                  0.042, 0.007, "nickel-plate", density=STEEL_KG_M3, role="micrometer-drum")
    y_mic.attributes["joint"] = _turn((-1.0, 0.0, 0.0), -max_deg, max_deg, "turn_y",
                                      parent=z_id, drives=y_id, drives_m_per_turn=lead)
    _port(y_plate, "deck", "structural-mount", (0.0, y2 + layer_h, 0.0), UP, 0.46 * side, role="deck")

    m.parts = [base, x_plate, x_mic, z_plate, z_mic, y_plate, y_mic]
    return _joined(m, first=base.identity)


def piezo_stage(value_m: float = 0.0) -> Machine:
    """A closed-loop piezo flexure stage: 20 um of travel along +X in the steps of its 16-bit drive.

    It is ideal: the deck stands at the commanded fraction of its travel. ``hysteresis`` and ``creep`` are declared
    empty, for the day they are measured. A nudge is a drive code, never a written position."""
    travel, side = lab_kit("piezo_travel"), lab_kit("stage_footprint")
    if not (math.isfinite(value_m) and 0.0 <= value_m <= travel):
        raise ValueError(f"piezo position {value_m} outside [0, {travel}] m")
    name = "piezo-stage"
    m = _machine(name, "Piezo flexure stage", "20 um closed-loop flexure stage, 0 to 150 V, 0.3 nm drive steps.")
    base = _bar(f"{name}.base", (-0.5 * side, 0.0, -0.5 * side), (0.5 * side, 0.008, 0.5 * side), BENCH_MATERIAL,
                role="structure")
    _port(base, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, 0.5 * side, role="ground-anchor")
    deck = _bar(f"{name}.deck", (-0.46 * side, 0.008, -0.46 * side), (0.46 * side, 0.020, 0.46 * side),
                BENCH_MATERIAL, role="piezo-deck")
    deck.attributes["joint"] = _slide((1.0, 0.0, 0.0), 0.0, travel, "piezo", value_m=value_m)
    deck.attributes["piezo_drive"] = {"volts": lab_kit("piezo_volts"), "dac_bits": lab_kit("piezo_dac_bits"),
                                      "travel_m": travel, "hysteresis": None, "creep": None}
    _port(deck, "deck", "structural-mount", (0.0, 0.020, 0.0), UP, 0.46 * side, role="deck")
    m.parts = [base, deck]
    return _joined(m, first=base.identity)


# ---------------------------------------------------------------------
#  4. PRECISION ROTATION STAGE (WORM-DRIVEN 360 DEG VERNIER TABLE)
# ---------------------------------------------------------------------
def rotation_stage(angle_deg: float = 0.0) -> Machine:
    """Precision rotary stage (Thorlabs PR01-class) with 100:1 worm fine drive."""
    angle = float(angle_deg)
    if not (math.isfinite(angle) and -180.0 <= angle <= 180.0):
        raise ValueError("rotation stage angle must be in [-180, 180] deg")
    r = 0.5 * lab_kit("rotary_od")
    h = lab_kit("rotary_h")
    base_h = 0.010
    deg_per_turn = 3.6  # 100-tooth worm wheel

    name = "rotation-stage"
    m = _machine(name, "Precision rotation stage",
                 "360 deg vernier optical rotary stage with 100:1 worm micrometer drive.")
    base = _drum(f"{name}.base", (0.0, 0.0, 0.0), UP, base_h, r, BENCH_MATERIAL,
                 segments=60, role="structure")
    _port(base, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, r, role="ground-anchor")

    table_id = f"{name}.table"
    table = _drum(table_id, (0.0, base_h, 0.0), UP, h - base_h, 0.92 * r, BENCH_MATERIAL,
                  segments=60, role="rotary-table")
    table.attributes["joint"] = _turn(UP, -180.0, 180.0, "rotate", value_deg=angle)
    _port(table, "deck", "structural-mount", (0.0, h, 0.0), UP, 0.90 * r, role="deck")

    vernier = _drum(f"{table_id}.vernier_ring", (0.0, base_h + 0.001, 0.0), UP, 0.004, 0.96 * r,
                    "aluminium", segments=60, role="vernier-scale")
    worm_shaft = _drum(f"{name}.worm_shaft", (r + 0.004, 0.5 * h, -0.025), AXIS, 0.050, 0.004,
                       "brass", density=BRASS_KG_M3, role="worm")
    knob = _grip(f"{name}.fine_knob", (r + 0.004, 0.5 * h, 0.025), AXIS, 0.009, 0.018, role="gear-knob")
    knob.attributes["joint"] = _turn(AXIS, -180.0 / deg_per_turn * 360.0, 180.0 / deg_per_turn * 360.0,
                                     "fine_rotate", drives=table_id, drives_deg_per_turn=deg_per_turn)

    m.parts = [base, table, vernier, worm_shaft, knob]
    return _joined(m, first=base.identity)


# ---------------------------------------------------------------------
#  5. KINEMATIC MIRROR MOUNT (FLAT OR DICHROIC FRONT-SURFACE MIRROR)
# ---------------------------------------------------------------------
def kinematic_mirror_mount(
    optic_diameter_m: float = INCH,
    *,
    pitch_deg: float = 0.0,
    yaw_deg: float = 0.0,
    reflectance: float = 0.995,
    dichroic_cutoff_nm: float | None = None,
) -> Machine:
    """Thorlabs KM100-class kinematic tip/tilt mirror mount with 100-TPI brass screws.

    Nested pitch (X) -> yaw (Y) revolute joints pass through the mirror front
    surface centre so fine tip/tilt alignment does not walk the reflected beam.
    """
    d = float(optic_diameter_m)
    if not (math.isfinite(d) and 0.012 <= d <= 0.060):
        raise ValueError("mirror diameter must be between 12 and 60 mm")
    for label, deg in (("pitch_deg", pitch_deg), ("yaw_deg", yaw_deg)):
        if not (math.isfinite(deg) and -4.0 <= deg <= 4.0):
            raise ValueError(f"{label} must lie within +/-4.0 deg kinematic travel")

    side = max(lab_kit("km100_side"), d + 0.013)
    plate_t = lab_kit("km100_plate_t")
    gap = lab_kit("km100_gap")
    mirror_r = 0.5 * d
    mirror_t = 0.006
    cy = 0.5 * side + 0.004
    deg_per_turn = math.degrees(lab_kit("km100_adjuster_pitch") / (0.8 * side))

    name = "kinematic-mirror-mount"
    label_kind = f"dichroic {dichroic_cutoff_nm:.0f} nm" if dichroic_cutoff_nm else "flat mirror"
    m = _machine(name, f"Kinematic mirror mount (Ø{d * 1e3:.1f} mm {label_kind})",
                 "Two-plate 3-point kinematic mirror mount with nested pitch/yaw 100-TPI adjusters.")

    # Fixed L-bracket backplate standing on Y = 0.
    foot = _bar(f"{name}.foot", (-0.5 * side, 0.0, -0.5 * gap - plate_t), (0.5 * side, 0.006, 0.5 * gap),
                BENCH_MATERIAL, role="structure")
    _port(foot, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, 0.5 * side, role="ground-anchor")
    backplate = _bar(f"{name}.backplate", (-0.5 * side, 0.006, -0.5 * gap - plate_t),
                     (0.5 * side, 2.0 * cy - 0.004, -0.5 * gap), BENCH_MATERIAL, role="structure")

    # Nested kinematic pitch -> yaw stages pivoted on the optical centre.
    pitch_id = f"{name}.pitch_plate"
    yaw_id = f"{name}.pitch_plate.yaw_cell"
    pivot = np.array([0.0, cy, 0.5 * gap + 0.5 * plate_t])
    pitch_plate = _bar(pitch_id, (-0.5 * side, 0.006, 0.5 * gap),
                       (0.5 * side, 2.0 * cy - 0.004, 0.5 * gap + plate_t), BENCH_MATERIAL, role="kinematic-plate")
    pitch_plate.attributes["joint"] = _turn(
        (1.0, 0.0, 0.0), -4.0, 4.0, "pitch", value_deg=pitch_deg,
        origin_offset=(pivot - np.asarray(pitch_plate.position)).tolist(),
    )
    # The plate is bored for the cell it carries; a solid one would cover the optic, whose face is flush with it.
    half = np.asarray(pitch_plate.half_extent_m)
    turn = np.linspace(0.0, 2.0 * math.pi, 48, endpoint=False)
    bore = np.stack((np.cos(turn), np.sin(turn), np.zeros(48)), 1) * (mirror_r + 0.002)
    pitch_plate.attributes.update(
        shape="panel", panel_thickness_m=float(2.0 * half[2]),
        panel_corners_m=[[x * half[0], y * half[1], 0.0] for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
        panel_holes_m=[(bore + (0.0, cy - pitch_plate.position[1], 0.0)).tolist()],
    )

    # Mirror cell and front-surface optical mirror face (+Z).
    mirror_z = 0.5 * gap + plate_t
    cell = MachinePart(
        yaw_id, "structural-member", (0.0, cy, mirror_z - 0.5 * mirror_t),
        (mirror_r + 0.002, mirror_r + 0.002, 0.5 * mirror_t),
        mass_kg=_annulus_mass(mirror_r + 0.002, mirror_r, mirror_t, ALUMINIUM_KG_M3),
        material=BENCH_MATERIAL, part_role="mirror-cell",
        attributes={
            "shape": "annulus", "annulus_axis": list(AXIS),
            "outer_radius_m": mirror_r + 0.002, "inner_radius_m": mirror_r,
            "thickness_m": mirror_t, "optical_axis": list(AXIS),
            "joint": _turn(UP, -4.0, 4.0, "yaw", value_deg=yaw_deg, parent=pitch_id),
        },
    )
    optic_desc = {
        "form": "dichroic-mirror" if dichroic_cutoff_nm else "flat-mirror",
        "diameter_m": d,
        "thickness_m": mirror_t,
        "reflectance": float(reflectance),
        "face_center_m": [0.0, cy, mirror_z],
        "normal": list(AXIS),
        **({"cutoff_nm": float(dichroic_cutoff_nm)} if dichroic_cutoff_nm else {}),
    }
    mirror = MachinePart(
        f"{yaw_id}.mirror", "optic", (0.0, cy, mirror_z - 0.5 * mirror_t),
        (mirror_r, mirror_r, 0.5 * mirror_t),
        mass_kg=_drum_mass(mirror_r, mirror_t, GLASS_BK7_KG_M3),
        material="aluminum_mirror", part_role="optic",
        attributes={
            "shape": "drum", "drum_axis": list(AXIS),
            "drum_radius_m": mirror_r, "drum_length_m": mirror_t,
            "optic": optic_desc, "optical_axis": list(AXIS),
        },
    )
    _port(mirror, "beam_face", "optical-aperture", (0.0, cy, mirror_z), AXIS, mirror_r,
          mating=False, role="beam-front")
    _context(mirror, (0.0, cy, mirror_z), mirror_r, kind="geometric", role="mirror")

    # Two 100-TPI brass adjuster screws on the backplate driving pitch & yaw.
    adj_z = -0.5 * gap - plate_t - 0.016
    screw_pitch = _drum(f"{name}.adjuster_pitch", (0.36 * side, cy + 0.36 * side, adj_z), AXIS,
                        0.022, 0.0045, "brass", density=BRASS_KG_M3, role="kinematic-adjuster")
    screw_pitch.attributes["joint"] = _turn(AXIS, -4.0 / deg_per_turn * 360.0, 4.0 / deg_per_turn * 360.0,
                                            "adjust_pitch", drives=pitch_id, drives_deg_per_turn=deg_per_turn)
    screw_yaw = _drum(f"{name}.adjuster_yaw", (-0.36 * side, cy - 0.36 * side, adj_z), AXIS,
                      0.022, 0.0045, "brass", density=BRASS_KG_M3, role="kinematic-adjuster")
    screw_yaw.attributes["joint"] = _turn(AXIS, -4.0 / deg_per_turn * 360.0, 4.0 / deg_per_turn * 360.0,
                                          "adjust_yaw", drives=yaw_id, drives_deg_per_turn=deg_per_turn)

    m.parts = [foot, backplate, pitch_plate, cell, mirror, screw_pitch, screw_yaw]
    return _joined(m, first=foot.identity)


# ---------------------------------------------------------------------
#  6. 50:50 NON-POLARIZING CUBE BEAMSPLITTER ON CLAMPED PEDESTAL
# ---------------------------------------------------------------------
def beamsplitter_cube(
    side_m: float | None = None,
    split_ratio: float = 0.5,
    glass: str = "N-BK7",
) -> Machine:
    """25.4 mm N-BK7 50:50 cube beamsplitter clamped on an anodized platform."""
    s = float(side_m) if side_m is not None else lab_kit("cube_side")
    r = float(split_ratio)
    if not (math.isfinite(s) and 0.010 <= s <= 0.060):
        raise ValueError("beamsplitter cube side must be 10..60 mm")
    if not (math.isfinite(r) and 0.0 < r < 1.0):
        raise ValueError("beamsplitter split_ratio must lie strictly between 0 and 1")

    base_h = 0.008
    half_p = 0.5 * s + 0.006
    cy = base_h + 0.5 * s
    name = "beamsplitter-cube"
    m = _machine(name, f"Beamsplitter cube ({s * 1e3:.1f} mm {int(round(r * 100))}:{int(round((1 - r) * 100))})",
                 "Non-polarizing cube beamsplitter clamped on a square kinematic pedestal.")

    pedestal = _bar(f"{name}.pedestal", (-half_p, 0.0, -half_p), (half_p, base_h, half_p),
                    BENCH_MATERIAL, role="structure")
    _port(pedestal, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, half_p, role="ground-anchor")

    cube = MachinePart(
        f"{name}.cube", "optic", (0.0, cy, 0.0), (0.5 * s, 0.5 * s, 0.5 * s),
        mass_kg=(s ** 3) * GLASS_BK7_KG_M3, material=glass, part_role="optic",
        attributes={
            "drawn_by": "studio-optic",
            "optic": {
                "form": "beamsplitter-cube",
                "glass": glass,
                "side_m": s,
                "split_ratio": r,
                "diagonal_normal": [math.sqrt(0.5), 0.0, -math.sqrt(0.5)],
                "center_m": [0.0, cy, 0.0],
            },
            "optical_axis": list(AXIS),
        },
    )
    _context(cube, (0.0, cy, 0.0), 0.5 * math.sqrt(3.0) * s, kind="geometric", role="beamsplitter")
    for role, pos, direction in (
        ("beam-back", (0.0, cy, -0.5 * s), (0.0, 0.0, -1.0)),
        ("beam-front", (0.0, cy, 0.5 * s), (0.0, 0.0, 1.0)),
        ("beam-left", (-0.5 * s, cy, 0.0), (-1.0, 0.0, 0.0)),
        ("beam-right", (0.5 * s, cy, 0.0), (1.0, 0.0, 0.0)),
    ):
        _port(cube, role.replace("-", "_"), "optical-aperture", pos, direction, 0.45 * s,
              mating=False, role=role)

    # Top bridge clamp + two corner posts clear of all four optical faces.
    post_r = 0.0022
    bridge_y = base_h + s
    for idx, (sx, sz) in enumerate(((-1, -1), (1, 1))):
        m.parts.append(_drum(f"{name}.clamp_post_{idx}", (sx * (0.5 * s + 0.003), base_h, sz * (0.5 * s + 0.003)),
                             UP, s + 0.004, post_r, "steel-plate", density=STEEL_KG_M3))
    clamp = _bar(f"{name}.top_clamp", (-0.5 * s - 0.004, bridge_y, -0.003),
                 (0.5 * s + 0.004, bridge_y + 0.004, 0.003), BENCH_MATERIAL, role="clamp")

    m.parts = [pedestal, cube, *m.parts, clamp]
    return _joined(m, first=pedestal.identity)


# ---------------------------------------------------------------------
#  7. VARIABLE LEAF IRIS DIAPHRAGM (LINKAGE-POSED + T4 WAVE APERTURE)
# ---------------------------------------------------------------------
def iris_diaphragm(opening_fraction: float = 0.5, *, leaf_count: int = 8) -> Machine:
    """Lever-actuated blackened-steel leaf iris diaphragm (Thorlabs ID25-class).

    ``opening_fraction`` in ``[0, 1]`` maps smoothly through ``linkage.Linkage``
    to clear diameter ``[1.5 mm, 25 mm]`` and actuator lever sweep ``[0, 45 deg]``.
    Declares both the physical aperture and wave ``context_spheres`` so Studio's
    T4 wave route captures diffraction off the real iris blades.
    """
    frac = float(opening_fraction)
    if not (math.isfinite(frac) and 0.0 <= frac <= 1.0):
        raise ValueError("iris opening_fraction must be in [0, 1]")
    if leaf_count < 6 or leaf_count > 16:
        raise ValueError("iris leaf_count must be between 6 and 16")

    # Progressive cam curve: finer resolution near small pinholes for T4 diffraction.
    cam = Linkage(engagement_start_frac=0.0, engagement_end_frac=1.0, cam_exponent=1.35)
    min_r = 0.5 * lab_kit("iris_min_d")
    max_r = 0.5 * lab_kit("iris_max_d")
    clear_r = min_r + (max_r - min_r) * cam.driven_frac(frac)
    lever_deg = 45.0 * frac

    outer_r = 0.5 * lab_kit("iris_od")
    ring_r = outer_r + 0.001
    thick = lab_kit("iris_thickness")
    cy = ring_r
    name = "iris-diaphragm"
    m = _machine(name, f"Variable iris diaphragm (Ø{2e3 * clear_r:.1f} mm)",
                 "SM1 lever-actuated leaf iris with linkage-posed blades and T4 wave context.")

    housing = MachinePart(
        f"{name}.housing", "structural-member", (0.0, cy, 0.0), (outer_r, outer_r, 0.5 * thick),
        mass_kg=_annulus_mass(outer_r, max_r, thick, ALUMINIUM_KG_M3),
        material=BENCH_MATERIAL, part_role="structure",
        attributes={
            "shape": "annulus", "annulus_axis": list(AXIS),
            "outer_radius_m": outer_r, "inner_radius_m": max_r,
            "thickness_m": thick, "optical_axis": list(AXIS),
            "iris": {
                "opening_fraction": frac,
                "clear_diameter_m": 2.0 * clear_r,
                "min_diameter_m": 2.0 * min_r,
                "max_diameter_m": 2.0 * max_r,
                "cam_exponent": cam.cam_exponent,
                "leaf_count": leaf_count,
            },
        },
    )
    _port(housing, "outside", "structural-mount", (0.0, 0.0, 0.0), DOWN, outer_r, role="ground-anchor")

    # Rotating actuator ring and radial handle lever.
    ring_id = f"{name}.actuator_ring"
    ring = MachinePart(
        ring_id, "structural-member", (0.0, cy, 0.0), (outer_r + 0.001, outer_r + 0.001, 0.25 * thick),
        mass_kg=_annulus_mass(outer_r + 0.001, outer_r - 0.0015, 0.5 * thick, ALUMINIUM_KG_M3),
        material=BENCH_MATERIAL, part_role="control-ring",
        attributes={
            "shape": "annulus", "annulus_axis": list(AXIS),
            "outer_radius_m": outer_r + 0.001, "inner_radius_m": outer_r - 0.0015,
            "thickness_m": 0.5 * thick,
            "joint": _turn(AXIS, 0.0, 45.0, "iris", value_deg=lever_deg),
        },
    )
    angle_rad = math.radians(lever_deg)
    lever_dir = (math.cos(angle_rad), math.sin(angle_rad), 0.0)
    lever = _drum(
        f"{ring_id}.lever",
        (outer_r * lever_dir[0], cy + outer_r * lever_dir[1], 0.0),
        lever_dir, 0.016, 0.0022, "nickel-plate", density=STEEL_KG_M3, role="iris-lever",
    )

    # Physical blackened-steel leaf diaphragm annulus with exact T4 aperture & wave context.
    blade_t = 0.4e-3
    blades = MachinePart(
        f"{name}.blades", "structural-member", (0.0, cy, 0.0), (max_r, max_r, 0.5 * blade_t),
        mass_kg=_annulus_mass(max_r, clear_r, blade_t, STEEL_KG_M3),
        material="blackened_steel", part_role="aperture-blades",
        attributes={
            "shape": "annulus", "annulus_axis": list(AXIS),
            "outer_radius_m": max_r, "inner_radius_m": clear_r,
            "thickness_m": blade_t, "optical_axis": list(AXIS),
        },
    )
    for sign, end in ((-1.0, "back"), (1.0, "front")):
        _port(blades, f"aperture_{end}", "optical-aperture", (0.0, cy, sign * 0.5 * thick),
              (0.0, 0.0, sign), clear_r, mating=False, role=f"beam-{end}")
    # The opening is the leaves' polygon (vertex radius clear_r), not a circle:
    # T4 paints its blade edges (optical_transport_graph.iris_edge_wave_regions).
    blades.attributes.setdefault("apertures", []).append(
        {"pattern": "iris", "center_m": [0.0, float(cy), 0.0], "axis": [float(v) for v in AXIS],
         "radius_m": float(clear_r), "depth_m": float(blade_t),
         "blade_count": int(leaf_count), "rotation_rad": 0.0})
    _context(blades, (0.0, cy, 0.0), max(2.0 * clear_r, clear_r + 0.002), kind="wave", role="iris-edge")

    m.parts = [housing, ring, lever, blades]
    return _joined(m, first=housing.identity)


# ---------------------------------------------------------------------
#  8. DIFFRACTION GRATING / DOUBLE-SLIT SLIDE MOUNT (T4 WAVE TARGET)
# ---------------------------------------------------------------------
def diffraction_grating_mount(
    lines_per_mm: float = 600.0,
    *,
    clear_width_m: float = 0.025,
    clear_height_m: float = 0.025,
    mode: str = "grating",
    slit_pitch_m: float | None = None,
    slit_width_m: float | None = None,
    ruled_m: float | None = None,
) -> Machine:
    """Mounted transmission diffraction grating or double-slit slide for T4 wave study.

    ``ruled_m`` rules only a square of that side in a chrome film and leaves the rest of the film whole. T4 then
    marches the wave through the declared bars (``studio_wave_slides``), so the orders come from the ruling itself.
    The film faces the way the light leaves; its glass plate stands behind it and is not traced: square to the beam
    it turns no ray, and its two faces' few per cent of reflection is left out."""
    if mode not in ("grating", "double-slit"):
        raise ValueError("mode must be 'grating' or 'double-slit'")
    if lines_per_mm <= 0.0 or clear_width_m <= 0.0 or clear_height_m <= 0.0:
        raise ValueError("grating line density and clear dimensions must be positive")
    pitch = float(slit_pitch_m) if slit_pitch_m is not None else (1.0e-3 / float(lines_per_mm))
    slit_w = float(slit_width_m) if slit_width_m is not None else 0.5 * pitch
    if ruled_m is not None and (mode != "grating" or clear_width_m != clear_height_m or not 0. < ruled_m < clear_width_m):
        raise ValueError("a ruled square is cut in a square grating wider than itself")

    frame_w = clear_width_m + 0.018
    frame_h = clear_height_m + 0.018
    frame_t = 0.008
    base_h = 0.008
    cy = base_h + 0.5 * frame_h

    name = "diffraction-grating-mount"
    m = _machine(
        name,
        f"Diffraction {mode} ({lines_per_mm:.0f} lines/mm)" if mode == "grating" else "Double-slit mount",
        "Kinematic slide holder with transmission grating or double-slit optic and T4 wave context.",
    )
    base = _bar(f"{name}.base", (-0.5 * frame_w, 0.0, -0.012), (0.5 * frame_w, base_h, 0.012),
                BENCH_MATERIAL, role="structure")
    _port(base, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, 0.012, role="ground-anchor")

    # Four frame bars surrounding the clear optical window.
    bar_w = 0.009
    half_cw, half_ch = 0.5 * clear_width_m, 0.5 * clear_height_m
    for side, x0, x1, y0, y1 in (
        ("left", -0.5 * frame_w, -half_cw, base_h, base_h + frame_h),
        ("right", half_cw, 0.5 * frame_w, base_h, base_h + frame_h),
        ("bottom", -half_cw, half_cw, base_h, base_h + bar_w),
        ("top", -half_cw, half_cw, base_h + frame_h - bar_w, base_h + frame_h),
    ):
        m.parts.append(_bar(f"{name}.frame_{side}", (x0, y0, -0.5 * frame_t), (x1, y1, 0.5 * frame_t),
                            BENCH_MATERIAL))

    slide_t = 0.002
    optic = MachinePart(
        f"{name}.grating", "optic", (0.0, cy, 0.0), (half_cw, half_ch, 0.5 * slide_t),
        mass_kg=clear_width_m * clear_height_m * slide_t * GLASS_BK7_KG_M3,
        material="clear-glass", part_role="optic",
        attributes={
            "optic": {
                "form": mode,
                "glass": "N-BK7",
                "lines_per_mm": float(lines_per_mm),
                "pitch_m": pitch,
                "slit_width_m": slit_w,
                "clear_width_m": float(clear_width_m),
                "clear_height_m": float(clear_height_m),
                "center_m": [0.0, cy, 0.0],
                "axis": list(AXIS),
            },
            "optical_axis": list(AXIS),
        },
    )
    clear_r = 0.5 * min(clear_width_m, clear_height_m)
    for sign, end in ((-1.0, "back"), (1.0, "front")):
        _port(optic, f"aperture_{end}", "optical-aperture", (0.0, cy, sign * 0.5 * frame_t),
              (0.0, 0.0, sign), clear_r, mating=False, role=f"beam-{end}")
    if ruled_m is None:
        _aperture(optic, (0.0, cy, 0.0), AXIS, clear_r, slide_t)
        _context(optic, (0.0, cy, 0.0), math.hypot(half_cw, half_ch), kind="wave", role=mode)
    else:
        # The native wave window has 256 samples a side. The grid's 2400 a millimetre fall on every bar's edge at 100,
        # 300 and 600 lines a millimetre: 24, 8 and 4 samples a line.
        grid = lab_kit("ruled_wave_grid")
        window = 0.5 * 255.0 * grid
        if 0.5 * ruled_m > window - 16.0 * grid:
            raise ValueError("the ruled square does not fit one wave window")
        optic.attributes["drawn_by"] = "studio-optic"
        optic.attributes["optic"].update(
            form="ruled-grating", clear_m=float(clear_width_m), ruled_m=float(ruled_m), foil_material="chrome_mirror",
            foil_thickness_m=lab_kit("ruled_film_t"), wave_window_m=window, wave_grid_m=grid)
        _context(optic, (0.0, cy, 0.0), window, kind="wave", role="ruling")

    m.parts = [base, *m.parts, optic]
    return _joined(m, first=base.identity)


def phase_slit_slide() -> Machine:
    """Two double slits cut in one metal foil, the lower with a half-wave glass film over one of its slits.

    Each pair paints interference bands. The film delays one slit's wave by half a cycle at 488 nm, so the
    lower pair is bright exactly where the upper is dark: the bands show the phase. The metal and the film are
    declared as solids; T4 marches the wave through those same solids.
    """
    lam = lab_kit("slit_film_wavelength")
    slit_w, slit_h, spacing = lab_kit("slit_width"), lab_kit("slit_height"), lab_kit("slit_spacing")
    pair_y, foil_t = 0.5 * lab_kit("slit_pair_offset"), lab_kit("slit_foil_t")
    film_t = 0.5 * lam / (lab_kit("bk7_n_488") - 1.0)
    clear, bar_w, frame_t, base_h = 0.012, 0.009, 0.008, 0.008
    half, frame_w = 0.5 * clear, clear + 2.0 * 0.009
    cy = base_h + 0.5 * frame_w
    name = "phase-slit-slide"
    m = _machine(name, "Phase double-slit slide",
                 "Two foil double slits, one with a half-wave film over one slit, for reading a wave's phase.")
    base = _bar(f"{name}.base", (-0.5 * frame_w, 0.0, -0.012), (0.5 * frame_w, base_h, 0.012),
                BENCH_MATERIAL, role="structure")
    _port(base, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, 0.012, role="ground-anchor")
    frame = [_bar(f"{name}.frame_{side}", (x0, y0, -0.5 * frame_t), (x1, y1, 0.5 * frame_t), BENCH_MATERIAL)
             for side, x0, x1, y0, y1 in (
                 ("left", -0.5 * frame_w, -half, base_h, base_h + frame_w),
                 ("right", half, 0.5 * frame_w, base_h, base_h + frame_w),
                 ("bottom", -half, half, base_h, base_h + bar_w),
                 ("top", -half, half, base_h + frame_w - bar_w, base_h + frame_w))]
    pairs = [{"name": "plain", "offset_y_m": pair_y, "film_on": None},
             {"name": "half-wave", "offset_y_m": -pair_y, "film_on": "+x"}]
    # One pair's wave window: its slits and a margin of foil.
    window = 0.5 * slit_h + 0.02e-3
    optic = MachinePart(
        f"{name}.foil", "optic", (0.0, cy, 0.0), (half, half, 0.5 * foil_t),
        mass_kg=clear * clear * foil_t * STEEL_KG_M3, material="blackened_steel", part_role="optic",
        attributes={
            "drawn_by": "studio-optic", "optical_axis": list(AXIS),
            "optic": {
                "form": "phase-slit-slide", "center_m": [0.0, cy, 0.0], "axis": list(AXIS), "clear_m": clear,
                "slit_width_m": slit_w, "slit_height_m": slit_h, "slit_spacing_m": spacing,
                "foil_thickness_m": foil_t, "foil_material": "blackened_steel",
                "film_thickness_m": film_t, "film_glass": "N-BK7", "design_wavelength_m": lam,
                "pairs": pairs, "wave_window_m": window,
            },
        })
    for sign, end in ((-1.0, "back"), (1.0, "front")):
        _port(optic, f"aperture_{end}", "optical-aperture", (0.0, cy, sign * 0.5 * frame_t),
              (0.0, 0.0, sign), half, mating=False, role=f"beam-{end}")
    for pair in pairs:
        _context(optic, (0.0, cy + pair["offset_y_m"], 0.0), window, kind="wave", role=pair["name"])
    m.parts = [base, *frame, optic]
    return _joined(m, first=base.identity)


# ---------------------------------------------------------------------
#  9. CEMENTED ACHROMATIC DOUBLET BARREL (N-BK7 + SF5)
# ---------------------------------------------------------------------
def achromat_doublet(focal_length_m: float = 0.150, diameter_m: float = INCH) -> dict:
    """A cemented crown (N-BK7) + flint (SF5) achromatic doublet prescription."""
    f, d = float(focal_length_m), float(diameter_m)
    if not (math.isfinite(f) and f >= 0.03 and math.isfinite(d) and 0.01 <= d <= 0.06):
        raise ValueError("achromat focal length >= 30 mm and diameter 10..60 mm required")
    # Thin cemented achromat from the glasses' own n_d and V_d: the powers
    # split so the F and C focal shifts cancel, phi1 = phi V1/(V1 - V2),
    # phi2 = -phi V2/(V1 - V2), with an equiconvex crown (r2 = -r1). The exact
    # conics are then traced by T2; this only sets the prescription.
    n1, v1 = kit("nbk7_nd"), kit("nbk7_vd")
    n2, v2 = kit("sf5_nd"), kit("sf5_vd")
    phi1 = (1.0 / f) * v1 / (v1 - v2)
    phi2 = -(1.0 / f) * v2 / (v1 - v2)
    r1 = 2.0 * (n1 - 1.0) / phi1
    r2 = -r1
    r3 = 1.0 / (1.0 / r2 - phi2 / (n2 - 1.0))
    t_crown = 0.0055
    t_flint = 0.0028
    return {
        "form": "achromat-doublet",
        "crown_glass": "N-BK7",
        "flint_glass": "SF5",
        "focal_length_m": f,
        "diameter_m": d,
        "radii_m": [r1, r2, r3],
        "crown_thickness_m": t_crown,
        "flint_thickness_m": t_flint,
        "center_thickness_m": t_crown + t_flint,
    }


def achromat_lens_housing(
    focal_length_m: float = 0.150,
    tube: str = "SM1L10",
) -> Machine:
    """SM1 lens barrel seating a cemented N-BK7/SF5 achromatic doublet."""
    lengths = KIT["sm1l_length"][0]
    if tube not in lengths:
        raise ValueError(f"unknown SM1 tube {tube!r}")
    length = lengths[tube]
    outer = 0.5 * kit("sm1_tube_od")
    bore = 0.5 * kit("sm1_thread_major_d")
    optic_r = 0.5 * kit("sm1_optic_d")
    ring_t = kit("sm1rr_thickness")
    clear = 0.5 * kit("sm1rr_clear_d")
    rx = achromat_doublet(focal_length_m, diameter_m=2.0 * optic_r)
    tc = rx["center_thickness_m"]
    if tc + 2.0 * ring_t > length:
        raise ValueError(f"achromat thickness {tc * 1e3:.1f} mm does not fit {tube}")

    cy = outer
    name = "achromat-lens-housing"
    m = _machine(name, f"Achromat doublet barrel ({tube}, f={focal_length_m * 1e3:.0f} mm)",
                 "SM1 barrel holding a cemented N-BK7 + SF5 Fraunhofer achromat doublet.")
    cell = MachinePart(
        f"{name}.cell", "structural-member", (0.0, cy, 0.0), (outer, outer, 0.5 * length),
        mass_kg=_annulus_mass(outer, bore, length, ALUMINIUM_KG_M3),
        material=BENCH_MATERIAL, part_role="structure",
        attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                    "outer_radius_m": outer, "inner_radius_m": bore,
                    "thickness_m": length, "optical_axis": list(AXIS), "kit": tube},
    )
    _port(cell, "outside", "structural-mount", (0.0, 0.0, 0.0), DOWN, outer, role="ground-anchor")
    m.parts = [cell]
    for sign, end in ((-1.0, "back"), (1.0, "front")):
        z = sign * (0.5 * tc + 0.5 * ring_t)
        ring = MachinePart(
            f"{name}.ring_{end}", "structural-member", (0.0, cy, z), (bore, bore, 0.5 * ring_t),
            mass_kg=_annulus_mass(bore, clear, ring_t, ALUMINIUM_KG_M3),
            material=BENCH_MATERIAL, part_role="structure",
            attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                        "outer_radius_m": bore, "inner_radius_m": clear, "thickness_m": ring_t},
        )
        _port(ring, f"aperture_{end}", "optical-aperture", (0.0, cy, sign * 0.5 * length),
              (0.0, 0.0, sign), clear, mating=False, role=f"beam-{end}")
        _aperture(ring, (0.0, cy, z), AXIS, clear, ring_t)
        _context(ring, (0.0, cy, z), math.hypot(clear, 0.5 * ring_t), kind="wave", role=f"ring-rim-{end}")
        m.parts.append(ring)

    doublet = MachinePart(
        f"{name}.doublet", "optic", (0.0, cy, 0.0), (optic_r, optic_r, 0.5 * tc),
        mass_kg=math.pi * optic_r * optic_r * (
            rx["crown_thickness_m"] * GLASS_BK7_KG_M3 + rx["flint_thickness_m"] * GLASS_SF5_KG_M3
        ),
        material="N-BK7", part_role="optic",
        attributes={
            "drawn_by": "studio-optic",
            "optic": {**rx, "center_m": [0.0, cy, 0.0], "axis": list(AXIS)},
            "optical_axis": list(AXIS),
        },
    )
    _context(doublet, (0.0, cy, 0.0), math.hypot(optic_r, 0.5 * tc), kind="geometric", role="achromat")
    m.parts.append(doublet)
    return _joined(m, first=cell.identity)


# ---------------------------------------------------------------------
#  10. FINNED CONICAL BEAM DUMP / LIGHT TRAP
# ---------------------------------------------------------------------
def beam_dump() -> Machine:
    """Black-anodized finned conical beam trap (Thorlabs BT610-class)."""
    outer_r = 0.5 * lab_kit("beam_dump_od")
    fin_r = outer_r + 0.005
    length = lab_kit("beam_dump_len")
    ap_r = 0.5 * lab_kit("beam_dump_aperture")
    cy = fin_r

    name = "beam-dump"
    m = _machine(name, "Conical beam dump",
                 "Finned black-anodized absorbing cone trap for terminating stray laser beams.")
    body = MachinePart(
        f"{name}.cavity", "structural-member", (0.0, cy, 0.0), (outer_r, outer_r, 0.5 * length),
        mass_kg=_annulus_mass(outer_r, ap_r, length, ALUMINIUM_KG_M3),
        material=BENCH_MATERIAL, part_role="beam-trap",
        attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                    "outer_radius_m": outer_r, "inner_radius_m": ap_r,
                    "thickness_m": length, "optical_axis": list(AXIS)},
    )
    _port(body, "outside", "structural-mount", (0.0, 0.0, 0.0), DOWN, outer_r, role="ground-anchor")
    _port(body, "entrance", "optical-aperture", (0.0, cy, -0.5 * length), (0.0, 0.0, -1.0),
          ap_r, mating=False, role="beam-in")
    # Absorbing rear plug + cooling fins.
    plug = _drum(f"{name}.cone_plug", (0.0, cy, 0.5 * length - 0.010), AXIS, 0.010, outer_r,
                 "blackened_steel", density=STEEL_KG_M3, role="absorber")
    m.parts = [body, plug]
    for i in range(4):
        z = -0.30 * length + i * 0.18 * length
        fin = MachinePart(
            f"{name}.fin_{i}", "structural-member", (0.0, cy, z), (outer_r + 0.005, outer_r + 0.005, 0.0015),
            mass_kg=_annulus_mass(outer_r + 0.005, outer_r, 0.003, ALUMINIUM_KG_M3),
            material=BENCH_MATERIAL, part_role="cooling-fin",
            attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                        "outer_radius_m": outer_r + 0.005, "inner_radius_m": outer_r, "thickness_m": 0.003},
        )
        m.parts.append(fin)
    return _joined(m, first=body.identity)


# ---------------------------------------------------------------------
#  11. BROADBAND COLLIMATED LAB LAMP (BROADBAND CONDENSER SOURCE)
# ---------------------------------------------------------------------
def collimated_lab_lamp(profile: str = "tungsten_3200k", gain: float = 1.0,
                        focal_length_m: float = 0.050, stop_diameter_m: float = 1.0e-3) -> Machine:
    """A tungsten-halogen bulb in a parabolic mirror, its light made parallel by two lenses and a stop.

    The coil stands at the mirror's focus. A coil is no point, so the mirror's
    beam still spreads by the coil's size over its distance to the glass (some
    six degrees). An aspheric lens gathers that beam onto a small stop, and a
    second one a focal length past the stop sends it out parallel: the beam's
    half angle is the stop's radius over the lens's focal length.
    """
    outer_r, bore_r = 0.022, 0.013
    ring_t, stop_t, cap_t = kit("sm1rr_thickness"), 0.2e-3, 0.006
    clear = 0.5 * kit("sm1rr_clear_d")
    lens = plano_convex(focal_length_m, aspheric=True)
    lens_r, tc, f = 0.5 * lens["diameter_m"], lens["center_thickness_m"], lens["focal_length_m"]
    stop_r = 0.5 * float(stop_diameter_m)
    # The mirror r^2 = 4 p z, bored at its vertex for the bulb's stem.
    p, rim_r, stem_r, wall = 0.0055, 0.0120, 0.0035, 0.8e-3
    if not 0.0 < stop_r < clear:
        raise ValueError("the stop must be smaller than the lens's clear aperture")
    depth, socket_len = rim_r ** 2 / (4.0 * p), 0.008
    length = 2.0 * (ring_t + tc + f) + ring_t + depth + socket_len + cap_t
    cy, half = outer_r, 0.5 * length
    # From the front face back: ring, collimating lens, stop, condensing lens, ring, mirror.
    flat_out = half - ring_t
    vertex_out = flat_out - tc
    z_stop = vertex_out - f
    vertex_in = z_stop - f
    flat_in = vertex_in - tc
    z_rim = flat_in - 2.0 * ring_t
    z_mirror = z_rim - depth
    z_focus = z_mirror + p

    name = "collimated-lab-lamp"
    m = _machine(name, f"Collimated lab lamp ({profile})",
                 "Halogen bulb at the focus of a parabolic mirror, condensed onto a stop and "
                 f"collimated to +/-{math.degrees(math.atan(stop_r / f)):.2f} degrees.")

    def tube(part, z, thickness, inner, outer=bore_r, role="structure"):
        return MachinePart(
            f"{name}.{part}", "structural-member", (0.0, cy, z), (outer, outer, 0.5 * thickness),
            mass_kg=_annulus_mass(outer, inner, thickness, ALUMINIUM_KG_M3),
            material=BENCH_MATERIAL, part_role=role,
            attributes={"shape": "annulus", "annulus_axis": list(AXIS), "outer_radius_m": outer,
                        "inner_radius_m": inner, "thickness_m": thickness, "optical_axis": list(AXIS)})

    barrel = tube("barrel", 0.0, length, bore_r, outer_r)
    _port(barrel, "outside", "structural-mount", (0.0, 0.0, 0.0), DOWN, outer_r, role="ground-anchor")
    back = _drum(f"{name}.back_cap", (0.0, cy, -half), AXIS, cap_t, bore_r,
                 BENCH_MATERIAL, role="structure")
    for sign, pole in ((-1.0, "negative"), (1.0, "positive")):
        _port(back, f"contact_{pole}", "electrical-contact",
              (sign * 0.008, cy, -half), (0.0, 0.0, -1.0), 0.0015, mating=False,
              role=f"drive-{pole}")
    socket = _drum(f"{name}.socket", (0.0, cy, z_mirror - socket_len), AXIS, socket_len, 0.0045,
                   BENCH_MATERIAL, role="lamp-socket")

    bowl = [[r * r / (4.0 * p), r] for r in np.linspace(stem_r, rim_r, 33)]
    mirror = cbin._lathe(f"{name}.mirror", (0.0, cy, z_mirror), AXIS,
                         bowl + [[z, r + wall] for z, r in reversed(bowl)], "aluminum_mirror",
                         role="reflector", segments=192, reflector={"form": "paraboloid", "focal_length_m": p})
    coil_r, coil_len = 0.5e-3, 2.0e-3
    filament = _drum(
        f"{name}.filament", (0.0, cy, z_focus - 0.5 * coil_len), AXIS, coil_len, coil_r, "tungsten-filament", role="emitter",
        emitter={
            "profile": profile,
            "gain": float(gain),
            "direction": list(AXIS),
            "faces": "all",
            "coherent": False,
            "face_center_m": [0.0, cy, z_focus],
            "beam_diameter_m": 2.0 * coil_r,
            "electrical": "drive",
        },
    )
    envelope = cbin._lathe(f"{name}.envelope", (0.0, cy, z_mirror), AXIS,
                           [[0.0, 0.0], [0.0, 0.0030], [0.0025, 0.0035], [p + 0.0015, 0.0035],
                            [p + 0.0035, 0.0020], [p + 0.0040, 0.0]], "clear-quartz", role="lamp-envelope")

    def optic(part, flat, vertex, toward):
        z = 0.5 * (flat + vertex)
        glass = MachinePart(
            f"{name}.{part}", "optic", (0.0, cy, z), (lens_r, lens_r, 0.5 * tc),
            mass_kg=math.pi * lens_r ** 2 * tc * GLASS_BK7_KG_M3, material="N-BK7", part_role="optic",
            attributes={"drawn_by": "studio-optic", "optical_axis": list(AXIS),
                        "optic": {**lens, "vertex_m": [0.0, cy, vertex], "flat_m": [0.0, cy, flat],
                                  "axis": [0.0, 0.0, toward]}})
        _context(glass, (0.0, cy, z), math.hypot(lens_r, 0.5 * tc), kind="geometric", role="lens")
        return glass

    stop = tube("stop", z_stop, stop_t, stop_r, role="field-stop")
    front, rear = tube("ring_front", half - 0.5 * ring_t, ring_t, clear), tube(
        "ring_rear", flat_in - 0.5 * ring_t, ring_t, clear)
    for part, z, radius, thick in ((stop, z_stop, stop_r, stop_t), (front, half - 0.5 * ring_t, clear, ring_t)):
        _aperture(part, (0.0, cy, z), AXIS, radius, thick)
        _context(part, (0.0, cy, z), math.hypot(radius, 0.5 * thick), role=part.part_role)
    _port(front, "aperture_front", "optical-aperture", (0.0, cy, half), AXIS, clear,
          mating=False, role="beam-front")
    m.parts = [barrel, back, socket, mirror, filament, envelope, rear,
               optic("condenser", flat_in, vertex_in, 1.0), stop,
               optic("collimator", flat_out, vertex_out, -1.0), front]
    return _joined(m, first=barrel.identity)


# ---------------------------------------------------------------------
#  NON-SIMULATED KINEMATIC POSING HELPER OVER DECLARED PART_MOTION JOINTS
# ---------------------------------------------------------------------
def pose_bench_joint(graph: dict, joint_name: str, value: float) -> dict:
    """Pose a declared ``part_motion`` joint inside a composed bench document.

    Validates ``value`` against the joint's authored mechanical limits (metres
    for prismatic, degrees for revolute) and propagates the rigid transform to
    every child part in that joint's kinematic chain without simulating dynamics.
    """
    import part_motion

    art = part_motion.articulation(graph)
    joints = {j["name"]: j for j in art["joints"]}
    if joint_name not in joints:
        raise KeyError(f"joint {joint_name!r} not found; known: {sorted(joints)}")
    target = joints[joint_name]
    is_revolute = target["unit"] == "rad"
    val_internal = math.radians(float(value)) if is_revolute else float(value)
    lo, hi = target["limit"]["lower"], target["limit"]["upper"]
    if not (math.isfinite(val_internal) and lo - 1e-12 <= val_internal <= hi + 1e-12):
        raise ValueError(f"joint {joint_name!r} value {value} outside limits [{lo}, {hi}] ({target['unit']})")

    delta = val_internal - target["value"]
    if abs(delta) < 1e-15:
        return graph

    # Collect target parts and all descendant links in the articulation tree.
    descendants: set[str] = set(target["parts"])
    frontier = [target["child"]]
    while frontier:
        link = frontier.pop()
        for j in art["joints"]:
            if j["parent"] == link:
                descendants.update(j["parts"])
                frontier.append(j["child"])

    axis = np.asarray(target["axis"], dtype=np.float64)
    axis /= np.linalg.norm(axis)
    origin = np.asarray(target["origin"], dtype=np.float64)

    if is_revolute:
        c, s = math.cos(delta), math.sin(delta)
        kx, ky, kz = axis
        K = np.array([[0.0, -kz, ky], [kz, 0.0, -kx], [-ky, kx, 0.0]])
        R = np.eye(3) + s * K + (1.0 - c) * (K @ K)

    nodes_by_id = {n["identity"]: n for n in graph["nodes"]}
    for pid in descendants:
        node = nodes_by_id.get(pid)
        if node is None:
            continue
        p = np.asarray(node["reference_position"], dtype=np.float64)
        if is_revolute:
            node["reference_position"] = (origin + R @ (p - origin)).tolist()
            axes = np.asarray(node.get("box_axes", np.eye(3)), dtype=np.float64)
            node["box_axes"] = (axes @ R.T).tolist()
            for key in ("optical_axis", "drum_axis", "annulus_axis", "lathe_axis"):
                if key in node and isinstance(node[key], list) and len(node[key]) == 3:
                    node[key] = (R @ np.asarray(node[key], dtype=np.float64)).tolist()
        else:
            node["reference_position"] = (p + delta * axis).tolist()

    owner = nodes_by_id[joint_name]
    if "joint" in owner:
        if is_revolute:
            owner["joint"]["value_deg"] = float(value)
        else:
            owner["joint"]["value_m"] = float(value)
    return graph


def plate_beamsplitter():
    from plate_splitter import plate_beamsplitter as build
    return build()


def phase_grating():
    """A sinusoidal relief in the exit face of a 2 mm crown slide."""
    m = diffraction_grating_mount(lines_per_mm=125.)
    m.identity = "phase-grating"
    m.label = "Three-order phase grating"
    m.note = "N-BK7 relief on 8 micron centres, balanced at 532 nm for normal incidence."
    slide, = (p for p in m.parts if p.part_role=="optic")
    spec = slide.attributes["optic"]
    spec.pop("slit_width_m")
    spec.update(form="sinusoidal-phase-grating",relief_pv_m=467.0e-9,
                thickness_m=2*slide.half_extent_m[2],ruled_axis=[1.,0.,0.])
    _context(slide,slide.position,.00015,kind="wave",role="phase-ruling")
    return m


def beat_sample_grating():
    """Low-power sensing combiner with a bounded sampled relief."""
    m = phase_grating()
    m.identity = "beat-sample-grating"
    m.label = "Beat sampling grating"
    slide, = (p for p in m.parts if p.part_role=="optic")
    spec = slide.attributes["optic"]
    pitch = 650e-9 * math.hypot(.100,.300) / .100
    spec.update(pitch_m=pitch,lines_per_mm=.001/pitch,sample_radius_m=40e-6)
    spec["relief_pv_m"] = 560e-9
    return m


#: Expanded laboratory optical-bench part catalogue.
OPTICAL_BENCH_PARTS = {
    "optical-breadboard": optical_breadboard,
    "optical-rail": optical_rail,
    "rail-carrier": rail_carrier,
    "xyz-translation-stage": xyz_translation_stage,
    "rotation-stage": rotation_stage,
    "piezo-stage": piezo_stage,
    "kinematic-mirror-mount": kinematic_mirror_mount,
    "beamsplitter-cube": beamsplitter_cube,
    "plate-beamsplitter": plate_beamsplitter,
    "phase-grating": phase_grating,
    "beat-sample-grating": beat_sample_grating,
    "iris-diaphragm": iris_diaphragm,
    "diffraction-grating-mount": diffraction_grating_mount,
    "phase-slit-slide": phase_slit_slide,
    "achromat-lens-housing": achromat_lens_housing,
    "beam-dump": beam_dump,
    "collimated-lab-lamp": collimated_lab_lamp,
}

__all__ = [
    "LAB_KIT",
    "OPTICAL_BENCH_PARTS",
    "achromat_doublet",
    "achromat_lens_housing",
    "beam_dump",
    "beamsplitter_cube",
    "plate_beamsplitter",
    "phase_grating",
    "breadboard_hole",
    "collimated_lab_lamp",
    "diffraction_grating_mount",
    "phase_slit_slide",
    "iris_diaphragm",
    "kinematic_mirror_mount",
    "lab_kit",
    "optical_breadboard",
    "optical_rail",
    "pose_bench_joint",
    "rail_carrier",
    "rotation_stage",
    "xyz_translation_stage",
]
