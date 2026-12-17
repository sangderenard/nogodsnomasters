"""The cloud law: what has to hold for any cover, rain, view and sun."""

import itertools

import pytest
import sympy as sp

import clouds

LAW = sp.lambdify(sp.symbols(clouds.INPUTS, real=True), [e.rhs for e in clouds.equations()], "math")
COVERS = (0.1, 0.5, 0.86)
RAINS = (0., 2., 9.)
VIEWS = (0.1, 0.5, 1.)
SUNS = (0.1, 0.5, 0.9)


def law(noise, cover, rain, mu, mu_s, nu):
    return dict(zip(clouds.OUTPUTS, LAW(noise, cover, rain, mu, mu_s, nu)))


@pytest.mark.parametrize("cover, rain, mu, mu_s", itertools.product(COVERS, RAINS, VIEWS, SUNS))
def test_bounded(cover, rain, mu, mu_s):
    for noise in (0., .3, .7, 1.):
        for nu in (-1., 0., 1.):
            out = law(noise, cover, rain, mu, mu_s, nu)
            assert 0. <= out["transmittance"] <= 1. and 0. <= out["sun_transmittance"] <= 1.
            assert out["lit"] >= 0. and out["ambient"] >= 0. and 0. <= out["density"] <= cover


@pytest.mark.parametrize("rain, mu, mu_s, nu", itertools.product(RAINS, VIEWS, SUNS, (-1., 1.)))
def test_no_cover_no_cloud(rain, mu, mu_s, nu):
    out = law(1., 0., rain, mu, mu_s, nu)
    assert out["transmittance"] == 1. and out["sun_transmittance"] == 1.
    assert out["lit"] == 0. and out["ambient"] == 0.


@pytest.mark.parametrize("cover, rain, mu", itertools.product(COVERS, RAINS, VIEWS))
def test_more_field_more_cloud(cover, rain, mu):
    t = [law(noise, cover, rain, mu, .5, 0.)["transmittance"] for noise in (0., .25, .5, .75, 1.)]
    assert all(a >= b for a, b in itertools.pairwise(t))


@pytest.mark.parametrize("cover, mu", itertools.product((0.5, 0.86), VIEWS))
def test_rain_darkens_the_belly(cover, mu):
    # A formed cloud (a thin wisp brightens as it thickens, up to optically thick).
    fair, wet = law(.9, cover, 0., mu, .5, 0.), law(.9, cover, 9., mu, .5, 0.)
    assert wet["transmittance"] <= fair["transmittance"]
    assert wet["ambient"] < fair["ambient"] and wet["lit"] < fair["lit"]


@pytest.mark.parametrize("cover, rain, mu", itertools.product(COVERS, RAINS, VIEWS))
def test_silver_lining(cover, rain, mu):
    assert law(.9, cover, rain, mu, .5, 1.)["lit"] > law(.9, cover, rain, mu, .5, -1.)["lit"]


@pytest.mark.parametrize("cover, rain", itertools.product(COVERS, RAINS))
def test_low_sun_crosses_more_cloud(cover, rain):
    t = [law(.9, cover, rain, .5, mu_s, 0.)["sun_transmittance"] for mu_s in (.1, .3, .6, 1.)]
    assert all(a <= b for a, b in itertools.pairwise(t))
