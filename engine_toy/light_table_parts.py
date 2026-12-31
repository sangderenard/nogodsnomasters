"""Light-table hardware: the machine-sim parts an optics experiment is built from.

The Studio's product stage table is the light table. A light-table
experiment is a chain of real hardware standing on it: stands carrying
lights, blocks to raise things, gimbal mounts to aim them, and housings
that hold the optical parts. Each one here is an ordinary `Machine`, so
it builds the same graph document every machine builds and every system
downstream draws, shoots and weighs it without being told what it is:

  engine_mesh / vehicle_mesh   draw the nodes (a declared `shape`, or a
                               box from the body extent) and the edges
                               that are members (tubes)
  assembly_ports.PartPort      says what crosses each body boundary and
                               where: the contact face a part stands on,
                               the face something else stands on, the
                               seat an optic is clamped in, and the
                               apertures light passes through

FRAME. Y is up and the optical axis is +Z, the convention `stand.py`
authors in. Every part's origin is the centre of the face it stands on,
at Y = 0, so a part dropped on the table grid or on another part's deck
is placed by that one point.

SIZE. The two light stands are the Studio's own stands
(`marble_table_lights.js` TABLE_STAND, `marble_light_stands.js`
LIGHT_STAND_DIMENSIONS), whose dimensions are in Studio units. They are
converted at `unit_m`, the Studio's default unit of 304.8 mm
(`marble_fixture_sizes.js`), so a stand built here is the stand the
Studio already draws under a light. The block, gimbal and housing are
authored in metres at optical-bench size around a one-inch optic.

MATERIAL. Material names are the Studio's catalogue names: the stands are
`black_matte_paint` (the Studio's light-stand default) and the bench
hardware is `black_anodize` (the lens-barrel row).

WHAT THE STUDIO NEEDS FROM A PART. Three things, all on the graph:

  a hollow shell   every body is a closed surface: a tube is an annulus
                   (outer wall, bore, two ends), a cap is a capped drum,
                   a block is a closed box. Light that enters a bore
                   meets the bore's own wall.
  emissive geometry  a node that declares `emitter` (a named Studio
                   emitter profile, a gain, a direction and whether the
                   light is coherent) is the fixture's emitting face;
                   its triangles are the Studio fixture's triangles.
  context spheres  a node may declare `context_spheres`: where the
                   multiscale tracer hands a ray to a finer context.
                   Each is a centre and a radius in the part frame and a
                   kind; `scale_context_rows` turns them into the
                   Studio's ScaleContext rows [cx, cy, cz, r, dt_m,
                   n_re, n_im, type] once the part is placed.

DATA SHEETS. `KIT` lists every real dimension used and where it came
from. Figures marked "estimate" are not from a data sheet: the drawings
that carry them were not read, and each one is a parameter.
"""
from __future__ import annotations

import math

import numpy as np

from assembly_ports import PartPort
from armature import ElectricLinearActuator, ServoMotor
from machines import Machine, MachineLine, MachinePart

#: the Studio's default length unit, marble_fixture_sizes.js unitMm=304.8
STUDIO_UNIT_M = 0.3048
#: marble_table_lights.js TABLE_STAND, in Studio units
TABLE_STAND = {"half_width": 0.14, "half_length": 0.12,
               "base_half_height": 0.01, "base_offset": 0.27}
#: marble_table_lights.js stand-post box, in Studio units
TABLE_STAND_POST = {"half_side": 0.025, "half_height": 0.12, "below_fixture": 0.14}
#: marble_light_stands.js LIGHT_STAND_DIMENSIONS, in Studio units
LIGHT_STAND = {"radius": 0.035, "foot_radius": 0.025, "spread": 0.45}

INCH = 0.0254
#: Real kit dimensions, metres, with their source. "estimate" = not read
#: from a data sheet; the part takes it as a parameter.
KIT = {
    # thorlabs.com Ø1" lens tubes page: SM1 thread 1.035"-40, Ø1" optics,
    # SM1L lengths L (internal thread depth + 0.03")
    "sm1_thread_major_d": (1.035 * INCH, "thorlabs.com/1-inch-lens-tubes: SM1 1.035\"-40"),
    "sm1_optic_d": (1.0 * INCH, "thorlabs.com/1-inch-lens-tubes: accepts Ø1\" (25.4 mm) optics"),
    "sm1l_length": ({"SM1L03": 8.4e-3, "SM1L05": 13.5e-3, "SM1L10": 26.2e-3,
                     "SM1L15": 38.9e-3, "SM1L20": 51.6e-3, "SM1L30": 77.0e-3,
                     "SM1L40": 102.4e-3}, "thorlabs.com/1-inch-lens-tubes: table L"),
    "sm1_tube_od": (1.20 * INCH, "estimate: drawing 0371-E0W not read"),
    "sm1rr_thickness": (0.10 * INCH, "estimate"),
    "sm1rr_clear_d": (0.90 * INCH, "estimate"),
    # Thorlabs catalog p.79 / V21 p.90 (via search): BA1, PH2
    "ba1": ((1.0 * INCH, 3.0 * INCH, 0.375 * INCH), "thorlabs catalog p.79: BA1 1\" x 3\" x 3/8\""),
    "ph2_height": (2.0 * INCH, "thorlabs catalog V21 p.90: PH2 2\" (50.8 mm)"),
    "ph_body_od": (1.0 * INCH, "estimate"),
    "post_d": (0.5 * INCH, "Ø1/2\" post standard"),
    # GM100 gimbal mirror mount (thorlabs catalog p.218 via search)
    "gm100_optic_d": (1.0 * INCH, "thorlabs catalog p.218: GM100 mounts Ø1\" optics"),
    "gm100_max_optic_thickness": (16e-3, "thorlabs catalog p.218: max optic thickness 0.63\" (16 mm)"),
    # CPS532 collimated laser diode module
    "cps_housing_d": (11.0e-3, "thorlabs.com: CPS532 Ø11 mm housing"),
    "cps_housing_length": (72.8e-3, "gophotonics.com reseller listing: Ø11.0 x 72.8 mm"),
    "cps_beam_d": (3.5e-3, "gophotonics.com reseller listing: Ø3.5 mm beam"),
    "cps_wall": (1.0e-3, "estimate"),
    # optical breadboards: the table's rectangular grid
    "breadboard_pitch_imperial": (1.0 * INCH, "industry standard: 1/4\"-20 taps on 1\" centres"),
    "breadboard_pitch_metric": (25e-3, "industry standard: M6 taps on 25 mm centres"),
    "cps_power_w": (4.5e-3, "thorlabs.com: CPS532 4.5 mW"),
    "cps_supply_v": (5.0, "thorlabs catalog: CPS modules require a 5 VDC supply"),
    "cps_supply_current_a": (0.15, "estimate"),
    "cps_threshold_fraction": (0.6, "estimate: driver current below which the diode does not lase"),
    "nbk7_nd": (1.5168, "Schott N-BK7 n_d"),
    "nbk7_vd": (64.17, "Schott N-BK7 Abbe number V_d"),
    "sf5_nd": (1.67270, "Schott SF5 n_d"),
    "sf5_vd": (32.21, "Schott SF5 Abbe number V_d"),
    "lens_edge_thickness": (1.8e-3, "estimate"),
    "mirror_liner_thickness": (0.2e-3, "estimate"),
    "hookup_wire_awg": (20, "estimate: 20 AWG hook-up wire"),
    "bench_supply_half": ((0.06, 0.04, 0.08), "estimate: small bench supply case"),
    # a mounted precision pinhole: a foil with a central hole across a Ø1" disc mount
    "pinhole_mount_od": (1.0 * INCH, "estimate: Ø1\" mounted pinhole, drawing not read"),
    "pinhole_mount_thickness": (0.12 * INCH, "estimate"),
    "pinhole_mount_bore_d": (0.4 * INCH, "estimate: the bore the foil spans"),
    "pinhole_foil_thickness": (12.7e-6, "estimate"),
    # an equilateral dispersing prism (Thorlabs PS-class): side and height
    "prism_side": (25.0e-3, "estimate: 25 mm equilateral prism, drawing not read"),
    "prism_height": (25.0e-3, "estimate"),
    "sf5_density": (4070.0, "estimate: Schott SF5 density, kg/m^3"),
}


def kit(key):
    return KIT[key][0]


#: wave context longitudinal step, as the Studio wave route paints its regions
WAVE_STEP_M = 1e-6
#: ScaleContext type tags (ray_tracer.h RT_SCALE_GEOMETRIC / RT_SCALE_WAVE)
CONTEXT_TYPES = {"geometric": 0.0, "wave": 1.0}

STAND_MATERIAL = "black_matte_paint"
BENCH_MATERIAL = "black_anodize"
ALUMINIUM_KG_M3 = 2700.0
STEEL_KG_M3 = 7850.0
UP = (0.0, 1.0, 0.0)
DOWN = (0.0, -1.0, 0.0)
AXIS = (0.0, 0.0, 1.0)


def _box_mass(half, density):
    return 8.0 * half[0] * half[1] * half[2] * density


def _annulus_mass(outer, inner, thickness, density):
    return math.pi * (outer * outer - inner * inner) * thickness * density


def _drum_mass(radius, length, density):
    return math.pi * radius * radius * length * density


