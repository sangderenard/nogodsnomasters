"""Hair strand by strand, for stills: any number of strands, relaxed onto the posed head and shoulders.

Optional, and nothing the creature normally does needs it. A strand is a chain of nodes that cannot stretch,
settled by follow-the-leader steps: every node falls, then is put back at its own length from the one before it,
root to tip, so one pass is exact at any step and a strand never waits for its solver to converge. The styled
direction, the body, the clothes and the crowd of other hair all act on it. The bank is one kernel compiled by
Turing with its loops inside, run on several threads; strands meet each other only through a density grid, so a
million cost ten times a hundred thousand and no more.
"""
from __future__ import annotations

import json
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import body, fabric, gltf_io, law, native
from .body import CHIN, HAIR, SKULL, TRUNK, across, skull_point, smooth

NODES, BANK, STEPS = 24, 2048, 10        # nodes a strand, strands a kernel call, steps a call
GRID, CELL = (48, 80, 48), .0125         # the field round head, shoulders and back: cells and their size (m)
DT, GRAVITY = 1/120, 9.81
#: at rest when all but a twentieth of the free hair makes good less than this (m/s)
AT_REST = .01
#: the crowd's push (m/s2 a cell of excess), its limit, and the least share of a new reading the field takes up
PUSH, PUSH_MOST, FRESH = 6., 25., .08
CLEAR = .0012
#: how firmly hair lying on the head stays as combed, against its weight
GRIP = 2.
#: a head has about this many hairs; each strand stands for its share of them
HEAD_OF_HAIR = 110_000
WIDTH_M = 7.5e-5
TABLE = json.loads(Path(__file__).with_name("hair_profiles.json").read_text())
CROWN = np.array([0., CHIN+.115, -.008])


@dataclass(frozen=True)
class Profile:
    """What this hair does: its fibre, and what has been put in it."""
    kind: str
    product: str
    holds_m: float          # the length of itself one hair, or the hairs a product bonds, can hold out against weight
    damping: float          # share of its speed lost a second
    curl_m: float
    pitch_m: float
    volume: float
    clump: float
    stray: float

    @classmethod
    def of(cls, kind, product="", style=""):
        product = product or TABLE["style_products"].get(style, "None")
        for name, table in ((kind, "types"), (product, "products")):
            if name not in TABLE[table]:
                raise KeyError(f"no hair {table[:-1]} called {name!r}; there are {', '.join(TABLE[table])}")
        t, p, k = TABLE["types"][kind], TABLE["products"][product], TABLE["keratin"]
        d = t["diameter_um"]*1e-6
        bending = k["stiffness_gpa"]*1e9*math.pi*d**4/64*p["stiffness"]
        weight = k["density_kg_m3"]*math.pi*d*d/4*GRAVITY*p["weight"]
        flat = .1 if style in TABLE["straightened"] else 1.
        return cls(kind, product, (bending/weight)**(1/3), t["damping_per_s"]*p["damping"], t["curl_radius_mm"]*1e-3*flat, t["curl_pitch_mm"]*1e-3, t["volume"]*p["volume"], p["clump"], p["stray"])


