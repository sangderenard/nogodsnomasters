"""The second body as the holodeck's own place shows it.

The box stands in the place the box shows, with its rack beside it, and the second player's body stands there where it stands
in the level: it turns when you turn and walks when you walk, with its own legs. The Place Server draws it as one more slice of the place, from
the pose the Player machine gives the body, so what moves on the screens is what moves outside.

`holodeck_lead` is the cord in its head, another slice: a skin round the points the pack's own board has for the cord, where they lie in
the level. In the level, which is seen with that body's own eyes, the cord is all there is to see of it. In the place where the body itself
is seen, it has its battery on its back too, and the cord goes to its post.
"""

from functools import lru_cache

import numpy as np

import avatar_card
import avatar_cord
import map_machine

SIDES = 6                                    # a round part's sides: the whole figure has to go in one slice
SKIN = (0.74, 0.76, 0.78)

SOURCE = """
def holodeck_double_row(figure_poses, first, second, third, of_first, of_second, of_third, rest, lift, at_first, at_second, at_third):
    a = (first.reshape(ROWS, 4, 1) * (of_first @ figure_poses).reshape(ROWS, 4, 4)).sum(dim=1)
    b = (second.reshape(ROWS, 4, 1) * (of_second @ figure_poses).reshape(ROWS, 4, 4)).sum(dim=1)
    c = (third.reshape(ROWS, 4, 1) * (of_third @ figure_poses).reshape(ROWS, 4, 4)).sum(dim=1)
    return (a @ lift) @ at_first + (b @ lift) @ at_second + (c @ lift) @ at_third + rest
""".replace("ROWS", str(map_machine.SLICE + 1))


LINKS, ROUND = avatar_cord.LINKS, 4          # the cord's skin has a flat side for each of these
PACKED = 4                                   # rows of eight triangles after the cord's: the battery's box and the post's two
LEAD_FACES = (LINKS + PACKED) * ROUND * 2
CORD, CASE, IRON = (0.95, 0.42, 0.05), (0.10, 0.10, 0.11), (0.30, 0.32, 0.22)
LEAD_SOURCE = f"""
def holodeck_lead_row(cord, figure_poses, carried, served, ahead, one, up, facing, about_x, about_y, thick, low, high, turned, tri_a, tri_c, pack_first, pack_second, pack_third, post_first, post_second,
                      post_third, after, last, straight, moved, at_first, at_second, at_third, tint):
    hall = 1.0 - (served[:, 0:1] * 1e9).clamp(min=0.0, max=1.0)
    run = ahead @ cord
    run = run / ((run * run) @ one + 1e-18).sqrt()
    span = cord[{LINKS}:{LINKS + 1}, :] - cord[0:1, :]
    side = span[:, 2:3] * facing[0:1, :] - span[:, 0:1] * facing[1:2, :]
    side = side / ((side * side) @ one + 1e-12).sqrt()
    side = side - run * ((run * side) @ one)
    side = side / ((side * side) @ one + 1e-12).sqrt()
    other = (run[:, 1:2] * side[:, 2:3] - run[:, 2:3] * side[:, 1:2]) * facing[0:1, :]
    other = other + (run[:, 2:3] * side[:, 0:1] - run[:, 0:1] * side[:, 2:3]) * up
    other = other + (run[:, 0:1] * side[:, 1:2] - run[:, 1:2] * side[:, 0:1]) * facing[1:2, :]
    place = cord + moved * hall
    skin = place.reshape({LINKS + 1}, 1, 3) + (side.reshape({LINKS + 1}, 1, 3) * about_x + other.reshape({LINKS + 1}, 1, 3) * about_y) * thick
    skin = skin.reshape({LINKS + 1}, {3 * ROUND})
    a = (low @ skin).reshape({LINKS + PACKED}, {ROUND}, 3)
    b = (high @ skin).reshape({LINKS + PACKED}, {ROUND}, 3)
    c = (turned @ a).reshape({(LINKS + PACKED) * ROUND}, 1, 3)
    d = (turned @ b).reshape({(LINKS + PACKED) * ROUND}, 1, 3)
    a = a.reshape({(LINKS + PACKED) * ROUND}, 1, 3)
    b = b.reshape({(LINKS + PACKED) * ROUND}, 1, 3)
    a = (a * tri_a + c * tri_c).reshape({LINKS + PACKED}, 24)
    d = (c * tri_a + d * tri_c).reshape({LINKS + PACKED}, 24)
    b = (b * (tri_a + tri_c)).reshape({LINKS + PACKED}, 24)
    # the battery where the body has it, and the post: nothing of either but where that body is seen from outside
    put = (figure_poses[0:1, :].reshape(4, 4) @ straight + last @ moved) * (hall * carried)
    stand = (straight + last @ moved) * hall
    a = a + after @ (pack_first @ put + post_first @ stand).reshape({PACKED}, 24)
    d = d + after @ (pack_second @ put + post_second @ stand).reshape({PACKED}, 24)
    b = b + after @ (pack_third @ put + post_third @ stand).reshape({PACKED}, 24)
    return a.reshape({LEAD_FACES}, 3) @ at_first + d.reshape({LEAD_FACES}, 3) @ at_second + b.reshape({LEAD_FACES}, 3) @ at_third + tint
"""


