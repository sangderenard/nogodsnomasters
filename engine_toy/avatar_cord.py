"""The cord at the back of the second body's head: a thick trunk cable from its skull socket to a wall harness.

The cable is the diagnostic bench's (`cable_bake`): the same discrete rod, with its bending energy, its weight, its floor and
its links held to length by the bench's own projection (`cable_projection`, the even links and then the odd ones). The bench
looks for the shape a lead rests in, and takes as long as it takes. This one hangs from a head that walks about, so its law takes
that energy's forces and moves the cable by them, `STEPS` times a turn; left alone it comes to the shape the bench finds
(`rest()`, which is also what it starts from).

    avatar_cord     a turn of the cable: held at the skull while it is plugged in there, always held at the harness. A press of the
                    socket's collar lets it go, and takes it again where the cord reaches. `feed` is what goes up it to the pack:
                    whether it is in, the amps the charger gives while it is on, how taut it is and which way it then lets nobody go
    avatar_jacket   the cable as it is drawn: a round skin on those points, thick at both ends where its plugs are
"""
import numpy as np

import avatar_body
import cable_bake

STOCK = "avatar-trunk"
#: neoprene-jacketed power trunk, four 6 AWG cores: 28 mm over the jacket
cable_bake.CABLES.setdefault(STOCK, {"radius": 0.014, "kg_per_m": 0.75, "ei": 4.0, "material": "black-rubber", "mu": 0.7})
SPEC = cable_bake.CABLES[STOCK]
LENGTH, LINKS = 7.5, 60
NODES, REST = LINKS + 1, LENGTH / LINKS
STEPS = 64                         # a turn; each ends with one even and one odd half of the projection
BOXES = 4                          # solid things on the floor it is kept out of
SOCKET_UP, SOCKET_BACK = avatar_body.SKULL_UP - avatar_body.EYES, avatar_body.SKULL_BACK + 0.028      # m: the skull socket's mouth from between the eyes
BODY = 0.25                        # m: how near the body's middle it may come, with a battery on its back
KB = SPEC["ei"] / REST ** 3
MASS = SPEC["kg_per_m"] * REST

DRAWN = 0.004, 0.03                 # drawn out by this much of its length it begins to stop the body, and stops it
LEAD = 10                          # the cable's way at the head is from this node
PULLS = 1.6                        # how taut it gets when somebody is past that: over 1 it draws the body back
TAUT, SLACK = 0.96, 0.92            # of its length: where the cord stops the body, and where it begins to

SOURCE = f"""
def avatar_cord_row(points, speeds, seat, plugged, socket_press, supply_a, charger_v, harness, harness_out, low_x, high_x, low_z, high_z, high_y, open_y, elapsed, ends, lead, links_mean, up, east, north,
                    flat, one, all_boxes, even, odd, slots,
                    link, link_t, bend, bend_t):
    h = elapsed.clamp(min=1e-4, max=0.018) / {float(STEPS)!r}
    out = seat[:, 3:6] * flat / ((seat[:, 3:6] * flat * seat[:, 3:6]) @ one + 1e-12).sqrt() * -1.0
    socket = seat[:, 0:3] + up * {SOCKET_UP!r} + out * {SOCKET_BACK!r}
    reach = socket - harness
    far = ((reach * reach) @ one + 1e-12).sqrt()
    near = (({TAUT * LENGTH!r} - far) * 1e9).clamp(min=0.0, max=1.0)
    pressed = (socket_press * 1e9).clamp(min=0.0, max=1.0)
    held = plugged * (1.0 - pressed) + (1.0 - plugged) * pressed * near
    first = ends[:, 0:1] * held
    second = ends[:, 1:2] * held
    free = 1.0 - first - second - ends[:, 2:3] - ends[:, 3:4]
    # a room is solid to its ceiling, but only to its floor while the body itself is in it
    within = ((seat[:, 0:1] - low_x).minimum(high_x - seat[:, 0:1]).minimum((seat[:, 2:3] - low_z).minimum(high_z - seat[:, 2:3])) * 1e9).clamp(min=0.0, max=1.0)
    top_y = high_y - (high_y - open_y) * within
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
        over = top_y - y[:, 1:2]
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
        v = (moved / h).clamp(min=-12.0, max=12.0)
        lies = (sunk * 1e9).clamp(min=0.0, max=1.0)
        slide = ((v * flat * v) @ one + 1e-12).sqrt()
        v = v * (1.0 - lies @ flat * ({SPEC["mu"] * cable_bake.GRAVITY!r} * h / slide).clamp(min=0.0, max=1.0))
    # how taut it is, by the way across or by how far it is drawn out round what it lies against, and which way along the floor it
    # then lets the body go no farther: away from where the cable near its head comes from
    d = link @ x
    drawn_out = links_mean @ ((d * d) @ one + 1e-30).sqrt() / {REST!r} - 1.0
    straight = ((far - {SLACK * LENGTH!r}) / {(TAUT - SLACK) * LENGTH!r}).clamp(min=0.0, max={PULLS!r})
    taut = held * straight.maximum(((drawn_out - {DRAWN[0]!r}) / {DRAWN[1] - DRAWN[0]!r}).clamp(min=0.0, max=1.0))
    reach = socket - lead @ x
    along = reach * flat / ((reach * flat * reach) @ one + 1e-12).sqrt()
    live = held * ((charger_v - 90.0) * 1e9).clamp(min=0.0, max=1.0)
    feed = (held * slots[0:1, :] + supply_a * live * slots[1:2, :] + taut * slots[2:3, :]
            + along[:, 0:1] * slots[3:4, :] + along[:, 2:3] * slots[4:5, :])
    return x, v, held, feed
"""


