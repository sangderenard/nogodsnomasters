"""The dungeon's law and its creatures', as they are written: a place one can walk all of, and what hunts there."""
import numpy as np
import pytest
from scipy import ndimage

import dungeon
import dungeon_foes as df
import holodeck_rows as laws
from map_machine import CELL, SLICE, TILE

HERE, SIZE = (-3, 5), 7


@pytest.fixture(scope="module")
def pieces():
    rom = dungeon.constants()
    return {(i, k): laws.reference("dungeon_piece", **rom, cell=np.array([[i, k]], float)) for i in range(HERE[0], HERE[0] + SIZE) for k in range(HERE[1], HERE[1] + SIZE)}


@pytest.fixture(scope="module")
def height(pieces):
    return np.block([[pieces[HERE[0] + i, HERE[1] + k]["piece_ground"].reshape(CELL, CELL) for k in range(SIZE)] for i in range(SIZE)])


def test_every_room_can_be_walked_to(height):
    """Between rooms there is always a way, though from the rim of a part of it that way may lead outside."""
    parts, count = ndimage.label(height < 1)
    middle = parts[CELL:-CELL, CELL:-CELL]
    rooms = middle[middle > 0]
    assert (rooms == np.bincount(rooms).argmax()).mean() > 0.95 and count < 6


def test_what_is_drawn_is_what_is_stood_on(pieces):
    """Every floor tile has its two triangles at its own height, where the ground says."""
    for (i, k), made in list(pieces.items())[:6]:
        faces, ground = made["piece"][1:].reshape(SLICE, 13), made["piece_ground"].reshape(CELL, CELL)
        a, b = faces[:, 3:6] - faces[:, :3], faces[:, 6:9] - faces[:, :3]
        flat = faces[(np.ptp(faces[:, 1:9:3], axis=1) == 0) & (np.abs(a[:, 0] * b[:, 2] - a[:, 2] * b[:, 0]) > 1e-9)]
        corner = np.array([(i * CELL - CELL / 2) * TILE, (k * CELL - CELL / 2) * TILE])
        middle = flat[:, :9].reshape(-1, 3, 3).mean(1)
        tile = np.floor((middle[:, [0, 2]] - corner) / TILE).astype(int)
        floors = flat[:, 12] == 0
        inside = ((tile >= 0) & (tile < CELL)).all(1) & floors
        span = np.ptp(flat[:, 0:9:3], axis=1) < TILE * 1.01
        use = inside & span
        assert use.sum() == 2 * CELL * CELL
        assert np.allclose(middle[use, 1], ground[tuple(tile[use].T)])


@pytest.fixture(scope="module")
def hunt(height):
    rom, corner = df.foes_constants(), np.array([[-14.0, -14.0]])
    walker = np.argwhere(height[24:32, 24:32] < 1)[20] + 24
    player = np.array([[(walker[0] + 0.5) * TILE - 14, 1.6, (walker[1] + 0.5) * TILE - 14]])
    foes, scent, way = np.zeros((df.FOES, df.NUMBERS)), np.zeros((df.SPAN, df.SPAN)), []

    def turn(foes, scent, aim, n, living=6.0):
        return laws.reference("dungeon_foes", **rom, foes=foes, scent=scent, height=height, corner=corner, player=player, aim=aim, elapsed=0.05, living=living, clock=n / 20)

    for n in range(260):
        out = turn(foes, scent, np.zeros((1, 7)), n)
        foes, scent = out["foes_next"], out["scent_next"]
        way.append(foes)
    return turn, np.array(way), scent, player, corner


def test_they_come_by_the_open_way_and_keep_apart(hunt, height):
    _, way, _, player, corner = hunt
    there = way[..., 10] > 0
    tile = np.floor((way[..., :2] - corner) / TILE).astype(int)[there]
    assert (height[tuple(tile.T)] < 1).all()
    far = np.hypot(way[..., 0] - player[0, 0], way[..., 1] - player[0, 2])
    assert there[-1].all() and np.median(far[-1]) < 2.0 and far[there].min() > 0.4
    apart = np.linalg.norm(way[-1][:, None, :2] - way[-1][None, :, :2], axis=2)[np.triu_indices(df.FOES, 1)]
    assert apart.min() > 0.3


def test_a_shot_meets_the_first_of_them_or_a_wall(hunt):
    turn, way, scent, player, _ = hunt
    foes = way[-1]
    line = np.array([foes[0, 0], 0.8, foes[0, 1]]) - player[0]
    line /= np.linalg.norm(line)
    out = turn(foes, scent, np.array([[1, *player[0], *line]]), 300)
    hit = np.flatnonzero(out["foes_next"][:, 5] < foes[:, 5])
    assert len(hit) == 1
    up = turn(foes, scent, np.array([[1, *player[0], 0, 1, 0]]), 300)
    assert (up["foes_next"][:, 5] == foes[:, 5]).all() and up["reach"][0, 0] == pytest.approx(1.8, abs=0.31)
    weak = foes.copy()
    weak[:, 5] = 0.1
    assert turn(weak, scent, np.array([[1, *player[0], *line]]), 300)["downed"][0, 0] == 1


def test_none_are_left_when_none_are_wanted(hunt):
    turn, way, scent, *_ = hunt
    out = turn(way[-1], scent, np.zeros((1, 7)), 300, living=2.0)
    assert out["foes_next"][:, 10].tolist() == [1, 1, 0, 0, 0, 0]


def test_the_eye_draws_what_it_was_taught():
    inputs, wanted = df._pictures()
    weight, base, out, bias = df.networks()[1]
    said = np.tanh(inputs @ weight + base) @ out + bias
    assert ((said[:, 3] > 0.5) == (wanted[:, 3] > 0.5)).mean() > 0.92
