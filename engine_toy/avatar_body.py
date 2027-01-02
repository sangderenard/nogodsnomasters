"""The person an avatar card may name as its body: the creature workshop's own figure (creature/stock/animals/person.glb).

It is the mesh that workshop makes and moves, stood upright with its arms let down, and scaled so its eyes are where a walker's
are. Here it is a machine's body like any other: a part for each region of it, every triangle in the part whose bones carry it
most. A part's shape is `model-mesh` (vehicle_mesh), which asks this module for its triangles.

    person()        the body, as avatar_card.BODIES gives it
    walker()        the same body with its knees and elbows apart, for a card whose machine makes it walk (avatar_gait)
    triangles(...)  one part's corners and normals, about the part's middle
    figure(limit)   the whole of it in few triangles, for a small picture (holodeck_double)
"""
from functools import lru_cache
from pathlib import Path

import numpy as np

MODEL = "creature/stock/animals/person.glb"
EYES = 1.65                        # m: how high a walker's eyes are, and so its own
SCALE = EYES / 1.615               # its eyes are 1.615 m up as it is modelled
#: the skin at the base of its skull, where the shove workshop puts a power cord: how high, and how far behind its middle
SKULL_UP, SKULL_BACK = 1.550 * SCALE, 0.063 * SCALE
BACK = 0.132 * SCALE               # its back, from its middle, at its deepest
ARMS_IN = np.radians(9.0)          # each arm let down by this much from how it is modelled
MATERIAL = "avatar-hide"
#: the regions, and the bones that carry each
REGIONS = {
    "pelvis": ("Pelvis",), "torso": ("Loin", "Ribs", "Collarbone.L", "Collarbone.R", "Shoulder blade.L", "Shoulder blade.R"),
    "neck": ("Neck",), "head": ("Head",),
    **{f"{side}_{region}": tuple(f"{bone}.{side[0].upper()}" for bone in bones) for side in ("left", "right")
       for region, bones in (("arm", ("Upper arm", "Forearm")), ("hand", ("Hand",)), ("leg", ("Thigh", "Shin")), ("foot", ("Foot",)))},
}

#: the same with each limb in two: whoever walks has a pose for each of these, and one for all that goes with its chest
JOINTED = {
    **{name: bones for name, bones in REGIONS.items() if not name.endswith(("_arm", "_hand", "_leg", "_foot"))},
    **{f"{side}_{region}": (f"{bone}.{side[0].upper()}",) for side in ("left", "right")
       for region, bone in (("thigh", "Thigh"), ("shin", "Shin"), ("ankle", "Foot"), ("upper_arm", "Upper arm"), ("forearm", "Forearm"), ("palm", "Hand"))},
}
LIMBS = ("pelvis", *(name for name in JOINTED if "_" in name))
OVER = 0.22                        # a triangle is in every part that carries at least this much of it, so a bent joint shows no gap


def finish():
    """How its skin is drawn: the colour and roughness the model gives it."""
    from engine_mesh import Material

    skin = _model().materials[0]["pbrMetallicRoughness"]
    return Material("avatar_hide", "Avatar skin", tuple(skin["baseColorFactor"][:3]), roughness=skin["roughnessFactor"], spec_strength=0.12, shininess=12.0)


@lru_cache(maxsize=1)
def _model():
    from creature import gltf_io

    return gltf_io.read(Path(__file__).resolve().parent / MODEL)


@lru_cache(maxsize=1)
def stance():
    """Each bone's turn and the place of its head as the body stands, in the model's own metres, its bones in order."""
    model = _model()
    turns, places = [], []
    for name, parent, at in model.bones:
        angle = {"Upper arm.L": -ARMS_IN, "Upper arm.R": ARMS_IN}.get(name, 0.0)
        c, s = np.cos(angle), np.sin(angle)
        own = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
        turns.append(own if parent < 0 else turns[parent] @ own)
        places.append(np.asarray(at, float) if parent < 0 else places[parent] + turns[parent] @ (np.asarray(at) - model.bones[parent][2]))
    return np.array(turns), np.array(places)


