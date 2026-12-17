"""The heavens' atmosphere law: properties a single-scattering sky must have, at any sun and view."""

import math
import random

import pytest
import sympy as sp

import atmosphere


@pytest.fixture(scope="module")
def sky():
    law = sp.lambdify(sp.symbols(atmosphere.INPUTS, real=True), [e.rhs for e in atmosphere.equations()], "math")

    def radiance(view_deg, sun_deg, azimuth_deg, aerosol=1.):
        mu, mu_s = math.sin(math.radians(view_deg)), math.sin(math.radians(sun_deg))
        nu = (math.cos(math.radians(view_deg)) * math.cos(math.radians(sun_deg)) * math.cos(math.radians(azimuth_deg))
              + mu * mu_s)
        return atmosphere.radiance(law, mu, mu_s, max(-1., min(1., nu)), aerosol)
    return radiance


@pytest.fixture(scope="module")
def sunlight():
    law = sp.lambdify(sp.symbols(atmosphere.SUN_INPUTS, real=True), [e.rhs for e in atmosphere.sun_equations()],
                      "math")
    return lambda sun_deg, aerosol=1.: law(math.sin(math.radians(sun_deg)), aerosol)


SAMPLES = [(random.Random(seed).uniform(-89., 89.), random.Random(seed + 1000).uniform(-12., 89.),
            random.Random(seed + 2000).uniform(0., 180.)) for seed in range(40)]


@pytest.mark.parametrize("view, sun, azimuth", SAMPLES)
def test_radiance_is_finite_and_not_negative(sky, view, sun, azimuth):
    assert all(math.isfinite(v) and v >= 0. for v in sky(view, sun, azimuth))


@pytest.mark.parametrize("sun", [15., 30., 45., 60., 80.])
def test_the_day_sky_overhead_is_blue(sky, sun):
    red, green, blue = sky(90., sun, 0.)
    assert blue > green > red > 0.


@pytest.mark.parametrize("sun", [5., 20., 40., 60.])
def test_the_sky_is_brightest_toward_the_sun(sky, sun):
    toward, away = sky(sun + 3., sun, 0.), sky(sun + 3., sun, 180.)
    assert toward[1] > away[1]


@pytest.mark.parametrize("view", [-60., -20., 0., 20., 60., 90.])
def test_the_sky_goes_dark_after_dusk(sky, view):
    assert max(sky(view, -12., 0.)) < 1e-3 * max(sky(view, 30., 0.)) + 1e-12


@pytest.mark.parametrize("sun", [-1., 0., 1., 5., 10., 30., 60., 90.])
def test_sunlight_is_reddened_and_bounded(sunlight, sun):
    red, green, blue = sunlight(sun)
    assert 0. <= blue <= green <= red <= 1.


def test_sunlight_dims_as_the_sun_sinks(sunlight):
    heights = [90., 60., 30., 10., 5., 2., 0.]
    greens = [sunlight(h)[1] for h in heights]
    assert all(a > b for a, b in zip(greens, greens[1:]))


def test_the_sun_below_the_horizon_is_shadowed(sunlight):
    assert sunlight(-5.) == [0, 0, 0] or max(sunlight(-5.)) == 0.


@pytest.mark.parametrize("aerosol", [0.5, 2., 4.])
def test_haze_dims_the_sun(sunlight, aerosol):
    assert sunlight(30., aerosol)[1] < sunlight(30., aerosol / 2.)[1]
