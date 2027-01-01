"""What lives in a dungeon (dungeon.py): a few creatures about whoever walks there, on a card of their own (holodeck_machines.GAME).

They are nowhere but on the part of the map that the map machine keeps. One whose tile is let go is gone, and another comes up somewhere
else that can be reached. `foes` is one turn of all of them: the walker's scent runs through the open tiles, a tile's strength .96 of its
best neighbour's, so it leads round corners by the shortest way; a small network takes the scent, three feelers and how the creature is,
and says how it turns and how fast it goes. `sprite` is another network, from a dot's place, the kind and the moment to the dot's colour:
it was taught four kinds of two poses each and is asked for what lies between them, so no two moments look quite the same.

Whoever starts a game with the remote in nobody's pocket is shut in with it, and then it turns on them (`trapped`): all that lives there
comes, redder and faster, their bites stay and the room's lamps go down with what is left of the player; the pistol shoots what is in its
two cells and no more, and a spare one lies about here and there. At nothing it goes dark, and they wake before the menu, still shut in.

`arena` puts the map's pieces together for the law. `tell` gives the drawing out, one creature a message, the shot's trace, and round
the feet of who is trapped what is left of them and of their cells.
"""

from functools import lru_cache
from itertools import product
from math import floor
from struct import pack, unpack

import numpy as np

# The map machine's numbers and a dais's height (map_machine.py, dungeon.py), said again: a chip's program runs alone, from the level's package.
CELL, TILE, ROUND, RING, SLICE, WIDTH, GUESTS, DAIS = 8, 0.5, 3, 8, 512, 13, 8, 0.18

FOES, NUMBERS = GUESTS - 2, 12              # creatures; numbers each: x, z, which way (2), speed, health, moment, kind, hurt, rest, there, wanted
SPAN = (2 * ROUND + 1) * CELL      # tiles a side of the map that is kept
STEPS = 8                          # tiles the scent runs in a turn
FADE = 0.96
FEEL, RIM = 0.6, 0.22              # metres to a feeler's end, and from a creature's middle to its side
TALL, WIDE = 15, 16                # dots of a sprite
DOT = 0.09                         # metres
RAY, RAY_STEP = 48, 0.3            # how far a shot is followed, and how finely
HARM = 0.34
BRAIN, EYE = 96, 640               # what each network has between its two layers

