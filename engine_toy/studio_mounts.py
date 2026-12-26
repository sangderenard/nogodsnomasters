"""What the photo studio's lamps and cameras stand on, in the sizes the trade uses.

LAMPS
  light_stand     a three-section stand; every pole ends in the 5/8 in stud, its reversible screw 1/4-20 one way up and
                  3/8-16 the other
  angle_bracket   the tilting bracket between stud and lamp: a 5/8 in socket clamps the stud, a second takes the lamp's
                  own spigot, a toothed joint between them tilts
  on_stand        the two of them under a lamp that stays where it is, the pole under the lamp's spigot

CAMERAS, from the floor up
  camera_tripod   three legs of three sections, a centre column, a 60 mm plate with a 3/8-16 screw
  geared_head     pan, sideways tilt and front tilt, each a worm on a 50-tooth wheel: 7.2 degrees a turn of its knob
  panoramic_mount an indexed rotator, a dovetail rail, a clamp for the camera's plate and a split ring that holds the lens
  wedge_plate     the removable plate: a trapezoidal dovetail, 38.1 mm across, 45 degree sides, a 1/4-20 screw to the camera
The rotator, the head and the tripod's column share one vertical axis, and it passes through the lens's entrance pupil
(the camera's `camera-pupil` part, which is the eye the house looks through): a pan turns the view without moving the eye.

THE 1-1/8 in STUD is not used. PUBLISHED has the weights and ratings; `loads` adds them up. The two big gridded boxes,
over and under the table, weigh 6.4 and 7.7 kg with their heads and neither is on a pole (a boom's receiver, a cradle);
the lamps that are on poles weigh 4.2 to 4.4 kg against 9 kg for a 5/8 in stand. The paper backdrop hangs on the wall. A
full 140 in roll on two poles would be 11.8 kg each: that is the load that would ask for the larger size, or for more
than these stands.
"""
from __future__ import annotations

import math

import numpy as np

import connector_bin as cbin
import fasteners
from light_table_parts import ALUMINIUM_KG_M3, STEEL_KG_M3, _contact, _machine, _port
from light_table_scene import Placement
from machines import MachineLine

INCH, POUND = .0254, .45359237
UP, DOWN = (0., 1., 0.), (0., -1., 0.)
X, Y, Z = np.eye(3)

#: value, where it was read (retailers' pages and search summaries of makers' pages, 2026-12-25)
PUBLISHED = {
    "stand_load_kg": (9., "Manfrotto 1004BAC, 5/8 in stud with 1/4 and 3/8 in thread: manfrotto.com, adorama.com"),
    "stand_kg": (2.4, "Manfrotto 1004BAC: manfrotto.com UK (retailers give 2.15 to 3)"),
    "bracket_load_kg": (20 * POUND, "Impact TL-SA and Westcott 2198 tilting brackets, 5/8 in receiver: bhphotovideo.com"),
    "monolight_kg": (3., "Profoto D2 500, a body of our monolight's size: profoto.com"),
    "fresnel_kg": (4.2, "hot_light_parts.fresnel's own lamphouse mass"),
    "softbox_small": ((2 * 3 * .3048 ** 2, 1.5), "Profoto RFi 2x3 ft, (m2, kg): profoto.com"),
    "softbox_large": ((.9 * 1.2, 2.4), "Profoto RFi 3x4 ft, (m2, kg): profoto.com"),
    "grid_kg_m2": (.2, "assumed: coated black nylon"),
    "paper_roll": ((107 * INCH * 12 * .9144, 16 * POUND), "107 in x 12 yd seamless, (m2, kg): bhphotovideo.com answer"),
    "paper_roll_wide_kg": (52 * POUND, "140 in x 100 ft seamless: bhphotovideo.com answer"),
    "head_load_kg": (5., "Manfrotto 410 geared head: 1.22 kg, 130 mm high, 60 mm base, -30/+90 front, 90/30 side, "
                         "7.2 degrees a turn: manfrotto.com, digitalcameraworld.com"),
    "head_kg": (1.22, "Manfrotto 410"),
    "tripod_kg": (2.5, "Manfrotto MT055XPRO3: legs 30, 26, 22.5 mm at 25 degrees, 28 mm column, 60 mm plate, 1.40 m "
                       "without its column, 1.70 m with: manfrotto.com, digitalcamerawarehouse.com.au"),
    "camera_kg": (2., "assumed: a full-frame body and a short zoom"),
    "dovetail": ((1.5 * INCH, 45.), "1.5 in and 45 degrees: Really Right Stuff's dovetail, reallyrightstuff.com; makers "
                                    "differ by a few tenths"),
}


def published(key):
    return PUBLISHED[key][0]


