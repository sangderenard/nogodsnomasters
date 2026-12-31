"""The second body as the holodeck's own place shows it.

The box stands in the place the box shows, with its rack beside it, and the second player's body stands there where it stands
in the level: it turns when you turn and walks when you walk. The Place Server draws it as one more slice of the place, from
the pose the Player machine gives the body, so what moves on the screens is what moves outside.
"""

from functools import lru_cache

import numpy as np

import place_server

SIDES = 6                                    # a round part's sides: the whole figure has to go in one slice
SKIN = (0.74, 0.76, 0.78)

SOURCE = """
def holodeck_double_row(pose, first, second, third, rest, straight, moved, at_first, at_second, at_third):
    put = pose.reshape(4, 4) @ straight + moved
    return (first @ put) @ at_first + (second @ put) @ at_second + (third @ put) @ at_third + rest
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
    """A body of `avatar_card.BODIES` in its own frame, its feet at 0 and its face to +z: (triangles, 3, 3)."""
    import avatar_card

    turn = 2 * np.pi * np.arange(SIDES) / SIDES
    round_ = np.stack([np.sin(turn), np.zeros(SIDES), np.cos(turn)], axis=1)
    parts, out = avatar_card.BODIES[body]().parts, []
    if all(part.attributes.get("shape") == "model-mesh" for part in parts):
        import avatar_body

        return avatar_body.figure(place_server.SLICE)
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
    if len(out) > place_server.SLICE:
        raise ValueError(f"The figure has {len(out)} triangles, and a slice takes {place_server.SLICE}")
    return np.array(out)


def constants(body, origin, anchor, slices, triangles):
    """The chip's ROM: the figure, where the level's `origin` lies in the place (`anchor`), and its slice's number, the one after
    the `slices` of the place itself."""
    rows, width = place_server.SLICE + 1, place_server.WIDTH
    faces = figure(body)
    corners = np.zeros((3, rows, 4))
    corners[:, 1:len(faces) + 1, :3], corners[:, 1:len(faces) + 1, 3] = faces.swapaxes(0, 1), 1.0
    rest = np.zeros((rows, width))
    rest[0, :3] = slices, slices + 1, triangles
    rest[1:len(faces) + 1, 9:12] = SKIN
    moved = np.zeros((4, 3))
    moved[3] = np.asarray(anchor, float) - np.asarray(origin, float)
    at = np.eye(width)
    return {"first": corners[0], "second": corners[1], "third": corners[2], "rest": rest, "straight": np.eye(4)[:, :3], "moved": moved,
            "at_first": at[0:3], "at_second": at[3:6], "at_third": at[6:9]}


ROWS = (place_server.SLICE + 1, 4)
LAW = (SOURCE, {"pose": (1, 16), "first": ROWS, "second": ROWS, "third": ROWS, "rest": (ROWS[0], place_server.WIDTH), "straight": (4, 3),
                "moved": (4, 3), **{n: (3, place_server.WIDTH) for n in ("at_first", "at_second", "at_third")}},
       {"figure": (ROWS[0], place_server.WIDTH)})
