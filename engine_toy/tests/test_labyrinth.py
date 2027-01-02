"""The labyrinth keeps its promises: always a way, never by a hand on the wall, and nobody ever sees it change."""
from collections import deque
from struct import pack

import numpy as np
import pytest

import labyrinth as lab
import labyrinth_stone as stone

AT = (-6.7, 0.0, 9.38)


@pytest.fixture(scope="module")
def plan():
    return lab.plan(lab.SEED)


def test_every_cell_has_a_way_from_every_hallway(plan):
    cells = (lab.SIDE ** 2) - lab.SECTOR ** 2
    assert all(len(lab.steps(plan, hall)) == cells for hall in lab.HALLS)


def test_no_hand_on_a_wall_comes_to_the_heart(plan):
    assert lab.goal(plan) == lab.HEART
    assert not any(lab.HEART in lab.hand(plan, hall, side) for hall in lab.HALLS for side in (1, -1))


def test_people_do_not_find_it_soon(plan):
    rng = np.random.default_rng(1)
    assert sum(lab.people(plan, lab.HEART, rng, 3000) == 3000 for _ in range(8)) >= 7


def test_a_sector_grown_anew_changes_alone_and_keeps_every_way_open(plan):
    other = lab.plan(lab.SEED, {(2, -1): 7, (-3, 3): 2})
    assert other.gates == plan.gates and other.ways != plan.ways
    for way in other.ways ^ plan.ways:
        assert {lab.sector_of(*c) for c in way} <= {(2, -1), (-3, 3)}
    assert len(lab.steps(other, lab.HALLS[0])) == len(lab.steps(plan, lab.HALLS[0]))


def test_no_way_is_steeper_than_its_stair(plan):
    assert all(abs(plan.floor(a) - plan.floor(b)) <= lab.STEEP for a, b in map(tuple, plan.ways))
    assert all(plan.floor(h) == 0 for h in lab.HALLS)
    assert lab.TREAD < 0.202                                     # WalkWorld::step_height


def test_a_walker_has_room_on_every_piece():
    body, head, step = 0.25, 1.65 + 0.25, lab.TREAD
    for k in range(lab.STEEP + 1):
        boxes = stone.solids(f"link {k}")
        for z in np.linspace(-0.2, lab.CELL + 0.2, 60):
            on = [hi[1] for lo, hi in [*boxes, *stone.solids("node"), *(((lo[0], lo[1] + k * step, lo[2] + lab.CELL), (hi[0], hi[1] + k * step, hi[2] + lab.CELL)) for lo, hi in stone.solids("node"))]
                  if lo[0] <= 0 <= hi[0] and lo[2] - body < z < hi[2] + body and hi[1] <= k * step + 1e-9]
            over = [lo[1] for lo, hi in boxes if lo[0] <= 0 <= hi[0] and lo[2] - body < z < hi[2] + body and lo[1] > 1.0]
            assert on and all(roof - max(on) > head - step for roof in over)
        assert stone.width(k) > body


class Visit:
    """A visitor who walks the labyrinth at random, and the two chips about them."""

    def __init__(self, seed, evil):
        self.rng, self.rom = np.random.default_rng(seed), {k: np.asarray(v, float) for k, v in lab.constants(AT).items()}
        self.life, self.quarry = bytes(64), bytes(48)
        self.state = {k: self.rom[k].tobytes() for k in ("ways", "mood", "home", "set_down", "stones")}
        if evil:
            mood = self.rom["mood"].copy()
            mood[0, lab.EVIL] = 1
            self.state["mood"] = mood.tobytes()
        self.home()
        self.woke, self.graves = 0, set()

    def home(self):
        self.at, self.next, self.way = np.array([AT[0], AT[2]]), None, None

    @property
    def ways(self):
        return np.frombuffer(self.state["ways"]).reshape(lab.SIDE, lab.SIDE, 2)

    @property
    def mood(self):
        return np.frombuffer(self.state["mood"])

    def cell(self):
        return lab._cell(self.at[0], self.at[1], AT)

    def step(self, dt):
        cell, high = self.cell(), self.rom["high"]
        near = max(map(abs, cell)) <= lab.HALF
        if self.next is None:
            shut = []
            if self.mood[lab.PHASE] and self.mood[lab.SHUT] > 0.3:
                shut = [{c, (c[0] + w[0], c[1] + w[1])} for c, w in lab._gates(self.ways, (int(self.mood[lab.AT_A]), int(self.mood[lab.AT_B])))]
            free = [w for w in lab.WAYS if lab._way(self.ways, cell, w) > 0 and {cell, (cell[0] + w[0], cell[1] + w[1])} not in shut] if not near else []
            on = [w for w in free if self.way is None or w != (-self.way[0], -self.way[1])] or free
            if near:
                self.next = lab.HALLS[self.rng.integers(4)]
            elif on:
                self.way = on[self.rng.integers(len(on))]
                self.next = cell[0] + self.way[0], cell[1] + self.way[1]
        if self.next is not None:
            to = np.array([AT[0] + lab.CELL * self.next[0], AT[2] + lab.CELL * self.next[1]]) - self.at
            far = float(np.linalg.norm(to))
            self.at = self.at + to / max(far, 1e-9) * min(2.6 * dt, far)
            self.next = None if far < 2.6 * dt else self.next
        cell = self.cell()
        foot = 0.0 if max(map(abs, cell)) <= lab.HALF else lab.TREAD * high[cell[0] + lab.EDGE, cell[1] + lab.EDGE]
        told, rom, s = pack("10d", self.at[0], foot + 1.65, self.at[1], 0.3, 0, 0, 0, foot, 0, 0), {k: v.tobytes() for k, v in self.rom.items()}, self.state
        taken, back, self.quarry, s["ways"], s["mood"], s["home"] = lab.mind(told, 1.0, dt, rom["high"], rom["nexus"], self.life, s["ways"], s["mood"], s["home"])
        s["set_down"], s["stones"] = lab.lay(told, s["ways"], rom["high"], rom["lure"], rom["nexus"], s["mood"], rom["bear_joints"], s["set_down"], s["stones"])
        if self.mood[lab.PHASE] == lab.TRAPPED:
            self.graves.add(int(self.mood[lab.DOOM]))
        return taken, back