#: the 5/8 in stud: its diameter, and its length above the shoulder (this workspace's lamp spigots are the same length)
STUD_D, STUD_L, STUD_SCREW = 5 / 8 * INCH, .048, .008
STUD_THREADS = ("1/4-20", "3/8-16")
#: the lamps' own spigots seat on a 12 mm shoulder (flash_parts.monolight, hot_light_parts.fresnel)
SPIGOT_SHOULDER = .012
SOCKET_BORE_R, SOCKET_R, SOCKET_DEPTH = .0085, .014, .058     # light_modifiers.boom_bracket's receiver
#: the angle bracket: its lower socket's rim to its tilt axis, and on to the upper socket's rim
BRACKET_PIVOT, BRACKET_HEIGHT = .080, .160
#: the plate and its clamp: the dovetail's height, the part of it that slopes, the neck over it
DOVETAIL_W = published("dovetail")[0]
DOVETAIL_H, DOVETAIL_SLOPE, NECK_H = .005, .0025, .005
PLATE_H = DOVETAIL_H + NECK_H
CLAMP_FLOOR, JAW_GAP = .007, .0002
ROTATOR_H = .022
HEAD_H = .130
WHEEL_TEETH, GEAR_MODULE, WORM_PITCH_R = 50, .0008, .005
WHEEL_PITCH_R = .5 * WHEEL_TEETH * GEAR_MODULE
DEG_PER_TURN = 360. / WHEEL_TEETH                             # a single-start worm moves one tooth a turn
#: from the camera's underside down to the tripod's plate
CAMERA_STACK = PLATE_H + CLAMP_FLOOR + PLATE_H + CLAMP_FLOOR + ROTATOR_H + HEAD_H

LEG_DEG = 25.


def _turned(identity, at, axis, profile, material, density=ALUMINIUM_KG_M3, segments=40, **attrs):
    """A lathe part that weighs what its section does."""
    ring = [*profile, profile[0]]
    volume = abs(sum((a[0] - b[0]) * (a[1] ** 2 + a[1] * b[1] + b[1] ** 2) for a, b in zip(ring, ring[1:]))) * math.pi / 3
    attrs.setdefault("role", "structure")
    return cbin._lathe(identity, at, axis, [list(map(float, q)) for q in profile], material, segments=segments,
                       mass_kg=volume * density, **attrs)


def _bar(identity, low, high, material, density=ALUMINIUM_KG_M3, **attrs):
    low, high = np.asarray(low, float), np.asarray(high, float)
    attrs.setdefault("role", "structure")
    return cbin._box(identity, .5 * (low + high), (.5 * (high - low)).tolist(), np.eye(3), material,
                     mass_kg=float(np.prod(high - low)) * density, **attrs)


def _drum(identity, at, axis, length, radius, material, density=ALUMINIUM_KG_M3, **attrs):
    c = min(.0006, .2 * radius, .2 * length)
    return _turned(identity, at, axis, [(0, 0), (0, radius - c), (c, radius), (length - c, radius), (length, radius - c),
                                        (length, 0)], material, density, **attrs)


def _grip(identity, at, axis, radius, length, **attrs):
    """A knurled hand knob on its stem."""
    return _turned(identity, at, axis, [(0, 0), (0, .35 * radius), (.3 * length, .35 * radius), (.3 * length, radius),
                                        (.95 * length, radius), (length, .9 * radius), (length, 0)], "black-nylon", 1150.,
                   segments=36, lathe_lobes=[.93 * radius, 0.], **attrs)


def _screw(identity, at, direction, thread, length):
    """A male thread standing `length` out of a face at `at`."""
    d, _ = fasteners.spec(thread)
    return cbin._lathe(identity, at, tuple(-np.asarray(direction, float)), fasteners.thread_profile(thread, length),
                       "steel-plate", role="mount-screw", segments=24, mass_kg=.25 * math.pi * d * d * length * STEEL_KG_M3,
                       thread=thread, length_m=length)


def _joined(machine, first=None):
    first = first or machine.parts[0].identity
    held = {line.b for line in machine.lines}
    machine.lines += [_contact(f"{machine.identity}.holds_{p.identity.removeprefix(machine.identity + '.')}", first, p.identity)
                      for p in machine.parts if p.identity != first and p.identity not in held]
    return machine


def _turn(axis, low, high, action, **more):
    """A joint in part_motion's form, standing at zero."""
    return {"type": "revolute", "axis": [float(v) for v in axis], "limit_deg": [low, high], "value_deg": 0., "action": action,
            **more}


# ---------------------------------------------------------------------------------------------------------------- lamps
def _stud(identity, y):
    """The standard stud on a pole's end, its shoulder's top at height `y`."""
    r, neck = .5 * STUD_D, .5 * STUD_D - .0015
    stud = _turned(identity, (0, y, 0), UP,
                   [(-.006, 0), (-.006, .0125), (0, .0125), (0, r), (.016, r), (.018, neck), (.028, neck), (.030, r),
                    (STUD_L - .001, r), (STUD_L, r - .001), (STUD_L, 0)], "steel-plate", STEEL_KG_M3, role="stand-stud",
                   mount={"stud": "5/8 in", "diameter_m": STUD_D, "length_m": STUD_L, "screw_up": STUD_THREADS[0],
                          "screw_reversed": STUD_THREADS[1]})
    _port(stud, "fixture", "structural-mount", (0, y, 0), UP, r, joint="pinned-clevis", joint_axis=UP, role="fixture-mount")
    return stud