FOES_SOURCE = f"""
def dungeon_foes_row(foes, scent, height, corner, player, aim, elapsed, living, clock, tiles, up, down, line, number, brain_w, brain_b, brain_v, brain_c, slots, feel):
    dt = elapsed.clamp(min=1e-4, max=0.05)
    open_ = ((1.0 - height) * 1e9).clamp(min=0.0, max=1.0)
    here_x = ((0.5 - (tiles - ((player[:, 0:1] - corner[:, 0:1]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    here_z = ((0.5 - (tiles - ((player[:, 2:3] - corner[:, 1:2]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    source = here_x.swapaxes(0, 1) @ here_z
    trail = scent
    for _ in range({STEPS}):
        trail = open_ * (((up @ trail).maximum(down @ trail)).maximum((trail @ up).maximum(trail @ down)) * {FADE!r}).maximum(source)
    x = foes[:, 0:1]
    z = foes[:, 1:2]
    c = foes[:, 2:3]
    s = foes[:, 3:4]
    speed = foes[:, 4:5]
    health = foes[:, 5:6]
    moment = foes[:, 6:7]
    kind = foes[:, 7:8]
    hurt = foes[:, 8:9]
    rest = foes[:, 9:10]
    there = foes[:, 10:11]
    at_x = ((0.5 - (tiles - ((x - corner[:, 0:1]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    at_z = ((0.5 - (tiles - ((z - corner[:, 1:2]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    east = ((at_x @ up @ trail) * at_z).sum(dim=1, keepdim=True)
    west = ((at_x @ down @ trail) * at_z).sum(dim=1, keepdim=True)
    south = ((at_x @ trail) * (at_z @ up)).sum(dim=1, keepdim=True)
    north = ((at_x @ trail) * (at_z @ down)).sum(dim=1, keepdim=True)
    best = east.maximum(west).maximum(south.maximum(north))
    pull_x = east.maximum(best * 0.93) - west.maximum(best * 0.93)
    pull_z = south.maximum(best * 0.93) - north.maximum(best * 0.93)
    # near enough to be seen it is the walker's own place that draws it
    to_x = player[:, 0:1] - x
    to_z = player[:, 2:3] - z
    far = (to_x * to_x + to_z * to_z + 1e-6).sqrt()
    close = ((1.2 - far) * 1e9).clamp(min=0.0, max=1.0)
    size = (pull_x * pull_x + pull_z * pull_z).sqrt() + 1e-9
    pull_x = (1.0 - close) * pull_x / size + close * to_x / far
    pull_z = (1.0 - close) * pull_z / size + close * to_z / far
    # and they keep off one another
    gap_x = x - x.swapaxes(0, 1)
    gap_z = z - z.swapaxes(0, 1)
    push = ((1.0 - (gap_x * gap_x + gap_z * gap_z) * 0.8).clamp(min=0.0, max=1.0) * there.swapaxes(0, 1)) / (gap_x * gap_x + gap_z * gap_z + 0.0005).sqrt()
    want = ((far - 0.9) * 2.0).clamp(min=0.15, max=1.0)
    pull_x = want * pull_x + 1.2 * (push * gap_x).sum(dim=1, keepdim=True)
    pull_z = want * pull_z + 1.2 * (push * gap_z).sum(dim=1, keepdim=True)
    size = (pull_x * pull_x + pull_z * pull_z).sqrt().maximum(1.0)
    pull_x = pull_x / size
    pull_z = pull_z / size
    ahead = pull_x * c + pull_z * s
    side = pull_z * c - pull_x * s
    # three feelers: straight on and to both sides
    feel_x = c @ feel[0:1, :] - s @ feel[1:2, :] + x
    feel_z = s @ feel[0:1, :] + c @ feel[1:2, :] + z
    felt = {{FELT}}
    a = foes[:, 8:9] * 1.0
    senses = (ahead * slots[0:1, 0:10] + side * slots[1:2, 0:10] + felt_0 * slots[2:3, 0:10] + felt_1 * slots[3:4, 0:10] + felt_2 * slots[4:5, 0:10]
              + (far * 0.25).tanh() * slots[5:6, 0:10] + a * slots[6:7, 0:10] + health * slots[7:8, 0:10]
              + (moment * 1.7 + kind * 9.0).sin() * slots[8:9, 0:10] + kind * slots[9:10, 0:10])
    says = (senses @ brain_w + brain_b).tanh() @ brain_v + brain_c
    turn = says[:, 0:1].clamp(min=-1.0, max=1.0) * 5.0 * dt
    gas = says[:, 1:2].clamp(min=0.0, max=1.0)
    turned_c = c * turn.cos() - s * turn.sin()
    turned_s = s * turn.cos() + c * turn.sin()
    long = (turned_c * turned_c + turned_s * turned_s).sqrt().maximum(1e-9)    # one that is not there faces nowhere
    turned_c = turned_c / long
    turned_s = turned_s / long
    faster = speed + ((1.3 + 0.9 * kind) * gas * (1.0 - 0.8 * hurt) - speed) * (6.0 * dt).clamp(min=0.0, max=1.0)
    # up against the walker it may still step aside or back
    held = ((far - 0.85) * 1e9).clamp(min=0.0, max=1.0).maximum(((turned_c * to_x + turned_s * to_z - 0.2 * far) * -1e9).clamp(min=0.0, max=1.0))
    go_x = turned_c * faster * held * dt
    go_z = turned_s * faster * held * dt
    # a side at a time, so that a wall is slid along
    lean_x = go_x + {RIM!r} * (go_x * 1e9).clamp(min=-1.0, max=1.0)
    lean_z = go_z + {RIM!r} * (go_z * 1e9).clamp(min=-1.0, max=1.0)
    next_x = ((0.5 - (tiles - ((x + lean_x - corner[:, 0:1]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    x1 = x + go_x * ((next_x @ open_) * at_z).sum(dim=1, keepdim=True)
    at_x = ((0.5 - (tiles - ((x1 - corner[:, 0:1]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    next_z = ((0.5 - (tiles - ((z + lean_z - corner[:, 1:2]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    z1 = z + go_z * ((at_x @ open_) * next_z).sum(dim=1, keepdim=True)
    # the shot: what it meets first, a wall or one of them
    rel_x = x1 - aim[:, 1:2]
    rel_y = 0.8 - aim[:, 2:3]
    rel_z = z1 - aim[:, 3:4]
    along = rel_x * aim[:, 4:5] + rel_y * aim[:, 5:6] + rel_z * aim[:, 6:7]
    off = rel_x * rel_x + (0.45 * rel_y + 0.0 * rel_x) * (0.45 * rel_y) + rel_z * rel_z - along * along
    ray_x = ((0.5 - (tiles - ((aim[:, 1:2] + aim[:, 4:5] * line - corner[:, 0:1]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    ray_z = ((0.5 - (tiles - ((aim[:, 3:4] + aim[:, 6:7] * line - corner[:, 1:2]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    ray_y = aim[:, 2:3] + aim[:, 5:6] * line
    into = ((((ray_x @ height) * ray_z).sum(dim=1, keepdim=True) - ray_y) * 1e9).clamp(min=0.0, max=1.0)
    into = into.maximum((-1e9 * ray_y).clamp(min=0.0, max=1.0)).maximum(((ray_y - 3.2) * 1e9).clamp(min=0.0, max=1.0))
    walled = (((along - line.swapaxes(0, 1)) * 1e9).clamp(min=0.0, max=1.0) @ into).clamp(min=0.0, max=1.0)
    could = aim[:, 0:1] * there * (along * 1e9).clamp(min=0.0, max=1.0) * ((0.36 - off) * 1e9).clamp(min=0.0, max=1.0) * (1.0 - walled)
    behind = (((along - along.swapaxes(0, 1) - 1e-9) * 1e9).clamp(min=0.0, max=1.0) @ could).clamp(min=0.0, max=1.0)
    struck = could * (1.0 - behind)
    reach = (line + 1e3 * (1.0 - into)).min(dim=0, keepdim=True).minimum((along + 1e3 * (1.0 - struck)).min(dim=0, keepdim=True)).minimum({RAY * RAY_STEP!r})
    health1 = health - {HARM!r} * struck
    hurt1 = (hurt - 2.5 * dt).clamp(min=0.0, max=1.0).maximum(struck)
    down_ = there * (health1 * -1e9).clamp(min=0.0, max=1.0)
    on_map = ((at_x @ open_) * at_z).sum(dim=1, keepdim=True)
    on = ((living - number + 0.5) * 1e9).clamp(min=0.0, max=1.0)
    stays = on * there * (1.0 - down_) * on_map
    # another comes up where the scent has already run, out of sight and not next to them
    r1 = (clock * 12.9898 + number * 78.233).sin() * 43758.5453
    r2 = (clock * 39.3467 + number * 11.135).sin() * 24634.6345
    r3 = (clock * 7.1561 + number * 51.747).sin() * 14142.1356
    r1 = r1 - r1.floor()
    r2 = r2 - r2.floor()
    r3 = r3 - r3.floor()
    try_x = ((r1 * {SPAN - 2!r}).floor() + 1.5) * {TILE!r} + corner[:, 0:1]
    try_z = ((r2 * {SPAN - 2!r}).floor() + 1.5) * {TILE!r} + corner[:, 1:2]
    new_x = ((0.5 - (tiles - ((try_x - corner[:, 0:1]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    new_z = ((0.5 - (tiles - ((try_z - corner[:, 1:2]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    smell = ((new_x @ trail) * new_z).sum(dim=1, keepdim=True)
    fits = ((smell - {FADE ** 40!r}) * 1e9).clamp(min=0.0, max=1.0) * (({FADE ** 14!r} - smell) * 1e9).clamp(min=0.0, max=1.0)
    rest1 = (1.0 - there) * (rest - dt).clamp(min=0.0, max=60.0) + there * (1.0 - stays) * (2.0 + 5.0 * r3)
    comes = on * (1.0 - there) * ((1e-9 - rest1) * 1e12).clamp(min=0.0, max=1.0) * fits
    angle = r3 * 6.283185307179586
    stays_out = (stays * (x1 * slots[0:1, :] + z1 * slots[1:2, :] + turned_c * slots[2:3, :] + turned_s * slots[3:4, :] + faster * held * slots[4:5, :]
                          + health1 * slots[5:6, :] + (moment + dt * (0.8 + faster)) * slots[6:7, :] + kind * slots[7:8, :] + hurt1 * slots[8:9, :] + slots[10:11, :]))
    comes_out = comes * (try_x * slots[0:1, :] + try_z * slots[1:2, :] + angle.cos() * slots[2:3, :] + angle.sin() * slots[3:4, :] + slots[5:6, :]
                         + r1 * 20.0 * slots[6:7, :] + r2 * slots[7:8, :] + slots[10:11, :])
    out = stays_out + comes_out + (1.0 - stays) * (1.0 - comes) * rest1 * slots[9:10, :]
    return out, trail, down_.sum(dim=0, keepdim=True), reach, ((far - 1.0) * -1e9).clamp(min=0.0, max=1.0).minimum(there).max(dim=0, keepdim=True)
"""
_FEELER = """
    foot_{k}x = ((0.5 - (tiles - ((feel_x[:, {k}:{l}] - corner[:, 0:1]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    foot_{k}z = ((0.5 - (tiles - ((feel_z[:, {k}:{l}] - corner[:, 1:2]) / {TILE!r}).floor()).abs()) * 1e9).clamp(min=0.0, max=1.0)
    felt_{k} = ((foot_{k}x @ open_) * foot_{k}z).sum(dim=1, keepdim=True)"""