def _port(part, name, kind, position, direction, radius, *, mating=True,
          joint="bolted-flange", joint_axis=None, role=""):
    part.ports.append(PartPort(
        identity=f"{part.identity}.{name}", part=part.identity, kind=kind,
        position=np.asarray(position, dtype=np.float64),
        direction=np.asarray(direction, dtype=np.float64), radius_m=float(radius),
        mating=mating, fluid="", joint=joint, joint_axis=joint_axis, role=role))


def _context(part, centre, radius, kind="wave", *, role=""):
    """Declare a context sphere on a part, in the part frame."""
    if kind not in CONTEXT_TYPES:
        raise ValueError(f"unknown context kind {kind!r}")
    part.attributes.setdefault("context_spheres", []).append(
        {"center_m": [float(v) for v in centre], "radius_m": float(radius),
         "kind": kind, "role": role})


def _aperture(part, centre, axis, radius, depth):
    """Declare a circular aperture the wave route paints its edge patches on."""
    part.attributes.setdefault("apertures", []).append(
        {"pattern": "circle", "center_m": [float(v) for v in centre],
         "axis": [float(v) for v in axis], "radius_m": float(radius), "depth_m": float(depth)})


def scale_context_rows(graph, *, n_re=1.0, n_im=0.0, step_m=WAVE_STEP_M):
    """The Studio's ScaleContext rows [cx, cy, cz, r, dt_m, n_re, n_im, type]
    for every context sphere the graph declares, in the graph's frame."""
    rows = [[*s["center_m"], s["radius_m"], step_m, n_re, n_im, CONTEXT_TYPES[s["kind"]]]
            for n in graph["nodes"] for s in n.get("context_spheres", ())]
    return np.asarray(rows, np.float32).reshape(-1, 8)


def emitters(graph):
    """(node identity, emitter declaration) for every emitting face."""
    return [(n["identity"], n["emitter"]) for n in graph["nodes"] if n.get("emitter")]


def _contact(identity, a, b):
    """Two bodies that touch. The connection is real structure, but the
    bodies already are its geometry, so it draws nothing of its own."""
    return MachineLine(identity, a, b, constraint="rigid-distance", radius=0.001,
                       circuit_identity="structure", material=BENCH_MATERIAL,
                       attributes={"in_view": False})


#: a label region's half extent on a top-mounted control's face
TOP_LABEL_HALF = (0.010, 0.003)


def top_label_region(x, z, top_y, reach):
    """The region kept for a top-mounted control's label: on the upward face
    at height `top_y`, `reach` in front of the control at (x, z), toward the
    operator (+Z), read with its top away from them."""
    return {"center_m": [x, top_y + 0.0002, z + reach + TOP_LABEL_HALF[1]],
            "half_extent_m": list(TOP_LABEL_HALF), "normal": list(UP),
            "tangent": [1.0, 0.0, 0.0], "up": [0.0, 0.0, -1.0]}


def _machine(identity, label, note):
    return Machine(identity=identity, label=label, power="self-contained",
                   medium="mechanical", note=note)


# ---------------------------------------------------------------------
#  THE STANDS THE STUDIO'S LIGHTS ALREADY USE
# ---------------------------------------------------------------------
def table_light_stand(unit_m: float = STUDIO_UNIT_M) -> Machine:
    """The table light's stand: a base plate and a square post.

    `marble_table_lights.js` puts the base `base_offset` below the fixture
    centre and the post 0.14 below it; here the base sits on Y = 0, so the
    fixture centre is at (base_offset + base_half_height) * unit_m."""
    u = float(unit_m)
    if not (math.isfinite(u) and u > 0.0):
        raise ValueError("unit_m must be a positive length")
    bh = TABLE_STAND["base_half_height"] * u
    fixture_y = (TABLE_STAND["base_offset"] + TABLE_STAND["base_half_height"]) * u
    post_half = (TABLE_STAND_POST["half_side"] * u, TABLE_STAND_POST["half_height"] * u,
                 TABLE_STAND_POST["half_side"] * u)
    post_y = fixture_y - TABLE_STAND_POST["below_fixture"] * u
    m = _machine("table-light-stand", "Table light stand",
                 "The Studio's table-light stand: base plate and post. Mate the base to "
                 "the table or a deck and the fixture to the post top.")
    base_half = (TABLE_STAND["half_width"] * u, bh, TABLE_STAND["half_length"] * u)
    base = MachinePart("light_table.stand.base", "structural-member", (0.0, bh, 0.0),
                       base_half, mass_kg=_box_mass(base_half, STEEL_KG_M3),
                       material=STAND_MATERIAL, part_role="structure")
    _port(base, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN,
          min(base_half[0], base_half[2]), role="ground-anchor")
    post = MachinePart("light_table.stand.post", "structural-member", (0.0, post_y, 0.0),
                       post_half, mass_kg=_box_mass(post_half, STEEL_KG_M3),
                       material=STAND_MATERIAL, part_role="structure",
                       attributes={"fixture_centre_m": [0.0, fixture_y, 0.0]})
    _port(post, "fixture", "structural-mount", (0.0, post_y + post_half[1], 0.0), UP,
          post_half[0], joint="spherical-seat", role="fixture-mount")
    m.parts = [base, post]
    m.lines = [_contact("light_table.stand.base_to_post", base.identity, post.identity)]
    return m


def tripod_light_stand(mast_height_m: float = 1.0 * STUDIO_UNIT_M,
                       unit_m: float = STUDIO_UNIT_M) -> Machine:
    """The floor light's stand: a mast on three feet.

    `marble_light_stands.js` derives an arm from the fixture it carries;
    the arm belongs to that fixture's pose, so this is the stand alone:
    the mast and the three feet, each a tube of the Studio's radius."""
    u = float(unit_m)
    h = float(mast_height_m)
    if not (math.isfinite(u) and u > 0.0 and math.isfinite(h)):
        raise ValueError("unit_m and mast_height_m must be finite and positive")
    r, fr, spread = (LIGHT_STAND["radius"] * u, LIGHT_STAND["foot_radius"] * u,
                     LIGHT_STAND["spread"] * u)
    if h <= 2.0 * fr:
        raise ValueError("the mast must stand taller than its feet")
    m = _machine("tripod-light-stand", "Tripod light stand",
                 "The Studio's floor-light stand: mast and three feet. The arm to a "
                 "fixture is that fixture's, and is not part of the stand.")
    hub_half = (r, fr, r)
    hub = MachinePart("light_table.tripod.hub", "structural-member", (0.0, fr, 0.0),
                      hub_half, mass_kg=_box_mass(hub_half, STEEL_KG_M3),
                      material=STAND_MATERIAL, part_role="structure")
    cap_half = (r, r * 0.5, r)
    cap = MachinePart("light_table.tripod.mast_top", "structural-member",
                      (0.0, h - cap_half[1], 0.0), cap_half,
                      mass_kg=_box_mass(cap_half, STEEL_KG_M3),
                      material=STAND_MATERIAL, part_role="structure")
    _port(cap, "fixture", "structural-mount", (0.0, h, 0.0), UP, r,
          joint="spherical-seat", role="fixture-mount")
    m.parts = [hub, cap]
    mast_mass = math.pi * r * r * (h - fr) * 0.25 * STEEL_KG_M3   # thin-wall tube, quarter section
    m.lines.append(MachineLine("light_table.tripod.mast", hub.identity, cap.identity,
                               constraint="rigid-distance", radius=r,
                               circuit_identity="structure", material=STAND_MATERIAL,
                               attributes={"mass_kg": mast_mass}))
    for i in range(3):
        a = 2.0 * math.pi * i / 3.0
        tip = MachinePart(f"light_table.tripod.foot_{i}", "structural-member",
                          (spread * math.cos(a), fr, spread * math.sin(a)), (fr, fr, fr),
                          mass_kg=0.01, material=STAND_MATERIAL, part_role="structure",
                          attributes={"render_primitive": False})
        _port(tip, "contact", "structural-mount", (tip.position[0], 0.0, tip.position[2]),
              DOWN, fr, role="ground-anchor")
        m.parts.append(tip)
        m.lines.append(MachineLine(f"light_table.tripod.leg_{i}", hub.identity, tip.identity,
                                   constraint="rigid-distance", radius=fr,
                                   circuit_identity="structure", material=STAND_MATERIAL,
                                   attributes={"mass_kg": math.pi * fr * fr * spread
                                               * 0.25 * STEEL_KG_M3}))
    return m


# ---------------------------------------------------------------------
#  BLOCKS TO SET THINGS ON
# ---------------------------------------------------------------------
def optical_block(width_m: float = 0.1016, height_m: float = 0.0508,
                  depth_m: float = 0.1016) -> Machine:
    """A riser block: a solid that stands on one face and is stood on by
    the opposite one."""
    half = (0.5 * float(width_m), 0.5 * float(height_m), 0.5 * float(depth_m))
    if not all(math.isfinite(v) and v > 0.0 for v in half):
        raise ValueError("block dimensions must be positive lengths")
    m = _machine("optical-block", "Riser block",
                 "A solid riser. The contact face stands on the table or a deck; the deck "
                 "carries the next part.")
    block = MachinePart("light_table.block.body", "structural-member", (0.0, half[1], 0.0),
                        half, mass_kg=_box_mass(half, ALUMINIUM_KG_M3),
                        material=BENCH_MATERIAL, part_role="structure")
    _port(block, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN,
          min(half[0], half[2]), role="ground-anchor")
    _port(block, "deck", "structural-mount", (0.0, 2.0 * half[1], 0.0), UP,
          min(half[0], half[2]), role="deck")
    m.parts = [block]
    return m


