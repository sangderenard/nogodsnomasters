"""The Bright Studio's mains cords: a strip on the floor by the west wall, and a cord from every photographic lamp to it.

  * STRIP: eight NEMA 5-15 receptacles and a push-to-reset breaker along the west wall, fed by a multicore from the photo
    rack's switches (photo_rack), whose own cord is in the free socket of the wall receptacle the photo desk's server uses.
  * MAST CORDS: from each standing lamp's plug or inlet down its mast to the floor at the stand's foot. They are parts
    of the lamp's placement, so they turn with the head (building_parts.studio_units).
  * LINKS: from the strip to that foot, two straight runs meeting in a slight elbow. A stand moves and a row lays them
    to it again, longer or shorter: `document["studio_cords"]`.
  * The ceiling head's cord runs along the ceiling and down the wall; nothing of it moves.
"""
from __future__ import annotations

import numpy as np

import connector_bin as cbin
from light_table_parts import _machine
from light_table_scene import Placement, compose
from photo_desk import ROOM, UNIT_MARGIN, studio_floor
from photo_rack import LOOM_RADIUS, MULTIPIN

STRIP = f"{ROOM}/mains_strip"
OUTLETS, PITCH = 8, .07
STRIP_Z = .10           # the first outlet, house z: below the wall receptacle, clear of the electrical panel's front
STRIP_HALF_X, STRIP_HEIGHT = .025, .048
RADIUS = .0045          # SJT 14/3's jacket
SLACKS = (.08, .14, .2, .28)     # how far the elbow may stand off the straight run, in shares of it; the least that is clear
FOOT_OUT = .18          # a stand's foot point behind its mast
STAGE_FOOT = (-.19, -.24)  # the stage's, beside its underlight cradle on the strip's side and behind it
PLUG_REACH = .058       # connector_bin.nema_plug's face to its relief's tip
CORES = ("line", "neutral", "protective-earth")
# (unit, lamp placement); outlets are taken in this order, lowest z first
LAMPS = (("ceiling", "ceiling_fixture"), ("background", "background"), ("kicker_left", "kicker_left"),
         ("kicker_right", "kicker_right"), ("stage", "underlight"), ("fill", "fill_head"),
         ("key_left", "key_left"), ("key_right", "key_right"))
UP = np.array((0., 1., 0.))


def _cord(identity, points):
    return cbin._tube(identity, points, RADIUS, "pvc-grey-light", role="mains-cord", sides=12, cable="SJT 14/3")


def _link(at, elbow):
    """A link's two parts: its jacket from `at` to `elbow`, and the elbow's rounded end."""
    along = (elbow - at) / np.linalg.norm(elbow - at)
    dome = [[0., 0.]] + [[RADIUS * np.sin(a), RADIUS * np.cos(a)] for a in np.linspace(0, np.pi / 2, 5)]
    return (_cord("studio-link.jacket", [at, elbow]),
            cbin._lathe("studio-link.end", elbow, along, dome, "pvc-grey-light", role="mains-cord", segments=12))


def _plug_socket(face, axis, up):
    """The cord's female end on a NEMA 5-15P whose face is `face`, `axis` back into the plug's cord, and the point its
    own cord leaves from: the receptacle's moulding without its panel yoke, gripped and relieved like the plug."""
    parts = [p for p in cbin.nema_receptacle("mains.lamp_end", face - axis * .006, axis, up, amps=15,
                                             material="pvc-grey-light") if ".yoke" not in p.identity]
    a, u, v = cbin._uv(-axis, up)
    back = face - axis * .006
    parts.append(cbin._keyed("mains.lamp_end.grip", back, a, u,
                             cbin._grip(0., .0175, .0205, .0035, .0035, ribs=3), "pvc-grey-light"))
    parts.append(cbin._mains_relief("mains.lamp_end", back, a, cbin.MAINS_GRIP_LEN))
    return parts, back + a * (cbin.MAINS_GRIP_LEN + cbin.MAINS_RELIEF_LEN)


def _lamp_end(node):
    """A lamp's own end of its cord: the parts that mate its plug or inlet, and the point the cord leaves them."""
    at = np.asarray(node["reference_position"], float)
    if node["identity"].endswith("fresnel.plug"):
        a, u = np.asarray(node["keyed_axis"], float), np.asarray(node["keyed_u"], float)
        return _plug_socket(at + a * node["keyed_stations_m"][0][0], a, np.cross(u, a))
    back, _, up = np.asarray(node["box_axes"], float)
    face = at + back * node["body_half_extent_m"][0]
    parts = cbin.iec_c13("mains.lamp_end", face, back, up)
    return parts, face + back * (cbin.C13_NOSE_LEN + cbin.MAINS_GRIP_LEN + cbin.MAINS_RELIEF_LEN)


