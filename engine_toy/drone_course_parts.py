"""The Gemini drone's serviceable airframe and the fixtures of its agility course."""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, sin, sqrt, tau

import numpy as np

import avatar_drone
from battery_cells import Battery
import connector_bin as cbin
import lab_instrument
import led_parts
import print_labels
from light_modifiers import _panel
from light_table_parts import _contact, _machine
from machines import MachineLine, MachinePart


DRONE_ID = "agility-drone"
COURSE_ID = "drone-agility-course"
CONSOLE_ID = "drone-course-console"
UP = np.array((0.0, 1.0, 0.0))
FORWARD = np.array((0.0, 0.0, 1.0))
ACROSS = np.array((1.0, 0.0, 0.0))

START = (0.0, 1.45, 0.0)
LAUNCH_PAD_Y = 0.032
FINISH = (0.0, 0.04, 25.5)
COURSE_FLOOR = (-7.0, 7.0, -3.5, 29.0)
SAMPLE_SITE = (3.8, 0.34, 12.3)
SAMPLE_PORT = (0.0, -0.131, 0.208)
SAMPLE_TANK_LITRES = 0.17
RESERVE_TANK_LITRES = 0.060

HATCH_HINGE = (-0.080, -0.095, -0.177)
HATCH_AXIS = (0.0, 1.0, 0.0)
HATCH_OPEN_DEG = 95.0
HATCH_PARTS = ("service_hatch", "service_hatch_latch", "service_hatch_handle")
_HATCH_Y = (-0.151, -0.039)
_HATCH_ANGLE = 0.43
_CARD_CENTER = (0.0, -0.095, -0.158)
_POWER_PACK = Battery("drone-flight-pack", "lfp-32700", 4)
_MAX_CHARGE_A, _MAX_DISCHARGE_A = 2.0, 24.0

LANDING_STROKE = 0.115
LANDING_NAMES = ("front", "rear_left", "rear_right")
_LANDING_Y = -0.107
_LEG_MOUNT_RADIUS = 0.122
_PAD_ALONG, _PAD_RISE, _PAD_DEPTH = 0.145, 0.006, 0.018
_DOCK_CONTACTS = (("plus", -.008, "gold-plate"), ("return", .008, "tinned-copper"))
_LEG_DIRECTIONS = ((0.0, 0.0, 1.0), (-sqrt(3) / 2, 0.0, -0.5), (sqrt(3) / 2, 0.0, -0.5))
LANDING_AXES = tuple(tuple(0.40 * np.asarray(radial) - sqrt(0.84) * UP) for radial in _LEG_DIRECTIONS)
LANDING_PARTS = (
    ("leg_front_shaft", "leg_front_pad", *(f"leg_front_charge_{name}" for name, _, _ in _DOCK_CONTACTS)),
    ("leg_rear_left_shaft", "leg_rear_left_pad"),
    ("leg_rear_right_shaft", "leg_rear_right_pad"),
)
LANDING_RETRACTED_BOTTOM = _LANDING_Y + _PAD_ALONG * LANDING_AXES[0][1] + _PAD_RISE - _PAD_DEPTH
CONSOLE_FIELDS = ("arm", "hold", "hatch", "landing_gear", "sample", "fuel", "reset")


@dataclass(frozen=True)
class Gate:
    center: tuple[float, float, float]
    half_width: float
    half_height: float


COURSE_GATES = (
    Gate((0.0, 1.30, 4.0), 0.90, 0.72),
    Gate((2.25, 1.95, 7.0), 0.76, 0.70),
    Gate((3.8, 1.30, 11.0), 0.86, 0.67),
    Gate((-1.2, 2.30, 15.0), 0.76, 0.73),
    Gate((-3.7, 1.45, 18.0), 0.78, 0.70),
    Gate((0.0, 1.75, 22.0), 0.86, 0.70),
)


def gate_records():
    """Centers, forward-facing unit normals, and clear opening half extents."""
    previous = np.asarray(START, dtype=float)
    records = []
    for gate in COURSE_GATES:
        center = np.asarray(gate.center, dtype=float)
        normal = center - previous
        normal[1] = 0.0
        normal /= np.linalg.norm(normal)
        records.append((*gate.center, *map(float, normal), gate.half_width, gate.half_height))
        previous = center
    return tuple(records)