# ---------------------------------------------------------------------
#  A GENERIC GIMBAL MOUNT
# ---------------------------------------------------------------------
def gimbal_mount(seat_radius_m: float = 0.5 * KIT["gm100_optic_d"][0],
                 ring_wall_m: float = 0.008,
                 ring_thickness_m: float = KIT["gm100_max_optic_thickness"][0]) -> Machine:
    """Yaw under pitch: a turntable on a base plate, a fork on the
    turntable, and a ring on two trunnions in the fork.

    The ring's bore is the payload seat. An optic or a housing clamped in
    it looks along +Z through the ring, and the pitch axis (X) passes
    through the seat centre, so pitching it does not walk the beam."""
    seat = float(seat_radius_m)
    wall = float(ring_wall_m)
    thick = float(ring_thickness_m)
    if not all(math.isfinite(v) and v > 0.0 for v in (seat, wall, thick)):
        raise ValueError("gimbal dimensions must be positive lengths")
    ring_outer = seat + wall
    gap, cheek = 0.003, 0.003                 # ring-to-cheek clearance, cheek half-thickness
    plate_half = (ring_outer + gap + 2.0 * cheek + 0.006, 0.004, max(0.02, thick))
    table_r, table_len = min(plate_half[0], plate_half[2]) * 0.95, 0.008
    table_y = 2.0 * plate_half[1] + 0.5 * table_len
    bridge_half = (ring_outer + gap + 2.0 * cheek, 0.003, 0.5 * thick + 0.002)
    bridge_y = 2.0 * plate_half[1] + table_len + bridge_half[1]
    cheek_x = ring_outer + gap + cheek
    pitch_y = bridge_y + bridge_half[1] + 0.004 + ring_outer
    cheek_top = pitch_y + 0.010
    cheek_bottom = bridge_y + bridge_half[1]
    cheek_half = (cheek, 0.5 * (cheek_top - cheek_bottom), bridge_half[2])
    cheek_y = 0.5 * (cheek_top + cheek_bottom)
    trunnion_r, trunnion_len = 0.003, gap + 2.0 * cheek
    trunnion_x = ring_outer + 0.5 * trunnion_len

    m = _machine("gimbal-mount", "Gimbal mount",
                 "Yaw turntable, fork and pitch ring. The ring bore seats an optic or a "
                 "housing on the optical axis; pitch is about X through the seat centre.")
    m.medium = "electric"
    m.power = "shore-supplied"
    yaw_motor = ServoMotor(identity="gimbal-yaw-motor", continuous_torque_nm=0.005,
                           peak_torque_nm=0.015, rated_rpm=600.0,
                           gear_ratio=50.0, gear_efficiency=0.70,
                           torque_constant_nm_a=0.005,
                           back_emf_v_s_rad=0.005)
    pitch_motor = ServoMotor(identity="gimbal-pitch-motor", continuous_torque_nm=0.005,
                             peak_torque_nm=0.015, rated_rpm=600.0,
                             gear_ratio=50.0, gear_efficiency=0.70,
                             torque_constant_nm_a=0.005,
                             back_emf_v_s_rad=0.005)
    plate = MachinePart("light_table.gimbal.plate", "structural-member",
                        (0.0, plate_half[1], 0.0), plate_half,
                        mass_kg=_box_mass(plate_half, ALUMINIUM_KG_M3),
                        material=BENCH_MATERIAL, part_role="structure",
                        attributes={"motion_group": "frame"})
    _port(plate, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN,
          min(plate_half[0], plate_half[2]), role="ground-anchor")
    # Stationary base connections keep control leads off the yaw and pitch bodies.
    for index, role in enumerate(("control-power-positive", "control-power-negative",
                                  "control-data-a", "control-data-b")):
        _port(plate, role, "electrical-contact",
              (plate_half[0] - 0.003, plate_half[1], (index - 1.5) * 0.003),
              (1.0, 0.0, 0.0), 0.001, mating=False, role=role)
    table = MachinePart("light_table.gimbal.turntable", "structural-member",
                        (0.0, table_y, 0.0), (table_r, 0.5 * table_len, table_r),
                        mass_kg=_drum_mass(table_r, table_len, ALUMINIUM_KG_M3),
                        material=BENCH_MATERIAL, part_role="bearing",
                        actuator=yaw_motor,
                        attributes={"shape": "drum", "drum_axis": list(UP),
                                    "drum_radius_m": table_r, "drum_length_m": table_len,
                                    "motion_group": "yaw", "travel_deg": [-180.0, 180.0]})
    _port(table, "yaw", "structural-mount", (0.0, 2.0 * plate_half[1], 0.0), DOWN, table_r,
          joint="pinned-clevis", joint_axis=UP, role="yaw-axis")
    bridge = MachinePart("light_table.gimbal.fork_bridge", "structural-member",
                         (0.0, bridge_y, 0.0), bridge_half,
                         mass_kg=_box_mass(bridge_half, ALUMINIUM_KG_M3),
                         material=BENCH_MATERIAL, part_role="structure",
                         attributes={"motion_group": "yaw"})
    m.parts = [plate, table, bridge]
    m.lines = [_contact("light_table.gimbal.plate_to_turntable", plate.identity, table.identity),
               _contact("light_table.gimbal.turntable_to_fork", table.identity, bridge.identity)]
    ring = MachinePart("light_table.gimbal.ring", "structural-member", (0.0, pitch_y, 0.0),
                       (ring_outer, ring_outer, 0.5 * thick),
                       mass_kg=_annulus_mass(ring_outer, seat, thick, ALUMINIUM_KG_M3),
                       material=BENCH_MATERIAL, part_role="structure",
                       actuator=pitch_motor,
                       attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                   "outer_radius_m": ring_outer, "inner_radius_m": seat,
                                   "thickness_m": thick, "motion_group": "pitch",
                                   "travel_deg": [-90.0, 90.0],
                                   "optical_axis": list(AXIS)})
    _port(ring, "seat", "payload-seat", (0.0, pitch_y, 0.0), AXIS, seat, role="payload-seat")
    # the bore's rim is the edge the beam diffracts on, the whole ring thickness deep
    _aperture(ring, (0.0, pitch_y, 0.0), AXIS, seat, thick)
    _context(ring, (0.0, pitch_y, 0.0), math.hypot(seat, 0.5 * thick), role="seat-rim")
    for sign, end in ((-1.0, "back"), (1.0, "front")):
        _port(ring, f"aperture_{end}", "optical-aperture", (0.0, pitch_y, sign * 0.5 * thick),
              (0.0, 0.0, sign), seat, mating=False, role=f"beam-{end}")
    for sign, side in ((-1.0, "left"), (1.0, "right")):
        ch = MachinePart(f"light_table.gimbal.cheek_{side}", "structural-member",
                         (sign * cheek_x, cheek_y, 0.0), cheek_half,
                         mass_kg=_box_mass(cheek_half, ALUMINIUM_KG_M3),
                         material=BENCH_MATERIAL, part_role="structure",
                         attributes={"motion_group": "yaw"})
        tr = MachinePart(f"light_table.gimbal.trunnion_{side}", "structural-member",
                         (sign * trunnion_x, pitch_y, 0.0),
                         (0.5 * trunnion_len, trunnion_r, trunnion_r),
                         mass_kg=_drum_mass(trunnion_r, trunnion_len, STEEL_KG_M3),
                         material=BENCH_MATERIAL, part_role="bearing",
                         attributes={"shape": "drum", "drum_axis": [1.0, 0.0, 0.0],
                                     "drum_radius_m": trunnion_r,
                                     "drum_length_m": trunnion_len, "motion_group": "pitch"})
        _port(tr, "pitch", "structural-mount", (sign * (cheek_x - cheek), pitch_y, 0.0),
              (sign, 0.0, 0.0), trunnion_r, joint="pinned-clevis",
              joint_axis=(1.0, 0.0, 0.0), role="pitch-axis")
        m.parts += [ch, tr]
        m.lines += [_contact(f"light_table.gimbal.fork_to_cheek_{side}", bridge.identity, ch.identity),
                    _contact(f"light_table.gimbal.cheek_to_trunnion_{side}", ch.identity, tr.identity),
                    _contact(f"light_table.gimbal.trunnion_to_ring_{side}", tr.identity, ring.identity)]
    m.parts.append(ring)
    # Four radial clamp screws belong to the pitched ring. Each screw is a
    # moving Machine body; its slider port declares the inward travel that
    # Studio uses when the operator tightens it against a seated payload.
    screw_radius = min(0.0015, 0.12 * seat)
    # Keep the resting tip 1 mm inside the seat while extending the exposed
    # adjustment shaft beyond the ring wall for a usable thumb screw.
    screw_length = wall + 0.010
    screw_tip_radius = seat - 0.001
    screw_centre_radius = screw_tip_radius + 0.5 * screw_length
    screw_travel = max(0.0, seat - 0.002)
    for index, angle in enumerate((45.0, 135.0, 225.0, 315.0)):
        theta = math.radians(angle)
        outward = (math.cos(theta), math.sin(theta), 0.0)
        inward = tuple(-v for v in outward)
        center = (screw_centre_radius * outward[0],
                  pitch_y + screw_centre_radius * outward[1], 0.0)
        screw = MachinePart(f"light_table.gimbal.set_screw_{index}", "structural-member",
                            center, (screw_radius, screw_radius, 0.5 * screw_length),
                            mass_kg=_drum_mass(screw_radius, screw_length, STEEL_KG_M3),
                            material=BENCH_MATERIAL, part_role="clamp",
                            attributes={"shape": "drum", "drum_axis": list(inward),
                                        "drum_radius_m": screw_radius,
                                        "drum_length_m": screw_length,
                                        "motion_group": f"screw-{index}",
                                        "travel_m": [0.0, screw_travel]})
        _port(screw, "slider", "structural-mount", center, inward, screw_radius,
              joint="single-axis-slider", joint_axis=inward,
              role=f"set-screw-{index}-axis")
        m.parts.append(screw)
        m.lines.append(_contact(f"light_table.gimbal.ring_to_set_screw_{index}",
                                ring.identity, screw.identity))
    return m


