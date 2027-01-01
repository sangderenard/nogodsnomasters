"""The labyrinth behind the nexus's four hallways: its plan, made from numbers alone (LABYRINTH.md has why each rule is there).

The plan is a square of cells, in sectors of SECTOR a side. The nexus is the middle sector. What is inside a sector comes from the seed, the
sector and its `epoch`, so a sector can be grown anew without any other changing. Where two sectors meet there is at most one gate, and
that comes from the seed alone: a sector grown anew fits the ones about it, and the way through the sectors is always there.

    plan(seed, epochs)   the whole labyrinth: which neighbours have a way between them, and how high each cell's floor is
    walkers              how somebody fares in it: `hand` on a wall, `people` who choose as people do, `shortest`
    lay, mind            the two programs of the LABYRINTH machine: what stands where somebody can see, and what the place does to them

Cells are (i, j), i along x and j along z, the nexus's middle at (0, 0). Heights are in treads of TREAD metres.
"""
from __future__ import annotations

from collections import deque
from struct import pack, unpack
from functools import lru_cache

import numpy as np

CELL = 2.4                         # m from a cell's middle to the next one's
SECTOR, REACH = 5, 5               # cells a side of a sector, and sectors to every side of the nexus's own
HALF = SECTOR // 2
EDGE = REACH * SECTOR + HALF       # the last cell to every side
SIDE = 2 * EDGE + 1
TREAD, STEEP = 0.18, 3             # m: a step the walker takes (WalkWorld::step_height is 0.202); the most of them between two cells
WEB = -12                          # treads: where a sector lies this deep it is a web, not a winding way
RINGS = 0.34                       # how often two sectors have a gate the way through them all does not need: what makes islands
LOOPS = {False: 0.55, True: 0.16}  # how many dead ends are opened into a ring, in a winding sector and in a web
WELLS = ((15, 12, 17, 34), (-14, 16, 16, 30), (-17, -13, 18, 38), (13, -17, 12, 16))   # cell, cells across, treads deep
WAYS = ((1, 0), (0, 1), (-1, 0), (0, -1))
SEED, HEART = 35, (-15, 18)        # the hardest of 160 to people who have no map, and where it ends


def sector_of(i, j):
    return (i + HALF) // SECTOR, (j + HALF) // SECTOR


@lru_cache(maxsize=1)
def floors():
    """How high each cell is: level about the nexus, and down into wells. It belongs to the place and never changes."""
    a = np.arange(-EDGE, EDGE + 1)
    i, j = np.meshgrid(a, a, indexing="ij")
    deep = np.zeros(i.shape)
    for x, z, wide, down in WELLS:
        near = np.clip(1 - np.hypot(i - x, j - z) / wide, 0, 1)
        deep = np.maximum(deep, down * near * near * (3 - 2 * near))
    about = np.clip((np.maximum(abs(i), abs(j)) - HALF - 1) / 6, 0, 1)          # nobody starts on a stair
    high = -np.rint(deep * about).astype(int)
    while True:                                                                  # no way is steeper than its stair can be
        tall = np.pad(high, 1, constant_values=-999)
        up = np.maximum.reduce([high, tall[:-2, 1:-1] - STEEP, tall[2:, 1:-1] - STEEP, tall[1:-1, :-2] - STEEP, tall[1:-1, 2:] - STEEP])
        if (up == high).all():
            return high
        high = up


def _tree(rng, nodes, near, long_):
    """A way to every node and no ring. `long_`: on from the newest node, which winds; otherwise from any, which forks."""
    first = nodes[rng.integers(len(nodes))]
    seen, edge, ways, came = {first}, [first], [], {first: None}
    while edge:
        k = len(edge) - 1 if long_ else int(rng.integers(len(edge)))
        at = edge[k]
        free = [(w, n) for w in WAYS for n in ((at[0] + w[0], at[1] + w[1]),) if n in near and n not in seen]
        if not free:
            edge.pop(k)
            continue
        turn = [f for f in free if f[0] != came[at]]                             # a long straight is dull and shows too much
        free = turn if turn and rng.random() < 0.8 else free
        w, n = free[rng.integers(len(free))]
        seen.add(n), edge.append(n), ways.append((at, n))
        came[n] = w
    return ways


def sectors(seed):
    """The gates: {a pair of neighbouring cells in two sectors}. All sectors are joined, and some joined twice over."""
    rng = np.random.default_rng((seed, 1))
    nodes = [(a, b) for a in range(-REACH, REACH + 1) for b in range(-REACH, REACH + 1) if (a, b) != (0, 0)]
    near = set(nodes)
    ways = {frozenset(w) for w in _tree(rng, nodes, near, True)}
    for a, b in nodes:
        for n in ((a + 1, b), (a, b + 1)):
            if n in near and rng.random() < RINGS:
                ways.add(frozenset(((a, b), n)))
    gates = set()
    for way in sorted(sorted(w) for w in ways):
        (a, b), (c, _) = way
        k = int(np.random.default_rng((seed, 2, a + REACH, b + REACH, c - a)).integers(-HALF, HALF + 1))
        at = (a * SECTOR + HALF, b * SECTOR + k) if c > a else (a * SECTOR + k, b * SECTOR + HALF)
        gates.add(frozenset((at, (at[0] + (c > a), at[1] + (c == a)))))
    return gates


def inside(seed, sector, epoch, deep):
    """The ways inside one sector, as it is this time. `deep`: a web of short forks; otherwise long windings with rings in them."""
    rng = np.random.default_rng((seed, 3, sector[0] + REACH, sector[1] + REACH, epoch))
    cells = [(sector[0] * SECTOR + a, sector[1] * SECTOR + b) for a in range(-HALF, HALF + 1) for b in range(-HALF, HALF + 1)]
    near = set(cells)
    ways = {frozenset(w) for w in _tree(rng, cells, near, not deep)}
    for at in cells:
        open_ = [w for w in WAYS if frozenset((at, (at[0] + w[0], at[1] + w[1]))) in ways]
        if len(open_) == 1 and rng.random() < LOOPS[deep]:
            other = [w for w in WAYS if w != open_[0] and (at[0] + w[0], at[1] + w[1]) in near]
            w = other[rng.integers(len(other))]
            ways.add(frozenset((at, (at[0] + w[0], at[1] + w[1]))))
    return ways


