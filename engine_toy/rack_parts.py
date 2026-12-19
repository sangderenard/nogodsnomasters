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


#: a rack's styles: "enclosed" (side panels, a top, a plinth: a closed frame
#: with no doors; a cabinet's door goes round it) or "open" (a four-post
#: open frame: posts and rails, a base and a top of perimeter bars, nothing
#: between the posts, cables free to pass along its sides)
RACK_STYLES = ("enclosed", "open")
#: an open frame's perimeter bars
FRAME_BAR = 0.03


def equipment_rack(units, depth=REAR_RAILS, *, style="enclosed"):
    """A rack `units` units tall, `depth` from its front rails to its rear,
    in one of RACK_STYLES."""
    if style not in RACK_STYLES:
        raise ValueError(f"rack style {style!r} is not one of {RACK_STYLES}")
    identity = "equipment-rack"
    m = _machine(identity, f"{units}U equipment rack",
                 f"A {units}U floor-standing EIA-310 rack: front and rear rails, " +
                 ("black side panels, on a plinth." if style == "enclosed" else
                  "an open four-post frame on its base."))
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
    if style == "open":
        # the open frame: the plinth, the bottom and the top become rings of
        # bars round the posts, and no sides
        bar = dict(material="black_matte_paint", part_role="structure")
        rings = []
        for name, y in (("base", FOOT_HEIGHT + 0.5 * FRAME_BAR), ("bottom", PLINTH + 0.5 * FLOOR),
                        ("top", high + 0.5 * ROOF)):
            for side, sx in (("left", -1.0), ("right", 1.0)):
                rings.append(MachinePart(f"{identity}.{name}_bar_{side}", "structural-member",
                                         (sx * (OUTSIDE_HALF - 0.5 * FRAME_BAR), y, zc - 0.01),
                                         (0.5 * FRAME_BAR, 0.5 * FRAME_BAR, 0.5 * depth + 0.01),
                                         mass_kg=2.0, **bar))
            for end, z in (("front", 0.0 - 0.5 * FRAME_BAR), ("rear", back + 0.5 * FRAME_BAR)):
                rings.append(MachinePart(f"{identity}.{name}_bar_{end}", "structural-member",
                                         (0.0, y, z), (OUTSIDE_HALF, 0.5 * FRAME_BAR, 0.5 * FRAME_BAR),
                                         mass_kg=2.0, **bar))
        plinth = rings[0]
        floor = next(r for r in rings if r.identity.endswith("bottom_bar_left"))
        roof = next(r for r in rings if r.identity.endswith("top_bar_left"))
        sides = [r for r in rings if r not in (plinth, floor, roof)]
        m.attributes = {**getattr(m, "attributes", {}), "rack_style": "open"}
    else:
        m.attributes = {**getattr(m, "attributes", {}), "rack_style": "enclosed"}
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
            # the same square holes front and rear (EIA-310), the rear's facing back
            tag = "" if where == "front" else "rear_"
            for u in range(units):
                for k, h in enumerate((lab.RACK_HOLES[0], 0.5 * lab.RACK_U, lab.RACK_HOLES[1])):
                    y = low + u * lab.RACK_U + h
                    hole = MachinePart(f"{identity}.{tag}hole_{name}_{u}_{k}", "structural-member",
                                       (sign * holes_x, y, z_face + facing * 0.0002), (HOLE_HALF, HOLE_HALF, 0.0002),
                                       mass_kg=0.0, material="black_matte_paint", part_role="structure")
                    m.parts.append(hole)
                rail.ports.append(PartPort(f"{rail.identity}.unit_{u}", rail.identity, "structural-mount",
                                           np.array((sign * holes_x, low + u * lab.RACK_U + lab.RACK_HOLES[0], z_face)),
                                           np.array((0.0, 0.0, facing)), 0.003, True,
                                           role="rack-rail" if where == "front" else "rack-rail-rear"))
    earth_bar(m, units, back, rail_x)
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
    if style == "open":                                     # the posts reach the base bars
        for part in m.parts:
            if "_post_" in part.identity:
                x, y, z = part.position
                hx, hy, hz = part.half_extent_m
                lo = FOOT_HEIGHT
                top = y + hy
                part.position = (x, 0.5 * (lo + top), z)
                part.half_extent_m = (hx, 0.5 * (top - lo), hz)
    plinth.ports.append(PartPort(f"{plinth.identity}.contact", plinth.identity, "structural-mount",
                                 np.zeros(3), np.array((0.0, -1.0, 0.0)), 0.3, True, role="ground-anchor"))
    return m


