"""A light table's scene as a document, and the operators that build it by hand.

A scene is plain JSON: the board, and the parts taken from the inventory, each standing on a tapped hole or on another
part's deck. Nothing in it is a derived position. ``lower`` reads it into ``light_table_scene`` placements every time,
so a saved scene and a live one are the same record, and a loaded scene stands exactly where it stood: every number is
a double and JSON keeps it.

    {"schema": SCHEMA, "name": ..., "board": {"width_m", "depth_m"}, "beam_height_m": ...,
     "parts": [{"id", "item", "mount": {"hole": [ix, iz]} or {"on": id}, "yaw_deg", "post", "joints": {action: value}}],
     "wires": {"lasers": {"0": id}, "pots": {"0": id}}}

``item`` is a key of the inventory (``inventory()``): the parts the Studio and the bench already use. ``yaw_deg`` turns
a part about the upright on what it stands on. ``post`` puts a riser block under it that brings its optical axis to the
beam height. ``joints`` holds what its own moving parts are set to, by action (``part_motion``), metres or degrees from
their datum.

FRAME: the middle of the board, at the beam height, is the origin; X along the board, Y up. The wave tracer's positions
are 32-bit, and only near the origin are they finer than a wavelength.

OPERATORS take a scene and return a new one, or raise ValueError with the reason: ``place``, ``remove``, ``move``,
``set_joint``, ``nudge``, ``nudge_view``, ``wire``, ``aim``. ``apply`` runs one given as a record, the form an interface sends.

ADJUSTMENT comes in the steps the hardware has (``STEPS``): a rail's scale, 0.1 mm; a micrometer's one degree of
barrel, 1.39 um; the piezo's drive code, 0.305 nm. ``nudge`` counts those steps; a position is never written.
``aim`` finds where a grating's order of a wavelength lands and splits the way there over whatever carries the target,
coarsest first.
"""
from __future__ import annotations

import copy
import functools
import json
import math
import os
import re
from pathlib import Path

import numpy as np

import light_table_parts as ltp
import light_table_rails as rails
import optical_bench_parts as obp
import part_motion
from light_table_scene import Placement, yaw

SCHEMA = "light-table-scene-v1"
RAIL_LENGTH_M = 0.60
#: the board and the beam of a new scene; the beam clears a rail, its carrier, a micrometer stage, a piezo stage and a card
BOARD_M, BEAM_HEIGHT_M = (1.20, 0.75), 0.216
#: where the overhead camera's housing hangs, clear of everything on the table
OVERHEAD_CAMERA = {"eye_m": [0., 1.2, 0.], "target_m": [0., 0., 0.]}
_ID = re.compile(r"[a-z][a-z0-9_]{0,39}")
_PART_KEYS = {"id", "item", "mount", "yaw_deg", "post", "joints"}
_SCENE_KEYS = {"schema", "name", "board", "beam_height_m", "parts", "wires"}


# ------------------------------------------------------------------------------------------------ the inventory
@functools.lru_cache(maxsize=None)
def inventory():
    """{key: builder}: every part and variant of the Studio's catalogue, and the rail and carrier that bolt down."""
    from studio_parts import VARIANTS
    from light_table_fold_joint import KEY, part as fold_joint
    found = {**ltp.LIGHT_TABLE_PARTS, **obp.OPTICAL_BENCH_PARTS, **VARIANTS,
             "stage-programmer": lambda: ltp.stage_programmer(),
             "table-rail": lambda: rails.table_rail(RAIL_LENGTH_M),
             "table-rail-carrier": lambda: rails.bound_carrier(RAIL_LENGTH_M),
             "table-rail/225mm": lambda: rails.table_rail(.225),
             "table-rail-carrier/225mm": lambda: rails.bound_carrier(.225), KEY: fold_joint}
    del found["optical-breadboard"]         # the board is the scene's, not a part on it
    return found


@functools.lru_cache(maxsize=None)
def _item(key):
    """(machine, graph, joints by name) of an inventory item. Shared: never changed."""
    if key not in inventory():
        raise ValueError(f"the inventory has no {key!r}")
    machine = inventory()[key]()
    graph = machine.build_graph()
    return machine, graph, {j["name"]: j for j in part_motion.articulation(graph)["joints"]}


def _port(key, role):
    return next((port for part in _item(key)[0].parts for port in part.ports if port.role == role), None)