KINDS = np.repeat([name for name, _ in lab.PIECES], [count for _, count in lab.PIECES])


@pytest.mark.parametrize("seed, evil", ((1, False), (2, True), (4, True)))
def test_nothing_in_sight_is_ever_seen_to_change(seed, evil):
    visit, seen = Visit(seed, evil), deque(maxlen=2)
    fixed = np.array([k.startswith(("node", "plug", "link", "pinch")) for k in KINDS])
    for _ in range(600 * 20):
        before = np.frombuffer(visit.state["stones"]).reshape(-1, 16)
        taken, _ = visit.step(1 / 20)
        after = np.frombuffer(visit.state["stones"]).reshape(-1, 16)
        seen.append(set(lab.sight(visit.ways, visit.cell())))
        if taken:
            visit.woke += 1
            visit.home()
            seen.clear()
        elif len(seen) == 2:
            for k in np.flatnonzero((before != after).any(axis=1) & fixed):
                if before[k, 13] > -100:
                    assert lab._cell(before[k, 12], before[k, 14], AT) not in seen[0] & seen[1], KINDS[k]
    assert (visit.woke > 0) == evil


def test_the_deep_floods_and_higher_up_the_ceiling_or_the_bear_comes():
    graves = set()
    for seed in range(6):
        visit = Visit(seed, True)
        for _ in range(900 * 10):
            if visit.step(1 / 10)[0]:
                visit.home()
        graves |= visit.graves
    assert graves == {lab.FLOOD, lab.CAVE_IN, lab.BEAR}


@pytest.mark.parametrize("cell", ((2, -7), (0, 5), (-7, 2), (7, -8)))
def test_standing_still_does_not_stop_the_labyrinth(cell):
    """Whoever stands at a crossing sees the stones it wants to let down: it waits, and then goes on elsewhere."""
    visit = Visit(3, True)
    visit.at = np.array([AT[0] + lab.CELL * cell[0], AT[2] + lab.CELL * cell[1]])
    here, turns = visit.at.copy(), [0.0]
    for k in range(260 * 10):
        visit.at, visit.next, visit.way = here.copy(), cell, None
        taken, _ = visit.step(1 / 10)
        if taken:
            return
        if k % 600 == 599:
            turns.append(visit.mood[lab.TURN])
    assert np.diff(turns).min() > 0, turns


def test_the_bear_goes_by_the_ways_there_are_and_stands_on_its_feet():
    met = 0
    for seed in range(6):
        visit = Visit(seed, True)
        for _ in range(900 * 10):
            taken, _ = visit.step(1 / 10)
            m = visit.mood
            if m[lab.DOOM] == lab.BEAR and m[lab.PHASE] == lab.TRAPPED:
                met += 1
                cell, x, z = lab._cell(m[lab.BEAR_X], m[lab.BEAR_Z], AT), m[lab.BEAR_X], m[lab.BEAR_Z]
                assert lab.sector_of(*cell) == (m[lab.AT_A], m[lab.AT_B])
                off = np.array([x - AT[0], z - AT[2]]) - lab.CELL * np.array(cell)
                assert np.abs(off).min() < 0.5 and (np.abs(off).max() < lab.LEVEL or lab._way(visit.ways, cell, tuple(int(np.sign(v)) if abs(v) == np.abs(off).max() else 0 for v in off)) > 0)
            if taken:
                visit.home()
    assert met > 10 * lab.DREAD


