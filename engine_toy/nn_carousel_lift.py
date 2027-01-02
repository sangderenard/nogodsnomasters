"""What lets the NN carousel's cards be changed: the lever that raises the machine off them, the turntable they stand on, the door
they come out of, and the switches that take the 5 V away first.

The lever turns a crank shaft along one side of the ring, and a tie rod turns another along the other side with it. Each crank's pin
runs in a yoke on the carriage that holds the machine, so it pushes the machine down onto the cards as surely as it lifts it off
them, and a little past upright it rests there by itself. The cards stay in their slots underneath and turn, a bay at a time, until
the one wanted is behind the door. Everything that moves says so with a joint (part_motion).
"""
from __future__ import annotations

import numpy as np

import connector_bin as cbin

X, Y, Z = np.eye(3)
LIFT_M = .020                       # a card is 8 mm into each slot: room to leave the lower one under the raised upper one
LEVER_DEG = 95.                     # the lever's sweep: past upright, against its stop
TURN_DEG = 165.                     # the turntable's stops either way: past this the cables would wind up, and the door reaches the rest
CUT_DEG = 4.                       # the lever's switch has let go by here; the cards' contacts part at about 10
CARRIER_M, RACES_M = .003, .008     # the disc the power ring stands on, and the bearing under it
DOOR = (-.073, .107, .123, .076)    # the opening: its middle, and its half width and height
HINGE_X = -.212
SHAFT_X = (.190, -.172)             # the lever's shaft, and the one the tie rod turns
COLUMNS = tuple((x, z) for x in (-.1615, .1615) for z in (.035, .235))


def raised(lever):
    return LIFT_M * np.sin(np.radians(lever))


def turned(vector, degrees):
    """A vector turned about the upright axis."""
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    x, y, z = vector
    return np.array((c * x + s * z, y, c * z - s * x))


def drape(points_of, length):
    """The points of a hanging run that is `length` long: `points_of` how far it is let out, found by halving."""
    measure = lambda a: np.linalg.norm(np.diff(points_of(a), axis=0), axis=1).sum()
    if measure(0.) > length + 1e-9:
        raise ValueError(f"A cable {1e3 * length:.1f} mm long has {1e3 * measure(0.):.1f} mm to go")
    low, high = 0., .12
    for _ in range(40):
        low, high = (.5 * (low + high), high) if measure(.5 * (low + high)) < length else (low, .5 * (low + high))
    return points_of(low)


def down_the_middle(centre, top, bottom, out, turn, steps=16):
    """A run from a fixed point over the middle to one that turns with the ring: each level of it is turned part of the way, so runs
    beside each other stay so. Its slack stands `out`. Gives the points for an amount let out, and each step's turn."""
    share = np.linspace(0., 1., steps + 1)
    eased = share * share * (3. - 2. * share)

    def points(a):
        return np.array([centre + turned((1. - s) * (top - centre) + s * (bottom - centre) + a * np.sin(np.pi * s) ** 2 * out, turn * e)
                         for s, e in zip(share, eased)])
    return points, turn * .5 * (eased[1:] + eased[:-1])


def _annulus(name, y, inner, outer, thickness, centre, material, role, **attributes):
    part = cbin._box(name, (centre[0], y, centre[2]), (outer, .5 * thickness, outer), np.eye(3), material, role=role)
    part.attributes.update(shape="annulus", annulus_axis=[0., 1., 0.], outer_radius_m=outer, inner_radius_m=inner, thickness_m=thickness,
                           draw_segments=96, **attributes)
    return part


def _rod(name, a, b, radius, material="steel-plate", role="shaft", **attributes):
    a, b = np.asarray(a, float), np.asarray(b, float)
    length = float(np.linalg.norm(b - a))
    return cbin._lathe(name, tuple(a), tuple((b - a) / length), [(0., 0.), (0., radius), (length, radius), (length, 0.)], material, role=role,
                       segments=20, **attributes)


