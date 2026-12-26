"""Machine Sim farmhouse coop, run, and low-poly hens. Dimensions are metres."""

from math import ceil, sqrt

import numpy as np

import connector_bin as cbin
from house_parts import assembled
from light_table_parts import _machine
from light_table_scene import Placement
from room_parts import _box


WIDTH, DEPTH, RUN_END = 3.2, 2.1, 5.85
RUN_FLOOR, COOP_FLOOR = .035, .36
RUN_ROOF_HEIGHT = 2.28
HUMAN_ACCESS = (4.35, 5.34)
RUN_BOUNDS = ((.24, DEPTH + .31), (WIDTH - .24, RUN_END - .26))
RANGE_END = RUN_END + 2.5
GATE_CLEAR = (.21, .56)
RAMP_CLEAR = (2.025, 2.255)
SPREADER = (.46, 3.43)
DRINKER = (2.48, 4.65)
SPAWNS = ((.60, 4.12), (1.38, 4.78), (2.16, 3.68), (2.59, 5.25))
PLUMAGE = (("white-enamel", "bond-paper"), ("cork-board", "studio-oak"),
           ("black_matte_paint", "reference-gray"), ("bond-paper", "white-enamel"))
#: the service door in the west wall: z0, z1, y0, y1 of its opening, and how deep the space behind it is clear for a rack
SERVICE_DOOR, SERVICE_FACE = (.64, 1.53, .36, 1.75), .055
#: the parts that swing with it
SERVICE_LEAF = ("service_door", "door_brace", "dark_latch")
TIMBER, YELLOW, WHITE, ROOF = "coop-treated-pine", "coop-farmhouse-yellow", "white-enamel", "coop-tar-gravel"


def spawn_positions(count):
    if type(count) is not int or count < 1:
        raise ValueError("A flock needs a positive number of hens")
    if count <= len(SPAWNS):
        return np.asarray(SPAWNS[:count])
    columns = ceil(sqrt(2 * count))
    rows = ceil(2 * count / columns)
    x, z = np.meshgrid(np.linspace(.35, WIDTH - .35, columns), np.linspace(3.20, RUN_END - .37, rows))
    grid = np.column_stack((x.ravel(), z.ravel()))
    clear = (np.linalg.norm(grid[:, None] - (SPREADER, DRINKER), axis=2) > .27).all(axis=1)
    available = grid[clear]
    return available[np.linspace(0, len(available) - 1, count).astype(int)]