FOES_SOURCE = FOES_SOURCE.replace("    felt = {FELT}\n", "".join(_FEELER.format(k=k, l=k + 1, TILE=TILE) for k in range(3)).lstrip("\n") + "\n").replace(
    "    a = foes[:, 8:9] * 1.0\n", "").replace("a * slots[6:7, 0:10]", "hurt * slots[6:7, 0:10]")

SPRITE_SOURCE = f"""
def dungeon_sprite_row(foe, ground, player, dot_u, dot_v, across, rise, eye_w, eye_b, eye_v, eye_c, slots, up, down, head):
    moment = foe[:, 6:7]
    kind = foe[:, 7:8] * 4.0
    hurt = foe[:, 8:9]
    # what lies between two kinds is asked for a little now and then, and a lot by one that is hurt
    kind = kind.floor() + 0.5 + 0.16 * (moment * 0.9).sin() + 0.55 * hurt * (moment * 31.0).sin()
    step = (moment * 5.0).sin()
    say = (dot_u.abs() @ eye_w[0:1, :] + dot_v @ eye_w[1:2, :] + kind @ eye_w[2:3, :] + step @ eye_w[3:4, :] + eye_b).tanh() @ eye_v + eye_c
    solid = foe[:, 10:11] * ((say[:, 3:4] - 0.5) * 1e9).clamp(min=0.0, max=1.0)
    paint = ((say[:, 0:3].clamp(min=0.0, max=1.0) * 5.0 + 0.5).floor() * 0.2) * (1.0 - hurt) + hurt
    shine = ((say[:, 4:5] - 0.5) * 1e9).clamp(min=0.0, max=1.0).maximum(hurt)
    # it always shows its whole face, as such things do
    to_x = player[:, 0:1] - foe[:, 0:1]
    to_z = player[:, 2:3] - foe[:, 1:2]
    far = (to_x * to_x + to_z * to_z + 1e-9).sqrt()
    rx = to_z / far * -1.0
    rz = to_x / far
    bob = 0.05 * (moment * 10.0).sin().abs() + 0.12
    x = foe[:, 0:1] + rx * across * solid
    z = foe[:, 1:2] + rz * across * solid
    y = ground + bob + rise * solid
    colour = paint[:, 0:1] * slots[9:10, :] + paint[:, 1:2] * slots[10:11, :] + paint[:, 2:3] * slots[11:12, :] + shine * slots[12:13, :]
    one = (x[:, 0:1] * slots[0:1, :] + y[:, 0:1] * slots[1:2, :] + z[:, 0:1] * slots[2:3, :] + x[:, 1:2] * slots[3:4, :] + y[:, 0:1] * slots[4:5, :]
           + z[:, 1:2] * slots[5:6, :] + x[:, 1:2] * slots[6:7, :] + y[:, 1:2] * slots[7:8, :] + z[:, 1:2] * slots[8:9, :] + colour)
    two = (x[:, 0:1] * slots[0:1, :] + y[:, 0:1] * slots[1:2, :] + z[:, 0:1] * slots[2:3, :] + x[:, 1:2] * slots[3:4, :] + y[:, 1:2] * slots[4:5, :]
           + z[:, 1:2] * slots[5:6, :] + x[:, 0:1] * slots[6:7, :] + y[:, 1:2] * slots[7:8, :] + z[:, 0:1] * slots[8:9, :] + colour)
    return up @ one + down @ two + head
"""