def _bar(name, a, b, half, material="aluminium", role="bracket", **attributes):
    """A flat bar between two points, `half` its half width and half thickness across z."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    along = (b - a) / np.linalg.norm(b - a)
    return cbin._box(name, .5 * (a + b), (.5 * float(np.linalg.norm(b - a)), *half), (along, np.cross(Z, along), Z), material, role=role, **attributes)


def turntable(m, centre, floor, turn, contact, pan):
    """The bearing on the case's floor and the disc on it, with a notch for each bay that a sprung plunger drops into."""
    races = [_annulus(f"{m.identity}.race_fixed", floor + .0015, .094, .112, .003, centre, "steel-plate", "bearing-race"),
             _annulus(f"{m.identity}.race_balls", floor + .004, .100, .106, .002, centre, "steel-plate", "bearing-balls")]
    name = f"{m.identity}.turn"
    around = np.radians(np.arange(0., 360., 1.25))
    rim = [.1475 - .003 * max(0., 1. - abs((np.degrees(a) + 7.5) % 15. - 7.5) / 2.) for a in around]
    y = floor + RACES_M + .5 * CARRIER_M
    loop = lambda radii: [turned((r * np.cos(a), 0., -r * np.sin(a)), turn).tolist() for r, a in zip(radii, around)]
    disc = cbin._box(name, (centre[0], y, centre[2]), (.1475, .5 * CARRIER_M, .1475), np.eye(3), "aluminium", role="turntable",
                     joint={"type": "revolute", "axis": [0., 1., 0.], "limit_deg": [-TURN_DEG, TURN_DEG], "value_deg": turn, "action": "turn",
                            "needs": {"lever_deg": LEVER_DEG}})
    disc.attributes.update(shape="panel", panel_thickness_m=CARRIER_M, panel_corners_m=loop(rim), panel_holes_m=[loop([.070] * len(around))])
    race = _annulus(f"{name}.race", floor + .0065, .094, .112, .003, centre, "steel-plate", "bearing-race")
    plunger = [cbin._box(f"{m.identity}.index", (centre[0], floor + .007, centre[2] - .158), (.006, .007, .006), np.eye(3), "black-nylon", role="index-plunger",
                         positions=24),
               _rod(f"{m.identity}.index_pin", (centre[0], y, centre[2] - .152), (centre[0], y, centre[2] - .1455), .0012)]
    m.parts += [*races, disc, race, *plunger]
    m.lines += [contact(f"{m.identity}.races_held", pan, races[0].identity), contact(f"{m.identity}.balls_low", races[0].identity, races[1].identity),
                contact(f"{m.identity}.balls_high", races[1].identity, race.identity), contact(f"{name}.race_held", race.identity, name),
                contact(f"{m.identity}.index_held", pan, plunger[0].identity), contact(f"{m.identity}.index_pin_held", plunger[0].identity, plunger[1].identity)]
    return name, y + .5 * CARRIER_M


