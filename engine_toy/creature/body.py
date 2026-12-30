"""The creature's surface: body, face, hair, clothes and accessories, all grown from the same few profiles.

A garment is the body's own profile let out by its ease and cut to its neckline and hem, so it fits any figure
and carries the body's own skin weights. Everything is drawn at the reference stature and scaled at the end.
"""
from __future__ import annotations

import math
import struct
import zlib
from dataclasses import dataclass, field

import numpy as np

from . import fabric as fabric_sim
from .gltf_io import Mesh, Primitive, smooth_normals
from .skeleton import HEIGHT_M, Skeleton

REST = Skeleton()
BONES = [b.name for b in REST.bones]
AT = REST.index
SIDES = (("L", 1.), ("R", -1.))
FINGERS = ("Index", "Middle", "Ring", "Little")


@dataclass
class Figure:
    """Who the creature is, whatever it wears. Colours are sRGB hex."""
    skin: str = "C98F6B"
    hair: str = "4A2E22"
    eyes: str = "6B4A2F"
    height_m: float = HEIGHT_M
    build: float = 1.0          # girth of trunk and limbs
    hair_length: float = 1.0    # of the styles worn down
    hair_type: str = "Medium straight"      # these two are for the strand solver: see hair_profiles.json
    hair_product: str = ""                  # "" is whatever the style is usually held with


# ------------------------------------------------------------------------------------------ profiles
#: trunk: height, half width, depth to the front, depth to the back, centre
TRUNK = np.array([
    [.835, .060, .055, .070, -.005], [.865, .128, .082, .105, -.006], [.90, .164, .092, .118, -.006], [.95, .170, .094, .116, -.006],
    [1.00, .160, .092, .102, -.004], [1.05, .140, .085, .085, 0.], [1.095, .128, .081, .076, .002], [1.15, .132, .087, .080, .002],
    [1.20, .141, .100, .088, 0.], [1.25, .149, .118, .094, -.002], [1.29, .153, .112, .096, -.004], [1.34, .158, .092, .094, -.006],
    [1.38, .160, .072, .083, -.008], [1.41, .135, .056, .068, -.008], [1.43, .090, .048, .058, -.006], [1.448, .058, .046, .050, -.002],
    [1.47, .049, .046, .046, .002], [1.50, .047, .046, .045, .004], [1.53, .047, .045, .045, .004]])
#: head: height over the chin, half width, front, back, centre
SKULL = np.array([
    [-.002, .014, .016, .016, .044], [.006, .029, .026, .032, .038], [.020, .044, .042, .046, .026], [.045, .057, .062, .060, .012],
    [.075, .067, .073, .075, .003], [.105, .073, .077, .084, -.002], [.135, .076, .079, .088, -.006], [.165, .073, .076, .085, -.008],
    [.190, .062, .065, .073, -.009], [.208, .045, .048, .054, -.010], [.219, .025, .027, .030, -.010], [.2235, .006, .006, .007, -.010]])
CHIN = 1.476
ARM = np.array([[.115, .040, .044], [.150, .049, .052], [.19, .047, .048], [.25, .042, .043], [.34, .038, .039], [.41, .034, .035], [.44, .034, .035],
                [.49, .036, .035], [.56, .031, .030], [.63, .0245, .022], [.67, .0235, .019], [.69, .026, .017]])      # out along x: radii in z, y
LEG = np.array([[.93, .070, .080], [.88, .083, .090], [.82, .083, .088], [.72, .074, .078], [.60, .061, .064], [.52, .053, .057], [.48, .050, .054],
                [.42, .051, .056], [.34, .051, .056], [.24, .041, .044], [.14, .031, .034], [.09, .030, .034], [.06, .031, .037]])     # down along y: radii in x, z


def across(table, at, column):
    """A profile column between its rows, without corners (Catmull-Rom)."""
    table = table if table[0, 0] < table[-1, 0] else table[::-1]
    x, y = table[:, 0], table[:, column]
    slope = np.gradient(y, x)
    i = np.clip(np.searchsorted(x, at)-1, 0, len(x)-2)
    h = x[i+1]-x[i]
    t = np.clip((at-x[i])/h, 0, 1)
    return ((1+2*t)*(1-t)**2*y[i] + t*(1-t)**2*h*slope[i] + t*t*(3-2*t)*y[i+1] + t*t*(t-1)*h*slope[i+1])


def smooth(x, a, b):
    t = np.clip((np.asarray(x, float)-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


# ------------------------------------------------------------------------------------------- weights
def blank(n):
    return np.zeros((n, len(BONES)))


def along(value, stops):
    """Weights handed from bone to bone along a line: stops are (place, half width) between names."""
    names, joints = stops[::2], stops[1::2]
    out = blank(len(value))
    left = np.ones(len(value))
    for name, (place, half) in zip(names[:-1], joints):
        past = smooth(value, place-half, place+half) if half > 0 else smooth(-value, -place+half, -place-half)
        out[:, AT[name]] += left*(1-past)
        left = left*past
    out[:, AT[names[-1]]] += left
    return out


def trunk_weights(p):
    y, x, z = p[:, 1], p[:, 0], p[:, 2]
    w = along(y, ["Hips", (1.045, .05), "Spine", (1.165, .05), "Chest", (1.295, .05), "UpperChest", (1.452, .03), "Neck", (1.525, .02), "Head"])
    for side, s in SIDES:
        up = .62*smooth(s*x, .085, .16)*smooth(y, 1.30, 1.38)*(1-smooth(y, 1.43, 1.46))
        w = w*(1-up)[:, None]
        w[:, AT[f"Shoulder.{side}"]] += up
        down = .55*smooth(s*x, -.01, .09)*(1-smooth(y, .845, .955))
        w = w*(1-down)[:, None]
        w[:, AT[f"UpperLeg.{side}"]] += down
    return w


def arm_weights(p, side, s):
    x = p[:, 0]*s
    return along(x, [f"Shoulder.{side}", (.150, .045), f"UpperArm.{side}", (.43, .035), f"LowerArm.{side}", (.67, .022), f"Hand.{side}"])


def leg_weights(p, side):
    return along(-p[:, 1], ["Hips", (-.915, .055), f"UpperLeg.{side}", (-.50, .045), f"LowerLeg.{side}", (-.088, .028), f"Foot.{side}"])


def skirt_weights(p, top, hem):
    """Cloth hanging from the waist: each side goes with its own thigh, the middle with both."""
    y, x = p[:, 1], p[:, 0]
    w = trunk_weights(np.column_stack([0*x, np.maximum(y, .96), 0*x]))
    drop = .96*(1-smooth(y, .85, .975))
    w = w*(1-drop)[:, None]
    left = smooth(x, -.085, .085)
    knee = .55*(1-smooth(y, .38, .56))
    for side, share in (("L", left), ("R", 1-left)):
        w[:, AT[f"UpperLeg.{side}"]] += drop*share*(1-knee)
        w[:, AT[f"LowerLeg.{side}"]] += drop*share*knee
    return w


def hem_weights(p):
    """A top's: the trunk's down to the hips, then hanging like a skirt."""
    low = (1-smooth(p[:, 1], .93, 1.))[:, None]
    return trunk_weights(np.column_stack([p[:, 0], np.maximum(p[:, 1], .93), p[:, 2]]))*(1-low)+skirt_weights(p, 1., .8)*low


def rigid(n, bone):
    w = blank(n)
    w[:, AT[bone]] = 1
    return w


# ------------------------------------------------------------------------------------------ surfaces
@dataclass
class Part:
    points: np.ndarray
    faces: np.ndarray
    uv: np.ndarray
    weights: np.ndarray
    material: str
    keys: dict = field(default_factory=dict)      # shape key -> the points with it fully on
    held: bool = False                            # cloth that stays where it is sewn: straps, knots, rolls


def grid(rows, columns, closed=True):
    """Faces of a (rows, columns+1) sheet; the last column repeats the first at a texture seam when closed."""
    r, c = np.meshgrid(np.arange(rows-1), np.arange(columns), indexing="ij")
    a = (r*(columns+1)+c).ravel()
    b, d, e = a+1, a+columns+1, a+columns+2
    return np.concatenate([np.column_stack([a, d, b]), np.column_stack([b, d, e])])


def sheet(rings, weights, material, *, outward=None, whole=False):
    """A surface through rings of points, shape (rows, columns+1, 3), facing away from each ring's middle.
    Faces with no area are left out unless the sheet is wanted `whole`, as one a shape key opens is."""
    rows, wide = rings.shape[:2]
    points = rings.reshape(-1, 3)
    faces = grid(rows, wide-1)
    a, b, c = (points[faces[:, i]] for i in range(3))
    middles = np.repeat(rings[:, :-1].mean(1), wide, 0) if outward is None else np.tile(outward, (len(points), 1))
    if np.sum(np.cross(b-a, c-a)*((a+b+c)/3-middles[faces[:, 0]])) < 0:
        faces = faces[:, ::-1]
    solid = np.linalg.norm(np.cross(points[faces[:, 1]]-points[faces[:, 0]], points[faces[:, 2]]-points[faces[:, 0]]), axis=1) > 1e-12
    down = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(rings, axis=0), axis=2).mean(1))])
    girth = np.linalg.norm(np.diff(rings, axis=1), axis=2).sum(1).max()
    u, v = np.meshgrid(np.linspace(0, max(1, round(girth/.32)), wide), down/.32)
    uv = np.column_stack([u.ravel(), v.ravel()])
    return Part(points, faces if whole else faces[solid], uv, weights(points) if callable(weights) else weights, material)


def tube(path, radii, weights, material, *, sides=12, flat=1., caps=True, up=(0, 1, 0)):
    """A round (or flattened) tube along a path, closed at its ends."""
    path, radii = np.asarray(path, float), np.broadcast_to(np.asarray(radii, float), (len(path),)).copy()
    tangent = np.gradient(path, axis=0)
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), 1e-12)
    u = np.cross(np.tile(up, (len(path), 1)), tangent)
    weak = np.linalg.norm(u, axis=1) < 1e-3
    u[weak] = np.cross([0, 0, 1.], tangent[weak])
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    v = np.cross(tangent, u)
    if caps:                                       # round both ends off
        for end, sign in ((0, -1), (-1, 1)):
            extra = [(path[end]+sign*tangent[end]*radii[end]*flat*math.sin(a), radii[end]*math.cos(a)) for a in (.5, 1.05, 1.5707)]
            rows = extra if end else extra[::-1]
            path_new, radii_new = np.array([p for p, _ in rows]), np.array([r for _, r in rows])
            stack = (lambda a, b: np.concatenate([a, b])) if end else (lambda a, b: np.concatenate([b, a]))
            path, radii = stack(path, path_new), stack(radii, radii_new)
            u, v = stack(u, np.tile(u[end], (3, 1))), stack(v, np.tile(v[end], (3, 1)))
    a = np.linspace(0, math.tau, sides+1)
    rings = path[:, None] + radii[:, None, None]*(np.cos(a)[None, :, None]*u[:, None] + flat*np.sin(a)[None, :, None]*v[:, None])
    part = sheet(rings, weights, material)
    part.held = True
    return part


