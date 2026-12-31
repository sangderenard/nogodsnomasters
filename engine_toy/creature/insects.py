"""A ladybug and a praying mantis at their real size: millimetres and milligrams, six legs or four and two claws.

They are said in the same rows as `machines`: a part, what it hangs from, its joint, its mass, its axes and stops, and its shapes.
Weights are a typical adult's, shared out among the parts by eye. An insect's hard parts are its outside, so rigid parts are what it is.

    write("ladybug", "ladybug.glb")
    d = anybody.load("ladybug.glb").dynamics()     # 35 mg, its weight 2 mm up, 2700 control samples a second
"""
from __future__ import annotations

import math

import numpy as np

from .machines import PITCH, ROLL, YAW, barrel, block

MM, MG = 1e-3, 1e-6

#: (name, linear colour, metalness, roughness) of every ink a body uses
INK = {"ladybug": (("Wing case", (.62, .035, .02), 0., .25), ("Black", (.012, .012, .014), 0., .35), ("Cream", (.80, .74, .58), 0., .5)),
       "mantis": (("Green", (.20, .42, .07), 0., .5), ("Pale", (.42, .55, .20), 0., .55), ("Eye", (.55, .62, .20), 0., .15), ("Dark", (.05, .07, .02), 0., .5))}


def ball(middle, size, *, turn=0., flat=1., ink=0, rings=9, sides=18):
    """An egg of half-widths `size`, its underside `flat` times as deep, tipped about x (degrees)."""
    up = np.linspace(-math.pi/2, math.pi/2, rings+2)[1:-1]
    round_ = np.arange(sides)*2*math.pi/sides
    at = np.array([(math.cos(u)*math.sin(a), math.sin(u), math.cos(u)*math.cos(a)) for u in up for a in round_]+[(0, -1, 0), (0, 1, 0)], float)
    at[:, 1] *= np.where(at[:, 1] < 0, flat, 1.)
    faces = []
    for k in range(rings-1):
        for i in range(sides):
            a, b = k*sides+i, k*sides+(i+1) % sides
            faces += [(a, b, b+sides), (a, b+sides, a+sides)]
    low, high, top = len(at)-2, len(at)-1, (rings-1)*sides
    faces += [(low, (i+1) % sides, i) for i in range(sides)]+[(high, top+i, top+(i+1) % sides) for i in range(sides)]
    a = math.radians(turn)
    r = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    return (at*size @ r.T+middle, np.array(faces)), ink


def leg(name, body, hip, knee, foot, kg, thick, ink, *, swing=(-40, 40), lift=(-45, 45), bend=(-70, 70)):
    """Two rows: a thigh that swings, lifts and rolls, and a shank that bends in the leg's own plane."""
    hip, knee, foot = (np.array(p, float) for p in (hip, knee, foot))
    out = (foot-hip)*(1, 0, 1)
    out /= np.linalg.norm(out)
    across = tuple(np.cross(out, YAW))
    return {f"{name} thigh.L": (body, tuple(hip), kg[0], [(YAW, *swing), (across, *lift), (tuple(out), -20, 20)], [barrel(hip, knee, thick, to=.8*thick, sides=8, ink=ink)]),
            f"{name} shank.L": (f"{name} thigh.L", tuple(knee), kg[1], [(across, *bend)],
                                [barrel(knee, foot+(0, .5*thick, 0), .7*thick, to=.4*thick, sides=8, ink=ink), block(foot+(0, .25*thick, 0)+.4*thick*out, (1.2*thick, .5*thick, 1.6*thick), ink=ink)])}


def _spots():
    """The seven spots, three a side and one they share, each a low disc on the shell."""
    middle, size = np.array((0., 1.7, -.6)), np.array((2.65, 2.15, 3.3))
    out = []
    for x, z in ((0., .78), (.52, .42), (.68, -.18), (.40, -.62), (-.52, .42), (-.68, -.18), (-.40, -.62)):
        way = np.array((x, math.sqrt(1-x*x-z*z), z))
        out.append(ball(middle+size*way*.93, (.5, .22, .5), ink=1, rings=5, sides=12))
    return out


