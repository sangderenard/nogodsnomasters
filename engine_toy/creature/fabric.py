"""Which parts of a character are cloth, and that cloth relaxed onto the posed body.

A primitive is fabric when it names a profile (fabric_profiles.json); its `hold` says how firmly each vertex is
held to the body: 1 at a waistband or a shoulder seam, 0 where it hangs. Both go out with the file, so any
package, or the same creature loaded again, can tell cloth from skin.

The physics is Turing's spring row, `spring_network_step`, the law under the House's curtains and Nodus's
spring.network.batched: four neighbours a node, pins, drag, gravity. Here, as in the row's host, the gather and
the contact are done around it: neighbours are any mesh's own quads, rest offsets keep their lengths and turn
with the cloth as far as its stiffness lets them, a weave at its full stretch gives no more, and contact is with
the posed body and the layers beneath.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import law
from .gltf_io import skinned, smooth_normals

PROFILES = json.loads(Path(__file__).with_name("fabric_profiles.json").read_text(encoding="utf-8"))["profiles"]
#: the row's fixed capacity; places past the garment's last node are unoccupied, as in Nodus's row
NODES = 8192
STEP_S = 1e-3
#: the most spring stiffness over node mass (1/s2) that STEP_S can carry: four springs a node need STEP_S < 2/sqrt(8k)
STIFFEST = 4.0e5
#: a cloth this long (cm) in the cantilever test keeps half its cut shape against its own weight
HALF_HELD_CM = 4.5
GRAVITY = 9.81


@dataclass(frozen=True)
class Profile:
    name: str
    weight_g_m2: float
    stretch: float
    bending_length_cm: float
    friction: float
    thickness_mm: float
    drag_per_s: float

    def stiffness(self, hang, pitch):
        """The row's stiffness on nodes `pitch` apart, for which cloth hanging `hang` metres stretches as profiled."""
        return min(GRAVITY*hang/(pitch*pitch*self.stretch), STIFFEST)

    @property
    def shape(self):
        """How much of its cut shape it keeps: bending rigidity over weight goes as the bending length cubed."""
        c = self.bending_length_cm**3
        return c/(c+HALF_HELD_CM**3)


def profile(name):
    if name not in PROFILES:
        raise KeyError(f"{name!r} is not a fabric profile; they are {', '.join(PROFILES)}")
    return Profile(name, **PROFILES[name])


def weld(positions):
    """One node for every place, however many vertices texture seams put there."""
    _, first, node = np.unique(np.round(positions, 5), axis=0, return_index=True, return_inverse=True)
    return first, node.reshape(-1)


def neighbours(points, faces):
    """Four neighbours a node, and which are real: each triangle's longest edge is a quad's diagonal and is left out."""
    count = len(points)
    table, used = np.zeros((count, 4), int), np.zeros((count, 4), bool)
    ends = np.stack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]], 1)
    length = np.linalg.norm(points[ends[..., 0]]-points[ends[..., 1]], axis=2)
    keep = np.ones(length.shape, bool)
    keep[np.arange(len(faces)), length.argmax(1)] = False
    edges = np.sort(ends[keep], 1)
    edges = np.unique(edges[edges[:, 0] != edges[:, 1]], axis=0)
    edges = edges[np.argsort(np.linalg.norm(points[edges[:, 0]]-points[edges[:, 1]], axis=1), kind="stable")]
    slots = [0]*count
    for a, b in edges.tolist():
        if slots[a] < 4 and slots[b] < 4:
            table[a, slots[a]], table[b, slots[b]] = b, a
            used[a, slots[a]] = used[b, slots[b]] = True
            slots[a] += 1
            slots[b] += 1
    return table, used


def pieces(count, faces):
    """Each node's connected piece of cloth."""
    label = np.arange(count)
    while True:
        low = label[faces].min(1)
        fresh = label.copy()
        for i in range(3):
            np.minimum.at(fresh, faces[:, i], low)
        fresh = fresh[fresh]
        if (fresh == label).all():
            return label
        label = fresh


def default_hold(positions, faces):
    """Where a garment that does not say is held: each piece by its highest eighth and its neckline, a sleeve by its
    shoulder end, and small pieces (straps, collars, cuffs) altogether."""
    first, node = weld(positions)
    at, hold = positions[first], np.zeros(len(first))
    label = pieces(len(first), node[faces])
    sides = np.sort(np.concatenate([node[faces][:, [0, 1]], node[faces][:, [1, 2]], node[faces][:, [2, 0]]]), 1)
    each, times = np.unique(sides[sides[:, 0] != sides[:, 1]], axis=0, return_counts=True)
    edge = np.zeros(len(first), bool)
    edge[each[times == 1]] = True
    for piece in np.unique(label):
        rows = np.flatnonzero(label == piece)
        p = at[rows]
        if len(rows) < 260:
            hold[rows] = 1
            continue
        wide, tall = np.ptp(p[:, 0]), np.ptp(p[:, 1])
        sleeve = abs(p[:, 0].mean()) > .16 and wide > .8*tall
        way = np.abs(p[:, 0]) if sleeve else -p[:, 1]
        share = (way-way.min())/max(np.ptp(way), 1e-9)
        hold[rows] = 1-np.clip((share-.10)/.08, 0, 1)
        # a neckline is a bound edge: it does not stretch with the cloth under it
        hold[rows[edge[rows] & (share < .5)]] = 1
    return hold[node]