@lru_cache(maxsize=1)
def _skin():
    """The standing body's points and normals in the walker's metres, its faces, and how high its soles were in the model."""
    from creature import gltf_io

    primitive = _model().meshes[0].primitives[0]
    points, normals = gltf_io.skinned(_model(), primitive, *stance())
    floor = points[:, 1].min()
    return (points - [0.0, floor, 0.0]) * SCALE, normals, primitive.faces, floor


def _carried(regions):
    """How much of each point each of `regions` carries."""
    primitive, names = _model().meshes[0].primitives[0], [name for name, _, _ in _model().bones]
    region_of = np.array([next(k for k, bones in enumerate(regions.values()) if name in bones) for name in names])
    carried = np.zeros((len(_skin()[0]), len(regions)))
    for k in range(primitive.joints.shape[1]):
        np.add.at(carried, (np.arange(len(carried)), region_of[primitive.joints[:, k]]), primitive.weights[:, k])
    return carried


@lru_cache(maxsize=2)
def _standing(jointed=False):
    """(corners, normals, which region each triangle is in): (T, 3, 3), (T, 3, 3), (T, regions)."""
    points, normals, faces, _ = _skin()
    carried = _carried(JOINTED if jointed else REGIONS)[faces].sum(axis=1)
    mine = carried == carried.max(axis=1, keepdims=True)
    return points[faces], normals[faces], mine | (carried > 3 * OVER) if jointed else mine


def gait(example, over):
    """A walk of the creature workshop's (creature/motions.py) as poses in the walker's frame: for each of its moments the chest's and
    then each of `LIMBS`'s, (moments, 1 + limbs, 4, 4) in rows, taking the standing body to where it is then. `over`: one round of it, m."""
    names, (stood, heads), floor = [name for name, _, _ in _model().bones], stance(), _skin()[3]
    bones = [names.index(bone) for bone in ("Ribs", *(JOINTED[limb][0] for limb in LIMBS))]
    out = np.zeros((len(example["turns"]), len(bones), 4, 4))
    for k, (turns, places) in enumerate(zip(example["turns"], example["places"])):
        for j, b in enumerate(bones):
            turn = turns[b] @ stood[b].T
            move = (places[b] - [0.0, floor, 0.0] - turn @ (heads[b] - [0.0, floor, 0.0])) * SCALE
            out[k, j, :3, :3], out[k, j, 3, :3], out[k, j, 3, 3] = turn.T, move, 1.0
    joint = lambda bone: np.append((heads[names.index(bone)] - [0.0, floor, 0.0]) * SCALE, 1.0)          # noqa: E731
    for side in ("left", "right"):
        # the shoulder blades are the chest's, so each arm hangs where that has its shoulder
        arm = [1 + LIMBS.index(f"{side}_{part}") for part in ("upper_arm", "forearm", "palm")]
        at = joint(f"Upper arm.{side[0].upper()}")
        out[:, arm, 3, :3] += (at @ out[:, 0] - at @ out[:, arm[0]])[:, None, :3]
    soles = {}
    for side in ("left", "right"):
        sole = _part(f"{side}_ankle")[0].reshape(-1, 3)
        soles[1 + LIMBS.index(f"{side}_ankle")] = np.append(sole, np.ones((len(sole), 1)), axis=1), joint(f"Foot.{side[0].upper()}")
    # it was made for the bones' ends, and the skin goes on below them: it walks higher by as much as its standing foot would sink
    out[:, :, 3, 1] -= np.median(np.min([(sole @ out[:, foot])[:, :, 1].min(axis=1) for foot, (sole, _) in soles.items()], axis=0))
    # a foot is one piece here, with no toes to bend: where they would be in the floor it tips up by as much as keeps them out
    for foot, (sole, ankle) in soles.items():
        for k in range(len(out)):
            pin, whole = (ankle @ out[k, foot])[:3], out[k, foot].copy()
            for angle in np.radians(np.arange(0.0, 45.0, 1.0)):
                there = sole @ out[k, foot]
                if (there[there[:, 2] > pin[2] + 0.05, 1]).min() > -0.008:
                    break
                c, s = np.cos(angle), np.sin(angle)
                tip = np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])
                out[k, foot, :3, :3] = whole[:3, :3] @ tip
                out[k, foot, 3, :3] = (whole[3, :3] - pin) @ tip + pin
    return out, float(over) * SCALE