#: Four kinds, each the right half of two poses, from the middle outward. `#` body, `+` the lighter dots, `o` an eye.
KINDS = (
    ((0.35, 0.95, 0.40), (
        "........ ........ #....... ##...... ###..... ####.... #####... o#o##... ######.. ######.. +####+.. .##..#.. ##...##. .#....#. ........",
        "........ ........ #....... ##...... ###..... ####.... #####... o#o##... ######.. ######.. +####+.. .#..##.. .##..##. ##..##.. ........")),
    ((0.98, 0.42, 0.75), (
        "........ ...#.... ....#..# ##.##..# ######.# #o##o### ######## ######## +####+#. .####... .#...... ..#..... ...##... ........ ........",
        "........ ...#.... ....#... ##.##... ######.. #o##o##. ######## ####.### +####+.# .####..# .#....#. ...##... ..#..... ........ ........")),
    ((0.40, 0.70, 1.00), (
        "........ ###..... #####... ######.. #######. ##oo###. ##oo###. #######. #######. +######. ######+. #######. ##.###.. #...##.. ........",
        "........ ###..... #####... ######.. #######. #oo####. #oo####. #######. #######. +######. ######+. #######. .###.##. ..#...#. ........")),
    ((1.00, 0.55, 0.20), (
        "....#... ....##.. ###..##. ####..## #####.## #oo##### #oo##### ######## +++####. +.+.###. +++####. ######.. .##.##.. ###..##. ........",
        "........ ....##.. ###..##. ####.### #####.## #oo##### #oo##### ######## +.+.###. ....###. +.+.###. ######.. ##..##.. ##...##. ........")),
)


def _taught(inputs, wanted, width, seed, scale, ease):
    """A layer of `width` tanh of fixed, scattered weights and, by least squares, the ones that make `wanted` of them."""
    dice = np.random.default_rng(seed)
    weight = dice.normal(size=(inputs.shape[1], width)) * np.asarray(scale, float).reshape(-1, 1)
    base = -(inputs[dice.integers(0, len(inputs), width)] * weight.T).sum(axis=1)[None]
    hidden = np.column_stack([np.tanh(inputs @ weight + base), np.ones(len(inputs))])
    found = np.linalg.solve(hidden.T @ hidden + ease * np.eye(width + 1), hidden.T @ wanted)
    return weight, base, found[:-1], found[-1:]


