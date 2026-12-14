"""A rack cabinet: the enclosure that closes a floor rack, its front door of
smoked glass hung on a hinge, and the blank panels that fill a rack's empty
units.

The cabinet stands round an equipment rack (rack_parts), in the rack's frame:
the floor at y = 0, the front rails' face at z = 0, the centre line at
x = 0. It carries the rack's side panels forward past the instruments' knobs
to a front frame at z = DOOR_SETBACK, with a top and a kick plate, and hangs
the door in that frame on two hinges at its left edge. The door is a black
aluminium frame round a smoked glass pane with a pull on its right stile;
`door_open_deg` swings it about its hinge line (0: closed; positive opens it
outward, toward the camera, to the left).

`blank_panels` fills units the instruments leave empty with 1U and 2U steel
blanks on the front rails, as a racked room fills them (open units let the
cabinet's air recirculate round the gear).
"""
from __future__ import annotations

import math

import numpy as np

import lab_instrument as lab
import rack_parts as rack
from light_table_parts import _box_mass, _contact, _machine
from machines import MachinePart

#: the cabinet's operating point as a machine of the bench: its door, closed (1) or open (0)
PARAMS = {"door_closed": 1.0}

#: how far in front of the front rails the door's glass stands: past the
#: deepest knob and BNC plug on a panel
DOOR_SETBACK = 0.10
#: the door frame's stiles and rails (face width, depth) and the glass
STILE, FRAME_DEPTH, GLASS = 0.035, 0.022, 0.005
#: the cabinet's front frame (face width) and its sheet
FRONT_FRAME, SHEET = 0.03, 0.0015
#: the hinges' centres above the plinth and below the top
HINGE_INSET = 0.12
HINGE_RADIUS, HINGE_LENGTH = 0.006, 0.07


def _turned(identity, centre, half, axes, **kw):
    """A box placed turned: `axes` rows are the directions its half extents
    run along (vehicle_mesh draws `box_axes`)."""
    return MachinePart(identity, "structural-member", tuple(float(v) for v in centre),
                       tuple(float(v) for v in half),
                       attributes={"box_axes": [list(map(float, a)) for a in axes], **kw.pop("attributes", {})},
                       **kw)


def _binder_parts(name, centre, u, y, n):
    from print_labels import decal

    axes = (u, y, n)
    return [
        _turned(name, centre, (0.111, 0.138, 0.018), axes,
                mass_kg=0.7, material="black-nylon", part_role="structure",
                attributes={"rack_binder": True}),
        _turned(name + "_holder", centre - n * 0.015 - y * 0.099, (0.118, 0.040, 0.024), axes,
                mass_kg=0.18, material="black_anodize", part_role="structure"),
        _turned(name + "_label", centre + n * 0.019 + y * 0.017, (0.098, 0.045, 0.001), axes,
                mass_kg=0.01, material="white-enamel", part_role="structure"),
        decal(name + "_title", "RACK MANUAL", centre + n * 0.020 + y * 0.026, u, n, .015,
              ink="pad-black"),
        decal(name + "_subtitle", "SCHEDULE / SCHEMATICS", centre + n * 0.020 + y * 0.007, u, n, .007,
              ink="pad-black"),
    ]


def mount_side_binder(frame, units):
    """Hang the same manual in a pocket supported by the right front post."""
    name = f"{frame.identity}.side_binder"
    height = max(.19, min(rack.rack_height(units) - .18, 1.37))
    centre = np.array((rack.OUTSIDE_HALF + .037, height, -.10))
    u, y, n = np.array(((0., 0., -1.), (0., 1., 0.), (1., 0., 0.)))
    frame.parts.extend(_binder_parts(name, centre, u, y, n))
    bracket = MachinePart(name + "_bracket", "structural-member",
                          (rack.OUTSIDE_HALF - .001, height - .099, -.054),
                          (.006, .022, .067), mass_kg=.12,
                          material="black_anodize", part_role="structure")
    frame.parts.append(bracket)
    frame.lines.extend((
        _contact(name + "_post_mount", f"{frame.identity}.front_post_right", bracket.identity),
        _contact(name + "_pocket_mount", bracket.identity, name + "_holder"),
        _contact(name + "_book_in_pocket", name + "_holder", name),
    ))