def _on_floor(nodes, floor, unit):
    """The boxes of what stands on the studio's floor, but not the stand the cord goes to."""
    boxes = []
    for name, node in nodes.items():
        if "body_half_extent_m" not in node or not name.startswith(
                tuple(f"{ROOM}/{owner}/" for owner in ("product_stage", "underlight", "photo_desk", "photo_rack"))
                + tuple(f"{ROOM}/{other}_stand/" for other, _ in LAMPS if other != unit)):
            continue
        at = np.asarray(node["reference_position"], float)
        half = np.abs(np.asarray(node.get("box_axes", np.eye(3)), float)).T @ np.asarray(node["body_half_extent_m"], float)
        if (at - half)[1] < floor + 2 * RADIUS:
            boxes.append(((at - half)[[0, 2]] - RADIUS, (at + half)[[0, 2]] + RADIUS))
    return boxes


def _elbow(anchor, foot, walls, boxes):
    """The two runs' meeting point: inside the room, over as little of what stands on the floor as it can be, and then
    the least slack."""
    across = np.cross(UP, foot - anchor)
    west, east, back, front = walls

    def cost(slack):
        elbow = (anchor + foot) / 2 + across * slack
        path = np.concatenate([a + (b - a) * np.linspace(0, 1, 400)[:, None] for a, b in ((anchor, elbow), (elbow, foot))])
        path = path[:, [0, 2]]
        over = sum(int((np.all(path > low, axis=1) & np.all(path < high, axis=1)).sum()) for low, high in boxes)
        return not (west < elbow[0] < east and back < elbow[2] < front), over, abs(slack)

    return (anchor + foot) / 2 + across * min((sign * slack for slack in SLACKS for sign in (1, -1)), key=cost)