#: the rack's earth bar: a tinned copper bar 3/4" x 3/16" on the front face
#: of the rear right rail, bolted through the rail's holes at its ends with
#: star washers that bite through the paint (it bonds the frame); a tapped
#: hole for a strap at every unit, at the unit's middle hole height, each
#: with its 10-32 screw and star washer; at its foot the rack's main earth
#: stud (1/4-20, its nut and star washer), the strip's earth lead's
EARTH_BAR_HALF = (0.5 * 0.01905, None, 0.5 * 0.0048)
EARTH_TAP_THREAD, EARTH_STUD_THREAD = "10-32", "1/4-20"
#: the bar's foot: below the lowest unit, room for the stud
EARTH_STUD_DROP = 0.016


def earth_bar(m, units, back, rail_x):
    """Fit the rack's earth bar (see EARTH_BAR_HALF) to `m`, in place: the
    bar, its taps (contacts of role "rack-ground", one per unit, facing the
    units) and its main stud (role "rack-earth-stud")."""
    import fasteners
    identity = m.identity
    hx, _, hz = EARTH_BAR_HALF
    low = bottom_of_units() - EARTH_STUD_DROP
    high = bottom_of_units() + units * lab.RACK_U
    x = rail_x
    face = back + RAIL_SHEET                 # the rear rail's front face
    bar = MachinePart(f"{identity}.earth_bar", "structural-member",
                      (x, 0.5 * (low + high), face + hz), (hx, 0.5 * (high - low), hz),
                      mass_kg=_box_mass((2 * hx, high - low, 2 * hz), 8900.0), material="copper",
                      part_role="earth-bar",
                      attributes={"earth_bar": {"taps": units, "tap_thread": EARTH_TAP_THREAD,
                                                "stud_thread": EARTH_STUD_THREAD}})
    m.parts.append(bar)
    rail = f"{identity}.rear_rail_right"
    m.lines.append(_contact(f"{identity}.rail_holds_earth_bar", rail, bar.identity))
    top = face + 2 * hz
    # bolted to the rail at both ends, through its holes
    for k, y in enumerate((bottom_of_units() + lab.RACK_HOLES[0],
                           bottom_of_units() + (units - 1) * lab.RACK_U + lab.RACK_HOLES[1])):
        bolt = fasteners.fastener(f"{identity}.earth_bar_bolt_{k}", (x, y, top), AXIS,
                                  thread=EARTH_TAP_THREAD, head="hex-washer", drive="slot",
                                  washer="star", material="nickel-plate")
        m.parts.append(bolt)
        m.lines.append(_contact(f"{identity}.earth_bar_bolt_{k}_in", bar.identity, bolt.identity))
    # a tap for every unit, offset from the bolts' line toward the opening
    tx = x - 0.4 * hx
    for u in range(units):
        y = bottom_of_units() + (u + 0.5) * lab.RACK_U
        screw = fasteners.fastener(f"{identity}.earth_tap_{u}", (tx, y, top), AXIS,
                                   thread=EARTH_TAP_THREAD, head="pan", washer="star",
                                   material="nickel-plate", part_role="earth-tap")
        _r, k_ = fasteners.envelope(EARTH_TAP_THREAD, "pan", "star")
        screw.ports.append(PartPort(f"{screw.identity}.contact", screw.identity, "electrical-contact",
                                    np.array((tx, y, top + k_)), np.array(AXIS), 0.002, False,
                                    fluid="electricity", role="rack-ground"))
        screw.attributes["earth_tap"] = u
        m.parts.append(screw)
        m.lines.append(_contact(f"{identity}.earth_bar_tap_{u}", bar.identity, screw.identity))
    # the main stud at the foot: a stud, its star washer and nut
    sy = low + 0.008
    stud = fasteners.fastener(f"{identity}.earth_stud", (x, sy, top), AXIS, thread=EARTH_STUD_THREAD,
                              head="nut", washer="star", material="nickel-plate",
                              part_role="earth-stud", shank_m=0.006,
                              attributes={"control_label": "EARTH"})
    _r, k_ = fasteners.envelope(EARTH_STUD_THREAD, "nut", "star")
    stud.ports.append(PartPort(f"{stud.identity}.contact", stud.identity, "electrical-contact",
                               np.array((x, sy, top + k_)), np.array(AXIS), 0.003, False,
                               fluid="electricity", role="rack-earth-stud"))
    m.parts.append(stud)
    m.lines.append(_contact(f"{identity}.earth_bar_stud", bar.identity, stud.identity))
    return bar


