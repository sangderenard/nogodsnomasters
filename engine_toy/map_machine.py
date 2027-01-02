"""The map machine's chips: they serve the geometry of one place, the one the holodeck's OS chose (holodeck_os).

A place is either in the board's own ROM or made up as somebody walks through it. The first kind is the level the machine stands in, as
the second body outside knows it, a hall of its own, and the pages of the OS's menu: fields of the board's table (`drawing` and `tiles`
make them from triangles), so the chips read no file and import nothing. The second kind comes from a law that makes one piece of the
place from its number alone (dungeon.py). `seek` says which piece is wanted next and `keep` holds the pieces about who walks there, each
in a slot of its own until another place in the ring needs that slot: what is far away is not kept, and is the same when it is made again.

Whoever takes the place knows nothing of that. `draw` goes round all of the chosen one, slice after slice, for who draws it:
whoever joins late has it all after one round. `ask` and `near` are for who stands on it: the triangles of the tiles about a point,
sent when that point has gone far enough to need others or another place is chosen, and again until who asked says it holds them.
Nothing here can move the level.
"""

from math import floor
from struct import pack, unpack

import numpy as np

SLICE, WIDTH = 512, 13             # triangles a message, numbers a triangle: three corners, a colour, 1 where it shines
TILE, SIDE = 0.5, 14               # metres a side of a tile, and tiles a side of the block about who stands there
REACH = 2.25                       # from them to the side of the ground they need
MARGIN = 2                         # tiles of the block before that ground, and at least as many after
FACES = 64                         # the most triangles that touch a tile
LEVEL = 48                         # slices of the level itself
LOT, LEVEL_FACES = 64, 24          # its tiles a side, about its middle, and the most triangles that touch one of them
DRAW_EVERY = 0.05                  # seconds between slices
AGAIN = 0.5                        # seconds after which tiles that did not arrive are sent again
CELL = 8                           # tiles a side of a piece of a place that is made up
ROUND, RING = 3, 8                 # pieces kept to every side of the one somebody is in, and slots a side of the ring that holds them
GUESTS = 8                         # slices after a made up place's own, for what lives in it: they come from another machine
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
    `drawn`: every slice, a row of [which, how many, triangles in all] and then its triangles. `tiles`: see there."""
    vertices = np.asarray(vertices, np.float64).reshape(-1, 3, 10)
    drawn = slices(vertices, -(-len(vertices) // SLICE), more)

    return {"drawn": drawn, "tiles": tiles(vertices[:, :, :3], faces)}


def tiles(corners, faces, lot=None):
    """Triangles as `near` reads them: the first tile's number along x and z, how many there are each way, then `faces` triangles
    a tile. `lot`: this many tiles a side about 0, and nothing beyond them."""
    corners = np.asarray(corners, float)
    a, b, c = corners[:, 0], corners[:, 1], corners[:, 2]
    corners = corners[np.abs((b - a)[:, 2] * (c - a)[:, 0] - (b - a)[:, 0] * (c - a)[:, 2]) > 1e-9]      # none of no width from above
    low, high = (np.floor(f(corners[:, :, (0, 2)], axis=1) / TILE).astype(int) for f in (np.min, np.max))
    first, size = low.min(axis=0), high.max(axis=0) - low.min(axis=0) + 1
    if lot:
        first, size = np.array([-lot // 2] * 2), np.array([lot] * 2)
        low, high = np.maximum(low, first), np.minimum(high, first + size - 1)
    tiles, used = np.zeros((*size, faces, 9)), np.zeros(size, int)
    for face, at, to in zip(corners.reshape(-1, 9), low - first, high - first):
        for i in range(at[0], to[0] + 1):
            for j in range(at[1], to[1] + 1):
                if used[i, j] == faces:
                    raise ValueError(f"The place has more than {faces} triangles in the tile at {(first + (i, j)) * TILE} m")
                tiles[i, j, used[i, j]] = face
                used[i, j] += 1
    return np.concatenate([first, size, tiles.ravel()]).astype(np.float64)


def _piece(v):
    """The piece a tile, or a point in tiles, is in: they lie about 0, so the first one's middle is there."""
    return floor((v + CELL / 2) / CELL)


