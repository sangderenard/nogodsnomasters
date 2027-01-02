"""The quarry machine: a shot is a line to a stone or through the bear as it stands, and the bear answers as its wounds have it."""
import numpy as np
import pytest

import hub_level as hub
import labyrinth as lab
import labyrinth_stone
import wounds as W
from calibres import get_calibre

B, HUGE = lab.FIRST["bear"], lab.HUGE


class Hunt:
    """The machine with the bear standing at the middle of an open floor."""
    def __init__(self, x=0.0, z=0.0, yaw=0.0):
        rom = hub.hunt_constants((0.0, 0.0, 0.0))
        self.rom = {k: np.ascontiguousarray(rom[k], float) for k in ("flesh", "shapes", "joints", "walls", "rim", "beast")}
        self.state = {k: rom[k].tobytes() for k in ("vitals", "spots", "record")}
        self.stones = np.array([lab._stand(0.0, lab.AWAY, 0.0)] * lab.COUNT)
        self.stand(x, z, yaw)

    def stand(self, x, z, yaw, **more):
        self.stones[B:B + 14] = lab.bear(self.rom["joints"], x, 0.0, z, yaw, 0.0, 0.0, 0.0, 0.0, HUGE, **more)

    def place(self, part):
        """Where a part of it is in the world."""
        shape = self.rom["shapes"][self.rom["shapes"][:, 1] == W.PARTS.index(part)][0]
        k, at = int(shape[2]), (shape[5:8] + shape[8:11]) / 2
        m = self.stones[B + k].reshape(4, 4)
        return (at - self.rom["joints"][k]) @ m[:3, :3] + m[3, :3]

    def turn(self, dt=0.05, shot=None, status=0):
        launch = np.zeros(26)
        if shot:
            muzzle, way, calibre = shot
            c, way = get_calibre(calibre), np.asarray(way, float) / np.linalg.norm(way)
            launch[10:13], launch[13:16], launch[16:21] = muzzle, c.muzzle_m_s * way, (c.mass_kg, c.diameter_m, c.length_m, c.hardness_pa, c.yaw_rad)
            launch[:1] = np.frombuffer(np.array([status, 0], np.uint32).tobytes())
        r, s = self.rom, self.state
        life, s["vitals"], s["spots"], s["record"] = W.take(self.stones.tobytes(), np.array([1.0, B, HUGE, 0.0, 0.0, 0.0]).tobytes(), launch.tobytes(), float(shot is not None), dt, *(
            r[k].tobytes() for k in ("flesh", "shapes", "joints", "walls", "rim", "beast")), s["vitals"], s["spots"], s["record"])
        self.life = np.frombuffer(life)
        return self.life

    @property
    def spots(self):
        return np.frombuffer(self.state["spots"]).reshape(-1, 4, 4)


def at(hunt, part, calibre=".357 mag", way=(-1.0, 0.0, 0.0)):
    return hunt.place(part) - 4 * np.asarray(way), way, calibre


def test_the_bear_of_the_labyrinth_is_as_heavy_as_it_is_large():
    hunt = Hunt()
    hunt.turn()
    assert 300 < np.frombuffer(hunt.state["vitals"])[W.MASS] < 550 and hunt.life.tolist() == [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0]


@pytest.mark.parametrize("yaw", (0.0, 1.9))
def test_through_the_heart_it_goes_on_for_a_while_and_then_it_is_down(yaw):
    hunt = Hunt(0.2, -0.3, yaw)
    way = np.array([np.cos(yaw), 0.0, -np.sin(yaw)])
    hunt.turn(shot=at(hunt, "heart", way=way))
    assert hunt.life[7] == 1 and hunt.life[5]
    t = 0.0
    while hunt.life[5] and t < 200:
        hunt.turn(0.1)
        t += 0.1
    assert 3.0 < t < 90.0


def test_through_the_brain_at_once_and_a_miss_does_nothing():
    hunt = Hunt()
    hunt.turn(shot=(np.array([4.0, 5.0, 0.0]), (-1.0, 0.0, 0.0), "9mm"))
    assert hunt.life[7] == 0
    hunt.turn(shot=at(hunt, "brain"))
    assert hunt.life[7] == 1 and not hunt.life[5]


def test_what_the_trigger_board_refused_goes_nowhere():
    hunt = Hunt()
    hunt.turn(shot=at(hunt, "heart"), status=1)
    assert hunt.life[7] == 0


def test_a_broken_foreleg_slows_it():
    hunt = Hunt()
    hunt.turn(shot=at(hunt, "arm bone.L", way=(1.0, 0.0, 0.0) if hunt.place("arm bone.L")[0] < 0 else (-1.0, 0.0, 0.0)))
    assert min(hunt.life[1:3]) < 0.2 and hunt.life[5]