def rack_height(units):
    """The rack's overall height."""
    return bottom_of_units() + units * lab.RACK_U + ROOF


RACK_PARTS = {"equipment-rack/16U": lambda: equipment_rack(16)}


# ---------------------------------------------------------------------
#  SUPPORT BEHIND THE FRONT RAILS
# ---------------------------------------------------------------------
#: an adjustable support angle (Hammond RAAB, Chatsworth's support
#: brackets): sheet, the ledge's reach in under a unit, its upright leg,
#: its end flanges' reach across the rails
ANGLE_SHEET, LEDGE_REACH, ANGLE_LEG = 0.002, 0.024, 0.016
#: chassis slides: the pair's thickness beside a case (the opening leaves
#: about 9 mm a side beside a 17" case), the members' height
SLIDE_T, SLIDE_H = 0.0085, 0.0127


def _rear_face(units, depth, sign):
    """The rear rails' front face z, and in front of the earth bar on the
    right (a bracket there stacks on the bar, bolted through both)."""
    face = -depth + RAIL_SHEET
    if sign > 0:
        face += 2 * EARTH_BAR_HALF[2]
    return face


def support_angles(name, u, units_tall, ledge_top, *, rack_units, depth=REAR_RAILS,
                   sides=("left", "right")):
    """The pair of support angles a unit `units_tall` high at slot `u` rests
    on, front rails to rear: (parts, lines) in the rack's frame. Each angle's
    ledge lies under the case's edge with its top at `ledge_top` (the case's
    underside), its leg up the rack's side of the opening; its front flange
    sits behind the front rail, held by the unit's own ear screws through
    ear, rail and flange; its rear flange is bolted to the rear rail by two
    10-32 screws in the unit's bottom and top holes (in front of the earth
    bar on the right, through it), a screw the earth bar's own bolt already
    takes left out."""
    import fasteners
    parts, lines = [], []
    edge = 0.5 * lab.RACK_OPENING
    holes_x = 0.5 * lab.RACK_HOLE_SPAN
    z_front = -RAIL_SHEET - 0.0005
    base = bottom_of_units() + u * lab.RACK_U
    if ledge_top - ANGLE_SHEET < base - 1e-9:
        raise ValueError(f"{name}: no room under its case for a support ledge")
    for side, sign in (("left", -1.0), ("right", 1.0)):
        if side not in sides:
            continue
        z_rear = _rear_face(rack_units, depth, sign) + 0.0005
        zc, zh = 0.5 * (z_front + z_rear), 0.5 * (z_front - z_rear)
        ident = f"{name}.support_{side}"
        ledge = MachinePart(f"{ident}", "structural-member",
                            (sign * (edge - 0.5 * LEDGE_REACH), ledge_top - 0.5 * ANGLE_SHEET, zc),
                            (0.5 * LEDGE_REACH, 0.5 * ANGLE_SHEET, zh),
                            mass_kg=_box_mass((LEDGE_REACH, ANGLE_SHEET, 2 * zh), 7850.0),
                            material="steel-plate", part_role="rack-support",
                            attributes={"supports": name, "rack_support": "angle"})
        leg = MachinePart(f"{ident}_leg", "structural-member",
                          (sign * (edge - 0.5 * ANGLE_SHEET), ledge_top + 0.5 * ANGLE_LEG - ANGLE_SHEET, zc),
                          (0.5 * ANGLE_SHEET, 0.5 * ANGLE_LEG, zh),
                          mass_kg=_box_mass((ANGLE_SHEET, ANGLE_LEG, 2 * zh), 7850.0),
                          material="steel-plate", part_role="rack-support")
        span = units_tall * lab.RACK_U - 0.001
        reach = holes_x + 0.008 - edge
        flanges = [MachinePart(f"{ident}_{end}_flange", "structural-member",
                               (sign * (edge + 0.5 * reach), base + 0.5 * span, z + direction * 0.5 * ANGLE_SHEET),
                               (0.5 * reach, 0.5 * span, 0.5 * ANGLE_SHEET),
                               mass_kg=_box_mass((reach, span, ANGLE_SHEET), 7850.0),
                               material="steel-plate", part_role="rack-support")
                   for end, z, direction in (("front", z_front + 0.0005, -1.0), ("rear", z_rear - 0.0005, 1.0))]
        parts += [ledge, leg, *flanges]
        lines += [_contact(f"{ident}_holds_{p.identity.rsplit('.', 1)[1]}", ledge.identity, p.identity)
                  for p in (leg, *flanges)]
        for k, h in enumerate((lab.RACK_HOLES[0], (units_tall - 1) * lab.RACK_U + lab.RACK_HOLES[1])):
            y = base + h
            taken = sign > 0 and ((u == 0 and k == 0) or (u + units_tall == rack_units and k == 1))
            if taken:
                continue                                       # the earth bar's bolt holds it here
            screw = fasteners.fastener(f"{ident}_screw_{k}", (sign * holes_x, y, -depth), (0.0, 0.0, -1.0),
                                       thread=lab.RACK_SCREW_THREAD, head="pan", material="nickel-plate",
                                       mass_kg=0.003, attributes={"rack_support_screw": True})
            parts.append(screw)
            lines.append(_contact(f"{ident}_screw_{k}_in", flanges[1].identity, screw.identity))
    return parts, lines


