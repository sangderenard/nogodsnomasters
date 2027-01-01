"""The game card's own chips and the pistol's: what the creatures' law is given, and what goes out to be drawn."""
from struct import pack, unpack

import numpy as np
import pytest

import dungeon_foes as df
import laser_pistol
import map_machine as mm

DEEP = pack("8d", -1, 1, 0, 0, 0, 0, 0, 0)


def _lots(i, k):
    """The map machine's word on the pieces round piece (i, k): each has the ground of its own number."""
    slots, grounds = np.zeros((mm.RING, mm.RING, 3)), np.zeros((mm.RING, mm.RING, mm.CELL, mm.CELL))
    for a in range(i - 3, i + 4):
        for b in range(k - 3, k + 4):
            slots[a % mm.RING, b % mm.RING] = a, b, -1
            grounds[a % mm.RING, b % mm.RING] = _ground(a, b)
    return slots.tobytes() + grounds.tobytes()


def _ground(a, b):
    u, v = np.meshgrid(np.arange(mm.CELL) + a * mm.CELL, np.arange(mm.CELL) + b * mm.CELL, indexing="ij")
    return np.sin(u * 1.3) * np.cos(v * 0.7) / 4


class Card:
    def __init__(self):
        self.kept = (bytes(df.SPAN ** 2 * 8), bytes(df.SPAN ** 2 * 8), bytes(24), -1.0, 0.0, 100.0, 0.0, 0.0)

    def turn(self, place=(0, 0, 0), served=DEEP, shot=bytes(56), bite=0.0, downed=0.0, cell=(0, 0), dt=0.05):
        out = df.arena(_lots(*cell), pack("3d", *place), pack("5d", 0.1, 1.6, -0.2, 0, 0), served, shot, dt, bite, downed, 4.0, *self.kept)
        self.kept = out[5:]
        return out[:5]


def test_the_ground_lies_where_the_corner_says_and_the_scent_stays_on_it():
    card = Card()
    corner, player, *_ = card.turn()
    assert unpack("2d", corner) == (-14, -14) and unpack("3d", player) == (0.1, 1.6, -0.2)
    ground = np.frombuffer(card.kept[0]).reshape(df.SPAN, df.SPAN)
    assert np.array_equal(ground[24:32, 24:32], _ground(0, 0)) and np.array_equal(ground[:8, 48:], _ground(-3, 3))
    scent = np.zeros((df.SPAN, df.SPAN))
    scent[30, 28] = 0.7                                        # at tile (30 - 28, 28 - 28)
    card.kept = (card.kept[0], scent.tobytes(), *card.kept[2:])
    corner, *_ = card.turn((4.0, 0, -4.0), cell=(1, -1))
    assert unpack("2d", corner) == (-10, -18)
    assert np.argwhere(np.frombuffer(card.kept[1]).reshape(df.SPAN, df.SPAN)).tolist() == [[22, 36]]
    assert np.array_equal(np.frombuffer(card.kept[0]).reshape(df.SPAN, df.SPAN)[24:32, 24:32], _ground(1, -1))


def test_a_piece_that_is_not_made_is_a_wall():
    card = Card()
    card.turn((4.0, 0, 0), cell=(0, 0))                        # the pieces are still those round the last one
    ground = np.frombuffer(card.kept[0]).reshape(df.SPAN, df.SPAN)
    assert (ground[48:] == 9).all() and (ground[:48] < 1).all()


def test_a_shot_is_one_shot_and_the_score_is_kept():
    card = Card()
    shot = pack("7d", 3, 9, 9, 9, 0, 0, 1)
    assert unpack("7d", card.turn(shot=shot)[2])[0] == 0          # one from before it was switched on
    aim = unpack("7d", card.turn(shot=pack("7d", 4, 9, 9, 9, 0, 0, 1))[2])
    assert aim == (1, 0.1, 1.6, -0.2, 0, 0, 1)                    # from the eye in the place, not in the room
    assert unpack("7d", card.turn(shot=pack("7d", 4, 9, 9, 9, 0, 0, 1), downed=1.0)[2])[0] == 0
    assert card.kept[6] == 1
    for _ in range(200):
        living = card.turn(bite=1.0)[3]
        if living == 0:
            break
    assert card.kept[5:7] == (100.0, 0.0) and living == 0           # it is over, and peace for a while


