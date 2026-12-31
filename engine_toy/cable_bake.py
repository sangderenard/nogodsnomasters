"""Baked cables: a patch cable relaxed to rest as the elastic rod it is, drawn
in full, and reduced from that reference for live use.

`relax(...)` takes a cable's two clamped ends (where each plug's strain
relief lets go of it, and the direction it leaves along), its length, and
what it may lie on or against (axis-aligned boxes: the machines and the
other plugs; a floor), and settles it under gravity. The cable is a
discrete elastic rod (CABLES: its radius, weight per metre and bending
stiffness EI): inextensible links, bending resisted at every joint, each
end clamped in place and direction for one link (a BNC boot is rigid), kept
a radius off every box, the floor and itself, with friction where it lies.
Its rest shape is the minimum of that energy (bending, gravity, the links'
and the contacts' springs), found by our own L-BFGS from
light_table_cabling's catenary-and-drape route, the links held to length by
an augmented Lagrangian, coarse links first; it stops when the shape stops
(no point moving 10 um in 50 steps, or the energy gained below lifting the
cable 10 um). The relaxer is written in AbstractTensor's
operations only, so it ports to the compiled engine; the seed route and the
drawing below are still NumPy.

The bake is long (thousands of evaluations) and deterministic: `baked(...)`
and `baked_together(...)` keep each result in BAKE_DIR keyed by its inputs.

`cable_mesh(points, radius, sides)` sweeps the jacket round the rested
centreline with rotation-minimising frames, the reference drawing
(`REFERENCE_SIDES` round, a ring every `REFERENCE_RING_M`). `reduce(points,
radius, tolerance_m)` is that drawing cut for live use: the centreline
kept where it bends (Ramer-Douglas-Peucker to `tolerance_m`) and the sides
cut until the polygon's sagitta is within the same tolerance; `lod_ladder`
the reductions at a few tolerances with their triangle counts and errors.

`bnc_plug_parts(...)` draws a BNC plug as built along its socket's axis:
the knurled coupling sleeve, the body, the crimp ferrule and the tapered,
ribbed strain-relief boot the cable leaves from.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import mkstemp

import numpy as np

#: cable stock: outer radius, mass per metre, bending stiffness EI (N m^2),
#: jacket material, the friction it lies with; its minimum bend radius is
#: ten times its diameter (MIN_BEND_DIAMETERS), the usual rule for coax
CABLES = {
    "RG-58": {"radius": 0.0025, "kg_per_m": 0.039, "ei": 1.5e-3, "material": "pvc-insulation", "mu": 0.6},
    "RG-174": {"radius": 0.00140, "kg_per_m": 0.012, "ei": 1.5e-4, "material": "pvc-insulation", "mu": 0.6},
    # 16 AWG zip cord, the pair moulded side by side (its width taken as round)
    "zip-16": {"radius": 0.0021, "kg_per_m": 0.026, "ei": 4.0e-4, "material": "pvc-insulation", "mu": 0.6},
    "mains-3core": {"radius": 0.0035, "kg_per_m": 0.080, "ei": 6.0e-3, "material": "pvc-insulation", "mu": 0.7},
}
GRAVITY = 9.81
MIN_BEND_DIAMETERS = 10.0
#: each plug's flexible strain relief: a moulded sleeve RELIEF_M long that
#: carries on from the rigid boot, its stiffness falling from RELIEF_GAIN
#: times the cable's at the boot to the cable's own at its tip (a graded
#: stiffness is what a relief is for: the bend spreads along it instead of
#: kinking where the rigid boot lets go), drawn ribbed and tapering from
#: RELIEF_ROOT_OVER proud of the cable to RELIEF_TIP_OVER
RELIEF_M, RELIEF_GAIN, RELIEF_ROOT_OVER, RELIEF_TIP_OVER, RELIEF_RIBS = 0.032, 30.0, 0.0012, 0.00025, 6


def relief_stiffness(count, rest, gain=RELIEF_GAIN, reach=RELIEF_M):
    """Each interior joint's bending stiffness as a multiple of the cable's:
    graded down each relief from `gain` at the boot to 1 at its tip."""
    j = np.arange(1, count - 1, dtype=np.float64)
    s = np.minimum(j, count - 1 - j) * rest
    f = np.clip(1.0 - s / reach, 0.0, 1.0)
    return 1.0 + (gain - 1.0) * f ** 2
#: how far along from each plug a too-tight bend makes that plug an elbow
END_CHECK_M = 0.06


def min_bend_radius(cable):
    return MIN_BEND_DIAMETERS * 2.0 * CABLES[cable]["radius"]


def end_bend_radii(points, reach=END_CHECK_M):
    """The tightest bend radius within `reach` of each end of a rested
    centreline: (at a, at b)."""
    p = np.asarray(points, np.float64)
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    link = float(seg.mean())
    curv = np.linalg.norm(p[:-2] - 2 * p[1:-1] + p[2:], axis=1) / link ** 2
    k = max(int(reach / link), 1)
    return 1.0 / max(curv[:k].max(), 1e-9), 1.0 / max(curv[-k:].max(), 1e-9)
#: the rod's link length, and the reference drawing's ring spacing and sides
LINK_M, REFERENCE_RING_M, REFERENCE_SIDES = 0.012, 0.0012, 32   # the finest link: the drawing splines it
#: where baked cables are kept (override with CABLE_BAKE_DIR)
BAKE_DIR = Path(os.environ.get("CABLE_BAKE_DIR", Path(__file__).with_name("cable_bakes")))
BAKE_VERSION = 13
#: how hard a bake tries: "standard", or "max" for reference renders (finer
#: links, a stiller rest, more rounds). Chosen by CABLE_BAKE_QUALITY.
QUALITIES = {"standard": {"link_m": 0.012, "move_tol": 1e-5, "gtol": 2e-2, "rounds": 12, "max_iter": 3000},
             "max": {"link_m": 0.006, "move_tol": 2e-6, "gtol": 4e-3, "rounds": 24, "max_iter": 12000}}


def quality():
    return QUALITIES[os.environ.get("CABLE_BAKE_QUALITY", "standard")]


# ---------------------------------------------------------------------
#  RELAXING THE ROD
# ---------------------------------------------------------------------
def _resample(points, count):
    p = np.asarray(points, np.float64)
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.linspace(0.0, s[-1], count)
    return np.stack([np.interp(t, s, p[:, k]) for k in range(3)], axis=1)


def _seed(a, a_dir, b, b_dir, length, floor_y, boxes, count):
    """Clamp links at both ends, the catenary/drape between them."""
    from light_table_cabling import relaxed_cable_route
    a1, b1 = a + a_dir * LINK_M, b + b_dir * LINK_M
    chord = float(np.linalg.norm(b1 - a1))
    inner = length - 2 * LINK_M
    slack = min(max(inner / max(chord, 1e-9) - 1.0, 0.0), 1.0)
    floor = None if floor_y is None else min(floor_y, a1[1], b1[1])
    route = relaxed_cable_route(tuple(a1), tuple(b1), slack_fraction=slack, samples=64,
                                floor_y=floor, boxes=boxes)
    mid = _resample(route, count - 2)
    return np.vstack([a, mid, b])


def _tensors():
    """AbstractTensor on its NumPy backend: the relaxer is written in its
    operations only (slices, concatenation, elementwise arithmetic, masks
    and reductions), so it compiles with the rest of the engine."""
    import sys
    turing = os.environ.get("TURING_ROOT") or str(Path(__file__).resolve().parents[1] / "turing")
    if turing not in sys.path:
        sys.path.insert(0, turing)
    from src.common.tensors.abstraction import AbstractTensor
    from src.common.tensors.numpy_backend import NumPyTensorOperations
    return AbstractTensor, (lambda v: AbstractTensor.get_tensor(np.asarray(v, np.float64),
                                                                 cls=NumPyTensorOperations))


LINK_SPRING_PER_BEND = 100.0   # the links' spring, against a node's bending stiffness
STRETCH_TOL_M = 1e-6
MOVE_TOL_M = 1e-5          # at rest: no point moves 10 um in 50 steps
GTOL_PER_WEIGHT = 2e-2     # at rest: no point feels 2% of its own link's weight (far below a visible creep)


def _pad(AT, t, before, after):
    """`t` with `before` and `after` rows of zeros (a slice-add, written as
    concatenation so it stays one tensor expression)."""
    z = t[:1] * 0.0
    return AT.cat([z] * before + [t] + [z] * after, dim=0)


def _up(AT, x):
    zero = x[:, :1] * 0.0
    return AT.cat([zero, zero + 1.0, zero], dim=1)


def _energy(AT, x, k):
    """The cable's energy and its gradient, both as AbstractTensor
    expressions: bending (the discrete curvature squared), gravity, every
    link a spring to its rest length, and penalties for the floor, the boxes
    and the cable passing through itself. `k` holds the constants."""
    c = x[:-2] - 2.0 * x[1:-1] + x[2:]
    kc_ = c * k["kbj"]                                       # each joint's own stiffness (the reliefs)
    e = 0.5 * (kc_ * c).sum() + (k["mg"] * x[:, 1:2]).sum()
    g = _pad(AT, kc_, 0, 2) - 2.0 * _pad(AT, kc_, 1, 1) + _pad(AT, kc_, 2, 0) + _up(AT, x) * k["mg"]
    d = x[1:] - x[:-1]
    n = ((d * d).sum(dim=1) + 1e-30).sqrt().unsqueeze(1)
    stretch = n - k["rest"]
    e = e + (0.5 * k["ks"] * stretch * stretch).sum() + (k["lam"] * stretch).sum()
    t = (k["ks"] * stretch + k["lam"]) / n * d
    g = g + _pad(AT, t, 1, 0) - _pad(AT, t, 0, 1)
    kc = k["kc"]
    if k["floor"] is not None:
        pen = (k["floor"] + k["r"] - x[:, 1:2]).clamp(min=0.0)
        e = e + (0.5 * kc * pen * pen).sum()
        g = g - _up(AT, x) * (pen * kc)
    if k["lo"] is not None:
        p = x.unsqueeze(1)
        gaps = AT.cat([p - k["lo"], k["hi"] - p], dim=2)        # (n, B, 6)
        depth = gaps.min(dim=2)                                  # (n, B)
        pen = depth * (gaps > 0.0).float().min(dim=2)            # inside only
        face = (gaps <= depth.unsqueeze(2)).float()
        e = e + 0.5 * kc * (pen * pen).sum()
        dirn = face * k["face_sign"] * (pen * float(kc)).unsqueeze(2)
        g = g + (dirn[:, :, :3] + dirn[:, :, 3:]).sum(dim=1)
    if k.get("pairs") is not None:
        # the candidate pairs (near in space, far along the cable), as an
        # incidence matrix: +1 at a pair's first point, -1 at its second
        inc = k["pairs"]                                         # (n, P)
        q = inc.transpose(0, 1).matmul(x)                        # (P, 3): x_i - x_j
        dist = ((q * q).sum(dim=1) + 1e-30).sqrt().unsqueeze(1)
        pen = (2.0 * k["r"] - dist).clamp(min=0.0)
        e = e + 0.5 * kc * (pen * pen).sum()
        g = g - inc.matmul(q / dist * (kc * pen))
    if k.get("contacts") is not None:
        from src.common.tensors.abstraction_methods.indexing import scatter

        left, right, diameter, stiffness = k["contacts"]
        delta = x.index_select(0, left) - x.index_select(0, right)
        distance = ((delta * delta).sum(dim=1) + 1e-30).sqrt().unsqueeze(1)
        pen = (diameter - distance).clamp(min=0.0)
        force = delta * (stiffness * pen / distance)
        e = e + (0.5 * stiffness * pen * pen).sum()
        g = scatter(scatter(g, left, -force), right, force)
    if k.get("box_contacts") is not None:
        from src.common.tensors.abstraction_methods.indexing import scatter

        points, lo, hi, stiffness = k["box_contacts"]
        p = x.index_select(0, points)
        gaps = AT.cat([p - lo, hi - p], dim=1)
        depth = gaps.min(dim=1).unsqueeze(1)
        pen = depth.clamp(min=0.0)
        face = (gaps <= depth).float() * k["face_sign"]
        direction = face[:, :3] + face[:, 3:]
        e = e + (0.5 * stiffness * pen * pen).sum()
        g = scatter(g, points, direction * (stiffness * pen))
    return e, g * k["free"]


def _candidate_pairs(T, pts, r, far, reach):
    """The self-contact candidates: points within `reach` of each other in
    space and more than `far` links apart along the cable, as an incidence
    matrix (n, P), or None when there are none. Found once per round (the
    cable moves much less than `reach` within one)."""
    p = np.asarray(pts, np.float64)
    d = np.linalg.norm(p[:, None] - p[None], axis=2)
    i, j = np.nonzero(np.triu(d < reach, far + 1))
    if not len(i):
        return None
    inc = np.zeros((len(p), len(i)))
    inc[i, np.arange(len(i))] = 1.0
    inc[j, np.arange(len(i))] = -1.0
    return T(inc)


#: a probe called as WATCH(iteration, x, energy, gradient, step) after every
#: accepted step (None in use): for studying how the minimiser spends its time
WATCH = None


def _dot(a, b):
    return float((a * b).sum().item())


def _finish(steps):
    while True:
        try:
            next(steps)
        except StopIteration as finished:
            return finished.value


def _lbfgs(AT, f, x, **kw):
    return _finish(_lbfgs_steps(AT, f, x, **kw))


def _lbfgs_steps(AT, f, x, *, memory=12, max_iter=4000, gtol=1e-7, move_tol=None, energy_tol=None, window=50):
    """Limited-memory BFGS with a backtracking (Armijo) line search, in
    tensor operations and scalar control flow only. `f(x)` gives (energy,
    gradient). Stops when no component of the gradient exceeds `gtol`, or
    when no point has moved `move_tol` over the last `window` steps: the
    shape has stopped, whatever residue of force (the links' high-frequency
    zigzag) is still being traded about; or when the last `window` steps
    gained less than `energy_tol` (a frictionless drift: the part lying on
    the floor sliding, which a real floor's friction would have stopped)."""
    e, g = f(x)
    e = float(e.item())
    yield x
    S, Y, rho = [], [], []
    it = 0
    anchor, anchor_e = x, e
    for it in range(1, max_iter + 1):
        if float(g.abs().max().item()) < gtol:
            break
        if move_tol is not None and it % window == 0:
            if float((x - anchor).abs().max().item()) < move_tol:
                break
            if energy_tol is not None and anchor_e - e < energy_tol:
                break
            anchor, anchor_e = x, e
        q, alphas = g, []
        for s_, y_, r_ in reversed(list(zip(S, Y, rho))):
            a_ = r_ * _dot(s_, q)
            alphas.append(a_)
            q = q - y_ * a_
        if Y:
            q = q * (_dot(S[-1], Y[-1]) / _dot(Y[-1], Y[-1]))
        for (s_, y_, r_), a_ in zip(zip(S, Y, rho), reversed(alphas)):
            q = q + s_ * (a_ - r_ * _dot(y_, q))
        p = q * -1.0
        slope = _dot(g, p)
        if slope >= 0.0:                      # not downhill: forget, steepest descent
            S, Y, rho = [], [], []
            p, slope = g * -1.0, -_dot(g, g)
        step = 1.0 if S else min(1.0, 1e-3 / max(float(g.abs().max().item()), 1e-30))
        for _ in range(40):
            xn = x + p * step
            en, gn = f(xn)
            en = float(en.item())
            if en <= e + 1e-4 * step * slope:
                break
            step *= 0.5
            yield x
        else:
            break
        s_, y_ = xn - x, gn - g
        sy = _dot(s_, y_)
        if sy > 1e-30:
            S.append(s_); Y.append(y_); rho.append(1.0 / sy)
            if len(S) > memory:
                S.pop(0); Y.pop(0); rho.pop(0)
        x, e, g = xn, en, gn
        if WATCH is not None:
            WATCH(it, x, e, g, step)
        yield x
    return x, it, float(g.abs().max().item())


COARSE_LEVELS = 2          # relaxed first at 4x, 2x the link, each the seed of the next


def _link_sizes(length):
    base = quality()["link_m"]
    for level in range(COARSE_LEVELS + (1 if base < LINK_M else 0), -1, -1):
        link = base * 2 ** level
        if not level or length / link >= 8:
            yield link


def _link_count(length, link):
    return max(int(round(length / link)), 7)


class CableRelaxation:
    """State of a cut cable's settle. Advance it from the caller's own tick.

    Give it the current centreline as a seed. If a plug moves, start from the
    last visible centreline with the same cut length and the new plug poses.
    """

    def __init__(self, a, a_dir, b, b_dir, length, *, seed, cable="RG-58", floor_y=0.0, boxes=()):
        a, b, a_dir, b_dir = (np.asarray(v, np.float64) for v in (a, b, a_dir, b_dir))
        seed = np.array(seed, dtype=np.float64, copy=True)
        if any(v.shape != (3,) or not np.isfinite(v).all() for v in (a, b, a_dir, b_dir)):
            raise ValueError("Cable ends and axes need finite XYZ coordinates")
        if not math.isfinite(length) or length <= 0 or np.linalg.norm(b - a) > length:
            raise ValueError("Cable ends are farther apart than the cut length")
        a_norm, b_norm = np.linalg.norm(a_dir), np.linalg.norm(b_dir)
        if not a_norm or not b_norm:
            raise ValueError("Cable plugs need nonzero exit directions")
        if (seed.ndim != 2 or seed.shape[1] != 3 or len(seed) < 2 or not np.isfinite(seed).all()
                or not np.any(np.diff(seed, axis=0))):
            raise ValueError("Cable needs a finite seed centreline")
        if cable not in CABLES:
            raise ValueError(f"Unknown cable stock {cable!r}")
        # Each pass clamps one full link to each boot's exit axis.
        for link in _link_sizes(length):
            rest = length / _link_count(length, link)
            if np.linalg.norm(b + b_dir / b_norm * rest - a - a_dir / a_norm * rest) > length - 2 * rest + 1e-12:
                raise ValueError("The cut cable cannot span those plug directions")
        self._length = length
        self._fitting = False
        self._fit_accepted = False
        self._steps = _relax_steps(a.copy(), a_dir.copy(), b.copy(), b_dir.copy(), length,
                                   cable=cable, floor_y=floor_y, boxes=tuple(boxes), seed=seed)
        self.report = None

    @classmethod
    def fit_route(cls, a, a_dir, b, b_dir, *, route, slack_m, **kw):
        """Fit an uncut lead to an obstacle-routed centreline and service slack.

        The proposed cut stays unavailable to inventory until the rod has settled.
        """
        if not math.isfinite(slack_m) or slack_m < 0:
            raise ValueError("Cable slack needs a nonnegative length in metres")
        route = np.asarray(route, dtype=np.float64)
        if route.ndim != 2 or route.shape[1] != 3 or len(route) < 2:
            raise ValueError("Cable needs an XYZ route between the plug exits")
        if (np.linalg.norm(route[0] - a) > STRETCH_TOL_M or np.linalg.norm(route[-1] - b) > STRETCH_TOL_M):
            raise ValueError("The cable route must start and end at its plug exits")
        length = float(np.linalg.norm(np.diff(route, axis=0), axis=1).sum()) + slack_m
        solve = cls(a, a_dir, b, b_dir, length, seed=route, **kw)
        solve._fitting = True
        return solve

    @property
    def cut_length_m(self):
        """The existing lead's length, or the accepted cut of an automatic fit."""
        return self._length if not self._fitting or self._fit_accepted else None

    def advance(self, work):
        """Run at most `work` evaluations or projection sweeps. Return a new
        drawable centreline, or None if the caller should keep its last one.
        `report` becomes available after the last projection sweep.
        """
        if isinstance(work, bool) or not isinstance(work, int) or work < 1:
            raise ValueError("Cable solve work must be a positive integer")
        if self.report is not None:
            return None
        last = None
        for _ in range(work):
            try:
                last = next(self._steps)
            except StopIteration as finished:
                points, self.report = finished.value
                break
        else:
            points = last.numpy()
        if np.linalg.norm(np.diff(points, axis=0), axis=1).sum() <= self._length + STRETCH_TOL_M:
            if self._fitting and self.report is not None:
                self._fit_accepted = self.report["converged"] and self.report["max_stretch_m"] <= STRETCH_TOL_M
            return np.array(points, copy=True)
        return None


def relax(a, a_dir, b, b_dir, length, *, cable="RG-58", floor_y=0.0, boxes=(), seed=None, **kw):
    """`_relax_level` coarse to fine: the rod relaxed with links 2^k times
    LINK_M long, each shape the seed of the next, so the fine level starts
    near its rest and only settles what the coarse links could not bend.
    (A finely divided rod is stiff to a gradient method: its bending couples
    the points four at a time, and each halving of the link slows the
    settling of its long waves sixteenfold.)"""
    return _finish(_relax_steps(a, a_dir, b, b_dir, length, cable=cable, floor_y=floor_y,
                                boxes=boxes, seed=seed, **kw))


def _relax_steps(a, a_dir, b, b_dir, length, *, cable, floor_y, boxes, seed, **kw):
    report = None
    for link in _link_sizes(length):
        seed, report = yield from _relax_level_steps(a, a_dir, b, b_dir, length, cable=cable, floor_y=floor_y,
                                                     boxes=boxes, seed=seed, link_m=link, **kw)
    report["levels"] = COARSE_LEVELS + 1
    return seed, report


def _relax_level_steps(a, a_dir, b, b_dir, length, *, cable="RG-58", floor_y=0.0, boxes=(), rounds=None,
                 max_iter=None, seed=None, link_m=LINK_M, relief=True):
    """The rested centreline of a cable `length` long from end `a` (leaving
    along `a_dir`) to end `b` (leaving along `b_dir`, out of its own plug):
    (points, report). The energy (bending, gravity, the contacts' springs)
    is minimised by our own L-BFGS with the links' lengths held by an
    augmented Lagrangian: a moderate spring on each link plus its tension,
    the tension raised round by round by what the spring still carries,
    until the links hold their length without a stiff spring spoiling the
    minimiser's conditioning; then the links are projected exact.
    Everything the minimiser touches is an AbstractTensor expression."""
    AT, T = _tensors()
    q = quality()
    rounds = q["rounds"] if rounds is None else rounds
    max_iter = q["max_iter"] if max_iter is None else max_iter
    spec = CABLES[cable]
    r, w, ei = spec["radius"], spec["kg_per_m"], spec["ei"]
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    a_dir = np.asarray(a_dir, np.float64) / np.linalg.norm(a_dir)
    b_dir = np.asarray(b_dir, np.float64) / np.linalg.norm(b_dir)
    count = _link_count(length, link_m) + 1
    rest = length / (count - 1)
    x0 = _seed(a, a_dir, b, b_dir, length, floor_y, boxes, count) if seed is None else _resample(seed, count)
    x0[0], x0[1], x0[-1], x0[-2] = a, a + a_dir * rest, b, b + b_dir * rest
    free = np.ones((count, 1))
    free[[0, 1, -1, -2]] = 0.0
    idx = np.arange(count)
    kb = ei / rest ** 3
    k = {"kb": kb, "kbj": T(kb * relief_stiffness(count, rest, gain=RELIEF_GAIN if relief else 1.0)[:, None]), "mg": w * rest * GRAVITY, "rest": rest, "r": r, "floor": floor_y,
         "free": T(free),

         "lo": T(np.array([q[0] for q in boxes], np.float64)[None] - r) if boxes else None,
         "hi": T(np.array([q[1] for q in boxes], np.float64)[None] + r) if boxes else None,
         "face_sign": T(np.array([1, 1, 1, -1, -1, -1], np.float64))}
    x = T(x0)
    yield x
    k["ks"] = k["kc"] = LINK_SPRING_PER_BEND * kb
    k["lam"] = T(np.zeros((count - 1, 1)))
    iters, gmax, tol = 0, float("inf"), q["gtol"] * k["mg"]
    far = int(math.ceil(2.5 * r / rest)) + 1
    for i in range(rounds):
        k["pairs"] = _candidate_pairs(T, x.numpy(), r, far, 6.0 * r + 2.0 * rest)
        x, n, gmax = yield from _lbfgs_steps(AT, lambda y: _energy(AT, y, k), x, max_iter=max_iter, gtol=tol,
                                             move_tol=q["move_tol"], energy_tol=w * length * GRAVITY * q["move_tol"])
        iters += n
        d = x[1:] - x[:-1]
        stretch = ((d * d).sum(dim=1) + 1e-30).sqrt().unsqueeze(1) - rest
        k["lam"] = k["lam"] + stretch * k["ks"]
        stretch_now = float(stretch.abs().max().item())
        if stretch_now < STRETCH_TOL_M:
            break
    x = yield from _exact_link_steps(T, x, rest, free[:, 0] > 0)
    pts = np.asarray(x.numpy(), np.float64)
    stretch = float(np.abs(np.linalg.norm(np.diff(pts, axis=0), axis=1) - rest).max())
    curv = np.linalg.norm(pts[:-2] - 2 * pts[1:-1] + pts[2:], axis=1) / rest ** 2
    report = {"iterations": iters, "residual_gradient_n": gmax,
              "converged": stretch_now < STRETCH_TOL_M, "rounds": i + 1,
              "links": count - 1, "link_m": rest, "max_stretch_m": stretch,
              "min_bend_radius_m": float(1.0 / max(curv.max(), 1e-9)),
              "bend_energy_j": float(0.5 * ei * (curv ** 2).sum() * rest),
              "floor_penetration_m": float(max(0.0, (floor_y + r - pts[:, 1]).max())) if floor_y is not None else 0.0,
              "lowest_m": float(pts[:, 1].min())}
    return pts, report


def _exact_links(T, x, rest, free, sweeps=400, active=None):
    return _finish(_exact_link_steps(T, x, rest, free, sweeps, active))


def cable_projection(delta, rest, enabled, mobility, axes):
    squared = delta * delta
    length = (squared.matmul(axes) + 1e-30).sqrt()
    return (length - rest) / length * delta * enabled / mobility


def _exact_link_steps(T, x, rest, free, sweeps=400, active=None):
    """The links held to exactly `rest`: the even links then the odd ones,
    each set independent so each half-sweep is one tensor step (the springs
    have already brought them within micrometres). The fixed points stay."""
    return (yield from _link_projection_steps(T, x, rest, free, sweeps, active, False))


def _link_projection_steps(T, x, rest, free, sweeps, active, projection_board):
    w = T(free.astype(np.float64)[:, None])
    count = len(free) - 1
    even = T(((np.arange(count) % 2) == 0).astype(np.float64)[:, None])
    odd = even * -1.0 + 1.0
    if active is not None:
        even, odd = even * active, odd * active
    axes = T(np.ones((3, 1)))
    wa, wb = w[:-1], w[1:]
    mobility = (wa + wb).clamp(min=1e-12)
    for _ in range(sweeps):
        for on in (even, odd):
            d = x[1:] - x[:-1]
            if projection_board:
                delta, mask = d.numpy(), on.numpy()
                correction = np.asarray((yield delta, rest.numpy(), mask, mobility.numpy()),
                                        dtype=np.float64)
                if correction.shape != delta.shape or not np.isfinite(correction).all():
                    raise ValueError("Cable projection returned an invalid correction")
                if np.any(correction[mask[:, 0] == 0]):
                    raise ValueError("Cable projection moved a disabled link")
                fix = T(correction)
            else:
                fix = cable_projection(d, rest, on, mobility, axes)
            z = x[:1] * 0.0
            x = x + _cat0([fix * wa, z]) - _cat0([z, fix * wb])
        if not projection_board:
            yield x
    return x


def _batch_candidates(T, I, points, owner, radii, stiffness, far, reach, boxes):
    """Spatial broad phase for the same contact law, including other rods."""
    from scipy.spatial import cKDTree

    broad = cKDTree(points).query_pairs(reach, output_type="ndarray")
    a, b = broad.T
    cross = owner[a] != owner[b]
    a, b = a[cross | (b - a > far[a])], b[cross | (b - a > far[a])]
    contact = (I(a), I(b), T((radii[a] + radii[b])[:, None]),
               T(np.minimum(stiffness[a], stiffness[b])[:, None])) if len(a) else None
    if not len(boxes):
        return contact, None

    lo, hi = boxes[:, 0], boxes[:, 1]
    lo, hi = lo[None] - radii[:, None, None], hi[None] + radii[:, None, None]
    near = np.all((points[:, None] > lo - reach) & (points[:, None] < hi + reach), axis=2)
    point, box = np.nonzero(near)
    static = (I(point), T(lo[point, box]), T(hi[point, box]), T(stiffness[point, None])) if len(point) else None
    return contact, static


def relax_together(routes, *, floor_y=0.0, boxes=(), rounds=None, max_iter=None):
    """Finish the coupled solve synchronously for the existing offline baker."""
    return _finish(relax_together_steps(routes, floor_y=floor_y, boxes=boxes,
                                       rounds=rounds, max_iter=max_iter))


def relax_together_steps(routes, *, floor_y=0.0, boxes=(), rounds=None, max_iter=None,
                         projection_board=False, retire=None):
    """Relax flexible routes in one contact solve.

    Each route provides points, a CABLES stock name (or a stock record with
    radius, kg_per_m and ei), and optionally its jacket radius and paid-out
    length. Endpoints and their authored tangent links
    are clamped. Output centre-lines follow input order at the selected
    cable_bake quality. A None yield hands the scheduler back control
    between minimizer evaluations. With projection_board, a non-None yield
    is the whole half-sweep which must be answered by the board.
    """
    AT, T = _tensors()
    from src.common.tensors.numpy_backend import NumPyTensorOperations

    def I(values):
        return AT.get_tensor(np.asarray(values, dtype=np.int64), cls=NumPyTensorOperations)

    if not routes:
        return [], {"cables": 0}
    q = quality()
    rounds = q["rounds"] if rounds is None else rounds
    max_iter = q["max_iter"] if max_iter is None else max_iter
    source = [np.asarray(r["points"], dtype=float) for r in routes]
    lengths = np.array([r.get("length", np.linalg.norm(np.diff(p, axis=0), axis=1).sum())
                        for p, r in zip(source, routes)])
    specs = [r["stock"] if "stock" in r else CABLES[r["cable"]] for r in routes]
    radius = np.array([r.get("radius", spec["radius"]) for r, spec in zip(routes, specs)])
    weight = np.array([s["kg_per_m"] for s in specs])
    ei = np.array([s["ei"] for s in specs])
    obstacle = np.asarray(boxes, dtype=float).reshape(-1, 2, 3)
    if not all(len(p) >= 2 and np.isfinite(p).all() for p in source) or np.any(lengths <= 0):
        raise ValueError("Cable paths must have finite endpoints and positive lengths")
    clamp_a = np.array([(p[1]-p[0])/np.linalg.norm(p[1]-p[0]) for p in source])
    clamp_b = np.array([(p[-2]-p[-1])/np.linalg.norm(p[-2]-p[-1]) for p in source])
    for i, route in enumerate(routes):
        if "directions" in route:
            a, b = (np.asarray(d, np.float64) for d in route["directions"])
            for axis, clamps in ((a, clamp_a), (b, clamp_b)):
                norm = np.linalg.norm(axis)
                if axis.shape != (3,) or not np.isfinite(norm) or not norm:
                    raise ValueError("Cable plug directions must be finite nonzero XYZ vectors")
                clamps[i] = axis / norm
    if not np.isfinite(clamp_a).all() or not np.isfinite(clamp_b).all():
        raise ValueError("Cable strain relief directions must be nonzero")
    seeds, total_iterations, report = source, 0, None
    levels = COARSE_LEVELS + (1 if q["link_m"] < LINK_M else 0)
    for level in range(levels,-1,-1):
        step = q["link_m"] * 2**level
        counts = np.maximum(np.rint(lengths / step).astype(int) + 1, 8)
        actual = lengths / (counts - 1)
        ends = np.cumsum(counts)
        starts = np.r_[0,ends[:-1]]
        owner = np.repeat(np.arange(len(routes)), counts)
        p = np.concatenate([_resample(seed,count) for seed,count in zip(seeds,counts)])
        p[starts], p[ends-1] = [s[0] for s in source], [s[-1] for s in source]
        p[starts+1] = p[starts]+clamp_a*actual[:,None]
        p[ends-2] = p[ends-1]+clamp_b*actual[:,None]
        free = np.ones(len(owner),dtype=bool)
        free[np.r_[starts,starts+1,ends-1,ends-2]] = False
        active_edge = owner[:-1] == owner[1:]
        active_bend = owner[:-2] == owner[2:]
        reach = float(max(6*radius)+2*max(actual))
        link_rest = actual[owner[:-1],None]
        r = radius[owner]
        kb = ei / actual**3
        kc = LINK_SPRING_PER_BEND * kb[owner]
        mass = (weight*actual*GRAVITY)[owner,None]
        blend = np.minimum(np.arange(len(owner))-starts[owner], ends[owner]-1-np.arange(len(owner)))
        kbj = kb[owner[1:-1]] * (1+(RELIEF_GAIN-1)*np.clip(1-blend[1:-1]*actual[owner[1:-1]]/RELIEF_M,0,1)**2)
        far = np.ceil(2.5*r/actual[owner]).astype(int)+1
        k = {"kbj": T((kbj*active_bend)[:,None]), "mg": T(mass),
             "ks": T((kc[:-1]*active_edge)[:,None]), "kc": T(kc[:,None]), "rest": T(link_rest),
             "r": T(r[:,None]), "floor": floor_y, "free": T(free[:,None]), "lo": None,
             "face_sign": T([1,1,1,-1,-1,-1]), "lam": T(np.zeros_like(link_rest))}
        x = T(p)
        # Diagonal scaling keeps a stiff mains cord and a thin wire in the
        # same line search without changing either rod's physical energy.
        scale = T((1 / np.sqrt(kc))[:,None])
        origin = x
        position = (x - origin) / scale

        def conditioned(v):
            energy, gradient = _energy(AT, origin + v*scale, k)
            return energy, gradient*scale

        converged = False
        for _ in range(rounds):
            k["contacts"], k["box_contacts"] = _batch_candidates(T,I,x.numpy(),owner,r,kc,far,reach,obstacle)
            search = _lbfgs_steps(AT,conditioned,position,max_iter=max_iter,
                                  gtol=float(q["gtol"]*np.min(mass[:,0]/np.sqrt(kc))),
                                  move_tol=float(q["move_tol"]*np.sqrt(kc.min())),
                                  energy_tol=float(min(weight*lengths)*GRAVITY*q["move_tol"]))
            while True:
                try:
                    next(search)
                except StopIteration as done:
                    position, n, _ = done.value
                    break
                yield None
            x = origin + position*scale
            total_iterations += n
            d = x[1:]-x[:-1]
            stretch = (((d*d).sum(dim=1)+1e-30).sqrt().unsqueeze(1)-k["rest"])*T(active_edge[:,None])
            k["lam"] = k["lam"]+stretch*k["ks"]
            if float(stretch.abs().max().item()) < STRETCH_TOL_M:
                converged = True
                break
        active = T(active_edge[:,None])
        if retire is not None and level == 0:
            if not projection_board:
                raise ValueError("Cable retirement requires a projection board")
            pre_projection_error = np.zeros(len(routes))
            np.maximum.at(pre_projection_error, owner[:-1][active_edge],
                          np.abs(stretch.numpy()[:, 0][active_edge]))
            x = yield from _retiring_projection(
                T, x, free, starts, ends, owner, actual, radius, far, floor_y, obstacle, retire,
                eligible=pre_projection_error < STRETCH_TOL_M)
        elif projection_board:
            x = yield from _link_projection_steps(T, x, k["rest"], free, 400, active, True)
        else:
            projection = _exact_link_steps(T, x, k["rest"], free, active=active)
            while True:
                try:
                    next(projection)
                except StopIteration as done:
                    x = done.value
                    break
                yield None
        pts = x.numpy()
        seeds = [pts[a:b].copy() for a,b in zip(starts,ends)]
        from scipy.spatial import cKDTree

        pairs = cKDTree(pts).query_pairs(2*r.max(), output_type="ndarray")
        pair_a,pair_b = pairs.T
        different = owner[pair_a] != owner[pair_b]
        pair_a,pair_b = pair_a[different],pair_b[different]
        overlap = r[pair_a]+r[pair_b]-np.linalg.norm(pts[pair_a]-pts[pair_b],axis=1)
        report = {"cables":len(routes),"links":int(active_edge.sum()),"converged":converged,
                  "iterations":total_iterations,"finest_nominal_link_m":step,"levels":levels+1,
                  "max_inter_cable_penetration_m":float(max(0,overlap.max(initial=0))),
                  "max_floor_penetration_m":float(np.maximum(0,floor_y+r[free]-pts[free,1]).max(initial=0))
                  if floor_y is not None else 0.0,
                  "max_stretch_m":float(np.max(np.abs((np.linalg.norm(np.diff(pts,axis=0),axis=1)-
                                                       link_rest[:,0])[active_edge])))}
    return seeds, report


def _retiring_projection(T, x, free, starts, ends, owner, rest, radii, far, floor_y, boxes, retire,
                         eligible=None):
    """Compact the final projection once a rod stays within its tolerances.

    Keep the retired centreline for contact checks and publication. It never
    takes another slot on the board. Retirement happens only after both
    parities have run, so no ticket can address a changed layout.
    """
    from scipy.spatial import cKDTree

    points = x.numpy().copy()
    cable_count = len(starts)
    active = np.ones(cable_count, dtype=bool)
    tolerance = quality()["move_tol"]
    for _ in range(400):
        indices = np.flatnonzero(active[owner])
        if not len(indices):
            break
        batch = points[indices]
        rods = owner[indices]
        links = rods[:-1] == rods[1:]
        after = yield from _link_projection_steps(
            T, T(batch), T(rest[rods[:-1], None]), free[indices], 1, T(links[:, None]), True)
        current = after.numpy()
        stretch = np.abs(np.linalg.norm(np.diff(current, axis=0), axis=1) - rest[rods[:-1]])
        error = np.zeros(cable_count)
        np.maximum.at(error, rods[:-1][links], stretch[links])
        moved = np.zeros(cable_count)
        np.maximum.at(moved, rods, np.linalg.norm(current - batch, axis=1))
        points[indices] = current
        settled = active & (error <= STRETCH_TOL_M) & (moved <= tolerance)
        if eligible is not None:
            settled &= eligible
        if not settled.any():
            continue
        if floor_y is not None:
            penetrating = free & (points[:, 1] < floor_y + radii[owner] - tolerance)
            settled[owner[penetrating]] = False
        if len(boxes):
            radius = radii[owner, None, None] - tolerance
            inside = np.all((points[:, None] > boxes[None, :, 0] - radius)
                            & (points[:, None] < boxes[None, :, 1] + radius), axis=2)
            settled[owner[np.any(inside, axis=1) & free]] = False
        pairs = cKDTree(points).query_pairs(2 * radii.max(), output_type="ndarray")
        a, b = pairs.T
        candidates = (owner[a] != owner[b]) | (b - a > far[a])
        a, b = a[candidates], b[candidates]
        penetrating = (np.linalg.norm(points[a] - points[b], axis=1)
                       < radii[owner[a]] + radii[owner[b]] - tolerance)
        settled[owner[a[penetrating]]] = False
        settled[owner[b[penetrating]]] = False
        for rod in np.flatnonzero(settled):
            retire(int(rod), points[starts[rod]:ends[rod]].copy())
        active[settled] = False
    return T(points)


def _cat0(parts):
    AT, _ = _tensors()
    return AT.cat(parts, dim=0)


def _key(**inputs):
    blob = json.dumps({"v": BAKE_VERSION, **inputs}, sort_keys=True, default=lambda o: np.round(
        np.asarray(o, np.float64), 6).tolist())
    return hashlib.sha1(blob.encode()).hexdigest()[:20]


def _baked(key, solve, *, coupled=False):
    path = BAKE_DIR / f"{key}.npz"
    try:
        with np.load(path, allow_pickle=False) as archive:
            points = archive["points"]
            if coupled:
                points = np.split(points, archive["splits"])
            return points, json.loads(str(archive["report"]))
    except FileNotFoundError:
        pass

    points, report = solve()
    fields = {"points": points, "report": json.dumps(report)}
    if coupled:
        fields.update(points=np.concatenate(points), splits=np.cumsum([len(p) for p in points])[:-1])
    BAKE_DIR.mkdir(parents=True, exist_ok=True)
    fd, name = mkstemp(dir=BAKE_DIR, prefix=path.stem + ".", suffix=".tmp.npz")
    pending = Path(name)
    try:
        with os.fdopen(fd, "wb") as temporary:
            np.savez_compressed(temporary, **fields)
        try:
            os.replace(pending, path)
        except PermissionError:
            if not path.is_file():  # Windows can deny replacement while another process reads this bake.
                raise
    finally:
        pending.unlink(missing_ok=True)
    return points, report


def baked(a, a_dir, b, b_dir, length, *, cable="RG-58", floor_y=0.0, boxes=(), **kw):
    """`relax`, kept in BAKE_DIR by its inputs: the first call bakes, the
    rest read back. (points, report)."""
    key = _key(quality=quality(), a=a, a_dir=a_dir, b=b, b_dir=b_dir, length=length, cable=cable, floor_y=floor_y,
               boxes=[list(map(list, q)) for q in boxes], kw=kw)
    return _baked(key, lambda: relax(a, a_dir, b, b_dir, length, cable=cable, floor_y=floor_y, boxes=boxes, **kw))


def baked_together(routes, *, floor_y=0.0, boxes=(), rounds=None, max_iter=None):
    """Keep a coupled offline solve by its ordered routes and contact geometry."""
    if not routes:
        return [], {"cables": 0}
    entries = []
    for route in routes:
        stock = route["stock"] if "stock" in route else CABLES[route["cable"]]
        entry = {"points": np.asarray(route["points"], dtype=float).tolist(),
                 "stock": {name: value.item() if isinstance(value, np.generic) else value
                           for name, value in stock.items()}}
        if "cable" in route:
            entry["cable"] = route["cable"]
        if "directions" in route:
            entry["directions"] = np.asarray(route["directions"], dtype=float).tolist()
        entry.update({name: float(route[name]) for name in ("radius", "length") if name in route})
        entries.append(entry)
    # List geometry reaches the bake key at full precision. Even a sub-micrometre move changes a clamp.
    key = _key(kind="coupled", quality=quality(), routes=entries, floor_y=None if floor_y is None else float(floor_y),
               boxes=np.asarray(boxes, dtype=float).reshape(-1, 2, 3).tolist(), rounds=rounds, max_iter=max_iter)
    return _baked(key, lambda: relax_together(routes, floor_y=floor_y, boxes=boxes, rounds=rounds,
                                             max_iter=max_iter), coupled=True)


# ---------------------------------------------------------------------
#  DRAWING IT
# ---------------------------------------------------------------------
def smooth(points, spacing):
    """The centreline through `points` (a centripetal Catmull-Rom spline)
    resampled every `spacing` along its length."""
    p = np.asarray(points, np.float64)
    ext = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        t0 = 0.0
        t1 = t0 + max(np.linalg.norm(p1 - p0), 1e-9) ** 0.5
        t2 = t1 + max(np.linalg.norm(p2 - p1), 1e-9) ** 0.5
        t3 = t2 + max(np.linalg.norm(p3 - p2), 1e-9) ** 0.5
        n = max(int(np.linalg.norm(p2 - p1) / spacing), 1)
        for t in np.linspace(t1, t2, n, endpoint=False):
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    out.append(p[-1])
    return np.asarray(out)


def frames(points):
    """Rotation-minimising frames along a polyline (the double reflection
    method): (tangents, normals) per point."""
    p = np.asarray(points, np.float64)
    t = np.gradient(p, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-15)
    helper = np.array((0.0, 1.0, 0.0)) if abs(t[0, 1]) < 0.9 else np.array((1.0, 0.0, 0.0))
    n = [np.cross(t[0], helper)]
    n[0] /= np.linalg.norm(n[0])
    for i in range(len(p) - 1):
        v1 = p[i + 1] - p[i]
        c1 = float(v1 @ v1)
        if c1 < 1e-24:
            n.append(n[-1])
            continue
        rl = n[-1] - (2.0 / c1) * float(v1 @ n[-1]) * v1
        tl = t[i] - (2.0 / c1) * float(v1 @ t[i]) * v1
        v2 = t[i + 1] - tl
        c2 = float(v2 @ v2)
        ni = rl - (2.0 / c2) * float(v2 @ rl) * v2 if c2 > 1e-24 else rl
        n.append(ni / np.linalg.norm(ni))
    return t, np.asarray(n)


def cable_mesh(points, radius, sides=REFERENCE_SIDES, *, section_normal=None, section_ratio=1.0):
    """The jacket swept round `points`: (vertices, normals) as a triangle
    soup, smooth-shaded, ends open (the boots cover them)."""
    p = np.asarray(points, np.float64)
    t, n = frames(p)
    if section_normal is not None:
        normal = np.asarray(section_normal, np.float64)
        n = normal - (t @ normal)[:, None] * t
        lengths = np.linalg.norm(n, axis=1)
        if np.any(lengths < 1e-9) or not np.isfinite(section_ratio) or section_ratio <= 0:
            raise ValueError("Cable section needs a positive ratio and a normal across the path")
        n /= lengths[:, None]
    b = np.cross(t, n)
    ang = np.arange(sides) * 2 * math.pi / sides
    thin_axis = np.cos(ang)[None, :, None] * n[:, None, :]
    wide_axis = np.sin(ang)[None, :, None] * b[:, None, :]
    radial = thin_axis * section_ratio + wide_axis
    normals = radial
    if section_ratio != 1.0:
        normals = thin_axis / section_ratio + wide_axis
        normals /= np.linalg.norm(normals, axis=2)[..., None]
    rad = np.asarray(radius, np.float64).reshape(-1)
    rad = rad[:, None, None] if rad.size == len(p) else float(rad[0])
    ring = p[:, None, :] + rad * radial
    i = np.arange(len(p) - 1)[:, None]
    j = np.arange(sides)[None, :]
    j1 = (j + 1) % sides
    quads = [(i, j), (i + 1, j), (i + 1, j1), (i, j1)]
    v = np.stack([ring[a, c] for a, c in quads], axis=2)      # (segments, sides, 4, 3)
    nn = np.stack([normals[a, c] for a, c in quads], axis=2)
    # wound counter-clockwise seen from outside
    tri_v = np.concatenate([v[:, :, [0, 2, 1]], v[:, :, [0, 3, 2]]], axis=2).reshape(-1, 3)
    tri_n = np.concatenate([nn[:, :, [0, 2, 1]], nn[:, :, [0, 3, 2]]], axis=2).reshape(-1, 3)
    return tri_v, tri_n


def hollow_sweep_mesh(points, outside, inside, sides):
    """The closed pipe wall following a centreline, with an open bore at both ends."""
    p = np.asarray(points, float)
    outer, outer_normal = cable_mesh(p,outside,sides)
    inner, inner_normal = cable_mesh(p,inside,sides)

    def reverse(soup):
        return soup.reshape(-1,3,3)[:,::-1].reshape(-1,3)

    tangent, normal = frames(p)
    angles = np.arange(sides)*2*math.pi/sides
    vertices, normals = [outer,reverse(inner)],[outer_normal,-reverse(inner_normal)]
    for i,sign in ((0,-1),(-1,1)):
        radial = (np.cos(angles)[:,None]*normal[i]
                  + np.sin(angles)[:,None]*np.cross(tangent[i],normal[i]))
        a,b = p[i]+outside*radial,p[i]+inside*radial
        triangles = np.stack((a,np.roll(a,-1,axis=0),np.roll(b,-1,axis=0),
                              a,np.roll(b,-1,axis=0),b),axis=1).reshape(-1,3)
        vertices.append(triangles if sign>0 else reverse(triangles))
        normals.append(np.broadcast_to(sign*tangent[i],triangles.shape))
    return np.concatenate(vertices),np.concatenate(normals)


def reference(points, radius):
    """The reference drawing's centreline (every REFERENCE_RING_M)."""
    return smooth(points, REFERENCE_RING_M)


def _rdp(p, tol):
    keep = np.zeros(len(p), bool)
    keep[[0, -1]] = True
    stack = [(0, len(p) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = p[i], p[j]
        ab = b - a
        L = float(ab @ ab)
        seg = p[i + 1:j]
        if L < 1e-24:
            d = np.linalg.norm(seg - a, axis=1)
        else:
            s = np.clip((seg - a) @ ab / L, 0.0, 1.0)
            d = np.linalg.norm(seg - (a + s[:, None] * ab), axis=1)
        k = int(np.argmax(d))
        if d[k] > tol:
            keep[i + 1 + k] = True
            stack += [(i, i + 1 + k), (i + 1 + k, j)]
    return p[keep]


def reduce(points, radius, tolerance_m):
    """The reference cut to `tolerance_m`: (centreline, sides, error_m):
    the centreline's points kept where it strays further than the
    tolerance, sides the fewest (at least 4) whose sagitta r(1 - cos(pi/n))
    is within it; error_m bounds the surface's deviation (their sum)."""
    ref = reference(points, radius)
    line = _rdp(ref, tolerance_m)
    sides = 4
    while radius * (1 - math.cos(math.pi / sides)) > tolerance_m and sides < REFERENCE_SIDES:
        sides += 2
    # the reduced centreline's distance from the reference, measured
    seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    ref_s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(ref, axis=0), axis=1))])
    on = np.stack([np.interp(ref_s * s[-1] / ref_s[-1], s, line[:, k]) for k in range(3)], axis=1)
    err = float(np.linalg.norm(on - ref, axis=1).max()) + radius * (1 - math.cos(math.pi / sides))
    return line, sides, err