def slides(name, u, units_tall, case_half_w, y_mid, z_front_case, z_back_case, *, rack_units,
           depth=REAR_RAILS):
    """A pair of chassis slides for a unit with side taps: the inner member
    on the case's side (screwed to its taps), the outer member and its end
    brackets to the front and rear rails. (parts, lines) in the rack's
    frame."""
    parts, lines = [], []
    edge = 0.5 * lab.RACK_OPENING
    holes_x = 0.5 * lab.RACK_HOLE_SPAN
    base = bottom_of_units() + u * lab.RACK_U
    for side, sign in (("left", -1.0), ("right", 1.0)):
        ident = f"{name}.slide_{side}"
        z_rear = _rear_face(rack_units, depth, sign) + 0.0005
        inner = MachinePart(ident, "structural-member",
                            (sign * (case_half_w + 0.25 * SLIDE_T), y_mid, 0.5 * (z_front_case + z_back_case)),
                            (0.25 * SLIDE_T, 0.5 * SLIDE_H, 0.5 * (z_front_case - z_back_case)),
                            mass_kg=0.2, material="nickel-plate", part_role="rack-support",
                            attributes={"supports": name, "rack_support": "slide"})
        outer = MachinePart(f"{ident}_outer", "structural-member",
                            (sign * (case_half_w + 0.75 * SLIDE_T), y_mid, 0.5 * (-RAIL_SHEET + z_rear)),
                            (0.25 * SLIDE_T, 0.5 * SLIDE_H + 0.001, 0.5 * (-RAIL_SHEET - z_rear)),
                            mass_kg=0.3, material="steel-plate", part_role="rack-support")
        reach = holes_x + 0.008 - (case_half_w + SLIDE_T)
        span = units_tall * lab.RACK_U - 0.001
        brackets = [MachinePart(f"{ident}_{end}_bracket", "structural-member",
                                (sign * (case_half_w + SLIDE_T + 0.5 * reach), base + 0.5 * span, z),
                                (0.5 * reach, 0.5 * span, 0.5 * ANGLE_SHEET), mass_kg=0.05,
                                material="steel-plate", part_role="rack-support")
                    for end, z in (("front", -RAIL_SHEET - 0.5 * ANGLE_SHEET), ("rear", z_rear + 0.5 * ANGLE_SHEET))]
        parts += [inner, outer, *brackets]
        lines += [_contact(f"{ident}_rides_outer", outer.identity, inner.identity),
                  *[_contact(f"{ident}_holds_{b.identity.rsplit('.', 1)[1]}", outer.identity, b.identity)
                    for b in brackets]]
    return parts, lines