def ball(at, size, bone, material, *, rings=9, sides=14, turn=None, square=1.):
    """An ellipsoid, or with `square` under 1 a rounded box."""
    t, a = np.meshgrid(np.linspace(0, math.pi, rings), np.linspace(0, math.tau, sides+1), indexing="ij")
    p = np.stack([np.sin(t)*np.cos(a), np.cos(t), np.sin(t)*np.sin(a)], -1)
    p = np.sign(p)*np.abs(p)**square*np.asarray(size)
    if turn is not None:
        p = p @ np.asarray(turn).T
    p = p+np.asarray(at)
    part = sheet(p, rigid(rings*(sides+1), bone) if isinstance(bone, str) else bone, material)
    part.held = True
    return part


def ring(at, radius, thick, bone, material, *, normal=(0, 0, 1), squash=1., sides=24):
    """A closed hoop: earrings, bracelets, a watch strap."""
    n = np.asarray(normal, float)/np.linalg.norm(normal)
    u = np.cross(n, [0, 1, 0] if abs(n[1]) < .9 else [1, 0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    a, b = np.meshgrid(np.linspace(0, math.tau, sides+1), np.linspace(0, math.tau, 9), indexing="ij")
    way = np.cos(a)[..., None]*u + squash*np.sin(a)[..., None]*v
    p = np.asarray(at) + way*(radius+thick*np.cos(b))[..., None] + n*(thick*np.sin(b))[..., None]
    middle = np.asarray(at) + way[:, :1]*radius
    part = sheet(p, rigid(p.shape[0]*p.shape[1], bone) if isinstance(bone, str) else bone, material)
    f = part.faces
    centre = np.repeat(middle, 9, 1).reshape(-1, 3)
    c = np.cross(part.points[f[:, 1]]-part.points[f[:, 0]], part.points[f[:, 2]]-part.points[f[:, 0]])
    if np.sum(c*(part.points[f].mean(1)-centre[f[:, 0]])) < 0:
        part.faces = f[:, ::-1]
    return part


def trunk_point(y, a, ease=0., build=1.):
    """The trunk's surface at a height and an angle round it (0 the front, + to the left)."""
    y, a = np.broadcast_arrays(np.asarray(y, float), np.asarray(a, float))
    rx = across(TRUNK, y, 1)
    front, back = across(TRUNK, y, 2), across(TRUNK, y, 3)
    girth = 1+(build-1)*(1-smooth(y, 1.40, 1.47))
    rx, front, back = rx*girth+ease, front*girth+ease, back*girth+ease
    c = np.cos(a)
    return np.stack([rx*np.sin(a), y, across(TRUNK, y, 4) + np.where(c > 0, front, back)*c], -1)


ROUND = np.linspace(-math.pi, math.pi, 49)


def trunk_sheet(top, bottom, material, *, ease=0., build=1., rows=26, weights=trunk_weights, shape=None):
    """The trunk between two edges, each a height or a function of the angle round the body."""
    edge = lambda e: np.asarray(e(ROUND) if callable(e) else np.full(len(ROUND), float(e)))
    share = np.linspace(0, 1, rows)[:, None]
    y = edge(top)[None]*(1-share) + edge(bottom)[None]*share
    let_out = ease(y) if callable(ease) else ease
    p = trunk_point(y, np.broadcast_to(ROUND, y.shape), let_out, build)
    return sheet(shape(p) if shape else p, weights, material)


def limb(table, place, start, end, ease, weights, material, *, build=1., rows=22, sides=20, wave=None):
    """An arm or a leg's surface between two places along it, let out by `ease(t)`."""
    t = np.linspace(0, 1, rows)
    at = start+(end-start)*t
    a = np.linspace(0, math.tau, sides+1)
    grow = np.array([ease(v) if callable(ease) else ease for v in t])
    r1, r2 = across(table, at, 1)*build+grow, across(table, at, 2)*build+grow
    if wave:
        r1, r2 = r1+wave(t), r2+wave(t)
    return sheet(place(at[:, None], r1[:, None]*np.cos(a), r2[:, None]*np.sin(a)), weights, material)


def arm_place(s):
    return lambda x, z, y: np.stack(np.broadcast_arrays(s*x, 1.395+y, z), -1)


def leg_place(s):
    return lambda y, x, z: np.stack(np.broadcast_arrays(s*(.088+.004*smooth(-y, -.9, -.5))+x, y, z-.006*smooth(-y, -.5, -.1)), -1)


# --------------------------------------------------------------------------------------------- body
def hands(build):
    parts = []
    for side, s in SIDES:
        hand = f"Hand.{side}"
        t = np.linspace(0, 1, 8)
        x, a = .672+.093*t, np.linspace(0, math.tau, 17)
        wide = .022+.020*smooth(t, 0, .6)
        thick = .0165-.004*t
        thick[-1], wide = .007, np.where(t == 1, .036, wide)
        p = np.stack([np.broadcast_to((s*x)[:, None], (8, 17)), 1.395+thick[:, None]*np.sin(a), wide[:, None]*np.cos(a)], -1)
        parts.append(sheet(p, lambda q: rigid(len(q), hand), "Skin"))
        chains = [(f, [f"{f}{k}.{side}" for k in ("Proximal", "Intermediate", "Distal")], .0088 if f != "Little" else .0076, (s, 0, 0)) for f in FINGERS]
        chains.append(("Thumb", [f"Thumb{k}.{side}" for k in ("Metacarpal", "Proximal", "Distal")], .0105, (s*.75, -.05, .66)))
        for finger, names, r, way in chains:
            heads = [REST.heads[AT[n]] for n in names]
            tip = heads[-1]+np.array(way)/np.linalg.norm(way)*(.016 if finger != "Thumb" else .020)
            stops = [heads[0]-np.array(way)*.010, *heads, tip]
            path = np.concatenate([np.linspace(stops[k], stops[k+1], 5)[(k > 0):] for k in range(4)])
            far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
            joints = np.interp([0, 1, 2], range(3), [far[np.argmin(np.linalg.norm(path-h, axis=1))] for h in heads])
            radii = r*(1.05-.28*far/far[-1])

            def bend(q, path=path, far=far, joints=joints, names=names):
                near = far[np.argmin(np.linalg.norm(q[:, None]-path[None], axis=2), axis=1)]
                return along(near, [hand if finger != "Thumb" else names[0], (joints[0], .005), names[0], (joints[1], .005), names[1], (joints[2], .005), names[2]])
            parts.append(tube(path, radii, bend, "Skin", sides=10))
    return parts


def foot(side, s, ease, material, *, sole=0., heel=0.):
    """A foot, or the shoe that fits it, lofted from heel to toe."""
    t = np.linspace(0, 1, 16)
    z = -.062-ease+(.250+2*ease)*t
    wide = np.interp(t, [0, .06, .2, .45, .72, .9, 1], [.0, .022, .030, .032, .043, .034, .0])+ease*(t > 0)*(t < 1)
    tall = np.interp(t, [0, .06, .2, .42, .6, .8, .94, 1], [.03, .062, .088, .082, .058, .036, .026, .012])+ease
    a = np.linspace(0, math.tau, 19)
    up = np.sin(a)
    y = np.where(up > 0, tall[:, None]*.45+tall[:, None]*.55*up, tall[:, None]*.45+tall[:, None]*.45*up*(.75+.25*up**2)*1.08)
    y = np.maximum(y-sole, 0.)
    p = np.stack([s*.092+wide[:, None]*np.sign(np.cos(a))*np.abs(np.cos(a))**.8, y, np.broadcast_to(z[:, None], y.shape)], -1)
    part = sheet(p, lambda q: along(q[:, 2], [f"Foot.{side}", (.125, .022), f"Toes.{side}"]), material)
    high = smooth(part.points[:, 1], .055, .10)[:, None]
    part.weights = part.weights*(1-.6*high)
    part.weights[:, AT[f"LowerLeg.{side}"]] += .6*high[:, 0]
    return part


def body(figure):
    b = figure.build
    parts = [trunk_sheet(1.528, 1.265, "Skin", build=b, rows=22), trunk_sheet(1.265, .84, "BaseLayer", build=b, ease=.0012, rows=26)]
    # the base layer closes between the legs; every figure wears it under everything
    parts.append(ball((0, .862, -.004), (.060*b, .045, .082*b), "Hips", "BaseLayer"))
    for side, s in SIDES:
        parts.append(limb(ARM, arm_place(s), .115, .69, 0., lambda q, side=side, s=s: arm_weights(q, side, s), "Skin", build=b, rows=44))
        parts.append(limb(LEG, leg_place(s), .93, .68, .0012, lambda q, side=side: leg_weights(q, side), "BaseLayer", build=b, rows=22))
        parts.append(limb(LEG, leg_place(s), .68, .06, 0., lambda q, side=side: leg_weights(q, side), "Skin", build=b, rows=44))
        parts.append(foot(side, s, 0., "Skin"))
    return parts + hands(b)


# --------------------------------------------------------------------------------------------- face
KEYS = ("Smile", "Smirk", "Frown", "JawOpen", "Pout", "BrowUp", "BrowUp.L", "BrowDown", "Blink.L", "Blink.R", "EyesWide", "Squint", "TongueOut")


def skull_point(y, a, ease=0.):
    """The bare head at a height over the chin and an angle (0 the front)."""
    y, a = np.broadcast_arrays(np.asarray(y, float), np.asarray(a, float))
    c, rx = np.cos(a), across(SKULL, y, 1)+ease
    z = across(SKULL, y, 4) + np.where(c > 0, across(SKULL, y, 2)+ease, across(SKULL, y, 3)+ease)*c
    return np.stack([rx*np.sin(a), CHIN+y, z], -1)


def face_depth(x, y):
    """How far forward the face is at a place on it (y over the chin), features and all."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    rx, f = across(SKULL, y, 1), across(SKULL, y, 2)
    base = across(SKULL, y, 4)+f*np.sqrt(np.maximum(1-(x/rx)**2, 0))
    return base+features(x, y)


def features(x, y):
    bump = lambda cx, cy, wx, wy: np.exp(-((x-cx)/wx)**2-((y-cy)/wy)**2)
    nose = .019*np.exp(-(x/.0105)**2)*np.exp(-((y-.069)/np.where(y > .069, .030, .0085))**2)
    wings = .0055*(bump(.0095, .064, .006, .006)+bump(-.0095, .064, .006, .006))
    sockets = -.0085*(bump(.032, .116, .019, .013)+bump(-.032, .116, .019, .013))
    brow = .0035*(bump(.030, .136, .024, .008)+bump(-.030, .136, .024, .008))
    cheeks = .0035*(bump(.040, .076, .020, .018)+bump(-.040, .076, .020, .018))
    lips = .0045*bump(0, .038, .024, .013)
    chin = .0035*bump(0, .010, .016, .010)
    return nose+wings+sockets+brow+cheeks+lips+chin


def face(expression):
    """Every part of the head but the hair, with these shape keys partly on (a dict of name to 0..1)."""
    e = {k: expression.get(k, 0.) for k in KEYS}
    parts = []
    y = np.concatenate([np.linspace(-.002, .02, 5)[:-1], np.linspace(.02, .16, 44)[:-1], np.linspace(.16, .2235, 13)])
    # finer round the front, where the features are
    a = np.linspace(-1, 1, 73)
    a = math.pi*(.55*a+.45*a**3)
    p = skull_point(y[:, None], a[None])
    front = np.cos(a)[None] > .15
    x, up = p[..., 0], p[..., 1]-CHIN
    p[..., 2] += np.where(front, features(x, up)*smooth(np.broadcast_to(np.cos(a), x.shape), .15, .45), 0)
    low = (1-smooth(up, .022, .046))*smooth(p[..., 2], -.02, .03)
    p[..., 1] -= low*.017*e["JawOpen"]
    p[..., 2] -= low*.004*e["JawOpen"]
    cheek = np.exp(-((np.abs(x)-.036)/.017)**2-((up-.066)/.017)**2)*np.where(front, 1, 0)
    p[..., 1] += cheek*(.004*e["Smile"]+.003*e["Squint"])
    p[..., 2] += cheek*.004*e["Smile"]
    parts.append(sheet(p, rigid(p.shape[0]*p.shape[1], "Head"), "Face"))
    parts[-1].uv = np.column_stack([np.tile(np.linspace(0, 1, 73), len(y)), np.repeat(1-(y+.002)/.2255, 73)])

    # ---- lips: two strips over the mouth's line, and the dark between them
    t = np.linspace(-1, 1, 21)
    half = .0225*(1+.20*e["Smile"]-.34*e["Pout"]+.05*e["Smirk"]-.08*e["JawOpen"])
    corner = .0075*e["Smile"]-.0065*e["Frown"]
    line = .0385+corner*np.abs(t)**1.7+.0065*e["Smirk"]*np.clip(t, 0, 1)**1.7-.0015*(1-t*t)
    mx = half*t
    gap = .017*e["JawOpen"]*(1-t*t)**.7
    out = .0055*e["Pout"]
    for which, sign, full in (("Upper", 1, .0050), ("Lower", -1, .0062)):
        bow = full*(1-np.abs(t)**2.4)*(1+.35*e["Pout"]-.18*e["Smile"])
        if sign > 0:
            bow = bow*(1-.16*np.exp(-(t/.12)**2))
        inner = line-(gap*.86 if sign < 0 else -gap*.14)
        rows = []
        for r, (rise, forward) in enumerate(((-.10, -.0030), (.0, .0008), (.35, .0034), (.70, .0028), (1.0, .0002))):
            ly = inner+sign*rise*bow
            z = face_depth(mx, np.clip(ly, .01, .06))+forward*(1-np.abs(t)**3)+out*(1-t*t)-.003*e["JawOpen"]*(sign < 0)
            rows.append(np.column_stack([mx, CHIN+ly, z+.0004]))
        rings = np.array(rows)
        part = sheet(rings, rigid(rings.shape[0]*rings.shape[1], "Head"), "Lips", outward=(0, CHIN+.0385, .02))
        parts.append(part)
    s = np.linspace(0, 1, 5)[:, None]
    my = (line+gap*.14)[None]*(1-s)+(line-gap*.86)[None]*s
    mouth = np.stack([np.broadcast_to(mx*.96, my.shape), CHIN+my, face_depth(np.broadcast_to(mx*.96, my.shape), np.clip(my, .01, .06))+out*.5+.0011-.0022*np.sin(math.pi*s)*(gap > 1e-6)], -1)
    parts.append(sheet(mouth, rigid(mouth.shape[0]*mouth.shape[1], "Head"), "Mouth", outward=(0, CHIN+.0385, .02), whole=True))
    th = line[None]+gap[None]*(.12-.34*s)
    teeth = np.stack([np.broadcast_to(mx*.80, th.shape), CHIN+th, face_depth(np.broadcast_to(mx*.80, th.shape), np.clip(th, .01, .06))+out*.5+.0016*(gap > 1e-6)-.004*(gap <= 1e-6)], -1)
    parts.append(sheet(teeth, rigid(teeth.shape[0]*teeth.shape[1], "Head"), "Teeth", outward=(0, CHIN+.0385, .02), whole=True))
    tongue = e["TongueOut"]
    root = np.array([0, CHIN+.0345-.004*e["JawOpen"], float(face_depth(0., .036))-.016])
    parts.append(ball(root+[0, -.006*tongue, .0165*tongue], (.0115, .0042+.0015*tongue, .010+.009*tongue), "Head", "Tongue", turn=[[1, 0, 0], [0, .9, -.43*1], [0, .43, .9]]))

    # ---- eyes, lids and brows
    for side, sgn in SIDES:
        eye = REST.heads[AT[f"Eye.{side}"]].copy()
        r = .0135
        bone = f"Eye.{side}"
        parts.append(ball(eye, (r, r, r), bone, "Sclera", rings=13, sides=18))
        for size, depth, name in ((.0068, .0004, "Iris"), (.0031, .0008, "Pupil")):
            ang = np.linspace(0, math.tau, 21)
            rr = np.linspace(0, 1, 5)[:, None]*size
            px, py = rr*np.cos(ang), rr*np.sin(ang)
            pz = np.sqrt((r+depth)**2-px**2-py**2)
            q = np.stack([px, py, pz], -1)+eye
            parts.append(sheet(q, rigid(q.shape[0]*q.shape[1], bone), name, outward=eye))
        blink, wide, squint = e[f"Blink.{side}"], e["EyesWide"], e["Squint"]
        opened = .42+.22*wide-.16*squint-.06*e["Smile"]*.5
        for upper in (True, False):
            edge = (opened*(1-blink)-.34*blink) if upper else (-.40-.05*wide+.16*squint*(1-blink)+.10*e["Smile"]*(1-blink)+.06*blink)
            far = 1.35 if upper else -1.30
            lat = np.linspace(edge, far, 9)[:, None]
            lon = np.linspace(-1.32, 1.32, 17)[None]
            # the lids meet at the corners of the eye
            lat = lat+(np.where(upper, -.05, -.08)-edge)*np.abs(lon/1.32)**3.2*np.linspace(1, 0, 9)[:, None]**1.5
            rr = r+.0016
            q = np.stack([rr*np.cos(lat)*np.sin(lon), rr*np.sin(lat), rr*np.cos(lat)*np.cos(lon)], -1)+eye
            parts.append(sheet(q, rigid(q.shape[0]*q.shape[1], "Head"), "Lid" if upper else "Skin", outward=eye))
            if upper:
                lash = q[0]+(q[0]-eye)*.10+[0, .0002, 0]
                thick = .0008*(1-.6*np.abs(lon[0]/1.32)**2)
                parts.append(tube(lash, thick, rigid((17+6)*7, "Head"), "Lash", sides=6))
        t = np.linspace(0, 1, 13)
        bx = sgn*(.013+.036*t)
        lift = .0065*e["BrowUp"]+(.0085*e["BrowUp.L"] if side == "L" else 0)-.0048*e["BrowDown"]*(1.35-t)+.0025*e["Frown"]*(1-t)
        by = .1355+.0062*np.sin(math.pi*np.minimum(t*.80+.12, 1))-.004*t*t+lift
        parts.append(tube(np.column_stack([bx, CHIN+by, face_depth(bx, by)+.0008]), .0024*(1-.72*t**1.6)*(.55+.45*smooth(t, 0, .2)), rigid((13+6)*9, "Head"), "Brow", sides=8, flat=.75, up=(0, 0, 1)))
        ear = np.array([sgn*.0735, CHIN+.098, -.006])
        turn = np.array([[.94, 0, .34*sgn], [0, 1, 0], [-.34*sgn, 0, .94]])
        parts.append(ball(ear, (.0075, .029, .0165), "Head", "Skin", turn=turn))
        parts.append(ball(ear+np.array([sgn*.0045, .002, .003]), (.0055, .019, .0095), "Head", "EarInner", turn=turn))
    return parts


def face_mesh():
    """The face with its shape keys: each key is the same face rebuilt with that key on."""
    rest = face({})
    for key in KEYS:
        for part, moved in zip(rest, face({key: 1.})):
            if np.abs(moved.points-part.points).max() > 1e-7:
                part.keys[key] = moved.points
    return rest


EAR = {side: np.array([s*.0795, CHIN+.066, -.002]) for side, s in SIDES}


# --------------------------------------------------------------------------------------------- hair
HAIR = {   # cap thickness, fall (m below the crown line), wave, spread, and what is gathered where
    "Hair down, loose waves": dict(cap=.014, fall=.36, wave=.010, spread=.030), "Hair down, straight": dict(cap=.010, fall=.38, wave=0., spread=.012),
    "Messy bun": dict(cap=.012, bun=(.205, -.085, .046), loose=.8, wisps=True), "Sleek high bun": dict(cap=.005, bun=(.215, -.075, .036)),
    "Loose low chignon": dict(cap=.011, bun=(.055, -.108, .042), loose=.5, wisps=True), "Sleek low bun": dict(cap=.005, bun=(.055, -.100, .034)),
    "Casual ponytail": dict(cap=.010, tail=(.150, .30, .030), wisps=True), "Sleek ponytail": dict(cap=.005, tail=(.185, .36, .026)),
    "Half-up, half-down": dict(cap=.012, fall=.34, wave=.006, spread=.020, bun=(.165, -.098, .024)), "Claw clip updo": dict(cap=.011, bun=(.125, -.104, .036), clip=True, wisps=True),
    "Loose braids": dict(cap=.011, braids=True, wisps=True), "Side part, voluminous blowout": dict(cap=.022, fall=.33, wave=.007, spread=.045, side=.012),
    "Tucked behind one ear": dict(cap=.012, fall=.34, wave=.004, spread=.018, tuck=True), "Wet-look slicked-back hair": dict(cap=.004, fall=.24, wave=0., spread=-.004, back=True),
    "Effortless bedhead": dict(cap=.019, fall=.27, wave=.013, spread=.036, side=.006, rough=.004), "60s-inspired flipped ends": dict(cap=.022, fall=.20, wave=0., spread=.020, flip=.055),
    "70s-inspired feathered hair": dict(cap=.018, fall=.30, wave=.004, spread=.030, feather=.030), "Vintage pin curls": dict(cap=.012, fall=.10, wave=.010, spread=.022, curls=True)}


def hair(style, figure):
    h = HAIR[style]
    parts = []
    cap, side = h["cap"], h.get("side", 0.)
    a = np.linspace(-math.pi, math.pi, 65)
    # the hairline: high on the forehead, round the temples, low on the nape
    edge = .172-.050*smooth(np.abs(a), .55, 1.25)-.030*smooth(np.abs(a), 1.25, 1.55)-.055*smooth(np.abs(a), 1.75, 2.4)
    edge = edge+(.010*np.sin(a*1.5-.8)*np.exp(-(a/1.0)**2) if side else 0.)
    share = np.linspace(0, 1, 20)[:, None]
    y = edge[None]*(1-share)+.2235*share
    thick = cap*smooth(share, 0, .22)+.0015+side*np.exp(-((a[None]-.5)/.7)**2)*smooth(share, .1, .7)
    p = skull_point(y, np.broadcast_to(a, y.shape), 0.)
    # push the shell out along the skull, up over the crown
    middle = np.array([0, CHIN+.115, -.008])
    way = p-middle
    way /= np.linalg.norm(way, axis=2, keepdims=True)
    part_line = -.004*np.exp(-((p[..., 0]-(.022 if side else 0.))/.004)**2)*smooth(share, .2, .5)*(1-smooth(share, .7, 1))*(0 if h.get("back") else 1)
    strands = .0007*np.sin(a*46)[None]*(1-smooth(share, .55, .9))
    p = p+way*(thick+part_line+strands+h.get("rough", 0.)*np.sin(a*11+share*9))[..., None]
    p[-1] = p[-1].mean(0)                              # closed at the crown
    parts.append(sheet(p, rigid(p.shape[0]*p.shape[1], "Head"), "Hair"))

    if fall := h.get("fall"):
        fall *= figure.hair_length
        # the hair that hangs: a curtain round the back and sides, open at the face
        opening = 1.18 if not h.get("back") else 1.9
        b = np.linspace(opening, math.tau-opening, 57)
        t = np.linspace(0, 1, 34)[:, None]
        top = .150
        down = top-fall*t*(1+.03*np.sin(b*7))
        ease = cap*1.02+.001+h["spread"]*smooth(t, .05, .55)+h["wave"]*np.sin(t*19+b*2)*smooth(t, .15, .5)
        ease = ease+h.get("flip", 0.)*smooth(t, .72, 1.)**1.5+h.get("feather", 0.)*smooth(t, .35, .9)*np.abs(np.sin(b*2.5))-.012*smooth(t, .85, 1)*(0 if h.get("flip") else 1)
        q = skull_point(np.clip(np.broadcast_to(down, ease.shape), .075, .2), np.broadcast_to(b, ease.shape), 0.)
        q[..., 1] = CHIN+down
        out = np.stack([np.sin(b), 0*b, np.cos(b)], -1)[None]
        q = q+out*(ease+.0008*np.sin(b*40))[..., None]
        # below the jaw it lies on the neck and then on the shoulders and back
        low = smooth(-q[..., 1], -1.47, -1.40)
        behind = np.cos(b)[None] < .1
        q[..., 2] = np.where(behind, q[..., 2]-low*.022, q[..., 2]+low*.055)
        q[..., 0] = q[..., 0]*(1+.10*low)
        if h.get("tuck"):
            tucked = np.exp(-((b-opening)/.50)**2)[None]*smooth(t, 0, .25)
            q[..., 2] -= .055*tucked
        q = np.concatenate([q, (q[:, ::-1]*[1, 1, 1]-out[:, ::-1]*.007)], 1)      # an inside, so it has an edge
        q = np.concatenate([q, q[:, :1]], 1)

        def drape(v):
            head = smooth(v[:, 1], 1.36, 1.50)
            w = blank(len(v))
            w[:, AT["Head"]] = head
            w[:, AT["UpperChest"]] = 1-head
            return w
        parts.append(sheet(q, drape, "Hair"))
    if bun := h.get("bun"):
        at = np.array([0, CHIN+bun[0], bun[1]])
        r, loose = bun[2], h.get("loose", .15)
        th, ph = np.meshgrid(np.linspace(0, math.pi, 21), np.linspace(0, math.tau, 33), indexing="ij")
        rr = r*(1+.07*loose*np.sin(5*ph+4*th)+.045*np.sin(14*th+3*ph)*(.3+loose))
        q = np.stack([rr*np.sin(th)*np.cos(ph)*1.12, rr*np.cos(th)*.96, rr*np.sin(th)*np.sin(ph)*.86], -1)+at
        parts.append(sheet(q, rigid(q.shape[0]*q.shape[1], "Head"), "Hair"))
        if h.get("clip"):
            for s in (-1, 1):
                parts.append(tube(at+np.array([[s*.034, .030, -.006], [s*.043, .005, -.022], [s*.026, -.026, -.036]]), .0055, rigid(9*9, "Head"), "Accent", sides=8))
            parts.append(ball(at+[0, .030, -.016], (.036, .007, .012), "Head", "Accent"))
    if tail := h.get("tail"):
        start = np.array([0, CHIN+tail[0], -.088])
        length = tail[1]*figure.hair_length
        t = np.linspace(0, 1, 24)[:, None]
        path = start+np.array([[0, .012, -.050]])*np.sin(np.minimum(t*2.2, 1)*math.pi/2)+np.array([[0, -1, .10]])*length*t**1.35+np.array([[.012, 0, 0]])*np.sin(t*5)
        radii = tail[2]*(.45+.75*np.sin(np.clip(t[:, 0]*1.05+.12, 0, 1)*math.pi)**.8)*(1-.55*t[:, 0]**3)
        mix = lambda v: along(-v[:, 1], ["Head", (-(start[1]-length*.42), .10), "UpperChest"])
        parts.append(tube(path, radii, mix, "Hair", sides=16))
        parts.append(ring(start+[0, .004, -.012], .013, .0045, "Head", "Accent", normal=(0, .35, -1)))
    if h.get("braids"):
        for side_name, s in SIDES:
            t = np.linspace(0, 1, 70)
            path = np.column_stack([s*(.070+.018*smooth(t, 0, .3)-.012*t), CHIN+.052-.27*figure.hair_length*t, -.010+.115*smooth(t, .12, .55)])
            for k in range(3):
                w = t*math.tau*5.2+k*math.tau/3
                strand = path+np.column_stack([.0095*np.sin(w), 0*w, .0065*np.sin(2*w)])*(1-.35*t)[:, None]
                parts.append(tube(strand, .0088*(1-.45*t), lambda v: along(-v[:, 1], ["Head", (-1.42, .05), "UpperChest"]), "Hair", sides=8))
            parts.append(ring(path[-1]+[0, .008, 0], .0085, .003, "UpperChest", "Accent", normal=(0, 1, 0)))
    if h.get("curls"):
        for k, angle in enumerate(np.linspace(1.35, math.tau-1.35, 11)):
            y = .095+.010*math.cos(6*k)
            at = skull_point(y, angle, cap+.004)
            out = np.array([math.sin(angle), .15, math.cos(angle)])
            for r in (.0145, .0065):
                parts.append(ring(at, r, .0048, "Head", "Hair", normal=out, sides=16))
    if h.get("wisps"):
        for s in (-1, 1):
            t = np.linspace(0, 1, 14)
            path = np.column_stack([s*(.066+.010*np.sin(t*4)), CHIN+.148-.115*t, .040-.004*t+.005*np.sin(t*5)])
            parts.append(tube(path, .0032*(1-.75*t), rigid(20*7, "Head"), "Hair", sides=6))
    return parts


# ------------------------------------------------------------------------------------------ clothes
def neckline(kind, sleeves):
    """The garment's top edge: a height for every angle round the body (0 the front, + the left)."""
    bare = sleeves in ("Sleeveless", "Spaghetti straps", "Thin straps")
    strappy = sleeves in ("Spaghetti straps", "Thin straps")
    side = 1.432

    def cut(front, half, shape="round", back=1.425, shoulder=side):
        def top(a):
            u = np.clip(np.abs(a)/half, 0, 1)
            dip = {"round": 1-smooth(u, .25, 1), "v": 1-u, "square": 1-smooth(u, .72, 1),
                   "sweetheart": (1-smooth(u, .75, 1))*(1-.16*np.exp(-((u-.45)/.22)**2))}[shape]
            hind = smooth(np.abs(a), 1.9, 2.7)
            return shoulder+(front-shoulder)*dip+(back-shoulder)*hind
        return top

    flat = lambda y: (lambda a: np.full(np.shape(a), y))
    if kind == "Strapless":
        return flat(1.305)
    if strappy:
        low = {"Sweetheart": cut(1.275, 1.1, "sweetheart", 1.28, 1.305), "Square neck": flat(1.302), "V-neck": cut(1.268, .8, "v", 1.28, 1.310),
               "Deep V-neck": cut(1.255, .75, "v", 1.27, 1.310), "Cowl neck": cut(1.275, .9, "round", 1.28, 1.308), "Scoop neck": cut(1.275, .9, "round", 1.28, 1.308)}
        return low.get(kind, flat(1.302))
    if kind == "Off-the-shoulder":
        return cut(1.318, 1.2, "round", 1.318, 1.335)
    if kind in ("One-shoulder", "Asymmetrical"):
        return lambda a: 1.300+.132*smooth(np.sin(a), -.35 if kind == "One-shoulder" else -.7, .75)
    if kind == "Halter":
        return lambda a: 1.440-.175*smooth(np.abs(a), .35, 1.35)-.03*smooth(np.abs(a), 1.9, 2.6)
    if kind in ("Turtleneck", "Mock neck"):
        return flat(1.505 if kind == "Turtleneck" else 1.478)
    return {"Crew neck": cut(1.425, .9), "Scoop neck": cut(1.325, .95), "Square neck": cut(1.322, .85, "square"), "Sweetheart": cut(1.285, .95, "sweetheart"),
            "V-neck": cut(1.325, .62, "v"), "Deep V-neck": cut(1.235, .60, "v"), "Boat neck": cut(1.412, 1.3, "round", 1.415, 1.424), "Cowl neck": cut(1.345, .85),
            "Button-down collar": cut(1.385, .45, "v"), "Notched neckline": cut(1.275, .52, "v")}[kind]


GARMENT = {   # ease, hem height, whether it is worn open over an under-layer, extras
    "Fitted baby tee": (.004, 1.075), "Oversized graphic tee": (.026, .845), "Basic T-shirt": (.012, .945), "Cropped top": (.007, 1.115), "Fitted tank top": (.004, .965),
    "Bodysuit": (.003, .90), "Button-down shirt": (.012, .915), "Oversized button-down": (.028, .845), "Blouse": (.015, .945), "Wrap top": (.006, 1.01), "Corset top": (.005, 1.01),
    "Knit sweater": (.020, .925), "Cardigan": (.020, .895), "Turtleneck sweater": (.017, .925), "Off-the-shoulder top": (.008, .985), "Camisole": (.007, .955), "Vest": (.012, .975),
    "Structured blazer": (.024, .845), "Leather jacket": (.021, .965), "Denim jacket": (.021, .975), "Casual sundress": (.007, .56), "Cocktail dress": (.004, .56), "Maxi dress": (.007, .10),
    "Mini dress": (.006, .66), "Midi dress": (.006, .36), "Slip dress": (.009, .40)}
DRESSES = ("Casual sundress", "Cocktail dress", "Maxi dress", "Mini dress", "Midi dress", "Slip dress")
JACKETS = ("Structured blazer", "Leather jacket", "Denim jacket")
OPEN = ("Cardigan", *JACKETS)
#: how far down the arm a sleeve goes, and its ease along the way
SLEEVE = {"Cap sleeves": (.215, lambda t: .006+.006*t), "Short sleeves": (.300, lambda t: .008+.006*t), "Elbow-length sleeves": (.410, lambda t: .009+.006*t),
          "Three-quarter sleeves": (.535, lambda t: .008), "Long sleeves": (.672, lambda t: .009), "Bell sleeves": (.660, lambda t: .006+.062*max(t-.5, 0)**1.3*2.4),
          "Puff sleeves": (.290, lambda t: .006+.042*math.sin(math.pi*min(t*1.02, 1))**.7), "Bishop sleeves": (.672, lambda t: .006+.036*math.sin(math.pi*min(t**2.1, 1))),
          "Cold-shoulder sleeves": (.420, lambda t: .010), "Rolled-up sleeves": (.480, lambda t: .013), "Fitted long sleeves": (.685, lambda t: .0035), "Oversized sleeves": (.672, lambda t: .026-.006*t)}
THICK = {"Chunky knit": .008, "Bouclé": .005, "Cashmere": .003, "Tweed": .004, "Velvet": .002, "Leather": .002, "Denim": .002, "Suede": .002, "Crochet": .004, "Corduroy": .003, "Ribbed knit": .002}
SHEER = {"Chiffon": .55, "Lace": .62, "Mesh": .48, "Sheer fabric": .42}


def skirt(top, hem, flare, material, ease, build, *, pleats=0, rows=30, slim=0.):
    """Cloth from the waist down: the hips' own line, then a cone. `flare` is the hem's extra radius."""
    a = np.linspace(-math.pi, math.pi, 97 if pleats else 65)
    t = np.linspace(0, 1, rows)[:, None]
    y = top+(hem-top)*t
    p = trunk_point(np.maximum(y, .93), a[None], ease, build)
    fall = np.clip((.93-y)/.93, 0, None)
    grow = fall/max((.93-hem)/.93, 1e-6)
    out = flare*grow-slim*smooth(fall, .05, .5)
    fold = (.010+.012*grow)*np.sin(a*pleats)*smooth(y, 1.02, .93) if pleats else .22*flare*grow*np.sin(a*7)*.35
    out = out+fold+.014*smooth(-y, -.99, -.88)          # clear of the thighs
    p[..., 0] += np.sin(a)*out
    p[..., 2] += np.cos(a)*out
    p[..., 1] = y
    return sheet(p, lambda v: skirt_weights(v, top, hem), material)


BOTTOM = {   # hem, ease at thigh, knee and hem
    "Straight-leg jeans": (.085, .006, .012, .020), "Skinny jeans": (.095, .003, .003, .004), "Wide-leg jeans": (.050, .014, .036, .062), "Baggy jeans": (.050, .024, .036, .040),
    "Bootcut jeans": (.055, .004, .008, .032), "Flared jeans": (.040, .003, .008, .062), "Tailored trousers": (.075, .010, .014, .016), "Wide-leg trousers": (.045, .015, .042, .072),
    "Linen pants": (.075, .016, .026, .032), "Leggings": (.095, .0022, .0022, .0025), "Tailored shorts": (.66, .013, .02, .024), "Matching two-piece set": (.060, .012, .028, .044),
    "Not visible / unspecified": (.085, .006, .012, .018)}
SKIRT = {"Denim mini skirt": (.62, .012, 0), "Satin midi skirt": (.36, .055, 0), "Pleated skirt": (.58, .085, 24), "Leather skirt": (.58, .010, 0)}
JEANS = ("Straight-leg jeans", "Skinny jeans", "Wide-leg jeans", "Baggy jeans", "Bootcut jeans", "Flared jeans", "Denim mini skirt")


def trouser_ease(kind):
    return SKIRT[kind][1]*.3+.006 if kind in SKIRT else BOTTOM[kind][1] if kind in BOTTOM else 0.


def bottoms(look, figure):
    kind, b = look["bottoms"], figure.build
    parts = []
    if kind in SKIRT:
        hem, flare, pleats = SKIRT[kind]
        parts.append(skirt(1.075, hem, flare, "Bottom", .006, b, pleats=pleats))
    else:
        hem, thigh, knee, low = BOTTOM[kind]
        parts.append(trunk_sheet(1.075, .838, "Bottom", ease=lambda y: .005+(thigh-.003)*smooth(-y, -1.0, -.88), build=b, rows=18))
        parts.append(ball((0, .858, -.004), (.066*b+thigh, .050, .088*b+thigh), "Hips", "Bottom"))
        for side, s in SIDES:
            start = .935
            reach = start-hem

            def ease(t, reach=reach):
                y = start-reach*t
                return float(np.interp(y, sorted([hem, max(.50, hem+.02), .84, .95]), [low, knee, thigh, thigh]))
            parts.append(limb(LEG, leg_place(s), start, hem, ease, lambda q, side=side: leg_weights(q, side), "Bottom", build=b, rows=48, sides=24))
    parts.append(trunk_sheet(1.078, 1.048, "Belt", ease=.0085, build=b, rows=4))
    return parts


def top(look, figure):
    kind, neck, sleeves, fabric, b = look["garment"], look["neckline"], look["sleeves"], look["fabric"], figure.build
    ease, hem = GARMENT[kind]
    ease += THICK.get(fabric, 0.)
    edge = neckline(neck, sleeves)
    parts = []
    dress = kind in DRESSES
    under = 0. if dress or kind in ("Bodysuit",) else trouser_ease(look["bottoms"])+.006

    def hang(p):
        """Below the widest of the hips cloth falls straight, outside what is worn under it."""
        y = p[..., 1]
        a = np.arctan2(p[..., 0], p[..., 2]-across(TRUNK, np.maximum(y, .93), 4))
        full = trunk_point(np.maximum(y, .93), a, np.maximum(let(y), under), b)
        full[..., 1] = y
        near = (1-smooth(y, .97, 1.05))[..., None]
        return p*(1-near)+full*near
    fitted = kind in ("Corset top", "Fitted baby tee", "Fitted tank top", "Bodysuit", "Cocktail dress", "Camisole")
    material = "Top"
    # a neckline that closes above the shoulders leaves them bare without a sleeve: the armhole is the arm's own place
    low = 1.03 if dress else hem
    let = lambda y: ease*(1-.55*smooth(y, 1.38, 1.44)) if not fitted else ease*(1-.3*smooth(y, 1.38, 1.44))
    if kind in OPEN:
        # worn over a plain under-layer, and open down the front
        parts.append(trunk_sheet(neckline("Scoop neck", "Short sleeves"), 1.0, "Under", ease=.0035, build=b))
        a = np.linspace(.16, math.tau-.16, 53)
        share = np.linspace(0, 1, 28)[:, None]
        folded = np.where(a > math.pi, a-math.tau, a)
        y = edge(folded)[None]*(1-share)+hem*share
        spread = .10*smooth(-y, -1.30, -.95)
        q = trunk_point(y, a[None]+spread*np.sign(math.pi-a)[None]*np.exp(-(np.minimum(a, math.tau-a)/.5)**2)[None], let(y), b)
        parts.append(sheet(hang(q), hem_weights, material, outward=(0, 1.2, 0)))
    else:
        parts.append(trunk_sheet(edge, low, material, ease=let, build=b, rows=34, shape=None if dress or kind == "Bodysuit" else hang, weights=trunk_weights if dress or kind == "Bodysuit" else hem_weights))
    if dress:
        flare = {"Casual sundress": .11, "Cocktail dress": .012, "Maxi dress": .14, "Mini dress": .045, "Midi dress": .085, "Slip dress": .035}[kind]
        parts.append(skirt(1.035, hem, flare, material, ease, b))
    if fabric in SHEER:          # see-through cloth is always lined
        lining = lambda a: np.minimum(edge(a), 1.300)
        parts.append(trunk_sheet(lining, low, "Lining", ease=max(ease-.0025, .0018), build=b, rows=28))
        if dress:
            parts.append(skirt(1.035, max(hem, .60), min(flare, .04)*.6, "Lining", max(ease-.003, .0018), b))

    # ---- sleeves and straps
    if sleeves in SLEEVE:
        end, out = SLEEVE[sleeves]
        start = .235 if sleeves == "Cold-shoulder sleeves" else .185 if neck == "Off-the-shoulder" else .118
        end = max(end, start+.07)
        for side, s in SIDES:
            if neck == "One-shoulder" and side == "R":
                continue
            grow = lambda t, out=out: ease*.5+(out(t)+THICK.get(fabric, 0.)*.8+(.006 if kind in JACKETS else 0)-ease*.5)*float(smooth(t*(end-start), 0, .075))
            parts.append(limb(ARM, arm_place(s), start, end, grow, lambda q, side=side, s=s: arm_weights(q, side, s), material, build=b, rows=34, sides=22))
            if sleeves in ("Rolled-up sleeves", "Bishop sleeves", "Puff sleeves"):
                hold = .016 if sleeves == "Rolled-up sleeves" else .005
                parts.append(limb(ARM, arm_place(s), end-.030, end+.004, hold, lambda q, side=side, s=s: arm_weights(q, side, s), material, build=b, rows=5))
    if sleeves in ("Spaghetti straps", "Thin straps") and neck != "Strapless":
        for side, s in SIDES:
            parts.append(strap(s*.085, edge, .0022 if sleeves == "Spaghetti straps" else .0062, ease, b, material))
    if neck == "Turtleneck":
        parts.append(collar_tube(1.505, 1.462, .009+THICK.get(fabric, 0.), material))
    if neck == "Cowl neck":
        for k in range(3):
            a = np.linspace(-1.05, 1.05, 25)
            drop = (1.418-.036*k)-(.052+.012*k)*np.cos(a*1.45)
            q = trunk_point(np.clip(drop, 1.2, 1.44), a, ease+.012+.003*k, b)
            parts.append(tube(q, .0065, trunk_weights, material, sides=8, flat=.6))
    if neck == "Button-down collar" or kind in ("Leather jacket", "Denim jacket"):
        for s in (-1, 1):
            a = np.linspace(.10, math.pi, 20)*s
            q = np.stack([trunk_point(np.full(20, y), a, e, b) for y, e in ((1.452, .012), (1.468, .013), (1.448, .020), (1.428-.018, .024))])
            q[2:, :6, 1] -= np.linspace(.020, 0, 6)
            parts.append(sheet(q, trunk_weights, material, outward=(0, 1.44, 0)))
    if neck == "Notched neckline":
        for s in (-1, 1):
            t = np.linspace(0, 1, 16)
            y = 1.445-.170*t
            inner = (.30-.22*t)*s
            q = np.stack([trunk_point(y, inner+w*s*np.sin(math.pi*np.clip(t*.93+.05, 0, 1))**.6, ease+.004+.003*(w > 0), b) for w in (0., .14, .30)])
            parts.append(sheet(q, trunk_weights, material, outward=(0, 1.35, -.2)))
    if kind in ("Button-down shirt", "Oversized button-down", "Vest", "Denim jacket") and kind not in OPEN:
        for y in np.arange(1.36, hem+.03, -.072):
            parts.append(ball(trunk_point(y, 0., float(let(np.array(y)))+.0012, b), (.0048, .0048, .002), trunk_weights(np.tile(trunk_point(y, 0., 0., b), (9*15, 1))), "Button"))
    if kind == "Wrap top":
        parts.append(ball(trunk_point(1.055, .85, ease+.006, b), (.020, .014, .010), "Spine", material))
        parts.append(trunk_sheet(1.066, 1.044, material, ease=ease+.004, build=b, rows=4))
    if kind == "Corset top":
        for a in (-1.0, -.55, -.18, .18, .55, 1.0):
            y = np.linspace(float(edge(np.array(a)))-.006, hem+.004, 16)
            parts.append(tube(trunk_point(y, np.full(16, a), ease+.001, b), .0018, trunk_weights, "Accent", sides=6))
    return parts


def collar_tube(high, low, ease, material):
    return trunk_sheet(high+.004, low, material, ease=ease, rows=8)


def strap(x, edge, thick, ease, build, material):
    """A strap over the shoulder at x, front edge to back edge, lying on the body."""
    def rise(back):
        a0 = math.asin(np.clip(x/.150, -1, 1))
        a0 = math.pi-a0 if back else a0
        start = float(edge(np.array(a0 if a0 <= math.pi else a0-math.tau)))-.012
        rows = []
        for y in np.linspace(start, 1.424, 16):
            rx = float(across(TRUNK, y, 1))*build+ease
            half = min(abs(x)/rx, .985)
            a = math.copysign(math.asin(half), x)
            rows.append(trunk_point(y, math.pi-a if back else a, ease+.0012, build))
        return rows
    path = np.array(rise(False)+rise(True)[::-1])
    path[:, 0] = x*.6+path[:, 0]*.4
    return tube(path, thick, trunk_weights, material, sides=8, flat=.35 if thick > .003 else 1., up=(0, 0, 1))


# -------------------------------------------------------------------------------------- accessories
def necklace(drop, radius, material, build, pendant=False):
    a = np.linspace(-math.pi, math.pi, 61)
    y = 1.446-drop*(.5+.5*np.cos(a))**1.6
    q = trunk_point(y, a, .0155, build)
    parts = [tube(q[:-1], radius, trunk_weights, material, sides=6, caps=False)]
    if pendant:
        p = trunk_point(1.446-drop, 0., .018, build)
        parts.append(ball(p-[0, .006, 0], (.0055, .0075, .003), trunk_weights(np.tile(p, (9*15, 1))), "Gem"))
    return parts


def accessories(look, figure):
    kind, b, parts = look.get("accessories"), figure.build, []
    for side, s in SIDES:
        at = EAR[side]
        if kind == "Small diamond studs":
            parts.append(ball(at+[s*.004, 0, 0], (.0035,)*3, "Head", "Gem"))
        if kind == "Pearl earrings":
            parts.append(ball(at+[s*.004, -.005, 0], (.0058,)*3, "Head", "Pearl"))
        if kind in ("Gold hoops", "Silver hoops"):
            parts.append(ring(at+[s*.003, -.019, 0], .018, .0016, "Head", "Gold" if kind == "Gold hoops" else "Silver", normal=(1, 0, .25*s)))
        if kind == "Statement earrings":
            parts += [ball(at+[s*.004, -.004, 0], (.0065, .0065, .004), "Head", "Gold"), ball(at+[s*.005, -.024, 0], (.009, .013, .0045), "Head", "Accent"),
                      ball(at+[s*.005, -.047, 0], (.0055, .010, .0035), "Head", "Gold")]
    if kind == "Delicate necklace":
        parts += necklace(.060, .0010, "Gold", b, True)
    if kind == "Layered necklaces":
        parts += necklace(.040, .0011, "Gold", b)+necklace(.085, .0013, "Gold", b, True)+necklace(.135, .0011, "Gold", b)
    if kind in ("Chunky gold bracelet", "Watch"):
        gold = kind != "Watch"
        parts.append(ring((.640, 1.395, 0), .030, .0058 if gold else .0035, "LowerArm.L", "Gold" if gold else "Strap", normal=(1, 0, 0), squash=.93))
        if not gold:
            parts += [ball((.640, 1.4245, 0), (.0165, .0050, .0165), "LowerArm.L", "Silver"), ball((.640, 1.4275, 0), (.0138, .0030, .0138), "LowerArm.L", "Dial")]
    eye_y = CHIN+.116
    if kind == "Sunglasses":
        for side, s in SIDES:
            parts.append(ball((s*.0335, eye_y-.002, .0905), (.0265, .0215, .0035), "Head", "Glass", turn=[[.985, 0, .17*s], [0, 1, 0], [-.17*s, 0, .985]]))
            parts.append(ring((s*.0335, eye_y-.002, .0905), .0255, .0018, "Head", "Frame", normal=(.17*s, 0, .985), squash=.84))
            parts.append(tube([[s*.059, eye_y+.004, .083], [s*.080, eye_y+.004, .040], [s*.083, eye_y-.002, -.012], [s*.080, eye_y-.018, -.026]], .0019, rigid(10*7, "Head"), "Frame", sides=6))
        parts.append(tube([[-.009, eye_y+.003, .096], [0, eye_y+.006, .098], [.009, eye_y+.003, .096]], .0019, rigid(9*7, "Head"), "Frame", sides=6))
    cap = HAIR[look["hairstyle"]]["cap"]+HAIR[look["hairstyle"]].get("side", 0.)
    if kind == "Headband":
        t = np.linspace(-1, 1, 33)
        a = np.sign(t)*1.62
        height = .104+.120*np.cos(t*math.pi/2)**.55
        base = np.column_stack([.0800*np.sin(t*math.pi/2), CHIN+.104+.1215*np.cos(t*math.pi/2), .012-.004*np.cos(t*math.pi/2)])
        way = base-np.array([0, CHIN+.110, .008])
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        parts.append(tube(base+way*(cap+.0005), .0085, rigid((33+6)*11, "Head"), "Accent", sides=10, flat=.45, up=(0, 0, 1)))
    if kind == "Hair bow":
        at = np.array([0, CHIN+.150, -.106-cap])
        for s in (-1, 1):
            parts.append(ball(at+[s*.036, .006, 0], (.036, .021, .010), "Head", "Accent", turn=[[.97, -.24*s, 0], [.24*s, .97, 0], [0, 0, 1]]))
            parts.append(tube([at, at+[s*.016, -.045, -.004], at+[s*.028, -.095, 0]], [.006, .010, .012], rigid(9*9, "Head"), "Accent", sides=8, flat=.25, up=(0, 0, 1)))
        parts.append(ball(at+[0, 0, -.004], (.011, .012, .012), "Head", "Accent"))
    if kind == "Silk scarf":
        parts.append(trunk_sheet(1.500, 1.445, "Scarf", ease=lambda y: .012+.006*np.sin((y-1.44)*150), rows=14))
        parts.append(ball(trunk_point(1.452, .5, .026), (.016, .014, .012), "Neck", "Scarf"))
        for turn, long in ((.42, .13), (.62, .10)):
            y = np.linspace(1.448, 1.448-long, 12)
            parts.append(tube(trunk_point(y, np.full(12, turn), .034, b), .008+.010*np.linspace(0, 1, 12), trunk_weights, "Scarf", sides=10, flat=.22, up=(0, 0, 1)))
            parts[-1].held = False
    if kind == "Baseball cap":
        a = np.linspace(-math.pi, math.pi, 49)
        share = np.linspace(0, 1, 16)[:, None]
        y = .158*(1-share)+.2235*share
        p = skull_point(y, np.broadcast_to(a, (16, 49)), 0.)
        way = p-np.array([0, CHIN+.115, -.008])
        way /= np.linalg.norm(way, axis=2, keepdims=True)
        p = p+way*(cap+.008+.010*smooth(share, .2, 1))[..., None]
        parts.append(sheet(p, rigid(16*49, "Head"), "Accent"))
        turn = np.linspace(-1.05, 1.05, 21)
        rows = []
        for r in np.linspace(0, 1, 7):
            q = skull_point(np.full(21, .160), turn, cap+.006)
            q[:, 2] += r*.070*np.cos(turn*1.35)**.8
            q[:, 1] -= .016*r+.010*r*np.abs(turn)**2
            rows.append(q)
        parts.append(sheet(np.array(rows), rigid(7*21, "Head"), "Accent", outward=(0, CHIN+.05, 0)))
    return parts


def props(holds):
    """What a pose has in its hands, fixed to the hand that holds it."""
    hand = REST.heads[AT["Hand.R"]]
    if holds == "cup":
        t = np.linspace(0, 1, 10)[:, None]
        a = np.linspace(0, math.tau, 25)
        at, axis = hand+np.array([-.088, -.050, 0]), 0
        r = .034+.007*t
        p = np.stack([np.broadcast_to(at[0]+r*np.cos(a), (10, 25)), at[1]+r*np.sin(a), np.broadcast_to(at[2]-.045+.095*t, (10, 25))], -1)
        lid = ball(at+[0, 0, .051], (.042, .042, .006), "Hand.R", "Dial")
        return [sheet(p, rigid(250, "Hand.R"), "Paper"), ball(at+[0, 0, -.045], (.034, .034, .003), "Hand.R", "Paper"), lid]
    if holds == "phone":
        return [ball(hand+np.array([-.105, -.026, .012]), (.074, .0045, .036), "Hand.R", "Dial", rings=15, sides=32, square=.25)]
    if holds == "handbag":
        # hangs from the curled fingers, along the hand
        at = hand+np.array([-.115, -.045, 0])
        t = np.linspace(-1, 1, 21)
        handle = np.column_stack([at[0]-.105*np.cos(t*math.pi/2), at[1]+0*t, at[2]+.062*t])
        return [ball(at+[-.190, 0, 0], (.090, .038, .115), "Hand.R", "Accent", rings=15, sides=32, square=.35), ball(at+[-.128, 0, 0], (.030, .042, .117), "Hand.R", "Belt", rings=11, sides=32, square=.35),
                tube(at+(handle-at)*[-1, 1, 1]*[-1, 1, 1], .0042, rigid(27*9, "Hand.R"), "Belt", sides=8)]
    return []


# ---------------------------------------------------------------------------------- colour and cloth
PALETTE = {   # top, bottom, accent, shoes, and a printed pattern
    "All black": ("1B1B1E", "17171A", "2A2A2E", "151517"), "All white/cream": ("F3EEE3", "EAE2D2", "FBF8F1", "E6DDCB"), "Earth tones": ("A9794F", "6B5138", "C9A66B", "5A4030"),
    "Chocolate brown and beige": ("5A3825", "D8C3A3", "8A5E3F", "4A2F20"), "Burgundy and wine": ("6E1A2D", "2B2226", "8E2A41", "3A141D"), "Olive and forest green": ("6C713E", "2F4634", "A3A566", "3B3A28"),
    "Pastel colors": ("F2C6D0", "CFE0F0", "D9CDEB", "F5EBDD"), "Baby blue and white": ("A9CDE8", "F6F6F2", "FFFFFF", "EEF1F2"), "Red statement piece": ("C4202E", "24242A", "D8323F", "1D1D20"),
    "Monochromatic grey": ("8C8F94", "54575C", "B9BCC0", "3E4045"), "Warm autumn colors": ("C2622D", "5B3A29", "DDA03A", "4B2E20"), "Cool jewel tones": ("0F6E6A", "2C2A68", "8A1F63", "1F1D3A"),
    "Bright primary colors": ("E23B2E", "2456C7", "F6C62F", "F4F4F4"), "Muted neutrals": ("CFC4B4", "9A9084", "E3DACC", "7B7268"), "Color blocking": ("F0F0EC", "263C8C", "E4572E", "F0B429", "block"),
    "Floral prints": ("F4E9DC", "6F8F73", "D9687A", "C9A27C", "floral"), "Stripes": ("F5F3EC", "2B3A55", "2B3A55", "F0EEE8", "stripes"), "Polka dots": ("1F2540", "F2EFE8", "C43C48", "1B1B22", "dots"),
    "Plaid": ("A8322F", "2C2F38", "E0C27A", "2B211C", "plaid"), "Abstract prints": ("EFE6D8", "27304A", "D8703F", "2B2B2B", "abstract")}
#: roughness, metalness, and the weave's scale and depth
FABRIC = {"Cotton": (.88, 0, .10), "Linen": (.93, 0, .22), "Ribbed knit": (.92, 0, .30), "Cashmere": (.97, 0, .10), "Chunky knit": (.95, 0, .42), "Satin": (.26, .12, 0), "Silk": (.34, .06, 0),
          "Velvet": (.80, .05, .08), "Chiffon": (.70, 0, .05), "Lace": (.80, 0, .50), "Denim": (.90, 0, .24), "Leather": (.38, .02, .07), "Suede": (.98, 0, .14), "Tweed": (.96, 0, .40), "Crochet": (.94, 0, .48),
          "Mesh": (.65, 0, .45), "Sheer fabric": (.55, 0, .03), "Jersey": (.84, 0, .06), "Sequins": (.18, .85, .60), "Bouclé": (.98, 0, .45), "Corduroy": (.93, 0, .36)}
MAKEUP = {   # lip colour, lip roughness, lid colour, lid strength, liner thickness-strength, blush colour, blush strength, brow strength
    "Minimal everyday makeup": ("C27C70", .55, "B98A78", .15, .2, "D98878", .18), "Clean girl makeup": ("C98478", .25, "C49A86", .15, .1, "E08E80", .28), "Glowy natural makeup": ("CC8175", .30, "D0A287", .25, .2, "E59A84", .32),
    "Soft glam": ("BD6A62", .40, "A0705A", .45, .6, "D47F72", .32), "Full glam": ("A8434A", .35, "7A4B3C", .70, 1., "CF6B66", .42), "Smoky brown eyes": ("B77468", .50, "5A3A2B", .85, .9, "C98070", .25),
    "Smoky black eyes": ("B07268", .50, "2A262A", .90, 1., "C28074", .20), "90s supermodel makeup": ("8C4A40", .60, "8A6250", .55, .7, "B9705F", .32), "60s mod makeup": ("E3A79C", .50, "E9E4EE", .85, 1., "E5A196", .20),
    "70s earthy makeup": ("B5623F", .45, "9A7B3E", .65, .5, "D07A4C", .38), "80s colorful makeup": ("D6276B", .30, "3E63C8", .85, .8, "E0497F", .50), "90s grunge makeup": ("5E2A2C", .70, "4B3636", .75, .9, "A87466", .12),
    "Romantic feminine makeup": ("D2607A", .35, "D99AA8", .50, .4, "E58095", .42), "Peachy summer makeup": ("E58062", .25, "F0A67C", .45, .2, "F09270", .42), "Berry-toned makeup": ("7E2347", .45, "8C4A66", .60, .5, "B84C6E", .36),
    "Bold red lip": ("B80F1E", .38, "C9A08C", .20, .6, "D58478", .16), "Glossy nude lip": ("CE9180", .08, "BF9480", .25, .4, "D98B7A", .24), "Matte neutral makeup": ("A96F60", .90, "A98571", .40, .3, "C08472", .22),
    "Editorial avant-garde makeup": ("2B2A6E", .20, "F2C230", .95, 1., "E0457A", .30), "Fresh-faced, barely-there makeup": ("CC8B7D", .60, "C99C88", .05, 0., "DE9484", .14)}


def rgb(text):
    return np.array([int(text[i:i+2], 16) for i in (0, 2, 4)])/255


def linear(text_or_rgb):
    c = rgb(text_or_rgb) if isinstance(text_or_rgb, str) else np.asarray(text_or_rgb, float)
    return np.where(c < .04045, c/12.92, ((c+.055)/1.055)**2.4)


def png(pixels):
    """An 8-bit RGB PNG of an (h, w, 3) array in 0..1."""
    data = (np.clip(pixels, 0, 1)*255+.5).astype(np.uint8)
    h, w = data.shape[:2]
    chunk = lambda tag, body: struct.pack(">I", len(body))+tag+body+struct.pack(">I", zlib.crc32(tag+body))
    raw = np.concatenate([np.zeros((h, 1), np.uint8), data.reshape(h, -1)], 1).tobytes()
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))+chunk(b"IDAT", zlib.compress(raw, 9))+chunk(b"IEND", b"")


