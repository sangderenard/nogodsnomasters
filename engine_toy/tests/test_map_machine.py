"""The map machine's chips on a place that is made up as somebody walks through it."""
from struct import pack, unpack

import numpy as np
import pytest

import map_machine as mm

RING, CELL, SIZE = mm.RING, mm.CELL, (mm.SLICE + 1) * mm.WIDTH


def _height(a, b):
    """The place itself: the height of a tile, from its number alone."""
    return np.floor(3 * np.sin(12.9 * a + 78.2 * b) ** 2) / 4


def _piece(cell):
    i, k = unpack("2d", cell)
    a, b = np.meshgrid(np.arange(CELL) + i * CELL - CELL / 2, np.arange(CELL) + k * CELL - CELL / 2, indexing="ij")
    drawn = np.zeros((mm.SLICE + 1, mm.WIDTH))
    drawn[1:] = i + 1000 * k
    return drawn.tobytes(), _height(a, b).tobytes()


class Machine:
    """The unit's program, turn by turn, with whoever takes the place saying what it holds."""
    def __init__(self):
        self.made, self.pieces, self.grounds = bytes(RING * RING * 24), bytes(RING * RING * SIZE * 8), bytes(RING * RING * CELL * CELL * 8)
        self.sent, self.since, self.asked, self.cursor, self.held, self.near, self.slices, self.cells = bytes(32), 0.0, 0.0, 0.0, bytes(32), None, [], []

    def turn(self, at, source=-1.0):
        place, served = pack("3d", at[0], 0.0, at[1]), pack("8d", source, 1, 0, 0, 0, 0, 0, 0)
        cell, due, ready, self.made = mm.seek(place, served, self.made)
        slot = 0.0
        if due:
            self.cells.append(unpack("2d", cell))
            slot, lots, self.pieces, self.grounds = mm.keep(cell, served, *_piece(cell), self.made, self.pieces, self.grounds)
        near_due, draw_due, slice_due, self.sent, self.since, self.asked = mm.ask(place, 1 / 60, self.held, 0.0, 0.0, 0.0, served, due, ready, self.sent, self.since, self.asked)
        if near_due:
            self.near, self.held = np.frombuffer(mm.near(bytes(0), bytes(0), self.made, self.grounds, self.sent)).reshape(-1, 9), self.sent
        if slice_due:
            out, self.cursor, _ = mm.draw(bytes(0), bytes(0), bytes(0), self.pieces, served, bytes(0), bytes(0), bytes(0), draw_due, due, slot, self.cursor, 0.0)
            self.slices.append(np.frombuffer(out).reshape(mm.SLICE + 1, mm.WIDTH))
        return due


def _right(near):
    x, z = near[0, :2]
    faces = near[1:].reshape(mm.SIDE, mm.SIDE, mm.FACES, 9)
    a, b = np.meshgrid(np.arange(x, x + mm.SIDE), np.arange(z, z + mm.SIDE), indexing="ij")
    for k in range(2):
        assert np.array_equal(faces[:, :, k, 1], _height(a, b)) and np.array_equal(faces[:, :, k, 4], faces[:, :, k, 1])
        assert np.array_equal(faces[:, :, k, 0], a * mm.TILE) and np.array_equal(faces[:, :, k, 2], b * mm.TILE)
    assert not faces[:, :, 2:].any()


def test_who_walks_always_has_the_right_ground_and_the_nearest_piece_first():
    machine, at, dice = Machine(), np.zeros(2), np.random.default_rng(2)
    way = 0.0
    for step in range(1500):
        way += dice.normal(0, 0.12)
        at = at + 6.0 / 60 * np.array([np.cos(way), np.sin(way)])         # six metres a second
        machine.turn(at)
        if step > 10:                                                     # after a sixth of a second there is ground
            _right(machine.near)
            x, z = machine.near[0, :2] * mm.TILE
            assert (np.abs(at - (x, z) - mm.SIDE * mm.TILE / 2) < mm.SIDE * mm.TILE / 2 - mm.REACH + 0.51).all()
    assert machine.cells[0] == (0, 0) and len(machine.cells) > 100


def test_a_piece_has_its_slot_and_is_drawn_as_soon_as_it_is_made():
    machine = Machine()
    while machine.turn((0.0, 0.0)):
        i, k = machine.cells[-1]
        drawn = machine.slices[-1]
        assert drawn[0, :3].tolist() == [i % RING * RING + k % RING, RING * RING + mm.GUESTS, -1] and (drawn[1:] == i + 1000 * k).all()
    assert len(machine.cells) == (2 * mm.ROUND + 1) ** 2 == len(set(machine.cells))
    assert len(machine.cells) <= RING * RING                             # no two of them want one slot
    before = len(machine.slices)
    for _ in range(60 * 5):
        machine.turn((0.0, 0.0))
    assert len(machine.cells) == 49 and before + 60 < len(machine.slices) < before + 110      # then it goes round, at its own pace


def test_it_is_the_same_place_when_one_comes_back_and_another_after_another():
    machine = Machine()
    for x in (0.0, 60.0, 0.0):
        for _ in range(60):
            machine.turn((x, 0.0))
        _right(machine.near)
    made = len(machine.cells)
    for _ in range(60):
        machine.turn((0.0, 0.0), -2.0)
    assert len(machine.cells) == made + 49


@pytest.mark.parametrize("source", [0.0, 1.0, 2.0])
def test_a_place_in_the_rom_needs_no_piece(source):
    cell, due, ready, made = mm.seek(pack("3d", 1, 0, 2), pack("8d", source, 1, 0, 0, 0, 0, 0, 0), bytes(RING * RING * 24))
    assert (due, ready) == (0.0, 1.0) and not any(made)