def _rings(rings):
    """The triangles between rings of `SIDES` points each."""
    out = []
    for low, high in zip(rings, rings[1:]):
        for k in range(SIDES):
            a, b, c, d = low[k], low[(k + 1) % SIDES], high[(k + 1) % SIDES], high[k]
            out += [t for t in ((a, d, c), (a, c, b)) if np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0])) > 1e-9]
    return out


@lru_cache(maxsize=4)
def figure(body):
    """A body of `avatar_card.BODIES` in its own frame, its feet at 0 and its face to +z: (triangles, 3, 3), and which of its poses each corner has."""
    turn = 2 * np.pi * np.arange(SIDES) / SIDES
    round_ = np.stack([np.sin(turn), np.zeros(SIDES), np.cos(turn)], axis=1)
    parts, out = avatar_card.BODIES[body]().parts, []
    if all(part.attributes.get("shape") == "model-mesh" for part in parts):
        import avatar_body

        return avatar_body.figure(map_machine.SLICE)
    for part in parts:
        at, shape = np.asarray(part.position, float), part.attributes.get("shape")
        if shape == "lathe":
            if not np.allclose(part.attributes["lathe_axis"], (0, 1, 0)):
                raise ValueError(f"{part.identity} is not turned about its height")
            out += _rings([at + (0, along, 0) + round_ * radius for along, radius in part.attributes["lathe_profile_m"]])
        elif shape == "swept-tube":
            out += _rings([at + point + round_ * part.attributes["sweep_radius_m"] for point in np.asarray(part.attributes["sweep_points_m"], float)])
        else:
            raise ValueError(f"{part.identity} has no shape the figure can take")
    if len(out) > map_machine.SLICE:
        raise ValueError(f"The figure has {len(out)} triangles, and a slice takes {map_machine.SLICE}")
    return np.array(out), np.zeros((len(out), 3), int)


def constants(body, origin, anchor, slices, triangles):
    """The chip's ROM: the figure, where the level's `origin` lies in the place (`anchor`), and its slice's number, the one after
    the `slices` of the place itself. The cord's comes after that."""
    rows, width = map_machine.SLICE + 1, map_machine.WIDTH
    faces, posed = figure(body)
    corners = np.zeros((3, rows, 4))
    corners[:, 1:len(faces) + 1, :3], corners[:, 1:len(faces) + 1, 3] = faces.swapaxes(0, 1), 1.0
    rest = np.zeros((rows, width))
    rest[0, :3] = slices, slices + 2, triangles
    rest[1:len(faces) + 1, 9:12] = SKIN
    lift = np.eye(4)[:, :3]
    lift[3] = np.asarray(anchor, float) - np.asarray(origin, float)
    at = np.eye(width)
    return {"first": corners[0], "second": corners[1], "third": corners[2], "rest": rest, "lift": lift,
            **{f"of_{n}": np.concatenate([np.zeros((1, avatar_card.GAIT_POSES)), np.eye(avatar_card.GAIT_POSES)[posed[:, k]], np.zeros((rows - 1 - len(faces), avatar_card.GAIT_POSES))])
               for k, n in enumerate(("first", "second", "third"))},
            "at_first": at[0:3], "at_second": at[3:6], "at_third": at[6:9]}


def _box(centre, half):
    """A box's twelve triangles, their fronts outward, its top and bottom last: (12, 3, 3)."""
    out, signs = [], np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)])
    for k in (0, 2, 1):
        for side in (-1.0, 1.0):
            corner = np.zeros((4, 3))
            corner[:, k], corner[:, [(k + 1) % 3, (k + 2) % 3]] = side, signs[::int(side)]
            quad = np.asarray(centre, float) + corner * half
            out += [quad[[0, 1, 2]], quad[[0, 2, 3]]]
    return np.array(out)