@pytest.mark.parametrize("k", range(lab.STEEP + 1))
def test_a_way_can_be_walked_up_and_down(k):
    """A body as WalkWorld has it: 0.48 m wide and 1.80 m tall, on the highest tread under any of it, and what it steps up is a step."""
    import labyrinth_stone as stone

    at = lambda low, high, y, z: ((low[0], low[1] + y, low[2] + z), (high[0], high[1] + y, high[2] + z))                           # noqa: E731
    solid = [*stone.solids(f"link {k}"), *stone.solids("node"), *(at(*box, k * lab.TREAD, lab.CELL) for box in stone.solids("node"))]
    under = [(b, t) for b, t in solid if b[1] < 0 and t[1] <= k * lab.TREAD + 1e-9]
    feet = []
    for z in np.arange(0.0, lab.CELL, 0.01):
        meets = lambda box: box[0][2] < z + 0.24 and box[1][2] > z - 0.24 and box[0][0] < 0.24 and box[1][0] > -0.24       # noqa: E731, B023
        foot = max(t[1] for b, t in under if meets((b, t)))
        feet.append(foot)
        assert not [1 for b, t in solid if meets((b, t)) and b[1] < foot + 1.80 and t[1] > foot + 1e-6], z
    assert np.diff(feet).min() >= 0 and np.diff(feet).max() < 0.202 and feet[-1] == pytest.approx(k * lab.TREAD)


def test_the_bears_bodies_hang_together():
    import labyrinth_stone as stone

    joints = stone.bear_joints()
    for step, up, pace in ((0.0, 0.0, 0.0), (0.3, 0.0, 1.0), (0.6, 0.5, 0.0), (0.0, 1.0, 0.0)):
        poses, low, high = lab.bear(joints, 0, 0, 0, 0, 0, step, up, pace, lab.HUGE).reshape(14, 4, 4), 9.0, 0.0
        for k in range(14):
            for corners, _ in stone.meshes("bear", k).values():
                y = corners @ poses[k][:3, 1] + poses[k][3, 1]
                low, high = min(low, y.min()), max(high, y.max())
        assert -0.06 < low < 0.12 and high < stone.TALL
    assert lab.LEVEL == stone.H


def test_whoever_gets_to_the_heart_is_taken():
    visit = Visit(1, False)
    spot = np.array([AT[0] + lab.CELL * lab.HEART[0], AT[2] + lab.CELL * lab.HEART[1]])
    visit.step(1 / 20)
    for _ in range(20 * 120):
        visit.at, visit.next = spot.copy(), None
        taken, back = visit.step(1 / 20)
        if taken:
            assert np.frombuffer(back[16:], float)[:3] == pytest.approx((AT[0], 1.65, AT[2]), abs=0.2)
            return
    raise AssertionError("The heart let somebody stay")


def test_its_programs_load_as_rows_do():
    """A Python row runs its module's text in a module of its own, which is not among sys.modules."""
    from pathlib import Path

    alone = {"__name__": "a row"}
    exec(compile(Path(lab.__file__).read_text(encoding="utf-8"), "labyrinth.py", "exec"), alone)      # noqa: S102
    assert alone["COUNT"] == lab.COUNT


def _mood(**numbers):
    mood = np.zeros(lab.MOODS)
    for name, v in numbers.items():
        mood[getattr(lab, name)] = v
    return mood.tobytes()


def test_some_ends_have_a_shaft_over_them_and_it_holds_who_climbs():
    plan_ = lab.plan(lab.SEED)
    ways, high, nexus = lab.told(plan_), plan_.high.astype(float), np.zeros(3)
    found = {}
    for at in lab.steps(plan_, lab.HALLS[0]):
        kind, came = lab._shaft(ways, at)
        if kind:
            found.setdefault(kind, []).append((at, came))
    assert {k: len(v) > 4 for k, v in found.items()} == {"ladder": True, "rope": True}
    for kind, [(at, came), *_] in found.items():
        assert plan_.out(at) == [(at[0] + lab.WAYS[came][0], at[1] + lab.WAYS[came][1])] and at != lab.HEART
        floor = lab.TREAD * plan_.floor(at)
        told = np.array([lab.CELL * at[0], floor + 1.65, lab.CELL * at[1], 0, 0, 0, 0, floor, 0, 0], float)
        water, climb, *rest = np.frombuffer(lab.hold(told.tobytes(), ways.tobytes(), high.tobytes(), nexus.tobytes(), _mood())).reshape(6, 11)
        assert not water.any() and not np.any(rest) and climb[1] == 1 and climb[3] == pytest.approx(floor) and climb[10] < floor + lab.SHAFT - 1.7
        assert tuple(climb[8:10]) == ((-lab.WAYS[came][0], -lab.WAYS[came][1]) if kind == "ladder" else (0, 0))