def carriage(m, centre, floor, back, lever, contact, pan):
    """The frame on the machine's back, its four columns, and the cranks that move it. `back`: the machine's, as it is now."""
    lift = raised(lever)
    i = m.identity
    name = f"{i}.lift"
    face = back + .008                                        # its ring stands off the contacts of the machine's slots
    frame = _annulus(name, face - .0015, .130, .1465, .003, centre, "aluminium", "lift-carriage",
                     joint={"type": "prismatic", "axis": [0., 1., 0.], "limit_m": [0., LIFT_M], "value_m": lift, "action": "lift",
                            "driven_by": {"part": f"{i}.lever", "law": "lift = crank * sin(lever)", "crank_m": LIFT_M}})
    parts, moving, fixed = [frame], [], []
    rail = face + .003
    for side in (-1., 1.):
        tag = "left" if side < 0 else "right"
        moving.append(cbin._box(f"{name}.rail_{tag}", (side * .152, rail, .135), (.003, .005, .110), np.eye(3), "aluminium", role="bracket"))
        for k, z in enumerate((.075, .195)):
            moving.append(cbin._box(f"{name}.arm_{tag}{k}", (side * .1365, rail, z), (.0125, .003, .004), np.eye(3), "aluminium", role="bracket"))
    low = rail - lift
    for k, (x, z) in enumerate(COLUMNS):
        fixed += [_rod(f"{i}.column{k}", (x, floor, z), (x, low + LIFT_M + .016, z), .0035, role="guide-column"),
                  cbin._lathe(f"{i}.column{k}_foot", (x, floor, z), (0., 1., 0.), [(0., .0036), (0., .010), (.004, .010), (.004, .0036)], "aluminium", role="bracket")]
        moving.append(cbin._lathe(f"{name}.bushing{k}", (x, rail - .008, z), (0., 1., 0.), [(0., .0036), (0., .0055), (.016, .0055), (.016, .0036)],
                                  "brass", role="bushing"))
    drive = []
    for shaft, at, ends in (("lever", SHAFT_X[0], (-.026, .332)), ("follower", SHAFT_X[1], (-.026, .222))):
        point = lambda angle, radius: np.array((at + radius * np.cos(np.radians(angle)), low + radius * np.sin(np.radians(angle)), 0.))
        joint = {"type": "revolute", "axis": [0., 0., -1.], "limit_deg": [0., LEVER_DEG], "value_deg": lever, "action": "swing",
                 **({"driven_by": {"part": f"{i}.lever", "through": f"{i}.tie"}} if shaft == "follower" else {})}
        drive.append(_rod(f"{i}.{shaft}", (at, low, ends[0]), (at, low, ends[1]), .004, joint=joint, **({"control_role": "lever", "control_label": "LIFT"} if shaft == "lever" else {})))
        middle = np.array((at, low, 0.))
        for k, z in enumerate((.075, .195)):
            pin = point(180. - lever, LIFT_M)
            drive += [_bar(f"{i}.{shaft}_crank{k}", middle + (z + .008) * Z, pin + (z + .008) * Z, (.005, .002), "steel-plate", "crank"),
                      _rod(f"{i}.{shaft}_pin{k}", pin + (z - .003) * Z, pin + (z + .006) * Z, .0043, role="crank-pin")]
            # the yoke: the pin runs under its upper bar on the way up and over its lower one on the way down
            bars = ((.155, .196, .0045, .0085), (.155, .164, -.0045, .0045), (.155, .180, -.0085, -.0045)) if at > 0 else \
                   ((-.201, -.155, .0045, .0085), (-.201, -.197, -.0045, .0045), (-.201, -.180, -.0085, -.0045))
            for j, (x0, x1, y0, y1) in enumerate(bars):
                moving.append(cbin._box(f"{name}.yoke_{shaft}{k}_{j}", (.5 * (x0 + x1), rail + .5 * (y0 + y1), z), (.5 * (x1 - x0), .5 * (y1 - y0), .002), np.eye(3),
                                        "steel-plate", role="yoke"))
        wall = .2155 if at > 0 else -.2155
        for k, z in enumerate((.050, .295) if at > 0 else (.050, .216)):
            for half, up in (("block", -.010), ("cap", .010)):       # it is pushed up as the machine is pulled down
                fixed.append(cbin._box(f"{i}.bearing_{shaft}_{half}{k}", (.5 * (at + wall) - (.002 if at > 0 else -.002), low + up, z), (.5 * abs(wall - at) + .002, .0058, .004),
                                       np.eye(3), "black-nylon", role="bearing-block"))
        elbow = point(-45. - lever, .016)
        drive += [_bar(f"{i}.{shaft}_elbow", middle - .022 * Z, elbow - .022 * Z, (.004, .002), "steel-plate", "crank")]
    a, b = (np.array((at + .016 * np.cos(np.radians(-45. - lever)), low + .016 * np.sin(np.radians(-45. - lever)), -.027)) for at in SHAFT_X)
    drive.append(_bar(f"{i}.tie", a, b, (.004, .0015), "steel-plate", "tie-rod",
                      joint={"type": "revolute", "axis": [0., 0., 1.], "origin_offset": (a - .5 * (a + b)).tolist(), "limit_deg": [0., LEVER_DEG],
                             "value_deg": lever, "action": "swing", "parent": f"{i}.lever"}))
    out = np.array((np.cos(np.radians(-lever)), np.sin(np.radians(-lever)), 0.))
    drive.append(_bar(f"{i}.lever_tab", (SHAFT_X[0], low, .272), np.array((SHAFT_X[0], low, .272)) + .018 * out, (.0015, .004), "steel-plate", "switch-tab"))
    hand = np.array((SHAFT_X[0], low, .340))
    way = np.array((np.cos(np.radians(-90. - lever)), np.sin(np.radians(-90. - lever)), 0.))
    drive += [_rod(f"{i}.lever_hub", hand - .010 * Z, hand + .006 * Z, .011, "aluminium", "lever"),
              _bar(f"{i}.lever_arm", hand + .006 * way, hand + .104 * way, (.006, .003), "aluminium", "lever"),
              _rod(f"{i}.lever_grip", hand + .088 * way + .003 * Z, hand + .088 * way + .020 * Z, .008, "black-nylon", "lever")]
    m.parts += [*parts, *moving, *fixed, *drive]
    m.lines += [contact(f"{p.identity}.held", name, p.identity) for p in moving]
    m.lines += [contact(f"{p.identity}.held", pan, p.identity) for p in fixed]
    m.lines += [contact(f"{p.identity}.held", f"{i}.follower" if ".follower" in p.identity else f"{i}.lever", p.identity)
                for p in drive if p.identity not in (f"{i}.lever", f"{i}.follower")]
    m.lines += [contact(f"{i}.{shaft}_runs{k}", f"{i}.bearing_{shaft}_block{k}", f"{i}.{shaft}") for shaft in ("lever", "follower") for k in (0, 1)]
    return name, low