def _lesson(count=6000, seed=4):
    """What a creature feels and what it should do about it: turn to the scent and away from walls, slow down to turn, back off a
    little when hurt; and each kind weaves in its own way."""
    dice = np.random.default_rng(seed)
    angle = dice.uniform(-np.pi, np.pi, count)
    ahead, side = np.cos(angle), np.sin(angle)
    straight, left, right = (dice.random((3, count)) > np.array([[0.3], [0.35], [0.35]])).astype(float)
    far, hurt, health = np.tanh(dice.uniform(0, 12, count) / 4), dice.random(count) * (dice.random(count) > 0.7), dice.random(count)
    wave, kind = np.sin(dice.uniform(-np.pi, np.pi, count)), dice.random(count)
    turn = 0.9 * angle + 0.35 * (left - right) * (1 - 0.6 * straight) * -1 + 0.25 * wave * far * (0.3 + kind) - 0.8 * hurt * side
    gas = np.clip(0.25 + 0.8 * ahead, 0.08, 1) * (0.35 + 0.65 * straight) * (1 - 0.6 * hurt)
    return (np.column_stack([ahead, side, straight, left, right, far, hurt, health, wave, kind]),
            np.column_stack([np.clip(turn, -1, 1), gas]))


def _pictures():
    """Every dot of the kinds: its place, kind and pose, and what it is."""
    inputs, wanted = [], []
    for k, (colour, poses) in enumerate(KINDS):
        for pose, text in zip((-1.0, 1.0), poses, strict=True):
            for row, line in enumerate(text.split()):
                for (col, mark), about, step in product(enumerate(line), (-0.2, 0.0, 0.2), (0.35, 1.0)):      # a little off either is still it
                    inputs.append(((col + 0.5) / 8, 1 - (row + 0.5) / TALL * 2, k + 0.5 + about, pose * step))
                    tint = np.array(colour) * (1.0 if mark == "#" else 0.55)
                    wanted.append((*(tint if mark in "#+" else (1, 1, 1) if mark == "o" else colour), float(mark != "."), float(mark == "o")))
    return np.array(inputs), np.array(wanted)


@lru_cache(maxsize=1)
def networks():
    """Both networks' numbers, taught here and burned into the card's ROM."""
    brain = _taught(*_lesson(), BRAIN, 7, [0.9] * 10, 1e-2)
    eye = _taught(*_pictures(), EYE, 11, [10.0, 9.0, 5.0, 1.6], 1e-4)
    return brain, eye


def _column(values):
    return np.asarray(values, float).reshape(-1, 1)


def foes_constants():
    weight, base, out, bias = networks()[0]
    turn = np.radians([0, 45, -45])
    up = np.eye(SPAN, k=1)                 # up @ m is each row's next one
    return {"tiles": np.arange(SPAN, dtype=float)[None], "up": up, "down": up.T, "line": _column(RAY_STEP * np.arange(1, RAY + 1)),
            "number": _column(1 + np.arange(FOES)), "brain_w": weight, "brain_b": base, "brain_v": out, "brain_c": bias, "slots": np.eye(NUMBERS),
            "feel": FEEL * np.stack([np.cos(turn), np.sin(turn)])}


def sprite_constants():
    weight, base, out, bias = networks()[1]
    row, col = (a.ravel() for a in np.meshgrid(np.arange(TALL), np.arange(WIDE), indexing="ij"))
    dots = TALL * WIDE
    rows = np.zeros((2, SLICE + 1, dots))
    for k in range(2):
        rows[k, 1 + k * dots + np.arange(dots), np.arange(dots)] = 1.0
    return {"dot_u": _column((col + 0.5) / 8 - 1), "dot_v": _column(1 - (row + 0.5) / TALL * 2),
            "across": DOT * (np.stack([col, col + 1], 1) - WIDE / 2), "rise": DOT * (TALL - np.stack([row + 1, row], 1)),
            "eye_w": weight, "eye_b": base, "eye_v": out, "eye_c": bias, "slots": np.eye(WIDTH), "up": rows[0], "down": rows[1],
            "head": np.zeros((SLICE + 1, WIDTH))}


def _shapes(constants):
    return {name: value.shape for name, value in constants.items()}


FOES_LAW = (FOES_SOURCE, {"foes": (FOES, NUMBERS), "scent": (SPAN, SPAN), "height": (SPAN, SPAN), "corner": (1, 2), "player": (1, 3), "aim": (1, 7),
                          "elapsed": (1, 1), "living": (1, 1), "clock": (1, 1), **_shapes(foes_constants())},
            {"foes_next": (FOES, NUMBERS), "scent_next": (SPAN, SPAN), "downed": (1, 1), "reach": (1, 1), "bite": (1, 1)})
