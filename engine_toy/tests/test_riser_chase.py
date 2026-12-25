"""The bedroom floor's cables climb in one stud bay, open in both walls that stand one above the other."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from home_services import CHASE_WALLS, riser_chase, upper_route  # noqa: E402


def _wall(prefix, studs, skins, y):
    part = lambda name, z, half: {"identity": prefix + name, "reference_position": [20.4, y, z],    # noqa: E731
                                  "body_half_extent_m": [.07, 1.5, half]}
    return [part(f"stud_{k}", z, .02) for k, z in enumerate(studs)] + \
           [part(f"skin_1_{k}", (a + b) / 2, (b - a) / 2) for k, (a, b) in enumerate(skins)]


def test_the_bay_is_clear_of_studs_and_doorways_on_both_floors():
    lower = _wall(CHASE_WALLS[0], (-1., -.6, -.2), [(-1.2, 1.)], 4.5)
    upper = _wall(CHASE_WALLS[1], (-.7, -.1), [(-.9, 2.)], 7.7)
    x, low, high = riser_chase({"nodes": lower + upper})
    assert x == pytest.approx(20.4) and (low, high) == pytest.approx((-.08, 1.))
    route = np.array(upper_route((x, low, high), 3, (2., 2.9, 1.8), 2.85, 25., -2.4, 6.31, 2.76))
    climb = route[1:3]
    assert np.all(climb[:, 0] == x) and low < climb[0, 2] < high and climb[1, 1] > 6.31 + 2.76
    # above the ceilings until it comes down in its own wall
    assert np.all(route[2:, 1] > 6.31 + 2.76)


def test_a_house_without_one_says_so():
    with pytest.raises(ValueError):
        riser_chase({"nodes": _wall(CHASE_WALLS[0], (0.,), [(-.1, .1)], 4.5) + _wall(CHASE_WALLS[1], (0.,), [(3., 4.)], 7.7)})
