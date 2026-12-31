"""The cord at the back of the second body's head: a thick trunk cable from its skull socket to a wall harness.

The cable is the diagnostic bench's (`cable_bake`): the same discrete rod, with its bending energy, its weight, its floor and
its links held to length by the bench's own projection (`cable_projection`, the even links and then the odd ones). The bench
looks for the shape a lead rests in, and takes as long as it takes. This one hangs from a head that walks about, so its law takes
that energy's forces and moves the cable by them, `STEPS` times a turn; left alone it comes to the shape the bench finds
(`rest()`, which is also what it starts from).

    avatar_cord     a turn of the cable: held at the skull while it is plugged in there, always held at the harness
"""
import numpy as np

import cable_bake

STOCK = "avatar-trunk"
#: neoprene-jacketed power trunk, four 6 AWG cores: 28 mm over the jacket
cable_bake.CABLES.setdefault(STOCK, {"radius": 0.014, "kg_per_m": 0.75, "ei": 4.0, "material": "black-rubber", "mu": 0.7})
SPEC = cable_bake.CABLES[STOCK]
LENGTH, LINKS = 7.5, 60
NODES, REST = LINKS + 1, LENGTH / LINKS
STEPS = 64                         # a turn; each ends with one even and one odd half of the projection
BOXES = 4                          # solid things on the floor it is kept out of
SOCKET_UP, SOCKET_BACK = -0.09, 0.115      # m: the skull socket from between the eyes
BODY = 0.17                        # m: how near the body's middle it may come
KB = SPEC["ei"] / REST ** 3
MASS = SPEC["kg_per_m"] * REST

TAUT, SLACK = 0.96, 0.88            # of its length: where the cord stops the body, and where it begins to

SOURCE = f"""
def avatar_cord_row(points, speeds, seat, plugged, harness, harness_out, low_x, high_x, low_z, high_z, high_y, elapsed, ends, up, east, north,
                    flat, one, all_boxes, even, odd,
                    link, link_t, bend, bend_t):
    h = elapsed.clamp(min=1e-4, max=0.018) / {float(STEPS)!r}
    out = seat[:, 3:6] * flat / ((seat[:, 3:6] * flat * seat[:, 3:6]) @ one + 1e-12).sqrt() * -1.0
    socket = seat[:, 0:3] + up * {SOCKET_UP!r} + out * {SOCKET_BACK!r}
    first = ends[:, 0:1] * plugged
    second = ends[:, 1:2] * plugged
    free = 1.0 - first - second - ends[:, 2:3] - ends[:, 3:4]
    clamp = first @ socket + second @ (socket + out * {REST!r}) + ends[:, 3:4] @ harness + ends[:, 2:3] @ (harness + harness_out * {REST!r})
    mobility = (link.abs() @ free).clamp(min=1e-12)
    x = points * free + clamp
    v = speeds * free
    for step in range({STEPS}):
        g = bend_t @ (bend @ x) * {KB!r}
        v = (v - g * (h / {MASS!r}) - up * (h * {cable_bake.GRAVITY!r})) * (1.0 - 1.2 * h) * free
        y = x + v * h
        d = link @ y
        n = ((d * d) @ one + 1e-30).sqrt()
        y = y - link_t @ ((n - {REST!r}) / n * d * even / mobility) * free
        d = link @ y
        n = ((d * d) @ one + 1e-30).sqrt()
        y = y - link_t @ ((n - {REST!r}) / n * d * odd / mobility) * free
        # beside the body and round it, under the head
        across = (y - seat[:, 0:3]) * flat
        away = ((across * across) @ one + 1e-12).sqrt()
        beside = ((seat[:, 1:2] - 0.12 - y[:, 1:2]) * 50.0).clamp(min=0.0, max=1.0)
        y = y + across / away * ({BODY + SPEC["radius"]!r} - away).clamp(min=0.0) * beside * free
        # out of what stands on the floor (a column each), by its nearest side or over its top
        west = y[:, 0:1] - low_x
        east_in = high_x - y[:, 0:1]
        south = y[:, 2:3] - low_z
        north_in = high_z - y[:, 2:3]
        over = high_y - y[:, 1:2]
        side_x = west.minimum(east_in)
        side_z = south.minimum(north_in)
        side = side_x.minimum(side_z)
        deep = side.minimum(over).clamp(min=0.0)
        on_top = ((side - over) * 1e9).clamp(min=0.0, max=1.0)
        by_x = (1.0 - on_top) * ((side_z - side_x) * 1e9).clamp(min=0.0, max=1.0)
        by_z = 1.0 - on_top - by_x
        to_x = ((west - east_in) * 1e9).clamp(min=-1.0, max=1.0)
        to_z = ((south - north_in) * 1e9).clamp(min=-1.0, max=1.0)
        y = y + (((deep * on_top) @ all_boxes) @ up + ((deep * by_x * to_x) @ all_boxes) @ east + ((deep * by_z * to_z) @ all_boxes) @ north) * free
        sunk = ({SPEC["radius"]!r} - y[:, 1:2]).clamp(min=0.0)
        y = y + (sunk * free) @ up
        moved = (y - x) * free
        x = x + moved
        v = moved / h
        lies = (sunk * 1e9).clamp(min=0.0, max=1.0)
        slide = ((v * flat * v) @ one + 1e-12).sqrt()
        v = v * (1.0 - lies @ flat * ({SPEC["mu"] * cable_bake.GRAVITY!r} * h / slide).clamp(min=0.0, max=1.0))
    # how taut it is, and which way along the floor it then lets the body go no farther
    reach = socket - harness
    far = ((reach * reach) @ one + 1e-12).sqrt()
    taut = plugged * ((far - {SLACK * LENGTH!r}) / {(TAUT - SLACK) * LENGTH!r}).clamp(min=0.0, max=1.0)
    along = reach * flat / ((reach * flat * reach) @ one + 1e-12).sqrt()
    return x, v, taut, along
"""