def battery_spec():
    """Installed battery's Wh, nominal bus volts and maximum charging amps."""
    return _POWER_PACK.nominal_v * _POWER_PACK.capacity_ah, _POWER_PACK.nominal_v, _MAX_CHARGE_A


def _mount(machine, parts, host):
    for part in parts:
        machine.parts.append(part)
        leaf = part.identity.removeprefix(machine.identity + ".")
        machine.lines.append(_contact(f"{machine.identity}.fixed_{leaf}", host, part.identity))


def _lower_shell(identity, rise):
    """Keep the original sphere around an actual open rear service bay."""
    radius = avatar_drone.RADIUS
    low, high = _HATCH_Y
    shell_top = -radius * cos(np.pi * 0.47)

    def R(y):
        return sqrt(radius * radius - y * y)

    material = "black_matte_paint"
    common = dict(role="drone-hull", physical_material="stainless-steel",
                  game_hit_zone="core", game_damage_weight=1.0)
    parts = [
        cbin._lathe(f"{identity}.hull_lower", rise, UP,
                    [(float(y), R(y)) for y in np.linspace(-radius * cos(0.08), low, 9)],
                    material, segments=48, **common),
        cbin._lathe(f"{identity}.hull_service_header", rise, UP,
                    [(float(y), R(y)) for y in np.linspace(high, shell_top, 4)],
                    material, segments=48, **common),
    ]

    def point(angle, y):
        return rise + (R(y) * sin(angle), y, -R(y) * cos(angle))

    angles = np.linspace(_HATCH_ANGLE, tau - _HATCH_ANGLE, 33)
    levels = np.linspace(low, high, 5)
    for row, (bottom, top) in enumerate(zip(levels, levels[1:])):
        for panel, (a, b) in enumerate(zip(angles, angles[1:])):
            corners = np.asarray((point(a, bottom), point(b, bottom), point(b, top), point(a, top)))
            sheet = _panel(f"{identity}.hull_skin_{row}_{panel}", *corners, material, **common)
            side, diagonal, top_side = corners[1:] - corners[0]
            area = .5 * (np.linalg.norm(np.cross(side, diagonal)) + np.linalg.norm(np.cross(diagonal, top_side)))
            sheet.mass_kg = float(area * sheet.attributes["panel_thickness_m"] * 8000.0)
            parts.append(sheet)
    return parts


def _hatch(identity, rise):
    p = lambda suffix: f"{identity}.{suffix}"
    hinge = rise + HATCH_HINGE
    center = rise + (0.0, -0.095, -0.194)
    # The press-formed lid follows the rear shell's curve in plan and clears its jamb as it opens.
    lid = MachinePart(p("service_hatch"), "structural-member", tuple(center), (0.082, 0.056, 0.021),
                      mass_kg=0.065, material="stainless-steel", part_role="service-hatch",
                      attributes={"shape": "folded-sheet", "sheet_axis": list(UP),
                                  "sheet_u": list(ACROSS), "sheet_v": list(FORWARD),
                                  "sheet_path_m": [(-.082, .016), (-.058, .004), (-.028, -.003),
                                                   (.028, -.003), (.058, .004), (.082, .016)],
                                  "sheet_half_length_m": 0.056, "sheet_thickness_m": 0.003,
                                  "joint": {"type": "revolute", "axis": HATCH_AXIS,
                                            "origin_offset": list(hinge - center),
                                            "limit_deg": [0.0, HATCH_OPEN_DEG], "action": "hatch"}})
    return [
        lid,
        cbin._box(p("service_hatch_latch"), rise + (0.060, -0.090, -0.195),
                  (.011, .014, .006), np.eye(3), "black_anodize", role="hatch-latch"),
        cbin._tube(p("service_hatch_handle"), [rise + pt for pt in ((.018, -.109, -.197),
                   (.018, -.109, -.211), (.044, -.109, -.211), (.044, -.109, -.197))],
                   .003, "nickel-plate", role="hatch-handle"),
        cbin._lathe(p("service_hatch_pin"), hinge - 0.062 * UP, UP,
                    [(0., .003), (.124, .003)], "nickel-plate", role="hinge-pin", segments=12),
        cbin._box(p("service_hatch_receiver"), rise + (.074, -.090, -.167),
                  (.007, .015, .010), np.eye(3), "stainless-steel", role="hatch-strike"),
    ]