def light_stand(top_m, *, front_deg=0., spread_m=.45):
    """A lamp's stand, its stud's shoulder at `top_m`. One leg goes out toward `front_deg` (a bearing: 0 is +z, 90 is
    +x), under the lamp's overhang, so the lamp's cord comes down between the other two."""
    top, spread = float(top_m), float(spread_m)
    if not (math.isfinite(top) and top >= .2 and .2 <= spread <= .8):
        raise ValueError("A light stand is at least 0.2 m tall and its feet 0.2 to 0.8 m from its pole")
    low = top < .6
    m = _machine("light-stand", "Light stand", "A three-section stand with the 5/8 in stud, 1/4-20 and 3/8-16.")
    name = "light_table.tripod"
    collar_y, hub_y = (.10, .045) if low else (.44, .13)
    ends = [.62 * top] if low else [.45 * top, .72 * top]     # where each lower tube stops
    tubes = [.0150, .0125][:len(ends)]
    mast_r = .010
    hub = _turned(f"{name}.hub", (0, hub_y, 0), UP, [(-.015, 0), (-.015, .020), (.015, .020), (.015, 0)], "black_anodize",
                  column_radius_m=.022)
    m.parts.append(hub)
    front = np.array((math.sin(math.radians(front_deg)), 0., math.cos(math.radians(front_deg))))
    start = hub_y
    for k, (end, r) in enumerate(zip(ends, tubes)):
        m.parts.append(_turned(f"{name}.section_{k}", (0, start, 0), UP,
                               [(0, r - .0015), (0, r), (end - start, r), (end - start, r - .0015)], "aluminium"))
        m.parts.append(_turned(f"{name}.section_{k}_lock", (0, end - .03, 0), UP,
                               [(0, r), (0, .021), (.034, .021), (.034, tubes[k + 1] if k + 1 < len(tubes) else mast_r)],
                               "black-nylon", 1150.))
        m.parts.append(_grip(f"{name}.section_{k}_knob", front * .020 + (0, end - .013, 0), front, .012, .030))
        start = end - .06
    tail = _drum(f"{name}.column_tail", (0, start, 0), UP, .010, mast_r, "black-nylon", 1150.)
    cap = _stud(f"{name}.mast_top", top)
    screw = _screw(f"{name}.column_screw", (0, top + STUD_L, 0), UP, STUD_THREADS[0], STUD_SCREW)
    collar = _turned(f"{name}.collar", (0, collar_y, 0), UP, [(-.015, .015), (-.015, .022), (.015, .022), (.015, .015)],
                     "black-nylon", 1150.)
    m.parts += [tail, cap, screw, collar]
    m.lines.append(MachineLine(f"{name}.mast", tail.identity, cap.identity, constraint="rigid-distance", radius=mast_r,
                               circuit_identity="structure", material="aluminium",
                               attributes={"mass_kg": 2 * math.pi * mast_r * .0015 * (top - start) * ALUMINIUM_KG_M3}))
    foot_r = .010
    for i in range(3):
        a = math.radians(front_deg + 120. * i)
        out = np.array((math.sin(a), 0., math.cos(a)))
        _leg(m, f"{name}.leg_{i}", collar.identity, f"{name}.foot_{i}", out * spread + (0, foot_r, 0), foot_r, .009)
        if not low:
            at = .5 * (out * spread + (0, foot_r + collar_y, 0))
            joint = cbin._box(f"{name}.brace_{i}_joint", at, (.012, .008, .012), np.eye(3), "black-nylon", role="structure")
            m.parts.append(joint)
            m.lines.append(MachineLine(f"{name}.brace_{i}", hub.identity, joint.identity, constraint="rigid-distance",
                                       radius=.006, circuit_identity="structure", material="aluminium"))
    return _joined(m)


def _leg(m, line, above, foot, at, radius, tube):
    tip = cbin._box(foot, at, (radius, radius, radius), np.eye(3), "elastomer", role="structure", mass_kg=.02)
    _port(tip, "contact", "structural-mount", (at[0], 0., at[2]), DOWN, radius, role="ground-anchor")
    m.parts.append(tip)
    m.lines.append(MachineLine(line, above, foot, constraint="rigid-distance", radius=tube, circuit_identity="structure",
                               material="aluminium"))


