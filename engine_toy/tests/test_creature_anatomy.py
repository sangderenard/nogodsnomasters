"""A bullet against what is really in the way, and an animal that lives or dies by its blood, breath and nerves."""
import math
import sys
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from calibres import get_calibre
from creature import anatomy as A
from creature import anybody

ANIMALS = Path(A.__file__).parent/"stock"/"animals"


@lru_cache(None)
def beast(name):
    body = anybody.load(ANIMALS/f"{name}.glb")
    s = body.skeleton
    return A.lay_out(body), *s.forward(np.zeros(len(s.pins)))


def spot(inside, name):
    k = inside.shapes.name.index(name)
    return .5*(inside.shapes.a[k]+inside.shapes.b[k])


def shoot(name, at, calibre="9mm", way=None, aside=(0., 0., 0.)):
    inside, turns, places = beast(name)
    way = np.array(way if way is not None else ((-1., 0., 0.) if name != "person" else (0., 0., -1.)))
    return inside, A.path(inside, turns, places, spot(inside, at)+np.array(aside)-5*way, way, get_calibre(calibre))


def after(inside, wound, seconds=400., dt=.05):
    """(life, when it went down)."""
    life = A.Life(inside)
    life.hurt(wound)
    down = None if life.awake else 0.
    while life.seconds < seconds and life.alive:
        life.step(dt)
        if down is None and not life.awake:
            down = life.seconds
    return life, down


def gelatin(calibre, metres=1.5):
    """How far a bullet gets in a block of 10% gelatin, by the law `path` uses."""
    c, (a, b) = get_calibre(calibre), A.GELATIN
    face = math.pi*c.diameter_m**2/4
    return c.mass_kg/(2*a*face)*math.log(1+a*c.muzzle_m_s**2/b)


def test_in_a_block_of_gelatin_a_service_pistol_goes_most_of_a_metre():
    assert .55 < gelatin("9mm") < .90 and .55 < gelatin(".45 acp") < .90


def test_an_unhurt_animal_stays_as_it_is():
    life, down = after(beast("black-bear")[0], None, 120.)
    assert down is None and life.blood == 1. and abs(life.pressure/A.PRESSURE-1) < .01


@pytest.mark.parametrize("name", ("person", "black-bear", "dog"))
def test_the_organs_are_inside_the_body_and_where_a_hunter_looks_for_them(name):
    inside, turns, places = beast(name)
    for organ in ("heart", "left lung", "right lung", "liver", "gut", "brain", "left kidney"):
        which, kind, _ = A.kinds_along(inside, turns, places, spot(inside, organ)[None])
        assert kind[0] != 0, organ
    if name != "person":                                # the heart is low in the chest, under the lungs' middle and the spine, behind nothing but ribs
        heart, lung, gut = spot(inside, "heart"), spot(inside, "left lung"), spot(inside, "gut")
        assert heart[1] < lung[1] < spot(inside, "left kidney")[1] and heart[2] > gut[2]


def test_through_the_heart_it_falls_in_seconds_and_through_the_gut_it_runs():
    inside, wound = shoot("person", "heart")
    assert "heart" in [p[0] for p in wound.passed]
    life, down = after(inside, wound)
    assert 5. < down < 40. and not life.alive
    inside, wound = shoot("black-bear", "gut")
    life, down = after(inside, wound, 120.)
    assert down is None and life.strength("leg.L") > .8


def test_through_the_brain_it_is_over_at_once():
    for name in ("person", "black-bear"):
        inside, wound = shoot(name, "brain")
        assert "brain" in [p[0] for p in wound.passed]
        assert after(inside, wound)[1] < .2, name


def test_the_cord_takes_the_legs_behind_it_and_leaves_the_rest():
    inside = beast("person")[0]
    life = A.Life(inside)
    life.hurt(A.Wound([("cord", "cord", .01, 20., 6e-5)], None, None, False, .01, 20., [], []))
    assert life.strength("leg.L") == 0. and life.strength("arm.L") > .9 and life.awake


def test_a_broken_leg_does_not_hold_and_does_not_kill():
    inside, wound = shoot("person", "leg bone.L")
    assert "leg bone.L" in wound.broken
    life, down = after(inside, wound, 120.)
    assert life.legs["leg.L"] <= .1 and life.legs["leg.R"] == 1. and down is None


def test_blood_is_lost_as_the_classes_of_bleeding_say():
    inside = beast("person")[0]
    def at(blood):
        life = A.Life(inside); life.blood = blood
        for _ in range(400):
            life.step(.05)
        return life
    assert at(.86).pressure > .95*A.PRESSURE and at(.86).awake
    assert at(.72).awake and at(.50).awake is False


def test_out_of_the_way_is_a_miss_and_energy_is_not_made():
    assert shoot("black-bear", "heart", aside=(0., 3., 0.))[1] is None
    for calibre in ("9mm", ".22 lr", "7.62 nato"):
        _, wound = shoot("black-bear", "heart", calibre)
        assert 0 < wound.joules <= get_calibre(calibre).muzzle_energy_j and (np.diff(wound.speeds) <= 1e-9).all()
