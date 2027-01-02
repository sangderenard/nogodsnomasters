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


CALM = 0.0, 24.0, 100.0, b"", bytes(24), b"", b""            # what only who is trapped is shown


class Card:
    def __init__(self, evil=0.0, rounds=24.0):
        self.evil, self.rounds = evil, rounds
        self.kept = (bytes(df.SPAN ** 2 * 8), bytes(df.SPAN ** 2 * 8), bytes(24), -1.0, 0.0, 100.0, 0.0, 0.0)

    def turn(self, place=(0, 0, 0), served=DEEP, shot=bytes(56), bite=0.0, downed=0.0, cell=(0, 0), dt=0.05):
        out = df.arena(_lots(*cell), pack("3d", *place), pack("5d", 0.1, 1.6, -0.2, 0, 0), served, shot, dt, bite, downed, 4.0, self.evil, self.rounds, *self.kept)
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
        out, turn, glow = df.tell(sprite, still, 5.0, DEEP, 0.016, *CALM, turn, 0.0)
        seen.append(unpack("3d", out[:24]))
        assert out[24:] == sprite[24:]
    assert seen == [(mm.RING ** 2 + k, df.MARKS + 1, -1) for k in range(df.FOES)] and turn == df.FOES
    out, turn, glow = df.tell(sprite, still, 5.0, DEEP, 0.016, *CALM, turn, 0.0)           # then the trace's own turn, with nothing there
    assert unpack("3d", out[:24])[0] == df.TRACE and not any(np.frombuffer(out)[3:]) and turn == 0
    out, turn, glow = df.tell(sprite, pack("7d", 1, 0, 1.6, 0, 0, 0, 1), 5.0, DEEP, 0.016, *CALM, turn, 0.0)
    drawn = np.frombuffer(out).reshape(-1, mm.WIDTH)
    assert drawn[0, 0] == df.TRACE and len(out) == len(sprite) and glow > 0 and turn == 0
    assert drawn[1:, 2:9:3].max() == pytest.approx(5.0, abs=0.05)              # it ends where the shot did
    while glow > 0:
        out, turn, glow = df.tell(sprite, still, 5.0, DEEP, 0.016, *CALM, turn, glow)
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


REMOTE, EMPTY = 7.0, bytes(df.SPARES * 24)


class Trap:
    """`trapped`, turn after turn, for one person of two with three pockets each."""
    def __init__(self):
        self.kept = 0.0, 24.0, EMPTY, 0.0, 0.0, 0.0
        self.height = np.zeros((df.SPAN, df.SPAN))

    def turn(self, *pockets, served=DEEP, fired=0.0, health=100.0, at=(0.0, 0.0), dt=0.05):
        bag = pack("8d", 1, 0, *pockets, *(0.0,) * (6 - len(pockets)))
        out = df.trapped(served, bag, 2.0, REMOTE, pack("7d", fired, *(0.0,) * 6), health, self.height.tobytes(), pack("2d", -14, -14), pack("3d", at[0], 1.6, at[1]), dt, *self.kept)
        self.kept = out[3:]
        return out[:3]


def test_with_the_remote_in_a_pocket_it_is_a_game():
    trap = Trap()
    for health in (100.0, 30.0, 0.0):
        assert trap.turn(3.0, REMOTE, health=health, fired=1.0) == (0.0, 0.0, 0.05) and trap.kept[:2] == (0.0, 24.0)


def test_without_it_the_cells_run_out_and_spare_ones_lie_about():
    trap = Trap()
    trap.turn(3.0)
    assert trap.kept[0] == 1.0
    for k in range(30):
        trap.turn(3.0, fired=float(trap.kept[1] > 0))
    assert trap.kept[1] == 0.0
    for _ in range(int(3.5 * df.LYING / 0.05)):
        trap.turn(3.0)
    lie = np.frombuffer(trap.kept[2]).reshape(-1, 3)
    assert lie[:, 2].all() and (np.hypot(*lie[:, :2].T) > 4.0).all() and trap.kept[1] == 0.0
    trap.turn(3.0, at=tuple(lie[1, :2]))
    assert trap.kept[1] == df.ROUNDS and np.frombuffer(trap.kept[2]).reshape(-1, 3)[1, 2] == 0.0