#: lengths in mm and masses in mg
INSECTS = {
    "ladybug": {
        "Body": (None, (0, 1.5, 0), 28, [], [ball((0, 1.7, -.6), (2.65, 2.15, 3.3), flat=.35, rings=13, sides=28), ball((0, 1.35, -.4), (2.3, .75, 3.0), ink=1), *_spots(),
                                               ball((0, 1.75, 2.25), (1.85, 1.15, 1.05), ink=1), ball((1.25, 1.95, 2.55), (.55, .6, .55), ink=2, rings=5, sides=10), ball((-1.25, 1.95, 2.55), (.55, .6, .55), ink=2, rings=5, sides=10)]),
        "Head": ("Body", (0, 1.6, 3.0), 2.2, [(PITCH, -25, 25), (YAW, -20, 20)], [
            ball((0, 1.55, 3.45), (.85, .7, .6), ink=1), *(ball((s*.62, 1.75, 3.6), (.2, .22, .2), ink=2, rings=5, sides=8) for s in (1, -1)),
            *(barrel((s*.45, 1.8, 3.9), (s*.95, 1.95, 4.6), .06, to=.1, sides=6) for s in (1, -1))]),
        **leg("Front", "Body", (1.1, 1.15, 1.7), (2.35, 1.6, 2.6), (3.2, 0, 3.3), (.5, .3), .2, 1),
        **leg("Middle", "Body", (1.3, 1.1, .3), (2.9, 1.65, .4), (4.0, 0, .5), (.5, .3), .2, 1),
        **leg("Hind", "Body", (1.2, 1.1, -1.2), (2.7, 1.65, -2.2), (3.7, 0, -3.2), (.5, .3), .2, 1)},
    "mantis": {
        "Thorax": (None, (0, 27, 0), 450, [], [ball((0, 27, 0), (3.4, 3.3, 8.5))]),
        "Abdomen": ("Thorax", (0, 26.5, -7), 1800, [(PITCH, -25, 20), (YAW, -20, 20)], [
            ball((0, 24, -25), (5.2, 4.2, 19.5), turn=-5, ink=1, rings=11, sides=20), block((0, 28.6, -26), (8.6, .9, 41), top=(.7, .97), turn=-6)]),
        "Prothorax": ("Thorax", (0, 28.5, 6), 380, [(PITCH, -35, 25), (YAW, -25, 25)], [barrel((0, 28, 5), (0, 45, 26.8), 1.9, to=1.7, ink=0), ball((0, 41, 22.5), (3., 2.6, 4.2), turn=-38)]),
        "Head": ("Prothorax", (0, 44.5, 26), 160, [(YAW, -80, 80), (PITCH, -40, 40), (ROLL, -40, 40)], [
            ball((0, 47, 27.5), (3.9, 2.4, 2.), flat=1.7), *(ball((s*3.7, 48.2, 27.8), (1.7, 2.3, 1.8), ink=2, rings=7, sides=14) for s in (1, -1)),
            *(barrel((s*.9, 48.8, 29), (s*7, 60, 43), .3, to=.1, sides=6, ink=3) for s in (1, -1))]),
        "Claw coxa.L": ("Prothorax", (2.4, 41, 24), 60, [(PITCH, -60, 60), (ROLL, -25, 35)], [barrel((2.4, 41, 24), (4.4, 31.5, 31), 1.2, to=1., sides=8)]),
        "Claw femur.L": ("Claw coxa.L", (4.4, 31.5, 31), 90, [(PITCH, -50, 80)], [barrel((4.4, 31.5, 31), (4.4, 45, 40), 1.7, to=1.1, sides=10)]),
        "Claw tibia.L": ("Claw femur.L", (4.4, 45, 40), 25, [(PITCH, -10, 120)], [
            barrel((4.4, 45, 40), (4.4, 34.5, 37.5), .85, to=.2, sides=8, ink=1), *(barrel((4.4, y, 37.6+.24*(y-34.5)), (4.4, y-.6, 35.6+.24*(y-34.5)), .22, to=.05, sides=5, ink=3) for y in (37., 39.5, 42.))]),
        **leg("Middle", "Thorax", (2.6, 25.5, 3), (19, 37, 11), (31, 0, 19), (45, 18), .75, 0),
        **leg("Hind", "Thorax", (2.6, 25.5, -4), (20, 39, -15), (32, 0, -34), (50, 20), .75, 0)},
}


def rows(name):
    """The insect in metres and kilograms, one side said, as `machines.rig` takes it."""
    out = {}
    for part, (up, at, mg, turns, shapes) in INSECTS[name].items():
        out[part] = up, tuple(MM*np.array(at, float)), MG*mg, turns, [((MM*corners, faces), ink) for (corners, faces), ink in shapes]
    return out


def write(name, path):
    from . import gltf_io, machines
    return gltf_io.write(machines.rig(name, rows(name), INK[name]), path, name=name.capitalize())
