"""Somebody going through a portal: the creature workshop's person in the poses of both kinds of travel.

A pose says which way each limb points, in the body's own frame: +x its left, +y up, +z the way it faces. In a tube that
frame is laid along the tube, bone by bone, so the body bends as the tube does.

    pose(name)                        the body standing in one of POSES: (turns, places)
    along(name, path, at, head)       the same body in or before a tube, its middle `at` metres along; `head` 1 goes first, -1 last
    stood(name, at, facing)           the same body on the ground, facing that way
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from creature import gltf_io

MODEL = "creature/stock/animals/person.glb"
MIDDLE = 0.98                                # the height of the body that `at` means
NEXT = {"Upper arm": "Forearm", "Forearm": "Hand", "Thigh": "Shin", "Shin": "Foot"}


def _both(**limbs):
    """The same for both sides: a limb's direction for the left, its mirror for the right."""
    out = {}
    for limb, way in limbs.items():
        bone = limb.replace("_", " ")
        out[f"{bone}.L"], out[f"{bone}.R"] = tuple(way), (-way[0], way[1], way[2])
    return out


#: bone -> the way it points (a limb), or its turn in degrees about x, y, z (the spine and the head); limbs not named hang as modelled
POSES = {
    # the tube, head first
    "dive": {"Ribs": (-10, 0, 0), "Neck": (-14, 0, 0), "Head": (-16, 0, 0), **_both(Upper_arm=(.20, .97, .12), Forearm=(-.14, .98, .10), Hand=(-.05, 1, .05)),
             "Thigh.L": (.10, -1, -.10), "Shin.L": (.02, -1, -.45), "Thigh.R": (-.08, -1, .16), "Shin.R": (-.02, -1, -.12), "Foot.L": (0, -.9, -.45), "Foot.R": (0, -1, -.1)},
    "ride": {"Head": (-8, 0, 0), **_both(Upper_arm=(.16, .98, .02), Forearm=(-.12, .99, .06), Hand=(-.04, 1, 0), Thigh=(.03, -1, .02), Shin=(0, -1, -.05), Foot=(0, -1, -.05))},
    "pulled": {"Neck": (-10, 0, 0), "Head": (-20, 0, 0), **_both(Upper_arm=(.26, -.96, -.06), Forearm=(.06, -1, .10), Hand=(0, -1, .05)),
               "Thigh.L": (.06, -1, .10), "Shin.L": (0, -1, -.25), "Thigh.R": (-.05, -1, -.04), "Shin.R": (0, -1, -.10), "Foot.L": (0, -1, .10), "Foot.R": (0, -1, .10)},
    # the tube, feet first
    "sledge": {"Loin": (8, 0, 0), "Ribs": (10, 0, 0), "Neck": (12, 0, 0), "Head": (6, 0, 0), **_both(Upper_arm=(.30, -.90, .35), Forearm=(-.62, .45, .65), Hand=(-.7, .6, .25)),
               **_both(Thigh=(.06, -1, .16), Shin=(0, -1, -.02), Foot=(0, -.55, .85))},
    "shoot": {"Ribs": (-6, 0, 0), "Head": (10, 0, 0), **_both(Upper_arm=(.75, .62, .15), Forearm=(.35, .92, .10), Hand=(.2, 1, 0)),
              "Thigh.L": (.14, -.80, .60), "Shin.L": (.02, -1, -.10), "Thigh.R": (-.12, -.95, .28), "Shin.R": (0, -1, -.35), "Foot.L": (0, -.5, .85), "Foot.R": (0, -.7, .7)},
    "landed": {"Pelvis": (20, 0, 0), "Loin": (12, 0, 0), "Ribs": (8, 0, 0), "Neck": (-16, 0, 0), "Head": (-18, 0, 0), **_both(Upper_arm=(.80, -.48, .30), Forearm=(.42, -.55, .72), Hand=(.2, -.5, .85)),
               **_both(Thigh=(.38, -.62, .72), Shin=(.05, -.88, -.46), Foot=(.15, -.30, 1))},
    # the door
    "reach": {"Ribs": (2, -10, 0), "Head": (6, 6, 0), "Upper arm.R": (-.18, -.30, .94), "Forearm.R": (.06, .12, 1), "Hand.R": (.05, .55, .85), "Upper arm.L": (.20, -.97, -.06), "Forearm.L": (.02, -1, .22),
              "Thigh.L": (.05, -1, .14), "Shin.L": (0, -1, -.10), "Thigh.R": (-.06, -1, -.10), "Shin.R": (0, -1, -.16)},
    # flat against it, the whole front of the body in one plane, so that all of it shows on the other side
    "press": {"Head": (-2, 0, 0), **_both(Upper_arm=(.56, -.56, .32), Forearm=(.10, .97, .22), Hand=(0, 1, .06)),
              "Thigh.L": (.16, -.88, .34), "Shin.L": (.02, -1, -.20), "Foot.L": (.1, -.8, .5), "Thigh.R": (-.08, -1, -.02), "Shin.R": (-.02, -1, -.16), "Foot.R": (0, -.8, .5)},
    "step": {"Pelvis": (6, 0, 0), "Ribs": (0, 14, 0), "Head": (-4, -10, 0), "Upper arm.R": (-.20, -.62, .76), "Forearm.R": (.05, -.10, 1), "Hand.R": (.05, .1, 1), "Upper arm.L": (.22, -.86, -.48), "Forearm.L": (.05, -.95, .05),
             "Thigh.L": (.03, -.80, .62), "Shin.L": (0, -1, .04), "Foot.L": (0, -.25, 1), "Thigh.R": (-.03, -.88, -.46), "Shin.R": (0, -.70, -.72), "Foot.R": (0, -.85, .5)},
    "part": {"Pelvis": (4, 0, 0), "Head": (4, 0, 0), **_both(Upper_arm=(.66, -.30, .68), Forearm=(.22, .05, .97), Hand=(-.1, .1, 1)),
             "Thigh.L": (.05, -.97, .24), "Shin.L": (0, -1, -.04), "Thigh.R": (-.05, -.98, -.16), "Shin.R": (0, -.96, -.28)},
}