STRANDS = '''
def strands(position, velocity, length, rest, free, body, crowd, step):
    dt = step[0]
    slow = 1.0 / (1.0 + dt * step[1])
    stiff = step[2]
    clear = step[3]
    keep = step[4]
    for turn in range(__STEPS__):
        for strand in range(__BANK__):
            px = position[strand * __K3__]
            py = position[strand * __K3__ + 1]
            pz = position[strand * __K3__ + 2]
            for link in range(1, __K__):
                cell = strand * __K3__ + link * 3
                loose = free[strand * __K__ + link]
                x0 = position[cell]
                y0 = position[cell + 1]
                z0 = position[cell + 2]
                gx = min(max(x0 / __CELL__, 0.0), __GX__ - 1.001)
                gy = min(max(y0 / __CELL__, 0.0), __GY__ - 1.001)
                gz = min(max(z0 / __CELL__, 0.0), __GZ__ - 1.001)
                ix = gx // 1.0
                iy = gy // 1.0
                iz = gz // 1.0
                here = (ix * __GY__ + iy) * __GZ__ + iz
                vx = (velocity[cell] + dt * crowd[here * 3]) * slow
                vy = (velocity[cell + 1] + dt * (crowd[here * 3 + 1] - __GRAVITY__)) * slow
                vz = (velocity[cell + 2] + dt * crowd[here * 3 + 2]) * slow
                reach = length[strand * __K__ + link]
                dx = x0 + dt * vx - px + stiff * rest[cell]
                dy = y0 + dt * vy - py + stiff * rest[cell + 1]
                dz = z0 + dt * vz - pz + stiff * rest[cell + 2]
                scale = reach / (dx * dx + dy * dy + dz * dz + 0.000000000001) ** 0.5
                x1 = px + dx * scale
                y1 = py + dy * scale
                z1 = pz + dz * scale
                hx = min(max(x1 / __CELL__, 0.0), __GX__ - 1.001)
                hy = min(max(y1 / __CELL__, 0.0), __GY__ - 1.001)
                hz = min(max(z1 / __CELL__, 0.0), __GZ__ - 1.001)
                jx = hx // 1.0
                jy = hy // 1.0
                jz = hz // 1.0
                fx = hx - jx
                fy = hy - jy
                fz = hz - jz
                low = (jx * __GY__ + jy) * __GZ__ + jz
                a000 = body[low]
                a001 = body[low + 1]
                a010 = body[low + __GZ__]
                a011 = body[low + __GZ__ + 1]
                a100 = body[low + __GYZ__]
                a101 = body[low + __GYZ__ + 1]
                a110 = body[low + __GYZ__ + __GZ__]
                a111 = body[low + __GYZ__ + __GZ__ + 1]
                b00 = a000 + (a001 - a000) * fz
                b01 = a010 + (a011 - a010) * fz
                b10 = a100 + (a101 - a100) * fz
                b11 = a110 + (a111 - a110) * fz
                c0 = b00 + (b01 - b00) * fy
                c1 = b10 + (b11 - b10) * fy
                away = c0 + (c1 - c0) * fx
                nx = c1 - c0
                ny = (b01 - b00) * (1.0 - fx) + (b11 - b10) * fx
                nz = ((a001 - a000) * (1.0 - fy) + (a011 - a010) * fy) * (1.0 - fx) + ((a101 - a100) * (1.0 - fy) + (a111 - a110) * fy) * fx
                deep = max(clear - away, 0.0)
                out = deep / (nx * nx + ny * ny + nz * nz + 0.000000000001) ** 0.5
                ex = x1 + nx * out - px
                ey = y1 + ny * out - py
                ez = z1 + nz * out - pz
                again = reach / (ex * ex + ey * ey + ez * ez + 0.000000000001) ** 0.5
                x2 = px + ex * again
                y2 = py + ey * again
                z2 = pz + ez * again
                glide = keep if deep > 0.0 else 1.0
                velocity[cell] = loose * glide * (x2 - x0) / dt
                velocity[cell + 1] = loose * glide * (y2 - y0) / dt
                velocity[cell + 2] = loose * glide * (z2 - z0) / dt
                px = x2 if loose > 0.5 else x0
                py = y2 if loose > 0.5 else y0
                pz = z2 if loose > 0.5 else z0
                position[cell] = px
                position[cell + 1] = py
                position[cell + 2] = pz
    return position, velocity
'''
SIZES = {"K": NODES, "K3": 3*NODES, "BANK": BANK, "STEPS": STEPS, "GX": GRID[0], "GY": GRID[1], "GZ": GRID[2], "GYZ": GRID[1]*GRID[2], "CELL": CELL}
CELLS = GRID[0]*GRID[1]*GRID[2]
native.KERNELS["strands"] = STRANDS
native.SPANS["strands"] = lambda e: {"position": 3*NODES*BANK, "velocity": 3*NODES*BANK, "length": NODES*BANK, "rest": 3*NODES*BANK, "free": NODES*BANK, "body": CELLS, "crowd": 3*CELLS, "step": 5}