def angle_bracket():
    """The bracket between a stand's stud and a lamp. Its own origin is the stud's shoulder; it tilts about X, half way
    up, on a joint toothed every 6 degrees that its handle locks."""
    name = "angle-bracket"
    m = _machine(name, "Tilting bracket", "A 5/8 in socket on the stand's stud, a toothed tilt joint, a 5/8 in socket for the lamp.")
    side = (1., 0., 0.)

    def socket(part, mouth, axis):
        return _turned(part, mouth, axis, [(0, SOCKET_BORE_R), (0, SOCKET_R), (SOCKET_DEPTH + .002, SOCKET_R),
                                           (SOCKET_DEPTH + .002, 0), (SOCKET_DEPTH, 0), (SOCKET_DEPTH, SOCKET_BORE_R)],
                       "aluminium", role="spigot-receiver", mount={"takes": "5/8 in spigot", "depth_m": SOCKET_DEPTH})

    def teeth(part, x, toward):
        return _turned(part, (x, BRACKET_PIVOT, 0), (toward, 0, 0), [(0, 0), (0, .019), (.003, .019), (.003, 0)], "steel-plate",
                       STEEL_KG_M3, segments=120, lathe_lobes=[.017, 0.], role="tilt-teeth")

    lower = socket(f"{name}.lower", (0, 0, 0), UP)
    upper = socket(f"{name}.upper", (0, BRACKET_HEIGHT, 0), DOWN)
    upper.attributes["joint"] = _turn(X, -90., 90., "tilt",
                                      origin_offset=[0., BRACKET_PIVOT - BRACKET_HEIGHT, 0.])
    top = SOCKET_DEPTH + .002
    m.parts += [
        lower, upper,
        _bar(f"{name}.lower_cheek", (-.011, top - .004, -.012), (-.003, BRACKET_PIVOT + .012, .012), "aluminium"),
        _bar(f"{name}.upper_cheek", (.003, BRACKET_PIVOT - .012, -.012), (.011, BRACKET_HEIGHT - top + .004, .012), "aluminium"),
        teeth(f"{name}.lower_teeth", -.003, 1.), teeth(f"{name}.upper_teeth", .003, -1.),
        _drum(f"{name}.bolt", (-.017, BRACKET_PIVOT, 0), side, .034, .005, "steel-plate", STEEL_KG_M3),
        _drum(f"{name}.handle_boss", (.011, BRACKET_PIVOT, 0), side, .012, .010, "black-nylon", 1150.),
        _bar(f"{name}.handle", (.016, BRACKET_PIVOT - .055, -.006), (.023, BRACKET_PIVOT, .006), "black-nylon", 1150.),
    ]
    for part, y in (("lower", .030), ("upper", BRACKET_HEIGHT - .030)):
        m.parts.append(_drum(f"{name}.{part}_t_screw", (-SOCKET_BORE_R, y, 0), (-1., 0, 0), .024, .004, "steel-plate", STEEL_KG_M3))
        m.parts.append(_grip(f"{name}.{part}_t_knob", (-SOCKET_BORE_R - .020, y, 0), (-1., 0, 0), .012, .014))
    return _joined(m)


def spigot_seat(lamp):
    """Where a lamp's own spigot seats, in the lamp's frame: under its shoulder."""
    spigot, = (p for p in lamp.parts if p.part_role == "stand-spigot")
    return np.asarray(spigot.position, float) + SPIGOT_SHOULDER * np.asarray(spigot.attributes["lathe_axis"], float)


def on_stand(name, lamp, at, rotation, *, spread_m=.45):
    """The stand and the bracket for `lamp`, which is placed at `at` turned by `rotation` and stays there."""
    turn = np.asarray(rotation, float)
    seat = np.asarray(at, float) + turn @ spigot_seat(lamp)
    front = turn @ Z
    shoulder = float(seat[1]) - BRACKET_HEIGHT
    return [Placement(f"{name}_stand", light_stand(shoulder, front_deg=math.degrees(math.atan2(front[0], front[2])),
                                                   spread_m=spread_m), (float(seat[0]), 0., float(seat[2]))),
            Placement(f"{name}_bracket", angle_bracket(), (float(seat[0]), shoulder, float(seat[2])), rotation)]


