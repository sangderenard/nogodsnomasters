"""Strengths evolved on pain: laid on by name, judged against the creature as built."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from creature import anybody, aware, counterweight, evolve, live, window

STOCK = {file.stem: file for _, group, file in window.stock()}


def test_a_set_of_strengths_is_laid_where_it_says():
    one = live.Herd([anybody.load(STOCK["person"])])[0]
    where, d = evolve.places(one), one.body.dynamics()
    assert (where.sum(0) == 1).all()
    assert {d.skeleton.bones[d.pin_bone[k]].name for k in np.flatnonzero(where[1][:len(d.pins)])} == {"Loin", "Ribs"}
    changes = np.zeros(len(evolve.names()))
    changes[evolve.names().index("settle legs")] = np.log(2)
    changes[evolve.names().index("catch lift")] = np.log(.5)
    changes[evolve.names().index("swing cost")] = np.log(.1)
    evolve.wear(one, changes)
    np.testing.assert_allclose(one.swing.k["cost"], .1*counterweight.COST)
    np.testing.assert_allclose(one.scale["settle"], np.where(where[0], 2., 1.))
    np.testing.assert_allclose(one.scale["balance"], 1.)
    np.testing.assert_allclose(one.stepping.k["lift"], .5*dict(zip(aware.KNOBS, aware.CATCH))["lift"])


def test_as_built_scores_one_and_less_pain_scores_less():
    built = [(np.array([1., 2., 3., 4.]), np.array([1., 1., 1., 1.]), .5)]
    half = [(built[0][0]/2, built[0][1]/2, .5)]
    assert evolve.score(built, built, "falling") == 1. and evolve.score(half, built, "falling") == .5
    assert evolve.score(half, built, "balancing") > evolve.score(half, built, "falling")
    assert evolve.score([None], built, "falling") > 5


def test_shoves_cover_the_range():
    all_ = np.array(evolve.shoves(np.random.default_rng(0), 24, "falling"))
    low, high = evolve.SHOVES["falling"]
    assert low <= all_[:, 0].min() < low+.05 and high-.05 < all_[:, 0].max() <= high
    assert np.diff(np.sort(all_[:, 1])).max() < 2*2*np.pi/24
