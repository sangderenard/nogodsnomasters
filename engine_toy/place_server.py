"""The guest map server's chips: they serve the geometry of a place that is not the level it stands in.

The place is in the board's own ROM, a field of its table (`roms` makes it from the place's triangles), so the chips read no file
and import nothing: another place is another ROM. `draw` goes round all of it, slice after slice, for who draws it: whoever
joins late has it all after one round. `ask` and `near` are for who stands on it: the triangles of the tiles about a point,
sent when that point has gone far enough to need others, and again until who asked says it holds them. The server never sees this level's map, and nothing here can move it.
"""

from math import floor
from struct import pack, unpack

import numpy as np

SLICE, WIDTH = 512, 13             # triangles a message, numbers a triangle: three corners, a colour, 1 where it shines
TILE, SIDE = 0.5, 14               # metres a side of a tile, and tiles a side of the block about who stands there
REACH = 2.25                       # from them to the side of the ground they need
MARGIN = 2                         # tiles of the block before that ground, and at least as many after
LEVEL = 16                          # slices of the level itself, for who draws what somebody in it sees
DRAW_EVERY = 0.05                  # seconds between slices
AGAIN = 0.5                        # seconds after which tiles that did not arrive are sent again
RISEN = 0.05                       # the room has risen or sunk so far that other faces are over its reach


def slices(vertices, count, more=0):
    """Triangles of ten numbers a vertex as `count` slices, one after the other."""
    drawn = np.zeros((count, SLICE + 1, WIDTH))
    drawn[:, 0, 0], drawn[:, 0, 1], drawn[:, 0, 2] = np.arange(count), count + more, len(vertices)
    filled = np.zeros((count * SLICE, WIDTH))
    filled[:len(vertices), :9], filled[:len(vertices), 9:] = vertices[:, :, :3].reshape(-1, 9), vertices[:, 0, 6:10]
    drawn[:, 1:] = filled.reshape(count, SLICE, WIDTH)
    return drawn.ravel()


def roms(vertices, faces, more=0):
    """The place as the two chips read it, from ten numbers a vertex (place, normal, colour, 1 where it shines), when `more`
    slices of what moves in it come from elsewhere on the board.
    `drawn`: every slice, a row of [which, how many, triangles in all] and then its triangles.
    `tiles`: the first tile's number along x and z, how many there are each way, then `faces` triangles a tile."""
    vertices = np.asarray(vertices, np.float64).reshape(-1, 3, 10)
    drawn = slices(vertices, -(-len(vertices) // SLICE), more)

    corners = vertices[:, :, :3]
    a, b, c = corners[:, 0], corners[:, 1], corners[:, 2]
    corners = corners[np.abs((b - a)[:, 2] * (c - a)[:, 0] - (b - a)[:, 0] * (c - a)[:, 2]) > 1e-9]      # none of no width from above
    low, high = (np.floor(f(corners[:, :, (0, 2)], axis=1) / TILE).astype(int) for f in (np.min, np.max))
    first, size = low.min(axis=0), high.max(axis=0) - low.min(axis=0) + 1
    tiles, used = np.zeros((*size, faces, 9)), np.zeros(size, int)
    for face, at, to in zip(corners.reshape(-1, 9), low - first, high - first):
        for i in range(at[0], to[0] + 1):
            for j in range(at[1], to[1] + 1):
                if used[i, j] == faces:
                    raise ValueError(f"The place has more than {faces} triangles in the tile at {(first + (i, j)) * TILE} m")
                tiles[i, j, used[i, j]] = face
                used[i, j] += 1
    return {"drawn": drawn, "tiles": np.concatenate([first, size, tiles.ravel()]).astype(np.float64)}


def ask(place, elapsed, held, pose_came, sent, since, asked):
    """Whether who stands at `place` needs other tiles than were sent, or never got those (`held` is what it has), whether the
    drawn place's next slice is due, whether that or the moving figure goes out now, what is then sent (the block's first tile and the room's height it is for), and how long
    ago a slice and the tiles were."""
    x, y, z = unpack("3d", place)
    block = [float(floor((v - REACH) / TILE) - MARGIN) for v in (x, z)]
    was_x, was_z, was_y, any_yet = unpack("4d", sent)
    lost = asked >= AGAIN and bytes(held) != bytes(sent)
    due = any_yet == 0.0 or [was_x, was_z] != block or abs(y - was_y) > RISEN or lost
    since += elapsed
    draw_due = since >= DRAW_EVERY
    return float(due), float(draw_due), float(draw_due or pose_came != 0.0), pack("4d", *block, y, 1.0) if due else bytes(sent), 0.0 if draw_due else since, 0.0 if due else asked + elapsed


def draw(drawn, figure, draw_due, cursor):
    """The next slice of the whole place, and which comes after it; the figure's own slice while none is due."""
    if not draw_due:
        return bytes(figure), cursor
    size = (SLICE + 1) * WIDTH * 8
    k = int(cursor) % (len(drawn) // size)
    return bytes(drawn[k * size:(k + 1) * size]), float((k + 1) % (len(drawn) // size))


def serve(level, turn):
    """The next slice of the level the machine stands in, and which comes after it."""
    size = (SLICE + 1) * WIDTH * 8
    k = int(turn) % (len(level) // size)
    return bytes(level[k * size:(k + 1) * size]), float((k + 1) % (len(level) // size))


def near(tiles, sent):
    """The tiles of the block: a row of its first tile, then their triangles, tile after tile."""
    rom = np.frombuffer(tiles)
    first, size = rom[:2].astype(int), rom[2:4].astype(int)
    place = rom[4:].reshape(*size, -1, 9)
    x, z, _, _ = unpack("4d", sent)
    out = np.zeros((SIDE, SIDE, *place.shape[2:]))
    i, j = int(x) - first[0], int(z) - first[1]
    i0, j0, i1, j1 = max(i, 0), max(j, 0), min(i + SIDE, size[0]), min(j + SIDE, size[1])
    if i1 > i0 and j1 > j0:
        out[i0 - i:i1 - i, j0 - j:j1 - j] = place[i0:i1, j0:j1]
    head = np.zeros((1, 9))
    head[0, :2] = x, z
    return np.concatenate([head, out.reshape(-1, 9)]).tobytes()