# -------------------------------------------------------------------------------------------------------------- cameras
def camera_tripod(top_m, *, front_deg=0.):
    """A tripod whose plate is at `top_m`; a leg toward the bearing `front_deg`. Its column is 0.1 m up."""
    top = float(top_m)
    if not .7 <= top <= 1.55:
        raise ValueError("This tripod's plate stands 0.7 to 1.55 m high")
    m = _machine("camera-tripod", "Camera tripod", "Three legs of three sections, a centre column, a 60 mm plate with a 3/8-16 screw.")
    name = "light_table.tripod"
    spider = top - .135
    hub = _turned(f"{name}.hub", (0, spider, 0), UP, [(-.030, .0142), (-.030, .034), (-.010, .045), (.022, .045), (.035, .024),
                                                      (.035, .0142)], "black_anodize", segments=48)
    tail = _drum(f"{name}.column_tail", (0, spider - .28, 0), UP, .012, .015, "black-nylon", 1150.)
    plate = _turned(f"{name}.mast_top", (0, top, 0), UP, [(-.012, 0), (-.012, .018), (-.008, .030), (0, .030), (0, 0)],
                    "black_anodize", segments=60, role="tripod-plate", mount={"plate_m": .060, "screw_up": "3/8-16"})
    _port(plate, "fixture", "structural-mount", (0, top, 0), UP, .030, joint="pinned-clevis", joint_axis=UP, role="fixture-mount")
    m.parts += [hub, tail, plate, _screw(f"{name}.column_screw", (0, top, 0), UP, "3/8-16", .009)]
    m.lines.append(MachineLine(f"{name}.mast", tail.identity, plate.identity, constraint="rigid-distance", radius=.014,
                               circuit_identity="structure", material="aluminium"))
    front = np.array((math.sin(math.radians(front_deg + 60)), 0., math.cos(math.radians(front_deg + 60))))
    m.parts.append(_grip(f"{name}.column_lock", front * .042 + (0, spider + .006, 0), front, .013, .032))
    foot_r, hip_r = .014, .052
    for i in range(3):
        a = math.radians(front_deg + 120. * i)
        out = np.array((math.sin(a), 0., math.cos(a)))
        across = np.cross(UP, out)
        hip = cbin._box(f"{name}.hip_{i}", out * hip_r + (0, spider, 0), (.018, .018, .016), [across, Y, out], "black_anodize",
                        role="structure", mass_kg=.06)
        m.parts.append(hip)
        foot = out * (hip_r + (spider - foot_r) * math.tan(math.radians(LEG_DEG))) + (0, foot_r, 0)
        start = np.asarray(hip.position, float)
        above = hip.identity
        for k, (share, tube) in enumerate(((.44, .015), (.76, .013))):
            at = start + (foot - start) * share
            lock = cbin._lathe(f"{name}.leg_{i}_lock_{k}", at, (foot - start) / np.linalg.norm(foot - start),
                               [[-.016, 0], [-.016, tube + .003], [.016, tube + .003], [.016, 0]], "black-nylon", role="structure",
                               segments=28, mass_kg=.03)
            m.parts.append(lock)
            m.lines.append(MachineLine(f"{name}.leg_{i}_{k}", above, lock.identity, constraint="rigid-distance", radius=tube,
                                       circuit_identity="structure", material="aluminium"))
            above = lock.identity
        _leg(m, f"{name}.leg_{i}", above, f"{name}.foot_{i}", foot, foot_r, .01125)
    return _joined(m)


def _wheel(identity, centre, axis, **attrs):
    """A 50-tooth worm wheel, module 0.8, 8 mm thick, drawn with its teeth."""
    outer, root = WHEEL_PITCH_R + GEAR_MODULE, WHEEL_PITCH_R - 1.25 * GEAR_MODULE
    at = np.asarray(centre, float) - .004 * np.asarray(axis, float)
    return _turned(identity, at, axis, [(0, 0), (0, outer), (.008, outer), (.008, 0)], "brass", 8500., role="gear",
                   segments=2 * WHEEL_TEETH, lathe_lobes=[root, 0.], lathe_smooth=False,
                   gear={"teeth": WHEEL_TEETH, "module_m": GEAR_MODULE, "pitch_radius_m": WHEEL_PITCH_R})


def _worm(identity, centre, axis):
    """Its worm: threads one tooth's pitch apart, a wheel's and a worm's pitch radius from the wheel's axis."""
    pitch, turns = math.pi * GEAR_MODULE, 6
    root, crest = WORM_PITCH_R - 1.25 * GEAR_MODULE, WORM_PITCH_R + GEAR_MODULE
    half = .5 * turns * pitch
    profile = [(-half, 0), (-half, root)]
    for k in range(turns):
        z = -half + k * pitch
        profile += [(z + .2 * pitch, root), (z + .4 * pitch, crest), (z + .6 * pitch, crest), (z + .8 * pitch, root)]
    return _turned(identity, centre, axis, profile + [(half, root), (half, 0)], "steel-plate", STEEL_KG_M3, role="worm",
                   gear={"starts": 1, "axial_pitch_m": pitch, "pitch_radius_m": WORM_PITCH_R})