def _joint(key, action):
    joints = [j for j in _item(key)[2].values() if j["action"] == action]
    if len(joints) != 1:
        raise ValueError(f"{key} has no {action!r} to set; it has {', '.join(_settable(key)) or 'nothing that moves'}")
    return joints[0]


def _settable(key):
    """The actions a scene may set: linear and rotary stages, whose drums and knobs follow them."""
    return [j["action"] for name, j in _item(key)[2].items()
            if _item(key)[0].parts and not any(p.identity == name and "drives" in p.attributes.get("joint", {})
                                               for p in _item(key)[0].parts)]


def _optic_height(key):
    """How high an item's optical axis stands above its own foot."""
    parts = _item(key)[0].parts
    for part in parts:
        if "emitter" in part.attributes:
            return float(part.attributes["emitter"]["face_center_m"][1])
    for role in ("sensor-face", "screen-face"):
        if (port := _port(key, role)) is not None:
            return float(port.position[1])
    for part in parts:
        if part.part_role == "optic" or "optic" in part.attributes:
            return float(part.position[1])
    raise ValueError(f"{key} has no optical axis to bring to the beam height")


@functools.lru_cache(maxsize=None)
def _box(key):
    """The upright box round an item: (low, high) in its own frame."""
    return _part_box(_item(key)[0].parts)


def _part_box(parts):
    low = np.min([np.asarray(p.position) - p.half_extent_m for p in parts], axis=0)
    high = np.max([np.asarray(p.position) + p.half_extent_m for p in parts], axis=0)
    return low, high


# ------------------------------------------------------------------------------------------------ poses
def _travel(key, joints, node):
    """The rigid motion (rotation, shift) of part `node` of an item whose joints are set, from its rest pose."""
    found = _item(key)[2]
    chain, link = [], next((j for j in found.values() if node in j["parts"]), None)
    while link is not None:
        chain.append(link)
        link = next((j for j in found.values() if j["child"] == link["parent"]), None)
    turn, shift = np.eye(3), np.zeros(3)
    for joint in chain:                     # leaf first: each joint above it carries all below
        if joint["action"] not in joints:
            continue
        axis, value = np.asarray(joint["axis"], np.float64), joints[joint["action"]]
        if joint["unit"] == "rad":
            k = np.array([[0., -axis[2], axis[1]], [axis[2], 0., -axis[0]], [-axis[1], axis[0], 0.]])
            angle = math.radians(value) - joint["value"]
            r = np.eye(3) + math.sin(angle) * k + (1. - math.cos(angle)) * (k @ k)
            origin = np.asarray(joint["origin"], np.float64)
            turn, shift = r @ turn, r @ (shift - origin) + origin
        else:
            shift = shift + (value - joint["value"]) * axis
    return turn, shift


def _by_id(scene):
    return {part["id"]: part for part in scene["parts"]}


def _root(scene, ident):
    parts = _by_id(scene)
    while "on" in parts[ident]["mount"]:
        ident = parts[ident]["mount"]["on"]
    return ident


@functools.lru_cache(maxsize=8)
def _board(width_m, depth_m):
    return obp.optical_breadboard(width_m, depth_m)


def _frames(scene):
    """{id: (rotation, origin, riser height or 0)}: where every part stands, in the scene's frame."""
    board = _board(**scene["board"])
    parts, frames, rest_y = _by_id(scene), {}, {}
    deck_y = obp.breadboard_hole(board, 0, 0)[1]

    def frame(ident):
        if ident in frames:
            return frames[ident]
        part = parts[ident]
        mount, turn = part["mount"], np.asarray(yaw(math.radians(part["yaw_deg"])), np.float64)
        if "hole" in mount:
            x, y, z = obp.breadboard_hole(board, *mount["hole"])
            at = np.array([x, y - deck_y - scene["beam_height_m"], z])
            rest_y[ident] = at[1]
        else:
            under = parts[mount["on"]]
            below, origin, _ = frame(mount["on"])
            port = _port(under["item"], "rail-seat") or _port(under["item"], "deck")
            node = next(p.identity for p in _item(under["item"])[0].parts if any(q is port for q in p.ports))
            rest_y[ident] = rest_y[under["id"]] + port.position[1]
            r, shift = _travel(under["item"], under["joints"], node)
            at = origin + below @ (r @ np.asarray(port.position, np.float64) + shift)
            turn = below @ r @ turn
        rise = 0.
        if part["post"]:
            # Cut a fixed riser at the neutral deck height. Stage travel must
            # carry the optic, never resize its post to cancel a vertical move.
            rise = -(rest_y[ident] + _optic_height(part["item"]))
            rest_y[ident] += rise
            if rise < 0.003:
                raise ValueError(f"{ident}: there is no room for a riser under it at this beam height")
            at = at + (0., rise, 0.)
        frames[ident] = turn, at, rise
        return frames[ident]

    for ident in parts:
        frame(ident)
    return frames


