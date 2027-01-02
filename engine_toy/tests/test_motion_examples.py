"""The motions as examples for a network, on the animals that stand on two legs, on their hands, and on what comes after their hands."""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from creature import anybody, motion_examples as E, motions as M


@lru_cache(None)
def rig(name):
    return M.Rig(anybody.load(E.ANIMALS/f"{name}.glb").skeleton)


@pytest.mark.parametrize("name,stands_on", [("horse", ("Fingers.L", "Toes.L")), ("hen", ("Hand.L", "Foot.L")), ("dog", ("Hand.L", "Foot.L"))])
def test_a_limb_ends_at_what_the_animal_stands_on(name, stands_on):
    r = rig(name)
    assert tuple(r.s.bones[r.bone[e]].name for e in ("hand.L", "foot.L")) == stands_on
    assert r.measures.four == (name != "hen") and r.measures.crouched == (name == "hen")


@pytest.mark.parametrize("name", ["horse", "hen"])
def test_it_walks_with_its_feet_still_and_its_joints_in_their_stops(name):
    r = rig(name)
    (columns, told), able = E.written(r, M.WALK, False)
    assert able and told["a hold drifts, of the leg"] < E.DRIFT, told
    q = columns["angles"]
    assert (q >= r.s.lower-1e-9).all() and (q <= r.s.upper+1e-9).all()
    assert columns["places"][..., 1].min() > r.s.floor-.05*r.measures.leg
    # mixed from the keys beside it, and round again
    assert np.allclose(E.at(q, 1/48), .5*(q[0]+q[1])) and np.allclose(E.at(q, 1.), q[0])
    # the speeds are the slope of the angles
    assert np.allclose(columns["rates"][3]*2*told_seconds(columns)/len(q), q[4]-q[2])


def told_seconds(columns):
    return float(columns["seconds"])