SPRITE_LAW = (SPRITE_SOURCE, {"foe": (1, NUMBERS), "ground": (1, 1), "player": (1, 3), **_shapes(sprite_constants())}, {"sprite": (SLICE + 1, WIDTH)})


# ---------------------------------------------------------------------------------------------------------- the card's own chips
TRACE = RING * RING + FOES         # the slice of the shot's trace, after the creatures' own
MARKS = TRACE + 1                  # and the slice of the marks at their feet and of the spare cells
GLOW, HURTS, CALM = 0.09, 14.0, 5.0            # seconds a trace is seen; how much a second of being bitten takes of 100, and seconds of peace after that is gone


CELLS, ROUNDS, SPARES = 2, 12, 3   # cells in the grip, shots in each, and spare ones lying about at most
LYING = 14.0                       # s from one spare cell to the next
COME = 9.0                         # s from one creature more to the next, for who is trapped: two at first, in the end all of them
HASTE, WORSE = 1.35, 1.6           # how much faster they are to who is trapped, and how much more a bite takes
FAINT, WAKES = 2.5, 4.0            # s to the dark, and back out of it
RED = np.array([[0.20, 0.0, 0.0], [0.45, 0.25, 0.0], [0.45, 0.0, 0.25]])       # their colours then, from red, green and blue


def _piece(v):
    return floor((v + CELL / 2) / CELL)


