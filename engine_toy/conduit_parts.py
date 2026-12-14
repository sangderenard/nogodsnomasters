"""Exposed conduit: EMT tubing, its fittings and boxes, in real trade sizes, and a run laid along a path.

Tubing (EMT, ANSI C80.3): trade size -> outside diameter, wall, the hand bender's centreline radius:
  1/2"  0.706" OD, 0.042" wall, 4" radius        3/4"  0.922", 0.049", 5-1/4"        1"  1.163", 0.057", 6-1/2"
Sticks come 10 ft long; a run is laid as sticks joined by set-screw couplings, bent at its corners at the bender's
radius (a field bend, the stick's own), ending in set-screw connectors locknutted into a box's knockout.

Fittings: the set-screw coupling and connector (zinc die-cast, a screw on top), the one-hole strap (NEC 358.30: a
strap within 3 ft of each box and every 10 ft between).

Boxes: the 4" square box (1-1/2" deep, concentric 1/2"-3/4" knockouts on every side), its blank cover, its
industrial raised cover holding one NEMA 5-20R receptacle (connector_bin.nema_receptacle), and the handy box.

`conduit_run(points, trade=...)` lays a run along an orthogonal path (the router's output): straight stretches
cut from sticks, couplings where one stick ends, a bend at each corner, straps by the code's spacing; its
`connects` record names the boxes it joins, so the conductors pulled through it can be named later.
"""
from __future__ import annotations

import math

import numpy as np

import connector_bin as cbin
from light_table_parts import _contact, _machine
from light_table_scene import Placement, compose
from modular_assembly import AssembledMachine

INCH = 0.0254
FOOT = 12 * INCH
#: trade size -> (outside diameter, wall, bender's centreline radius), metres
EMT = {"1/2": (0.706 * INCH, 0.042 * INCH, 4.0 * INCH),
       "3/4": (0.922 * INCH, 0.049 * INCH, 5.25 * INCH),
       "1": (1.163 * INCH, 0.057 * INCH, 6.5 * INCH)}
STICK = 10 * FOOT
STRAP_SPACING, STRAP_FROM_BOX = 10 * FOOT, 3 * FOOT
ZINC = "galvanized-steel"
DIECAST = "aluminium"
BOX = 4.0 * INCH
BOX_DEPTH = 1.5 * INCH

#: NEC Chapter 9: EMT's inside area (Table 4, in^2) and THHN/THWN-2 conductors' area by AWG (Table 5, in^2);
#: the fill allowed: one conductor 53 %, two 31 %, three or more 40 % (Table 1)
EMT_AREA_IN2 = {"1/2": 0.304, "3/4": 0.533, "1": 0.864}
THHN_AREA_IN2 = {18: 0.0055, 16: 0.0072, 14: 0.0097, 12: 0.0133, 10: 0.0211, 8: 0.0366, 6: 0.0507, 4: 0.0824, 3: 0.0973, 2: 0.1158}


def fill(trade, conductors):
    """The fill of a run of `trade` EMT pulled with `conductors` [AWG, ...] of THHN -> {"area_in2", "allowed_in2",
    "fraction", "ok"}; smallest trade that would take them under "fits"."""
    area = sum(THHN_AREA_IN2[g] for g in conductors)
    rule = 0.53 if len(conductors) == 1 else 0.31 if len(conductors) == 2 else 0.40
    fits = next((t for t in EMT_AREA_IN2 if area <= rule * EMT_AREA_IN2[t]), None)
    return {"area_in2": area, "allowed_in2": rule * EMT_AREA_IN2[trade], "fraction": area / EMT_AREA_IN2[trade],
            "ok": area <= rule * EMT_AREA_IN2[trade], "fits": fits}


def _unit(v):
    v = np.asarray(v, np.float64)
    return v / np.linalg.norm(v)


def _side(axis):
    a = _unit(axis)
    ref = np.array((0.0, 1.0, 0.0)) if abs(a[1]) < 0.9 else np.array((1.0, 0.0, 0.0))
    u = _unit(np.cross(a, ref))
    return a, u, np.cross(a, u)


def tube(identity, a, b, trade="1/2"):
    """A straight length of EMT from `a` to `b`: a turned tube (its bore open)."""
    od, wall, _r = EMT[trade]
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    L = float(np.linalg.norm(b - a))
    ro, ri = 0.5 * od, 0.5 * od - wall
    return cbin._lathe(identity, a, b - a, [[0.0, ri], [0.0, ro], [L, ro], [L, ri]], ZINC, role="conduit",
                       segments=24, conduit={"kind": "EMT", "trade": trade, "length_m": L})