def install_cords(document):
    """The strip, every lamp's cord and the circuit they close, into the house's document.

    Nothing to do in a house without the studio or without its west wall receptacle (no house wiring)."""
    from building_parts import studio_units

    nodes = {node["identity"]: node for node in document["nodes"]}
    socket = nodes.get(f"branch_wiring/{ROOM}_receptacle/recessed-box.socket_1")
    if socket is None or f"{ROOM}/key_left/fresnel.plug" not in nodes:
        return
    branch, = (row for row in document["house_electrical"]["branches"] if row["room"] == ROOM)
    units = {unit["unit"]: unit for unit in studio_units(document, room=f"{ROOM}/")}
    floor_of = studio_floor(document)
    floor, ceiling = floor_of["floor"], floor_of["ceiling"]
    lie = floor + RADIUS
    west = float(document["rooms"][ROOM]["at_m"][0])
    walls = (west, floor_of["right"] + UNIT_MARGIN, floor_of["back"] - UNIT_MARGIN, floor_of["front"] + UNIT_MARGIN)

    cords = {}          # placement name -> parts, in house metres
    service = []        # (from, to, jacket) identities of the electrical service
    records = []
    strip = cords.setdefault(STRIP, [])
    face_x = west + .004 + 2 * STRIP_HALF_X
    z_first, z_last = STRIP_Z - .045, STRIP_Z + PITCH * OUTLETS + .045
    body = cbin._box("mains-strip.body", ((west + face_x) / 2 + .002, floor + STRIP_HEIGHT / 2, (z_first + z_last) / 2),
                     (STRIP_HALF_X, STRIP_HEIGHT / 2, (z_last - z_first) / 2), np.eye(3), "black_matte_paint",
                     role="power-strip", mass_kg=.9)
    strip.append(body)
    out_x, along = np.array((1., 0., 0.)), np.array((0., 0., 1.))
    strip += cbin.push_breaker("mains-strip.breaker", (face_x, floor + STRIP_HEIGHT / 2, z_last - .025), out_x,
                               rating_a=15.)

    for k, (unit, placement) in enumerate(LAMPS):
        lamp = [node for name, node in nodes.items() if name.startswith(f"{ROOM}/{placement}/")
                and name.endswith((".inlet", "fresnel.plug"))]
        lamp, = lamp
        outlet = np.array((face_x + .006, floor + STRIP_HEIGHT / 2, STRIP_Z + PITCH * k))
        strip += cbin.nema_receptacle(f"mains-strip.outlet_{k}", outlet - out_x * .006, out_x, along, amps=15,
                                      material="black-nylon")
        plug = cbin.nema_plug(f"mains-strip.plug_{unit}", outlet, out_x, along)
        strip += plug
        relief = outlet + out_x * PLUG_REACH
        anchor = np.array((relief[0] + .05, lie, relief[2]))
        parts = cords.setdefault(f"{ROOM}/{placement}", [])
        end, leaves = _lamp_end(lamp)
        jacket = f"{ROOM}/{placement}/mains.cord"

        if unit == "ceiling":
            # the grip alone fits under the ceiling: no relief, the cord turns off its end along the plaster
            end = [p for p in end if not p.identity.endswith(".relief")]
            high = ceiling - RADIUS
            inlet = np.asarray(lamp["reference_position"], float)
            start = np.array((inlet[0], high, inlet[2]))
            wall = west + RADIUS
            over = floor + STRIP_HEIGHT + RADIUS
            parts += end + [_cord("mains.cord", [start, (inlet[0], high, outlet[2]), (wall, high, outlet[2]),
                                                 (wall, over, outlet[2]), (relief[0], over, outlet[2]), relief])]
        else:
            strip.append(_cord(f"mains-strip.tail_{unit}", [relief, relief + (.02, lie + .006 - relief[1], 0.), anchor]))
            if unit == "stage":
                middle = np.asarray(units[unit]["at"], float)
                foot = np.array((middle[0] + STAGE_FOOT[0], lie, middle[2] + STAGE_FOOT[1]))
                high = leaves[1] - .03
                down = [leaves, (leaves[0], high, leaves[2]), (foot[0], high, leaves[2]),
                        (foot[0], high, foot[2] + .03), (foot[0], floor + .06, foot[2] + .03), foot]
            else:
                stand = f"{ROOM}/{unit}_stand"
                hub = np.asarray(nodes[f"{stand}/light_table.tripod.hub"]["reference_position"], float)
                top = float(nodes[f"{stand}/light_table.tripod.mast_top"]["reference_position"][1])
                mast, = (e for e in document["edges"] if e["identity"] == f"{stand}/light_table.tripod.mast")
                thick = max(mast["radius"], nodes[f"{stand}/light_table.tripod.hub"].get("column_radius_m", 0.))
                yaw = np.radians(units[unit]["yaw_deg"])
                behind = -np.array((np.sin(yaw), 0., np.cos(yaw)))
                beside = np.array((hub[0], 0., hub[2])) + behind * (thick + RADIUS + .001)
                high = min(leaves[1] - .12, top - .02)
                foot = np.array((hub[0], lie, hub[2])) + behind * FOOT_OUT
                if high - floor < .1:           # a low stand: its end hangs a hand off the floor already
                    down = [leaves, (leaves[0], floor + .02, leaves[2]), foot]
                else:
                    down = [leaves, leaves - (0., .03, 0.), beside + (0., high, 0.), beside + (0., floor + .05, 0.),
                            foot]
            parts += end + [_cord("mains.cord", down)]
            elbow = _elbow(anchor, foot, walls, _on_floor(nodes, floor, unit))
            links = []
            for side, start in (("a", anchor), ("b", foot)):
                name = f"{ROOM}/link_{unit}_{side}"
                cords[name] = list(_link(start, elbow))
                links.append([f"{name}/{part.identity}" for part in cords[name]])
            records.append({"stand": unit, "anchor": anchor.tolist(), "foot": foot.tolist(), "elbow": elbow.tolist(),
                            "links": links})
        service.append((f"{STRIP}/mains-strip.outlet_{k}", lamp["identity"], jacket))

    # the wall socket above the photo server's
    out = np.asarray(branch["outlet_normal"], float)
    centre = np.asarray(socket["reference_position"], float)
    slot = np.asarray(nodes[socket["identity"] + ".slot_hot"]["reference_position"], float)
    face = centre + out * np.dot(slot - centre, out)
    earth = np.asarray(nodes[socket["identity"] + ".earth_hole"]["reference_position"], float) - face
    up = -(earth - out * np.dot(earth, out))
    leaves = np.array(((west + face_x) / 2, floor + STRIP_HEIGHT / 2, z_last))
    multipin = nodes.get(f"{ROOM}/photo_rack/photo_power/{MULTIPIN}")
    if multipin is None:
        strip += cbin.nema_plug("mains-strip.wall_plug", face, out, up)
        strip.append(_cord("mains-strip.cord", [leaves, leaves + (0., 0., .05),
                                                face + out * .09 + (0., lie + .02 - face[1], 0.), face + out * PLUG_REACH]))
        service.append((socket["identity"], f"{STRIP}/mains-strip.body", f"{STRIP}/mains-strip.cord"))
    else:
        # The lamps' eight circuits come from the rack's switches along the foot of the wall, and the rack's supply goes
        # back the same way to the wall socket.
        feed = cords.setdefault(f"{ROOM}/photo_rack_cords", [])
        inlet = nodes[f"{ROOM}/photo_rack/power_strip/power-strip.body"]
        back = np.asarray(multipin["lathe_axis"], float)
        tail = np.asarray(multipin["reference_position"], float) + back * .014
        # it leaves behind the rack's frame before it goes down: the units under the switches are deeper than they are
        bar = nodes[f"{ROOM}/photo_rack/rack/equipment-rack.base_bar_rear"]
        half = np.abs(back @ np.asarray(bar.get("box_axes", np.eye(3)), float).T) @ np.asarray(bar["body_half_extent_m"], float)
        rear = tail + back * (np.dot(np.asarray(bar["reference_position"], float) - tail, back) + half + 1.5 * LOOM_RADIUS)
        along_wall = floor + LOOM_RADIUS
        feed.append(cbin._tube("photo-rack.multicore", [
            leaves, leaves + (0., 0., .05), (leaves[0], along_wall, leaves[2] + .12), (leaves[0], along_wall, rear[2] - .10),
            (rear[0], along_wall, rear[2]), (rear[0], rear[1] - .06, rear[2]), rear, tail], LOOM_RADIUS,
            "black-nylon", role="mains-cord", sides=12, cable="SOOW 14/18", circuits=8))
        foot = np.asarray(inlet["reference_position"], float) - (0., inlet["body_half_extent_m"][1] + .004, 0.)
        beside = leaves[0] + LOOM_RADIUS + 2 * RADIUS
        feed += cbin.nema_plug("photo-rack.wall_plug", face, out, up)
        feed.append(_cord("photo-rack.supply", [
            foot, (foot[0], lie, foot[2]), (beside, lie, foot[2] - .12), (beside, lie, face[2] + .15),
            face + out * .09 + (0., lie + .02 - face[1], 0.), face + out * PLUG_REACH]))
        service.append((socket["identity"], inlet["identity"], f"{ROOM}/photo_rack_cords/photo-rack.supply"))
        service.append((multipin["identity"], f"{STRIP}/mains-strip.body", f"{ROOM}/photo_rack_cords/photo-rack.multicore"))

    placements = []
    for name, parts in cords.items():
        machine = _machine(name.rsplit("/", 1)[1], "Studio mains cord", "The Bright Studio's mains cords.")
        machine.parts.extend(parts)
        for part in parts:
            part.attributes["home_room"] = ROOM
        placements.append(Placement(name, machine, (0, 0, 0)))
    added = compose(placements)
    for node in added["nodes"]:
        node["placement"] = ROOM
    document["nodes"].extend(added["nodes"])
    document["edges"].extend(added["edges"])
    document["edges"].extend({"identity": f"home-service/{ROOM}/studio_cords/{target}/{core}", "a": source, "b": target,
                              "in_view": False, "constraint": "electrical-service", "transport_domain": "electrical",
                              "circuit_identity": branch["id"], "conductor": core, "jacket": jacket}
                             for source, target, jacket in service for core in CORES)
    document["studio_cords"] = records
    _move_loads(document, branch)


def _move_loads(document, branch):
    """The lamps are on the receptacle's breaker now: their light scopes and the meter's nominal load move with them,
    from the supplied-lights branch, at the figure house_electrical.attach_room_loads counts for them."""
    electrical = document["house_electrical"]
    lights = electrical.get("light_branches", {})
    lamps = [node for node in document["nodes"]
             if node["identity"].startswith(f"{ROOM}/") and node.get("studio_dial")]
    rows = {row["id"]: row for row in electrical["branches"]}
    for node in lamps:
        scope = node["identity"].rpartition("/")[0]
        source = rows.get(lights.get(scope))
        if source is None or source is branch:
            continue
        watts = node.get("light_load_w", 45.)
        source["meter_w"] -= watts
        branch["meter_w"] = branch.get("meter_w", 0.) + watts
        lights[scope] = branch["id"]