def door(m, face, panel, opened, contact):
    """A glazed door over the opening in the front, closing on a gasket."""
    i, (x, y, w, h) = m.identity, DOOR
    u, n = turned(X, -opened), turned(Z, -opened)
    hinge = np.array((HINGE_X, 0., face + .0035))
    width, half, stile = x + w + .014 - HINGE_X, h + .013, .016
    at = lambda s, up, out=.005: hinge + s * u + (y + up) * Y + out * n
    axes = (u, Y, n)
    bars = {"door": (.5 * stile, 0., .5 * stile, half), "door_pull_side": (width - .5 * stile, 0., .5 * stile, half),
            "door_top": (.5 * width, half - .5 * stile, .5 * width - stile, .5 * stile), "door_foot": (.5 * width, .5 * stile - half, .5 * width - stile, .5 * stile)}
    leaf = [cbin._box(f"{i}.{key}", at(s, up), (a, b, .005), axes, "black_anodize", role="door-frame") for key, (s, up, a, b) in bars.items()]
    leaf[0].attributes["joint"] = {"type": "revolute", "axis": [0., -1., 0.], "origin_offset": (hinge + y * Y - at(.5 * stile, 0.)).tolist(),
                                   "limit_deg": [0., 110.], "value_deg": opened, "action": "open"}
    leaf += [cbin._box(f"{i}.door_glass", at(.5 * width, 0.), (.5 * width - stile + .002, half - stile + .002, .0015), axes, "clear-glass", role="door-glass"),
             cbin._box(f"{i}.door_latch", at(width - .5 * stile, 0., .015), (.004, .016, .005), axes, "aluminium", role="door-latch"),
             cbin._box(f"{i}.door_striker", at(x + w - .0035 - HINGE_X, -.066, -.006), (.002, .004, .006), axes, "black-nylon", role="switch-striker")]
    seal = [cbin._box(f"{i}.gasket_{key}", (x + a, y + b, face + .00175), (c, d, .00175), np.eye(3), "elastomer", role="gasket", seals=f"{i}.door")
            for key, a, b, c, d in (("top", 0., h + .003, w + .006, .002), ("foot", 0., -h - .003, w + .006, .002), ("hinge", -w - .004, 0., .002, h + .001),
                                    ("latch", w + .004, 0., .002, h + .001))]
    pins = [_rod(f"{i}.hinge{k}", (HINGE_X - .0035, y + up - .010, face + .0035), (HINGE_X - .0035, y + up + .010, face + .0035), .003, role="hinge") for k, up in enumerate((-.060, .060))]
    m.parts += [*leaf, *seal, *pins]
    m.lines += [contact(f"{p.identity}.held", leaf[0].identity, p.identity) for p in leaf[1:]]
    m.lines += [contact(f"{p.identity}.held", panel, p.identity) for p in (*seal, *pins)]
    m.lines += [contact(f"{p.identity}.carries_door", p.identity, leaf[0].identity) for p in pins]