def rounded_bend(corner, d_in, d_out, radius):
    """Centreline of a circular bend, including both straight-run tangencies."""
    d_in, d_out = _unit(d_in), _unit(d_out)
    corner = np.asarray(corner, np.float64)
    cos = float(np.clip(d_in @ d_out, -1.0, 1.0))
    theta = math.acos(cos)
    t = radius * math.tan(0.5 * theta)
    start, end = corner - d_in * t, corner + d_out * t
    centre = start + _unit(d_out - d_in * cos) * radius
    pts = []
    for k in range(13):
        f = k / 12
        ang = f * theta
        pts.append(centre + (start - centre) * math.cos(ang) + d_in * radius * math.sin(ang))
    return pts


def bend(identity, corner, d_in, d_out, trade="1/2"):
    """A field bend at the nominal EMT radius and its straight-run tangencies."""
    od, _wall, r = EMT[trade]
    pts = rounded_bend(corner,d_in,d_out,r)
    theta = math.acos(float(np.clip(_unit(d_in) @ _unit(d_out),-1,1)))
    part = cbin._tube(identity, pts, 0.5 * od, ZINC, role="conduit", sides=20,
                      conduit={"kind": "EMT", "trade": trade, "bend_deg": round(math.degrees(theta), 1),
                               "radius_m": r})
    return [part], pts[0], pts[-1]


def coupling(identity, at, axis, trade="1/2"):
    """A set-screw coupling joining two sticks at `at`: the zinc sleeve, its stop in the middle, a screw each side."""
    od, _w, _r = EMT[trade]
    ro = 0.5 * od + 0.0022
    L = 1.75 * INCH
    a, u, v = _side(axis)
    at = np.asarray(at, np.float64)
    parts = [cbin._lathe(identity, at - a * 0.5 * L, a,
                         [[0.0, 0.5 * od], [0.0, ro], [0.004, ro + 0.0004], [L - 0.004, ro + 0.0004], [L, ro],
                          [L, 0.5 * od]], DIECAST, role="conduit-fitting", segments=24,
                         fitting={"kind": "set-screw coupling", "trade": trade})]
    for k, s in enumerate((-1, 1)):
        parts.append(cbin._lathe(f"{identity}.screw_{k}", at + a * s * 0.25 * L + u * ro, u,
                                 [[0.0, 0.0], [0.0, 0.0028], [0.0025, 0.0028], [0.0025, 0.0]], "steel-plate",
                                 segments=12))
    return parts


def connector(identity, at, axis, trade="1/2"):
    """A set-screw connector: its sleeve on the tube's end, a hex shoulder at the box's wall, the threaded nose
    through the knockout and its locknut inside. `at` the box wall's outer face, `axis` into the box."""
    od, _w, _r = EMT[trade]
    a, u, v = _side(axis)
    at = np.asarray(at, np.float64)
    ro = 0.5 * od + 0.002
    hexr = ro + 0.004
    parts = [cbin._lathe(identity, at - a * 0.024, a,
                         [[0.0, 0.5 * od], [0.0, ro], [0.018, ro], [0.018, hexr], [0.024, hexr], [0.024, 0.5 * od]],
                         DIECAST, role="conduit-fitting", segments=24,
                         fitting={"kind": "set-screw connector", "trade": trade}),
             cbin._lathe(f"{identity}.screw", at - a * 0.012 + u * ro, u,
                         [[0.0, 0.0], [0.0, 0.0028], [0.0025, 0.0028], [0.0025, 0.0]], "steel-plate", segments=12),
             cbin._lathe(f"{identity}.nose", at, a, [[0.0, 0.5 * od - 0.0005], [0.0, 0.5 * od + 0.001],
                                                    [0.010, 0.5 * od + 0.001], [0.010, 0.5 * od - 0.0005]],
                         DIECAST, segments=24),
             cbin._lathe(f"{identity}.locknut", at + a * 0.0025, a,
                         [[0.0, 0.5 * od + 0.001], [0.0, hexr + 0.002], [0.003, hexr + 0.002], [0.003, 0.5 * od + 0.001]],
                         ZINC, segments=8, lathe_smooth=False)]
    return parts