class Plan:
    """`ways`: pairs of cells with a way between them. `gates`: those of them that lead from one sector to another. `high`: treads, by
    cell + EDGE. (A plain class: a Python row's module is not among sys.modules, which a dataclass needs.)"""

    def __init__(self, ways, gates, high):
        self.ways, self.gates, self.high = ways, gates, high

    def floor(self, at):
        return int(self.high[at[0] + EDGE, at[1] + EDGE])

    def open(self, at, way):
        return frozenset((at, (at[0] + way[0], at[1] + way[1]))) in self.ways

    def out(self, at):
        return [(at[0] + w[0], at[1] + w[1]) for w in WAYS if self.open(at, w)]


HALLS = tuple((w[0] * (HALF + 1), w[1] * (HALF + 1)) for w in WAYS)               # the first cell of each hallway


def plan(seed, epochs=None):
    epochs, high = epochs or {}, floors()
    gates, ways = sectors(seed), set()
    for a in range(-REACH, REACH + 1):
        for b in range(-REACH, REACH + 1):
            if (a, b) != (0, 0):
                deep = high[a * SECTOR + EDGE, b * SECTOR + EDGE] <= WEB
                ways |= inside(seed, (a, b), epochs.get((a, b), 0), deep)
    return Plan(frozenset(ways | gates), frozenset(gates), high)


def steps(plan_, start):
    """Each cell's number of cells from `start`, or from the nearest of several."""
    far = {c: 0 for c in (start if isinstance(start[0], tuple) else (start,))}
    todo = deque(far)
    while todo:
        at = todo.popleft()
        for n in plan_.out(at):
            if n not in far:
                far[n] = far[at] + 1
                todo.append(n)
    return far


def shortest(plan_, start, end):
    far, way = steps(plan_, end), [start]
    while way[-1] != end:
        way.append(min(plan_.out(way[-1]), key=far.__getitem__))
    return way


def hand(plan_, hall, side):
    """Every cell somebody comes by who goes in at a hallway with a hand on the wall, until they are out of it again. `side`: 1 or -1."""
    inward = WAYS[HALLS.index(hall)]
    at, way, seen, been = hall, inward, {hall}, set()
    while (at, way) not in been:
        been.add((at, way))
        k = WAYS.index(way)
        for turn in (side, 0, -side, 2):
            to = WAYS[(k + turn) % 4]
            if at == hall and to == (-inward[0], -inward[1]):
                return seen
            if plan_.open(at, to):
                at, way = (at[0] + to[0], at[1] + to[1]), to
                seen.add(at)
                break
    return seen


def people(plan_, goal, rng, most=4000):
    """How many cells one of us walks before the goal: they know which way it lies and have no map. At a junction they take the way that
    lies best for it and is straight on, seldom back, and remember only the last junctions. `most` when they never come there."""
    at, way, lately = HALLS[rng.integers(4)], None, deque(maxlen=12)
    for count in range(most):
        if at == goal:
            return count
        free = [(n[0] - at[0], n[1] - at[1]) for n in plan_.out(at)]
        if way and len(free) > 1:
            free = [w for w in free if w != (-way[0], -way[1])]
        to = np.array(goal, float) - at
        to /= np.linalg.norm(to)
        worth = [1.6 * float(np.dot(w, to)) + 0.8 * (w == way) - 1.5 * lately.count((at, w)) for w in free]
        share = np.exp(np.array(worth) - max(worth))
        way = free[rng.choice(len(free), p=share / share.sum())]
        if len(free) > 1:
            lately.append((at, way))
        at = (at[0] + way[0], at[1] + way[1])
    return most


def goal(plan_):
    """Where the labyrinth's heart is: far from every hallway, at the end of a way with many choices, and where no hand on a wall comes."""
    missed = set(steps(plan_, HALLS[0])) - set().union(*(hand(plan_, h, s) for h in HALLS for s in (1, -1)))
    far = steps(plan_, HALLS)
    if not missed:
        return None
    best = sorted(missed, key=lambda c: (-far[c], c))[:12]
    return max(best, key=lambda c: (sum(len(plan_.out(n)) > 2 for n in shortest(plan_, min(HALLS, key=steps(plan_, c).__getitem__), c)), far[c], c))


# The two programs of the machine. They know the place as `ways`, a number a cell and way (+x and +z): 0 shut, 1 a way, 2 a gate.

PIECES = (("node", 40), ("plug", 76), ("link 0", 34), ("link 1", 26), ("link 2", 24), ("link 3", 20), ("pinch", 10), ("torch", 6), ("ladder", 3), ("rope", 3),
          ("slab", 4), ("rock", 12), ("water", 1), ("lantern", 1), ("pour", 8), ("bear", 14))