def _landing_legs(identity, rise):
    for name, radial, vector in zip(LANDING_NAMES, _LEG_DIRECTIONS, LANDING_AXES):
        axis = np.asarray(vector)
        root = rise + _LEG_MOUNT_RADIUS * np.asarray(radial) + _LANDING_Y * UP
        key = f"{identity}.leg_{name}"
        yield cbin._lathe(f"{key}_mount", root, axis, [(0., .016), (.015, .016), (.021, .013)],
                         "black_anodize", role="landing-leg-mount", segments=20)
        yield cbin._lathe(f"{key}_sleeve", root + .016 * axis, axis,
                         [(0., .0125), (.126, .0125), (.132, .010), (.132, .0065), (0., .0065)],
                         "black_anodize", role="landing-leg-cylinder", segments=20)
        yield cbin._lathe(f"{key}_shaft", root + .013 * axis, axis,
                         [(0., .006), (.124, .006), (.131, .007)], "nickel-plate",
                         role="landing-leg-sliding-rod", segments=16,
                         joint={"type": "prismatic", "axis": vector,
                                "limit_m": [0.0, LANDING_STROKE], "action": "landing_gear"})
        pad_at = root + _PAD_ALONG * axis + _PAD_RISE * UP
        yield cbin._lathe(f"{key}_pad", pad_at, -UP,
                         [(0., .009), (.009, .020), (.016, .020), (_PAD_DEPTH, .015)],
                         "elastomer", role="landing-foot", segments=20)
        if name == "front":
            for terminal, offset, material in _DOCK_CONTACTS:
                at = pad_at + offset * FORWARD - (_PAD_DEPTH - .0007) * UP
                yield cbin._lathe(f"{key}_charge_{terminal}", at, -UP,
                                 [(0., 0.), (0., .0038), (.0007, .0038), (.0007, 0.)],
                                 material, role="charging-shoe-contact", segments=16, terminal=terminal)


def _internals(identity, rise):
    p = lambda suffix: f"{identity}.{suffix}"
    tank = cbin._lathe(p("sample_tank"), rise + (-.063, -.064, -.078), UP,
                       [(0., .025), (.008, .035), (.064, .035), (.073, .022), (.073, 0.)],
                       "clear-glass", role="sample-tank", segments=24)
    tank.fluid = "water"
    tank.fluid_volume_l = SAMPLE_TANK_LITRES
    parts = [
        tank,
        cbin._lathe(p("sample_tank_cap"), rise + (-.063, .009, -.078), UP,
                    [(0., .020), (.008, .020), (.012, .013)], "stainless-steel", role="tank-cap", segments=24),
        cbin._box(p("sampler_pump"), rise + (0., -.113, .004), (.025, .021, .038),
                  np.eye(3), "black_anodize", role="sample-pump"),
        cbin._lathe(p("sampler_intake"), rise + SAMPLE_PORT - .016 * FORWARD, FORWARD,
                    [(0., .014), (.014, .014), (.016, .011), (.016, .006), (0., .006)],
                    "stainless-steel", role="sampler-intake", segments=20),
        cbin._tube(p("sampler_feed"), [rise + pt for pt in ((0., -.131, .192), (0., -.128, .082),
                   (0., -.114, .041), (0., -.113, .030))], .006, "pvc-pipe-black", role="sample-line"),
        cbin._tube(p("sample_tank_fill"), [rise + pt for pt in ((0., -.108, -.031), (-.045, -.035, -.041),
                   (-.063, .027, -.078), (-.063, .020, -.078))], .004,
                   "pvc-pipe-black", role="sample-line"),
    ]
    parts.append(cbin._box(p("reserve_manifold"), rise + (-.044, -.076, .021), (.014, .010, .030),
                           np.eye(3), "brass", role="propellant-manifold"))
    for index, y in enumerate((-.036, .008, .052), 1):
        base = rise + (-.153, y, .013)
        tank = cbin._lathe(p(f"reserve_tank_{index}"), base, ACROSS,
                           [(0., 0.), (.004, .012), (.009, .018), (.067, .018), (.073, .013), (.077, .006)],
                           "stainless-steel", role="propellant-tank", segments=20,
                           tank_index=index - 1, capacity_l=RESERVE_TANK_LITRES)
        parts += [
            tank,
            cbin._tube(p(f"reserve_feed_{index}"),
                       (base + .077 * ACROSS, rise + (-.059, y, .013),
                        rise + (-.055, -.074, -.002 + .016 * index)),
                       .0035, "tinned-copper", role="propellant-feed"),
        ]
    return parts