def test_nothing_runs_in_another_place():
    card = Card()
    assert card.turn(served=pack("8d", 2, 1, 0, 0, 0, 0, 0, 0))[3:] == (0.0, 0.0)


def test_each_creature_has_a_slice_and_a_shot_comes_first():
    sprite, still = np.random.default_rng(1).random((mm.SLICE + 1, mm.WIDTH)).tobytes(), bytes(56)
    turn, seen = 0.0, []
    for _ in range(df.FOES):
        out, turn, glow = df.tell(sprite, still, 5.0, DEEP, 0.016, turn, 0.0)
        seen.append(unpack("3d", out[:24]))
        assert out[24:] == sprite[24:]
    assert seen == [(mm.RING ** 2 + k, df.TRACE + 1, -1) for k in range(df.FOES)] and turn == df.FOES
    out, turn, glow = df.tell(sprite, still, 5.0, DEEP, 0.016, turn, 0.0)           # then the trace's own turn, with nothing there
    assert unpack("3d", out[:24])[0] == df.TRACE and not any(np.frombuffer(out)[3:]) and turn == 0
    out, turn, glow = df.tell(sprite, pack("7d", 1, 0, 1.6, 0, 0, 0, 1), 5.0, DEEP, 0.016, turn, 0.0)
    drawn = np.frombuffer(out).reshape(-1, mm.WIDTH)
    assert drawn[0, 0] == df.TRACE and len(out) == len(sprite) and glow > 0 and turn == 0
    assert drawn[1:, 2:9:3].max() == pytest.approx(5.0, abs=0.05)              # it ends where the shot did
    while glow > 0:
        out, turn, glow = df.tell(sprite, still, 5.0, DEEP, 0.016, turn, glow)
    assert unpack("3d", out[:24])[0] == df.TRACE and not any(np.frombuffer(out)[3:])


def test_pick_says_what_is_under_the_creature():
    foes = np.zeros((df.FOES, df.NUMBERS))
    foes[2, :2] = 1.2, -3.4
    height = np.zeros((df.SPAN, df.SPAN))
    height[30, 21] = 0.18                                    # x 1.2 is tile 2 of 28 on, z -3.4 tile -7
    foe, ground = df.pick(foes.tobytes(), height.tobytes(), pack("2d", -14, -14), 2.0)
    assert unpack("2d", foe[:16]) == (1.2, -3.4) and ground == 0.18


def test_the_pistol_fires_for_whoever_has_it_in_hand():
    people, wide, item = 32, 10, 5.0
    pull = pack("2I6d", 1, 0, 1, 2, 3, 0, 0, 1)
    bag = np.zeros(people * (wide + 1))
    ask = lambda: laser_pistol.fire(pull, 1.0, bag.tobytes(), float(people), item, bytes(56))          # noqa: E731
    assert ask()[0] == 0
    bag[people + wide + 3] = item                            # they carry it, and have something else in hand
    bag[1] = 1
    assert ask()[0] == 0
    bag[1] = 4
    due, shot = ask()
    assert due == 1 and unpack("7d", shot) == (1, 1, 2, 3, 0, 0, 1)


def test_the_card_has_the_maps_numbers():
    import dungeon

    assert all(getattr(df, name) == getattr(mm, name) for name in ("CELL", "TILE", "ROUND", "RING", "SLICE", "WIDTH", "GUESTS")) and df.DAIS == dungeon.DAIS


def test_a_chips_program_runs_alone():
    """Only its own file goes with the level: at its head it may name Python's own modules, numpy, and what the engine shop has had for good."""
    import ast
    import sys
    from pathlib import Path

    import holodeck_machines as machines

    units = (*machines.UNITS, machines.PACKED, machines.HANDSET, machines.SIDEARM)
    programs = {chip.source.partition(":")[0] for unit in units for chip in machines.circuit(unit).chips().values() if chip.kind == "python"}
    assert "dungeon_foes" in programs
    for name in programs:
        tree = ast.parse(Path(machines.__file__).with_name(name + ".py").read_text(encoding="utf-8"))
        heads = {a.name.partition(".")[0] for n in tree.body if isinstance(n, ast.Import) for a in n.names} | {n.module.partition(".")[0] for n in tree.body if isinstance(n, ast.ImportFrom)}
        assert heads <= {*sys.stdlib_module_names, "numpy", "hydraulics"}, name