def strap(identity, at, axis, wall_normal, trade="1/2"):
    """A one-hole strap over the tube at `at` (the tube's centre), screwed to the wall behind it (`wall_normal`
    out of the wall): the saddle round the tube and its foot with the screw."""
    od, _w, _r = EMT[trade]
    a = _unit(axis)
    n = _unit(wall_normal)
    s = np.cross(n, a)
    at = np.asarray(at, np.float64)
    r = 0.5 * od + 0.0012
    pts = [at - n * (0.5 * od) + s * (r + 0.006)]
    pts += [at + (s * math.cos(t) + n * math.sin(t)) * r for t in np.linspace(0.0, math.pi, 9)]
    parts = [cbin._tube(identity, [p - a * 0.0 for p in pts], 0.0009, ZINC, role="conduit-fitting", sides=6,
                        fitting={"kind": "one-hole strap", "trade": trade})]
    foot = at - n * (0.5 * od) + s * (r + 0.006)
    parts.append(cbin._box(f"{identity}.foot", foot - n * 0.0005, (0.008, 0.007, 0.0006), [s, a, n], ZINC))
    parts.append(cbin._lathe(f"{identity}.screw", foot, n, [[0.0, 0.0], [0.0, 0.0040], [0.0020, 0.0035],
                                                           [0.0020, 0.0]], "steel-plate", segments=12))
    return parts


def square_box(identity, at, normal, up=(0.0, 1.0, 0.0), *, cover="blank", knockouts=()):
    """A 4" square box on a wall: `at` the wall at the box's centre, `normal` out of the wall. `cover` "blank",
    "duplex" (an industrial raised cover with a NEMA 5-20R) or None (open). `knockouts` [(side, trade)]: the
    knockouts punched for conduit ("top", "bottom", "left", "right") -> (parts, {side: the knockout's outer
    point, the direction into the box})."""
    n = _unit(normal)
    u = _unit(np.asarray(up, np.float64) - n * (np.asarray(up) @ n))
    v = np.cross(u, n)
    at = np.asarray(at, np.float64)
    c = at + n * 0.5 * BOX_DEPTH
    parts = [cbin._box(identity, c - n * (0.5 * BOX_DEPTH - 0.0008), (0.5 * BOX, 0.5 * BOX, 0.0008), [v, u, n], ZINC,
                       role="junction-box", box={"kind": "4in square", "depth_in": 1.5, "cover": cover})]
    for side, (d, half) in {"top": (u, (0.5 * BOX, 0.0008, 0.5 * BOX_DEPTH)),
                            "bottom": (-u, (0.5 * BOX, 0.0008, 0.5 * BOX_DEPTH)),
                            "left": (-v, (0.0008, 0.5 * BOX, 0.5 * BOX_DEPTH)),
                            "right": (v, (0.0008, 0.5 * BOX, 0.5 * BOX_DEPTH))}.items():
        parts.append(cbin._box(f"{identity}.wall_{side}", c + d * (0.5 * BOX - 0.0008), half, [v, u, n], ZINC))
    holes = {}
    for side, trade in knockouts:
        d = {"top": u, "bottom": -u, "left": -v, "right": v}[side]
        holes[side] = (c + d * 0.5 * BOX, -d, trade)
    if cover:
        front = at + n * BOX_DEPTH
        raised = 0.5 * INCH if cover == "duplex" else 0.0
        parts.append(cbin._box(f"{identity}.cover", front + n * (0.0006 + 0.5 * raised),
                               (0.5 * BOX + 0.001, 0.5 * BOX + 0.001, 0.0006 + 0.5 * raised), [v, u, n], ZINC,
                               role="box-cover", cover=cover))
        for sx, sy in ((-1, -1), (1, 1)):
            parts.append(cbin._lathe(f"{identity}.cover_screw_{'a' if sx < 0 else 'b'}",
                                     front + n * (0.0012 + raised) + v * sx * 0.045 + u * sy * 0.045, n,
                                     [[0.0, 0.0], [0.0, 0.0035], [0.0012, 0.0030], [0.0012, 0.0]], "steel-plate",
                                     segments=12))
        if cover == "duplex":
            for k, s in enumerate((1, -1)):
                parts += cbin.nema_receptacle(f"{identity}.receptacle_{k + 1}",
                                              front + n * (0.0012 + raised) + u * s * 0.0195, n, u, amps=20)
    return parts, holes


