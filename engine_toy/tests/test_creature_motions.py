"""Motions on the least skeleton, baked onto bodies that are not alike."""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from creature import anybody, motions as M
from creature.skeleton import Skeleton

ANIMALS = Path(M.__file__).parent/"stock"/"animals"


@lru_cache(None)
def rig(name):
    return M.Rig(Skeleton() if name == "house" else anybody.load(ANIMALS/f"{name}.glb").skeleton)


@lru_cache(None)
def baked(name, motion):
    return M.bake(rig(name), M.MOTIONS[motion])


def ends(r, b, phase, over=None):
    """Where the hands and feet are in the world at a phase that may be past a cycle."""
    q, root, turn = M.pose(b, phase % 1., over)
    turns, places = r.s.forward(q, root, turn)
    gone = np.array(b.motion.goes(r.measures))*phase
    return {e: places[r.bone[e]]+turns[r.bone[e]] @ r.tip[e]+gone for e, *_ in M.LIMBS}


PEOPLE, MOVES = ("house", "person"), ("walk", "ladder", "rope", "swim", "tread")


@pytest.mark.parametrize("name", PEOPLE)
def test_a_person_can_do_all_of_them_inside_the_joints_stops(name):
    s = rig(name).s
    for motion in M.MOTIONS:
        b = baked(name, motion)
        assert M.able(b), (motion, b.missed)
        assert (b.angles >= s.lower-1e-9).all() and (b.angles <= s.upper+1e-9).all()


@pytest.mark.parametrize("name,motion", [(n, m) for n in PEOPLE for m in ("walk", "ladder", "rope")]+[("black-bear", "walk"), ("dog", "walk")])
def test_what_is_held_stays_where_it_is_in_the_world_between_the_keys_too(name, motion):
    r, b = rig(name), baked(name, motion)
    phases = np.arange(0., 2., 1/96)
    since, slip = {}, 0.
    for p in phases:
        at, held = ends(r, b, p), b.motion.holds(p % 1., r.measures)
        for e in at:
            if e not in held:
                since.pop(e, None)
            else:
                slip = max(slip, np.linalg.norm(at[e]-since.setdefault(e, at[e])))
    assert slip < .05*r.measures.leg, slip


@pytest.mark.parametrize("name", PEOPLE)
def test_on_a_ladder_every_hold_is_a_rung_and_three_limbs_hold(name):
    r, b = rig(name), baked(name, "ladder")
    for p in np.arange(0., 1., 1/48):
        at, held = ends(r, b, p), b.motion.holds(p, r.measures)
        assert len(held) >= 3
        for e in held:
            off = at[e][1]/M.RUNG
            assert abs(off-round(off))*M.RUNG < .04, (p, e, at[e])


def test_four_feet_climb_no_ladder_and_hold_no_pistol():
    assert not M.able(baked("black-bear", "ladder"))
    assert M.able(baked("black-bear", "walk")) and M.able(baked("black-bear", "swim"))


@pytest.mark.parametrize("name", PEOPLE)
def test_the_sights_are_at_the_eyes_height_and_the_legs_walk_on(name):
    r, walk, aim = rig(name), baked(name, "walk"), baked(name, "pistol aim +0")
    still = ends(r, aim, 0.)
    eyes = aim.root[0][1]+r.measures.trunk+r.measures.eyes
    assert abs(still["hand.R"][1]+M.BORE_UP-eyes) < .02 and np.linalg.norm(still["hand.R"]-still["hand.L"]) < .10
    for p in (.1, .4, .8):
        alone, both = ends(r, walk, p), ends(r, walk, p, aim)
        assert np.allclose(alone["foot.L"], both["foot.L"]) and np.linalg.norm(both["hand.R"]-both["hand.L"]) < .12