def _overlap(a, b):
    """Whether two upright boxes, each ((4, 2) corners, bottom, top), overlap: the edges' normals are the test."""
    if min(a[2], b[2]) - max(a[1], b[1]) <= 1e-9:
        return False
    for corners in (a[0], b[0]):
        for i in range(2):
            edge = corners[i + 1] - corners[i]
            normal = np.array([-edge[1], edge[0]]) / np.linalg.norm(edge)
            p, q = a[0] @ normal, b[0] @ normal
            if min(p.max(), q.max()) - max(p.min(), q.min()) <= 1e-9:
                return False
    return True


def _riser(rise):
    """The block under a posted part: 30 mm square under a stage's parts is steady and clears its neighbours."""
    return ltp.optical_block(0.03, rise, 0.03)


#: the wiring (light_table_scene.compose_programmed_lasers) knows these two by name, so a table has one of each
WORKING_NAMES = {"bench-supply": "supply", "stage-programmer": "programmer"}


def check(scene):
    """Every rule a scene keeps; ValueError says which is broken."""
    if set(scene) != _SCENE_KEYS or scene["schema"] != SCHEMA:
        raise ValueError(f"a scene has the schema {SCHEMA} and {', '.join(sorted(_SCENE_KEYS))}")
    parts = _by_id(scene)
    if len(parts) != len(scene["parts"]):
        raise ValueError("two parts have the same id")
    carried = {}
    for ident, part in parts.items():
        if set(part) != _PART_KEYS or not _ID.fullmatch(ident) or ident == "breadboard":
            raise ValueError(f"part {ident!r} is not a part record")
        machine, _, _ = _item(part["item"])
        if not isinstance(part["yaw_deg"], (int, float)) or not math.isfinite(part["yaw_deg"]):
            raise ValueError(f"{ident}: a turn is a number of degrees")
        slides = _port(part["item"], "ground-anchor") is not None
        if not slides:
            raise ValueError(f"{ident}: a {part['item']} has no foot to stand on")
        rider = any("rail_clamp" in p.attributes or p.part_role == "rail-carriage" for p in machine.parts)
        if set(part["mount"]) == {"hole"}:
            if rider:
                raise ValueError(f"{ident}: a carrier goes on a rail")
        elif set(part["mount"]) == {"on"}:
            on = part["mount"]["on"]
            if on not in parts:
                raise ValueError(f"{ident} stands on {on!r}, which is not on the table")
            seat = _port(parts[on]["item"], "rail-seat")
            if seat is None and _port(parts[on]["item"], "deck") is None:
                raise ValueError(f"{ident}: nothing stands on a {parts[on]['item']}")
            if (seat is not None) != rider:
                raise ValueError(f"{ident}: a rail takes carriers, and a carrier takes a rail")
            if rider and part["yaw_deg"] % 180. != 0.:
                raise ValueError(f"{ident}: a carrier sits along its rail")
            if seat is None and on in carried:
                raise ValueError(f"{ident}: {on} already carries {carried[on]}")
            carried[on] = ident
        else:
            raise ValueError(f"{ident} stands in a hole or on a part")
        for action, value in part["joints"].items():
            joint = _joint(part["item"], action)
            if action not in _settable(part["item"]):
                raise ValueError(f"{ident}: {action} follows its stage; set the stage")
            unit = math.degrees(1.) if joint["unit"] == "rad" else 1.
            low, high = joint["limit"]["lower"] * unit, joint["limit"]["upper"] * unit
            if not isinstance(value, (int, float)) or not low-1e-12 <= value <= high+1e-12:
                raise ValueError(f"{ident}: {action} goes from {low:g} to {high:g}")
        if part["joints"] and part["item"]!="optical-fold-joint" and any(k in p.attributes for p in machine.parts for k in ("optic", "emitter")):
            raise ValueError(f"{ident}: its optic would have to be traced turned in its mount, which is not carried yet; "
                             "stand it on a stage")
        seen, at = {ident}, part
        while "on" in at["mount"]:
            at = parts.get(at["mount"]["on"])
            if at is None:
                break
            if at["id"] in seen:
                raise ValueError(f"{ident} stands on itself")
            seen.add(at["id"])
    frames = _frames(scene)
    board = _board(**scene["board"])
    boxes = {}
    for ident, part in parts.items():
        if any("rail_bolting" in p.attributes for p in _item(part["item"])[0].parts) and "hole" in part["mount"]:
            if part["yaw_deg"] % 90. != 0.:
                raise ValueError(f"{ident}: a rail's bolts reach the holes only along or across the board")
            rails.rail_on_table(ident, _item(part["item"])[0], Placement("breadboard", board, (0, 0, 0)),
                                tuple(part["mount"]["hole"]), along="x" if part["yaw_deg"] % 180. else "z")
        turn, at, rise = frames[ident]
        if part["item"]=="optical-fold-joint":
            from light_table_fold_joint import from_controls
            low, high = _part_box(from_controls(part["joints"]).parts)
        else:
            low, high = _box(part["item"])
        corners = np.array([(low[0], 0, low[2]), (high[0], 0, low[2]), (high[0], 0, high[2]), (low[0], 0, high[2])])
        boxes[ident] = ((corners @ turn.T + at)[:, [0, 2]], at[1] + low[1] - rise, at[1] + high[1])
    names = list(boxes)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if _root(scene, a) != _root(scene, b) and _overlap(boxes[a], boxes[b]):
                raise ValueError(f"{a} and {b} would stand in the same place")
    for kind, items in (("lasers", "laser-module"), ("pots", "convenience-pot")):
        for channel, ident in scene["wires"].get(kind, {}).items():
            if channel not in ("0", "1", "2") or ident not in parts or not parts[ident]["item"].startswith(items):
                raise ValueError(f"the wire of {kind} channel {channel} needs a {items}")
    for part in scene["parts"]:
        name = WORKING_NAMES.get(part["item"])
        if name and part["id"] != name or part["id"] in WORKING_NAMES.values() and not name:
            raise ValueError(f"{part['item']} cannot be called {part['id']}: a table has one bench-supply, called supply, "
                             "and one stage-programmer, called programmer")
    return scene


