"""Walking machines, at their real size: rigid plates on driven joints, with every part's weight known.

A machine is said in rows, one a part: what it hangs from, its joint (m), its mass (kg), how each axis may turn and the
blocks and barrels it is built of. Left is said and right is its mirror. `rig(name)` is a character file like any other
(`gltf_io.write`), so it is weighed, jointed and balanced as an animal is; `extras["mass"]` holds the parts to their
weights, and their middles and moments come from their own shapes.

    write("heron", "heron.glb")
    d = anybody.load("heron.glb").dynamics()
"""
from __future__ import annotations

import math

import numpy as np

from . import gltf_io

PITCH, YAW, ROLL = (1., 0., 0.), (0., 1., 0.), (0., 0., 1.)
#: paint, frame, trim and glass: linear colour, metalness, roughness
INK = {"heron": ((.62, .60, .50), (.045, .05, .055), (.75, .16, .03), (.02, .22, .30)),
       "bastion": ((.075, .15, .20), (.04, .042, .045), (.80, .42, .04), (.45, .10, .02))}


def block(middle, size, *, top=(1., 1.), lean=0., cut=.22, turn=0., ink=0):
    """An armoured block: its corners cut, its top drawn in and leaning forward (m), tipped about x (degrees)."""
    (w, h, d), rows = np.asarray(size, float)/2, []
    c = cut*min(w, d)
    ring = np.array([(w-c, d), (w, d-c), (w, -d+c), (w-c, -d), (-w+c, -d), (-w, -d+c), (-w, d-c), (-w+c, d)])
    for y, s, z in ((-h, (1., 1.), 0.), (h, top, lean)):
        rows.append(np.stack([ring[:, 0]*s[0], np.full(8, y), ring[:, 1]*s[1]+z], 1))
    a = math.radians(turn)
    r = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    return _prism(np.concatenate(rows) @ r.T+middle), ink


def barrel(start, end, radius, *, to=None, sides=12, ink=1):
    """A round bar from one place to another (m)."""
    start, end = np.asarray(start, float), np.asarray(end, float)
    z = (end-start)/np.linalg.norm(end-start)
    x = np.cross(z, (0., 1., 0.) if abs(z[1]) < .9 else (1., 0., 0.))
    x /= np.linalg.norm(x)
    a = np.arange(sides)*2*math.pi/sides
    ring = np.outer(np.cos(a), x)+np.outer(np.sin(a), np.cross(z, x))
    return _prism(np.concatenate([start+radius*ring, end+(to or radius)*ring])), ink


def _prism(at):
    """(corners, faces) of a closed prism, every flat its own corners, facing out."""
    n = len(at)//2
    flats = [[k, (k+1) % n, n+(k+1) % n, n+k] for k in range(n)]+[list(range(n))[::-1], list(range(n, 2*n))]
    places, faces, inside = [], [], at.mean(0)
    for flat in flats:
        p = at[flat]
        if np.cross(p[1]-p[0], p[2]-p[0]) @ (p.mean(0)-inside) < 0:
            p = p[::-1]
        first = sum(map(len, places))
        places.append(p)
        faces += [(first, first+k, first+k+1) for k in range(1, len(p)-1)]
    return np.concatenate(places), np.array(faces)


def _mirror(shape):
    (at, faces), ink = shape
    return (at*(-1., 1., 1.), faces[:, ::-1]), ink