# ------------------------------------------------------------------------------------- the groom
def _skull_table():
    """The skull's radius from the crown's middle in every direction, for laying hair along it."""
    tilt, turn = np.meshgrid(np.linspace(0, math.pi, 65), np.linspace(-math.pi, math.pi, 129), indexing="ij")
    way = np.stack([np.sin(tilt)*np.sin(turn), np.cos(tilt), np.sin(tilt)*np.cos(turn)], -1)
    low, high = np.zeros(tilt.shape), np.full(tilt.shape, .2)
    for _ in range(30):
        half = (low+high)/2
        p = CROWN+way*half[..., None]
        y = p[..., 1]-CHIN
        at = np.clip(y, -.002, .2235)
        z = p[..., 2]-across(SKULL, at, 4)
        inside = (y < .2235) & (y > -.06) & ((p[..., 0]/across(SKULL, at, 1))**2+(z/np.where(z > 0, across(SKULL, at, 2), across(SKULL, at, 3)))**2 < 1)
        low, high = np.where(inside, half, low), np.where(inside, high, half)
    return low


def _radius(way, table=[]):
    if not table:
        table.append(_skull_table())
    t = np.arccos(np.clip(way[..., 1], -1, 1))/math.pi*64
    a = (np.arctan2(way[..., 0], way[..., 2])+math.pi)/math.tau*128
    i, j = np.minimum(t.astype(int), 63), np.minimum(a.astype(int), 127)
    f, g, r = t-i, a-j, table[0]
    return (r[i, j]*(1-g)+r[i, j+1]*g)*(1-f)+(r[i+1, j]*(1-g)+r[i+1, j+1]*g)*f


def _roots(count, rng):
    """Places on the scalp, evenly by area: height over the chin and angle round the head."""
    y = np.linspace(.03, .2225, 400)
    girth = across(SKULL, y, 1)+.5*(across(SKULL, y, 2)+across(SKULL, y, 3))
    slope = np.gradient(across(SKULL, y, 1), y)
    total = np.concatenate([[0], np.cumsum(girth*np.sqrt(1+slope**2))])
    high, turn = np.zeros(0), np.zeros(0)
    while len(high) < count:
        h = np.interp(rng.random(count)*total[-1], total[1:], y)
        a = rng.uniform(-math.pi, math.pi, count)
        line = .176-.050*smooth(np.abs(a), .55, 1.25)-.030*smooth(np.abs(a), 1.25, 1.55)-.060*smooth(np.abs(a), 1.75, 2.4)
        line = line+.004*np.sin(a*9)+rng.normal(0, .0022, count)          # a hairline is not a line
        high, turn = np.concatenate([high, h[h > line]]), np.concatenate([turn, a[h > line]])
    return high[:count], turn[:count]


def _along_skull(start, end, steps, lift):
    """Great-circle ways over the skull from one direction to another, lifted by the hair beneath."""
    dot = np.clip((start*end).sum(1), -.98, .9999)
    angle, t = np.arccos(dot)[:, None, None], np.linspace(0, 1, steps)[None, :, None]
    way = (np.sin((1-t)*angle)*start[:, None]+np.sin(t*angle)*end[:, None])/np.sin(angle)
    way /= np.linalg.norm(way, axis=2, keepdims=True)
    return CROWN+way*(_radius(way)+lift*smooth(t[..., 0], 0, .25)+.0008)[..., None]


def _evenly(path, nodes=NODES):
    """The same curves with their nodes evenly spaced, and how far along each old node was."""
    far = np.concatenate([np.zeros((len(path), 1)), np.cumsum(np.linalg.norm(np.diff(path, axis=1), axis=2), 1)], 1)
    want = far[:, -1:]*np.linspace(0, 1, nodes)
    i = np.clip((far[:, None, :] <= want[:, :, None]).sum(2)-1, 0, path.shape[1]-2)
    a, b = np.take_along_axis(far, i, 1), np.take_along_axis(far, i+1, 1)
    f = ((want-a)/np.maximum(b-a, 1e-9))[..., None]
    return np.take_along_axis(path, i[..., None], 1)*(1-f)+np.take_along_axis(path, i[..., None]+1, 1)*f, far


