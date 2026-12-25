"""The bright studio's set uses the room it stands in."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import building_parts as b  # noqa: E402

FRONT, WIDTH = 6.83, 6.96


@pytest.fixture(scope="module")
def boxes():
    room = b.photo_studio(east_wall=False, studio_service=True, inset_panel=True,
                          front_extension=(WIDTH, FRONT), back=b.DARK_BACK)
    out = {}
    for n in room.document["nodes"]:
        half = n.get("body_half_extent_m")
        if half is None:
            continue
        reach = np.abs(np.asarray(n.get("box_axes", np.eye(3)), float).reshape(3, 3).T) @ np.asarray(half, float)
        at = np.asarray(n["reference_position"], float)
        out[n["identity"]] = (at - reach, at + reach)
    return out


def span(boxes, *names):
    held = [v for k, v in boxes.items() if any(k == n or k.startswith(n + "/") for n in names)]
    assert held, names
    return np.min([lo for lo, _ in held], axis=0), np.max([hi for _, hi in held], axis=0)


STANDING = ("key_left", "key_right", "fill_head", "fill_modifier", "kicker_left", "kicker_right", "background",
            "product_stage", "studio_camera", "oblique_camera")


def test_backdrop_hangs_on_the_rear_wall(boxes):
    lo, hi = boxes["shell/photo-studio-shell.sweep"]
    assert b.DARK_BACK <= lo[2] and hi[2] < b.DARK_BACK + .1


def test_set_reaches_through_the_room(boxes):
    lo, hi = span(boxes, *STANDING)
    assert hi[2] - lo[2] > .5 * (FRONT - b.DARK_BACK)
    assert lo[0] > .5 and hi[0] < b.CUTAWAY_RIGHT - b.CUTAWAY_DIVIDER - .7


def test_ways_through_stay_open(boxes):
    # (x, z) floor that has to stay clear: the electrical panel's front, and the walk from the arch to the office door
    for x0, x1, z0, z1 in ((0, .95, 1.4, 2.6), (5.45, 6.2, -2.9, 4.4), (5.45, 6.9, 4.5, 5.9)):
        for name in STANDING:
            lo, hi = span(boxes, name)
            assert hi[0] <= x0 or lo[0] >= x1 or hi[2] <= z0 or lo[2] >= z1, (name, (x0, x1, z0, z1))


def test_lights_face_the_subject():
    stand = b.STUDIO_SETS["open"]
    for name in ("key_left", "key_right", "fill", "kicker_left", "kicker_right"):
        x, z, yaw = stand[name]
        toward = math.degrees(math.atan2(stand["stage"][0] - x, stand["stage"][1] - z))
        assert abs((toward - yaw + 180) % 360 - 180) < 2, name


@pytest.mark.parametrize("light", ("underlight/modifier", "ceiling_fixture/modifier"))
def test_softboxes_over_and_under_lie_along_the_table(boxes, light):
    (lo, hi), = [v for k, v in boxes.items() if k.startswith(light) and k.endswith(".front_diffuser")]
    table_lo, table_hi = boxes["product_stage/product-stage.top"]
    assert hi[0] - lo[0] > 1.3 * (hi[2] - lo[2])
    assert table_lo[0] < lo[0] and hi[0] < table_hi[0]


def test_the_close_room_keeps_its_set():
    room = b.photo_studio()
    at = {n["identity"]: n["reference_position"] for n in room.document["nodes"]}
    assert np.allclose(at["product_stage/product-stage.top"], (3.12, 1.2025, 1.60))
    assert np.allclose(at["shell/photo-studio-shell.sweep"], (3.10, 1.285, .0305))