@lru_cache(maxsize=1)
def person():
    return gltf_io.read(Path(__file__).resolve().parent / MODEL)


def _euler(degrees):
    x, y, z = np.radians(degrees)
    rx = np.array([[1, 0, 0], [0, np.cos(x), -np.sin(x)], [0, np.sin(x), np.cos(x)]])
    ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    rz = np.array([[np.cos(z), -np.sin(z), 0], [np.sin(z), np.cos(z), 0], [0, 0, 1]])
    return ry @ rx @ rz


def _onto(a, b):
    """The smallest turn that takes direction a to b."""
    a, b = np.asarray(a, float) / np.linalg.norm(a), np.asarray(b, float) / np.linalg.norm(b)
    v, c = np.cross(a, b), a @ b
    if c < -0.9999:
        side = np.cross(a, (1, 0, 0) if abs(a[0]) < .9 else (0, 1, 0))
        side /= np.linalg.norm(side)
        return 2 * np.outer(side, side) - np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def pose(name):
    body, says = person(), POSES[name] if isinstance(name, str) else name
    if unknown := says.keys() - {bone for bone, _, _ in body.bones}:
        raise ValueError(f"The person has no {sorted(unknown)}")
    at_rest = {bone: np.asarray(at, float) for bone, _, at in body.bones}
    turns, places = [], []
    for bone, parent, at in body.bones:
        up = turns[parent] if parent >= 0 else np.eye(3)
        kind, _, side = bone.partition(".")
        turn = up
        if bone in says and kind in ("Upper arm", "Forearm", "Hand", "Thigh", "Shin", "Foot"):
            before = np.asarray(at_rest[f"{NEXT[kind]}.{side}"] - at_rest[bone]) if kind in NEXT else np.array([0, 0, 1.0]) if kind == "Foot" else \
                at_rest[f"Hand.{side}"] - at_rest[f"Forearm.{side}"]
            turn = _onto(up @ before, says[bone]) @ up
        elif bone in says:
            turn = up @ _euler(says[bone])
        places.append(np.asarray(at, float) if parent < 0 else places[parent] + up @ (np.asarray(at, float) - at_rest[body.bones[parent][0]]))
        turns.append(turn)
    return np.array(turns), np.array(places)


def along(name, path, at, head=1):
    turns, places = pose(name)
    out_turns, out_places = [], []
    for turn, (x, y, z) in zip(turns, places):
        (_, up, way), place = path.frame(at + head * (y - MIDDLE))
        tall, front = way * head, -up                       # belly down
        lay = np.stack([np.cross(tall, front), tall, front], axis=1)
        out_turns.append(lay @ turn), out_places.append(place + lay[:, 0] * x + front * z)
    return np.array(out_turns), np.array(out_places)


def stood(name, at=(0.0, 0.0, 0.0), facing=(0.0, 0.0, 1.0)):
    turns, places = pose(name)
    body = person()
    points, _ = gltf_io.skinned(body, body.meshes[0].primitives[0], turns, places)
    fx, _, fz = np.asarray(facing, float) / np.hypot(facing[0], facing[2])
    turn = np.array([[fz, 0, fx], [0, 1, 0], [-fx, 0, fz]])
    return turn @ turns, (places - [0, points[:, 1].min(), 0]) @ turn.T + np.asarray(at, float)