def _part(region):
    corners, normals, of = _standing(region not in REGIONS)
    mine = of[:, list(REGIONS if region in REGIONS else JOINTED).index(region)]
    low, high = corners[mine].reshape(-1, 3).min(axis=0), corners[mine].reshape(-1, 3).max(axis=0)
    return corners[mine], normals[mine], (low + high) / 2, (high - low) / 2


def triangles(region):
    """A region's corners about its middle, and their normals: (3 T, 3) each."""
    corners, normals, middle, _ = _part(region)
    return (corners - middle).reshape(-1, 3), normals.reshape(-1, 3)


def person(regions=REGIONS):
    from light_table_parts import _machine
    from machines import MachinePart

    body = _machine("resident-avatar", "Avatar", "The creature workshop's person, in the walker's metre frame.")
    for region in regions:
        _, _, middle, half = _part(region)
        core = region in ("pelvis", "torso", "neck", "head")
        body.parts.append(MachinePart(f"resident-avatar.{region}", "structural-member", tuple(middle.tolist()), tuple(half.tolist()), mass_kg=0.0,
                                      material=MATERIAL, part_role="avatar-body",
                                      attributes={"shape": "model-mesh", "model_mesh": region, "physical_material": "avatar-sim-tissue",
                                                  "game_hit_zone": "core" if core else "limb", "game_damage_weight": 1.0 if core else 0.5}))
    return body


def walker():
    return person(JOINTED)


@lru_cache(maxsize=4)
def figure(limit):
    """It in at most `limit` triangles: every corner gone to the middle of the cell it is in, the cells as small as that allows.
    Also which pose each corner has of the chest's and the limbs' (`gait`)."""
    corners, _, _ = _standing()
    points, carried = corners.reshape(-1, 3), _carried(JOINTED)[_skin()[2]].reshape(-1, len(JOINTED))
    # a hand hangs beside its thigh, and is not to be one piece with it
    arm = sum((k + 1) * (carried[:, [name.startswith(side) and name.endswith(("arm", "palm")) for name in JOINTED]].sum(axis=1) > 0.5) for k, side in enumerate(("left", "right")))
    best, small, large = None, 0.02, 0.30
    for _ in range(14):
        cell = (small + large) / 2
        _, of = np.unique(np.column_stack([np.floor(points / cell).astype(int), arm]), axis=0, return_inverse=True)
        of = of.reshape(-1)
        count = np.bincount(of).astype(float)
        middle = np.stack([np.bincount(of, points[:, k]) / count for k in range(3)], axis=1)
        faces = of.reshape(-1, 3)
        faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
        _, once = np.unique(np.sort(faces, axis=1), axis=0, return_index=True)
        if len(once) <= limit:
            share = np.stack([np.bincount(of, carried[:, k]) for k in range(len(JOINTED))], axis=1).argmax(axis=1)
            posed = np.array([LIMBS.index(name) + 1 if name in LIMBS else 0 for name in JOINTED])[share]
            best, large = (middle[faces[np.sort(once)]], posed[faces[np.sort(once)]]), cell
        else:
            small = cell
    if best is None:
        raise ValueError(f"The person does not go into {limit} triangles")
    return best
