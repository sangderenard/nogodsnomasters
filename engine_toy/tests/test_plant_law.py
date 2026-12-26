"""The plant law as Turing compiled it: a vine grows from its root, withers past a cut, and grows back."""
import ctypes
import json
import os
from pathlib import Path

import numpy as np
import pytest

import plant_law

PRODUCT = Path(os.environ.get("PLANT_LAW_PRODUCT", Path(__file__).resolve().parents[2] / "studio-game/artifacts/plant-law"))


class Vine:
    """One plant's segments in a row, stepped as the table steps them."""

    def __init__(self, segments=24):
        product = json.loads((PRODUCT / "plant-law-product.json").read_text())
        self.names, self.outputs, self.lanes = product["inputs"], product["outputs"], product["lanes"]
        self.law = getattr(ctypes.CDLL(str(PRODUCT / product["library"])), product["entry"])
        self.law.restype = None
        self.count = segments
        size = -(-segments // self.lanes) * self.lanes
        self.of = {name: np.zeros(size) for name in ("stem", "leaf", "harm", "sap")}
        self.vigor = np.zeros(size)
        self.vigor[:segments] = 1.
        self.of["stem"][:2] = self.of["leaf"][:2] = self.of["sap"][:2] = 1.
        self.pool = 1.5

    def step(self, dt=.05, light=.7, warmth=1., water=1., bite=0., cut=None):
        size, lanes = len(self.vigor), self.lanes
        behind = lambda x, root: np.concatenate(([root], x[:-1]))
        cuts = np.zeros(size)
        if cut is not None:
            cuts[cut] = 1.
        store = np.clip(self.pool / 3., 0., 1.)
        columns = {**self.of, "parent_stem": behind(self.of["stem"], 1.), "parent_sap": behind(self.of["sap"], water),
                   "store": np.full(size, store), "bite": np.full(size, bite), "cut": cuts, "vigor": self.vigor}
        shared = {"dt": np.full(lanes, dt), "light": np.full(lanes, light), "warmth": np.full(lanes, warmth)}
        out = {name: np.zeros(size) for name in self.outputs}
        for at in range(0, size, lanes):
            buffers = [shared[n] if n in shared else columns[n][at:at + lanes] for n in self.names] + [out[n][at:at + lanes] for n in self.outputs]
            pointers = (ctypes.c_void_p * len(buffers))(*(np.ascontiguousarray(b).ctypes.data for b in buffers))
            self.law(pointers, None)
        for name in self.of:
            self.of[name] = out[name + "_next"]
        self.pool = float(np.clip(self.pool + out["income"][:self.count].sum(), 0., 3.))

    def run(self, days, **more):
        for _ in range(round(days / .05)):
            self.step(**more)
        return self.of


@pytest.fixture(autouse=True)
def built():
    if not (PRODUCT / "plant-law-product.json").is_file():
        pytest.skip("the plant law is not compiled here (plant_law.py <folder>)")


def test_a_vine_grows_from_its_root_to_its_tip():
    vine = Vine()
    grown = vine.run(30.)["stem"][:vine.count].copy()
    assert np.all(np.diff(grown) <= 1e-9)
    assert grown[3] > .95 and grown[-1] < .5
    vine.run(400.)
    assert vine.of["stem"][:vine.count].min() > .95 and vine.of["leaf"][:vine.count].min() > .7
    assert vine.of["stem"][vine.count:].max() == 0.


def test_past_a_cut_it_withers_and_then_grows_back():
    vine = Vine()
    vine.run(400.)
    vine.step(cut=12)
    vine.run(8.)
    # Beyond the cut it is gone; the first segment after it is already a new one, on the living parent.
    assert vine.of["stem"][11] > .95 and vine.of["sap"][16:24].max() < .05 and vine.of["stem"][13:24].max() < .1
    vine.run(400.)
    assert vine.of["stem"][:24].min() > .95


def test_eaten_leaves_come_back_and_darkness_starves():
    vine = Vine()
    vine.run(400.)
    vine.step(bite=.8)
    assert vine.of["leaf"][:24].max() < .25
    vine.run(60.)
    assert vine.of["leaf"][:24].min() > .7
    before = vine.pool
    vine.run(5., light=0.)
    assert vine.pool < before


def test_without_water_it_withers():
    vine = Vine()
    vine.run(400.)
    vine.run(30., water=0.)
    assert vine.of["stem"][:24].max() < .1