#: part: (hangs from, its joint, kg, [(axis, from, to)] in degrees, what it is built of)
MACHINES = {
    # a scout: 30 t and 8 m on bird's legs, a gun pod each side
    "heron": {
        "Hips": (None, (0, 4.9, 0), 3000, [], [block((0, 4.85, 0), (1.5, .8, 1.3), top=(.8, .8), ink=1), barrel((-1.05, 4.8, 0), (1.05, 4.8, 0), .34)]),
        "Torso": ("Hips", (0, 5.35, 0), 13000, [(YAW, -100, 100), (PITCH, -15, 20)], [
            barrel((0, 5.2, 0), (0, 5.75, 0), .62), block((0, 6.35, .1), (2.3, 1.3, 3.5), top=(.62, .8), lean=-.15), block((0, 6.15, -1.85), (1.9, .95, .9), top=(.8, .7), ink=1),
            barrel((.5, 6.2, -2.2), (.5, 6.3, -2.65), .27), barrel((-.5, 6.2, -2.2), (-.5, 6.3, -2.65), .27), block((0, 7.2, -.55), (.9, .5, 1.5), top=(.7, .6), lean=-.15, ink=2)]),
        "Head": ("Torso", (0, 6.3, 1.75), 1200, [(YAW, -25, 25), (PITCH, -15, 15)], [
            block((0, 6.2, 2.45), (1.35, .75, 1.5), top=(.8, .75), lean=-.12), block((0, 6.62, 2.35), (.95, .42, 1.05), top=(.65, .6), lean=-.12, ink=3), barrel((.32, 6.0, 3.1), (.32, 6.0, 3.75), .07), barrel((-.32, 6.0, 3.1), (-.32, 6.0, 3.75), .07)]),
        "Gun.L": ("Torso", (1.25, 6.75, .1), 1800, [(PITCH, -50, 50)], [
            barrel((1.0, 6.75, .1), (1.5, 6.75, .1), .24), block((1.85, 6.75, .2), (.75, .85, 2.0), top=(.75, .85)), barrel((1.72, 6.62, 1.1), (1.72, 6.62, 2.5), .1), barrel((1.98, 6.62, 1.1), (1.98, 6.62, 2.5), .1), block((1.85, 7.2, -.1), (.4, .15, 1.0), ink=2)]),
        "Thigh.L": ("Hips", (1.15, 4.8, 0), 1600, [(PITCH, -55, 45), (ROLL, -20, 20), (YAW, -20, 20)], [
            barrel((.95, 4.8, 0), (1.6, 4.8, 0), .42), block((1.32, 4.2, .55), (.62, 1.65, .85), top=(1.05, 1.2), turn=-42.5)]),
        "Shin.L": ("Thigh.L", (1.32, 3.6, 1.1), 1300, [(PITCH, -45, 45)], [
            barrel((.98, 3.6, 1.1), (1.68, 3.6, 1.1), .33), block((1.34, 2.75, .1), (.5, 2.4, .62), top=(1.15, 1.25), turn=49.6), block((1.34, 3.3, 1.15), (.45, .8, .25), ink=2)]),
        "Shank.L": ("Shin.L", (1.36, 1.9, -.9), 900, [(PITCH, -45, 45)], [
            barrel((1.05, 1.9, -.9), (1.67, 1.9, -.9), .27), block((1.36, 1.25, -.4), (.42, 1.5, .5), top=(1., 1.1), turn=-37.9)]),
        "Foot.L": ("Shank.L", (1.36, .6, .1), 800, [(PITCH, -45, 45), (ROLL, -25, 25)], [
            barrel((1.02, .6, .1), (1.7, .6, .1), .24), block((1.36, .28, .1), (.9, .56, 1.1), top=(.6, .55), ink=1), block((1.08, .15, 1.0), (.4, .3, 1.3), top=(.7, .85), lean=-.05), block((1.64, .15, 1.0), (.4, .3, 1.3), top=(.7, .85), lean=-.05), block((1.36, .15, -.75), (.5, .3, .9), top=(.7, .85), lean=.05)]),
    },
    # and what it scouts for: 80 t and 12 m, a cannon for one arm
    "bastion": {
        "Hips": (None, (0, 6.2, 0), 7000, [], [block((0, 6.1, 0), (2.2, 1.2, 1.9), top=(.85, .85), ink=1), block((0, 5.75, .95), (.9, 1.3, .35), top=(1.3, 1.)), barrel((-1.3, 6.0, 0), (1.3, 6.0, 0), .5)]),
        "Torso": ("Hips", (0, 6.95, 0), 34500, [(YAW, -60, 60), (PITCH, -12, 20)], [
            barrel((0, 6.6, 0), (0, 7.4, 0), .95), block((0, 7.65, 0), (2.7, 1.1, 2.1), top=(1.25, 1.15), ink=1), block((0, 9.1, .05), (4.1, 2.1, 2.7), top=(.86, .8)), block((.95, 9.15, 1.4), (1.35, 1.35, .5), top=(.8, .7), lean=-.1), block((-.95, 9.15, 1.4), (1.35, 1.35, .5), top=(.8, .7), lean=-.1),
            block((0, 9.0, -1.65), (2.6, 2.2, .9), top=(.8, .7), lean=.1, ink=1), *(barrel((x, 9.7, -1.9), (x, 10.6, -2.15), .28) for x in (-.8, .8)), block((1.75, 10.65, -.1), (1.3, 1.1, 1.7), top=(.9, .9)), *(barrel((x, y, .7), (x, y, .85), .17, ink=2) for x in (1.45, 2.0) for y in (10.42, 10.88)), block((0, 8.2, 1.3), (1.2, .35, .3), ink=2)]),
        "Head": ("Torso", (0, 10.2, .35), 1500, [(YAW, -60, 60), (PITCH, -20, 20)], [barrel((0, 10.0, .35), (0, 10.4, .35), .35), block((0, 10.75, .45), (1.05, .8, 1.1), top=(.7, .7), lean=-.05), block((0, 10.78, .98), (.75, .2, .18), ink=3), barrel((-.42, 10.9, .1), (-.42, 11.9, -.1), .04)]),
        "Upper arm.L": ("Torso", (2.55, 9.5, 0), 3000, [(PITCH, -90, 60), (ROLL, -5, 60)], [barrel((2.0, 9.5, 0), (2.7, 9.5, 0), .5), block((2.95, 9.65, 0), (1.3, 1.25, 1.7), top=(.7, .75)), block((2.95, 8.5, 0), (.8, 1.5, .9), ink=1)]),
        "Forearm.L": ("Upper arm.L", (2.95, 7.7, 0), 3500, [(PITCH, -90, 5)], [barrel((2.45, 7.7, 0), (3.45, 7.7, 0), .42), block((2.95, 6.7, .1), (1.15, 1.9, 1.25), top=(.8, .8)), block((2.95, 5.45, .15), (.75, .75, .85), top=(1.1, 1.1), ink=1), block((2.95, 6.8, .75), (.5, 1.2, .2), ink=2)]),
        "Forearm.R": ("Upper arm.R", (-2.95, 7.7, 0), 3500, [(PITCH, -90, 5)], [barrel((-2.45, 7.7, 0), (-3.45, 7.7, 0), .42), block((-2.95, 6.75, .05), (1.05, 1.7, 1.2), top=(.85, .85)), barrel((-2.95, 6.1, .1), (-2.95, 4.3, .1), .36), barrel((-2.95, 4.6, .1), (-2.95, 4.2, .1), .46), barrel((-2.95, 6.4, .6), (-2.95, 5.2, .55), .14)]),
        "Thigh.L": ("Hips", (1.3, 6.0, 0), 5000, [(PITCH, -70, 45), (ROLL, -15, 35), (YAW, -20, 20)], [barrel((1.0, 6.0, 0), (1.95, 6.0, 0), .62), block((1.45, 4.85, .12), (1.2, 2.2, 1.4), top=(1., 1.1), turn=-5.7), block((1.45, 4.95, .85), (.75, 1.5, .25), turn=-5.7)]),
        "Shin.L": ("Thigh.L", (1.5, 3.5, .25), 4500, [(PITCH, -5, 95)], [barrel((.95, 3.5, .25), (2.05, 3.5, .25), .5), block((1.5, 2.2, .1), (1.35, 2.3, 1.55), top=(.8, .8), turn=5.), block((1.5, 3.55, .8), (.8, .9, .3), top=(.8, 1.), ink=2), block((1.5, 2.2, -.85), (.7, 1.6, .4), ink=1)]),
        "Foot.L": ("Shin.L", (1.5, .85, .0), 2500, [(PITCH, -40, 40), (ROLL, -20, 20)], [barrel((1.0, .85, 0), (2.0, .85, 0), .38), block((1.5, .42, .2), (1.6, .84, 1.9), top=(.65, .6), lean=-.15, ink=1), block((1.5, .25, 1.3), (1.65, .5, 1.1), top=(.8, .75), lean=-.12), block((1.5, .25, -.95), (1.3, .5, .7), top=(.8, .75), lean=.08)]),
    },
}