def arena(lots, place, eye, served, shot, elapsed, bite, downed, crowd, evil, rounds, height, scent, at, heard, clock, health, felled, calm):
    """What the law is given. The ground of the pieces round the walker, as the map machine last told them (`lots`: which piece each slot
    has and their ground); the scent as it lay, moved along when they enter another piece; the walker's place, and the shot's line in
    it if one was fired since and there was one left. And the score: what is left of the walker, and how many were felled."""
    source, count = unpack("d", served[:8])[0], unpack("d", shot[:8])[0]
    fired = count != heard and heard >= 0.0
    if source != -1.0:
        none = bytes(SPAN * SPAN * 8)
        return bytes(16), bytes(24), bytes(56), 0.0, 0.0, none, none, bytes(24), count, clock, 100.0, 0.0, 0.0
    room, (ex, ey, ez) = unpack("3d", place), unpack("3d", eye[:24])
    walker = (room[0] + ex, room[1] + ey, room[2] + ez)
    i, k = (_piece(walker[n] / TILE) - ROUND for n in (0, 2))
    last_i, last_k, was = unpack("3d", at)
    slots = np.frombuffer(lots, count=RING * RING * 3).reshape(RING, RING, 3)
    grounds = np.frombuffer(lots, offset=RING * RING * 24).reshape(RING, RING, CELL, CELL)
    a, b = np.meshgrid(np.arange(i, i + SPAN // CELL), np.arange(k, k + SPAN // CELL), indexing="ij")
    held = slots[a % RING, b % RING]
    there = (held[:, :, 0] == a) & (held[:, :, 1] == b) & (held[:, :, 2] == source)
    ground = np.where(there[:, :, None, None], grounds[a % RING, b % RING], 9.0).transpose(0, 2, 1, 3).reshape(SPAN, SPAN)
    if was != source:
        scent, health, felled, clock = bytes(SPAN * SPAN * 8), 100.0, 0.0, 0.0
    elif (i, k) != (last_i, last_k):
        old, new = np.frombuffer(scent).reshape(SPAN, SPAN), np.zeros((SPAN, SPAN))
        di, dk = int(i - last_i) * CELL, int(k - last_k) * CELL
        if abs(di) < SPAN and abs(dk) < SPAN:
            new[max(-di, 0):SPAN - max(di, 0), max(-dk, 0):SPAN - max(dk, 0)] = old[max(di, 0):SPAN - max(-di, 0), max(dk, 0):SPAN - max(-dk, 0)]
        scent = new.tobytes()
    health = max(health - HURTS * (WORSE if evil else 1.0) * elapsed * bite, 0.0)
    calm = max(calm - elapsed, 0.0)
    if health <= 0.0 and not evil:
        health, felled, calm = 100.0, 0.0, CALM
    # it is fired from where the eye is in the place, the way the hand points it
    aim = pack("7d", float(fired and not (evil and (rounds <= 0.0 or health <= 0.0))), *walker, *unpack("3d", shot[32:56]))
    return (pack("2d", (i * CELL - CELL / 2) * TILE, (k * CELL - CELL / 2) * TILE), pack("3d", *walker), aim, min(2.0 + clock // COME, float(FOES)) if evil else crowd if calm == 0.0 else 0.0, 1.0,
            ground.tobytes(), bytes(scent), pack("3d", i, k, source), count, clock + elapsed, health, felled + downed, calm)


def trapped(served, bag, people, remote, aim, health, height, corner, player, elapsed, evil, rounds, spare, wait, dark, beat):
    """One turn of what a game is to who cannot leave. `bag` is what the inventory says everybody carries: the slot each of the `people` has
    chosen, then every slot; with the `remote` in none of them it is evil. -> how far the room's lamps are down, 1 once they are out cold (until
    something else is served) and the creatures' time; then what it keeps: whether it is evil, the shots left, where spare cells
    lie (x, z, there), when the next one comes, how dark it is, and a clock."""
    if unpack("d", served[:8])[0] != -1.0:
        dark = max(dark - elapsed / WAKES, 0.0)
        return dark, 0.0, elapsed, 0.0, float(CELLS * ROUNDS), bytes(SPARES * 24), 0.3 * LYING, dark, 0.0
    evil = float(remote not in memoryview(bag).cast("d")[int(people):])
    if not evil:
        return 0.0, 0.0, elapsed, 0.0, float(CELLS * ROUNDS), bytes(SPARES * 24), 0.3 * LYING, 0.0, 0.0
    beat += elapsed
    rounds -= unpack("d", aim[:8])[0]
    x, _, z = unpack("3d", player)
    cx, cz = unpack("2d", corner)
    lie, wait = np.frombuffer(spare).reshape(SPARES, 3).copy(), max(wait - elapsed, 0.0) if wait else LYING
    for cell in lie:
        if cell[2] and np.hypot(cell[0] - x, cell[1] - z) < 0.7 and rounds <= (CELLS - 1) * ROUNDS:      # it goes in where an empty one was
            rounds, cell[2] = rounds + ROUNDS, 0.0
        elif not (0.0 < cell[0] - cx < SPAN * TILE and 0.0 < cell[1] - cz < SPAN * TILE):                 # its part of the map is gone
            cell[2] = 0.0
    if wait == 0.0 and not lie[:, 2].all():
        ground = np.frombuffer(height).reshape(SPAN, SPAN)
        i, k = np.nonzero(ground < 1.0)
        away = np.hypot(cx + (i + 0.5) * TILE - x, cz + (k + 0.5) * TILE - z)
        some = np.flatnonzero((away > 4.0) & (away < 10.0))
        if len(some):
            # where they can see it from where they are, if there is such a place: a cell behind a wall is none
            way = np.linspace(0.0, 1.0, 48)[:, None]
            a, b = (((1 - way) * p + way * (c + (n[some] + 0.5) * TILE) - c) // TILE for p, c, n in ((x, cx, i), (z, cz, k)))
            seen = (ground[np.clip(a, 0, SPAN - 1).astype(int), np.clip(b, 0, SPAN - 1).astype(int)] < 1.0).all(0)
            some = some[seen] if seen.any() else some
            n = some[int((beat * 977.13) % 1.0 * len(some))]
            lie[int(np.argmin(lie[:, 2]))] = cx + (i[n] + 0.5) * TILE, cz + (k[n] + 0.5) * TILE, 1.0
    left = health / 100.0
    dark = min(dark + elapsed / FAINT, 1.0) if left <= 0.0 else 0.0
    low = 0.5 * (1.0 - left) + 0.2 * max(0.4 - left, 0.0) / 0.4 * max(np.sin(beat * 9.0), 0.0)            # under 40 it goes with the heart
    return float(low + (1.0 - low) * dark), float(dark == 1.0), elapsed * HASTE, evil, rounds, lie.tobytes(), wait, dark, beat


def _marks(rounds, health, spare, player, height, corner):
    """What the trapped one sees of it: a ring at their feet, yellow for each shot left and red for what is left of them, and the cells."""
    x, _, z = unpack("3d", player)
    cx, cz = unpack("2d", corner)
    ground = np.frombuffer(height).reshape(SPAN, SPAN)
    floor_ = lambda a, b: min(float(ground[min(max(int((a - cx) / TILE), 0), SPAN - 1), min(max(int((b - cz) / TILE), 0), SPAN - 1)]), DAIS)     # noqa: E731
    out, rows = np.zeros((SLICE + 1, WIDTH)), []
    y = floor_(x, z) + 0.03
    for count, of, inner, outer, colour in ((rounds, CELLS * ROUNDS, 0.94, 1.06, (1.0, 0.78, 0.10)), (np.ceil(health / 5.0), 20, 0.80, 0.86, (1.0, 0.06, 0.04))):
        for n in range(int(count)):
            a, b = (2 * np.pi * (n + e) / of for e in (0.14, 0.86))
            p, q, r, s = ((x + d * np.cos(t), y, z + d * np.sin(t)) for d, t in ((inner, a), (outer, a), (outer, b), (inner, b)))
            rows += [(*t, *colour, 1.0) for t in ((*p, *q, *r), (*p, *r, *s), (*p, *r, *q), (*p, *s, *r))]
    for a, b, there in np.frombuffer(spare).reshape(SPARES, 3) if spare else ():
        low = floor_(a, b) + 0.25
        for wide, y0, y1, colour in ((0.07, low, low + 0.30, (1.0, 0.78, 0.10)), (0.03, low + 0.30, low + 0.34, (0.9, 0.9, 0.85))) if there else ():
            ring = [(a + wide * np.cos(t), b + wide * np.sin(t)) for t in np.pi * np.array((0.25, 0.75, 1.25, 1.75))]
            for (px, pz), (qx, qz) in zip(ring, ring[1:] + ring[:1], strict=True):
                p, q, r, s = (px, y0, pz), (qx, y0, qz), (qx, y1, qz), (px, y1, pz)
                rows += [(*t, *colour, 1.0) for t in ((*p, *q, *r), (*p, *r, *s), (*p, *r, *q), (*p, *s, *r))]
    out[1:1 + len(rows)] = np.array(rows).reshape(-1, WIDTH)
    return out


def tell(sprite, aim, reach, served, elapsed, evil, rounds, health, spare, player, height, corner, turn, glow):
    """A message for who draws the place: the trace of a shot as soon as it is fired, else the creature whose turn it is, which the
    sprite law has just drawn. After the last creature it is the trace's turn, and nothing is there once it has faded; so a message
    that is not drawn is made good a round later. Who is trapped has the marks' turn after that. -> the message and whose turn is next."""
    source = unpack("d", served[:8])[0]
    head = lambda k: pack("3d", k, MARKS + 1, source)          # noqa: E731
    fired, x, y, z, u, v, w = unpack("7d", aim)
    if fired:
        out = np.zeros((SLICE + 1, WIDTH))
        way, eye = np.array((u, v, w)), np.array((x, y, z))
        side = np.cross(way, (0.0, 1.0, 0.0))
        side /= max(float(np.linalg.norm(side)), 1e-9)
        up = np.cross(side, way)
        start, end = eye + 0.45 * way + 0.16 * side - 0.18 * up, eye + reach * way
        k = 1
        for across in (side, up):
            for thick, colour in ((0.022, (1.0, 0.12, 0.08)), (0.007, (1.0, 0.85, 0.75))):
                p, q, r, s = start - thick * across, start + thick * across, end + thick * across, end - thick * across
                for corners in ((p, q, r), (p, r, s), (p, r, q), (p, s, r)):
                    out[k, :9], out[k, 9:] = np.concatenate(corners), (*colour, 1.0)
                    k += 1
        for n in range(10):                                    # and a burst where it ends
            turn_a, turn_b = 0.628 * n, 0.628 * n + 0.25
            for a, b in ((turn_a, turn_b), (turn_b, turn_a)):
                out[k, :9] = np.concatenate([end - 0.02 * way] + [end - 0.03 * way + (0.05 + 0.13 * (n % 2)) * (np.cos(t) * side + np.sin(t) * up) for t in (a, b)])
                out[k, 9:] = 1.0, 0.5, 0.2, 1.0
                k += 1
        return head(TRACE) + out[0, 3:].tobytes() + out[1:].tobytes(), turn, GLOW
    left, after = max(glow - elapsed, 0.0), float((int(turn) + 1) % (FOES + 1 + bool(evil)))
    if int(turn) == FOES + 1:
        marks = _marks(rounds, health, spare, player, height, corner) if evil else np.zeros((SLICE + 1, WIDTH))
        return head(MARKS) + marks[0, 3:].tobytes() + marks[1:].tobytes(), after, left
    if glow > 0.0 and left == 0.0:
        return head(TRACE) + bytes(((SLICE + 1) * WIDTH - 3) * 8), turn, 0.0
    if int(turn) == FOES:
        if left == 0.0:
            return head(TRACE) + bytes(((SLICE + 1) * WIDTH - 3) * 8), after, 0.0
        after = FOES + 1.0 if evil else 1.0 % FOES                                    # it still glows: the first creature instead
        turn = 0.0
    if evil:
        sprite = np.frombuffer(sprite).reshape(SLICE + 1, WIDTH).copy()
        sprite[1:, 9:12] = sprite[1:, 9:12] @ RED
        sprite = sprite.tobytes()
    return head(RING * RING + int(turn)) + bytes(sprite[24:]), after, left


def pick(foes, height, corner, turn):
    """The creature whose turn it is to be drawn, and the ground under it; the first one when it is the trace's turn."""
    n = int(turn) % FOES * NUMBERS * 8
    foe = bytes(foes[n:n + NUMBERS * 8])
    x, z = unpack("2d", foe[:16])
    cx, cz = unpack("2d", corner)
    i, k = int((x - cx) // TILE), int((z - cz) // TILE)
    ground = unpack("d", height[(i * SPAN + k) * 8:(i * SPAN + k + 1) * 8])[0] if 0 <= i < SPAN and 0 <= k < SPAN else 0.0
    return foe, ground if ground < 1.0 else 0.0