# ------------------------------------------------------------------------------------------------ operators
def new_scene(name, *, board_m=BOARD_M, beam_height_m=BEAM_HEIGHT_M):
    return check({"schema": SCHEMA, "name": str(name), "board": {"width_m": float(board_m[0]), "depth_m": float(board_m[1])},
                  "beam_height_m": float(beam_height_m), "parts": [], "wires": {}})


def _changed(scene, ident, **change):
    new = copy.deepcopy(scene)
    if ident not in _by_id(new):
        raise ValueError(f"there is no {ident!r} on the table")
    _by_id(new)[ident].update(change)
    return check(new)


def _mount(hole, on):
    if (hole is None) == (on is None):
        raise ValueError("a part stands in a hole or on a part, one of the two")
    return {"on": str(on)} if hole is None else {"hole": [int(hole[0]), int(hole[1])]}


def place(scene, item, id, *, hole=None, on=None, yaw_deg=0., post=False):
    """Take an item out of the inventory and stand it on the table."""
    new = copy.deepcopy(scene)
    new["parts"].append({"id": str(id), "item": str(item), "mount": _mount(hole, on), "yaw_deg": float(yaw_deg),
                         "post": bool(post), "joints": {}})
    return check(new)


def remove(scene, id):
    """Put a part back. What it carries or is wired to comes off first."""
    if id not in _by_id(scene):
        raise ValueError(f"there is no {id!r} on the table")
    if riders := [p["id"] for p in scene["parts"] if p["mount"].get("on") == id]:
        raise ValueError(f"{id} carries {', '.join(riders)}")
    new = copy.deepcopy(scene)
    new["parts"] = [p for p in new["parts"] if p["id"] != id]
    for kind, wired in new["wires"].items():
        new["wires"][kind] = {c: i for c, i in wired.items() if i != id}
    return check(new)


def move(scene, id, *, hole=None, on=None, yaw_deg=None):
    """Stand a part somewhere else, turn it, or both. What it carries goes with it."""
    change = {} if hole is None and on is None else {"mount": _mount(hole, on)}
    if yaw_deg is not None:
        change["yaw_deg"] = float(yaw_deg)
    return _changed(scene, id, **change)