def conduit_run(identity, points, *, trade="1/2", wall_normal=(0.0, 0.0, 1.0), ends=(), conductors=None):
    """EMT laid along the orthogonal path `points` (each corner bent at the bender's radius): sticks of at most
    10 ft joined by couplings, straps within 3 ft of each end and every 10 ft between, a set-screw connector at
    each end in `ends` ((at, into the box) for the first and last point, or None). -> parts."""
    pts = [np.asarray(p, np.float64) for p in points]
    parts = []
    # the straight stretches between the bends
    stretches = []
    cursor = pts[0]
    for k in range(1, len(pts) - 1):
        bparts, start, end = bend(f"{identity}.bend_{k}", pts[k], pts[k] - pts[k - 1], pts[k + 1] - pts[k], trade)
        parts += bparts
        stretches.append((cursor, start))
        cursor = end
    stretches.append((cursor, pts[-1]))
    laid = 0.0                                   # length of tube since the last coupling
    total = sum(float(np.linalg.norm(b - a)) for a, b in stretches)
    along = 0.0
    straps = []
    for s, (a, b) in enumerate(stretches):
        L = float(np.linalg.norm(b - a))
        d = _unit(b - a)
        x = 0.0
        while x < L - 1e-6:
            step = min(L - x, STICK - laid)
            parts.append(tube(f"{identity}.tube_{s}_{int(x * 1000)}", a + d * x, a + d * (x + step), trade))
            x += step
            laid += step
            if laid >= STICK - 1e-6 and x < L - 1e-6:
                parts += coupling(f"{identity}.coupling_{s}_{int(x * 1000)}", a + d * x, d, trade)
                laid = 0.0
        # straps on this stretch: 3 ft from the run's ends, then every 10 ft
        for q in np.arange(0.0, L, 0.25):
            g = along + q
            if (abs(g - min(STRAP_FROM_BOX, 0.5 * total)) < 0.125 or abs(g - max(total - STRAP_FROM_BOX, 0.5 * total)) < 0.125
                    or (STRAP_FROM_BOX < g < total - STRAP_FROM_BOX and abs((g - STRAP_FROM_BOX) % STRAP_SPACING) < 0.125)):
                if not straps or g - straps[-1] > 0.5:
                    straps.append(g)
                    parts += strap(f"{identity}.strap_{len(straps)}", a + d * q, d, wall_normal, trade)
        along += L
    for k, end in enumerate(ends):
        if end is not None:
            at, into = end
            parts += connector(f"{identity}.connector_{k}", at, into, trade)
    parts[0].attributes["conduit_run"] = {"trade": trade, "length_m": round(total, 3), "straps": len(straps),
                                          "bends": len(pts) - 2}
    if conductors:
        f = fill(trade, conductors)
        if not f["ok"]:
            raise ValueError(f"{identity}: {len(conductors)} conductors fill {f['fraction']:.0%} of {trade} EMT, "
                             f"over the code's limit; {f['fits'] or 'no listed trade'} would take them")
        parts[0].attributes["conduit_run"].update(conductors=list(conductors), fill=round(f["fraction"], 3))
    return parts


def demo_wall(trade="1/2"):
    """A run on a wall: a junction box high on the left, a duplex outlet box at bench height to the right, the EMT
    between them down and across with two bends, strapped by the code."""
    m = _machine("emt-demo", "EMT conduit run",
                 "A 4-inch square junction box and a duplex outlet box joined by 1/2-inch EMT: set-screw "
                 "connectors, field bends, couplings and one-hole straps by NEC 358.30.")
    wall = np.array((0.0, 0.0, 1.0))
    m.parts.append(cbin._box("emt-demo.wall", (0.7, 1.4, -0.0064), (2.4, 1.4, 0.0064),
                             [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)], "painted-drywall",
                             role="structure"))
    jb, jholes = square_box("emt-demo.junction", (-1.2, 2.2, 0.0), wall, knockouts=[("bottom", trade)])
    ob, oholes = square_box("emt-demo.outlet", (2.6, 0.45, 0.0), wall, cover="duplex", knockouts=[("left", trade)])
    m.parts += jb + ob
    off = 0.5 * BOX_DEPTH
    a_at, a_in, _ = jholes["bottom"]
    b_at, b_in, _ = oholes["left"]
    start = a_at - a_in * 0.024
    finish = b_at - b_in * 0.024
    path = [start, np.array((start[0], finish[1], off)), finish]
    path = [np.array((p[0], p[1], off)) for p in path]
    m.parts += conduit_run("emt-demo.run", path, trade=trade, wall_normal=wall,
                           ends=[(a_at, a_in), (b_at, b_in)])
    return m


CONDUIT_PARTS = {"emt-demo": demo_wall}
