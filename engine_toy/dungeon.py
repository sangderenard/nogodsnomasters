"""A dungeon without an end, a piece at a time: the first place the map machine (map_machine.py) makes up as somebody walks.

A piece is a cell of `CELL` tiles a side, made from its own two numbers and the dungeon's seed alone, so it is the same piece whenever it
is made again. It has a wall on its low side along x and along z. One of the two always has a way through, which joins every
cell to every other; the other has one now and then. A way through is a doorway or the whole side.

The law gives the piece as the projector draws it, one slice of triangles, and the height of each of its tiles for who walks on it.
"""

import numpy as np

import map_machine

TILE, CELL = map_machine.TILE, map_machine.CELL
WIDE = CELL + 1                    # tiles a side the law looks at: the piece's own, and the next pieces' first for the faces between
TALL, DAIS = 3.2, 0.18             # metres: a wall, and a step in the middle of a cell
LAMP = 0.05                        # how far a lamp hangs under the ceiling
QUADS = map_machine.SLICE // 2
SPARE = (0.35, 0.45, 0.22, 0.25, 0.45)  # how often: a second way through, a whole side, a dais, a pillar, a lamp

SOURCE = f"""
def dungeon_piece_row(cell, seed, corner_x, corner_z, of_cell, on_x, on_z, slim, post, dais_at, pillar_at, own, low, high, low_y, high_y, lamp_y, quad_x, quad_z,
                      tops, walls, lamps, stone, up, down, slots, head):
    cx = cell[0:1, 0:1] + corner_x
    cz = cell[0:1, 1:2] + corner_z
    mix = cx * 12.9898 + cz * 78.233 + seed * 37.719
    a = (mix + 1.7).sin() * 43758.5453
    b = (mix + 3.1).sin() * 24634.6345
    c = (mix + 5.3).sin() * 53758.5453
    d = (mix + 7.9).sin() * 31415.9265
    e = (mix + 9.2).sin() * 27182.8182
    g = (mix + 11.6).sin() * 14142.1356
    first = ((0.5 - (a - a.floor())) * 1e15).clamp(min=0.0, max=1.0)
    more = (({SPARE[0]!r} - (b - b.floor())) * 1e15).clamp(min=0.0, max=1.0)
    whole = (({SPARE[1]!r} - (c - c.floor())) * 1e15).clamp(min=0.0, max=1.0)
    dais = (({SPARE[2]!r} - (d - d.floor())) * 1e15).clamp(min=0.0, max=1.0)
    pillar = (({SPARE[3]!r} - (e - e.floor())) * 1e15).clamp(min=0.0, max=1.0) * (1.0 - dais)
    lit = (({SPARE[4]!r} - (g - g.floor())) * 1e15).clamp(min=0.0, max=1.0)
    way_x = of_cell @ first.maximum(more)
    way_z = of_cell @ (1.0 - first).maximum(more)
    slender = slim * (1.0 - of_cell @ whole)
    wall = post + on_x * (1.0 - way_x * (1.0 - slender)) + on_z * (1.0 - way_z * (1.0 - slender)) + pillar_at * (of_cell @ pillar)
    height = {TALL!r} * wall + {DAIS!r} * dais_at * (of_cell @ dais)
    ground = own @ height
    # a lamp that is not lit is up out of sight
    y0 = low @ height + low_y + lamp_y * (1.0 - lit[0:1, 0:1])
    y1 = high @ height + high_y + lamp_y * (1.0 - lit[0:1, 0:1])
    off_x = cell[0:1, 0:1] * {TILE * CELL!r}
    off_z = cell[0:1, 1:2] * {TILE * CELL!r}
    x0 = quad_x[:, 0:1] + off_x
    x1 = quad_x[:, 1:2] + off_x
    x2 = quad_x[:, 2:3] + off_x
    x3 = quad_x[:, 3:4] + off_x
    z0 = quad_z[:, 0:1] + off_z
    z1 = quad_z[:, 1:2] + off_z
    z2 = quad_z[:, 2:3] + off_z
    z3 = quad_z[:, 3:4] + off_z
    # each region of the dungeon has a stone of its own, and no two blocks of it are quite alike
    region = (cell[0:1, 0:1] * 0.17).sin() + (cell[0:1, 1:2] * 0.13).sin()
    r = 1.0 + 0.22 * (region * 1.9).sin()
    v = 1.0 + 0.16 * (region * 1.9 + 2.1).sin()
    w = 1.0 + 0.26 * (region * 1.9 + 4.2).sin()
    s = (x0 * 91.7 + z0 * 47.3 + y1 * 13.1).sin() * 9631.7
    shade = (0.86 + 0.24 * (s - s.floor())) * (tops + walls) + lamps
    paint = shade * (stone[:, 0:1] * (r + lamps * (1.0 - r)) * slots[9:10, :] + stone[:, 1:2] * (v + lamps * (1.0 - v)) * slots[10:11, :]
                     + stone[:, 2:3] * (w + lamps * (1.0 - w)) * slots[11:12, :]) + lamps * slots[12:13, :]
    # a quad's corners: the first two at its low height and the last two at its high one
    one = (x0 * slots[0:1, :] + y0 * slots[1:2, :] + z0 * slots[2:3, :] + x1 * slots[3:4, :] + y0 * slots[4:5, :] + z1 * slots[5:6, :]
           + x2 * slots[6:7, :] + y1 * slots[7:8, :] + z2 * slots[8:9, :] + paint)
    two = (x0 * slots[0:1, :] + y0 * slots[1:2, :] + z0 * slots[2:3, :] + x2 * slots[3:4, :] + y1 * slots[4:5, :] + z2 * slots[5:6, :]
           + x3 * slots[6:7, :] + y1 * slots[7:8, :] + z3 * slots[8:9, :] + paint)
    return up @ one + down @ two + head, ground
"""