def wall_boxes(units, depth=REAR_RAILS, *, style="enclosed"):
    """What a cable may not pass through in the rack: (lo, hi) boxes. An
    enclosed rack's side panels and top, its plinth and bottom; an open
    frame's posts (cables pass between them)."""
    high = bottom_of_units() + units * lab.RACK_U
    back = -depth
    if style == "enclosed":
        sides = [([-OUTSIDE_HALF, 0.0, back - 0.01], [-OUTSIDE_HALF + PANEL_SHEET, high + ROOF, 0.01]),
                 ([OUTSIDE_HALF - PANEL_SHEET, 0.0, back - 0.01], [OUTSIDE_HALF, high + ROOF, 0.01])]
        return sides + [([-OUTSIDE_HALF, high, back - 0.01], [OUTSIDE_HALF, high + ROOF, 0.01])]
    rail_x = 0.5 * lab.RACK_OPENING + 0.5 * RAIL_FACE
    px = rail_x + 0.5 * RAIL_FACE + 0.5 * POST - 0.002
    out = []
    for sx in (-1.0, 1.0):
        for z_face, facing in ((0.0, 1.0), (back, -1.0)):
            zc = z_face - facing * 0.5 * POST
            out.append(([sx * px - 0.5 * POST, 0.0, zc - 0.5 * POST], [sx * px + 0.5 * POST, high + ROOF, zc + 0.5 * POST]))
    return out


#: a brush pass-through panel (1U): a steel blank with a long slot, two rows
#: of nylon brush meeting in it; cables pass between the bristles from the
#: front of the rack to its back, and the brush closes round them
BRUSH_SLOT = (0.4064, 0.0200)          # 16" by 20 mm, the common slot


def _service_panel(machine, mount, u, centre, half, face_z):
    """Give a rail-mounted accessory the same face and removable screws as a case."""
    import fasteners
    x,y = centre
    base = bottom_of_units()+u*lab.RACK_U
    mount.attributes.update(
        hull="front-panel", loft_normal=[0.,0.,1.], loft_u=[1.,0.,0.], loft_half_m=list(half),
        face_center_m=[x,y,face_z],
        rack={"units":1,"width":1.,"side":None,"origin_m":[x,base,face_z],
              "case_front_m":[x,y,*half],"label":machine.label},
    )
    for i,sign in enumerate((-1,1)):
        machine.parts.append(fasteners.fastener(
            f"{machine.identity}.screw_{i}",(x+sign*.5*lab.RACK_HOLE_SPAN,base+lab.RACK_HOLES[0],face_z),
            (0.,0.,1.),thread=lab.RACK_SCREW_THREAD,head="oval",washer="cup",
            material="nickel-plate",attributes={"service_fastener":"rack"}))


def brush_panel(identity, u):
    """A 1U brush pass-through panel hung in unit `u`: (machine, the slot's
    centre). Its plate on the rails' face like any panel's."""
    m = _machine(identity, "1U brush panel", "A 1U blank with a brush-lined slot for cables to pass the rack.")
    y0 = bottom_of_units() + u * lab.RACK_U
    yc = y0 + 0.5 * lab.RACK_U
    pw, ph, t = 0.5 * lab.RACK_PANEL_WIDTH, 0.5 * (lab.RACK_U - 0.0008), 0.0015
    sw, sh = 0.5 * BRUSH_SLOT[0], 0.5 * BRUSH_SLOT[1]
    z = 0.5 * t + 2 * HOLE_HALF * 0.1
    steel = dict(material="black_matte_paint", part_role="panel")
    band = 0.5 * (ph - sh)
    m.parts = [MachinePart(f"{identity}.plate_top", "structural-member", (0.0, yc + sh + band, z), (pw, band, 0.5 * t),
                           mass_kg=0.2, **steel),
               MachinePart(f"{identity}.plate_bottom", "structural-member", (0.0, yc - sh - band, z),
                           (pw, band, 0.5 * t), mass_kg=0.2, **steel),
               *(MachinePart(f"{identity}.plate_{side}", "structural-member",
                             (sx * 0.5 * (pw + sw), yc, z), (0.5 * (pw - sw), sh, 0.5 * t), mass_kg=0.05, **steel)
                 for side, sx in (("left", -1.0), ("right", 1.0))),
               *(MachinePart(f"{identity}.brush_{row}", "structural-member", (0.0, yc + sy * 0.5 * sh, z - 0.001),
                             (sw, 0.5 * sh, 0.0015), mass_kg=0.01, material="black-nylon", part_role="brush")
                 for row, sy in (("top", 1.0), ("bottom", -1.0)))]
    _service_panel(m,m.parts[0],u,(0.,yc),(pw,ph),z+.5*t)
    return m, (0.0, yc, 0.0)