def _shell(free_roam):
    m = _machine("farmhouse-coop", "Farmhouse coop", "Painted timber henhouse and enclosed run for four hens.")

    def box(name, low, high, material, role, **attributes):
        m.parts.append(_box(f"{m.identity}.{name}", low, high, material, role=role, **attributes))

    def member(name, start, end, half_y, half_z, material, role):
        a, b = np.asarray(start), np.asarray(end)
        along = (b - a) / np.linalg.norm(b - a)
        m.parts.append(cbin._box(f"{m.identity}.{name}", (a + b) / 2,
            (np.linalg.norm(b - a) / 2, half_y, half_z), cbin._frame(along), material, role=role))

    def siding(name, start, end, bottom, top):
        a, b = np.asarray(start), np.asarray(end)
        length = np.linalg.norm(b - a)
        count = ceil(length / .19)
        across = np.array((-(b - a)[1], (b - a)[0])) / length
        y = (bottom + top) / 2
        for i in range(count):
            p, q = [a + (b - a) * k / count for k in (i, i + 1)]
            member(f"{name}.board_{i}", (p[0], y, p[1]), (q[0], y, q[1]),
                   (top - bottom) / 2, .023, YELLOW, "coop-siding")
            if i:
                p += across * .025
                q, r = p - (b - a) * (.017 / length), p + (b - a) * (.017 / length)
                member(f"{name}.batten_{i}", (q[0], y, q[1]), (r[0], y, r[1]),
                       (top - bottom) / 2, .019, YELLOW, "coop-batten")

    for i, (x, z) in enumerate(((.10, .10), (WIDTH - .10, .10),
                                (.10, DEPTH - .10), (WIDTH - .10, DEPTH - .10))):
        box(f"pier_{i}", (x - .16, -.035, z - .16), (x + .16, .105, z + .16), "concrete", "coop-pier")
        box(f"post_{i}", (x - .055, .105, z - .055), (x + .055, 1.91, z + .055), TIMBER, "coop-frame")
        trim_x = x + (-.103 if x < WIDTH / 2 else .103)
        box(f"corner_trim_{i}", (trim_x - .033, .31, z - .15), (trim_x + .033, 1.91, z + .15), WHITE, "coop-trim")
    box("deck", (0, .25, 0), (WIDTH, COOP_FLOOR, DEPTH), TIMBER, "coop-floor")
    eave = 1.91
    siding("rear", (0, 0), (WIDTH, 0), .36, eave)
    service_start, service_end = SERVICE_DOOR[:2]
    siding("west_rear", (0, service_start), (0, 0), .36, eave)
    siding("west_front", (0, DEPTH), (0, service_end), .36, eave)
    siding("west_header", (0, service_end), (0, service_start), 1.75, eave)
    siding("east", (WIDTH, 0), (WIDTH, DEPTH), .36, eave)
    for i, (x0, x1, y0, y1) in enumerate(((0, 1.91, .36, eave),
            (2.35, WIDTH, .36, eave), (1.91, 2.35, .83, eave))):
        siding(f"front_{i}", (x1, DEPTH), (x0, DEPTH), y0, y1)
    box("service_door", (-.063, .37, service_start + .025), (-.026, 1.73, service_end - .025),
        YELLOW, "coop-service-door")
    for i, z in enumerate((service_start, service_end)):
        box(f"service_jamb_{i}", (-.094, .36, z - .032), (-.060, 1.77, z + .032), WHITE, "coop-trim")
    for i, y in enumerate((.40, 1.75)):
        box(f"service_rail_{i}", (-.097, y - .027, service_start), (-.059, y + .027, service_end),
            WHITE, "coop-trim")
    member("door_brace", (-.082, .445, service_start + .07), (-.082, 1.68, service_end - .07),
           .026, .014, WHITE, "coop-trim")
    box("dark_latch", (-.121, 1.01, service_end - .134), (-.099, 1.043, service_end - .05),
        "blackened_steel", "coop-hardware")
    box("service_step", (-.49, 0., service_start - .06), (-.095, .17, service_end + .06),
        TIMBER, "coop-step")
    for i, x in enumerate((1.88, 2.38)):
        box(f"pop_jamb_{i}", (x - .032, .36, DEPTH + .060), (x + .032, .875, DEPTH + .094),
            WHITE, "coop-trim")
    box("pop_lintel", (1.85, .82, DEPTH + .059), (2.41, .874, DEPTH + .097), WHITE, "coop-trim")
    for z in (DEPTH + .33, DEPTH + .52, DEPTH + .71):
        y = .36 - (z - DEPTH) * .38
        box(f"ramp_cleat_{z:.2f}", (1.89, y, z - .018), (2.39, y + .021, z + .018), WHITE, "coop-ramp-cleat")
    member("ramp", (2.14, .36, DEPTH), (2.14, .043, DEPTH + .83), .024, .252, TIMBER, "coop-ramp")

    # Nearly flat built-up roof, with raised edges and a charcoal gravel surface.
    member("roof_deck", (WIDTH / 2, 1.93, -.175), (WIDTH / 2, 2.07, DEPTH + .19),
           .043, WIDTH / 2 + .16, TIMBER, "coop-roof-frame")
    member("tar_and_gravel", (WIDTH / 2, 1.983, -.195), (WIDTH / 2, 2.123, DEPTH + .21),
           .018, WIDTH / 2 + .175, ROOF, "roof-panel")
    gravel = np.random.default_rng(421)
    for i, (x, z) in enumerate(gravel.uniform((-.13, -.17), (WIDTH + .13, DEPTH + .18), (90, 2))):
        y = 2.001 + .14 * (z + .195) / (DEPTH + .405)
        radius = gravel.uniform(.012, .029)
        m.parts.append(cbin._lathe(f"{m.identity}.aggregate_{i}", (x, y, z), (0, 1, 0),
            [(0, radius), (radius * .29, radius * .65), (radius * .37, 0)],
            "black-nylon" if i % 3 else "blackened_steel", segments=5, role="coop-roof-aggregate"))
    for i, x in enumerate((-.15, WIDTH + .15)):
        member(f"rake_{i}", (x, 1.923, -.20), (x, 2.064, DEPTH + .21), .048, .026, WHITE, "roof-fascia")
    for i, (y, z) in enumerate(((1.92, -.18), (2.06, DEPTH + .198))):
        member(f"fascia_{i}", (-.17, y, z), (WIDTH + .17, y, z), .052, .025, WHITE, "roof-fascia")
    for i, y in enumerate((1.933, 1.968, 2.003)):
        box(f"vent_{i}", (.08, y, DEPTH - .031), (WIDTH - .08, y + .018, DEPTH + .02), WHITE, "coop-vent")
    for i in range(3):
        x = 1.38 + i * .49
        box(f"nest_back_{i}", (x, .48, .08), (x + .46, .86, .13), TIMBER, "coop-nest")
        box(f"nest_deck_{i}", (x, .47, .13), (x + .46, .51, .50), TIMBER, "coop-nest")
        box(f"nest_side_{i}", (x, .51, .13), (x + .038, .85, .50), TIMBER, "coop-nest")
    member("roost", (1.23, .92, .74), (2.99, .92, .74), .030, .030, TIMBER, "coop-roost")
    box("carrier_shelf", (.42, .52, .10), (.94, .57, .64), TIMBER, "coop-carrier-shelf")

    box("run_floor", (0, -.045, DEPTH), (WIDTH, RUN_FLOOR, RUN_END), "coop-run-bedding", "coop-run-floor",
        flock_anchor=True, flock_free_roam=free_roam)
    access_start, access_end = HUMAN_ACCESS
    for i, (x, z) in enumerate(((0, DEPTH), (WIDTH, DEPTH), (0, RUN_END), (WIDTH, RUN_END),
                                (0, 3.97), (WIDTH, 3.97), (.76, RUN_END),
                                (0, access_start), (0, access_end))):
        box(f"run_post_{i}", (x - .038, RUN_FLOOR, z - .038),
            (x + .038, RUN_ROOF_HEIGHT + .03, z + .038), WHITE, "coop-run-frame")
    gate_end = (.041, RUN_END + .68) if free_roam else (.721, RUN_END)

    def run_panel(side, a, b, bottom, top, frame_role="coop-run-frame"):
        a, b = np.asarray(a), np.asarray(b)
        for k, y in enumerate(np.linspace(bottom, top, 3 if top - bottom > .8 else 2)):
            member(f"{side}.rail_{k}", (a[0], y, a[1]), (b[0], y, b[1]), .025, .031, WHITE, frame_role)
        for k, p in enumerate(np.linspace(a, b, ceil(np.linalg.norm(b - a) / .11) + 1)[1:-1]):
            member(f"{side}.wire_u_{k}", (p[0], bottom, p[1]), (p[0], top, p[1]), .002, .002,
                   "galvanized-steel", "coop-run-wire")
        for k, y in enumerate(np.linspace(bottom, top, ceil((top - bottom) / .11) + 1)[1:-1]):
            member(f"{side}.wire_v_{k}", (a[0], y, a[1]), (b[0], y, b[1]), .002, .002,
                   "galvanized-steel", "coop-run-wire")

    run_panel("west_near", (0., DEPTH), (0., access_start), .085, RUN_ROOF_HEIGHT)
    run_panel("west_far", (0., access_end), (0., RUN_END), .085, RUN_ROOF_HEIGHT)
    run_panel("east", (WIDTH, DEPTH), (WIDTH, RUN_END), .085, RUN_ROOF_HEIGHT)
    run_panel("front", (.76, RUN_END), (WIDTH, RUN_END), .085, RUN_ROOF_HEIGHT)
    run_panel("gate", (.041, RUN_END), gate_end, .085, 1.60)
    run_panel("gate_transom", (0., RUN_END), (.76, RUN_END), 1.62, RUN_ROOF_HEIGHT)
    run_panel("rear_transom", (0., DEPTH), (WIDTH, DEPTH), 1.90, RUN_ROOF_HEIGHT)
    gate_brace = (.041, 1.54, RUN_END + .66) if free_roam else (.701, 1.54, RUN_END)
    member("gate.brace", (.041, .17, RUN_END), gate_brace, .022, .018, WHITE, "coop-run-frame")
    door_start, door_end = access_start + .048, access_end - .048
    run_panel("human_gate", (-.022, door_start), (-.022, door_end), .078, 2.13, "coop-human-gate")
    run_panel("human_gate_transom", (0., access_start), (0., access_end), 2.19, RUN_ROOF_HEIGHT)
    for i, z in enumerate((door_start, door_end)):
        box(f"human_gate.stile_{i}", (-.050, .055, z - .028), (.006, 2.155, z + .028),
            WHITE, "coop-human-gate")
    member("human_gate.brace", (-.042, .13, door_start), (-.042, 2.08, door_end),
           .024, .018, WHITE, "coop-human-gate")
    box("human_gate.latch", (-.086, 1.064, door_end - .10), (-.052, 1.112, door_end + .044),
        "blackened_steel", "coop-hardware")
    for i, z in enumerate(np.linspace(DEPTH, RUN_END, 4)):
        member(f"run_beam_{i}", (0, RUN_ROOF_HEIGHT, z), (WIDTH, RUN_ROOF_HEIGHT, z),
               .029, .037, TIMBER, "coop-run-frame")
    mesh_y = RUN_ROOF_HEIGHT + .016
    for i, x in enumerate(np.linspace(0, WIDTH, 30)[1:-1]):
        member(f"run_overhead_wire_x_{i}", (x, mesh_y, DEPTH), (x, mesh_y, RUN_END), .002, .002,
               "galvanized-steel", "coop-run-wire")
    for i, z in enumerate(np.linspace(DEPTH, RUN_END, 35)[1:-1]):
        member(f"run_overhead_wire_z_{i}", (0, mesh_y, z), (WIDTH, mesh_y, z), .002, .002,
               "galvanized-steel", "coop-run-wire")
    for name, (x, z), finish in (("spreader", SPREADER, YELLOW), ("waterer", DRINKER, WHITE)):
        if name == "spreader":
            m.parts.append(cbin._lathe(f"{m.identity}.spreader.disc", (x, .175, z), (0, 1, 0),
                [(0, 0), (0, .134), (.023, .134), (.023, 0)], "galvanized-steel", segments=14, role="coop-fixture"))
            for j, dx in enumerate((-.12, .12)):
                member(f"spreader.leg_{j}", (x + dx, .04, z - .105), (x + dx/2, .30, z), .017, .018, TIMBER, "coop-fixture")
            m.parts.append(cbin._lathe(f"{m.identity}.spreader.hopper", (x, .219, z), (0, 1, 0),
                [(0, 0), (0, .059), (.21, .168), (.37, .168), (.40, .137), (.40, 0)],
                finish, segments=16, role="coop-fixture"))
            continue
        m.parts.append(cbin._lathe(f"{m.identity}.{name}.tray", (x, RUN_FLOOR, z), (0, 1, 0),
            [(0, 0), (0, .175), (.062, .175), (.062, .156), (.024, .155), (.024, 0)],
            "cable-band-red", segments=18, role="coop-fixture"))
        m.parts.append(cbin._lathe(f"{m.identity}.{name}.hopper", (x, .061, z), (0, 1, 0),
            [(0, 0), (0, .091), (.22, .077), (.26, .047), (.26, 0)], finish, segments=16, role="coop-fixture"))
    patches = [(x, z, RUN_FLOOR) for x in (.14, WIDTH - .14) for z in np.linspace(3., RUN_END - .34, 8)]
    if free_roam:
        patches += [(x, z, 0.) for x in (.93, 1.63, 2.48, 2.94) for z in np.linspace(RUN_END + .42, RANGE_END - .22, 4)]
    for i, (x, z, y) in enumerate(patches):
        for j, dx in enumerate((-.07, 0., .05)):
            m.parts.append(cbin._lathe(f"{m.identity}.forage_{i}_{j}", (x, y, z), (dx * 3., 1, .19),
                [(0, .028), (.067 + .025 * j, .014), (.14 + .025 * j, 0)],
                "garden-leaf" if j else "garden-leaf-light", segments=5, role="coop-forage"))
    return m


