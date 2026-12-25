"""The garage's pit, wheel bed and floor: real sizes, and a closed floor at any wheelbase."""
import numpy as np
import pytest

import house_lab as lab
from house_parts import service_deck

WIDTH = 5.48


def _boxes(parts, role):
    return [(np.asarray(p.position) - p.half_extent_m, np.asarray(p.position) + p.half_extent_m)
            for p in parts if p.part_role == role]


def test_the_pit_takes_a_published_dyno():
    x0, x1, z0, z1 = lab.pit_extent(lab.pit_bounds(WIDTH))
    assert z1 - z0 == pytest.approx(2.34)                       # Dynojet 424: a pit 92 in across and 4.52 m long
    assert 4.3 < x1 - x0 < 4.6
    assert 0.76 <= lab.TRENCH_WIDTH <= 0.92                     # an inspection pit between its walls
    assert np.allclose(np.divide(lab.WHEELBASE_RANGE, 0.0254), (88, 130), atol=0.05)
    assert np.allclose(np.divide(lab.TRACK, 0.0254), (18, 88), atol=0.05)


@pytest.mark.parametrize("wheelbase", (lab.WHEELBASE_RANGE[0], 2.45, lab.WHEELBASE, 3.0, lab.WHEELBASE_RANGE[1]))
def test_the_front_bed_moves_and_its_covers_close_the_rest_of_the_well(wheelbase):
    parts = lab.dyno_train(WIDTH, wheelbase, depth=3.0).parts
    drums = {axle: [p.position[0] for p in parts if p.part_role == "dyno-roller" and p.attributes["axle"] == axle]
             for axle in ("rear", "front")}
    assert np.mean(drums["rear"]) - np.mean(drums["front"]) == pytest.approx(wheelbase)
    well = lab.pit_bounds(WIDTH)[2]
    walked = sorted((p.position[0] - p.attributes["walk_half_extent_m"][0], p.position[0] + p.attributes["walk_half_extent_m"][0])
                    for p in parts if "walk_half_extent_m" in p.attributes and p.position[0] < well[1])
    assert walked[0][0] <= well[0] + lab.EDGE + 0.006 and walked[-1][1] >= well[1] - lab.EDGE - 0.006
    assert all(b[0] - a[1] <= 0.006 for a, b in zip(walked, walked[1:]))


def test_a_wheelbase_past_the_rails_is_refused():
    with pytest.raises(ValueError):
        lab.dyno_train(WIDTH, 3.5)


def test_every_opening_is_carried_and_the_deck_stays_out_of_it():
    pit = lab.pit_bounds(WIDTH)
    steel = service_deck(WIDTH, pit, (lab.BAY_BACK, lab.BAY_FRONT, 3.0)).parts
    for low, high in _boxes(steel, "steel-deck") + _boxes(steel, "floor-beam"):
        for a, b, c, d in pit:
            assert not (low[0] < b - 1e-6 and high[0] > a + 1e-6 and low[2] < d - 1e-6 and high[2] > c + 1e-6)
    assert len(_boxes(steel, "floor-post")) == 6