def set_joint(scene, id, action, value):
    """Set one of a part's own stages, in metres or degrees from its datum."""
    part = _by_id(scene).get(id)
    if part is None:
        raise ValueError(f"there is no {id!r} on the table")
    if part["item"]=="optical-fold-joint":
        from light_table_fold_joint import CATCH_TRAVEL_M
        side, _, control = action.partition("-")
        if control=="roll":
            if part["joints"].get(side+"-catch",CATCH_TRAVEL_M)==0.:
                raise ValueError(f"Release the {side} catch before rolling the collar")
            value = float(value)%360.
        if control=="catch" and value not in (0.,CATCH_TRAVEL_M):
            raise ValueError("The catch is either engaged or retracted")
    return _changed(scene, id, joints={**part["joints"], str(action): float(value)})


#: what turns an action, and one step of it: metres, or degrees for the rotary stage's worm
STEPS = {
    "bend": ("hinge degree", 1.),
    "inlet-roll": ("collar degree", 1.),
    "outlet-roll": ("collar degree", 1.),
    "inlet-catch": ("catch travel", .008),
    "outlet-catch": ("catch travel", .008),
    "slide": ("rail scale", 1e-4),
    "translate_x": ("micrometer degree", obp.lab_kit("micrometer_lead") / 360.),
    "translate_y": ("micrometer degree", obp.lab_kit("micrometer_lead") / 360.),
    "translate_z": ("micrometer degree", obp.lab_kit("micrometer_lead") / 360.),
    "piezo": ("drive code", obp.lab_kit("piezo_travel") / (2 ** obp.lab_kit("piezo_dac_bits") - 1)),
    "rotate": ("worm degree", 3.6 / 360.),
}


def nudge(scene, id, action, steps):
    """Turn a stage by whole steps of its own drive (STEPS)."""
    if action not in STEPS:
        raise ValueError(f"{action} has no counted steps")
    if steps != int(steps):
        raise ValueError("steps are whole")
    part = _by_id(scene).get(id)
    if part is None:
        raise ValueError(f"there is no {id!r} on the table")
    joint = _joint(part["item"], action)
    step = STEPS[action][1]
    neutral = math.degrees(joint["value"]) if joint["unit"]=="rad" else joint["value"]
    now = round(part["joints"].get(action, neutral) / step)
    return set_joint(scene, id, action, (now + int(steps)) * step)


def view_drives(scene, id, side, *, frames=None):
    """Directions served by a single linear drive in this diagram square."""
    from camera_designer.beam_diagram import OverheadPlane
    part = _by_id(scene).get(id)
    if not part:
        raise ValueError(f"there is no {id!r} on the table")
    view = OverheadPlane((0.,1.),(0.,1.),1,side)
    turn = (_frames(scene) if frames is None else frames)[id][0]
    result = {}
    for action in _settable(part["item"]):
        joint = _joint(part["item"],action)
        if action not in STEPS or joint["unit"]!="m":
            continue
        way = turn @ np.asarray(joint["axis"],np.float64)
        for name,desired in (("right",view.shift(1.,0.)),("left",view.shift(-1.,0.)),
                             ("up",view.shift(0.,1.)),("down",view.shift(0.,-1.))):
            sign = 1 if way @ desired>0 else -1
            # Only quadrant rotations admit an axis-aligned move. Allow the
            # floating-point sine/cosine residual from the placement chain.
            if np.linalg.norm(sign*way-desired,np.inf)<=8*np.finfo(float).eps:
                result[name] = dict(action=action, sign=sign, step_m=STEPS[action][1])
    return result


def nudge_view(scene, id, side, direction, steps):
    """One counted drive move parallel to the diagram. Depth remains fixed."""
    if type(steps) is not int or steps<=0:
        raise ValueError("Use a positive whole number of steps")
    moves = view_drives(scene,id,side)
    if not isinstance(direction,str) or direction not in moves:
        raise ValueError(f"{id} has no drive aligned with {direction} in the {side} diagram")
    drive = moves[direction]
    return nudge(scene,id,drive["action"],steps*drive["sign"])


def wire(scene, kind, channel, id):
    """Lead a programmer channel to a laser ("lasers") or its trim pot ("pots")."""
    if kind not in ("lasers", "pots"):
        raise ValueError("a channel is wired to lasers or pots")
    new = copy.deepcopy(scene)
    new["wires"].setdefault(kind, {})[str(channel)] = str(id)
    return check(new)