def lod_ladder(points, radius, tolerances=(0.0, 0.0002, 0.001, 0.004)):
    """The reference and its reductions: [{tolerance_m, triangles, sides,
    rings, error_m}] (tolerance 0: the reference itself)."""
    out = []
    for tol in tolerances:
        if tol <= 0:
            line, sides, err = reference(points, radius), REFERENCE_SIDES, 0.0
        else:
            line, sides, err = reduce(points, radius, tol)
        out.append({"tolerance_m": tol, "rings": len(line), "sides": sides,
                    "triangles": 2 * sides * (len(line) - 1), "error_m": err, "points": line})
    return out


# ---------------------------------------------------------------------
#  THE PLUG
# ---------------------------------------------------------------------
#: a crimp BNC plug (Amphenol 31-320 class) along its axis from the
#: socket's face: coupling sleeve (knurled), body, crimp ferrule, boot
PLUG_SLEEVE = (0.0, 0.0105, 0.00715)       # z0, z1, radius
PLUG_BODY = (0.0105, 0.0195, 0.0052)
PLUG_FERRULE = (0.0195, 0.0240, 0.0040)
BOOT = (0.0240, 0.0420, 0.0047)            # z0, z1, radius at its root (it tapers to the cable)
BOOT_RIBS = 5
BAND_LENGTH = 0.005                        # a colour band over the boot's root