def _view_heads(identity, rise):
    mounts = (
        ("left", (-.205, .042, 0.), (-1., 0., 0.)),
        ("right", (.205, .042, 0.), (1., 0., 0.)),
        ("rear", (0., .065, -.199), (0., 0., -1.)),
        ("high", (0., .198, .083), (0., .922, .387)),
        ("low", (0., -.194, .081), (0., -.923, .385)),
    )
    for slot, (name, point, axis) in enumerate(mounts, 1):
        at = rise + point
        direction = np.asarray(axis) / np.linalg.norm(axis)
        prefix = f"{identity}.camera_{name}"
        yield cbin._lathe(f"{prefix}_bezel", at - .006 * direction, direction,
                         [(0., .020), (.012, .020), (.016, .014), (.016, .011)],
                         "black_anodize", role="camera-bezel", segments=20)
        yield cbin._lathe(f"{prefix}_lens", at + .006 * direction, direction,
                         [(0., .010), (.004, .010), (.007, .006), (.008, 0.)],
                         "clear-glass", role="camera-lens", segments=20,
                         camera_index=slot, camera_forward=list(direction))


def _battery(identity, rise, landings):
    p = lambda suffix: f"{identity}.{suffix}"
    wh, nominal, charge_a = battery_spec()
    terminals = tuple(rise + (x, .038, -.032) for x in (.068, .104))
    support = cbin._box(p("power_pack"), rise + (.086, .001, .007), (.039, .005, .047),
                        np.eye(3), "black_anodize", role="battery-pack",
                        battery_pack={"model": _POWER_PACK.name, "battery": _POWER_PACK.name,
                                      "cell": _POWER_PACK.cell, "series": _POWER_PACK.series,
                                      "parallel": _POWER_PACK.parallel, "wh": wh, "nominal_v": nominal,
                                      "capacity_ah": _POWER_PACK.capacity_ah,
                                      "chemistry": _POWER_PACK.spec.chemistry,
                                      "charge_a": charge_a, "breaker_a": _MAX_DISCHARGE_A})
    parts = [support]
    for k, (x, y) in enumerate(((.068, .022), (.104, .022), (.068, .056), (.104, .056)), 1):
        cell = rise + (x, y, -.029)
        parts += [
            cbin._lathe(p(f"lfp_cell_{k}"), cell, FORWARD,
                        [(0., .0148), (.004, .016), (.066, .016), (.070, .0148)],
                        "lfp-sleeve", role="battery-cell", segments=20, mass_kg=_POWER_PACK.spec.mass_kg,
                        battery_cell=_POWER_PACK.cell),
            cbin._lathe(p(f"lfp_cell_{k}_contact"), cell - .001 * FORWARD, FORWARD,
                        [(0., 0.), (0., .012), (.002, .012)],
                        "nickel-plate", role="battery-cell-contact", segments=16),
        ]
    parts.append(cbin._box(p("battery_breaker"), rise + (.085, .037, -.043), (.023, .014, .008),
                           np.eye(3), "black_anodize", role="battery-breaker",
                           rating_a=_MAX_DISCHARGE_A))
    for index, (sign, source, lead) in enumerate(zip(("plus", "return"), terminals,
                                                   ("cable-band-red", "pvc-insulation"))):
        offset = (index - .5) * .0035 * ACROSS
        parts.append(cbin._lathe(p(f"battery_{sign}"), source, -FORWARD,
                                 [(0., .004), (.008, .004), (.010, .003)],
                                 "tinned-copper", role="battery-terminal", segments=12, terminal=sign))
        parts.append(cbin._tube(p(f"battery_{sign}_lead"),
                                (source - .010 * FORWARD, rise + (.055, -.049, -.088) + offset,
                                 rise + (.020, -.069, -.135) + offset, landings[sign]),
                                .0015, lead, role="battery-power-lead"))
    return parts