def lead_constants(origin, anchor, pack, post):
    """The cord's chip's ROM. `pack` is the battery's box on the body, in the body's own frame, and `post` the two of the post in the
    level: a middle and a half size each."""
    at, rows = np.eye(map_machine.WIDTH), LINKS + PACKED
    nodes, turn = np.eye(LINKS + 1), 2 * np.pi * (np.arange(ROUND) + 0.5) / ROUND
    jacket = avatar_cord.jacket_constants()
    faces = {"pack": np.zeros((8 * PACKED, 3, 4)), "post": np.zeros((8 * PACKED, 3, 4))}
    tint = np.zeros((LEAD_FACES, map_machine.WIDTH))
    tint[:8 * LINKS, 9:12] = CORD
    # the post's column has no top or bottom: there is no room for them, and its plates hide them
    for name, boxes, first, colour in (("pack", [pack], 0, CASE), ("post", post, 12, IRON)):
        made = np.concatenate([_box(*box) for box in boxes])[:8 * PACKED - first]
        faces[name][first:first + len(made), :, :3], faces[name][first:first + len(made), :, 3] = made, 1.0
        tint[8 * LINKS + first:8 * LINKS + first + len(made), 9:12] = colour
    low, high, after = np.zeros((rows, LINKS + 1)), np.zeros((rows, LINKS + 1)), np.zeros((rows, PACKED))
    low[:LINKS], high[:LINKS], after[LINKS:] = nodes[:-1], nodes[1:], np.eye(PACKED)
    return {"ahead": jacket["ahead"], "one": np.ones((3, 1)), "up": [[0.0, 1.0, 0.0]], "facing": [[1.0, 0.0, 0.0], [0.0, 0.0, 1.0]],
            "about_x": np.cos(turn).reshape(1, ROUND, 1), "about_y": np.sin(turn).reshape(1, ROUND, 1), "thick": jacket["thick"],
            "low": low, "high": high, "turned": np.roll(np.eye(ROUND), 1, axis=1), "tri_a": [[[1.0], [0.0]]], "tri_c": [[[0.0], [1.0]]],
            **{f"{name}_{n}": faces[name][:, k] for name in faces for k, n in enumerate(("first", "second", "third"))},
            "after": after, "last": np.eye(4)[:, 3:], "straight": np.eye(4)[:, :3], "moved": [np.asarray(anchor, float) - np.asarray(origin, float)],
            "at_first": at[0:3], "at_second": at[3:6], "at_third": at[6:9], "tint": tint}


ROWS = (map_machine.SLICE + 1, 4)
LAW = (SOURCE, {"figure_poses": (avatar_card.GAIT_POSES, 16), "first": ROWS, "second": ROWS, "third": ROWS,
                **{f"of_{n}": (ROWS[0], avatar_card.GAIT_POSES) for n in ("first", "second", "third")}, "rest": (ROWS[0], map_machine.WIDTH), "lift": (4, 3),
                **{n: (3, map_machine.WIDTH) for n in ("at_first", "at_second", "at_third")}},
       {"figure": (ROWS[0], map_machine.WIDTH)})
LEAD_LAW = (LEAD_SOURCE, {"cord": (LINKS + 1, 3), "figure_poses": (avatar_card.GAIT_POSES, 16), "carried": (1, 1), "served": (1, 8), "ahead": (LINKS + 1,) * 2, "one": (3, 1), "up": (1, 3), "facing": (2, 3),
                         "about_x": (1, ROUND, 1), "about_y": (1, ROUND, 1), "thick": (LINKS + 1, 1, 1), "low": (LINKS + PACKED, LINKS + 1), "high": (LINKS + PACKED, LINKS + 1),
                         "turned": (ROUND, ROUND), "tri_a": (1, 2, 1), "tri_c": (1, 2, 1), **{f"{p}_{n}": (8 * PACKED, 4) for p in ("pack", "post") for n in ("first", "second", "third")},
                         "after": (LINKS + PACKED, PACKED), "last": (4, 1), "straight": (4, 3), "moved": (1, 3), **{n: (3, map_machine.WIDTH) for n in ("at_first", "at_second", "at_third")},
                         "tint": (LEAD_FACES, map_machine.WIDTH)},
            {"lead_faces": (LEAD_FACES, map_machine.WIDTH)})
if LEAD_FACES != map_machine.SLICE:
    raise ValueError("The cord does not fill a slice")
