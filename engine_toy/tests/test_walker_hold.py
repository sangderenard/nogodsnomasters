"""What holds somebody in water, on a ladder and on a rope: the law, eager, with a walker who obeys as walk_world.cpp does."""
import numpy as np
import pytest

import hub_rows
from hub_rows import AFLOAT, EYES, HOLDS, SWIMS

WATER = (1, 0, -5, -3.0, -5, 5, 0.0, 5, 0, 0, 9)               # 3 m deep, its top at 0
LADDER = (0, 1, 0.4, 0.0, -0.4, 1.2, 4.0, 0.4, 1, 0, 4.02)         # before a wall at +x, up to a floor at 4
ROPE = (0, 1, -0.5, 0.0, -0.5, 0.5, 6.0, 0.5, 0, 0, 6.02)


@pytest.fixture(scope="module")
def law():
    from src.common.tensors.abstraction import AbstractTensor
    scope = {}
    exec(hub_rows.HOLD_SOURCE, scope)
    takes = tuple(hub_rows.LAWS["walker_hold"][1])
    gives = tuple(hub_rows.LAWS["walker_hold"][2])

    def call(**fields):
        out = scope["walker_hold_row"](*(AbstractTensor.get_tensor(np.asarray(fields[n], float)) for n in takes))
        return dict(zip(gives, (np.asarray(v.tolist()) for v in out), strict=True))
    return call


class Walker:
    """The walker's side of it: a step of its own, the ground the machine gives, and falling where it gives none."""
    def __init__(self, law, *spaces, at=(0.0, 0.0), foot=0.0, ground=-99.0):
        self.law, self.ground = law, ground
        self.spaces = np.array([*spaces, *[(0,) * 11] * (HOLDS - len(spaces))], float)
        self.x, self.z, self.foot, self.fall = *at, foot, 0.0
        self.kept = {"held": np.zeros((1, HOLDS)), **{n: [[0.0]] for n in ("level", "speed", "let")}, "foot_last": [[foot]]}
        self.out = None

    def turn(self, vx=0.0, vz=0.0, yaw=0.0, pitch=0.0, jump=False, dt=1 / 60, turns=1):
        for _ in range(turns):
            told = [[self.x, self.foot + EYES, self.z, yaw, pitch, vx, vz, self.foot, 0, 0]]
            self.out = self.law(spaces=self.spaces, occupant=told, elapsed=[[dt]], **self.kept, **hub_rows.hold_constants(3))
            self.kept = {n: self.out[n + "_next"] for n in self.kept}
            claim, contact = self.out["claim"][0], self.out["contact"][0]
            self.x, self.z = self.x + vx * dt, self.z + vz * dt
            if jump:
                self.fall, jump = 3.4, False
            self.fall -= 9.81 * dt
            inside = claim[1] and all(claim[3 + a] <= v <= claim[6 + a] for a, v in enumerate((self.x, self.foot + EYES, self.z)))
            if inside and self.fall <= 0.18:
                self.x, self.z = self.x + contact[6] * dt, self.z + contact[7] * dt
                assert contact[3] <= self.foot + 0.262 or self.fall < -3
                self.foot, self.fall = contact[3], 0.0
            else:
                self.foot += self.fall * dt
                if self.foot < self.ground:
                    self.foot, self.fall = self.ground, 0.0
        return self


def test_they_float_with_their_eyes_over_the_water_and_go_slower(law):
    w = Walker(law, WATER, foot=-2.9).turn(turns=400)
    assert w.foot + EYES == pytest.approx(AFLOAT, abs=0.02) and w.out["swims"][0][0] == 1
    x = w.x
    w.turn(vx=2.0, turns=60)
    assert w.x - x == pytest.approx(2.0 * (1 - SWIMS), abs=0.05) and w.foot + EYES == pytest.approx(AFLOAT, abs=0.02)


def test_a_fall_into_water_goes_under_and_comes_up(law):
    w, lowest = Walker(law, WATER, foot=3.0), 9.0
    for _ in range(600):
        w.turn()
        lowest = min(lowest, w.foot)
    assert -3.0 <= lowest < -EYES - 0.3 and w.foot + EYES == pytest.approx(AFLOAT, abs=0.03)