FIRST = {name: sum(n for _, n in PIECES[:k]) for k, (name, _) in enumerate(PIECES)}
COUNT = sum(n for _, n in PIECES)
STANDS = 10                        # kinds that stand where the plan says; the others move
CEILING, SHAFT = 2.35, 6.4         # m: a cell's ceiling, and that of a shaft, which some ends of a way have over them: with a ladder up its wall, or a rope
AWAY = -400.0                      # m: where a piece stands that nobody needs
STRAIGHT, AROUND = 6, 3            # cells seen down a straight way, and cells round every corner that are there before one turns it
MOODS = 33                         # numbers of `mood`:
PHASE, CLOCK, AT_A, AT_B, SHUT, WATER, DOOM, DARK, EVIL, TURN, BEEN, TOMB_X, TOMB_Y, TOMB_Z, OWED, POUR = range(16)
BEAR_X, BEAR_Z, BEAR_YAW, BEAR_STEP, BEAR_UP, BEAR_PACE, BEAR_I, BEAR_J, NUMBER, DOWN, LAIN, HITS, FLINCH = range(16, 29)
LIMBS = 29                         # and what is left of each of its limbs; `life` (wounds.take) tells them: the animal's number, its limbs, awake, alive, hits
REST, CLOSING, OPENING, TRAPPED, DYING = range(5)
FLOOD, CAVE_IN, BEAR = 1, 2, 3
PAUSE, SLOW, FADE = 9.0, 7.0, 3.0  # s: between two changes, a stone's way down, and the light's way out
PATIENCE = 75.0                    # s in the labyrinth before it turns on somebody
WATCHED = 25.0                     # s it waits for someone to look away from the stones it wants to let down, before it tries elsewhere
SWELL, RISE = 0.030, 0.070         # m/s: the water while the stones come down, and when there is no way out
DEEP = WEB                         # treads: below this a grave floods; above it the ceiling comes down, or the bear does
DREAD = 5.0                        # s between the last stone coming to rest and the bear setting out
PROWL, CHARGE, REACHES = 1.5, 3.4, 2.10   # m/s: how it comes, and when it sees somebody down a way; m: and how near it has them
LAID = 9.0                         # s it lies still before the stones go up again
HUGE = 1.35                        # how much larger than any bear it is when it is the death of somebody
POURS, FALLS, LAP, TOP = 2.5, 2.4, 0.6, 2.7   # s from one fall of water to the next, m/s, m: after which a fall looks the same, and its length
LEVEL = 0.65                       # m: how far from a cell's middle its floor is level, before the treads to the next one


def told(plan_):
    """A plan as `ways`."""
    out = np.zeros((SIDE, SIDE, 2))
    for way in plan_.ways:
        a, b = sorted(way)
        out[a[0] + EDGE, a[1] + EDGE, int(b[0] == a[0])] = 1 + (way in plan_.gates)
    return out


def lures(plan_, heart):
    """Where a torch may hang: people go where it is light, so none hangs on the way to the heart, nor in the webs."""
    way = set().union(*(shortest(plan_, h, heart) for h in HALLS))
    out = np.zeros((SIDE, SIDE))
    for i, j in steps(plan_, HALLS[0]):
        out[i + EDGE, j + EDGE] = (i, j) not in way and plan_.floor((i, j)) > WEB and (i * 7 + j * 13) % 5 == 0
    return out


def _shaft(ways, at):
    """What goes up from a cell: "ladder", "rope" or None; and the side it is across from, by which one came in."""
    sides = [_way(ways, at, w) for w in WAYS]
    if sides.count(0) != 3 or at in (HEART, *HALLS) or (at[0] * 5 + at[1] * 11) % 3:
        return None, 0
    return ("ladder", "rope")[(at[0] + at[1]) % 2], next(k for k, open_ in enumerate(sides) if open_)


def _way(ways, at, w):
    """0, 1 or 2: what is on side `w` of a cell. The nexus's own hallways are open."""
    i, j = (at[0] + EDGE, at[1] + EDGE) if sum(w) > 0 else (at[0] + w[0] + EDGE, at[1] + w[1] + EDGE)
    if at in HALLS and (at[0] + w[0], at[1] + w[1]) == (HALF * w[0] * -1, HALF * w[1] * -1):
        return -1
    return int(ways[i, j, int(w[0] == 0)]) if 0 <= i < SIDE and 0 <= j < SIDE else 0


def sight(ways, at):
    """The cells somebody in cell `at` may see or come to in the next moments, the nearest first. In the nexus, those down the hallways."""
    near = max(abs(at[0]), abs(at[1])) <= HALF
    todo = [(h, WAYS[k], 1, 0) for k, h in enumerate(HALLS)] if near else [(at, None, 0, 0)]
    out, best = {}, {}
    while todo:
        c, came, run, bends = todo.pop(0)
        if best.get((c, came), (99, 99)) <= (bends, run):
            continue
        best[(c, came)] = (bends, run)
        out.setdefault(c, None)
        for w in WAYS:
            if _way(ways, c, w) < 1 or came and w == (-came[0], -came[1]):
                continue
            straight = came is None or w == came
            # straight on as far as one sees; round a corner only the next few
            go, turns = run + 1, bends + (not straight)
            if go <= AROUND or turns == 0 and go <= STRAIGHT or turns == 1 and not straight and go <= STRAIGHT + 1:
                todo.append(((c[0] + w[0], c[1] + w[1]), w, go, turns))
    return list(out)


def _ways(field):
    return np.frombuffer(field).reshape(SIDE, SIDE, 2)


def _cell(x, z, middle):
    return int(np.floor((x - middle[0]) / CELL + 0.5)), int(np.floor((z - middle[2]) / CELL + 0.5))


def _stand(x, y, z, way=(0, 1)):
    """A piece's pose: its +z side turned to `way`, and its 0 at (x, y, z)."""
    s, c = float(way[0]), float(way[1])
    return (c, 0.0, -s, 0.0, 0.0, 1.0, 0.0, 0.0, s, 0.0, c, 0.0, x, y, z, 1.0)


def _gates(ways, sector):
    """A sector's gates: (the cell inside, the way out of it)."""
    a, b = sector[0] * SECTOR, sector[1] * SECTOR
    return [((a + i, b + j), w) for i in range(-HALF, HALF + 1) for j in range(-HALF, HALF + 1) for w in WAYS if _way(ways, (a + i, b + j), w) == 2]


