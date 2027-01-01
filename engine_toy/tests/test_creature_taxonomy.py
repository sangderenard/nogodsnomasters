"""The family tree of bodies, the House's toys on it, and the one compiled step that runs them all."""
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from creature import live, native, taxonomy as T, toys


def feet(plan):
    return {b[0]: min(b[3]-b[8], b[6]-b[9]) for b in plan.bones() if b[0] in ("Hand", "Fingers", "Foot", "Toes")}


def test_a_measured_animal_comes_back_as_measured():
    for name in T.DATA["animals"]:
        got, said = {b[0]: b for b in T.at(name).bones()}, T.DATA["animals"][name]["bones"]
        assert set(got) == set(said)
        assert max(np.abs(np.subtract(got[n][2:8], said[n][1:7])).max() for n in said) < 1e-9, name


def test_every_branch_stands_on_the_ground():
    for name in T.DATA["tree"]:
        assert abs(min(feet(T.at(name)).values())) < .02*T.at(name).size, name
    for k in np.linspace(0, 1, 9):
        for a, b in (("Dog", "Person"), ("Frog", "Horse"), ("Hen", "Cat")):
            assert abs(min(feet(T.between(a, b, k)).values())) < .02*T.between(a, b, k).size, (a, b, k)


def test_a_leg_is_its_few_numbers():
    heel = {n: T.leg(T.at(n)).heel for n in ("Person", "Black bear", "Dog", "Horse")}
    assert heel["Person"] < heel["Black bear"] < heel["Dog"] < heel["Horse"]
    for name in ("Person", "Dog", "Horse", "Hen"):
        leg, row = T.leg(T.at(name)), T.at(name).rows
        shin = row[T.ROWS.index("Shin"), 1:3]
        assert abs(leg.solve()["shin"]-math.degrees(math.atan2(shin[1], -shin[0]))) < 1e-6, name


def test_stops_are_inherited():
    assert T.stops("Hen")["Loin"] == T.DATA["tree"]["Birds"]["stops"]["Loin"]
    assert T.stops("Raccoon")["Forearm"] == T.DATA["tree"]["Bears and martens"]["stops"]["Forearm"]
    assert "Collarbone" not in {b[0] for b in T.at("Horse").bones()} and "Collarbone" in {b[0] for b in T.at("Cat").bones()}


def test_one_of_a_kind():
    a, b, again = (T.one_of(T.at("Dog"), s) for s in (1, 2, 1))
    assert np.array_equal(a.rows, again.rows) and np.abs(a.rows-b.rows).max() > .01
    assert all(abs(v) < .03*a.size for v in feet(a).values())


def test_a_house_guest_stands_and_is_shoved(tmp_path):
    subprocess.run([sys.executable, Path(toys.__file__).parents[1]/"guest_avatars/build.py", tmp_path], check=True)
    fox = toys.load(tmp_path/"red-fox.glb")
    assert len(fox.stance()["feet"]) == 2 and fox.stance()["margin"] > .03
    d = fox.dynamics()
    high = d.root[1]
    for tick in range(300):
        if tick == 100:
            d.velocity[0] += .3
        d.step(1/120, 2)
    assert d.turn[1, 1] > .98 and abs(d.root[1]/high-1) < .02
    nodes = toys.pivots(fox, d.angles, d.root, d.turn)
    assert set(nodes) == {b[0] for b in fox.rig.bones} and all(abs(np.linalg.norm(q)-1) < 1e-9 for _, q in nodes.values())


@pytest.mark.skipif(any(native._load(k.split(":")[0], live.extents()) is None for k in live.ORDER), reason="needs its kernels built: live.Herd([])")
def test_the_compiled_step_is_dynamics(tmp_path):
    subprocess.run([sys.executable, Path(toys.__file__).parents[1]/"guest_avatars/build.py", tmp_path], check=True)
    body = toys.load(tmp_path/"hare.glb")
    one, d = live.Herd([body])[0], body.dynamics()
    one.summed = False                                              # compare spring-law intent against dynamics.Dynamics
    from creature import resonance
    kept, resonance.GAIN = resonance.GAIN, 0.                       # the live step leaves out the shake canceller
    try:
        for tick in range(240):
            if tick == 60:
                one.shove(.3, .1)
                d.velocity[[0, 2]] += .3, .1
            one.step()
            d.step(1/120, 2)
    finally:
        resonance.GAIN = kept
    s, n = one.spans, len(d.pins)
    assert np.abs(s["hips"]-d.root).max() < .01 and np.abs(s["q"][:n]-d.angles[d.pins]).max() < .05
