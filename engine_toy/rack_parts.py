"""An equipment rack: a machine that frames rack-mounted instruments.

A floor-standing EIA-310 rack `units` units tall: a plinth on four feet,
black side panels, a top and a bottom, and four rails (two front, two
rear) with the standard square holes, three to each unit. Its frame: the
floor at y = 0, the front rails' face at z = 0, the centre line at x = 0.

Every front-rail hole is a `rack-rail` mount facing forward. A rack-mounted
instrument (lab_instrument.rack_form) hangs on it by the `rack-ear` mount of
its ear: `slot(u)` is where the bottom of unit u (counted from 0 at the
bottom) crosses the centre line on the rails' face, the point an
instrument's rack origin goes to.
"""
from __future__ import annotations

import numpy as np

import lab_instrument as lab
from assembly_ports import PartPort
from light_table_parts import AXIS, _box_mass, _contact, _machine
from machines import MachinePart

#: the rack's outside half width, its sheet, the plinth under its bottom
OUTSIDE_HALF, PANEL_SHEET, PLINTH = 0.28, 0.0015, 0.08
#: the frame's floor and roof over and under the units
FLOOR, ROOF = 0.02, 0.02
#: a rail's flange (the face the ears land on) and the post behind it
RAIL_FACE, RAIL_SHEET, POST = 0.0254, 0.002, 0.03
#: the square holes (9.5 mm)
HOLE_HALF = 0.00475
FOOT_RADIUS, FOOT_HEIGHT = 0.02, 0.012


def bottom_of_units():
    """The height of the lowest unit's bottom."""
    return PLINTH + FLOOR


def slot(u):
    """Where an instrument's rack origin goes for its lowest unit at u."""
    return (0.0, bottom_of_units() + u * lab.RACK_U, 0.0)


#: how far behind the front rails the rear rails stand
REAR_RAILS = 0.62