OPERATORS = {"place": place, "remove": remove, "move": move, "set_joint": set_joint, "nudge": nudge, "nudge_view": nudge_view, "wire": wire}


def apply(scene, operation):
    """One operator given as a record: {"do": name, its arguments}."""
    given = dict(operation)
    name = given.pop("do", None)
    if name not in OPERATORS:
        raise ValueError(f"do is one of {', '.join(OPERATORS)}")
    try:
        return OPERATORS[name](scene, **given)
    except TypeError as error:
        raise ValueError(str(error)) from None


# ------------------------------------------------------------------------------------------------ files
def save(scene, path):
    path = Path(path)
    text = json.dumps(check(scene), indent=1, allow_nan=False)
    part = path.with_suffix(".part")
    part.write_text(text, encoding="utf-8")
    os.replace(part, path)
    return path


def load(path):
    return check(json.loads(Path(path).read_text(encoding="utf-8")))


# ------------------------------------------------------------------------------------------------ lowering
def lower(scene):
    """The scene's placements: the board, every riser, every part, in the scene's frame, each at its joints' rest."""
    check(scene)
    board = _board(**scene["board"])
    deck_y = obp.breadboard_hole(board, 0, 0)[1]
    placements = [Placement("breadboard", board, (0., -deck_y - scene["beam_height_m"], 0.))]
    for ident, (turn, at, rise) in _frames(scene).items():
        rotation = tuple(map(tuple, turn.tolist()))
        if rise:
            placements.append(Placement(f"{ident}_riser", _riser(rise), tuple((at - (0., rise, 0.)).tolist()), rotation))
        spec = _by_id(scene)[ident]
        if spec["item"]=="optical-fold-joint":
            from light_table_fold_joint import from_controls
            machine = from_controls(spec["joints"])
        else:
            machine = copy.deepcopy(_item(spec["item"])[0])
        placements.append(Placement(ident, machine, tuple(at.tolist()), rotation))
    return placements


def document(scene):
    """The composed table: every part's graph, the programmer's cables, and every stage at what it is set to."""
    from light_table_scene import compose, compose_programmed_lasers
    placements = lower(scene)
    if scene["wires"].get("lasers"):
        doc = compose_programmed_lasers(
            placements, laser_channels={int(c): i for c, i in scene["wires"]["lasers"].items()},
            pot_channels={int(c): i for c, i in scene["wires"].get("pots", {}).items()},
            floor_y_m=-scene["beam_height_m"] + .002, slack_fraction=.10)
    else:
        doc = compose(placements)
    for part in scene["parts"]:
        if part["item"]=="optical-fold-joint":
            continue  # The carrier, dependent mirror and optical ports were posed together in lower().
        for action, value in part["joints"].items():
            obp.pose_bench_joint(doc, f"{part['id']}/{_joint(part['item'], action)['name']}", value)
    return doc


def beam_job(scene, **settings):
    """(arrays, config, summary) of the scene's light for the native beam tracer (dark_studio_beams.table_beam_job)."""
    import dark_studio_beams as beams
    if not scene["wires"].get("lasers"):
        raise ValueError("no laser on the table is wired to the programmer")
    if missing := sorted(set(WORKING_NAMES.values()) - set(_by_id(scene))):
        raise ValueError(f"the lasers have no {' and no '.join(missing)} on the table")
    if set(scene["wires"]["lasers"]) != set(scene["wires"].get("pots", {})):
        raise ValueError("every wired laser channel needs its trim pot")
    keys = {part["id"]: part["item"] for part in scene["parts"]
            if any(k in p.attributes for p in _item(part["item"])[0].parts for k in beams._DECLARED)}
    return beams.table_beam_job(lower(scene), document(scene), keys, camera=dict(OVERHEAD_CAMERA), **settings)