def cutoff(m, centre, half, low, floor, live, contact, pan):
    """The contactor the 5 V passes through, held in by a loop through two switches: one the lever lets go of as it leaves its place,
    one the door does. Either takes the power off the cards before a contact parts."""
    i = m.identity
    loop = [f"{i}.cutoff_lever", f"{i}.cutoff_door"]
    box = cbin._box(f"{i}.cutoff", centre, half, np.eye(3), "black-nylon", role="contactor",
                    contactor={"closed": bool(live), "carries": "5 V to the cards and the machine", "held_in_by": loop})
    lever_at, door_at = np.array((.2055, low + .0105, .272)), np.array((DOOR[0] + DOOR[2] + .007, DOOR[1] - .066, .309))
    switches = [cbin._box(loop[0], lever_at, (.007, .007, .010), np.eye(3), "black-nylon", role="safety-switch", safety_interlock=True, actuated_by=f"{i}.lever_tab", opens_deg=CUT_DEG),
                cbin._box(loop[1], door_at, (.006, .008, .007), np.eye(3), "black-nylon", role="safety-switch", safety_interlock=True, actuated_by=f"{i}.door")]
    plunger = cbin._box(f"{loop[0]}_plunger", lever_at - .008 * Y, (.0015, .001, .0015), np.eye(3), "ptfe", role="switch-plunger")
    y = floor + .004
    way = [[centre + np.array((half[0], -.006, 0.)), (.2085, centre[1] - .006, centre[2]), (.2085, y, centre[2] + .010), (.2085, y, .285), (.2085, lever_at[1], .285), lever_at + .010 * Z + .003 * X],
           [lever_at + .010 * Z - .0035 * X, (.202, lever_at[1], .2875), (.202, y, .2875), (.202, y, .300), (door_at[0], y, .300), (door_at[0], door_at[1] - .008, .306)],
           [(door_at[0] + .004, door_at[1] - .008, .306), (door_at[0] + .004, y + .003, .297), (.1965, y + .003, .297), (.1965, y, .262), (.1965, y, centre[2] + .010),
            (.1965, centre[1] + .004, centre[2]), centre + np.array((half[0], .004, 0.))]]
    wires = [cbin._tube(f"{i}.cutoff_loop{k}", [np.asarray(p, float) for p in points], .0008, "cable-band-yellow", role="connector-wire") for k, points in enumerate(way)]
    m.parts += [box, *switches, plunger, *wires]
    m.lines += [contact(f"{p.identity}.held", pan, p.identity) for p in (box, *switches)] + [contact(f"{plunger.identity}.held", loop[0], plunger.identity)]
    m.lines += [contact(f"{p.identity}.held", box.identity, p.identity) for p in wires]
    return box