def equipment_rack(units, depth=REAR_RAILS):
    """A rack `units` units tall, `depth` from its front rails to its rear."""
    identity = "equipment-rack"
    m = _machine(identity, f"{units}U equipment rack",
                 f"A {units}U floor-standing EIA-310 rack: front and rear rails, black side "
                 "panels, on a plinth.")
    span = units * lab.RACK_U
    low, high = bottom_of_units(), bottom_of_units() + span
    back = -depth
    zc = 0.5 * back
    black = dict(material="black_matte_paint", part_role="structure")
    plinth = MachinePart(f"{identity}.plinth", "structural-member",
                         (0.0, FOOT_HEIGHT + 0.5 * (PLINTH - FOOT_HEIGHT), zc - 0.01),
                         (OUTSIDE_HALF - 0.01, 0.5 * (PLINTH - FOOT_HEIGHT), 0.5 * depth - 0.01),
                         mass_kg=12.0, **black)
    floor = MachinePart(f"{identity}.bottom", "structural-member", (0.0, PLINTH + 0.5 * FLOOR, zc - 0.01),
                        (OUTSIDE_HALF, 0.5 * FLOOR, 0.5 * depth + 0.01), mass_kg=6.0, **black)
    roof = MachinePart(f"{identity}.top", "structural-member", (0.0, high + 0.5 * ROOF, zc - 0.01),
                       (OUTSIDE_HALF, 0.5 * ROOF, 0.5 * depth + 0.01), mass_kg=6.0, **black)
    sides = [MachinePart(f"{identity}.side_{name}", "structural-member",
                         (sign * (OUTSIDE_HALF - 0.5 * PANEL_SHEET), 0.5 * (PLINTH + high + ROOF), zc - 0.01),
                         (0.5 * PANEL_SHEET, 0.5 * (high + ROOF - PLINTH), 0.5 * depth + 0.01),
                         mass_kg=_box_mass((PANEL_SHEET, high, depth), 7850.0), **black)
             for name, sign in (("left", -1.0), ("right", 1.0))]
    m.parts = [plinth, floor, roof, *sides]
    rail_x = 0.5 * lab.RACK_OPENING + 0.5 * RAIL_FACE
    holes_x = 0.5 * lab.RACK_HOLE_SPAN
    for z_face, where in ((0.0, "front"), (back, "rear")):
        facing = 1.0 if where == "front" else -1.0
        for name, sign in (("left", -1.0), ("right", 1.0)):
            rail = MachinePart(f"{identity}.{where}_rail_{name}", "structural-member",
                               (sign * rail_x, 0.5 * (low + high), z_face - facing * 0.5 * RAIL_SHEET),
                               (0.5 * RAIL_FACE, 0.5 * span, 0.5 * RAIL_SHEET),
                               mass_kg=_box_mass((RAIL_FACE, span, RAIL_SHEET), 7850.0),
                               material="steel-plate", part_role="structure",
                               attributes={"rack_rail": where})
            post = MachinePart(f"{identity}.{where}_post_{name}", "structural-member",
                               (sign * (rail_x + 0.5 * RAIL_FACE + 0.5 * POST - 0.002), 0.5 * (PLINTH + high + ROOF),
                                z_face - facing * 0.5 * POST),
                               (0.5 * POST, 0.5 * (high + ROOF - PLINTH), 0.5 * POST),
                               mass_kg=_box_mass((POST, high, POST), 2000.0), **black)
            m.parts += [rail, post]
            m.lines += [_contact(f"{identity}.{where}_post_carries_rail_{name}", post.identity, rail.identity),
                        _contact(f"{identity}.floor_holds_{where}_post_{name}", floor.identity, post.identity)]
            if where != "front":
                continue
            for u in range(units):
                for k, h in enumerate((lab.RACK_HOLES[0], 0.5 * lab.RACK_U, lab.RACK_HOLES[1])):
                    y = low + u * lab.RACK_U + h
                    hole = MachinePart(f"{identity}.hole_{name}_{u}_{k}", "structural-member",
                                       (sign * holes_x, y, 0.0002), (HOLE_HALF, HOLE_HALF, 0.0002),
                                       mass_kg=0.0, material="black_matte_paint", part_role="structure")
                    m.parts.append(hole)
                rail.ports.append(PartPort(f"{rail.identity}.unit_{u}", rail.identity, "structural-mount",
                                           np.array((sign * holes_x, low + u * lab.RACK_U + lab.RACK_HOLES[0], 0.0)),
                                           np.array(AXIS), 0.003, True, role="rack-rail"))
    for k, (sx, sz) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        foot = MachinePart(f"{identity}.foot_{k}", "structural-member",
                           (sx * (OUTSIDE_HALF - 0.04), 0.5 * FOOT_HEIGHT, zc + sz * (0.5 * depth - 0.04)),
                           (FOOT_RADIUS, 0.5 * FOOT_HEIGHT, FOOT_RADIUS), mass_kg=0.05, material="black_felt",
                           part_role="foot", attributes={"shape": "drum", "drum_axis": [0.0, -1.0, 0.0],
                                                         "drum_radius_m": FOOT_RADIUS, "drum_length_m": FOOT_HEIGHT})
        m.parts.append(foot)
        m.lines.append(_contact(f"{identity}.plinth_on_foot_{k}", plinth.identity, foot.identity))
    for part in (floor, roof, *sides):
        m.lines.append(_contact(f"{identity}.plinth_holds_{part.identity.rsplit('.', 1)[1]}",
                                plinth.identity, part.identity))
    plinth.ports.append(PartPort(f"{plinth.identity}.contact", plinth.identity, "structural-mount",
                                 np.zeros(3), np.array((0.0, -1.0, 0.0)), 0.3, True, role="ground-anchor"))
    return m


def rack_height(units):
    """The rack's overall height."""
    return bottom_of_units() + units * lab.RACK_U + ROOF


RACK_PARTS = {"equipment-rack/16U": lambda: equipment_rack(16)}