@lru_cache(maxsize=1)
def _kernel():
    if law.turing() is None:
        raise ImportError("relaxing cloth needs the turing repository alongside, with its requirements")
    from src.compiler.native_law_kernels import law_kernel
    from src.compiler.spring_network_law import INPUT_NAMES, compile_spring_network_step
    return law_kernel(compile_spring_network_step(), "spring_network_step", NODES*3, "llvm"), INPUT_NAMES


class Cloth:
    """One garment's nodes on the spring row: settle it on a still pose, or step it along with a moving one."""

    def __init__(self, cut, faces, hold, fabric):
        """`cut`: the garment as it was made, in the rest pose. Its edge lengths there are the cloth's own."""
        self.profile = fabric if isinstance(fabric, Profile) else profile(fabric)
        self.first, self.node = weld(cut)
        self.faces = self.node[faces]
        self.count = len(self.first)
        if self.count > NODES:
            raise ValueError(f"a garment of {self.count} nodes; the row holds {NODES}")
        at = cut[self.first]
        self.table, self.used = neighbours(at, self.faces)
        self.length = np.linalg.norm(at[self.table]-at[:, None], axis=2)
        self.hold = np.asarray(hold, float)[self.first]
        self.kernel, names = _kernel()
        self.columns = {name: np.zeros((NODES, 3)) for name in names}
        c, p = self.columns, self.profile
        for name, value in (("stiffness", p.stiffness(np.ptp(at[:, 1]), np.median(self.length[self.used]))), ("inverse_mass", 1.), ("drag", p.drag_per_s), ("dt", STEP_S)):
            c[name].fill(value)
        c["occupied"][:self.count] = 1
        c["external_acceleration"][:, 1] = -GRAVITY
        for i in range(4):
            c[f"edge_{i}"][:self.count] = self.used[:, i, None]
        c["pinned"][:self.count] = (self.hold > .999)[:, None]
        self.near = None

    @property
    def positions(self):
        return self.columns["position"][:self.count]

    def lay(self, posed):
        """Start from the garment as the skeleton carries it."""
        self.positions[:] = np.asarray(posed)[self.first]
        self.columns["velocity"][:] = 0

    def step(self, posed, body, normals, steps=1):
        """Advance by steps of STEP_S over a body surface (points and outward normals), hung from `posed`."""
        c, n, p = self.columns, self.count, self.profile
        target = np.asarray(posed)[self.first]
        c["anchor"][:n] = target
        made = target[self.table]-target[:, None]              # edges as the skeleton turned them
        made *= (self.length/np.maximum(np.linalg.norm(made, axis=2), 1e-9))[..., None]
        clear = p.thickness_mm/1000+.0015
        free = c["pinned"][:n, 0] == 0
        most, share = self.length*(1+p.stretch), 1.+~free[self.table]       # an end that is held leaves it all to the other
        for k in range(steps):
            at = self.positions
            now = at[self.table]
            way = now-at[:, None]
            way = (1-p.shape)*way*(self.length/np.maximum(np.linalg.norm(way, axis=2), 1e-9))[..., None]+p.shape*made
            way *= (self.length/np.maximum(np.linalg.norm(way, axis=2), 1e-9))[..., None]
            for i in range(4):
                c[f"neighbor_{i}"][:n], c[f"rest_{i}"][:n] = now[:, i], way[:, i]
            out = self.kernel({name: value.reshape(-1) for name, value in c.items()})
            c["position"][:] = out["position_next"].reshape(NODES, 3)
            c["velocity"][:] = out["velocity_next"].reshape(NODES, 3)
            at, speed = self.positions, c["velocity"][:n]
            # a weave is stiffer than springs at this step can be: past its stretch, thread pulls its ends together
            span = at[self.table]-at[:, None]
            far = np.linalg.norm(span, axis=2)
            over = self.used*np.maximum(far-most, 0)/np.maximum(far, 1e-9)
            pull = .3*(over[..., None]*span*share[..., None]).sum(1)*free[:, None]
            at += pull
            speed += pull/STEP_S
            # partly held cloth is drawn back to where the skeleton has it
            soft = (self.hold*.2)[:, None]*free[:, None]
            at += soft*(target-at)
            if k % 10 == 0 or self.near is None:
                self.near = nearest(at, body)
            at_body, out_of = body[self.near], normals[self.near]
            away = at-at_body
            depth = clear-np.einsum("ij,ij->i", away, out_of)
            touching = free & (depth > 0) & (np.einsum("ij,ij->i", away, away) < .06**2)
            if touching.any():
                normal = out_of[touching]
                at[touching] += np.minimum(depth[touching], .004)[:, None]*normal
                v = speed[touching]
                into = np.einsum("ij,ij->i", v, normal)[:, None]
                along = v-into*normal
                pace = np.linalg.norm(along, axis=1, keepdims=True)
                # dry friction against what presses it on: at least its own weight
                grip = p.friction*(np.maximum(-into, 0)+GRAVITY*STEP_S*np.abs(normal[:, 1:2]))
                speed[touching] = np.maximum(into, 0)*normal+along*np.maximum(1-grip/np.maximum(pace, 1e-9), 0)
        if not np.isfinite(self.positions).all():
            raise FloatingPointError("the cloth did not stay finite")
        return self.positions

    def settle(self, posed, body, normals, seconds=.6):
        """Relax onto a still pose. Returns every vertex's place."""
        self.lay(posed)
        self.step(posed, body, normals, round(seconds/STEP_S))
        return self.positions[self.node]