def _styled(style, length, high, turn, rng):
    """Strands combed into a style on the bare rest-pose head: nodes, and which of them hang free."""
    h, n = HAIR[style], len(high)
    deep = rng.random(n)                                    # 0 lies on the scalp, 1 is the outermost hair
    lift = deep*h["cap"]
    root = skull_point(high, turn)
    way = root-CROWN
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    path, free = np.zeros((n, NODES, 3)), np.zeros((n, NODES))
    side = np.where(root[:, 0] > (.022 if h.get("side") else 0.)+rng.normal(0, .001, n), 1., -1.)

    gathered = np.zeros(n, bool)
    if "bun" in h or "tail" in h or h.get("braids"):
        gathered[:] = high > .118+.02*np.cos(turn) if "fall" in h else True
    if h.get("curls"):
        gathered = (np.abs(turn) > 1.0) & (deep > .45)
    down = np.flatnonzero(~gathered)
    if len(down):
        # combed from the parting round to the side and back, then let go
        fall = h.get("fall", .30)*length*rng.uniform(.93, 1.04, len(down))*(1-.10*(1-deep[down]))
        back = h.get("back", False)
        s, y0, a0 = side[down], high[down], turn[down]
        opening = (2.0 if back else 1.42)+.30*rng.random(len(down))+(.6*(s > 0) if h.get("tuck") else 0)
        a1 = np.where(np.abs(a0) > opening, a0, s*opening)
        t = np.linspace(0, 1, 64)[None]
        end = np.minimum(.150-fall, y0-.05)
        y = y0[:, None]+(end-y0)[:, None]*t**1.15
        round_it = smooth(t*(y0-end)[:, None], 0, np.maximum(y0-.085, .03)[:, None])
        a = a0[:, None]+(a1-a0)[:, None]*round_it
        spread = lift[down, None]*smooth(t, 0, .10)+(h.get("spread", 0.)*(.3+.7*deep[down, None])+h.get("feather", 0.)*deep[down, None]*.6)*smooth(t, .25, .7)+h.get("flip", 0.)*smooth(t, .75, 1)**1.5
        p = skull_point(np.clip(y, .075, .2235), a)
        p[..., 1] = CHIN+y
        out = np.stack([np.sin(a), 0*a, np.cos(a)], -1)
        p += out*(spread+.001)[..., None]
        p[..., 1] += lift[down, None]*smooth(t, 0, .08)*smooth(y0, .17, .22)[:, None]
        path[down], _ = _evenly(p)
        free[down, 1:] = 1
    up = np.flatnonzero(gathered)
    if len(up):
        m, u = len(up), rng.random(len(up))
        if h.get("braids"):
            to = np.column_stack([side[up]*.070, np.full(m, CHIN+.056), np.full(m, -.008)])
        elif h.get("curls"):
            spots = np.linspace(1.35, math.tau-1.35, 11)
            near = np.abs((turn[up, None]-spots+math.pi) % math.tau-math.pi).argmin(1)
            to = skull_point(np.full(m, .100), spots[near], .012)
        else:
            to = np.tile([0, CHIN+(h.get("bun") or h["tail"])[0], (h["bun"][1]+h["bun"][2]*.55) if "bun" in h else -.092], (m, 1))
        end = to-CROWN
        end /= np.linalg.norm(end, axis=1, keepdims=True)
        over = _along_skull(way[up], end, 20, lift[up, None])
        t = np.linspace(0, 1, 44)[None]
        phase = rng.uniform(0, math.tau, m)[:, None]
        if h.get("braids"):
            strand = rng.integers(0, 3, m)[:, None]*math.tau/3
            q, s = .27*length*t, side[up, None]
            w = t*math.tau*5.2+strand
            fat = .0088*(1-.45*t)*np.sqrt(u)[:, None]
            rest = np.stack([s*(.070+.018*smooth(t, 0, .3)-.012*t)+.0095*np.sin(w)*(1-.35*t)+fat*np.cos(phase), np.broadcast_to(CHIN+.052-q, fat.shape), -.010+.115*smooth(t, .12, .55)+.0065*np.sin(2*w)*(1-.35*t)+fat*np.sin(phase)], -1)
            loose = 0
        elif "tail" in h:
            fat = h["tail"][2]*np.sqrt(u)[:, None]*(.30+.7*np.sin(np.clip(t*1.1+.1, 0, 1)*math.pi)**.8)
            q = h["tail"][1]*length*t**1.2*rng.uniform(.88, 1.03, m)[:, None]
            rest = np.stack([fat*np.cos(phase), CHIN+h["tail"][0]+.010*np.sin(np.minimum(t*4, 1)*math.pi)-q, -.092-.045*np.sin(np.minimum(t*3, 1)*math.pi/2)+fat*np.sin(phase)], -1)
            loose = 1
        else:                                               # wound round a bun, or a curl pinned flat
            if h.get("curls"):
                centre, big, face = to, .0165, end
            else:
                centre = np.tile([0, CHIN+h["bun"][0], h["bun"][1]], (m, 1))
                big, face = h["bun"][2]*(1+.10*h.get("loose", 0.)*rng.normal(0, 1, m).clip(-1.5, 2.5)), np.tile([0, .15, -1.], (m, 1))
            x = np.cross([0, 1., 0], face)
            x /= np.linalg.norm(x, axis=1, keepdims=True)
            z = np.cross(face, x)
            small = .40*np.sqrt(u)
            tube_at = rng.uniform(0, math.tau, m)
            w = phase+t*math.tau*rng.uniform(1.1, 1.9, m)[:, None]
            r = np.asarray(big).reshape(-1, 1)*(.60+small*np.cos(tube_at))[:, None]
            rest = centre[:, None]+r[..., None]*(np.cos(w)[..., None]*x[:, None]+np.sin(w)[..., None]*z[:, None])+(np.asarray(big)*small*np.sin(tube_at)*.9)[:, None, None]*face[:, None]
            loose = 0
        whole = np.concatenate([over, rest], 1)
        path[up], far = _evenly(whole)
        if loose:                                           # it hangs from the tie on
            tied = far[:, 19:20]+.012
            free[up] = far[:, -1:]*np.linspace(0, 1, NODES)[None] > tied
    free[:, 0] = 0
    return path, free