def _processor(workpiece, card_at, card_id, fitted):
    """Seat a keyed land-grid processor on the fitted workpiece's actual gold contacts."""
    socket, = (part for part in workpiece.job.design.components if part.kind == "cpu-contact-pad"
               and all(pad.face == "top" for pad in part.footprint.pads))
    pads = {int(pad.number): pad for pad in socket.footprint.pads}
    unused = set(workpiece.inspection["pinout"]["optional"])
    active = [pad for number, pad in sorted(pads.items()) if number not in unused]
    # The occupied contacts fit under the square cap. A full unused expansion row, when present,
    # stays outside it because the package is centered on occupied contacts rather than the card.
    xs, ys = (sorted({getattr(pad, axis) for pad in pads.values()}) for axis in ("x", "y"))
    pitch = .001 * min(np.diff(xs).min(), np.diff(ys).min())
    uv = .001 * np.array([(pad.x, pad.y) for pad in active])
    low, high = uv.min(axis=0), uv.max(axis=0)
    middle = (low + high) / 2.0
    half = float(max(high - low) / 2.0 + .26 * pitch)
    across, up, normal = np.asarray(fitted[card_id].attributes["box_axes"], dtype=float)
    center = card_at + (.001 * socket.at[0] + middle[0]) * across + (.001 * socket.at[1] + middle[1]) * up
    cpu_id = f"{card_id}.processor"
    key_cut = pitch * .52
    edge = ((-half + key_cut, -half), (half, -half), (half, half),
            (-half, half), (-half, -half + key_cut))

    def shell(suffix, bounds, depth, thickness, material, role, **attributes):
        coords = [(x / half * bounds, y / half * bounds) for x, y in edge]
        return MachinePart(cpu_id + suffix, "structural-member", tuple(center + depth * normal),
                           (bounds, bounds, thickness / 2.), mass_kg=.007, material=material, part_role=role,
                           attributes={"shape": "panel", "panel_thickness_m": thickness,
                                       "panel_corners_m": [list(x * across + y * up) for x, y in coords],
                                       **attributes})

    parts = [
        shell("", half, .0016, .0018, "black-nylon", "cpu-processor", cpu_package={
            "pitch_mm": pitch * 1000.0, "contacts": len(active), "key": "pad-1 chamfer", "socket": socket.ref,
            "blueprint": workpiece.job.design.name}),
        shell("_lid", half - .0006, .00365, .0025, "nickel-plate", "cpu-heat-spreader"),
        print_labels.decal(f"{cpu_id}_legend", "AUTOPILOT", center + .00494 * normal,
                           -across, normal, .0036, ink="pad-black"),
        cbin._lathe(f"{cpu_id}_pin1", center + (-half + .0022) * across + (-half + .0019) * up + .00491 * normal,
                    normal, [(0., .00068), (.00011, .00068)], "gold-plate", role="cpu-pin-one", segments=12),
    ]
    # Opposed spring fingers seat in the carrier at the board edges. Their pressure lands on the lid sides,
    # leaving the keyed lower corner and the open expansion row visible through the hatch.
    carrier_half = .0005 * workpiece.job.design.width
    for tag, sign in (("left", -1.0), ("right", 1.0)):
        across_offset = sign * across
        parts.append(cbin._tube(f"{cpu_id}_{tag}_retainer", (
            center + carrier_half * across_offset - .004 * up + .0012 * normal,
            center + (carrier_half - .002) * across_offset - .004 * up + .0062 * normal,
            center + (half + .001) * across_offset - .004 * up + .0062 * normal,
            center + (half - .002) * across_offset - .004 * up + .0048 * normal),
            .00085, "stainless-steel", role="cpu-retention-clip", sides=10))

    mates = []
    for pad in active:
        seat = fitted[f"{card_id}.pad_{socket.ref}_{pad.number}_f"]
        contact = cbin._box(f"{cpu_id}_contact_{pad.number}", np.asarray(seat.position) + .00035 * normal,
                            (.00031 * pad.size, .00031 * (pad.h or pad.size), .00035),
                            np.stack((across, up, normal)), "gold-plate", role="cpu-land")
        parts.append(contact)
        mates.append(MachineLine(f"{contact.identity}_mate", contact.identity, seat.identity,
                                 constraint="electrical", radius=.0003, circuit_identity="autopilot-contacts",
                                 attributes={"in_view": False}))
    return parts, mates


