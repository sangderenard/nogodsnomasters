"""The House's own people and animals, on the same system: `guest_avatars` bodies, weighed, jointed and standing.

A toy is rigid parts on pivots. Its pivots are the family tree's bones by another name, so each takes its stops from the branch it
belongs to, about its own joints: a hare's arm is a hare's, on a hare that stands upright. What comes back out are the pivots' turns, which
is all the House needs to move it.

    fox = toys.load("red-fox.glb")
    d = fox.dynamics(); d.step(1/120)
    toys.pivots(fox, d.angles, d.root, d.turn)     # {"Hips": (place, turn), "Chest": (...), ...} each in its parent's frame
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import anybody, gltf_io, taxonomy
from .skeleton import quaternion

#: the pivots of a guest body, by the bone each is
BONES = {"Hips": "Pelvis", "Chest": "Ribs", "Head": "Head", "Tail": "Tail", "Ear": "Ear", "Shoulder": "Upper arm", "Elbow": "Forearm", "Paw": "Hand", "Hip": "Thigh", "Knee": "Shin", "Ankle": "Foot"}
#: and the guests, by the branch of the tree they hang from
KIN = {"member": "Person", "red-fox": "Red fox", "raccoon": "Raccoon", "badger": "Badger", "river-otter": "River otter", "squirrel": "Squirrel", "hare": "Hare", "black-bear": "Black bear", "skunk": "Skunk"}

#: how much of a brush, or an ear as thick as these, is more than fur
FUR = .15
#: a guest is a costume more than flesh: as heavy for its height as a slim person (kg/m2), with a head no heavier than this share of it
SLIM, HEAD = 20., .10


def load(source, kind=None, *, made=None):
    """An `anybody.Body` of a guest's GLB. `kind` is its branch, read off the file's name if not given."""
    kind = kind or KIN[Path(source).stem]
    rig = gltf_io.read(source)
    # one coat covers trunk and pelvis: what of it hangs under the chest's pivot is the pelvis's
    names = [b[0] for b in rig.bones]
    chest, hips = names.index("Chest"), names.index("Hips")
    for p in (p for m in rig.meshes for p in m.primitives):
        p.joints[(p.joints[:, 0] == chest) & (p.positions[:, 1] < rig.bones[chest][2][1]), 0] = hips
    high = float(np.ptp(np.concatenate([p.positions[:, 1] for m in rig.meshes for p in m.primitives])))
    rig.extras = {**rig.extras, "joints": joints(rig, kind), "light": {"Tail": FUR, "Ear.L": FUR, "Ear.R": FUR}, "weight": {"kg": SLIM*high**2, "shares": {"Head": HEAD}}}
    return anybody.Body(rig, made=made).poise()


def joints(rig, kind):
    """Every pivot's axes and stops, for the way this toy stands."""
    stops, at = taxonomy.stops(kind), {name: np.asarray(place, float) for name, _, place in rig.bones}
    middle = {name: _middle(rig, i) for i, (name, _, _) in enumerate(rig.bones)}
    out = {}
    for name, up, place in rig.bones:
        stem = name.split(".")[0]
        if up < 0:
            continue
        above = rig.bones[up][0]
        after = [b[0] for b in rig.bones if b[1] >= 0 and rig.bones[b[1]][0] == name]
        end = at[after[0]] if len(after) == 1 else middle[name]
        out[name] = taxonomy.joint(at[name]-at[above], end-at[name], stops[BONES[stem]])
        out[name]["axes"] = [list(map(float, a)) for a in out[name]["axes"]]
    return out


def _middle(rig, i):
    mine = [p.positions for m in rig.meshes for p in m.primitives if (p.joints[:, 0] == i).any()]
    return np.concatenate(mine).mean(0)


def pivots(body, angles, root, turn):
    """{pivot: (place, turn xyzw)} in its parent's frame, as a glTF node takes them, for a pose of the body."""
    s = body.skeleton
    turns, places = s.forward(angles, root, turn)
    out = {}
    for i, (bone, up) in enumerate(zip(s.bones, s.parent)):
        r, x = (turns[up], places[up]) if up >= 0 else (np.eye(3), np.zeros(3))
        out[bone.name] = r.T @ (places[i]-x), quaternion(r.T @ turns[i])
    return out