def _ground(x, z, ways, high, middle):
    """The floor under a place, the treads as a slope."""
    at = _cell(x, z, middle)
    dx, dz = x - middle[0] - CELL * at[0], z - middle[2] - CELL * at[1]
    w = (int(np.sign(dx)), 0) if abs(dx) > abs(dz) else (0, int(np.sign(dz)))
    here = float(high[at[0] + EDGE, at[1] + EDGE])
    if any(w) and _way(ways, at, w) > 0:
        there = float(high[at[0] + w[0] + EDGE, at[1] + w[1] + EDGE])
        here += (there - here) * float(np.clip((max(abs(dx), abs(dz)) - LEVEL) / (CELL - 2 * LEVEL), 0.0, 1.0))
    return middle[1] + TREAD * here


def _trail(ways, start, end, sector):
    """The cells from one to the other inside a sector, both included; only the first if there is no way."""
    a, b = sector[0] * SECTOR, sector[1] * SECTOR
    came, todo = {start: None}, [start]
    while todo and end not in came:
        c = todo.pop(0)
        for w in WAYS:
            n = c[0] + w[0], c[1] + w[1]
            if n not in came and abs(n[0] - a) <= HALF and abs(n[1] - b) <= HALF and _way(ways, c, w) > 0:
                came[n] = c
                todo.append(n)
    if end not in came:
        return [start]
    out = [end]
    while came[out[-1]] is not None:
        out.append(came[out[-1]])
    return out[::-1]


def bear(joints, x, y, z, yaw, slope, step, up, pace, size=1.0, down=0.0, limbs=(1.0, 1.0, 1.0, 1.0)):
    """The bear's 14 bodies: trunk, head, then left and right upper arm, forearm, hand, thigh, shin, foot. `joints` is where each hangs
    in the bear as it was made, which looks along +z and stands on 0. It walks as bears do, each hind foot before the fore foot of its side.
    `down`: how far it has fallen on its side. `limbs`: what is left of each, left and right arm, left and right leg; a broken one drags."""
    def tip(a):
        return np.array([[1.0, 0.0, 0.0], [0.0, np.cos(a), np.sin(a)], [0.0, -np.sin(a), np.cos(a)]])

    s, c = np.sin(yaw), np.cos(yaw)
    ground = tip(-slope) @ np.array([[c, 0.0, -s], [0.0, 1.0, 0.0], [s, 0.0, c]])
    wide = 0.34 + 0.22 * pace
    turns, places = [None] * 14, [None] * 14
    sway = 0.03 * np.sin(4 * np.pi * step) * (1 - up)
    turns[0] = tip(-0.85 * up + sway) @ ground
    places[0] = np.array([x, y, z]) + size * joints[0] @ ground

    def hang(k, parent, angle):
        turns[k] = tip(angle) @ turns[parent]
        places[k] = places[parent] + size * (joints[k] - joints[parent]) @ turns[parent]

    hang(1, 0, 0.16 + 0.05 * np.sin(4 * np.pi * step + 1.0) - 0.10 * pace + 0.55 * up)
    for side, (fore, hind) in enumerate(((0.75, 0.50), (0.25, 0.0))):
        f, h = (2 * np.pi * (step + o) for o in (fore, hind))
        lift, rear = max(-np.cos(f), 0.0) * (1 - up), max(-np.cos(h), 0.0) * (1 - up)
        arm, leg = limbs[side], limbs[2 + side]
        lift, rear = lift * arm, rear * leg
        hang(2 + side, 0, wide * np.sin(f) * (1 - up) * arm - (0.95 + 0.25 * side) * up + 0.55 * down)
        hang(4 + side, 2 + side, -0.75 * lift - 0.55 * up - 0.60 * down)
        hang(6 + side, 4 + side, 0.95 * lift + 0.50 * up)
        hang(8 + side, 0, wide * np.sin(h) * (1 - up) * leg - 0.30 * rear + 0.85 * up - 0.45 * down)
        hang(10 + side, 8 + side, 0.80 * rear + 0.60 * down)
        hang(12 + side, 10 + side, -0.55 * rear)
    out = np.zeros((14, 16))
    for k in range(14):
        out[k, :3], out[k, 4:7], out[k, 8:11], out[k, 12:15], out[k, 15] = *(size * turns[k]), places[k], 1.0
    if down:                                                                     # over the edge of its own width, and back to the middle of the way
        a, edge = np.pi / 2 * down * down, np.array([x, y, z]) + size * 0.27 * ground[0]
        roll = ground.T @ np.array([[np.cos(a), -np.sin(a), 0.0], [np.sin(a), np.cos(a), 0.0], [0.0, 0.0, 1.0]]) @ ground
        for row in (0, 4, 8):
            out[:, row:row + 3] = out[:, row:row + 3] @ roll
        out[:, 12:15] = (out[:, 12:15] - edge) @ roll + edge - size * 0.62 * down * ground[0]
    return out