def test_stone_stops_it_and_keeps_the_mark():
    hunt = Hunt()
    plug = lab.FIRST["plug"]
    low, high = labyrinth_stone.solids("plug")[0]
    hunt.stones[plug] = lab._stand(3.0 - low[2] - 0.5, 0.0, 0.0, (-1, 0))
    hunt.turn(shot=(np.array([8.0, 1.0, 0.0]), (-1.0, 0.0, 0.0), ".357 mag"))
    assert hunt.life[7] == 0
    marks = hunt.spots[W.SPOTS:]
    assert marks[0, 3, 1] == pytest.approx(1.0, abs=0.01) and marks[0, 1, 0] == pytest.approx(1.0) and (marks[1:, 3, 1] < -100).all()


def test_on_the_round_wall_the_mark_is_where_it_is_round():
    for a in (0.4, 2.4, 4.0):
        hunt, way = Hunt(40.0, 40.0), np.array([np.sin(a), 0.0, np.cos(a)])
        hunt.turn(shot=(np.array([0.0, 1.5, 0.0]), way, "9mm"))
        mark = hunt.spots[W.SPOTS]
        assert mark[3, :3] == pytest.approx((0.0, 1.5, 0.0) + 4.6 * way, abs=0.01) and mark[1, :3] == pytest.approx(-way, abs=1e-6)


def test_it_bleeds_on_the_floor_where_it_goes():
    hunt = Hunt()
    hunt.stones[lab.FIRST["node"]] = lab._stand(0.0, 0.0, 0.0)
    hunt.turn(shot=at(hunt, "left lung"))
    for k in range(200):
        hunt.stand(0.0, 0.004 * k, 0.0)
        hunt.turn(0.1)
    fell = hunt.spots[:W.SPOTS]
    fell = fell[fell[:, 3, 1] > -100]
    assert len(fell) > 4 and np.allclose(fell[:, 3, 1], 0.004, atol=1e-6) and fell[:, 3, 2].max() > 0.3


@pytest.mark.parametrize("yaw", (0.0, 2.2))
def test_down_it_lies_on_its_side_within_the_way(yaw):
    joints, low, high, side = labyrinth_stone.bear_joints(), 9.0, -9.0, 0.0
    poses = lab.bear(joints, 0, 0, 0, yaw, 0, 0.0, 0.0, 0.0, HUGE, down=1.0).reshape(14, 4, 4)
    across = np.array([np.cos(yaw), 0.0, -np.sin(yaw)])
    for k in range(14):
        for corners, _ in labyrinth_stone.meshes("bear", k).values():
            p = np.asarray(corners).reshape(-1, 3) @ poses[k, :3, :3] + poses[k, 3, :3]
            low, high, side = min(low, p[:, 1].min()), max(high, p[:, 1].max()), max(side, np.abs(p @ across).max())
    print(low, high, side)
    assert -0.12 < low < 0.12 and high < 1.0 and side < 1.05


def test_shot_in_its_grave_it_lies_still_and_the_stones_go_up():
    joints, place = labyrinth_stone.bear_joints(), np.zeros(3)
    rom = lab.constants(place, joints)
    mood = np.zeros(lab.MOODS)
    mood[lab.EVIL], mood[lab.PHASE], mood[lab.DOOM], mood[lab.SHUT], mood[lab.NUMBER] = 1, lab.TRAPPED, lab.BEAR, 1.0, 4
    mood[lab.LIMBS:lab.LIMBS + 4] = 1.0
    here = next((i, j) for i in range(-lab.EDGE, lab.EDGE + 1) for j in range(-lab.EDGE, lab.EDGE + 1) if max(abs(i), abs(j)) > lab.HALF and (i, j) != lab.HEART)
    sector = lab.sector_of(*here)
    mood[lab.AT_A], mood[lab.AT_B] = sector
    x, z = lab.CELL * here[0], lab.CELL * here[1]
    y = lab.TREAD * rom["high"][here[0] + lab.EDGE, here[1] + lab.EDGE]
    mood[lab.BEAR_X], mood[lab.BEAR_Z], mood[lab.BEAR_I], mood[lab.BEAR_J] = x + 3.0, z, here[0] + 1, here[1]
    told = np.array([x, y + 1.65, z, 0.0, 0.0, 0.0, 0.0, y, 0.0, 0.0]).tobytes()
    ways, mood, home = rom["ways"].tobytes(), mood.tobytes(), bytes(48)
    dead = np.array([4.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0]).tobytes()
    for k in range(260):
        taken, _, quarry, ways, mood, home = lab.mind(told, 1.0, 0.05, rom["high"].tobytes(), rom["nexus"].tobytes(), dead, ways, mood, home)
        assert not taken and np.frombuffer(quarry)[0] == 4
    m = np.frombuffer(mood)
    assert m[lab.DOWN] == 1.0 and m[lab.PHASE] in (lab.OPENING, lab.REST)