def hen(body, wing):
    m = _machine("hen", "Hen", "Low-poly body, wings, tail, comb and feet.")

    def shape(name, at, axis, profile, material, segments=10):
        m.parts.append(cbin._lathe(f"hen.{name}", at, axis, profile, material, segments=segments, role="coop-hen"))

    shape("body", (0, .208, 0), (0, 0, 1),
          [(-.198, 0), (-.145, .079), (-.06, .123), (.056, .117), (.143, .069), (.17, 0)], body, 14)
    shape("neck", (0, .237, .081), (0, .81, .586),
          [(-.015, .055), (.041, .079), (.116, .049), (.152, .051), (.173, 0)], body)
    shape("head", (0, .375, .188), (0, 0, 1),
          [(-.063, 0), (-.043, .045), (.014, .049), (.052, .032), (.062, 0)], body, 12)
    shape("beak", (0, .365, .23), (0, -.12, 1), [(0, .023), (.057, 0)], YELLOW, 7)
    for i, (y, z) in enumerate(((.406, .15), (.419, .174), (.416, .196), (.405, .22))):
        shape(f"comb_{i}", (0, y, z), (0, 1, 0), [(0, .014), (.025, .010), (.035, 0)], "cable-band-red", 7)
    shape("wattle", (0, .326, .227), (0, -1, 0), [(0, .014), (.024, .013), (.035, 0)], "cable-band-red", 8)
    for side in (-1, 1):
        shape(f"wing_{side}", (side * .086, .224, -.014), (0, .13, 1),
              [(-.145, 0), (-.074, .045), (.035, .061), (.111, .034), (.133, 0)], wing)
        shape(f"eye_{side}", (side * .043, .388, .209), (side, 0, 0),
              [(0, .010), (.008, .008), (.011, 0)], "black_matte_paint", 8)
        foot = side * .048
        m.parts.append(cbin._tube(f"hen.shank_{side}", [(foot, .149, .011), (foot, .036, -.006), (foot, .014, .012)],
                                  .008, YELLOW, sides=7, role="coop-hen"))
        for toe in (-1, 0, 1):
            m.parts.append(cbin._tube(f"hen.toe_{side}_{toe}", [(foot, .015, .010), (foot + toe * .023, .007, .061)],
                                      .004, YELLOW, sides=6, role="coop-hen"))
    for i, angle in enumerate((-.42, 0., .42)):
        shape(f"tail_{i}", (angle * .08, .243, -.131), (angle, .71, -.67),
              [(0, .025), (.092, .044), (.185, .018), (.203, 0)], wing, 8)
    return m