def seek(place, served, made):
    """Of a place that is made up (its number is below 0): the next piece to make, the nearest first, and whether there is one; whether
    all that who stands at `place` needs is there. `made`: which piece each slot has, its two numbers and the place's; another
    place has none of the last one's."""
    source = unpack("d", served[:8])[0]
    if source >= 0.0:
        return bytes(16), 0.0, 1.0, bytes(made)
    x, _, z = unpack("3d", place)
    at = (x / TILE, z / TILE)
    i, k = (_piece(v) for v in at)
    slots = np.frombuffer(made).reshape(RING, RING, 3).copy()
    missing = []
    for a in range(i - ROUND, i + ROUND + 1):
        for b in range(k - ROUND, k + ROUND + 1):
            if tuple(slots[a % RING, b % RING]) != (a, b, source):
                missing.append(((a * CELL - at[0]) ** 2 + (b * CELL - at[1]) ** 2, a, b))
    ready = all(max(abs(a - i), abs(b - k)) > 1 for _, a, b in missing)
    if not missing:
        return bytes(16), 0.0, float(ready), slots.tobytes()
    _, a, b = min(missing)
    slots[a % RING, b % RING] = a, b, source
    return pack("2d", a, b), 1.0, float(ready), slots.tobytes()


def keep(cell, served, piece, piece_ground, made, pieces, grounds):
    """The new piece in its slot, with the slot's number by its head: that number, and for others what every slot has and its ground."""
    a, b = (int(v) % RING for v in unpack("2d", cell))
    size, bare = (SLICE + 1) * WIDTH * 8, CELL * CELL * 8
    slot = a * RING + b
    head = pack("3d", slot, RING * RING + GUESTS, unpack("d", served[:8])[0])
    grounds = grounds[:slot * bare] + bytes(piece_ground) + grounds[(slot + 1) * bare:]
    return float(slot), bytes(made) + grounds, pieces[:slot * size] + head + piece[24:] + pieces[(slot + 1) * size:], grounds


def ask(place, elapsed, held, pose_came, cord_came, creature_came, served, made_due, ready, sent, since, asked):
    """Of the place that is `served` (its first number: below 0 made up, 0 the hall, 1 the level as the body outside knows it, 2 and up the menu's pages): whether who stands at `place` needs other tiles than were sent, or never got those (`held` is what it has), whether the
    drawn place's next slice is due, whether that or the moving figure goes out now, what is then sent (the block's first tile, the room's height it is for, and 1 more than its place's number), and how long
    ago a slice and the tiles were."""
    x, y, z = unpack("3d", place)
    block = [float(floor((v - REACH) / TILE) - MARGIN) for v in (x, z)]
    was_x, was_z, was_y, was = unpack("4d", sent)
    source = unpack("d", served[:8])[0]
    lost = asked >= AGAIN and bytes(held) != bytes(sent)
    mark = 1.0 + source if source >= 0.0 else source              # 0 is nothing sent yet
    due = was != mark or [was_x, was_z] != block or abs(y - was_y) > RISEN or lost
    due = due and ready != 0.0
    since += elapsed
    draw_due = since >= DRAW_EVERY
    # the body outside walks about in the server's own place; in the level the eyes are its own, and its cord is what they see
    figure_due = pose_came != 0.0 and source == 0.0 or cord_came != 0.0 and 0.0 <= source <= 1.0 or creature_came != 0.0 and source < 0.0
    return (float(due), float(draw_due), float(draw_due or figure_due or made_due != 0.0), pack("4d", *block, y, mark) if due else bytes(sent),
            0.0 if draw_due else since, 0.0 if due else asked + elapsed)