def bnc_plug_parts(identity, at, out, cable_radius, *, connected_to, band=None):
    """The plug in the socket at `at` (its face), its axis `out` of the
    panel: [plug body (the node that names the plug), sleeve, ferrule,
    boot] as MachineParts, lathes about `out`."""
    from machines import MachinePart
    at, out = np.asarray(at, np.float64), np.asarray(out, np.float64)
    out = out / np.linalg.norm(out)
    u = np.cross(out, (0.0, 1.0, 0.0) if abs(out[1]) < 0.9 else (1.0, 0.0, 0.0))
    u /= np.linalg.norm(u)

    def lathe(name, profile, material, **kw):
        z0, z1 = profile[0][0], max(q[0] for q in profile)
        rmax = max(q[1] for q in profile)
        return MachinePart(name, "structural-member", tuple(at.tolist()), (rmax, rmax, rmax),
                           mass_kg=0.003, material=material, part_role=kw.pop("role", "bnc-plug-dress"),
                           attributes={"shape": "lathe", "lathe_axis": out.tolist(), "lathe_u": u.tolist(),
                                       "lathe_segments": kw.pop("segments", 40), "lathe_profile_m": profile,
                                       **kw})
    z0, z1, rs = PLUG_SLEEVE
    sleeve = lathe(f"{identity}.sleeve", [[z0, 0.0026], [z0, rs - 0.0004], [z0 + 0.0004, rs], [z1 - 0.0004, rs],
                                          [z1, rs - 0.0005], [z1, 0.0026]], "nickel-plate",
                   segments=72, lathe_lobes=[rs - 0.00035, 0.96])
    b0, b1, rb = PLUG_BODY
    f0, f1, rf = PLUG_FERRULE
    body = lathe(f"{identity}", [[b0, 0.0], [b0, rb], [b1 - 0.0005, rb], [b1, rb - 0.0004],
                                 [b1, rf], [f0, rf], [f1 - 0.0003, rf], [f1, rf - 0.0003], [f1, 0.0]],
                 "nickel-plate", role="bnc-plug", connector="BNC", connector_gender="male",
                 connected_to=connected_to)
    o0, o1, ro = BOOT
    prof = [[o0, 0.0], [o0, ro]]
    for k in range(BOOT_RIBS):
        za = o0 + (o1 - o0) * (k + 0.15) / BOOT_RIBS
        zb = o0 + (o1 - o0) * (k + 0.85) / BOOT_RIBS
        rr = ro + (cable_radius + RELIEF_ROOT_OVER - ro) * (k + 0.5) / BOOT_RIBS
        prof += [[za, rr], [za + 0.0004, rr + 0.0004], [zb - 0.0004, rr + 0.0004], [zb, rr]]
    prof += [[o1, cable_radius + RELIEF_ROOT_OVER], [o1, 0.0]]
    boot = lathe(f"{identity}.boot", prof, "pvc-insulation")
    parts = [body, sleeve, boot]
    if band is not None:
        # the colour band: a PVC sleeve over the boot's root, rounded at its
        # edges, standing just proud of the boot's first rib
        rb_ = ro + 0.0009
        z0b, z1b = o0 + 0.0002, o0 + 0.0002 + BAND_LENGTH
        parts.append(lathe(f"{identity}.band", [[z0b, ro - 0.0002], [z0b, rb_ - 0.0003], [z0b + 0.0003, rb_],
                                                [z1b - 0.0003, rb_], [z1b, rb_ - 0.0003], [z1b, ro - 0.0002]],
                           f"cable-band-{band}", role="cable-band"))
    return parts