# ---------------------------------------------------------------------
#  A POST MOUNT: BASE, POST HOLDER, POST
# ---------------------------------------------------------------------
def post_mount(post_top_m: float = 3.0 * INCH) -> Machine:
    """A BA1 base, a PH2 post holder standing on it, and a Ø1/2" post in
    the holder whose tapped top carries a fixture at `post_top_m`.

    This is how a part is held at beam height on a breadboard: the base
    bolts to the table grid, the post slides in the holder until the
    fixture on top is at the height every other part's beam is at."""
    bx, bz, bt = kit("ba1")
    post_r = 0.5 * kit("post_d")
    holder_r = 0.5 * kit("ph_body_od")
    holder_h = kit("ph2_height")
    top = float(post_top_m)
    holder_top = bt + holder_h
    if not (math.isfinite(top) and top >= holder_top + 0.005):
        raise ValueError(f"the post top must stand at least 5 mm above the holder "
                         f"({holder_top * 1e3:.1f} mm)")
    m = _machine("post-mount", "Post mount (BA1 base, PH2 holder, Ø1/2\" post)",
                 "Bolt the base to the table grid; set the post so the fixture's beam is at "
                 "the experiment's beam height.")
    m.medium = "electric"
    m.power = "shore-supplied"
    # BA1 is 1" x 3": its long side across the beam (X)
    base_half = (0.5 * bz, 0.5 * bt, 0.5 * bx)
    base = MachinePart("light_table.post_mount.base", "structural-member",
                       (0.0, base_half[1], 0.0), base_half,
                       mass_kg=_box_mass(base_half, ALUMINIUM_KG_M3),
                       material=BENCH_MATERIAL, part_role="structure")
    _port(base, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, base_half[2],
          role="ground-anchor")
    # The holder's slide moves relative to these fixed table-side connections.
    for index, role in enumerate(("control-power-positive", "control-power-negative",
                                  "control-data-a", "control-data-b")):
        _port(base, role, "electrical-contact",
              (base_half[0], base_half[1], (index - 1.5) * 0.003),
              (1.0, 0.0, 0.0), 0.001, mating=False, role=role)
    holder = MachinePart("light_table.post_mount.holder", "structural-member",
                         (0.0, bt + 0.5 * holder_h, 0.0), (holder_r, 0.5 * holder_h, holder_r),
                         mass_kg=_annulus_mass(holder_r, post_r, holder_h, ALUMINIUM_KG_M3),
                         material=BENCH_MATERIAL, part_role="structure",
                         attributes={"shape": "annulus", "annulus_axis": list(UP),
                                     "outer_radius_m": holder_r, "inner_radius_m": post_r,
                                     "thickness_m": holder_h})
    _port(holder, "slide", "structural-mount", (0.0, holder_top, 0.0), UP,
          post_r, joint="single-axis-slider", joint_axis=UP, role="height-guide")
    # The rod starts midway inside the holder. Its fixed mesh slides as one
    # body; travel keeps its lower end above the base and at least 5 mm held.
    post_bottom = bt + 0.5 * holder_h
    post_len = top - post_bottom
    travel_low = max(holder_top + 0.005 - top, -0.5 * holder_h)
    travel_high = 0.5 * holder_h - 0.005
    actuator = ElectricLinearActuator(
        identity="post-screw", stroke_m=travel_high - travel_low,
        lead_m=0.002, motor_torque_nm=0.01, motor_rated_rpm=600.0,
        screw_kind="acme", position_m=-travel_low)
    post = MachinePart("light_table.post_mount.post", "structural-member",
                       (0.0, post_bottom + 0.5 * post_len, 0.0), (post_r, 0.5 * post_len, post_r),
                       mass_kg=_drum_mass(post_r, post_len, STEEL_KG_M3),
                       material=BENCH_MATERIAL, part_role="structure", actuator=actuator,
                       attributes={"shape": "drum", "drum_axis": list(UP),
                                   "drum_radius_m": post_r, "drum_length_m": post_len,
                                   "motion_group": "height",
                                   "travel_m": [travel_low, travel_high]})
    _port(post, "slide", "structural-mount", (0.0, holder_top, 0.0), DOWN,
          post_r, joint="single-axis-slider", joint_axis=UP, role="height-axis")
    _port(post, "fixture", "structural-mount", (0.0, top, 0.0), UP, post_r,
          role="fixture-mount")
    m.parts = [base, holder, post]
    m.lines = [_contact("light_table.post_mount.base_to_holder", base.identity, holder.identity),
               _contact("light_table.post_mount.holder_to_post", holder.identity, post.identity)]
    return m


# ---------------------------------------------------------------------
#  A GENERIC OPTICAL PART HOUSING: AN SM1 LENS TUBE
# ---------------------------------------------------------------------
def optical_housing(tube: str = "SM1L10", optic_thickness_m: float = 6e-3,
                    tube_od_m: float = KIT["sm1_tube_od"][0],
                    ring_thickness_m: float = KIT["sm1rr_thickness"][0],
                    ring_clear_d_m: float = KIT["sm1rr_clear_d"][0],
                    lens: dict | None = None, convex_toward: float = -1.0) -> Machine:
    """An SM1 lens tube with one Ø1" optic held between two retaining rings
    at its middle.

    The tube is a hollow shell: outer wall, SM1 bore, two ends. The optic
    is not part of the tube; the tube declares the seat between the rings
    (`optic_seat`, the `optic-seat` port). Each ring's clear aperture is
    where the beam is clipped, so each declares the circle the wave route
    paints and a context sphere round its rim. The tube rests on its
    outside diameter: it is carried by a clamp on a post mount or by any
    seat that takes its OD.

    `lens`: a `plano_convex` prescription seated between the rings, its
    convex vertex toward `convex_toward` (-1: toward -Z, the side light
    arrives from; +1: toward +Z). The seat then holds the lens's centre
    thickness. The lens is an optic, drawn from its prescription, with a
    geometric context sphere round it, as the lamp's lens is."""
    lengths = KIT["sm1l_length"][0]
    if tube not in lengths:
        raise ValueError(f"unknown SM1 tube {tube!r}; known: {sorted(lengths)}")
    length = lengths[tube]
    outer = 0.5 * float(tube_od_m)
    bore = 0.5 * kit("sm1_thread_major_d")
    optic_r = 0.5 * kit("sm1_optic_d")
    ring_t, clear = float(ring_thickness_m), 0.5 * float(ring_clear_d_m)
    t_opt = float(optic_thickness_m) if lens is None else float(lens["center_thickness_m"])
    if lens is not None and (convex_toward not in (-1.0, 1.0)
                             or abs(lens["diameter_m"] - 2.0 * optic_r) > 1e-9):
        raise ValueError("a seated lens is a Ø1\" optic with its vertex toward -Z or +Z")
    if not (outer > bore > optic_r > clear > 0.0):
        raise ValueError("the tube wall, SM1 bore, optic and ring clear aperture must nest")
    if t_opt <= 0.0 or t_opt + 2.0 * ring_t > length:
        raise ValueError(f"an optic of {t_opt * 1e3:.1f} mm and two rings do not fit {tube}")
    cy = outer
    m = _machine("optical-housing", f"Optical part housing ({tube} lens tube)",
                 f"{tube}: SM1 lens tube with a Ø1\" optic seat between two SM1RR rings. "
                 "Rests on its outside diameter.")
    cell = MachinePart("light_table.housing.cell", "structural-member", (0.0, cy, 0.0),
                       (outer, outer, 0.5 * length),
                       mass_kg=_annulus_mass(outer, bore, length, ALUMINIUM_KG_M3),
                       material=BENCH_MATERIAL, part_role="structure",
                       attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                   "outer_radius_m": outer, "inner_radius_m": bore,
                                   "thickness_m": length, "optical_axis": list(AXIS),
                                   "kit": tube,
                                   "optic_seat": {"centre_m": [0.0, cy, 0.0],
                                                  "radius_m": optic_r, "length_m": t_opt,
                                                  "clear_radius_m": clear}})
    _port(cell, "seat", "optic-seat", (0.0, cy, 0.0), AXIS, optic_r, role="optic-seat")
    _port(cell, "outside", "structural-mount", (0.0, 0.0, 0.0), DOWN, outer,
          role="ground-anchor")
    m.parts = [cell]
    for sign, end in ((-1.0, "back"), (1.0, "front")):
        z = sign * (0.5 * t_opt + 0.5 * ring_t)
        ring = MachinePart(f"light_table.housing.ring_{end}", "structural-member",
                           (0.0, cy, z), (bore, bore, 0.5 * ring_t),
                           mass_kg=_annulus_mass(bore, clear, ring_t, ALUMINIUM_KG_M3),
                           material=BENCH_MATERIAL, part_role="structure",
                           attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                       "outer_radius_m": bore, "inner_radius_m": clear,
                                       "thickness_m": ring_t, "kit": "SM1RR"})
        _port(ring, f"aperture_{end}", "optical-aperture", (0.0, cy, sign * 0.5 * length),
              (0.0, 0.0, sign), clear, mating=False, role=f"beam-{end}")
        _aperture(ring, (0.0, cy, z), AXIS, clear, ring_t)
        _context(ring, (0.0, cy, z), math.hypot(clear, 0.5 * ring_t), role=f"ring-rim-{end}")
        m.parts.append(ring)
        m.lines.append(_contact(f"light_table.housing.cell_to_ring_{end}", cell.identity,
                                ring.identity))
    if lens is not None:
        tc, s = float(lens["center_thickness_m"]), float(convex_toward)
        optic = MachinePart("light_table.housing.lens", "optic", (0.0, cy, 0.0),
                            (optic_r, optic_r, 0.5 * tc),
                            mass_kg=math.pi * optic_r * optic_r * tc * 2510.0,
                            material="N-BK7", part_role="optic",
                            attributes={"drawn_by": "studio-optic",
                                        "optic": {**lens, "vertex_m": [0.0, cy, 0.5 * s * tc],
                                                  "flat_m": [0.0, cy, -0.5 * s * tc],
                                                  "axis": [0.0, 0.0, s]},
                                        # light passes the lens along +Z
                                        "optical_axis": list(AXIS)})
        _context(optic, (0.0, cy, 0.0), math.hypot(optic_r, 0.5 * tc),
                 kind="geometric", role="lens")
        m.parts.append(optic)
        m.lines.append(_contact("light_table.housing.cell_to_lens", cell.identity, optic.identity))
    return m