def airframe(workpiece, *, identity=DRONE_ID, hover_y=0.0):
    """Fit the completed avionics card, preserving the original drone's flight pods and arms."""
    from drone_course_fabrication import fit

    rise = float(hover_y) * UP
    machine = avatar_drone.drone(identity, hover_y=hover_y)
    shell = _lower_shell(identity, rise)
    machine.parts[0] = shell[0]  # Keep the hull identity to which the host already mounts its parts.
    root = machine.parts[0].identity

    backplate = f"{identity}.thruster_board_bay"
    plate = next(part for part in machine.parts if part.identity == backplate)
    plate.position = tuple(rise + (0.0, -0.095, -0.141))
    plate.half_extent_m = (0.068, 0.052, 0.004)
    forward_camera = next(part for part in machine.parts if part.identity == f"{identity}.optic_lens")
    forward_camera.attributes.update(camera_index=0, camera_forward=list(FORWARD))

    design = workpiece.job.design
    width, height = 0.001 * design.width, 0.001 * design.height
    if not (0.0 < width <= 0.100 and 0.0 < height <= 0.083):
        raise ValueError("The finished avionics card is outside the rear hatch envelope")
    card_at = rise + _CARD_CENTER - 0.5 * width * ACROSS + 0.5 * height * UP
    card_identity = f"{identity}.flight_card"
    card = fit(workpiece, card_identity, tuple(card_at), tuple(ACROSS), tuple(-UP))
    fitted = {part.identity: part for part in card}
    processor, processor_mates = _processor(workpiece, card_at, card_identity, fitted)
    header = fitted[f"{card_identity}.J_PWR"]
    power = {}
    for terminal, net in (("plus", "VCC"), ("return", "GND")):
        pin, = (pin for ref, pin in design.nets[net] if ref == "J_PWR")
        pad = fitted[f"{card_identity}.pad_J_PWR_{pin}_b"]
        point = np.asarray(pad.position)
        point[2] = header.position[2] + header.half_extent_m[2]
        power[terminal] = (pad.identity, point)
    key_x, key_y = workpiece.inspection["key_mm"]
    key_at = card_at + .001 * key_x * ACROSS - .001 * key_y * UP - .001 * FORWARD
    locator = cbin._lathe(f"{identity}.flight_card_locator", key_at, FORWARD,
                         [(0., .00145), (.009, .00145), (.009, .003), (.019, .003)],
                         "nickel-plate", role="card-locating-pin", segments=12)

    _mount(machine, [*shell[1:], *_hatch(identity, rise), *_landing_legs(identity, rise), *_view_heads(identity, rise),
                     *_internals(identity, rise), *_battery(identity, rise, {name: pt for name, (_, pt) in power.items()})], root)
    _mount(machine, [locator, *card], backplate)
    _mount(machine, processor, card_identity)
    machine.lines.extend(processor_mates)
    for terminal, (pad, _) in power.items():
        machine.lines.append(MachineLine(f"{identity}.power_{terminal}", f"{identity}.battery_{terminal}",
                                         pad, constraint="electrical", radius=.0015,
                                         circuit_identity="drone-bus", attributes={"in_view": False}))
        machine.lines.append(MachineLine(f"{identity}.dock_{terminal}", f"{identity}.leg_front_charge_{terminal}",
                                         f"{identity}.battery_{terminal}", constraint="electrical", radius=.0015,
                                         circuit_identity="charging-dock", attributes={"in_view": False}))
    for name, start, end, radius in (("sampler_feed", "sampler_intake", "sampler_pump", .006),
                                      ("sample_tank_fill", "sampler_pump", "sample_tank", .004)):
        machine.lines.append(MachineLine(f"{identity}.{name}_flow", f"{identity}.{start}", f"{identity}.{end}",
                                         radius=radius, circuit_identity="sample-water", attributes={"in_view": False}))
    for index in range(1, 4):
        machine.lines.append(MachineLine(f"{identity}.reserve_{index}_flow", f"{identity}.reserve_tank_{index}",
                                         f"{identity}.reserve_manifold", radius=.0035,
                                         circuit_identity="propellant", attributes={"in_view": False}))
    return machine