def test_looking_down_and_going_on_is_diving_and_the_bottom_is_the_bottom(law):
    w = Walker(law, WATER, foot=-1.5).turn(turns=60).turn(vx=1.0, pitch=-0.9, turns=240)
    assert w.foot == pytest.approx(-3.0, abs=0.01)
    w.turn(turns=400)
    assert w.foot + EYES == pytest.approx(AFLOAT, abs=0.03)


def test_shallow_water_is_waded(law):
    w = Walker(law, (1, 0, -5, -1.2, -5, 5, 0.0, 5, 0, 0, 9), foot=-1.2, ground=-1.2).turn(vx=1.0, turns=30)
    assert w.out["claim"][0][1] == 0 and w.foot == -1.2


def test_up_a_ladder_and_over_its_top(law):
    w = Walker(law, LADDER, at=(0.8, 0.1), ground=0.0).turn(turns=20)
    assert w.out["climbs"][0][0] == 0                                        # they only stand there
    w.turn(vx=2.0, turns=90)
    assert 0.9 < w.foot < 1.4 and abs(w.z) < 0.03 and abs(w.x - 0.8) < 0.05
    high = w.turn(turns=60).foot
    assert w.foot == pytest.approx(high) and w.out["climbs"][0][0] == 1      # they hang on
    w.turn(vx=2.0, pitch=-0.9, turns=30)
    assert w.foot < high - 0.3
    while w.out["climbs"][0][0]:
        w.turn(vx=2.0)
        assert w.foot < 4.1
    assert w.foot > 3.99                                                     # and the floor there is a step away


def test_under_a_ceiling_they_rise_no_higher_and_drown(law):
    w = Walker(law, (*LADDER[:-1], 3.0), at=(0.8, 0.0), ground=0.0).turn(vx=2.0, turns=400)
    assert w.foot == pytest.approx(3.0) and w.out["climbs"][0][0] == 1
    w = Walker(law, (*WATER[:-1], -2.0), foot=-2.5).turn(turns=300)
    assert w.foot == pytest.approx(-2.0) and w.foot + EYES < 0


def test_off_a_ladder_backwards_and_by_a_jump(law):
    w = Walker(law, LADDER, at=(0.8, 0.0), ground=0.0).turn(vx=2.0, turns=40).turn(vx=-2.0, turns=80)
    assert w.out["climbs"][0][0] == 0 and w.foot == pytest.approx(0.0, abs=0.02) and w.x < 0.8
    w = Walker(law, LADDER, at=(0.8, 0.0), ground=0.0).turn(vx=2.0, turns=150)
    w.turn(jump=True).turn(turns=20)
    assert w.out["climbs"][0][0] == 0
    w.turn(turns=90)
    assert w.foot == 0.0


def test_a_rope_is_climbed_the_way_they_look(law):
    for yaw in (0.3, 2.0, -2.5):
        w = Walker(law, ROPE, ground=0.0).turn(vx=2 * np.cos(yaw), vz=2 * np.sin(yaw), yaw=yaw, pitch=0.6, turns=120)
        assert w.foot > 1.2 and np.hypot(w.x, w.z) < 0.1
        w.turn(vx=2 * np.cos(yaw), vz=2 * np.sin(yaw), yaw=yaw, pitch=-0.9, turns=240)
        assert w.foot == 0.0 and np.hypot(w.x, w.z) > 1.0                     # down, and on their way
    w = Walker(law, ROPE, at=(-1.0, 0.0), ground=0.0).turn(vx=2.0, turns=60)
    assert w.foot == 0.0 and w.x == pytest.approx(1.0)


def test_out_of_the_water_onto_a_ladder(law):
    ladder = (0, 1, 0.4, -3.0, -0.4, 1.2, 1.0, 0.4, 1, 0, 1.02)
    w = Walker(law, WATER, ladder, foot=-1.5, ground=-3.0).turn(turns=60)
    for _ in range(600):
        w.turn(vx=2.0)
        if w.foot > 0.5:
            break
    assert w.foot > 0.5 and w.out["climbs"][0][0] == 1 and w.out["swims"][0][0] == 0