class Groom:
    """A head of hair, combed, then settled where the creature is. For stills: it is of one pose."""

    def __init__(self, creature, strands=100_000, *, seed=0):
        look, figure = creature.look, creature.figure
        if creature.rig is not None:
            raise ValueError("a groom grows on the creature's own head; this one came from a file")
        self.creature, self.style, self.color = creature, look["hairstyle"], figure.hair
        self.profile = Profile.of(figure.hair_type, figure.hair_product, self.style)
        self.count = int(math.ceil(strands/BANK)*BANK)
        rng = np.random.default_rng(seed)
        self.scale = creature.skeleton.height/body.HEIGHT_M
        high, turn = _roots(self.count, rng)
        self.path, self.free = np.zeros((self.count, NODES, 3)), np.zeros((self.count, NODES))
        for k in range(0, self.count, 16*BANK):                       # styled in blocks, to keep the workspace small
            rows = slice(k, k+16*BANK)
            self.path[rows], self.free[rows] = _styled(self.style, figure.hair_length, high[rows], turn[rows], rng)
        self.path *= self.scale
        self.positions, self.seconds = None, 0.
        self.lock = rng.integers(0, 2**31, self.count)
        self.roots = high, turn

    def _carried(self):
        """The combed hair where the pose has the head, what lies on the chest going with the chest."""
        s = self.creature.skeleton
        turns, places = s.forward(self.creature.angles, self.creature.root, self.creature.turn)
        head, chest = s.index["Head"], s.index["UpperChest"]
        share = smooth(self.path[..., 1]/self.scale, 1.36, 1.50)[..., None]
        put = lambda i: (self.path-s.heads[i]) @ turns[i].T+places[i]
        return share*put(head)+(1-share)*put(chest), turns, places

    def _field(self, rig, turns, places, low, drape):
        """Signed distance to the body and what it wears, in cells round the head."""
        from .fabric import Wardrobe, nearest, skinned
        skin = [skinned(rig, p, turns, places) for m in rig.meshes if m.name in ("Body", "Face") for p in m.primitives if rig.materials[p.material]["name"] in ("Skin", "Face", "BaseLayer", "EarInner")]
        wardrobe = Wardrobe(rig)
        worn = wardrobe.settle(turns, places, drape) if drape else [skinned(rig, p, turns, places)[0] for _, p in wardrobe.garments]
        cloth = [(at, gltf_io.smooth_normals(at, p.faces)) for (_, p), at in zip(wardrobe.garments, worn)]
        high = low+np.array(GRID)*CELL
        grid = low+np.stack(np.meshgrid(*(np.arange(g) for g in GRID), indexing="ij"), -1).reshape(-1, 3)*CELL
        field = np.full(len(grid), .05)
        for surface, sheet in ((skin, False), (cloth, True)):       # apart, so that between skin and cloth is under the cloth
            if not surface:
                continue
            points, normals = (np.concatenate(x) for x in zip(*surface))
            inside = ((points > low-.03) & (points < high+.03)).all(1)
            points, normals = points[inside], normals[inside]
            if not len(points):
                continue
            near = nearest(grid, points, .04)
            away = grid-points[near]
            gap = np.linalg.norm(away, axis=1)
            out = np.einsum("ij,ij->i", away, normals[near])
            known = gap < .04
            if sheet:                                               # past its edge there is no under
                known &= (out > 0) | (gap+out < .012)
            here = np.where(gap < .03, out, np.where(out < 0, -gap, gap))       # near by, the surface and not its nearest corner
            field[known] = np.minimum(field, here)[known]
        # what is out of reach of any surface is either outside, or deep inside: flood from the edge tells which
        block, open_ = field.reshape(GRID), np.zeros(GRID, bool)
        open_[0], open_[-1], open_[:, :, 0], open_[:, :, -1], open_[:, -1] = True, True, True, True, True
        while True:
            grown = open_.copy()
            for axis in range(3):
                a, b = [slice(None)]*3, [slice(None)]*3
                a[axis], b[axis] = slice(1, None), slice(None, -1)
                grown[tuple(a)] |= open_[tuple(b)]
                grown[tuple(b)] |= open_[tuple(a)]
            grown &= block > 0
            grown |= open_
            if (grown == open_).all():
                break
            open_ = grown
        # inside, depth is the way out, however far: with a slope everywhere, nothing that starts deep stays there
        edge = np.zeros(GRID, bool)
        for axis in range(3):
            edge |= np.roll(open_, 1, axis) | np.roll(open_, -1, axis)
        depth = np.where(open_, -block, np.where(edge & (block < 0), -block, np.inf))
        ways = [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z]
        while True:
            nearer = depth
            for way in ways:
                nearer = np.minimum(nearer, np.roll(depth, way, (0, 1, 2))+CELL*math.sqrt(sum(w*w for w in way)))
            nearer = np.where(open_, depth, nearer)
            if np.array_equal(nearer, depth):
                break
            depth = nearer
        return -depth.reshape(-1)

    def settle(self, seconds=4., *, drape=.4, threads=None, progress=None):
        """Let it fall until it is at rest, `seconds` at most. `drape`: seconds the clothes get to settle first, since hair lies on them."""
        if law.turing() is None:
            raise ImportError("the hair solver needs the turing repository alongside, with its requirements")
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution
        began = time.perf_counter()
        ids, artifact = native.kernels(SIZES, ("strands",))["strands"]
        rig, _ = self.creature.character()
        at, turns, places = self._carried()
        rig_turns, rig_places = turns, places
        head = at[:, 0]
        low = np.array([(head[:, 0].min()+head[:, 0].max())/2-GRID[0]*CELL/2, head[:, 1].max()+.05-GRID[1]*CELL, (head[:, 2].min()+head[:, 2].max())/2-GRID[2]*CELL/2])
        field = self._field(rig, rig_turns, rig_places, low, drape)
        at -= low
        link = np.zeros_like(at)
        link[:, 1:] = np.diff(at, axis=1)
        length = np.linalg.norm(link, axis=2)
        length[:, 1:] = np.maximum(length[:, 1:], 1e-6)
        speed, crowd = np.zeros_like(at), np.zeros(3*CELLS)
        # a hair holds the line it was combed in as a beam does: by the cube of what it can hold over what hangs below
        p = self.profile
        below = np.maximum(length.sum(1, keepdims=True)-np.cumsum(length, 1)+.5*length, 1e-4)
        hold = np.minimum((p.holds_m/below)**3, 50.)
        # and while it lies on the head, hair rubbing on hair keeps it where it was combed
        lies = smooth(self.path[..., 1]/self.scale, CHIN+.02, CHIN+.09)
        hold = np.maximum(hold, GRIP*lies)
        falls = DT*DT*GRAVITY/(1+DT*p.damping)               # what gravity moves a node in a step, to weigh it against
        link *= (hold*falls/np.maximum(length, 1e-6))[..., None]
        knobs = np.array([DT, p.damping, 1., CLEAR+.5*p.curl_m*self.scale, .55])
        names = native.parameters(native.source("strands", SIZES))
        threads = threads or max(1, min(os.cpu_count() or 1, self.count//BANK))

        class Lane:
            """One thread's own copy of the kernel's prepared call."""
            def __init__(self):
                self.span = {name: np.zeros(size) for name, size in native.SPANS["strands"](SIZES).items()}
                self.span["body"][:], self.span["step"][:] = field, knobs
                self.run = prepare_artifact_execution(artifact, {ids[n]: self.span[n] for n in names if ids[n] in artifact.buffer_order})

        lanes = [Lane() for _ in range(threads)]

        def work(lane, banks):
            s = lanes[lane].span
            s["crowd"][:] = crowd
            for k in banks:
                rows = slice(k*BANK, (k+1)*BANK)
                for name, column in (("position", at), ("velocity", speed), ("length", length), ("rest", link), ("free", self.free)):
                    s[name][:] = column[rows].reshape(-1)
                lanes[lane].run.run()
                at[rows], speed[rows] = s["position"].reshape(-1, NODES, 3), s["velocity"].reshape(-1, NODES, 3)

        banks = self.count//BANK
        packed, crowded, before = None, None, at.copy()
        loose = self.free > 0
        rounds = max(1, round(seconds/DT/STEPS))
        with ThreadPoolExecutor(threads) as pool:
            for turn in range(rounds):
                rho = self._density(at)
                if packed is None:                         # as dense as it was combed is as dense as it gets
                    packed = max(np.percentile(rho[rho > 0], 60), 1e-9)
                # hair answers the crowd a step late, so a fresh reading each time rocks it for ever: average them
                share = max(1/(turn+1), FRESH/max(p.volume, 1))
                crowded = rho if crowded is None else crowded+share*(rho-crowded)
                push = np.gradient(np.maximum(crowded*p.volume/packed-1, 0).reshape(GRID))
                crowd[:] = np.clip(np.stack(push, -1)*-PUSH, -PUSH_MOST, PUSH_MOST).reshape(-1)
                before[:] = at
                list(pool.map(work, range(threads), [range(i, banks, threads) for i in range(threads)]))
                self.drift = np.linalg.norm(at-before, axis=2)/(STEPS*DT)          # made good over this call
                self.simulated = (turn+1)*STEPS*DT
                self.at_rest = not loose.any() or np.percentile(self.drift[loose], 95) < AT_REST
                if self.at_rest and turn >= 5:
                    break
                if progress:
                    progress(f"{(turn+1)*STEPS} of {rounds*STEPS} steps")
        if not np.isfinite(at).all():
            raise FloatingPointError("the hair did not stay finite")
        self.speed, self.length, self.low, self.field = speed, length, low, field
        self.positions = at+low
        self.seconds = time.perf_counter()-began
        return self

    def _density(self, at):
        """Hair in every cell, softened over its neighbours."""
        total = np.zeros(CELLS)
        for k in range(0, self.count, 64*BANK):
            c = np.clip((at[k:k+64*BANK, 1:]/CELL+.5).astype(np.int32), 0, np.array(GRID)-1)
            total += np.bincount(((c[..., 0]*GRID[1]+c[..., 1])*GRID[2]+c[..., 2]).reshape(-1), minlength=CELLS)
        rho = total.reshape(GRID)
        for axis in range(3):
            rho = .5*rho+.25*(np.roll(rho, 1, axis)+np.roll(rho, -1, axis))
        return rho.reshape(-1)

    def strands(self):
        """The settled curves with their locks, their curl and a little disorder: what is drawn."""
        h, prof = HAIR[self.style], self.profile
        at = self.positions if self.positions is not None else self._carried()[0]
        whole = np.linalg.norm(np.diff(at, axis=1), axis=2).sum(1)
        curl, pitch = max((h.get("wave", 0.)*.55, .085), (prof.curl_m, prof.pitch_m))
        n = NODES if curl == 0 else int(np.clip(np.percentile(whole, 90)/pitch*9, NODES, 96))      # enough to be round
        t = np.linspace(0, 1, n)
        # neighbours on the scalp make a lock: they curl together, and product draws them together
        high, turn = self.roots
        patch = (np.floor(high/.009)*977+np.floor(turn/.10)*131).astype(np.int64)*2+(self.path[:, NODES//2, 0] > 0)
        _, first, member = np.unique(patch, return_index=True, return_inverse=True)
        phase = np.random.default_rng(3).random(len(first))[member]*math.tau
        own = (self.lock % 1000)/1000*math.tau
        out = np.empty((self.count, n, 3), np.float32)
        k = np.minimum((t*(NODES-1)).astype(int), NODES-2)
        f = (t*(NODES-1)-k)[None, :, None]
        for start in range(0, self.count, 16*BANK):
            r = slice(start, start+16*BANK)
            free = (self.free[r][:, k+1] > 0)*1.
            lock = prof.clump*smooth(t, .1, .8)[None]*free
            a = at[r]
            p0, p1, p2, p3 = a[:, np.maximum(k-1, 0)], a[:, k], a[:, k+1], a[:, np.minimum(k+2, NODES-1)]
            p = .5*(2*p1+(p2-p0)*f+(2*p0-5*p1+4*p2-p3)*f*f+(3*p1-p0-3*p2+p3)*f**3)
            g = at[first[member[r]]]
            p += lock[..., None]*(g[:, k]*(1-f)+g[:, k+1]*f-p)*(np.linalg.norm(g[:, -1:]-a[:, -1:], axis=2) < .05)[..., None]
            along = np.gradient(p, axis=1)
            along /= np.maximum(np.linalg.norm(along, axis=2, keepdims=True), 1e-9)
            u = np.cross(along, [.28, .1, .95])
            u /= np.maximum(np.linalg.norm(u, axis=2, keepdims=True), 1e-9)
            v = np.cross(along, u)
            w = t[None]*whole[r, None]*math.tau/pitch+phase[r, None]+.5*np.sin(own[r, None])
            size = curl*(1+.25*np.sin(own[r, None]*5))*smooth(t, .06, .4)[None]*free
            stray = ((.0007+.05*h.get("rough", 0.)+.002*(self.lock[r] % 97 == 0))*prof.stray)[:, None]*smooth(t, .05, .6)[None]*np.maximum(free, .3)
            loose = np.stack([np.sin(own[r, None]+7*t), np.sin(own[r, None]*3+5*t), np.cos(own[r, None]*2+6*t)], -1)
            out[r] = p+((size*np.cos(w))[..., None]*u+(size*np.sin(w))[..., None]*v+stray[..., None]*loose)*self.scale
        return out

    @property
    def width(self):
        """Fewer strands than a head has are drawn thicker, to cover the same."""
        return WIDTH_M*self.scale*max(1., math.sqrt(HEAD_OF_HAIR/self.count))*1.15

    def save(self, path):
        """The curves as USD, which Blender, Houdini, Maya and Unreal read as hair (.usda)."""
        at = self.strands()
        nodes = at.shape[1]
        color = body.linear(self.color)
        with open(path, "w", encoding="ascii") as f:
            f.write('#usda 1.0\n(\n    defaultPrim = "Hair"\n    metersPerUnit = 1\n    upAxis = "Y"\n)\n\ndef BasisCurves "Hair"\n{\n')
            f.write('    uniform token type = "cubic"\n    uniform token basis = "catmullRom"\n    uniform token wrap = "pinned"\n    int[] curveVertexCounts = [')
            f.write(", ".join([str(nodes)]*self.count)+"]\n    point3f[] points = [")
            for k in range(0, self.count, 8192):
                block = at[k:k+8192].reshape(-1)
                f.write((", " if k else "")+", ".join(["(%.5f, %.5f, %.5f)"]*(len(block)//3)) % tuple(block))
            taper = ", ".join("%.6f" % (self.width*(1-.75*max(0, x-.6)/.4)) for x in np.linspace(0, 1, nodes))
            f.write('] (\n        interpolation = "vertex"\n    )\n    float[] widths = [')
            for k in range(0, self.count, 8192):
                f.write((", " if k else "")+", ".join([taper]*min(8192, self.count-k)))
            f.write('] (\n        interpolation = "vertex"\n    )\n    color3f[] primvars:displayColor = [(%.4f, %.4f, %.4f)] (\n        interpolation = "constant"\n    )\n}\n' % tuple(color))
        return Path(path)