def _gate(identity, number, record):
    cx, cy, cz, nx, ny, nz, width, height = record
    center, normal = np.array((cx, cy, cz)), np.array((nx, ny, nz))
    right = np.cross(UP, normal)
    axes = np.stack((right, UP, normal))
    prefix = f"{identity}.gate_{number:02d}"
    rail = .045
    low = cy - height - rail
    ends = (("left", -1.0), ("right", 1.0))
    parts = []
    for side, sign in ends:
        edge = center + sign * (width + rail) * right
        parts += [
            cbin._box(f"{prefix}_{side}", edge, (rail, height, rail), axes, "black_anodize", role="gate-upright"),
            cbin._box(f"{prefix}_{side}_post", edge + (low / 2.0 - cy) * UP,
                      (.028, low / 2.0, .028), axes, "stainless-steel", role="gate-post"),
            cbin._box(f"{prefix}_{side}_foot", edge + (.025 - cy) * UP,
                      (.15, .025, .22), axes, "black_anodize", role="anchored-foot"),
        ]
    for tag, sign in (("sill", -1.0), ("header", 1.0)):
        at = center + sign * (height + rail) * UP
        parts.append(cbin._box(f"{prefix}_{tag}", at, (width + 2.0 * rail, rail, rail), axes,
                               "black_anodize", role="gate-crossbar"))
        for face, direction in (("entry", -1.0), ("exit", 1.0)):
            parts.append(cbin._box(f"{prefix}_{tag}_{face}_strip", at + direction * .047 * normal,
                                   (width, .011, .002), axes, "led-lens-green-off", role="gate-sight-strip"))
    number_at = center + (height + rail) * UP - .050 * normal
    parts.append(print_labels.decal(f"{prefix}_number", f"{number:02d}", number_at, -right, -normal, .037,
                                    ink="pad-white"))
    return parts


def _pad(identity, at, label):
    at = np.asarray(at)
    return [
        cbin._lathe(f"{identity}_deck", at - .025 * UP, UP,
                    [(0., 0.), (0., .65), (.015, .65), (.025, .63), (.025, 0.)],
                    "black_anodize", role="landing-pad", segments=48),
        cbin._lathe(f"{identity}_rim", at, UP, [(0., .57), (0., .608), (.001, .608), (.001, .57)],
                    "cable-band-yellow", role="landing-marking", segments=48),
        print_labels.decal(f"{identity}_label", label, at, ACROSS, UP, .10, ink="pad-white"),
    ]


def _launch_contacts(identity):
    # Concentric deck contacts match the deployed front shoe when it is centered on the dock,
    # regardless of aircraft yaw. They stand only a fraction of a millimetre above the deck.
    nominal = _LEG_MOUNT_RADIUS + (_PAD_ALONG + LANDING_STROKE) * LANDING_AXES[0][2]
    for terminal, offset, material in _DOCK_CONTACTS:
        radius, width = nominal + offset, .004
        yield cbin._lathe(f"{identity}.launch_charge_{terminal}", (0., LAUNCH_PAD_Y, 0.), UP,
                         [(0., radius - width), (0., radius + width),
                          (.0003, radius + width), (.0003, radius - width)],
                         material, role="dock-charging-contact", segments=64, terminal=terminal)