#: a BNC feed-through patch panel (1U): isolated bulkhead couplers in a row,
#: a jack on the front and its twin behind the panel, numbered; a patch from
#: a front panel lands on a coupler's front, a short cable from its back
#: reaches the instrument's rear jack. Isolated: each coupler's shell is
#: insulated from the panel, so a shield runs straight through it
PATCH_COUPLERS, PATCH_PITCH = 16, 0.0254
PATCH_COUPLER_DEPTH = 0.032            # a bulkhead coupler's length behind the panel


def bnc_patch_panel(identity, u, couplers=PATCH_COUPLERS):
    """A 1U BNC patch panel hung in unit `u`: (machine, [(front jack id,
    rear jack id, x)] per coupler, left to right). Each coupler is two
    lab.bnc_jack parts, the front facing out of the rack and the rear into
    it, each naming its twin (`feeds_through`)."""
    m = _machine(identity, f"1U BNC patch panel, {couplers} way",
                 f"A 1U panel of {couplers} isolated BNC feed-through couplers, numbered.")
    y0 = bottom_of_units() + u * lab.RACK_U
    yc = y0 + 0.5 * lab.RACK_U
    t = 0.0015
    z = 0.5 * t + 2 * HOLE_HALF * 0.1
    m.parts = [MachinePart(f"{identity}.plate", "structural-member", (0.0, yc, z),
                           (0.5 * lab.RACK_PANEL_WIDTH, 0.5 * (lab.RACK_U - 0.0008), 0.5 * t), mass_kg=0.3,
                           material="black_matte_paint", part_role="panel")]
    pairs = []
    for k in range(couplers):
        x = (k - 0.5 * (couplers - 1)) * PATCH_PITCH
        front = lab.bnc_jack(identity, f"front_{k + 1}", x, yc - 0.004, z + 0.5 * t, (0.0, 0.0, 1.0),
                             label=str(k + 1), carries="patch", flow="through")
        rear = lab.bnc_jack(identity, f"rear_{k + 1}", x, yc - 0.004, z - 0.5 * t - PATCH_COUPLER_DEPTH,
                            (0.0, 0.0, -1.0), label=str(k + 1), carries="patch", flow="through")
        front.attributes["feeds_through"] = f"rear_{k + 1}"
        rear.attributes["feeds_through"] = f"front_{k + 1}"
        body = MachinePart(f"{identity}.coupler_{k + 1}", "structural-member",
                           (x, yc - 0.004, z - 0.5 * PATCH_COUPLER_DEPTH), (0.0055, 0.0055, 0.5 * PATCH_COUPLER_DEPTH),
                           mass_kg=0.01, material="nickel-plate", part_role="bnc-coupler",
                           attributes={"shape": "drum", "drum_axis": [0.0, 0.0, 1.0], "drum_radius_m": 0.0055,
                                       "drum_length_m": PATCH_COUPLER_DEPTH})
        m.parts += [front, rear, body]
        pairs.append((front.identity, rear.identity, x))
    _service_panel(m,m.parts[0],u,(0.,yc),m.parts[0].half_extent_m[:2],z+.5*t)
    return m, pairs

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

# a rack is formed and bolted from sheet and angle by the brake
manufacture.declare("rack/equipment-rack", make="Studio", model="equipment-rack", version="1", lot="steel-angle-1",
                    batch="0", classes=("equipment-rack",), made_by=manufacture.FABRICATOR["brake"])
# each racked machine's support angles and slides: the brake's, named for the machine they hold (<machine>_support)
manufacture.declare("rack/support-angles", make="Studio", model="rack-support-angles", version="1", lot="steel-angle-1",
                    batch="0", classes=("*",), objects=("*_support",), made_by=manufacture.FABRICATOR["brake"])
