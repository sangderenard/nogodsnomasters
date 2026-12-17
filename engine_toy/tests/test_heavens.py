"""The heavens' ephemeris law: properties that must hold for any place, heading and moment."""

import datetime
import math
import random

import pytest
import sympy as sp

import heavens

SYMBOLS = sp.symbols(heavens.INPUTS, real=True)
LAW = {str(eq.lhs): sp.lambdify(SYMBOLS, eq.rhs, "math") for eq in heavens.equations()}


def evaluate(latitude, longitude, heading, days):
    return {name: fn(latitude, longitude, heading, days) for name, fn in LAW.items()}


def days(moment):
    return (moment - datetime.datetime(2000, 1, 1, 12)).total_seconds() / 86400


def samples(count, seed):
    rng = random.Random(seed)
    return [(rng.uniform(-89, 89), rng.uniform(-180, 180), rng.uniform(0, 360), rng.uniform(-9000, 18000))
            for _ in range(count)]


@pytest.mark.parametrize("latitude,longitude,heading,moment", samples(64, 7))
@pytest.mark.parametrize("body", ["sun", "moon"])
def test_direction_is_the_body_seen_from_the_house(latitude, longitude, heading, moment, body):
    v = evaluate(latitude, longitude, heading, moment)
    x, y, z = v[f"{body}_x"], v[f"{body}_y"], v[f"{body}_z"]
    assert math.isclose(math.hypot(x, y, z), 1., abs_tol=1e-12)
    assert math.isclose(math.degrees(math.asin(y)), v[f"{body}_elevation_deg"], abs_tol=1e-9)
    # The compass bearing comes back from the house-frame direction through the heading: +z the front, +x to its
    # left seen from above (right-handed, y up).
    if math.hypot(x, z) > 1e-6:
        bearing = (heading + math.degrees(math.atan2(-x, z))) % 360
        difference = abs(bearing - v[f"{body}_azimuth_deg"]) % 360
        assert min(difference, 360 - difference) < 1e-7


@pytest.mark.parametrize("latitude,longitude,heading,moment", samples(32, 11))
def test_the_heading_turns_the_sky_not_the_sky_itself(latitude, longitude, heading, moment):
    a = evaluate(latitude, longitude, heading, moment)
    b = evaluate(latitude, longitude, (heading + 73.) % 360, moment)
    for key in ("sun_elevation_deg", "sun_azimuth_deg", "moon_elevation_deg", "moon_illuminated"):
        assert math.isclose(a[key], b[key], abs_tol=1e-9)


@pytest.mark.parametrize("moment", [t for _, _, _, t in samples(32, 13)])
def test_declination_stays_inside_the_tropics(moment):
    assert abs(evaluate(0., 0., 0., moment)["sun_declination_deg"]) <= 23.45


@pytest.mark.parametrize("latitude", [-60., -33.87, 0., 23.44, 40., 51.4769, 66.])
def test_noon_sun_at_the_june_solstice(latitude):
    # The sun's highest elevation on 2026-06-21 is 90 - |latitude - declination|, near local noon at longitude 0,
    # lifted by refraction (Bennett: 1 / tan(h + 7.31 / (h + 4.4)) arcminutes).
    noon = days(datetime.datetime(2026, 6, 21, 12, 2))
    v = evaluate(latitude, 0., 0., noon)
    geometric = 90. - abs(latitude - v["sun_declination_deg"])
    expected = geometric + 1. / math.tan(math.radians(geometric + 7.31 / (geometric + 4.4))) / 60.
    assert abs(v["sun_elevation_deg"] - expected) < .1


@pytest.mark.parametrize("moment,lit", [(datetime.datetime(2000, 1, 6, 18, 14), 0.),
                                         (datetime.datetime(2000, 1, 21, 4, 40), 1.),
                                         (datetime.datetime(2025, 1, 13, 22, 27), 1.),
                                         (datetime.datetime(2024, 4, 8, 18, 21), 0.)])
def test_new_and_full_moons(moment, lit):
    assert abs(evaluate(0., 0., 0., days(moment))["moon_illuminated"] - lit) < .01
