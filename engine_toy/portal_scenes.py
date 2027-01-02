"""The portals' concept sheet as scenes: each look of the tube and of the door in use, frozen.

`scene(kind, skin)` gives its surfaces about its own middle on the ground: (finish, corners, normals), each (triangles, 3, 3).
A tube shows three people at once: one going in, one on the way (the swelling), one coming out. A door shows one going
in on the left, and on the right its other end, where the rest of them is already out.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from creature import gltf_io
import portal_bodies as bodies
import portal_travel as travel

SKIN = "avatar-hide"
ACROSS = 1.35                    # m from a door's middle to its other end's, each side of the scene's middle

#: skin -> (mouth, the way it looks, other mouth, the way it looks, mouths' radii, throat, first one, one on the way, last one)
#: each of them: pose, metres along (from the far end for the last), which end goes first
TUBE_SCENES = {
    "gulp": ((-2.7, 1.42, 0.0), (-0.80, -0.60, 0.0), (2.6, 1.30, 0.0), (0.88, -0.48, 0.0), (0.46, 0.44), 0.19,
             ("dive", -0.16, 1), 0.50, ("ride", -0.12, 1)),
    "hose": ((-2.4, 2.25, 0.0), (0.0, -1.0, 0.0), (2.4, 2.45, 0.0), (0.0, -1.0, 0.0), (0.44, 0.44), 0.20,
             ("pulled", -0.30, 1), 0.52, ("sledge", -0.10, -1)),
    "bugle": ((-2.7, 1.55, 0.0), (-0.72, 0.69, 0.0), (2.5, 0.69, 0.0), (0.99, 0.12, 0.0), (0.46, 0.46), 0.25,
              ("shoot", -0.42, -1), 0.50, ("sledge", -0.30, -1)),
}


def _person(pose, keep=None):
    for _, corners, normals in bodies.surfaces(travel.person(), pose):
        if keep is not None:
            stays = keep(corners.mean(axis=1))
            corners, normals = corners[stays], normals[stays]
        yield SKIN, corners, normals


def tube(skin):
    a, facing_a, b, facing_b, mouths, throat, first, middle, last = TUBE_SCENES[skin]
    path = bodies.Path(bodies.curve(a, facing_a, b, facing_b))
    # who is in it swells it: a little where the legs are, most at the shoulders
    gulps = [(path.length * middle - 0.30, 0.42, throat + 0.06), (path.length * middle + 0.22, 0.34, throat + 0.15)]
    for name, at, head in (first, (last[0], path.length - last[1], last[2])):
        gulps.append((at + 0.35 * head, 0.40, 0.30))
    yield from bodies.surfaces(bodies.tube(skin), bodies.ride(skin, path, mouths=mouths, throat=throat, gulps=gulps))
    yield from _person(travel.along(first[0], path, first[1], first[2]))
    yield from _person(travel.along(last[0], path, path.length - last[1], last[2]))


#: skin -> the pose of who goes in, how far from the sheet their middle is, their other end's pose; the leaf's turn; the curtains' part
DOOR_SCENES = {"sheet": ("press", 0.02, 0.0, 0.0), "leaf": ("step", 0.04, 105.0, 0.0), "drape": ("part", 0.66, 0.0, 0.85)}


def _placed(surfaces, turn, at):
    for finish, corners, normals in surfaces:
        yield finish, corners @ turn.T + at, normals @ turn.T


def door(skin):
    name, away, leaf, part = DOOR_SCENES[skin]
    body = travel.stood(name, (0.0, 0.03 if skin == "leaf" else 0.0, away), (0.0, 0.0, -1.0))
    corners = np.concatenate([c for _, c, _ in _person(body)])
    through = skin == "leaf"
    # one leans on it, or is half through it; half through, the sheet closes round them and still rings from it
    pushed = bodies.membrane(corners) if skin == "sheet" else bodies.ripple((0.0, 1.05), 0.22 if through else 0.45)
    here, there = np.array([-ACROSS, 0.0, 0.0]), np.array([ACROSS, 0.0, 0.0])
    yield from _placed(bodies.surfaces(bodies.door(skin), bodies.hang(skin, pushed, leaf=leaf, part=part)), np.eye(3), here)
    yield from _placed(_person(body, (lambda c: c[:, 2] > 0.0) if through else None), np.eye(3), here)
    # the other end is seen from the side they come out by
    back = np.diag([-1.0, 1.0, -1.0])
    if through:
        yield from _placed(bodies.surfaces(bodies.door(skin), bodies.hang(skin, pushed, leaf=leaf)), back, there)
        yield from _placed(_person(body, lambda c: c[:, 2] <= 0.0), back, there)
    else:
        yield from _placed(bodies.surfaces(bodies.door(skin), bodies.hang(skin, pushed, part=0.0)), back, there)


def _keys(seconds, rate=15):
    return np.linspace(0.0, seconds, int(round(seconds * rate)) + 1)


def clips(kind, skin):
    """What each look does: (the portal's own clips, the traveller's), one time for both where somebody goes through."""
    body, person = {"tube": bodies.tube, "door": bodies.door}[kind](skin), travel.person()
    if kind == "tube":
        a, facing_a, b, facing_b, mouths, throat, first, _, last = TUBE_SCENES[skin]
        path = bodies.Path(bodies.curve(a, facing_a, b, facing_b))
        run = _keys((path.length + 2.4) / bodies.SPEED)                         # from before one mouth to past the other
        at = run * bodies.SPEED - 1.2
        head = first[2]
        held = lambda s: bodies.ride(skin, path, mouths=mouths, throat=throat, gulps=((s - 0.35 * head, 0.42, throat + 0.06), (s + 0.17 * head, 0.34, throat + 0.15)))
        grow, rest = _keys(0.9), _keys(3.0)
        return ([bodies.clip(body, "swallow", [held(s) for s in at], run),
                 bodies.clip(body, "grow", [bodies.ride(skin, path, mouths=mouths, throat=throat, out=max(o, 0.02), pucker=(0.0, 1 - o)) for o in bodies._smooth(grow / grow[-1])], grow),
                 bodies.clip(body, "rest", [bodies.ride(skin, path, mouths=mouths, throat=throat + 0.012 * np.sin(2 * np.pi * t / rest[-1])) for t in rest], rest)],
                [bodies.clip(person, "through", [travel.along("ride" if head > 0 else "sledge", path, s, head) for s in at], run)])
    name, away, leaf, _ = DOOR_SCENES[skin]
    lean, ring = _keys(1.2), _keys(1.6)
    body_at = lambda z: travel.stood(name, (0.0, 0.03 if skin == "leaf" else 0.0, z), (0.0, 0.0, -1.0))
    steps = [away + (0.9 - away) * (1 - s) for s in bodies._smooth(lean / lean[-1])]
    comes = [body_at(z) for z in steps]
    out = []
    if skin == "sheet":
        out.append(bodies.clip(body, "press", [bodies.hang(skin, bodies.membrane(np.concatenate([c for _, c, _ in _person(p)]), rounds=300)) for p in comes], lean))
    if skin == "leaf":
        out.append(bodies.clip(body, "open", [bodies.hang(skin, leaf=leaf * s) for s in bodies._smooth(lean / lean[-1])], lean))
    if skin == "drape":
        out.append(bodies.clip(body, "part", [bodies.hang(skin, part=DOOR_SCENES[skin][3] * s) for s in bodies._smooth(lean / lean[-1])], lean))
    out.append(bodies.clip(body, "ring", [bodies.hang(skin, bodies.ripple((0.0, 1.05), t), leaf=leaf) for t in ring], ring))
    return out, [bodies.clip(person, "comes", comes, lean)]


def write(folder):
    """Each look as a file a modelling tool opens: the portal with its clips, and the traveller that goes with it."""
    from dataclasses import replace
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for kind, skins in (("tube", bodies.TUBES), ("door", bodies.DOORS)):
        for skin in skins:
            own, traveller = clips(kind, skin)
            gltf_io.write(replace({"tube": bodies.tube, "door": bodies.door}[kind](skin), clips=own), folder / f"portal-{kind}-{skin}.glb", name=f"Portal {kind} {skin}")
            gltf_io.write(replace(travel.person(), clips=traveller), folder / f"portal-{kind}-{skin}-traveller.glb", name=f"Traveller {kind} {skin}")
            yield f"portal-{kind}-{skin}"


def scene(kind, skin):
    return list({"tube": tube, "door": door}[kind](skin))