def chicken_coop(*, count=len(SPAWNS), free_roam=False):
    from learning_rack import coop_learning_carrier

    placements = [Placement("shell", _shell(free_roam), (0, 0, 0)),
                  Placement("carrier", coop_learning_carrier(), (.69, .57, .49))]
    for i, (x, z) in enumerate(spawn_positions(count)):
        placements.append(Placement(f"hen_{i}", hen(*PLUMAGE[i % len(PLUMAGE)]), (x, RUN_FLOOR, z)))
    return assembled("chicken-coop", "Farmhouse chicken coop", placements)


def flock_placement(nodes):
    anchor, = (n for n in nodes.values() if n.get("flock_anchor"))
    carrier, = (name.rsplit(".", 1)[0] for name, n in nodes.items()
                if n.get("chicken_carrier") and n.get("nn_action") == "learn")
    x, y, z = anchor["reference_position"]
    half_x, half_y, half_z = anchor["body_half_extent_m"]
    origin = (x - half_x, y + half_y, z - half_z - DEPTH)
    scopes = {name.rsplit("/", 1)[0] for name, n in nodes.items() if n.get("part_role") == "coop-hen"}
    hens = [{"owner": f"chicken_coop/hen_{i}", "spawn_xz_m": spawn.tolist()}
            for i, spawn in enumerate(spawn_positions(len(scopes)))]
    if {hen["owner"] for hen in hens} != scopes:
        raise ValueError("Flock mesh scopes do not match the carrier lanes")
    return {"carrier": carrier, "origin_m": origin, "free_roam": anchor["flock_free_roam"], "hens": hens}