def rack_cabinet(units, depth=rack.REAR_RAILS, *, door_open_deg=0.0, binder=False):
    """The cabinet round a `units` rack `depth` deep, its door open
    `door_open_deg` degrees."""
    identity = "rack-cabinet"
    m = _machine(identity, f"{units}U rack cabinet",
                 f"A {units}U rack cabinet: side panels carried forward past the instruments, a top, "
                 "a kick plate, and a smoked glass door on two hinges at its left edge.")
    low, high = rack.PLINTH, rack.rack_height(units)
    half_w = rack.OUTSIDE_HALF
    black = dict(material="black_matte_paint", part_role="structure")
    front = DOOR_SETBACK + 0.5 * FRAME_DEPTH
    # the sides carried forward from the rack's front to the door's frame
    sides = [MachinePart(f"{identity}.side_{name}", "structural-member",
                         (sign * (half_w - 0.5 * SHEET), 0.5 * (low + high), 0.5 * front),
                         (0.5 * SHEET, 0.5 * (high - low), 0.5 * front),
                         mass_kg=_box_mass((SHEET, high - low, front), 7850.0), **black)
             for name, sign in (("left", -1.0), ("right", 1.0))]
    top = MachinePart(f"{identity}.top", "structural-member", (0.0, high - 0.5 * FRONT_FRAME, 0.5 * front),
                      (half_w, 0.5 * FRONT_FRAME, 0.5 * front), mass_kg=1.5, **black)
    kick = MachinePart(f"{identity}.kick_plate", "structural-member", (0.0, 0.5 * low, 0.5 * front),
                       (half_w, 0.5 * low, 0.5 * front), mass_kg=1.5, **black)
    m.parts = [*sides, top, kick]
    for part in m.parts[1:]:
        m.lines.append(_contact(f"{identity}.side_left_holds_{part.identity.rsplit('.', 1)[1]}",
                                sides[0].identity, part.identity))
    # the door: its frame of hinge line at its left edge, turned about y
    hinge = np.array((-half_w + 0.5 * STILE, 0.0, DOOR_SETBACK))
    a = math.radians(door_open_deg)
    u = np.array((math.cos(a), 0.0, math.sin(a)))       # along the door, hinge to pull
    n = np.array((-math.sin(a), 0.0, math.cos(a)))      # the door's outward face
    y = np.array((0.0, 1.0, 0.0))
    width = 2 * half_w - STILE
    bottom, top_y = low + 0.004, high - FRONT_FRAME - 0.004
    height = top_y - bottom

    def at(s, h):
        """A point s along the door from its hinge line, h up from the floor."""
        return hinge + s * u + np.array((0.0, h, 0.0))

    frame = dict(material="black_anodize", part_role="door-frame")
    door = [_turned(f"{identity}.door_stile_hinge", at(0.5 * STILE, bottom + 0.5 * height),
                    (0.5 * STILE, 0.5 * height, 0.5 * FRAME_DEPTH), (u, y, n), mass_kg=0.6, **frame),
            _turned(f"{identity}.door_stile_pull", at(width - 0.5 * STILE, bottom + 0.5 * height),
                    (0.5 * STILE, 0.5 * height, 0.5 * FRAME_DEPTH), (u, y, n), mass_kg=0.6, **frame),
            _turned(f"{identity}.door_rail_top", at(0.5 * width, top_y - 0.5 * STILE),
                    (0.5 * width - STILE, 0.5 * STILE, 0.5 * FRAME_DEPTH), (u, y, n), mass_kg=0.2, **frame),
            _turned(f"{identity}.door_rail_bottom", at(0.5 * width, bottom + 0.5 * STILE),
                    (0.5 * width - STILE, 0.5 * STILE, 0.5 * FRAME_DEPTH), (u, y, n), mass_kg=0.2, **frame)]
    glass_half = (0.5 * width - STILE + 0.004, 0.5 * height - STILE + 0.004, 0.5 * GLASS)
    # where the glass stands when the door is closed, whatever its opening: the
    # region a page darkens and seals while the door is shut
    closed_centre = hinge + np.array((0.5 * width, bottom + 0.5 * height, 0.0))
    closed = [(closed_centre - glass_half).tolist(), (closed_centre + glass_half).tolist()]
    glass = _turned(f"{identity}.door_glass", at(0.5 * width, bottom + 0.5 * height),
                    glass_half, (u, y, n),
                    mass_kg=_box_mass((width, height, GLASS), 2500.0), material="smoked-glass",
                    part_role="door-glass",
                    # the cabinet is a machine of the bench, as an instrument is: its door is its control
                    attributes={"door_closed_m": closed, "instrument": True,
                                "cabinet_door": {"initial_deg":door_open_deg, "open_deg":100.,
                                                 "width_m":width, "height_m":height}})
    pull = _turned(f"{identity}.door_pull", at(width - 0.5 * STILE, bottom + 0.5 * height) + n * 0.022,
                   (0.006, 0.12, 0.006), (u, y, n), mass_kg=0.15, material="aluminium",
                   part_role="door-pull")
    m.parts += [*door, glass, pull]
    for part in (*door[1:], glass, pull):
        m.lines.append(_contact(f"{identity}.door_holds_{part.identity.rsplit('.', 1)[1]}",
                                door[0].identity, part.identity))
    if binder:
        name = f"{identity}.door_binder"
        centre = at(0.145, min(top_y - 0.18, 1.37)) + n * 0.031
        m.parts.extend(_binder_parts(name, centre, u, y, n))
    # the hinges: knuckles on the hinge line, one near each end of the door
    for k, h in enumerate((low + HINGE_INSET, high - HINGE_INSET)):
        knuckle = MachinePart(f"{identity}.hinge_{k}", "structural-member", tuple((hinge + (0, h, 0)).tolist()),
                              (HINGE_RADIUS, 0.5 * HINGE_LENGTH, HINGE_RADIUS), mass_kg=0.05,
                              material="steel-plate", part_role="hinge",
                              attributes={"shape": "drum", "drum_axis": [0.0, 1.0, 0.0],
                                          "drum_radius_m": HINGE_RADIUS, "drum_length_m": HINGE_LENGTH})
        m.parts.append(knuckle)
        m.lines += [_contact(f"{identity}.side_left_holds_hinge_{k}", sides[0].identity, knuckle.identity),
                    _contact(f"{identity}.hinge_{k}_holds_door", knuckle.identity, door[0].identity)]
    return m


def blank_panels(identity, start_u, count):
    """Steel blank panels filling `count` units from `start_u` (2U each, a 1U
    at the top of an odd count), on the front rails' face, as parts of the
    rack's frame."""
    parts = []
    u = start_u
    while u < start_u + count:
        n = 2 if start_u + count - u >= 2 else 1
        y0 = rack.bottom_of_units() + u * lab.RACK_U
        half = (0.5 * lab.RACK_PANEL_WIDTH, 0.5 * (n * lab.RACK_U - lab.RACK_CLEARANCE), 0.001)
        parts.append(MachinePart(f"{identity}.blank_{u}", "structural-member",
                                 (0.0, y0 + 0.5 * n * lab.RACK_U, 0.0012), half,
                                 mass_kg=_box_mass(tuple(2 * h for h in half), 7850.0),
                                 material="black_matte_paint", part_role="blank-panel",
                                 attributes={"rack_units": [u, n]}))
        u += n
    return parts