def _turned(axis, low, high):
    """An axis and its stops on the other side of the body."""
    if axis in (PITCH, YAW, ROLL):
        return (axis, low, high) if axis == PITCH else (axis, -high, -low)
    return (axis[0], -axis[1], -axis[2]), low, high


def parts(said):
    """The rows with both sides said, parents first."""
    rows = {}
    for part, row in said.items():
        rows[part] = row
        other = part[:-1]+"R"
        if part.endswith(".L") and other not in said:
            up, (x, y, z), kg, turns, shapes = row
            up = up[:-1]+"R" if up.endswith(".L") else up
            rows[other] = up, (-x, y, z), kg, [_turned(*t) for t in turns], [_mirror(s) for s in shapes]
    out = {}
    while len(out) < len(rows):
        out.update({n: r for n, r in rows.items() if n not in out and (r[0] is None or r[0] in out)})
    return out


def rig(name, said=None, inks=None):
    """A `gltf_io.Character` of it, metres and kilograms as built. `said`: rows of one's own, with their (name, colour, metalness, roughness)."""
    rows = parts(said or MACHINES[name])
    inks = inks or [(n, INK[name][k], m, r) for k, (n, m, r) in enumerate((("Paint", .2, .55), ("Frame", .8, .45), ("Trim", .1, .6), ("Glass", 0., .1)))]
    order = list(rows)
    prims = {}
    for k, (_, _, _, _, shapes) in enumerate(rows.values()):
        for (at, faces), ink in shapes:
            had = prims.setdefault(ink, ([], [], []))
            faces = faces+sum(map(len, had[0]))
            had[0].append(at), had[1].append(faces), had[2].append(np.full(len(at), k))
    made = []
    for ink, (at, faces, whose) in sorted(prims.items()):
        at, faces, whose = map(np.concatenate, (at, faces, whose))
        joints, weights = np.zeros((len(at), 4), int), np.zeros((len(at), 4))
        joints[:, 0], weights[:, 0] = whose, 1.
        made.append(gltf_io.Primitive(at, gltf_io.smooth_normals(at, faces), faces, joints, weights, len(made)))
    materials = [{"name": n, "pbrMetallicRoughness": {"baseColorFactor": [*colour, 1.], "metallicFactor": m, "roughnessFactor": r}}
                 for ink, (n, colour, m, r) in enumerate(inks) if ink in prims]
    turns = {n: (row[3]+[(a, 0, 0) for a in (PITCH, YAW, ROLL) if a not in [t[0] for t in row[3]]]) for n, row in rows.items() if row[0]}
    return gltf_io.Character(
        [(n, order.index(row[0]) if row[0] else -1, np.array(row[1], float)) for n, row in rows.items()], [gltf_io.Mesh(name.capitalize(), made)], materials,
        extras={"mass": {n: float(row[2]) for n, row in rows.items()},
                "joints": {n: {"axes": [list(t[0]) for t in three], "stops": [[t[1], t[2]] for t in three]} for n, three in turns.items()}})


def write(name, path):
    return gltf_io.write(rig(name), path, name=name.capitalize())