def course(identity=COURSE_ID):
    """The numbered apertures, marked pads and sampler stand on the course floor."""
    machine = _machine(identity, "Drone agility course", "Upright gates, launch and return pads, and a sample stand.")
    root = cbin._box(f"{identity}.launch_anchor", (0., .012, 0.), (.46, .012, .46), np.eye(3),
                     "black_anodize", role="pad-foundation")
    machine.parts.append(root)
    _mount(machine, _pad(f"{identity}.launch", (0., LAUNCH_PAD_Y, 0.), "START"), root.identity)
    _mount(machine, _launch_contacts(identity), f"{identity}.launch_deck")
    _mount(machine, _pad(f"{identity}.finish", FINISH, "LAND"), root.identity)
    for number, record in enumerate(gate_records(), 1):
        _mount(machine, _gate(identity, number, record), root.identity)

    at = np.asarray(SAMPLE_SITE)
    stand = [
        cbin._box(f"{identity}.sample_pedestal", at - .175 * UP, (.16, .165, .16), np.eye(3),
                  "black_anodize", role="sample-stand"),
        cbin._lathe(f"{identity}.sample_cup", at - .021 * UP, UP,
                    [(0., .11), (.038, .11), (.038, .10), (.010, .10), (.010, 0.)],
                    "stainless-steel", role="sample-cup", segments=32),
        cbin._lathe(f"{identity}.sample_surface", at - .006 * UP, UP,
                    [(0., .099), (.002, .099), (.002, 0.)], "water", role="water-sample", segments=32),
        print_labels.decal(f"{identity}.sample_label", "SAMPLE", at + (0., -.073, -.161), -ACROSS,
                           -FORWARD, .030, ink="pad-white"),
    ]
    _mount(machine, stand, root.identity)
    return machine


def console(identity=CONSOLE_ID):
    """The operator's fixed panel with hand contacts for the flight host."""
    machine = _machine(identity, "Drone course control", "Operator push buttons for the airframe and course.")
    frame = np.eye(3)
    face_z, panel_y = .101, 1.015
    panel = cbin._box(f"{identity}.panel", (0., panel_y, .094), (.326, .145, .007), frame,
                      "black_anodize", role="control-panel")
    machine.parts.append(panel)
    _mount(machine, [
        cbin._box(f"{identity}.case", (0., panel_y, -.018), (.328, .147, .109), frame,
                  "black_matte_paint", role="control-enclosure"),
        cbin._box(f"{identity}.post", (0., .435, -.029), (.058, .435, .061), frame,
                  "stainless-steel", role="console-post"),
        cbin._box(f"{identity}.base", (0., .021, -.028), (.289, .021, .235), frame,
                  "black_anodize", role="console-base"),
        print_labels.decal(f"{identity}.title", "FLIGHT CONTROL", (0., 1.101, face_z),
                           ACROSS, FORWARD, .031, ink="pad-white"),
    ], panel.identity)
    labels = ("RUN", "HOLD", "HATCH", "LEGS", "COLLECT", "FUEL", "RESET")
    colours = ("green", "amber", "blue", "amber", "blue", "green", "red")
    for x, field, label, colour in zip(np.linspace(-.265, .265, len(CONSOLE_FIELDS)), CONSOLE_FIELDS, labels, colours):
        key = f"{identity}.button_{field}"
        cap = lab_instrument.push_button(identity, field, float(x), panel_y, face_z, {
            "setting": field, "law_column": field, "control_role": "momentary", "control_label": label,
            "button_spec": {"actuator": "hand", "travel_m": .0015},
            "label_region": {"center_m": [float(x), panel_y - .040, face_z],
                             "half_extent_m": [.040, .012], "normal": list(FORWARD),
                             "tangent": list(ACROSS), "up": list(UP)},
            "led": {"form": "button", "colour": colour}, "light_group": key,
        }, half=(.022, .022, .006))
        cap.material = led_parts.DARK[led_parts.LENS[colour]]
        _mount(machine, [cap], panel.identity)
    return machine
