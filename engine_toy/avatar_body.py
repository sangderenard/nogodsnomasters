"""The person an avatar card may name as its body: the creature workshop's own figure (creature/stock/animals/person.glb).

It is the mesh that workshop makes and moves, stood upright with its arms let down, and scaled so its eyes are where a walker's
are. Here it is a machine's body like any other: a part for each region of it, every triangle in the part whose bones carry it
most. A part's shape is `model-mesh` (vehicle_mesh), which asks this module for its triangles.

    person()        the body, as avatar_card.BODIES gives it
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
def _standing():
    """(corners, normals, the region of each triangle): (T, 3, 3), (T, 3, 3), (T,)."""
    from creature import gltf_io

    model = _model()
    primitive = model.meshes[0].primitives[0]
    names = [name for name, _, _ in model.bones]
    turns, places = [], []
    for name, parent, at in model.bones:
        angle = {"Upper arm.L": -ARMS_IN, "Upper arm.R": ARMS_IN}.get(name, 0.0)
        c, s = np.cos(angle), np.sin(angle)
        own = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
        turns.append(own if parent < 0 else turns[parent] @ own)
        places.append(np.asarray(at, float) if parent < 0 else places[parent] + turns[parent] @ (np.asarray(at) - model.bones[parent][2]))
    points, normals = gltf_io.skinned(model, primitive, np.array(turns), np.array(places))
    points = (points - [0.0, points[:, 1].min(), 0.0]) * SCALE
    region_of = np.array([next(k for k, bones in enumerate(REGIONS.values()) if name in bones) for name in names])
    carried = np.zeros((len(points), len(REGIONS)))
    for k in range(primitive.joints.shape[1]):
        np.add.at(carried, (np.arange(len(points)), region_of[primitive.joints[:, k]]), primitive.weights[:, k])
    faces = primitive.faces
    return points[faces], normals[faces], carried[faces].sum(axis=1).argmax(axis=1)


def _part(region):
    corners, normals, of = _standing()
    mine = of == list(REGIONS).index(region)
    low, high = corners[mine].reshape(-1, 3).min(axis=0), corners[mine].reshape(-1, 3).max(axis=0)
    return corners[mine], normals[mine], (low + high) / 2, (high - low) / 2


def triangles(region):
    """A region's corners about its middle, and their normals: (3 T, 3) each."""
    corners, normals, middle, _ = _part(region)
    return (corners - middle).reshape(-1, 3), normals.reshape(-1, 3)


def person():
    from light_table_parts import _machine
    from machines import MachinePart

    body = _machine("resident-avatar", "Avatar", "The creature workshop's person, in the walker's metre frame.")
    for region in REGIONS:
        _, _, middle, half = _part(region)
        core = region in ("pelvis", "torso", "neck", "head")
        body.parts.append(MachinePart(f"resident-avatar.{region}", "structural-member", tuple(middle.tolist()), tuple(half.tolist()), mass_kg=0.0,
                                      material=MATERIAL, part_role="avatar-body",
                                      attributes={"shape": "model-mesh", "model_mesh": region, "physical_material": "avatar-sim-tissue",
                                                  "game_hit_zone": "core" if core else "limb", "game_damage_weight": 1.0 if core else 0.5}))
    return body


@lru_cache(maxsize=4)
def figure(limit):
    """It in at most `limit` triangles: every corner gone to the middle of the cell it is in, the cells as small as that allows."""
    corners, _, _ = _standing()
    points = corners.reshape(-1, 3)
    best, small, large = None, 0.02, 0.30
    for _ in range(14):
        cell = (small + large) / 2
        _, of = np.unique(np.floor(points / cell).astype(int), axis=0, return_inverse=True)
        of = of.reshape(-1)
        count = np.bincount(of).astype(float)
        middle = np.stack([np.bincount(of, points[:, k]) / count for k in range(3)], axis=1)
        faces = of.reshape(-1, 3)
        faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
        _, once = np.unique(np.sort(faces, axis=1), axis=0, return_index=True)
        if len(once) <= limit:
            best, large = middle[faces[np.sort(once)]], cell
        else:
            small = cell
    if best is None:
        raise ValueError(f"The person does not go into {limit} triangles")
    return best