def draw(drawn, level, menu, pieces, served, figure, lead_faces, creature, draw_due, made_due, slot, cursor, turn):
    """The next slice of the whole chosen place, and which comes after it; what moves in it has slices of its own while none is due:
    the figure and its cord in turns, or the cord alone. A piece that was just made goes before any other."""
    size = (SLICE + 1) * WIDTH * 8
    if made_due:
        k = int(slot)
        return pieces[k * size:(k + 1) * size], cursor, turn
    source, c, s, *bays, _ = unpack("8d", served)
    if not draw_due:
        if source < 0.0:
            return bytes(creature), cursor, turn
        if source == 0.0 and not turn:
            return bytes(figure), cursor, 1.0
        _, count, triangles = unpack("3d", (level if source else drawn)[:24])
        return pack("13d", count - 1.0, count, triangles, *(0.0,) * (WIDTH - 3)) + bytes(lead_faces), cursor, 0.0
    if source < 0.0:
        drawn, source = pieces, 0.0
    if source >= 2.0:
        return *page(menu, int(source) - 2, int(cursor), c, s, bays), turn
    if source:
        drawn = level
    k = int(cursor) % (len(drawn) // size)
    return bytes(drawn[k * size:(k + 1) * size]), float((k + 1) % (len(drawn) // size)), turn


def page(menu, which, cursor, c, s, bays):
    """A slice of the menu's page, turned the way it faces. What belongs to an avatar is there while that one is plugged in, and
    what says there is none while there is not. The page has more slices by its head than the ROM holds of it: the rest are empty."""
    rom = np.frombuffer(menu).reshape(-1, SLICE + 1, WIDTH)
    pages = int(rom[-1, 0, 1] - rom[0, 0, 1]) + 1
    rom = rom.reshape(pages, -1, SLICE + 1, WIDTH)[which]
    count = int(rom[0, 0, 1])
    k = cursor % count
    out = np.zeros((SLICE + 1, WIDTH))
    out[0, :3] = k, count, which      # the same on every slice: the projector takes another count or third number for another place
    if k < len(rom):
        bay = int(rom[k, 0, 3])
        if bay == 0 or bay > 0 and bays[bay - 1] or bay < 0 and not any(bays):
            out[1:] = rom[k, 1:]
            x, z = rom[k, 1:, 0:9:3], rom[k, 1:, 2:9:3]
            out[1:, 0:9:3], out[1:, 2:9:3] = c * x - s * z, s * x + c * z
    return out.tobytes(), float((k + 1) % count)


def near(tiles, level_tiles, made, grounds, sent):
    """The chosen place's tiles of the block: a row of its first tile, then their triangles, tile after tile, `FACES` a tile."""
    x, z, _, which = unpack("4d", sent)
    if which > 2.0:                # the menu's floor is flat, and one triangle covers it
        out = np.zeros((SIDE * SIDE * FACES + 1, 9))
        out[0, :2], out[1::FACES] = (x, z), (-32, 0, -32, -32, 0, 96, 96, 0, -32)
        return out.tobytes()
    if which < 0.0:                # every tile of a made up place is level: two triangles at its height
        a, b = np.meshgrid(np.arange(x, x + SIDE), np.arange(z, z + SIDE), indexing="ij")
        i, j = np.floor((a + CELL / 2) / CELL).astype(int), np.floor((b + CELL / 2) / CELL).astype(int)
        u, v = (a + CELL / 2 - i * CELL).astype(int), (b + CELL / 2 - j * CELL).astype(int)
        y = np.frombuffer(grounds).reshape(RING, RING, CELL, CELL)[i % RING, j % RING, u, v]
        x0, z0 = a * TILE, b * TILE
        x1, z1 = x0 + TILE, z0 + TILE
        out = np.zeros((SIDE, SIDE, FACES, 9))
        out[:, :, 0] = np.stack([x0, y, z0, x0, y, z1, x1, y, z1], -1)
        out[:, :, 1] = np.stack([x0, y, z0, x1, y, z1, x1, y, z0], -1)
        head = np.zeros((1, 9))
        head[0, :2] = x, z
        return np.concatenate([head, out.reshape(-1, 9)]).tobytes()
    rom = np.frombuffer(level_tiles if which == 2.0 else tiles)
    first, size = rom[:2].astype(int), rom[2:4].astype(int)
    place = rom[4:].reshape(*size, -1, 9)
    out = np.zeros((SIDE, SIDE, FACES, 9))
    i, j = int(x) - first[0], int(z) - first[1]
    i0, j0, i1, j1 = max(i, 0), max(j, 0), min(i + SIDE, size[0]), min(j + SIDE, size[1])
    if i1 > i0 and j1 > j0:
        out[i0 - i:i1 - i, j0 - j:j1 - j, :place.shape[2]] = place[i0:i1, j0:j1]
    head = np.zeros((1, 9))
    head[0, :2] = x, z
    return np.concatenate([head, out.reshape(-1, 9)]).tobytes()