# ---------------------------------------------------------------------
#  A MOUNTED PINHOLE: THE WAVE CONTEXT'S APERTURE
# ---------------------------------------------------------------------
def mounted_pinhole(pinhole_d_m: float = 100e-6,
                    foil_thickness_m: float = KIT["pinhole_foil_thickness"][0],
                    mount_od_m: float = KIT["pinhole_mount_od"][0],
                    mount_thickness_m: float = KIT["pinhole_mount_thickness"][0],
                    mount_bore_d_m: float = KIT["pinhole_mount_bore_d"][0]) -> Machine:
    """A precision pinhole: a blackened steel foil with a central hole,
    spanning the bore of a Ø1" disc mount at its mid-plane. The mount rests
    on its outside diameter, as a housing does.

    The hole is the declared aperture. Its wave context sphere is centred on
    the hole with twice the hole's radius: a T4 window that size holds the
    opening and as wide again of foil round it, so the window's own edge
    lies on foil."""
    a, t = 0.5 * float(pinhole_d_m), float(foil_thickness_m)
    outer, bore, thick = 0.5 * float(mount_od_m), 0.5 * float(mount_bore_d_m), float(mount_thickness_m)
    if not (outer > bore > a > 0.0 and thick > t > 0.0):
        raise ValueError("the mount, its bore, the foil and the hole must nest")
    cy = outer
    m = _machine("mounted-pinhole", f"Mounted pinhole (Ø{2e6 * a:.0f} µm)",
                 "A foil pinhole across a Ø1\" disc mount. Rests on its outside diameter.")
    mount = MachinePart("light_table.pinhole.mount", "structural-member", (0.0, cy, 0.0),
                        (outer, outer, 0.5 * thick),
                        mass_kg=_annulus_mass(outer, bore, thick, ALUMINIUM_KG_M3),
                        material=BENCH_MATERIAL, part_role="structure",
                        attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                    "outer_radius_m": outer, "inner_radius_m": bore,
                                    "thickness_m": thick, "optical_axis": list(AXIS)})
    _port(mount, "outside", "structural-mount", (0.0, 0.0, 0.0), DOWN, outer,
          role="ground-anchor")
    foil = MachinePart("light_table.pinhole.foil", "structural-member", (0.0, cy, 0.0),
                       (bore, bore, 0.5 * t),
                       mass_kg=_annulus_mass(bore, a, t, STEEL_KG_M3),
                       material="blackened_steel", part_role="structure",
                       attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                   "outer_radius_m": bore, "inner_radius_m": a,
                                   "thickness_m": t})
    for sign, end in ((-1.0, "back"), (1.0, "front")):
        _port(foil, f"aperture_{end}", "optical-aperture", (0.0, cy, sign * 0.5 * t),
              (0.0, 0.0, sign), a, mating=False, role=f"beam-{end}")
    _aperture(foil, (0.0, cy, 0.0), AXIS, a, t)
    _context(foil, (0.0, cy, 0.0), 2.0 * a, role="pinhole")
    m.parts = [mount, foil]
    m.lines = [_contact("light_table.pinhole.mount_to_foil", mount.identity, foil.identity)]
    return m


# ---------------------------------------------------------------------
#  A LASER MODULE: THE COHERENT EMITTER
# ---------------------------------------------------------------------
def laser_module(profile: str = "laser_532nm_green", gain: float = 1.0,
                 bezel_clear_d_m: float | None = None) -> Machine:
    """A CPS-class collimated laser diode module: a Ø11 mm aluminium can,
    closed at the back, with the beam leaving through a bezel at the front.

    The emitting face is a disc of the beam's diameter just behind the
    bezel, facing +Z; it declares the named Studio emitter profile and that
    its light is coherent. The bezel's clear aperture (by default 0.5 mm
    wider than the beam, an estimate) declares the circle the wave route
    paints and a context sphere round it. The can rests on its outside
    diameter, the way it sits in a V-groove or an adapter. Its gain is the
    circuit's: the two `electrical-contact` ports on the back plate are where
    the drive wires land."""
    od, length = kit("cps_housing_d"), kit("cps_housing_length")
    beam_r, wall = 0.5 * kit("cps_beam_d"), kit("cps_wall")
    outer, bore = 0.5 * od, 0.5 * od - wall
    clear = 0.5 * float(bezel_clear_d_m) if bezel_clear_d_m is not None else beam_r + 0.25e-3
    if not (bore > clear >= beam_r > 0.0):
        raise ValueError("the bezel must clear the beam and fit the can's bore")
    cap_t, bezel_t, disc_t = 1.0e-3, 1.0e-3, 0.2e-3
    cy, half = outer, 0.5 * length
    m = _machine("laser-module", "Collimated laser module (Ø11 mm)",
                 f"Coherent emitter, profile {profile}, beam Ø{2e3 * beam_r:.1f} mm along +Z. "
                 "Rests on its outside diameter.")
    can = MachinePart("light_table.laser.can", "structural-member", (0.0, cy, 0.0),
                      (outer, outer, half),
                      mass_kg=_annulus_mass(outer, bore, length, ALUMINIUM_KG_M3),
                      material=BENCH_MATERIAL, part_role="structure",
                      attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                  "outer_radius_m": outer, "inner_radius_m": bore,
                                  "thickness_m": length, "optical_axis": list(AXIS)})
    _port(can, "outside", "structural-mount", (0.0, 0.0, 0.0), DOWN, outer,
          role="ground-anchor")
    back = MachinePart("light_table.laser.back_plate", "structural-member",
                       (0.0, cy, -half + 0.5 * cap_t), (bore, bore, 0.5 * cap_t),
                       mass_kg=_drum_mass(bore, cap_t, ALUMINIUM_KG_M3),
                       material=BENCH_MATERIAL, part_role="structure",
                       attributes={"shape": "drum", "drum_axis": list(AXIS),
                                   "drum_radius_m": bore, "drum_length_m": cap_t})
    for sign, pole in ((-1.0, "negative"), (1.0, "positive")):
        _port(back, f"contact_{pole}", "electrical-contact",
              (sign * 0.5 * bore, cy, -half), (0.0, 0.0, -1.0), 0.5e-3, mating=False,
              role=f"drive-{pole}")
    bezel_z = half - 0.5 * bezel_t
    bezel = MachinePart("light_table.laser.bezel", "structural-member", (0.0, cy, bezel_z),
                        (bore, bore, 0.5 * bezel_t),
                        mass_kg=_annulus_mass(bore, clear, bezel_t, ALUMINIUM_KG_M3),
                        material=BENCH_MATERIAL, part_role="structure",
                        attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                    "outer_radius_m": bore, "inner_radius_m": clear,
                                    "thickness_m": bezel_t})
    _port(bezel, "aperture_front", "optical-aperture", (0.0, cy, half), AXIS, clear,
          mating=False, role="beam-front")
    _aperture(bezel, (0.0, cy, bezel_z), AXIS, clear, bezel_t)
    _context(bezel, (0.0, cy, bezel_z), math.hypot(clear, 0.5 * bezel_t), role="bezel-rim")
    disc_z = half - bezel_t - 0.5 * disc_t
    disc = MachinePart("light_table.laser.emitting_face", "structural-member",
                       (0.0, cy, disc_z), (beam_r, beam_r, 0.5 * disc_t), mass_kg=1e-4,
                       material=BENCH_MATERIAL, part_role="emitter",
                       attributes={"shape": "drum", "drum_axis": list(AXIS),
                                   "drum_radius_m": beam_r, "drum_length_m": disc_t,
                                   "emitter": {"profile": profile, "gain": float(gain),
                                               "direction": list(AXIS), "coherent": True,
                                               "face_center_m": [0.0, cy, disc_z + 0.5 * disc_t],
                                               "beam_diameter_m": 2.0 * beam_r,
                                               "electrical": "drive"}})
    m.parts = [can, back, bezel, disc]
    m.lines = [_contact("light_table.laser.can_to_back", can.identity, back.identity),
               _contact("light_table.laser.can_to_bezel", can.identity, bezel.identity),
               _contact("light_table.laser.can_to_emitter", can.identity, disc.identity)]
    return m