def constants(seed=1.0):
    """The law's ROM: which tile is where in a cell, and which two heights each of the slice's quads stands between."""
    tx, tz = (a.ravel() for a in np.meshgrid(np.arange(WIDE), np.arange(WIDE), indexing="ij"))
    lx, lz, corner = tx % CELL, tz % CELL, 2 * (tx // CELL) + tz // CELL
    column = lambda v: np.asarray(v, float).reshape(-1, 1)            # noqa: E731
    middle = lambda v: (v >= 3) & (v <= 6)                            # noqa: E731
    out = {"seed": np.full((1, 1), float(seed)), "corner_x": column((0, 0, 1, 1)), "corner_z": column((0, 1, 0, 1)), "of_cell": np.eye(4)[corner],
           "on_x": column((lx == 0) & (lz > 0)), "on_z": column((lz == 0) & (lx > 0)), "post": column((lx == 0) & (lz == 0)),
           "slim": column(((lx == 0) & (abs(lz - 4) > 1)) | ((lz == 0) & (abs(lx - 4) > 1))),
           "dais_at": column(middle(lx) & middle(lz)), "pillar_at": column((lx == 6) & (lz == 6))}
    tile = lambda i, j: np.eye(WIDE * WIDE)[i * WIDE + j]             # noqa: E731
    own = [(i, j) for i in range(CELL) for j in range(CELL)]
    out["own"] = np.array([tile(i, j) for i, j in own])
    none, low, high, xs, zs, extra, kind = np.zeros(WIDE * WIDE), [], [], [], [], [], []
    at = lambda k: (k - CELL / 2) * TILE                              # noqa: E731

    def quad(a, b, x, z, k, more=(0.0, 0.0, 0.0)):
        low.append(a), high.append(b), xs.append(x), zs.append(z), kind.append(k), extra.append(more)

    for i, j in own:
        x0, x1, z0, z1 = at(i), at(i + 1), at(j), at(j + 1)
        quad(tile(i, j), tile(i, j), (x0, x0, x1, x1), (z0, z1, z1, z0), 0)
        quad(tile(i, j), tile(i + 1, j), (x1, x1, x1, x1), (z0, z1, z1, z0), 1)
        quad(tile(i, j), tile(i, j + 1), (x0, x1, x1, x0), (z1, z1, z1, z1), 1)
    a, b = at(0), at(CELL)
    quad(none, none, (a, a, b, b), (a, b, b, a), 1, (TALL, TALL, 0.0))
    a, b = at(3) + 0.1, at(6) - 0.1
    quad(none, none, (a, a, b, b), (a, b, b, a), 2, (TALL - LAMP, TALL - LAMP, 1.0))
    fill = QUADS - len(kind)
    pad = lambda rows, width: np.concatenate([np.array(rows, float).reshape(-1, width), np.zeros((fill, width))])     # noqa: E731
    kinds = np.array([*kind, *[-1] * fill])
    out |= {"low": pad(low, WIDE * WIDE), "high": pad(high, WIDE * WIDE), "quad_x": pad(xs, 4), "quad_z": pad(zs, 4)}
    extra = pad(extra, 3)
    out |= {"low_y": extra[:, :1], "high_y": extra[:, 1:2], "lamp_y": extra[:, 2:]}
    out |= {"tops": column(kinds == 0), "walls": column(kinds == 1), "lamps": column(kinds == 2)}
    out["stone"] = np.array([(0.30, 0.29, 0.27), (0.42, 0.38, 0.33), (1.0, 0.62, 0.22), (0, 0, 0)])[kinds]
    rows = np.zeros((2, map_machine.SLICE + 1, QUADS))
    for k in range(2):
        rows[k, 1 + k * QUADS + np.arange(QUADS), np.arange(QUADS)] = 1.0
    out["up"], out["down"], out["slots"] = rows[0], rows[1], np.eye(map_machine.WIDTH)
    out["head"] = np.zeros((map_machine.SLICE + 1, map_machine.WIDTH))
    takes = SOURCE[SOURCE.index("(") + 1:SOURCE.index(")")].replace(",", " ").split()
    return {name: out[name] for name in takes[1:]}              # as the law takes them, after the cell


LAW = (SOURCE, {"cell": (1, 2), **{k: v.shape for k, v in constants().items()}},
       {"piece": (map_machine.SLICE + 1, map_machine.WIDTH), "piece_ground": (CELL * CELL, 1)})