def coop_site(lot, grounds, free_roam):
    """Reserve the west side of the private garden behind the rear crosswalk."""
    center = (grounds[0] + grounds[1]) / 2
    x, z = center - WIDTH - 1.72, lot[2] + 1.08
    return x, x + WIDTH, z, z + (RANGE_END if free_roam else RUN_END)


def service_door_records(pose):
    """The service door for the walker: a leaf hung on its north jamb, swinging out to the west."""
    z0, z1 = SERVICE_DOOR[0] + .025, SERVICE_DOOR[1] - .025
    y0, y1, x = .37, 1.73, -.063
    yield f'door "coop service door" {x} {(y0 + y1) / 2:.9g} {(z0 + z1) / 2:.9g} {z1 - z0:.9g} 0 104 0'
    yield f"hinge {pose} 0 -1 0 {x} {(y0 + y1) / 2:.9g} {z0:.9g}"
    yield f"cabinet_leaf 0 0 1 0 1 0 -1 0 0 {y1 - y0:.9g} 0"


def place_coop(bounds, grounds, grade, garden, *, count, free_roam):
    from house_garden import _path

    x, _, z, _ = bounds
    front = z + RUN_END
    center = (grounds[0] + grounds[1]) / 2
    _path(garden, "coop_approach", [(center, front + .46), (x + .38, front + .46)],
          .88, "private_garden")
    return Placement("chicken_coop", chicken_coop(count=count, free_roam=free_roam), (x, grade, z))