# ---------------------------------------------------------------------
#  A LAMP HOUSING: MIRROR BACK, MIRROR WALLS, A SIMPLE LENS
# ---------------------------------------------------------------------
def plano_convex(focal_length_m: float, diameter_m: float = 1.0 * INCH,
                 n_d: float = KIT["nbk7_nd"][0],
                 edge_thickness_m: float = KIT["lens_edge_thickness"][0],
                 aspheric: bool = False) -> dict:
    """A plano-convex singlet from the thin-lens lensmaker relation,
    R = f (n - 1); the centre thickness is the edge plus the sag.

    `aspheric` turns the curved face to the hyperbola of conic constant -n^2:
    light crossing the flat face parallel to the axis then meets at one point,
    `focal_length_m` beyond the curved vertex, whatever its height."""
    f, d = float(focal_length_m), float(diameter_m)
    radius = f * (n_d - 1.0)
    half = 0.5 * d
    if not radius > half:
        raise ValueError("the curved face cannot cover the lens diameter at this focal length")
    conic = -float(n_d) ** 2 if aspheric else 0.0
    sag = half * half / (radius + math.sqrt(radius * radius - (1.0 + conic) * half * half))
    return {"form": "plano-convex", "glass": "N-BK7", "focal_length_m": f,
            "radius_of_curvature_m": radius, "diameter_m": d,
            "center_thickness_m": float(edge_thickness_m) + sag,
            "edge_thickness_m": float(edge_thickness_m),
            **({"conic_constant": conic} if aspheric else {})}


def lamp_housing(tube: str = "SM1L30", focal_length_m: float = 0.05,
                 emitter_radius_m: float = 1.0e-3, emitter_gap_m: float = 3.0e-3,
                 profile: str = "laser_532nm_green", gain: float = 1.0) -> Machine:
    """An SM1 tube made into a lamp: a mirror across the back, the bore
    lined with mirror, a laser diode's emitting face just in front of the
    back mirror, and a plano-convex BK7 lens held at the front between two
    retaining rings.

    Light leaving the face straight through the lens is focused at the
    image distance the part declares (thin lens, measured from the lens
    centre); light that meets the back mirror or the walls first arrives
    as the housing's caustics. The emitter's gain is the circuit's: the two
    `electrical-contact` ports on the back are where the drive wires land.
    The lens is an optic, not a body the machine meshes: it carries its
    prescription (`optic`) and is drawn by the Studio's surface tessellator."""
    lengths = KIT["sm1l_length"][0]
    if tube not in lengths:
        raise ValueError(f"unknown SM1 tube {tube!r}")
    length = lengths[tube]
    outer, bore = 0.5 * kit("sm1_tube_od"), 0.5 * kit("sm1_thread_major_d")
    liner_t, ring_t = kit("mirror_liner_thickness"), kit("sm1rr_thickness")
    clear = 0.5 * kit("sm1rr_clear_d")
    lens = plano_convex(focal_length_m)
    tc = lens["center_thickness_m"]
    cy, half = outer, 0.5 * length
    m = _machine("lamp-housing", f"Lamp housing ({tube}, f={focal_length_m * 1e3:.0f} mm lens)",
                 "Mirror back, mirror-lined bore, laser diode face, plano-convex BK7 lens. "
                 "Drive it through the two electrical contacts on the back.")
    cell = MachinePart("light_table.lamp.cell", "structural-member", (0.0, cy, 0.0),
                       (outer, outer, half),
                       mass_kg=_annulus_mass(outer, bore, length, ALUMINIUM_KG_M3),
                       material=BENCH_MATERIAL, part_role="structure",
                       attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                   "outer_radius_m": outer, "inner_radius_m": bore,
                                   "thickness_m": length, "optical_axis": list(AXIS), "kit": tube})
    _port(cell, "outside", "structural-mount", (0.0, 0.0, 0.0), DOWN, outer, role="ground-anchor")
    mirror_t = 1.0e-3
    back = MachinePart("light_table.lamp.back_mirror", "structural-member",
                       (0.0, cy, -half + 0.5 * mirror_t), (bore, bore, 0.5 * mirror_t),
                       mass_kg=_drum_mass(bore, mirror_t, ALUMINIUM_KG_M3),
                       material="aluminum_mirror", part_role="structure",
                       attributes={"shape": "drum", "drum_axis": list(AXIS),
                                   "drum_radius_m": bore, "drum_length_m": mirror_t})
    for sign, pole in ((-1.0, "negative"), (1.0, "positive")):
        _port(back, f"contact_{pole}", "electrical-contact",
              (sign * 0.5 * bore, cy, -half), (0.0, 0.0, -1.0), 1.0e-3, mating=False,
              role=f"drive-{pole}")
    # the front lens seat: ring, lens, ring, from the front face back
    z_front_ring = half - 0.5 * ring_t
    z_lens_vertex = half - ring_t                 # the convex vertex faces +Z
    z_lens_flat = z_lens_vertex - tc
    z_back_ring = z_lens_flat - 0.5 * ring_t
    liner_lo, liner_hi = -half + mirror_t, z_lens_flat - ring_t
    liner = MachinePart("light_table.lamp.mirror_wall", "structural-member",
                        (0.0, cy, 0.5 * (liner_lo + liner_hi)), (bore, bore, 0.5 * (liner_hi - liner_lo)),
                        mass_kg=_annulus_mass(bore, bore - liner_t, liner_hi - liner_lo, ALUMINIUM_KG_M3),
                        material="aluminum_mirror", part_role="structure",
                        attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                    "outer_radius_m": bore, "inner_radius_m": bore - liner_t,
                                    "thickness_m": liner_hi - liner_lo})
    emit_t = 0.2e-3
    z_emit = -half + mirror_t + float(emitter_gap_m)
    z_lens_mid = 0.5 * (z_lens_vertex + z_lens_flat)
    # The paraxial image of the emitting face through the thick lens: a ray
    # from the face's centre at unit slope, carried to the flat face, into the
    # glass (n u' = u), across the centre thickness, and out through the
    # convex face (u'' = n u' - y (n - 1) / R), then to the axis.
    n_glass = kit("nbk7_nd")
    radius = lens["radius_of_curvature_m"]
    d_object = z_lens_flat - (z_emit + 0.5 * emit_t)
    y, u = d_object, 1.0 / n_glass
    y += tc * u
    u = n_glass * u - y * (n_glass - 1.0) / radius
    if not u < 0.0:
        raise ValueError("the emitter must stand beyond the focal length to form an image")
    d_image = -y / u                              # from the convex vertex
    face = MachinePart("light_table.lamp.emitting_face", "structural-member",
                       (0.0, cy, z_emit), (emitter_radius_m, emitter_radius_m, 0.5 * emit_t),
                       mass_kg=1e-4, material=BENCH_MATERIAL, part_role="emitter",
                       attributes={"shape": "drum", "drum_axis": list(AXIS),
                                   "drum_radius_m": float(emitter_radius_m),
                                   "drum_length_m": emit_t,
                                   "emitter": {"profile": profile, "gain": float(gain),
                                               "direction": list(AXIS), "coherent": True,
                                               "face_center_m": [0.0, cy, z_emit + 0.5 * emit_t],
                                               "electrical": "drive"}})
    lens_node = MachinePart("light_table.lamp.lens", "optic", (0.0, cy, z_lens_mid),
                            (0.5 * lens["diameter_m"], 0.5 * lens["diameter_m"], 0.5 * tc),
                            mass_kg=math.pi * (0.5 * lens["diameter_m"]) ** 2 * tc * 2510.0,
                            material="N-BK7", part_role="optic",
                            attributes={"drawn_by": "studio-optic",
                                        "optic": {**lens, "vertex_m": [0.0, cy, z_lens_vertex],
                                                  "flat_m": [0.0, cy, z_lens_flat],
                                                  "axis": list(AXIS)},
                                        # light passes the lens along +Z, flat face first
                                        "optical_axis": list(AXIS),
                                        # paraxial, thick lens: object from the
                                        # emitting face to the flat, image from
                                        # the convex vertex
                                        "image_point_m": [0.0, cy, z_lens_vertex + d_image],
                                        "object_distance_m": d_object,
                                        "image_distance_m": d_image})
    _context(lens_node, (0.0, cy, z_lens_mid),
             math.hypot(0.5 * lens["diameter_m"], 0.5 * tc),
             kind="geometric", role="lens")
    m.parts = [cell, back, liner, face, lens_node]
    for name, z in (("back", z_back_ring), ("front", z_front_ring)):
        ring = MachinePart(f"light_table.lamp.ring_{name}", "structural-member", (0.0, cy, z),
                           (bore, bore, 0.5 * ring_t),
                           mass_kg=_annulus_mass(bore, clear, ring_t, ALUMINIUM_KG_M3),
                           material=BENCH_MATERIAL, part_role="structure",
                           attributes={"shape": "annulus", "annulus_axis": list(AXIS),
                                       "outer_radius_m": bore, "inner_radius_m": clear,
                                       "thickness_m": ring_t, "kit": "SM1RR"})
        if name == "front":
            _port(ring, "aperture_front", "optical-aperture", (0.0, cy, half), AXIS, clear,
                  mating=False, role="beam-front")
            _aperture(ring, (0.0, cy, z), AXIS, clear, ring_t)
            _context(ring, (0.0, cy, z), math.hypot(clear, 0.5 * ring_t), role="ring-rim-front")
        m.parts.append(ring)
    m.lines = [_contact(f"light_table.lamp.cell_to_{p.identity.rsplit('.', 1)[1]}",
                        cell.identity, p.identity) for p in m.parts if p is not cell]
    return m