SIDES = 10
VERTICES = LINKS * SIDES * 6
JACKET_SOURCE = f"""
def avatar_jacket_row(points, harness, ahead, up, one, about_x, about_y, thick, low, high, turned, corner_a, corner_b, corner_c, corner_d, places, facing):
    # a frame at each point: across the cable level with the floor as far as it can be, and the other way across
    run = ahead @ points
    run = run / ((run * run) @ one + 1e-18).sqrt()
    span = points[{NODES - 1}:{NODES}, :] - points[0:1, :]
    side = span[:, 2:3] * facing[0:1, :] - span[:, 0:1] * facing[1:2, :]
    side = side / ((side * side) @ one + 1e-12).sqrt()
    side = side - run * ((run * side) @ one)
    side = side / ((side * side) @ one + 1e-12).sqrt()
    other = (run[:, 1:2] * side[:, 2:3] - run[:, 2:3] * side[:, 1:2]) * facing[0:1, :]
    other = other + (run[:, 2:3] * side[:, 0:1] - run[:, 0:1] * side[:, 2:3]) * up
    other = other + (run[:, 0:1] * side[:, 1:2] - run[:, 1:2] * side[:, 0:1]) * facing[1:2, :]
    out = side.reshape({NODES}, 1, 3) * about_x + other.reshape({NODES}, 1, 3) * about_y
    skin = (points - harness).reshape({NODES}, 1, 3) + out * thick
    # each link's quads: its ring and the next, each side and the next
    a = (low @ skin.reshape({NODES}, {SIDES * 3})).reshape({LINKS}, {SIDES}, 3)
    b = (high @ skin.reshape({NODES}, {SIDES * 3})).reshape({LINKS}, {SIDES}, 3)
    na = (low @ out.reshape({NODES}, {SIDES * 3})).reshape({LINKS}, {SIDES}, 3)
    nb = (high @ out.reshape({NODES}, {SIDES * 3})).reshape({LINKS}, {SIDES}, 3)
    c = turned @ a
    d = turned @ b
    nc = turned @ na
    nd = turned @ nb
    at = (a.reshape({LINKS * SIDES}, 1, 3) * corner_a + b.reshape({LINKS * SIDES}, 1, 3) * corner_b
          + c.reshape({LINKS * SIDES}, 1, 3) * corner_c + d.reshape({LINKS * SIDES}, 1, 3) * corner_d).reshape({VERTICES}, 3)
    normal = (na.reshape({LINKS * SIDES}, 1, 3) * corner_a + nb.reshape({LINKS * SIDES}, 1, 3) * corner_b
              + nc.reshape({LINKS * SIDES}, 1, 3) * corner_c + nd.reshape({LINKS * SIDES}, 1, 3) * corner_d).reshape({VERTICES}, 3)
    return at @ places[0:3, :] + normal @ places[3:6, :]
"""