def test_a_spare_cell_lies_where_they_can_see_it():
    m, r = df.SPAN // 2, 3
    for gap in ((m - r, m), (m + r, m), (m, m - r), (m, m + r)):         # a wall all round them, with one way through it
        trap = Trap()
        wall = trap.height
        wall[m - r:m + r + 1, [m - r, m + r]] = wall[[m - r, m + r], m - r:m + r + 1] = 9.0
        wall[gap] = 0.0
        for _ in range(int(3.5 * df.LYING / 0.05)):
            trap.turn(3.0)
        lie = np.frombuffer(trap.kept[2]).reshape(-1, 3)
        assert lie[:, 2].all()
        for x, z, _ in lie:
            line = ((np.linspace(0, 1, 400)[:, None] * (x, z) + 14.0) // df.TILE).astype(int)
            assert (wall[line[:, 0], line[:, 1]] > 1.0).mean() < 0.02          # past a wall's edge at most, never through one (0.5 m in 10)


def test_the_lamps_go_down_with_them_and_they_wake_before_the_menu():
    trap = Trap()
    assert trap.turn(3.0)[0] == 0.0 and 0.2 < trap.turn(3.0, health=50.0)[0] < 0.3
    dims = [trap.turn(3.0, health=0.0)[:2] for _ in range(60)]
    assert dims[0][1] == 0.0 and dims[-1] == (1.0, 1.0) and all(a[0] <= b[0] + 0.2 for a, b in zip(dims, dims[1:]))
    menu = pack("8d", 2, 1, 0, 0, 0, 0, 0, 0)
    light = [trap.turn(3.0, served=menu)[:2] for _ in range(100)]
    assert all(over == 0.0 for _, over in light) and light[0][0] > 0.9 and light[-1][0] == 0.0 and trap.kept[1] == 24.0


def test_who_is_trapped_is_hurt_more_and_gets_no_second_life():
    calm, evil = Card(), Card(evil=1.0)
    for card in (calm, evil):
        card.turn()
        card.turn(bite=1.0)
    assert 100 - evil.kept[5] == pytest.approx(df.WORSE * (100 - calm.kept[5]))
    living = [evil.turn(bite=1.0, dt=0.25)[3] for _ in range(4 * 9 * df.FOES)]
    assert evil.kept[5] == 0.0 and living[0] == 2.0 and living[-1] == df.FOES and all(b - a in (0.0, 1.0) for a, b in zip(living, living[1:]))
    shot = pack("7d", 1, 0, 0, 0, 0, 0, 1)
    for rounds, fires in ((0.0, 0.0), (1.0, 1.0)):
        card = Card(evil=1.0, rounds=rounds)
        card.turn()
        assert unpack("7d", card.turn(shot=shot)[2])[0] == fires


def test_the_marks_at_their_feet_have_a_turn_of_their_own():
    sprite, still = np.random.default_rng(1).random((mm.SLICE + 1, mm.WIDTH)).tobytes(), bytes(56)
    height, turn, seen, glow = np.zeros((df.SPAN, df.SPAN)).tobytes(), 0.0, {}, 0.0
    spare = pack("9d", 3.0, 2.0, 1.0, *(0.0,) * 6)
    for _ in range(df.FOES + 2):
        out, turn, glow = df.tell(sprite, still, 5.0, DEEP, 0.016, 1.0, 7.0, 40.0, spare, pack("3d", 1, 1.6, 1), height, pack("2d", -14, -14), turn, glow)
        rows = np.frombuffer(out).reshape(-1, mm.WIDTH)
        seen[int(rows[0, 0])] = rows[1:]
    assert sorted(seen) == [*range(mm.RING ** 2, mm.RING ** 2 + df.FOES), df.TRACE, df.MARKS] and turn == 0.0
    marks = seen[df.MARKS][np.any(seen[df.MARKS], 1)]
    assert len(marks) == 4 * (7 + 8) + 2 * 16 and marks[:, 2:9:3].max() < 4.0
    was, now = np.frombuffer(sprite).reshape(-1, mm.WIDTH)[1:, 9:12], seen[mm.RING ** 2][:, 9:12]
    blue = was[:, 2] > 2 * was[:, 0]
    assert blue.sum() > 9 and (now[blue, 0] > 1.5 * now[blue, 1:].max(1)).all()          # what was blue is red