def geared_head():
    """A three-way geared head on its 60 mm base; the camera looks along -z, and tilts 90 degrees down or 30 up. The knob of an axis is on that axis's worm,
    and the worm cannot be driven back by the wheel (its lead is flatter than the friction angle), so nothing is locked."""
    name = "geared-head"
    m = _machine(name, "Geared tripod head", "Pan, sideways tilt and front tilt, each a worm and a 50-tooth wheel.")
    reach = WHEEL_PITCH_R + WORM_PITCH_R
    m.parts += [
        _turned(f"{name}.base", (0, 0, 0), UP, [(0, 0), (0, .029), (.001, .030), (.009, .030), (.010, .029), (.010, 0)],
                "black_anodize", segments=60, mount={"takes": "3/8-16"}),
        _wheel(f"{name}.fixed_wheel", (0, .014, 0), UP),
    ]
    pan, roll, tilt = f"{name}.pan", f"{name}.pan.roll", f"{name}.pan.roll.tilt"
    body = _drum(pan, (0, .018, 0), UP, .014, .026, "black_anodize", segments=60, role="structure")
    body.attributes["joint"] = _turn(Y, -180., 180., "pan")
    roll_y, tilt_y, roll_z, tilt_x = .066, .096, -.014, .028
    carrier = _bar(roll, (-.018, .080, -.014), (.018, .110, .014), "black_anodize")
    carrier.attributes["joint"] = _turn(Z, -30., 90., "tilt", parent=pan,
                                        origin_offset=(np.array((0, roll_y, 0)) - carrier.position).tolist())
    top = _bar(tilt, (-.030, .118, -.030), (.036, HEAD_H, .030), "black_anodize", mount={"screw_up": "3/8-16"})
    top.attributes["joint"] = _turn(X, -90., 30., "tilt", parent=roll,
                                    origin_offset=(np.array((0, tilt_y, 0)) - top.position).tolist())
    m.parts += [
        body,
        _worm(f"{pan}.worm_pan", (0, .014, reach), X),
        _bar(f"{pan}.cheek", (-.012, .032, -.002), (.012, .072, .018), "black_anodize"),
        _drum(f"{pan}.axle", (0, roll_y, .002), (0, 0, -1.), .022, .006, "steel-plate", STEEL_KG_M3),
        _worm(f"{pan}.worm_roll", (0, roll_y - reach, roll_z), X),
        carrier,
        _wheel(f"{roll}.wheel", (0, roll_y, roll_z), Z),
        _drum(f"{roll}.axle", (.012, tilt_y, 0), X, .024, .006, "steel-plate", STEEL_KG_M3),
        _worm(f"{roll}.worm_tilt", (tilt_x, tilt_y - reach, 0), Z),
        top,
        _wheel(f"{tilt}.wheel", (tilt_x, tilt_y, 0), X),
        _bar(f"{tilt}.arm", (.0322, tilt_y - .010, -.012), (.036, .118, .012), "black_anodize"),
        _screw(f"{tilt}.screw", (0, HEAD_H, 0), UP, "3/8-16", .008),
    ]
    for owner, axle, at, axis, stem, drives, low, high in (
            (pan, "pan", (0, .014, reach), -X, .030, pan, -180, 180), (pan, "roll", (0, roll_y - reach, roll_z), X, .042, roll, -30, 90),
            (roll, "tilt", (tilt_x, tilt_y - reach, 0), Z, .030, tilt, -90, 30)):
        at, axis = np.asarray(at, float), np.asarray(axis, float)
        m.parts.append(_drum(f"{owner}.shaft_{axle}", at, axis, stem + .006, .0035, "steel-plate", STEEL_KG_M3))
        knob = _grip(f"{owner}.knob_{axle}", at + axis * stem, axis, .015, .024)
        knob.part_role = "gear-knob"
        knob.attributes["joint"] = _turn(axis, low / DEG_PER_TURN * 360., high / DEG_PER_TURN * 360., "turn", parent=owner,
                                         drives=drives, drives_deg_per_turn=DEG_PER_TURN)
        m.parts.append(knob)
    return _joined(m)


def _dovetail(identity, bottom, length, centre_z, material="aluminium", **attrs):
    """A trapezoidal dovetail along z with the neck over it: widest a slope's height above its underside."""
    out = []
    for part, low, high, half, cut in (("", 0., DOVETAIL_H, .5 * DOVETAIL_W, DOVETAIL_SLOPE),
                                       ("_neck", DOVETAIL_H, PLATE_H, .5 * DOVETAIL_W - DOVETAIL_SLOPE, 0.)):
        hh = .5 * (high - low)
        out.append(cbin._keyed(identity + part, (0, bottom + .5 * (low + high), centre_z), Z, -X,
                               [(-.5 * length, half, hh, cut, 0.), (.5 * length, half, hh, cut, 0.)], material,
                               role="dovetail", mass_kg=2 * half * 2 * hh * length * ALUMINIUM_KG_M3, **(attrs if not part else {})))
    return out