def bench_supply(volts: float = KIT["cps_supply_v"][0], output_enabled: bool = True) -> Machine:
    """A bench DC supply: a case with a positive and a negative jack on its
    front (+Z). Its output is the circuit's driven node."""
    half = kit("bench_supply_half")
    if type(output_enabled) is not bool:
        raise ValueError("bench supply output switch must be boolean")
    m = _machine("bench-supply", f"Bench DC supply ({volts:g} V)",
                 "A DC supply; its jacks are where the drive wires start.")
    case = MachinePart("light_table.supply.case", "structural-member", (0.0, half[1], 0.0), half,
                       mass_kg=1.2, material="steel-plate", part_role="structure",
                       attributes={"supply_volts": float(volts),
                                   "output_enabled": output_enabled})
    _port(case, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, min(half[0], half[2]),
          role="ground-anchor")
    for sign, pole in ((-1.0, "negative"), (1.0, "positive")):
        _port(case, f"jack_{pole}", "electrical-contact",
              (sign * 0.4 * half[0], 1.2 * half[1], half[2]), AXIS, 2.0e-3, mating=False,
              role=f"supply-{pole}")
    switch = MachinePart("light_table.supply.output_switch", "structural-member",
                         (0.0, 1.3 * half[1], half[2] + .002),
                         (.004, .003, .002), mass_kg=.005, material="aluminium",
                         part_role="control-button",
                         attributes={"control_role": "output-enable",
                                     "control_label": "Bench output on/off",
                                     # the drive law's output_enabled: off (0) or on (1)
                                     "setting": "output_enabled", "control_positions": [0.0, 1.0],
                                     "face_normal": list(AXIS)})
    m.parts = [case, switch]
    m.lines = [_contact("light_table.supply.case_to_output_switch", case.identity,
                        switch.identity)]
    return m


def stage_programmer(laser_channels: int = 3) -> Machine:
    """The Studio console's electrical boundary, with one output per laser.

    The case matches the console in ``marble_stage_programmer.js``. Input is
    fed by the bench supply; each output pair goes to a module. The three
    contacts per channel are for a remote convenience potentiometer. Ports
    declare wiring only: switching and current regulation belong to the
    circuit bound to these terminals.
    """
    if isinstance(laser_channels, bool) or not isinstance(laser_channels, int) or not 1 <= laser_channels <= 4:
        raise ValueError("the programmer has one to four laser channels")
    u = STUDIO_UNIT_M
    half = (0.72 * u, 0.075 * u, 0.34 * u)
    m = _machine("stage-programmer", "Stage lighting programmer",
                 "Bench-supplied controller with per-laser outputs and remote pot inputs.")
    case = MachinePart("light_table.programmer.console", "structural-member",
                       (0.0, half[1], 0.0), half,
                       mass_kg=_box_mass(half, 780.0), material="black_matte_paint",
                       part_role="controller", attributes={"laser_channels": laser_channels,
                                                            "supply_nominal_v": kit("cps_supply_v"),
                                                            "pot_sense_input_ohm": 1e6,
                                                            # its drive circuit: light_table_drive_law,
                                                            # its copper written by light_table_scene.wire_drive
                                                            "law": {"module": "light_table_drive_law",
                                                                    "stages": ["drive"], "rows": "frame",
                                                                    "parameters": {}}})
    _port(case, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, half[2],
          role="ground-anchor")
    rear = -half[2]
    for sign, pole in ((-1.0, "negative"), (1.0, "positive")):
        _port(case, f"input_{pole}", "electrical-contact",
              (sign * 0.6 * half[0], half[1], rear), (0.0, 0.0, -1.0), 2e-3,
              mating=False, role=f"supply-input-{pole}")
    for channel in range(laser_channels):
        x = (-0.45 + 0.3 * channel) * u
        for sign, pole in ((-1.0, "negative"), (1.0, "positive")):
            _port(case, f"laser_{channel}_{pole}", "electrical-contact",
                  (x + sign * 0.015 * u, half[1], rear), (0.0, 0.0, -1.0), 1e-3,
                  mating=False, role=f"laser-{channel}-{pole}")
        for i, pole in enumerate(("reference", "wiper", "return")):
            _port(case, f"pot_{channel}_{pole}", "electrical-contact",
                  (x + (i - 1) * 0.012 * u, half[1] * 1.5, rear),
                  (0.0, 0.0, -1.0), 0.7e-3, mating=False,
                  role=f"pot-{channel}-{pole}")
    for index, receiver in enumerate(("gimbal", "post")):
        x = (0.3 + 0.2 * index) * u
        for contact, offset in (("power-positive", -1.5), ("power-negative", -.5),
                                ("data-a", .5), ("data-b", 1.5)):
            _port(case, f"pose_{receiver}_{contact}", "electrical-contact",
                  (x + offset * 0.006 * u, half[1], rear), (0.0, 0.0, -1.0),
                  0.7e-3, mating=False, role=f"pose-{receiver}-{contact}")
    m.parts = [case]
    for index, (role, label) in enumerate((("gimbal-yaw", "Gimbal yaw"),
                                          ("gimbal-pitch", "Gimbal pitch"),
                                          ("post-height", "Post height"))):
        radius, height = 0.016 * u, 0.022 * u
        knob = MachinePart(f"light_table.programmer.knob_{role.replace('-', '_')}",
                           "structural-member",
                           ((index - 1) * 0.18 * u, 2 * half[1] + 0.5 * height, 0.07 * u),
                           (radius, 0.5 * height, radius),
                           mass_kg=_drum_mass(radius, height, ALUMINIUM_KG_M3),
                           material="aluminium", part_role="control-knob",
                           attributes={"shape": "drum", "drum_axis": list(UP),
                                       "drum_radius_m": radius, "drum_length_m": height,
                                       "control_role": role, "control_label": label,
                                       # Studio's pose mixer setting, 0..1 over the knob's sweep
                                       "setting": role, "control_sweep_deg": 270.0,
                                       "pointer_angle_deg": 0.0,
                                       "label_region": top_label_region((index - 1) * 0.18 * u, 0.07 * u,
                                                                        2 * half[1], radius + 0.004)})
        m.parts.append(knob)
        m.lines.append(_contact(f"light_table.programmer.case_to_{role}",
                                case.identity, knob.identity))
    return m


def optical_transform_controller() -> Machine:
    """Placed scan controller with direct powered data leads to a gimbal and post."""
    u = STUDIO_UNIT_M
    half = (0.15 * u, 0.045 * u, 0.11 * u)
    m = _machine("optical-transform-controller", "Optical transform controller",
                 "Bench-powered scan recorder with direct laser, gimbal and post connections.")
    case = MachinePart("light_table.transform_controller.case", "structural-member",
                       (0.0, half[1], 0.0), half,
                       mass_kg=_box_mass(half, 780.0), material=BENCH_MATERIAL,
                       part_role="controller")
    _port(case, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN,
          half[2], role="ground-anchor")
    rear = -half[2]
    for sign, pole in ((-1.0, "negative"), (1.0, "positive")):
        _port(case, f"input_{pole}", "electrical-contact",
              (sign * 0.55 * half[0], half[1], rear), (0.0, 0.0, -1.0),
              0.001, mating=False, role=f"supply-input-{pole}")
        _port(case, f"laser_{pole}", "electrical-contact",
              (sign * 0.15 * half[0], half[1], rear), (0.0, 0.0, -1.0),
              0.001, mating=False, role=f"laser-{pole}")
    for index, receiver in enumerate(("gimbal", "post")):
        x = (-0.4 + 0.8 * index) * half[0]
        for contact, offset in (("power-positive", -1.5), ("power-negative", -.5),
                                ("data-a", .5), ("data-b", 1.5)):
            _port(case, f"pose_{receiver}_{contact}", "electrical-contact",
                  (x + offset * 0.004 * u, half[1], rear), (0.0, 0.0, -1.0),
                  0.0007, mating=False, role=f"pose-{receiver}-{contact}")
    m.parts = [case]
    return m