class Wardrobe:
    """All of a character's cloth, layered: what is worn underneath settles first and carries what is over it."""
    ORDER = ("Under", "Lining", "Bottom", "Top", "Scarf")

    def __init__(self, rig):
        self.rig = rig
        name = lambda p: rig.materials[p.material].get("name", "").split(".")[0]
        rank = lambda p: self.ORDER.index(name(p)) if name(p) in self.ORDER else len(self.ORDER)
        body = [m for m in rig.meshes if m.name.split(".")[0] == "Body"] or rig.meshes
        self.body = [p for m in body for p in m.primitives if p.fabric is None]
        self.garments = sorted(((m, p) for m in rig.meshes for p in m.primitives if p.fabric), key=lambda row: rank(row[1]))
        self.cloths = [Cloth(p.positions, p.faces, default_hold(p.positions, p.faces) if p.hold is None else p.hold, p.fabric) for _, p in self.garments]
        self.laid = False

    def _over(self, turns, places, move):
        body = [skinned(self.rig, p, turns, places) for p in self.body]
        points, normals = (np.concatenate([x[i] for x in body]) for i in (0, 1))
        normals = normals/np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
        out = []
        for (_, p), cloth in zip(self.garments, self.cloths):
            posed, _ = skinned(self.rig, p, turns, places)
            move(cloth, posed, points, normals)
            settled = cloth.positions
            points, normals = np.concatenate([points, settled]), np.concatenate([normals, smooth_normals(settled, cloth.faces)])
            out.append(settled[cloth.node])
        self.laid = True
        return out

    def settle(self, turns, places, seconds=.6):
        """Every garment's vertices, relaxed onto a still pose."""
        return self._over(turns, places, lambda cloth, posed, body, normals: cloth.settle(posed, body, normals, seconds))

    def step(self, turns, places, dt):
        """The same cloth carried on by dt as the body moves."""
        if not self.laid:
            return self.settle(turns, places)
        return self._over(turns, places, lambda cloth, posed, body, normals: cloth.step(posed, body, normals, max(1, round(dt/STEP_S))))


def unskin(rig, primitive, turns, places, posed):
    """Offsets in the rest pose that skinning carries to these places: a shape key's own terms."""
    now, _ = skinned(rig, primitive, turns, places)
    blend = np.einsum("vk,vkij->vij", primitive.weights, turns[primitive.joints])
    return np.einsum("vij,vj->vi", np.linalg.pinv(blend, rcond=.05), posed-now)


def nearest(points, cloud, cell=.03):
    """The nearest cloud point to each point, looked for in the cells around it; far ones get whatever is there."""
    low = np.minimum(points.min(0), cloud.min(0))-2*cell
    size = ((np.maximum(points.max(0), cloud.max(0))-low)/cell).astype(int)+3
    index = lambda x: ((x-low)/cell).astype(int) @ [size[1]*size[2], size[2], 1]
    home = index(cloud)
    order = np.argsort(home, kind="stable")
    ordered = home[order]
    best, found = np.full(len(points), np.inf), np.zeros(len(points), int)
    at = index(points)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                here = at+dx*size[1]*size[2]+dy*size[2]+dz
                start, stop = np.searchsorted(ordered, here), np.searchsorted(ordered, here, side="right")
                many = stop-start
                who = np.repeat(np.arange(len(points)), many)
                if not len(who):
                    continue
                which = order[np.repeat(start-np.concatenate([[0], np.cumsum(many)[:-1]]), many)+np.arange(len(who))]
                gap = ((points[who]-cloud[which])**2).sum(1)
                first = np.lexsort((gap, who))
                who, which, gap = who[first], which[first], gap[first]
                lead = np.concatenate([[True], who[1:] != who[:-1]])
                who, which, gap = who[lead], which[lead], gap[lead]
                closer = gap < best[who]
                best[who[closer]], found[who[closer]] = gap[closer], which[closer]
    return found