def lay(occupant, ways, high, lure, nexus, mood, bear_joints, set_down, stones):
    """Each piece where it is wanted: `set_down` says what each stands for (its cell, and the side of it), so nothing in sight is ever moved."""
    x, y, z, yaw, _, level = unpack("6d", occupant[:48])
    if not any(occupant[:48]):
        return bytes(set_down), bytes(stones)
    middle, mood, high = unpack("3d", nexus), unpack(f"{MOODS}d", mood), np.frombuffer(high).reshape(SIDE, SIDE)
    at, was = _cell(x, z, middle), np.frombuffer(set_down).reshape(COUNT + 1, 4)
    poses, kept = np.frombuffer(stones).reshape(COUNT, 16).copy(), was.copy()
    floor = lambda c: middle[1] + TREAD * float(high[c[0] + EDGE, c[1] + EDGE])                                                      # noqa: E731
    spot = lambda c: (middle[0] + CELL * c[0], middle[2] + CELL * c[1])                                                            # noqa: E731
    mark = (*at, mood[TURN], 1.0)
    if tuple(was[COUNT]) != mark:
        ways, lure = _ways(ways), np.frombuffer(lure).reshape(SIDE, SIDE)
        wanted, linked = {name: {} for name, _ in PIECES[:STANDS]}, set()
        for c in sight(ways, at):
            (px, pz), py, h = spot(c), floor(c), int(high[c[0] + EDGE, c[1] + EDGE])
            up_, came = _shaft(ways, c)
            wanted[up_ or "node"][(*c, 4)] = _stand(px, py, pz, WAYS[(came + 2) % 4] if up_ else (0, 1))
            sides = [_way(ways, c, w) for w in WAYS]
            for k, (w, open_) in enumerate(zip(WAYS, sides)):
                n = c[0] + w[0], c[1] + w[1]
                if open_ == 0:
                    # a web's last cells close to a crack straight before whoever came in
                    tight = h <= WEB and sides.count(0) == 3 and sides[(k + 2) % 4] != 0 and not up_
                    wanted["pinch" if tight else "plug"][(*c, k)] = _stand(px, py, pz, w)
                    if not tight and not up_ and lure[c[0] + EDGE, c[1] + EDGE] and k == next(m for m in range(4) if sides[m] == 0):
                        wanted["torch"][(*c, k)] = _stand(px, py, pz, w)
                elif open_ > 0 and frozenset((c, n)) not in linked:
                    linked.add(frozenset((c, n)))
                    up = int(high[n[0] + EDGE, n[1] + EDGE]) - h
                    low, way, side = (c, w, k) if up > 0 or up == 0 and sum(w) > 0 else (n, (-w[0], -w[1]), (k + 2) % 4)
                    wanted[f"link {abs(up)}"][(*low, side)] = _stand(spot(low)[0], floor(low), spot(low)[1], way)
        for name, count in PIECES[:STANDS]:
            first, want = FIRST[name], wanted[name]
            keys = dict(list(want.items())[:count])
            stays = {tuple(int(v) for v in kept[k, :3]): k for k in range(first, first + count) if kept[k, 3]}
            free = [k for k in range(first, first + count) if not kept[k, 3] or tuple(int(v) for v in kept[k, :3]) not in keys]
            for k in free:
                kept[k], poses[k] = 0.0, _stand(0.0, AWAY, 0.0)
            for key, pose in keys.items():
                if key not in stays:
                    k = free.pop(0)
                    kept[k], poses[k] = (*key, 1.0), pose
        kept[COUNT] = mark
        # where water runs down a wall: in what is being flooded, about whoever is there
        falls = {}
        if mood[DOOM] == FLOOD and mood[PHASE]:
            drowning = int(mood[AT_A]), int(mood[AT_B])
            falls = {key: pose for key, pose in wanted["plug"].items() if sector_of(*key[:2]) == drowning}
        keys = list(falls)[:8]
        first = FIRST["pour"]
        free = [k for k in range(first, first + 8) if not kept[k, 3] or tuple(int(v) for v in kept[k, :3]) not in keys]
        runs = {tuple(int(v) for v in kept[k, :3]) for k in range(first, first + 8) if k not in free}
        for k in free:
            kept[k] = 0.0
        for n, key in enumerate(key for key in keys if key not in runs):
            kept[free[n]] = *key, 1.0 + mood[POUR] + (n + 0.3) * POURS / (1.0 + mood[POUR] / 8.0)
        gates = _gates(ways, (int(mood[AT_A]), int(mood[AT_B]))) if mood[PHASE] else []
        for k in range(4):
            g = FIRST["slab"] + k
            kept[g] = 0.0
            if k < len(gates):
                (c, w) = gates[k]
                n = c[0] + w[0], c[1] + w[1]
                kept[g] = *c, WAYS.index(w), 1.0 + max(high[c[0] + EDGE, c[1] + EDGE], high[n[0] + EDGE, n[1] + EDGE])* TREAD - high[c[0] + EDGE, c[1] + EDGE] * TREAD
    for k in range(FIRST["slab"], FIRST["slab"] + 4):
        i, j, side, lift = kept[k]
        if lift:
            c = int(i), int(j)
            poses[k] = _stand(*spot(c)[:1], floor(c) + lift - 1.0 + (1.0 - mood[SHUT]) * 2.2, spot(c)[1], WAYS[int(side)])
        else:
            poses[k] = _stand(0.0, AWAY, 0.0)
    for k in range(12):                                                          # the ceiling, stone after stone, on whoever is under it
        fell = mood[CLOCK] - 2.5 - 0.35 * k if mood[DOOM] == CAVE_IN and mood[PHASE] >= TRAPPED else 0.0
        r = FIRST["rock"] + k
        poses[r] = _stand(0.0, AWAY, 0.0)
        if fell > 0.0:
            ring, turn = (0.55, 0.45, 0.20)[k // 5], 2.4 * k
            rest = (0.28, 0.82, 1.35)[k // 5]
            px, pz = mood[TOMB_X] + ring * np.cos(turn), mood[TOMB_Z] + ring * np.sin(turn)
            poses[r] = _stand(px, max(mood[TOMB_Y] + 2.3 - 4.9 * fell * fell, mood[TOMB_Y] + rest), pz, WAYS[k % 4])
    w = FIRST["water"]
    poses[w] = _stand(0.0, AWAY, 0.0)
    if mood[DOOM] == FLOOD:
        px, pz = spot((mood[AT_A] * SECTOR, mood[AT_B] * SECTOR))
        poses[w] = _stand(px, middle[1] + mood[WATER], pz)
    for k in range(FIRST["pour"], FIRST["pour"] + 8):
        i, j, side, start = kept[k]
        fell = FALLS * (mood[POUR] - start + 1.0) if start else 0.0
        c = int(i), int(j)
        down = TOP - fell if fell < TOP else -((fell - TOP) % LAP)
        poses[k] = _stand(spot(c)[0], floor(c) + down, spot(c)[1], WAYS[int(side)]) if fell > 0.0 else _stand(0.0, AWAY, 0.0)
    b = FIRST["bear"]
    poses[b:b + 14] = _stand(0.0, AWAY, 0.0)
    if mood[DOWN] or mood[DOOM] == BEAR and mood[PHASE] >= TRAPPED:
        turn, ways = mood[BEAR_YAW], _ways(ways)
        fore, back = (_ground(mood[BEAR_X] + d * np.sin(turn), mood[BEAR_Z] + d * np.cos(turn), ways, high, middle) for d in (0.38, -0.38))
        poses[b:b + 14] = bear(np.frombuffer(bear_joints).reshape(14, 3), mood[BEAR_X], (fore + back) / 2, mood[BEAR_Z], turn,
                               float(np.arctan2(fore - back, 0.76)), mood[BEAR_STEP], mood[BEAR_UP], mood[BEAR_PACE], HUGE, mood[DOWN], mood[LIMBS:LIMBS + 4])
    # the lantern goes with the hand, which holds it out of the water as long as it can, and sinks out of sight as its flame dies
    c, s = np.cos(yaw), np.sin(yaw)
    wet = middle[1] + mood[WATER] - y if mood[DOOM] == FLOOD else -9.0
    drowned, held = wet > -0.04, min(max(wet + 0.55, 0.0), 0.36)
    lit = mood[DARK] < 0.5 and not drowned
    poses[FIRST["lantern"]] = (c, 0.0, s, 0.0, 0.0, 1.0, 0.0, 0.0, -s, 0.0, c, 0.0, x, y + held - 1.5 * mood[DARK] if lit else AWAY, z, 1.0)
    return kept.tobytes(), poses.tobytes()


def hold(occupant, ways, high, nexus, mood):
    """What about somebody holds whoever is not on the ground, as walker_hold (hub_rows) reads it: the water that is coming up where they
    are, and the ladder or the rope of the shaft over them."""
    out = np.zeros((6, 11))
    if not any(occupant[:48]):
        return out.tobytes()
    (x, _, z, yaw), middle, mood = unpack("4d", occupant[:32]), unpack("3d", nexus), unpack(f"{MOODS}d", mood)
    at = _cell(x, z, middle)
    if max(abs(at[0]), abs(at[1])) > EDGE:
        return out.tobytes()
    ways, high = _ways(ways), np.frombuffer(high).reshape(SIDE, SIDE)
    up_, came = _shaft(ways, at)
    floor = middle[1] + TREAD * float(high[at[0] + EDGE, at[1] + EDGE])
    under = (SHAFT if up_ else CEILING) - 1.75
    px, pz = middle[0] + CELL * at[0], middle[2] + CELL * at[1]
    if mood[DOOM] == FLOOD and sector_of(*at) == (mood[AT_A], mood[AT_B]):
        ground = _ground(x, z, ways, high, middle)
        out[0] = 1.0, 0.0, x - 9.0, ground, z - 9.0, x + 9.0, middle[1] + mood[WATER], z + 9.0, 0.0, 0.0, max(ground, floor) + under
    if up_:
        w = WAYS[(came + 2) % 4] if up_ == "ladder" else (0, 0)
        # off the wall, where a push still is one; and an arm's length from a rope, whichever way they look at it
        px, pz = (px + 0.20 * w[0], pz + 0.20 * w[1]) if up_ == "ladder" else (px - 0.30 * np.cos(yaw), pz - 0.30 * np.sin(yaw))
        wide = 0.33 if up_ == "ladder" else 0.60
        out[1] = 0.0, 1.0, px - wide, floor, pz - wide, px + wide, floor + SHAFT, pz + wide, *w, floor + under - 0.15
    return out.tobytes()


def _hunt(state, ways, place, sector, at, x, z, dt):
    """The bear's next moment: after them from cell to cell, and at a run down a way it sees them in. True when it has them."""
    bx, bz, to = state[BEAR_X], state[BEAR_Z], (int(state[BEAR_I]), int(state[BEAR_J]))
    gx, gz = place[0] + CELL * to[0], place[2] + CELL * to[1]
    away = float(np.hypot(x - bx, z - bz))
    trail = _trail(ways, to, at, sector)
    straight = len({c[0] for c in trail}) == 1 or len({c[1] for c in trail}) == 1
    if np.hypot(gx - bx, gz - bz) < 0.12 and len(trail) > 1:
        to = trail[1]
        state[BEAR_I], state[BEAR_J] = to
        gx, gz = place[0] + CELL * to[0], place[2] + CELL * to[1]
    elif len(trail) == 1 and to == at:
        gx, gz = x, z
    pace = CHARGE if straight and trail[-1] == at else PROWL
    state[BEAR_PACE] += float(np.clip((pace - PROWL) / (CHARGE - PROWL) - state[BEAR_PACE], -dt / 0.6, dt / 0.6))
    fore, hind = (state[LIMBS] + state[LIMBS + 1]) / 2, (state[LIMBS + 2] + state[LIMBS + 3]) / 2
    speed = (PROWL + (CHARGE - PROWL) * state[BEAR_PACE] + 0.01 * state[CLOCK]) * min(1.2 * fore, 1.0) * min(0.1 + 0.9 * hind, 1.0)
    if state[FLINCH] > 0.0:                                                      # it has just been hit
        speed *= 0.15
    far = float(np.hypot(gx - bx, gz - bz))
    if far > 1e-6:
        turn = float(np.arctan2(gx - bx, gz - bz))
        off = (turn - state[BEAR_YAW] + np.pi) % (2 * np.pi) - np.pi
        state[BEAR_YAW] += float(np.clip(off, -4.5 * dt, 4.5 * dt))
        go = min(speed * dt * max(0.25, float(np.cos(off))), far)
        state[BEAR_X], state[BEAR_Z] = bx + go * (gx - bx) / far, bz + go * (gz - bz) / far
        state[BEAR_STEP] += go / (HUGE * (0.95 + 0.75 * state[BEAR_PACE]))
    return trail[-1] == at and away < REACHES and fore > 0.05 and state[BEAR_UP] < 0.05


def mind(occupant, occupant_came, elapsed, high, nexus, life, ways, mood, home):
    """What the labyrinth does. It is a puzzle until somebody comes to its heart; from then on it changes wherever nobody can see: the
    stones come down in a sector's gates, it is grown anew, and they go up again. A stone moves only while nobody can see it. Now and then
    the sector is the one somebody is in. Deep down the water runs down its walls and comes up in it; higher up the ceiling comes down, or
    a bear is in there with them. Then the light goes out, and they stand in the nexus (`back`, a WalkEdit). The bear can be shot: `life`
    is what that did to it, and when it lies still the stones go up again. `quarry` is which animal there is to hit, the
    first of its bodies, how large it is and where it stands."""
    nothing = 0.0, bytes(144), bytes(48)
    state, place, dt = list(unpack(f"{MOODS}d", mood)), unpack("3d", nexus), min(elapsed, 0.1)
    if not any(occupant[:48]):
        return *nothing, bytes(ways), bytes(mood), bytes(home)
    x, y, z, yaw, pitch, _, _, foot = unpack("8d", occupant[:64])
    if not any(home):
        home = pack("6d", x, y, z, yaw, pitch, y - foot)
    at = _cell(x, z, place)
    inside_ = max(abs(at[0]), abs(at[1])) > HALF and max(abs(at[0]), abs(at[1])) <= EDGE
    state[BEEN] = state[BEEN] + dt if inside_ else 0.0
    if at == HEART:
        state[EVIL] = 1.0
    if not state[EVIL]:
        return *nothing, bytes(ways), pack(f"{MOODS}d", *state), bytes(home)
    plan_, tall = np.frombuffer(ways).reshape(SIDE, SIDE, 2), np.frombuffer(high).reshape(SIDE, SIDE)
    here, chosen = sector_of(*at), (int(state[AT_A]), int(state[AT_B]))
    state[CLOCK] += dt
    grow = False
    if state[PHASE] == REST:
        if at == HEART or state[CLOCK] > PAUSE:
            if state[DOWN] and _cell(state[BEAR_X], state[BEAR_Z], place) not in sight(plan_, at):
                state[DOWN] = 0.0
            seen = {sector_of(*c) for c in sight(plan_, at)}
            rng = np.random.default_rng((SEED, 5, int(state[TURN])))
            far = [(a, b) for a in range(-REACH, REACH + 1) for b in range(-REACH, REACH + 1) if (a, b) != (0, 0) and (a, b) not in seen]
            # the ones about them first: a change nobody ever comes by is none
            far.sort(key=lambda c: (c[0] - here[0]) ** 2 + (c[1] - here[1]) ** 2 + 6 * rng.random())
            state[OWED] += 1
            caught = inside_ and (at == HEART or state[BEEN] > PATIENCE and state[OWED] >= 3 and rng.random() < 0.5)
            chosen = here if caught else far[0]
            state[PHASE], state[CLOCK], state[SHUT], state[AT_A], state[AT_B] = CLOSING, 0.0, 0.0, *chosen
            state[TURN] += 1
            state[DOOM] = 0.0
            if caught:
                a, b = (c * SECTOR + EDGE for c in chosen)
                lot = tall[a - HALF:a + HALF + 1, b - HALF:b + HALF + 1]
                state[DOOM] = FLOOD if tall[at[0] + EDGE, at[1] + EDGE] <= DEEP or at == HEART else (BEAR, CAVE_IN)[int(state[TURN]) // 3 % 2]
                state[WATER], state[OWED], state[POUR] = TREAD * float(lot.min()) - 0.15, 0.0, 0.0
    elif state[PHASE] in (CLOSING, OPENING):
        seen = set(sight(plan_, at))
        shown = any(c in seen or (c[0] + w[0], c[1] + w[1]) in seen for c, w in _gates(plan_, chosen)) and at != HEART
        doomed, closing = state[DOOM] != 0.0, state[PHASE] == CLOSING
        if doomed and closing and here != chosen:                                # they got out in time
            state[PHASE], state[DOOM] = OPENING, 0.0
        elif closing and shown and state[CLOCK] > WATCHED and not 0.0 < state[SHUT] < 1.0:
            state[PHASE], state[DOOM], state[OWED] = OPENING, 0.0, 3.0 * doomed
        elif not shown and (doomed or here != chosen):
            state[SHUT] = min(max(state[SHUT] + (dt if closing else -dt) / SLOW, 0.0), 1.0)
        if doomed and closing and not shown and state[DOOM] == FLOOD:
            state[WATER] += SWELL * dt
            state[POUR] += dt
        if closing and state[SHUT] == 1.0 and state[PHASE] == CLOSING:
            state[PHASE], state[CLOCK], grow = TRAPPED if doomed else OPENING, 0.0, not doomed
            state[TOMB_X], state[TOMB_Y], state[TOMB_Z] = x, foot, z
            if doomed:                                                           # the bear was in the farthest corner all along
                seen, a, b = set(sight(plan_, at)), *(c * SECTOR for c in chosen)
                lot = [(a + i, b + j) for i in range(-HALF, HALF + 1) for j in range(-HALF, HALF + 1)]
                lair = max(lot, key=lambda c: (c not in seen, len(_trail(plan_, at, c, chosen)), c))
                state[BEAR_X], state[BEAR_Z], state[BEAR_I], state[BEAR_J] = place[0] + CELL * lair[0], place[2] + CELL * lair[1], *lair
                state[BEAR_YAW] = state[BEAR_STEP] = state[BEAR_UP] = state[BEAR_PACE] = 0.0
                state[NUMBER] += 1
                state[DOWN:LIMBS + 4] = 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0
        elif state[PHASE] == OPENING and state[SHUT] == 0.0:
            state[PHASE], state[CLOCK], state[DOOM] = REST, 0.0, 0.0
            state[TURN] += 1
    elif state[PHASE] == TRAPPED:
        if state[DOOM] == FLOOD:
            state[WATER] += RISE * dt
            state[POUR] += dt
            over = place[1] + state[WATER] > y + 0.05
        elif state[DOOM] == BEAR:
            number, *limbs, awake, _, hits = unpack("8d", life)
            over, state[FLINCH] = False, max(state[FLINCH] - dt, 0.0)
            if number == state[NUMBER]:
                state[LIMBS:LIMBS + 4] = limbs
                if hits > state[HITS]:
                    state[HITS], state[FLINCH] = hits, 0.7
            if number == state[NUMBER] and not awake:
                state[DOWN], state[LAIN] = min(state[DOWN] + dt / 1.1, 1.0), state[LAIN] + dt
                if state[LAIN] > LAID:
                    state[PHASE], state[CLOCK] = OPENING, 0.0
            else:
                state[DOWN], state[LAIN] = max(state[DOWN] - dt / 2.5, 0.0), 0.0
                # up a shaft it does not reach them: it comes in before the ladder, and waits there looking up, on its hind legs while it has them
                lifted = foot - place[1] - TREAD * float(tall[at[0] + EDGE, at[1] + EDGE]) > 2.2
                in_ = WAYS[_shaft(plan_, at)[1]] if lifted else (0, 0)
                under = (place[0] + CELL * at[0] + 0.65 * in_[0], place[2] + CELL * at[1] + 0.65 * in_[1]) if lifted else (x, z)
                up = lifted and np.hypot(under[0] - state[BEAR_X], under[1] - state[BEAR_Z]) < 0.15
                rears = up and min(state[LIMBS + 2:LIMBS + 4]) > 0.5
                state[BEAR_UP] = min(max(state[BEAR_UP] + (dt if rears else -dt) / 0.8, 0.0), 1.0)
                if up:
                    turn = (float(np.arctan2(x - state[BEAR_X], z - state[BEAR_Z])) - state[BEAR_YAW] + np.pi) % (2 * np.pi) - np.pi
                    state[BEAR_YAW] += float(np.clip(turn, -4.5 * dt, 4.5 * dt))
                elif state[CLOCK] > DREAD and not state[DOWN]:
                    over = _hunt(state, plan_, place, chosen, at, *under, dt) and not lifted
        else:
            over = state[CLOCK] > 7.5
            if state[CLOCK] < 2.4:
                state[TOMB_X], state[TOMB_Y], state[TOMB_Z] = x, foot, z
        if over:
            state[PHASE], state[CLOCK] = DYING, 2.5 + 0.35 * 12 + 1.0
    else:
        state[DARK] = min(state[DARK] + dt / FADE, 1.0)
        state[BEAR_UP] = min(state[BEAR_UP] + dt / 0.8, 1.0)
        if state[DOOM] == BEAR:                                                  # it stands over them, and whoever walks at it drives it back no nearer
            ahead = np.array([x - state[BEAR_X], z - state[BEAR_Z]])
            near = max(float(np.hypot(*ahead)), 1e-6)
            turn = (float(np.arctan2(*ahead)) - state[BEAR_YAW] + np.pi) % (2 * np.pi) - np.pi
            state[BEAR_YAW] += float(np.clip(turn, -4.5 * dt, 4.5 * dt))
            if near < REACHES - 0.25:
                state[BEAR_X], state[BEAR_Z] = (float(v) for v in np.array([x, z]) - ahead / near * (REACHES - 0.25))
        state[POUR] += dt
        if state[DARK] == 1.0:
            state[PHASE], state[CLOCK], state[DARK], state[DOOM], state[BEEN], grow = OPENING, 0.0, 0.0, 0.0, 0.0, True
            nothing = 1.0, pack("<Iiii16d", 2, -1, 0, 0, *unpack("6d", home), *(0.0,) * 10), bytes(48)
    if grow:
        plan_ = plan_.copy()
        a, b = (c * SECTOR for c in chosen)
        for i in range(a - HALF, a + HALF + 1):
            for j in range(b - HALF, b + HALF + 1):
                for k, side in ((0, i < a + HALF), (1, j < b + HALF)):
                    if side:
                        plan_[i + EDGE, j + EDGE, k] = 0.0
        state[TURN] += 1
        for way in inside(SEED, chosen, int(state[TURN]), tall[a + EDGE, b + EDGE] <= WEB):
            c, n = sorted(way)
            plan_[c[0] + EDGE, c[1] + EDGE, int(n[0] == c[0])] = 1.0
        ways = plan_.tobytes()
    if state[DOWN] or state[DOOM] == BEAR and state[PHASE] >= TRAPPED:
        nothing = *nothing[:2], pack("6d", state[NUMBER], FIRST["bear"], HUGE, state[BEAR_X], _ground(state[BEAR_X], state[BEAR_Z], _ways(ways), tall, place), state[BEAR_Z])
    return *nothing, bytes(ways), pack(f"{MOODS}d", *state), bytes(home)


def constants(middle=(0.0, 0.0, 0.0), joints=None):
    """The machine's ROM, and how its fields start. `joints` is where the bear's bodies hang (labyrinth_stone.bear_joints)."""
    first = plan(SEED)
    return {"high": first.high.astype(float), "lure": lures(first, HEART), "bear_joints": np.zeros((14, 3)) if joints is None else np.asarray(joints, float), "nexus": np.asarray(middle, float).reshape(1, 3), "ways": told(first),
            "mood": np.zeros((1, MOODS)), "set_down": np.zeros((COUNT + 1, 4)), "stones": np.array([_stand(0.0, AWAY, 0.0)] * COUNT), "home": np.zeros((1, 6)), "life": np.zeros((1, 8))}