def cloth(fabric, colors, pattern=None, size=256):
    """A tiling square of the cloth, print and weave together."""
    ground, second, third = (rgb(c) for c in colors)
    v, u = np.meshgrid(np.arange(size)/size, np.arange(size)/size, indexing="ij")
    img = np.tile(ground, (size, size, 1))
    lay = lambda mask, c: np.where(mask[..., None], c, img)
    if pattern == "stripes":
        img = lay((v*8) % 1 < .38, second)
    elif pattern == "dots":
        fold = lambda x: (x % 1)-.5
        img = lay((fold(u*5)**2+fold(v*5)**2 < .055) | (fold(u*5+.5)**2+fold(v*5+.5)**2 < .055), second)
    elif pattern == "plaid":
        for wave, c, share in (((u*2) % 1 < .34, second, .55), ((v*2) % 1 < .34, second, .55), ((u*2+.33) % 1 < .045, third, .9), ((v*2+.33) % 1 < .045, third, .9)):
            img = np.where(wave[..., None], img*(1-share)+c*share, img)
    elif pattern == "block":
        img = lay(v < .5, second)
        img = lay((v >= .5) & (v < .62), third)
    elif pattern in ("floral", "abstract"):
        rng = np.random.default_rng(5)
        for k in range(26 if pattern == "floral" else 14):
            cu, cv, r = rng.random(), rng.random(), rng.uniform(.035, .065) if pattern == "floral" else rng.uniform(.08, .17)
            du, dv = (u-cu+.5) % 1-.5, (v-cv+.5) % 1-.5
            far, turn = np.hypot(du, dv), np.arctan2(dv, du)
            if pattern == "floral":
                img = lay((far < r*1.5) & (np.abs(np.sin(turn-k)) < .16), rgb("5E7F56"))
                img = lay(far < r*(.72+.28*np.cos(5*turn+k)), third if k % 3 else second)
                img = lay(far < r*.26, rgb("F1C95B"))
            else:
                img = lay(far < r*(.75+.25*np.sin(3*turn+k)), (second, third, ground*.6+third*.4)[k % 3])
    weave = np.zeros((size, size))
    if fabric in ("Ribbed knit", "Corduroy"):
        weave = np.sin(u*math.tau*32)
    elif fabric in ("Chunky knit", "Crochet"):
        weave = np.sin(u*math.tau*12+1.6*np.abs(np.sin(v*math.tau*12)))
    elif fabric in ("Lace", "Mesh"):
        weave = np.sin(u*math.tau*20)*np.sin(v*math.tau*20)
    elif fabric in ("Denim", "Tweed", "Linen", "Cotton", "Jersey"):
        weave = np.sin((u+v)*math.tau*42)*.6+np.random.default_rng(1).normal(0, .4, (size, size))
    elif fabric in ("Bouclé", "Sequins", "Suede", "Cashmere", "Velvet", "Leather"):
        coarse = np.random.default_rng(2).normal(0, 1, (64, 64)) if fabric != "Sequins" else np.random.default_rng(2).uniform(-1.6, 1.6, (64, 64))
        weave = coarse.repeat(size//64, 0).repeat(size//64, 1)
    return img*(1+.42*FABRIC[fabric][2]*weave[..., None])


def face_paint(figure, makeup, size=256):
    """The face's skin with its make-up on, laid out by angle and height as `face` lays its texture."""
    lip, _, lid, strength, liner, blush, amount = makeup
    skin = rgb(figure.skin)
    t = np.linspace(-1, 1, 73)
    angles = math.pi*(.55*t+.45*t**3)
    a = np.interp(np.linspace(0, 1, size), np.linspace(0, 1, 73), angles)[None]
    y = (1-np.linspace(0, 1, size))[:, None]*.2255-.002
    x = across(SKULL, np.clip(y, -.002, .2235), 1)*np.sin(a)
    front = np.cos(a) > 0
    img = np.tile(skin, (size, size, 1))

    def lay(mask, color):
        return img*(1-mask[..., None])+rgb(color)*mask[..., None]
    spot = lambda cx, cy, wx, wy: np.where(front, np.exp(-((np.abs(x)-cx)/wx)**2-((y-cy)/wy)**2), 0)
    img = lay(.16*spot(0, .066, .012, .012), "B9584C")
    img = lay(amount*spot(.044, .076, .017, .014), blush)
    img = lay(strength*.75*spot(.034, .126, .021, .0085), lid)
    return img


def cloths(look):
    """Which materials are fabric, and the profile each is cut from."""
    fabric, kind = look["fabric"], look["bottoms"]
    low = ("Denim" if kind in JEANS else (fabric if fabric not in SHEER else "Satin") if kind == "Matching two-piece set" else
           {"Satin midi skirt": "Satin", "Leather skirt": "Leather", "Linen pants": "Linen", "Leggings": "Jersey"}.get(kind, "Cotton"))
    return {"Under": "Jersey", "Lining": "Jersey", "Bottom": low, "Top": fabric, "Scarf": "Silk"}


def materials(look, figure):
    """Every material by name, and the images they use."""
    colours = PALETTE[look["palette"]]
    top_c, low_c, accent, shoe = colours[:4]
    pattern = colours[4] if len(colours) > 4 else None
    makeup = MAKEUP[look["makeup"]]
    fabric, bottom = look["fabric"], look["bottoms"]
    denim = "23252B" if look["palette"] == "All black" else "DDE3E6" if look["palette"] == "All white/cream" else "4A6A92"
    images, records = [], {}

    def add(name, color, rough=.8, metal=0., alpha=1., image=None, both=False):
        surface = {"baseColorFactor": [*map(float, linear(color)), alpha], "metallicFactor": metal, "roughnessFactor": rough}
        if image is not None:
            images.append(("image/png", png(image)))
            surface["baseColorFactor"] = [1., 1., 1., alpha]
            surface["baseColorTexture"] = {"index": len(images)-1}
        records[name] = {"name": name, "pbrMetallicRoughness": surface, **({"alphaMode": "BLEND"} if alpha < 1 else {}), **({"doubleSided": True} if both else {})}

    def cloth_material(name, fabric, colors, pattern, alpha=1.):
        rough, metal, _ = FABRIC[fabric]
        add(name, colors[0], rough, metal, alpha, cloth(fabric, colors, pattern), True)

    skin = rgb(figure.skin)
    add("Skin", skin, .58)
    add("Face", skin, .56, image=face_paint(figure, makeup))
    add("EarInner", skin*.82, .65)
    add("BaseLayer", "3A3A40", .9)
    add("Lips", makeup[0], makeup[1])
    add("Lid", skin*(1-makeup[3])*.97+rgb(makeup[2])*makeup[3], .55)
    add("Lash", "17120F" if makeup[4] > .15 else "3A2A22", .7)
    add("Mouth", "3A1518", .8, both=True)
    add("Teeth", "F4EFE6", .3, both=True)
    add("Tongue", "C4626A", .4)
    add("Sclera", "F5F1EC", .18)
    add("Iris", figure.eyes, .15)
    add("Pupil", "0B0908", .08)
    add("Brow", rgb(figure.hair)*.8, .85)
    wet = look["hairstyle"] == "Wet-look slicked-back hair"
    add("Hair", rgb(figure.hair)*(.75 if wet else 1.), .16 if wet else .46, both=True)
    denim_top = fabric == "Denim"
    colors = (denim, "F2F2EE", accent) if denim_top and pattern is None else (top_c, low_c, accent)
    cloth_material("Top", fabric, colors, pattern, SHEER.get(fabric, 1.))
    add("Lining", rgb(colors[0])*.9+.04, .85, both=True)
    add("Under", "F1ECE2" if sum(rgb(top_c)) < 1.9 else rgb(low_c)*.9, .88, both=True)
    weave = cloths(look)["Bottom"]
    own = bottom == "Matching two-piece set"
    cloth_material("Bottom", weave, colors if own else (denim,)*3 if bottom in JEANS else (low_c, low_c, accent), pattern if own else None)
    add("Scarf", accent, FABRIC["Silk"][0], both=True)
    add("Belt", rgb(shoe)*.8, .5, both=True)
    add("Accent", accent, .55, both=True)
    add("Shoes", shoe, .45)
    add("Button", "E9E1D2", .4)
    add("Gold", "E2B55A", .22, 1.)
    add("Silver", "D8DBDF", .2, 1.)
    add("Gem", "F4FAFF", .03, .35)
    add("Pearl", "F4EDE4", .15, .15)
    add("Strap", "4A3022", .6)
    add("Dial", "1C1D22", .2)
    add("Frame", "17171A", .25)
    add("Glass", "191B22", .06, .3)
    add("Paper", "F2ECE0", .85, both=True)
    for name, weave in cloths(look).items():
        records[name]["extras"] = {"fabric": {"profile": weave, **fabric_sim.PROFILES[weave]}}
    return records, images


# ----------------------------------------------------------------------------------------- the whole
def build(look, figure, holds=None):
    """Meshes, glTF materials and images for a figure wearing a look."""
    records, images = materials(look, figure)
    covered = look["garment"] in DRESSES
    groups = {"Body": body(figure), "Face": face_mesh(), "Hair": hair(look["hairstyle"], figure), "Top": top(look, figure)}
    if not covered:
        groups["Bottoms"] = bottoms(look, figure)
    woven = cloths(look)
    groups["Shoes"] = [foot(side, s, .0055, "Shoes") for side, s in SIDES]
    if extra := accessories(look, figure):
        groups["Accessories"] = extra
    if held := props(holds):
        groups["Held"] = held
    used = sorted({p.material for parts in groups.values() for p in parts}, key=list(records).index)
    number = {name: i for i, name in enumerate(used)}
    # keep only the images the used materials show
    kept = []
    for name in used:
        texture = records[name]["pbrMetallicRoughness"].get("baseColorTexture")
        if texture:
            kept.append(images[texture["index"]])
            texture["index"] = len(kept)-1
    scale = figure.height_m/HEIGHT_M
    meshes = []
    for name, parts in groups.items():
        keys = [k for k in KEYS if any(k in p.keys for p in parts)]
        primitives = []
        for material in dict.fromkeys(p.material for p in parts):
            chosen = [p for p in parts if p.material == material]
            start = np.cumsum([0]+[len(p.points) for p in chosen])
            points = np.concatenate([p.points for p in chosen])*scale
            faces = np.concatenate([p.faces+n for p, n in zip(chosen, start)])
            normals = np.concatenate([smooth_normals(p.points, p.faces) for p in chosen])
            weights = np.concatenate([p.weights for p in chosen])
            strongest = np.argsort(-weights, axis=1, kind="stable")[:, :4]
            share = np.take_along_axis(weights, strongest, 1)
            share[share < 1e-4] = 0
            share /= share.sum(1, keepdims=True)
            strongest[share == 0] = 0
            targets = [np.concatenate([(p.keys[k]-p.points if k in p.keys else np.zeros_like(p.points)) for p in chosen])*scale for k in keys]
            weave = woven.get(material)
            hold = np.concatenate([np.ones(len(p.points)) if p.held else fabric_sim.default_hold(p.points, p.faces) for p in chosen]) if weave else None
            primitives.append(Primitive(points, normals, faces, strongest, share, number[material], np.concatenate([p.uv for p in chosen]), targets, weave, hold))
        meshes.append(Mesh(name, primitives, keys, [0.]*len(keys)))
    return meshes, [records[name] for name in used], kept