def convenience_pot(fraction: float = 1.0, resistance_ohm: float = 10_000.0) -> Machine:
    """An on-table three-terminal laser trim control plugged into the console.

    The wiper setting belongs to this Machine, while the programmer owns its
    channel assignment. The resistance is an authored estimate until a
    particular potentiometer part is selected.
    """
    if not isinstance(fraction, (int, float)) or not math.isfinite(fraction) or not 0 <= fraction <= 1:
        raise ValueError("convenience pot fraction must be between zero and one")
    if not isinstance(resistance_ohm, (int, float)) or not math.isfinite(resistance_ohm) or resistance_ohm <= 0:
        raise ValueError("convenience pot resistance must be positive")
    half = (0.018, 0.006, 0.014)
    m = _machine("convenience-pot", "On-table laser drive pot",
                 "Three-terminal 10 kΩ estimated control; its wiper reports the placed setting.")
    case = MachinePart("light_table.pot.case", "structural-member",
                       (0.0, half[1], 0.0), half,
                       mass_kg=_box_mass(half, 780.0), material=BENCH_MATERIAL,
                       part_role="controller", attributes={"pot_fraction": float(fraction),
                                                           "pot_resistance_ohm": float(resistance_ohm)})
    _port(case, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, half[2],
          role="ground-anchor")
    for index, pole in enumerate(("reference", "wiper", "return")):
        _port(case, f"jack_{pole}", "electrical-contact",
              ((index - 1) * 0.007, half[1], -half[2]), (0.0, 0.0, -1.0),
              0.7e-3, mating=False, role=f"pot-{pole}")
    knob_r, knob_h = 0.005, 0.004
    sweep = 300.0
    knob = MachinePart("light_table.pot.knob", "structural-member",
                       (0.0, 2*half[1]+knob_h/2, -0.004), (knob_r, knob_h/2, knob_r),
                       mass_kg=_drum_mass(knob_r, knob_h, ALUMINIUM_KG_M3),
                       material="aluminium", part_role="control-knob",
                       attributes={"shape": "drum", "drum_axis": list(UP),
                                   "drum_radius_m": knob_r, "drum_length_m": knob_h,
                                   # the wiper: the drive law's pot setting, 0..1 over the sweep
                                   "control_role": "laser-trim", "control_label": "Laser trim",
                                   "setting": "pot_fraction", "control_sweep_deg": sweep,
                                   "pointer_angle_deg": sweep * (float(fraction) - 0.5),
                                   "label_region": top_label_region(0.0, -0.004, 2 * half[1],
                                                                    knob_r + 0.001)})
    m.parts = [case, knob]
    m.lines = [_contact("light_table.pot.case_to_knob", case.identity, knob.identity)]
    return m


def sensor_card(sensor_height_m: float = 3.0 * INCH + 0.6 * INCH,
                sensor_half_m: tuple[float, float] = (0.04, 0.04),
                card_thickness_m: float = 1.0e-3) -> Machine:
    """A white card standing in a BA1 base, its front face (-Z) a sensor.

    `sensor` declares which face of the card's own mesh is the sensor (its
    outward normal) and the sensor's s axis; the sensor's rectangle is that
    face as meshed, wherever the card is placed, so the reading is the light
    that fell on the card. The card is `2 * sensor_half_m[0]` wide and
    reaches from the base to `sensor_half_m[1]` above `sensor_height_m`, the
    height of its `sensor-face` port."""
    base_half = (1.5 * INCH, 0.5 * kit("ba1")[2], 0.5 * INCH)
    top = float(sensor_height_m) + sensor_half_m[1]
    if not sensor_height_m - sensor_half_m[1] >= 2.0 * base_half[1]:
        raise ValueError("the sensor region would reach into the base")
    m = _machine("sensor-card", "Sensor card on a BA1 base",
                 "A white card whose front face is a sensor region.")
    base = MachinePart("light_table.card.base", "structural-member", (0.0, base_half[1], 0.0),
                       base_half, mass_kg=_box_mass(base_half, ALUMINIUM_KG_M3),
                       material=BENCH_MATERIAL, part_role="structure",
                       attributes={"kit": "BA1"})
    _port(base, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, base_half[2],
          role="ground-anchor")
    lo = 2.0 * base_half[1]
    card_half = (sensor_half_m[0], 0.5 * (top - lo), 0.5 * card_thickness_m)
    face_z = -0.5 * card_thickness_m
    card = MachinePart("light_table.card.card", "structural-member", (0.0, 0.5 * (top + lo), 0.0),
                       card_half, mass_kg=_box_mass(card_half, 700.0),
                       material="card-stock", part_role="sensor",
                       attributes={"sensor": {"face_normal": [0.0, 0.0, -1.0],
                                              "tangent": [1.0, 0.0, 0.0]}})
    _port(card, "face", "optical-sensor", (0.0, float(sensor_height_m), face_z), (0.0, 0.0, -1.0),
          min(sensor_half_m), mating=False, role="sensor-face")
    m.parts = [base, card]
    m.lines = [_contact("light_table.card.base_to_card", base.identity, card.identity)]
    return m


def equilateral_prism(side_m: float = KIT["prism_side"][0],
                      height_m: float = KIT["prism_height"][0],
                      glass: str = "SF5") -> Machine:
    """An equilateral dispersing prism standing on one triangular end.

    Its origin is the centroid of the end it stands on. The face between the
    first two `vertices_m` faces +Z, the apex (third vertex) points -Z; light
    crossing one face and leaving by another is bent away from the apex. The
    prism is an optic drawn from its declaration (the triangle and its
    height), its glass the optical catalogue's, with a geometric context
    sphere round it."""
    side, height = float(side_m), float(height_m)
    if not (side > 0.0 and height > 0.0):
        raise ValueError("a prism has a positive side and height")
    h = side * math.sqrt(3.0) / 2.0
    corners = [(-0.5 * side, h / 3.0), (0.5 * side, h / 3.0), (0.0, -2.0 * h / 3.0)]
    m = _machine("equilateral-prism", f"Equilateral prism ({glass}, {side * 1e3:.0f} mm)",
                 "A dispersing prism standing on its end; turn it on the table to set the "
                 "angle of incidence.")
    mass = 0.5 * side * h * height * kit("sf5_density")
    prism = MachinePart("light_table.prism.glass", "optic", (0.0, 0.5 * height, 0.0),
                        (0.5 * side, 0.5 * height, 2.0 * h / 3.0), mass_kg=mass,
                        material=glass, part_role="optic",
                        attributes={"drawn_by": "studio-optic",
                                    "optic": {"form": "equilateral-prism", "glass": glass,
                                              "side_m": side, "height_m": height,
                                              "vertices_m": [[x, 0.0, z] for x, z in corners],
                                              "axis": list(UP)}})
    _port(prism, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, h / 3.0,
          role="ground-anchor")
    _context(prism, (0.0, 0.5 * height, 0.0), math.hypot(side / math.sqrt(3.0), 0.5 * height),
             kind="geometric", role="prism")
    m.parts = [prism]
    return m


def gobo_screen(screen_height_m: float = 3.0 * INCH + 0.6 * INCH,
                screen_half_m: tuple[float, float] = (0.04, 0.04),
                card_thickness_m: float = 1.0e-3) -> Machine:
    """The gobo: a white card standing in a BA1 base, the screen a pattern
    is cast on and a camera photographs. It goes between the light and the
    camera; it is not a sensor. Its front face (-Z) is the `screen-face`
    port at `screen_height_m`."""
    base_half = (1.5 * INCH, 0.5 * kit("ba1")[2], 0.5 * INCH)
    top = float(screen_height_m) + screen_half_m[1]
    if not screen_height_m - screen_half_m[1] >= 2.0 * base_half[1]:
        raise ValueError("the screen would reach into the base")
    m = _machine("gobo-screen", "Gobo screen on a BA1 base",
                 "A white card the pattern is cast on; the camera photographs it.")
    base = MachinePart("light_table.gobo.base", "structural-member", (0.0, base_half[1], 0.0),
                       base_half, mass_kg=_box_mass(base_half, ALUMINIUM_KG_M3),
                       material=BENCH_MATERIAL, part_role="structure",
                       attributes={"kit": "BA1"})
    _port(base, "contact", "structural-mount", (0.0, 0.0, 0.0), DOWN, base_half[2],
          role="ground-anchor")
    lo = 2.0 * base_half[1]
    card_half = (screen_half_m[0], 0.5 * (top - lo), 0.5 * card_thickness_m)
    card = MachinePart("light_table.gobo.card", "structural-member", (0.0, 0.5 * (top + lo), 0.0),
                       card_half, mass_kg=_box_mass(card_half, 700.0),
                       material="card-stock", part_role="screen",
                       attributes={"screen": {"face_normal": [0.0, 0.0, -1.0],
                                              "tangent": [1.0, 0.0, 0.0]}})
    _port(card, "face", "optical-screen", (0.0, float(screen_height_m), -0.5 * card_thickness_m),
          (0.0, 0.0, -1.0), min(screen_half_m), mating=False, role="screen-face")
    m.parts = [base, card]
    m.lines = [_contact("light_table.gobo.base_to_card", base.identity, card.identity)]
    return m


#: every light-table part, by the identity its machine declares
LIGHT_TABLE_PARTS = {
    "sensor-card": sensor_card,
    "gobo-screen": gobo_screen,
    "mounted-pinhole": mounted_pinhole,
    "equilateral-prism": equilateral_prism,
    "table-light-stand": table_light_stand,
    "tripod-light-stand": tripod_light_stand,
    "optical-block": optical_block,
    "post-mount": post_mount,
    "gimbal-mount": gimbal_mount,
    "optical-housing": optical_housing,
    "laser-module": laser_module,
    "lamp-housing": lamp_housing,
    "bench-supply": bench_supply,
    "optical-transform-controller": optical_transform_controller,
    "convenience-pot": convenience_pot,
}