def test_the_water_that_comes_up_holds_them_only_in_its_sector():
    plan_ = lab.plan(lab.SEED)
    ways, high, nexus = lab.told(plan_), plan_.high.astype(float), np.zeros(3)
    a, b = lab.sector_of(*lab.HEART)
    floor = lab.TREAD * plan_.floor(lab.HEART)
    told = np.array([lab.CELL * lab.HEART[0], floor + 1.65, lab.CELL * lab.HEART[1], 0, 0, 0, 0, floor, 0, 0], float).tobytes()
    for sector, there in (((a, b), 1.0), ((a + 1, b), 0.0)):
        mood = _mood(DOOM=lab.FLOOD, AT_A=sector[0], AT_B=sector[1], WATER=floor + 1.5, PHASE=lab.TRAPPED)
        water = np.frombuffer(lab.hold(told, ways.tobytes(), high.tobytes(), nexus.tobytes(), mood)).reshape(6, 11)[0]
        assert water[0] == there and (not there or water[6] == pytest.approx(floor + 1.5) and water[10] == pytest.approx(floor + lab.CEILING - 1.75))


def test_the_bear_comes_in_under_who_is_up_a_ladder_and_looks_up_at_them():
    visit = Visit(1, True)
    plan_ = lab.plan(lab.SEED)
    cell, came = next((c, lab._shaft(visit.ways, c)[1]) for c in lab.steps(plan_, lab.HALLS[0])
                      if lab._shaft(visit.ways, c)[0] == "ladder" and lab.sector_of(*c) == lab.sector_of(*(np.add(c, lab.WAYS[lab._shaft(visit.ways, c)[1]]))))
    way, middle = np.array(lab.WAYS[came]), np.array([AT[0], AT[2]]) + lab.CELL * np.array(cell)
    low, beside = lab.TREAD * visit.rom["high"][cell[0] + lab.EDGE, cell[1] + lab.EDGE], middle + lab.CELL * way
    at = middle - 0.9 * way
    mood = np.frombuffer(_mood(EVIL=1.0, PHASE=lab.TRAPPED, DOOM=lab.BEAR, CLOCK=lab.DREAD + 1, SHUT=1.0, NUMBER=1, AT_A=lab.sector_of(*cell)[0], AT_B=lab.sector_of(*cell)[1],
                               BEAR_X=beside[0], BEAR_Z=beside[1], BEAR_I=cell[0] + way[0], BEAR_J=cell[1] + way[1])).copy()
    mood[lab.LIMBS:lab.LIMBS + 4] = 1.0
    visit.state["mood"] = mood.tobytes()

    def turn(up, hind=1.0):
        life = pack("8d", 1, 1, 1, hind, hind, 1, 1, 0)
        told, rom, s = pack("10d", at[0], low + up + 1.65, at[1], 0, 0, 0, 0, low + up, 0, 0), {k: v.tobytes() for k, v in visit.rom.items()}, visit.state
        *_, s["ways"], s["mood"], s["home"] = lab.mind(told, 1.0, 0.05, rom["high"], rom["nexus"], life, s["ways"], s["mood"], s["home"])
        return visit.mood

    for _ in range(20 * 12):
        m = turn(3.0)
        assert m[lab.PHASE] == lab.TRAPPED                                       # it never has them up there
    bear = np.array([m[lab.BEAR_X], m[lab.BEAR_Z]])
    assert 0.7 < np.hypot(*(bear - at)) < 1.7 and m[lab.BEAR_UP] == 1.0         # where they see it, and can aim at its head
    assert np.array([np.sin(m[lab.BEAR_YAW]), np.cos(m[lab.BEAR_YAW])]) @ (at - bear) / np.hypot(*(at - bear)) > 0.99
    for _ in range(20 * 2):
        m = turn(3.0, hind=0.0)
    assert m[lab.BEAR_UP] == 0.0                                                 # nothing stands on legs it has not got
    for _ in range(20 * 3):
        m = turn(0.0)
    assert m[lab.PHASE] == lab.DYING                                             # and has them when they come down