def constants():
    n = np.arange(LINKS)
    link = np.zeros((LINKS, NODES))
    link[n, n], link[n, n + 1] = -1.0, 1.0
    bend = link[1:, 1:] @ np.eye(NODES)[1:] - link[:-1, :-1] @ np.eye(NODES)[:-1]
    ends = np.zeros((NODES, 4))
    ends[0, 0] = ends[1, 1] = ends[-2, 2] = ends[-1, 3] = 1.0
    even = (n % 2 == 0).astype(float)[:, None]
    return {"ends": ends, "up": [[0.0, 1.0, 0.0]], "east": [[1.0, 0.0, 0.0]], "north": [[0.0, 0.0, 1.0]], "flat": [[1.0, 0.0, 1.0]],
            "one": np.ones((3, 1)), "all_boxes": np.ones((BOXES, 1)), "even": even, "odd": 1.0 - even, "link": link, "link_t": link.T, "bend": bend, "bend_t": bend.T}


SHAPE, V3, ONE = (NODES, 3), (1, 3), (1, 1)
LAWS = {"avatar_cord": (SOURCE, {"points": SHAPE, "speeds": SHAPE, "seat": (1, 6), "plugged": ONE, "harness": V3, "harness_out": V3,
                                 **{n: (1, BOXES) for n in ("low_x", "high_x", "low_z", "high_z", "high_y")}, "elapsed": ONE, **{n: np.shape(v) for n, v in constants().items()}},
                        {"points_next": SHAPE, "speeds_next": SHAPE, "taut": ONE, "along": V3})}


def socket(seat):
    """Where the skull socket is on a body whose eye and look are `seat`, and which way it faces."""
    seat = np.asarray(seat, float)
    out = -seat[3:6] * (1, 0, 1)
    out /= np.linalg.norm(out)
    return seat[:3] + (0, SOCKET_UP, 0) + out * SOCKET_BACK, out


def rest(seat, harness, harness_out, boxes=()):
    """The shape the bench's own simulator finds for it between that body and the harness, from its cache once it has."""
    at, out = socket(seat)
    points, report = cable_bake.baked(at, out, np.asarray(harness, float), np.asarray(harness_out, float), LENGTH, cable=STOCK,
                                      floor_y=0.0, boxes=boxes, link_m=REST)
    return cable_bake._resample(points, NODES), report