#: a right-angle BNC plug (a stock part): the coupling sleeve on the socket,
#: the body turning through 90 degrees in a short square-shouldered housing,
#: the cable leaving its arm through a short boot
ELBOW_TURN = 0.0165       # from the socket's face to the arm's axis
ELBOW_ARM = 0.0150        # from the plug's axis to the arm's end
ELBOW_BOOT = 0.0120
ELBOW_BODY_RADIUS = 0.0058


def elbow_exit(out, toward):
    """The direction a right-angle plug's arm leaves in: across the socket's
    axis `out`, as near `toward` (where the cable goes) as it can be."""
    out = np.asarray(out, np.float64) / np.linalg.norm(out)
    t = np.asarray(toward, np.float64)
    e = t - out * float(np.dot(t, out))
    if np.linalg.norm(e) < 1e-9:
        e = np.array([0.0, -1.0, 0.0]) - out * (-out[1])
    return e / np.linalg.norm(e)


def elbow_tail(at, out, exit):
    """Where a right-angle plug's boot lets the cable go."""
    return (np.asarray(at, np.float64) + np.asarray(out, np.float64) * ELBOW_TURN
            + np.asarray(exit, np.float64) * (ELBOW_ARM + ELBOW_BOOT))


def bnc_elbow_parts(identity, at, out, exit, cable_radius, *, connected_to, band=None):
    """A right-angle BNC plug in the socket at `at` (its face), its axis
    `out` of the panel, its arm leaving along `exit`: [body (the node that
    names the plug), sleeve, housing, arm, boot (, band)] as MachineParts."""
    from machines import MachinePart
    at, out, exit = (np.asarray(q, np.float64) for q in (at, out, exit))
    out, exit = out / np.linalg.norm(out), exit / np.linalg.norm(exit)
    u = np.cross(out, exit)
    u /= np.linalg.norm(u)

    def lathe(name, axis, origin, profile, material, **kw):
        rmax = max(q[1] for q in profile)
        uu = np.cross(axis, u if abs(float(np.dot(axis, u))) < 0.9 else exit)
        return MachinePart(name, "structural-member", tuple(origin.tolist()), (rmax, rmax, rmax),
                           mass_kg=0.003, material=material, part_role=kw.pop("role", "bnc-plug-dress"),
                           attributes={"shape": "lathe", "lathe_axis": axis.tolist(),
                                       "lathe_u": (uu / np.linalg.norm(uu)).tolist(),
                                       "lathe_segments": kw.pop("segments", 40), "lathe_profile_m": profile,
                                       **kw})
    z0, z1, rs = PLUG_SLEEVE
    sleeve = lathe(f"{identity}.sleeve", out, at,
                   [[z0, 0.0026], [z0, rs - 0.0004], [z0 + 0.0004, rs], [z1 - 0.0004, rs],
                    [z1, rs - 0.0005], [z1, 0.0026]], "nickel-plate", segments=72, lathe_lobes=[rs - 0.00035, 0.96])
    rb = ELBOW_BODY_RADIUS
    # the body: up the plug's axis to the turn, its end rounded over
    body = lathe(f"{identity}", out, at,
                 [[z1, 0.0], [z1, rb], [ELBOW_TURN + rb - 0.0015, rb], [ELBOW_TURN + rb - 0.0005, rb - 0.001],
                  [ELBOW_TURN + rb, rb - 0.0025], [ELBOW_TURN + rb, 0.0]],
                 "nickel-plate", role="bnc-plug", connector="BNC", connector_gender="male",
                 connector_form="right-angle", connected_to=connected_to)
    turn = at + out * ELBOW_TURN
    arm = lathe(f"{identity}.arm", exit, turn,
                [[0.0, 0.0], [0.0, rb - 0.0004], [ELBOW_ARM - 0.0004, rb - 0.0004], [ELBOW_ARM, rb - 0.0008],
                 [ELBOW_ARM, PLUG_FERRULE[2]], [ELBOW_ARM, 0.0]], "nickel-plate")
    o0, o1 = ELBOW_ARM, ELBOW_ARM + ELBOW_BOOT
    ro = PLUG_FERRULE[2] + 0.0006
    prof = [[o0, 0.0], [o0, ro]]
    ribs = 3
    for k in range(ribs):
        za = o0 + (o1 - o0) * (k + 0.15) / ribs
        zb = o0 + (o1 - o0) * (k + 0.85) / ribs
        rr = ro + (cable_radius + RELIEF_ROOT_OVER - ro) * (k + 0.5) / ribs
        prof += [[za, rr], [za + 0.0004, rr + 0.0004], [zb - 0.0004, rr + 0.0004], [zb, rr]]
    prof += [[o1, cable_radius + RELIEF_ROOT_OVER], [o1, 0.0]]
    boot = lathe(f"{identity}.boot", exit, turn, prof, "pvc-insulation")
    parts = [body, sleeve, arm, boot]
    if band is not None:
        rb_ = ro + 0.0009
        z0b, z1b = o0 + 0.0002, o0 + 0.0002 + min(BAND_LENGTH, 0.4 * ELBOW_BOOT)
        parts.append(lathe(f"{identity}.band", exit, turn,
                           [[z0b, ro - 0.0002], [z0b, rb_ - 0.0003], [z0b + 0.0003, rb_],
                            [z1b - 0.0003, rb_], [z1b, rb_ - 0.0003], [z1b, ro - 0.0002]],
                           f"cable-band-{band}", role="cable-band"))
    return parts


def relief_line(points, cable_radius, from_end="a", spacing=0.0008):
    """The strain relief over the rested cable at one end: (centreline, radii)
    RELIEF_M along it from the boot, ribbed and tapering from the boot's
    RELIEF_ROOT_OVER over the jacket to RELIEF_TIP_OVER."""
    p = np.asarray(points, np.float64)
    p = p if from_end == "a" else p[::-1]
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    reach = min(RELIEF_M, 0.45 * s[-1])
    ts = np.linspace(0.0, reach, max(int(reach / spacing), 8) + 1)
    line = np.stack([np.interp(ts, s, p[:, i]) for i in range(3)], axis=1)
    f = ts / reach
    over = RELIEF_ROOT_OVER + (RELIEF_TIP_OVER - RELIEF_ROOT_OVER) * f
    rib = 0.00035 * (1.0 - f) * np.clip(np.sin(np.pi * RELIEF_RIBS * f), 0.0, None) ** 0.5
    return line, cable_radius + over + rib