def jacket_constants():
    turn = 2 * np.pi * np.arange(SIDES) / SIDES
    ahead = np.zeros((NODES, NODES))
    for k in range(NODES):
        ahead[k, min(k + 1, LINKS)] += 1.0
        ahead[k, max(k - 1, 0)] -= 1.0
    thick = np.full(NODES, SPEC["radius"])
    thick[:3], thick[-3:] = (0.026, 0.026, 0.020), (0.022, 0.030, 0.030)       # the skull's plug and its strain relief, and the wall's
    corners = np.zeros((4, 6))
    for k, vertex in enumerate((0, 2, 1, 2, 3, 1)):         # a, c, b and c, d, b: their fronts outward
        corners[vertex, k] = 1.0
    names = {f"corner_{n}": corners[k].reshape(1, 6, 1) for k, n in enumerate("abcd")}
    return {"ahead": ahead, "up": [[0.0, 1.0, 0.0]], "one": np.ones((3, 1)), "about_x": np.cos(turn).reshape(1, SIDES, 1), "about_y": np.sin(turn).reshape(1, SIDES, 1),
            "thick": thick.reshape(NODES, 1, 1), "low": np.eye(NODES)[:-1], "high": np.eye(NODES)[1:], "turned": np.roll(np.eye(SIDES), 1, axis=1),
            **names, "places": np.eye(6), "facing": [[1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]}


def constants():
    n = np.arange(LINKS)
    link = np.zeros((LINKS, NODES))
    link[n, n], link[n, n + 1] = -1.0, 1.0
    bend = link[1:, 1:] @ np.eye(NODES)[1:] - link[:-1, :-1] @ np.eye(NODES)[:-1]
    ends = np.zeros((NODES, 4))
    ends[0, 0] = ends[1, 1] = ends[-2, 2] = ends[-1, 3] = 1.0
    even = (n % 2 == 0).astype(float)[:, None]
    lead = np.zeros((1, NODES))
    lead[0, LEAD] = 1.0
    return {"ends": ends, "lead": lead, "links_mean": np.full((1, LINKS), 1.0 / LINKS), "up": [[0.0, 1.0, 0.0]], "east": [[1.0, 0.0, 0.0]], "north": [[0.0, 0.0, 1.0]], "flat": [[1.0, 0.0, 1.0]],
            "one": np.ones((3, 1)), "all_boxes": np.ones((BOXES, 1)), "even": even, "odd": 1.0 - even, "slots": np.eye(5), "link": link, "link_t": link.T, "bend": bend, "bend_t": bend.T}


def box_constants(boxes):
    """The law's columns from low and high corners, and for a room how high it still is while the body is in it; what is left of
    them stands nowhere near."""
    if len(boxes) > BOXES:
        raise ValueError(f"The cord lies round {BOXES} things, not {len(boxes)}")
    low, high = np.full((BOXES, 3), 900.0), np.full((BOXES, 3), 901.0)
    opened = high[:, 1].copy()
    for k, (a, b, *floor) in enumerate(boxes):
        low[k], high[k] = np.asarray(a, float) - SPEC["radius"], np.asarray(b, float) + SPEC["radius"]
        opened[k] = floor[0] + SPEC["radius"] if floor else high[k, 1]
    return {"low_x": low[:, 0], "high_x": high[:, 0], "low_z": low[:, 2], "high_z": high[:, 2], "high_y": high[:, 1], "open_y": opened}


SHAPE, V3, ONE = (NODES, 3), (1, 3), (1, 1)
LAWS = {"avatar_cord": (SOURCE, {"points": SHAPE, "speeds": SHAPE, "seat": (1, 6), "plugged": ONE, "socket_press": ONE, "supply_a": ONE, "charger_v": ONE, "harness": V3, "harness_out": V3,
                                 **{n: (1, BOXES) for n in ("low_x", "high_x", "low_z", "high_z", "high_y", "open_y")}, "elapsed": ONE, **{n: np.shape(v) for n, v in constants().items()}},
                        {"points_next": SHAPE, "speeds_next": SHAPE, "plugged_next": ONE, "feed": (1, 5)}),
        "avatar_jacket": (JACKET_SOURCE, {"points": SHAPE, "harness": V3, **{n: np.shape(v) for n, v in jacket_constants().items()}}, {"mesh": (VERTICES, 6)})}


def socket(seat):
    """Where the skull socket is on a body whose eye and look are `seat`, and which way it faces."""
    seat = np.asarray(seat, float)
    out = -seat[3:6] * (1, 0, 1)
    out /= np.linalg.norm(out)
    return seat[:3] + (0, SOCKET_UP, 0) + out * SOCKET_BACK, out


def drawn(points, harness):
    """The jacket's vertices round `points`, as the package has them until the pack's board has turned: a place and a normal each."""
    k = {n: np.asarray(v, float) for n, v in jacket_constants().items()}
    points = np.asarray(points, float)
    unit = lambda v: v / np.linalg.norm(v, axis=1, keepdims=True)          # noqa: E731
    run, span = unit(k["ahead"] @ points), points[-1] - points[0]
    side = np.repeat([[span[2], 0.0, -span[0]]], NODES, axis=0)
    side = unit(unit(side) - run * np.sum(run * unit(side), axis=1, keepdims=True))
    out = side[:, None] * k["about_x"] + np.cross(run, side)[:, None] * k["about_y"]
    skin = points[:, None] - harness + out * k["thick"]
    ring = lambda v: np.stack([v[:-1], v[1:], np.roll(v[:-1], -1, axis=1), np.roll(v[1:], -1, axis=1)], axis=2)          # noqa: E731
    corner = [int(np.argmax(column)) for column in np.concatenate([k[f"corner_{n}"][:, :, 0] for n in "abcd"]).T]
    return np.concatenate([ring(v)[:, :, corner].reshape(-1, 3) for v in (skin, out)], axis=1)


def rest(seat, harness, harness_out, boxes=()):
    """The shape the bench's own simulator finds for it between that body and the harness, from its cache once it has."""
    at, out = socket(seat)
    points, report = cable_bake.baked(at, out, np.asarray(harness, float), np.asarray(harness_out, float), LENGTH, cable=STOCK,
                                      floor_y=0.0, boxes=boxes)
    return cable_bake._resample(points, NODES), report
