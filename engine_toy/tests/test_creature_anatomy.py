"""A bullet against what is really in the way, and an animal that lives or dies by its blood, breath and nerves."""
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wounds as W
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
    k = inside.names.index(name)
    return .5*(inside.shapes[k, 5:8]+inside.shapes[k, 8:11])


def shoot(name, at, calibre="9mm", aside=(0., 0., 0.)):
    inside, turns, places = beast(name)
    way = np.array((-1., 0., 0.) if name != "person" else (0., 0., -1.))
    return inside, A.path(inside, turns, places, spot(inside, at)+np.array(aside)-5*way, way, get_calibre(calibre))


def after(inside, wound, seconds=400., dt=.05):
    """(life, when it went down)."""
    life = inside.fresh() if wound is None else W.hurt(inside.fresh(), wound.passed, inside.shapes)
    down = None if W.awake(life) else 0.
    while life[W.SECONDS] < seconds and W.alive(life):
        life = W.live(life, dt)
        if down is None and not W.awake(life):
            down = life[W.SECONDS]
    return life, down


def gelatin(calibre):
    """How far a bullet gets in a block of 10% gelatin, by the law `strike` uses."""
    c, (a, b) = get_calibre(calibre), W.GELATIN
    return c.mass_kg/(2*a*math.pi*c.diameter_m**2/4)*math.log(1+a*c.muzzle_m_s**2/b)


def test_in_a_block_of_gelatin_a_service_pistol_goes_most_of_a_metre():
    assert .55 < gelatin("9mm") < .90 and .55 < gelatin(".45 acp") < .90


def test_an_unhurt_animal_stays_as_it_is():
    life, down = after(beast("black-bear")[0], None, 120.)
    assert down is None and life[W.BLOOD] == 1. and abs(life[W.PRESS]/W.PRESSURE-1) < .01


@pytest.mark.parametrize("name", ("person", "black-bear", "dog"))
def test_the_organs_are_inside_the_body_and_where_a_hunter_looks_for_them(name):
    inside, turns, places = beast(name)
    for organ in ("heart", "left lung", "right lung", "liver", "gut", "brain", "left kidney"):
        _, kind, _ = W.along(spot(inside, organ)[None], inside.flesh, inside.shapes, inside.joints, A.poses(turns, places), inside.spacing)
        assert kind[0] != W.AIR, organ
    if name != "person":                                # low in the chest, under the lungs' middle and the spine
        heart, lung, gut = spot(inside, "heart"), spot(inside, "left lung"), spot(inside, "gut")
        assert heart[1] < lung[1] < spot(inside, "left kidney")[1] and heart[2] > gut[2]


def test_through_the_heart_it_falls_in_seconds_and_through_the_gut_it_runs():
    inside, wound = shoot("person", "heart")
    assert "heart" in wound.names
    life, down = after(inside, wound)
    assert 5. < down < 40. and not W.alive(life)
    inside, wound = shoot("black-bear", "gut")
    life, down = after(inside, wound, 120.)
    assert down is None and W.strength(life, W.LEG_L) > .8


def test_through_the_brain_it_is_over_at_once():
    for name in ("person", "black-bear"):
        inside, wound = shoot(name, "brain")
        assert "brain" in wound.names
        assert after(inside, wound)[1] < .2, name


def test_the_cord_takes_the_legs_behind_it_and_leaves_the_rest():
    inside = beast("person")[0]
    k = inside.names.index("cord")
    life = W.hurt(inside.fresh(), np.array([[k, W.KINDS.index("cord"), 0, .01, 20., 6e-5]]), inside.shapes)
    assert W.strength(life, W.LEG_L) == 0. and W.strength(life, W.ARM_L) > .9 and W.awake(life)


def test_a_broken_leg_does_not_hold_and_does_not_kill():
    inside, wound = shoot("person", "leg bone.L")
    assert "leg bone.L" in wound.names
    life, down = after(inside, wound, 120.)
    assert life[W.LEG_L] <= .1 and life[W.LEG_R] == 1. and down is None


def test_blood_is_lost_as_the_classes_of_bleeding_say():
    def at(blood):
        life = beast("person")[0].fresh()
        life[W.BLOOD] = blood
        for _ in range(400):
            life = W.live(life, .05)
        return life
    assert at(.86)[W.PRESS] > .95*W.PRESSURE and W.awake(at(.86))
    assert W.awake(at(.72)) and not W.awake(at(.50))


def test_out_of_the_way_is_a_miss_and_energy_is_not_made():
    assert shoot("black-bear", "heart", aside=(0., 3., 0.))[1] is None
    for calibre in ("9mm", ".22 lr", "7.62 nato"):
        _, wound = shoot("black-bear", "heart", calibre)
        assert 0 < wound.joules <= get_calibre(calibre).muzzle_energy_j and (np.diff(wound.speeds) <= 1e-9).all()


def test_a_body_carried_elsewhere_turned_and_larger_is_hit_in_the_same_place():
    inside, turns, places = beast("black-bear")
    c, s, size = math.cos(.7), math.sin(.7), 1.35
    turn, to = np.array([[c, 0., s], [0., 1., 0.], [-s, 0., c]]), np.array([31., -4., 7.])
    still = A.poses(turns, places)
    moved = still.copy()
    moved[:, :3, :3], moved[:, 3, :3] = size*still[:, :3, :3] @ turn.T, size*still[:, 3, :3] @ turn.T+to
    at, way = spot(inside, "heart"), np.array((-1., 0., 0.))
    line = at+np.linspace(-.4, .4, 161)[:, None]*way
    one = W.along(line, inside.flesh, inside.shapes, inside.joints, still, inside.spacing)
    two = W.along(size*line @ turn.T+to, inside.flesh, inside.shapes, inside.joints, moved, inside.spacing)
    assert (one[1] == two[1]).mean() > .97 and W.KINDS.index("heart") in two[1]