def _dovetail_clamp(identity, seat, length, centre_z):
    """The clamp for it, `seat` the height the dovetail's underside rests at: a floor, two jaws over the slopes, a screw."""
    half = .5 * DOVETAIL_W + JAW_GAP
    edge = DOVETAIL_H - DOVETAIL_SLOPE
    z0, z1 = centre_z - .5 * length, centre_z + .5 * length
    parts = [_bar(f"{identity}.floor", (-.027, seat - CLAMP_FLOOR, z0), (.027, seat, z1), "black_anodize")]
    for side, label in ((-1., "fixed"), (1., "moving")):
        inner, outer = sorted((side * half, side * .027))
        parts.append(_bar(f"{identity}.jaw_{label}", (inner, seat, z0), (outer, seat + edge, z1), "black_anodize"))
        tip = half - DOVETAIL_SLOPE                      # the lip's top edge, over the slope
        parts.append(cbin._keyed(f"{identity}.jaw_{label}_lip", (side * .5 * (tip + .027), seat + edge + DOVETAIL_SLOPE, centre_z),
                                 Z, -X, [(z, .5 * (.027 - tip), DOVETAIL_SLOPE, 0., DOVETAIL_SLOPE)
                                         for z in (-.5 * length, .5 * length)], "black_anodize", role="structure"))
    parts += [_drum(f"{identity}.screw", (-.027, seat - .5 * CLAMP_FLOOR, centre_z), (-1., 0, 0), .010, .003, "steel-plate", STEEL_KG_M3),
              _grip(f"{identity}.knob", (-.030, seat - .5 * CLAMP_FLOOR, centre_z), (-1., 0, 0), .010, .018)]
    return parts


def camera_seat(camera):
    """The camera's own numbers that its mount is made to, in its frame: its underside, its pupil's z, its lens's barrel."""
    low = min(p.position[1] - p.half_extent_m[1] for p in camera.parts if p.identity.endswith(".body"))
    pupil, = (p for p in camera.parts if p.part_role == "camera-pupil")
    lens, = (p for p in camera.parts if p.part_role == "camera-lens")
    if abs(pupil.position[0]) > 1e-9 or abs(pupil.position[1]) > 1e-9:
        raise ValueError("The camera's pupil is not on its lens's axis")
    front = max(z for z, _ in lens.attributes["lathe_profile_m"])
    radius = next(r for z, r in reversed(lens.attributes["lathe_profile_m"]) if r > 0)
    return {"underside": float(low), "pupil_z": float(pupil.position[2]), "lens_front_z": float(lens.position[2]) - front,
            "lens_radius": float(radius)}


def panoramic_mount(camera):
    """The mount under `camera`, in the camera's own frame, so both are placed alike. The rotator's axis is the vertical
    through the pupil; the split ring holds the lens's barrel behind its front rim, the clamp behind it the camera's plate."""
    seat = camera_seat(camera)
    axis_z, r = seat["pupil_z"], seat["lens_radius"]
    name = "panoramic-mount"
    m = _machine(name, "Panoramic mount", "An indexed rotator under the entrance pupil, a dovetail rail, a plate clamp and a lens clamp.")
    plate_low = seat["underside"] - PLATE_H
    rail_top = plate_low - CLAMP_FLOOR
    rail_low = rail_top - PLATE_H
    turntable = rail_low - CLAMP_FLOOR
    base = turntable - ROTATOR_H
    clicks = 24
    rotator = _drum(f"{name}.turn", (0, turntable - .010, axis_z), UP, .010, .030, "black_anodize", segments=72,
                    index={"stops": clicks, "step_deg": 360. / clicks})
    rotator.attributes["joint"] = _turn(Y, -180., 180., "pan")
    m.parts += [
        _turned(f"{name}.base", (0, base, axis_z), UP, [(0, 0), (0, .030), (.0115, .030), (.0115, 0)], "aluminium", segments=72,
                mount={"takes": "3/8-16"}),
        _grip(f"{name}.base_lock", (-.029, base + .006, axis_z), (-1., 0, 0), .006, .018), rotator]
    m.parts += _dovetail_clamp(f"{name}.turn.rail_clamp", rail_low, .040, axis_z)
    ring_z = seat["lens_front_z"] + .026                        # behind the front rim
    rail_front, rail_back = axis_z - .022, .032
    m.parts += _dovetail(f"{name}.turn.rail", rail_low, rail_back - rail_front, .5 * (rail_front + rail_back),
                         scale={"zero": "entrance pupil over the axis", "camera_m": -axis_z})
    m.parts += _dovetail_clamp(f"{name}.turn.plate_clamp", plate_low, .044, 0.)
    # the lens clamp: a felt-lined split ring on a foot that slides on the rail
    half, liner, outer = .010, .0005, r + .0085
    m.parts += [
        _turned(f"{name}.turn.lens_ring", (0, 0, ring_z - half), Z, [(0, r + liner), (0, outer), (2 * half, outer), (2 * half, r + liner)],
                "aluminium", segments=96, role="lens-clamp", mount={"holds_radius_m": r}),
        _turned(f"{name}.turn.lens_liner", (0, 0, ring_z - half), Z, [(0, r), (0, r + liner), (2 * half, r + liner), (2 * half, r)],
                "black_felt", 200., segments=96, role="lens-clamp"),
        _bar(f"{name}.turn.lens_foot", (-.012, rail_top, ring_z - half), (.012, -outer + .001, ring_z + half), "aluminium"),
        fasteners.fastener(f"{name}.turn.lens_foot_screw", (.012, rail_top + .006, ring_z), (1., 0, 0), thread="M4", head="socket",
                           drive="hex-socket"),
    ]
    for side, label in ((-1., "left"), (1., "right")):
        x0, x1 = sorted((side * (outer - .0015), side * (outer + .010)))
        m.parts += [_bar(f"{name}.turn.lens_lug_{label}_low", (x0, -.008, ring_z - .007), (x1, -.0005, ring_z + .007), "aluminium"),
                    _bar(f"{name}.turn.lens_lug_{label}_high", (x0, .0005, ring_z - .007), (x1, .008, ring_z + .007), "aluminium")]
    m.parts += [_grip(f"{name}.turn.lens_clamp_knob", (-outer - .005, .008, ring_z), UP, .007, .014),
                fasteners.fastener(f"{name}.turn.lens_hinge", (outer + .005, .008, ring_z), UP, thread="M4", head="socket",
                                   drive="hex-socket")]
    return _joined(m)