# ------------------------------------------------------------------------------------------------ aiming
def aiming_equations():
    """A ruling turns light along its lines' normal r: sin(out) = sin(in) + m wavelength / pitch. ``landing`` follows
    order m from the ruling to the line a target slides on; ``colour`` reads the wavelength back from where the target
    stands. Everything lies level at the beam height: (nx, nz) is the ruling's normal, (rx, rz) its ruling direction,
    (dx, dz) the light that arrives, (gx, gz) from the ruling to the target now, (ux, uz) the way the target slides."""
    import sympy as sp
    wavelength, pitch, m, dx, dz, nx, nz, rx, rz, gx, gz, ux, uz = sp.symbols(
        "wavelength pitch m dx dz nx nz rx rz gx gz ux uz", real=True)
    out = dx * rx + dz * rz + m * wavelength / pitch
    along = sp.sqrt(1 - out ** 2)
    ox, oz = along * nx + out * rx, along * nz + out * rz
    turn = ux * oz - uz * ox
    slide = (oz * gx - ox * gz) / -turn
    x, z = gx + slide * ux, gz + slide * uz
    seen = (gx * rx + gz * rz) / sp.sqrt(gx ** 2 + gz ** 2)
    eq = lambda name, value: sp.Eq(sp.Symbol(name), value, evaluate=False)      # noqa: E731
    return {"landing": (eq("slide", slide), eq("distance", sp.sqrt(x ** 2 + z ** 2)), eq("sine", out)),
            "colour": (eq("wavelength", (seen - dx * rx - dz * rz) * pitch / m),)}


_laws = None


def _law(name, **columns):
    global _laws
    if _laws is None:
        from camera_designer.beam_diagram import _Laws
        _laws = _Laws(aiming_equations, "light_table_aim")
    return {k: float(np.asarray(v)[0]) for k, v in _laws(name, 1, **{k: np.array([v]) for k, v in columns.items()}).items()}


def laser_wavelength_m(scene, laser):
    """A placed laser's line, from its emitter profile."""
    from camera_designer.studio_named_emitters import named_emitter
    part = _by_id(scene).get(laser)
    emitter = part and next((p.attributes["emitter"] for p in _item(part["item"])[0].parts if "emitter" in p.attributes),
                            None)
    if not emitter or not emitter.get("coherent"):
        raise ValueError(f"{laser!r} is not a laser on the table")
    return float(named_emitter(emitter["profile"])[0]["definition"]["spectral"]["center_um"]) * 1e-6


def _light_on(scene, laser, grating):
    """A laser's light at the middle of a grating's ruling, or ValueError when it does not go through there."""
    parts, frames = _by_id(scene), _frames(scene)
    for ident in (laser, grating):
        if ident not in parts:
            raise ValueError(f"there is no {ident!r} on the table")
    laser_wavelength_m(scene, laser)
    optic = next((p.attributes["optic"] for p in _item(parts[grating]["item"])[0].parts
                  if p.attributes.get("optic", {}).get("form") in ("ruled-grating", "sinusoidal-phase-grating")), None)
    if optic is None:
        raise ValueError(f"{grating} has no ruled film: take a grating with a ruling from the inventory")
    r, at, _ = frames[laser]
    emitter = next(p.attributes["emitter"] for p in _item(parts[laser]["item"])[0].parts if "emitter" in p.attributes)
    start, light = r @ np.asarray(emitter["face_center_m"]) + at, r @ np.asarray(emitter["direction"], np.float64)
    r, at, _ = frames[grating]
    middle, normal, ruling = r @ np.asarray(optic["center_m"]) + at, r[:, 2], r[:, 0]
    if optic["form"] == "sinusoidal-phase-grating":
        middle = middle + .5 * optic["thickness_m"] * normal
    if light @ normal <= 0.:
        raise ValueError(f"{laser} meets the back of {grating}: the film faces the way the light leaves")
    miss = np.linalg.norm(np.cross(middle - start, light))
    if (middle - start) @ light <= 0. or miss > .5 * emitter["beam_diameter_m"]:
        raise ValueError(f"{laser} passes {miss * 1e3:.1f} mm from the middle of {grating}")
    return dict(optic=optic, light=light, middle=middle, normal=normal, ruling=ruling)


def _geometry(scene, laser, grating, target):
    found = _light_on(scene, laser, grating)
    part = _by_id(scene).get(target)
    face = part and (_port(part["item"], "sensor-face") or _port(part["item"], "screen-face"))
    if not face:
        raise ValueError(f"{target!r} is not a card on the table to aim at")
    r, at, _ = _frames(scene)[target]
    return dict(found, card=r @ np.asarray(face.position, np.float64) + at,
                card_out=r @ np.asarray(face.direction, np.float64))