def wedge_plate(camera):
    """The camera's own plate, in the camera's frame: it stays on the camera and slides out of the clamp with it."""
    seat = camera_seat(camera)
    name, low, length = "wedge-plate", seat["underside"] - PLATE_H, .050
    m = _machine(name, "Camera wedge plate", "A trapezoidal dovetail plate, screwed to the camera's 1/4-20 socket.")
    m.parts += _dovetail(f"{name}.dovetail", low, length, 0.)
    m.parts[0].attributes["joint"] = {"type": "prismatic", "axis": [0., 0., 1.], "limit_m": [0., length], "value_m": 0., "action": "slide"}
    # the screw's head is let into the plate's underside: 5.5 mm of thread stands up into the camera
    m.parts += [_turned(f"{name}.dovetail.screw_head", (0, low, 0), UP, [(0, 0), (0, .0065), (.003, .0065), (.003, 0)], "steel-plate",
                        STEEL_KG_M3),
                _screw(f"{name}.dovetail.screw", (0, seat["underside"], 0), UP, "1/4-20", .0050)]
    return _joined(m)


def on_tripod(name, camera, at, rotation, *, leg_deg=0.):
    """All that `camera` stands on, the camera being placed at `at` turned by `rotation` and staying there: the tripod's
    axis is under its pupil. `leg_deg`: how far a leg is turned from straight ahead."""
    turn = np.eye(3) if rotation is None else np.asarray(rotation, float)
    seat = camera_seat(camera)
    under = np.asarray(at, float) + turn @ np.array((0., seat["underside"] - CAMERA_STACK, seat["pupil_z"]))
    ahead = turn @ -Z
    bearing = math.degrees(math.atan2(ahead[0], ahead[2]))
    place = (float(under[0]), float(under[1]), float(under[2]))
    return [Placement(f"{name}_tripod", camera_tripod(place[1], front_deg=bearing + leg_deg), (place[0], 0., place[2])),
            Placement(f"{name}_geared_head", geared_head(), place, rotation),
            Placement(f"{name}_panorama", panoramic_mount(camera), tuple(at), rotation),
            Placement(f"{name}_plate", wedge_plate(camera), tuple(at), rotation)]


# ---------------------------------------------------------------------------------------------------------------- loads
def softbox_kg(size, depth_m=None, grid_cell=None, grid_depth=.05):
    """A softbox's weight from two published ones (straight between and beyond them), and its fabric grid's."""
    (a0, m0), (a1, m1) = published("softbox_small"), published("softbox_large")
    width, height = size
    mass = m0 + (width * height - a0) * (m1 - m0) / (a1 - a0)
    if grid_cell:
        nx, ny = int(width / grid_cell), int(height / grid_cell)
        mass += ((nx + 1) * height + (ny + 1) * width) * grid_depth * published("grid_kg_m2")
    return mass


def loads():
    """What each lamp weighs, what holds it, and how far ahead of its pole its softbox hangs."""
    import flash_parts
    import light_modifiers

    ahead = light_modifiers.RING_Z - spigot_seat(flash_parts.monolight())[2]
    head = published("monolight_kg")
    rows = {"key_left": ("pole", published("fresnel_kg"), 0., 0.), "key_right": ("pole", published("fresnel_kg"), 0., 0.),
            "background": ("pole", published("fresnel_kg"), 0., 0.)}
    for name, on, size, depth, cell, grid in (
            ("fill", "pole", (.75, .52), .24, .095, .05), ("kicker_left", "pole", (.34, .81), .25, .075, .06),
            ("kicker_right", "pole", (.34, .81), .25, .075, .06), ("ceiling_fixture", "boom", (1.50, .96), .34, .09, .05),
            ("underlight", "cradle", (1.98, 1.02), .42, .075, .06)):
        rows[name] = (on, head, softbox_kg(size, depth, cell, grid), ahead + depth)
    return {name: {"on": on, "head_kg": lamp, "box_kg": box, "total_kg": lamp + box, "box_ahead_m": out}
            for name, (on, lamp, box, out) in rows.items()}