def _drives(scene, target):
    """[(id, action, step, way)] of the straight stages under a target, coarsest first; way is the scene direction."""
    parts, frames, found = _by_id(scene), _frames(scene), []
    ident = target
    while "on" in parts[ident]["mount"]:
        ident = parts[ident]["mount"]["on"]
        item = parts[ident]["item"]
        for action in _settable(item):
            joint = _joint(item, action)
            if joint["unit"] == "m" and action in STEPS:
                found.append((ident, action, STEPS[action][1], frames[ident][0] @ np.asarray(joint["axis"], np.float64)))
    return sorted(found, key=lambda row: -row[2])


def _columns(g, way):
    gap = g["card"] - g["middle"]
    return dict(pitch=g["optic"]["pitch_m"], dx=g["light"][0], dz=g["light"][2], nx=g["normal"][0], nz=g["normal"][2],
                rx=g["ruling"][0], rz=g["ruling"][2], gx=gap[0], gz=gap[2], ux=way[0], uz=way[2])


def aim(scene, laser, grating, target, order=1, *, wavelength_m=None, correct_m=0.):
    """(scene, report): slide `target` until the middle of its face stands where the grating sends that order.

    The wavelength is the laser's own unless one is given. ``correct_m`` moves the goal along the slide: what a
    measurement of the light found. The way is split over the stages under the target, coarsest first, each to its
    nearest whole step; ``report["left_m"]`` is what no step reaches."""
    if order != int(order) or not order:
        raise ValueError("an order is a whole number other than 0")
    g = _geometry(scene, laser, grating, target)
    wavelength = laser_wavelength_m(scene, laser) if wavelength_m is None else float(wavelength_m)
    sine = float(g["light"] @ g["ruling"]) + order * wavelength / g["optic"]["pitch_m"]
    if abs(sine) >= 1.:
        raise ValueError(f"order {order} of {wavelength * 1e9:.1f} nm does not leave this grating")
    drives = _drives(scene, target)
    level = [d for d in drives if abs(d[3][1]) < 1e-9 and abs(d[3] @ g["card_out"]) < 1e-9]
    if not level:
        raise ValueError(f"nothing under {target} slides along its face")
    way = level[0][3]
    level = [d for d in level if abs(abs(d[3] @ way) - 1.) < 1e-12]
    # every stage starts from the middle of its travel, so the fine ones have room both ways
    parts = _by_id(scene)
    settings, reach = {}, 0.
    for ident, action, step, axis in level:
        limit = _joint(parts[ident]["item"], action)["limit"]
        middle = round(.5 * (limit["lower"] + limit["upper"]) / step) * step
        settings[ident, action] = [middle, limit, step, float(np.sign(axis @ way))]
        reach += (middle - parts[ident]["joints"].get(action, 0.)) * settings[ident, action][3]
    found = _law("landing", wavelength=wavelength, m=float(order), **_columns(g, way))
    left = found["slide"] + correct_m - reach
    moves = []
    for (ident, action), row in settings.items():
        middle, limit, step, sign = row
        steps = round(left * sign / step)
        steps = max(math.ceil((limit["lower"] - middle) / step), min(math.floor((limit["upper"] - middle) / step), steps))
        value = (round(middle / step) + steps) * step
        left -= (value - middle) * sign
        moves.append({"id": ident, "action": action, "value_m": value, "steps": round(value / step),
                      "step_m": step, "drive": STEPS[action][0]})
    finest = moves[-1]["step_m"]
    if abs(left) > .5 * finest * (1. + 1e-6):
        raise ValueError(f"order {order} of {wavelength * 1e9:.1f} nm lands {abs(left) * 1e3:.2f} mm past {target}'s travel")
    for one in moves:
        scene = set_joint(scene, one["id"], one["action"], one["value_m"])
    return scene, {"wavelength_m": wavelength, "order": int(order), "angle_deg": math.degrees(math.asin(found["sine"])),
                   "distance_m": found["distance"], "moves": moves, "left_m": left}


def colour_at(scene, laser, grating, target, order=1):
    """The wavelength whose order lands on the middle of the target where it stands now: the table as a spectrometer."""
    g = _geometry(scene, laser, grating, target)
    columns = {k: v for k, v in _columns(g, np.zeros(3)).items() if k not in ("nx", "nz", "ux", "uz")}
    return _law("colour", m=float(order), **columns)["wavelength"]


def _aim(scene, **given):
    return aim(scene, **given)[0]


OPERATORS["aim"] = _aim
