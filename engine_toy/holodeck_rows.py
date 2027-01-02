"""The holodeck's chips: each one an AbstractTensor law that Turing compiles to a Nodus row.

A law here is the chip's program and its reference at once: `reference(NAME, ...)` runs the same source eagerly, and
the compiled row is held to it. No belt, surface, contact, sequence or linkage of the room is solved in hand-written
native code.

  holodeck_filter     the Geometry Filter: from the triangles a map server sends, how high the ground is around the
                      room and where something solid stands on it
  holodeck_belt       the ground's run under whoever is in the room, and where in the served place the room then stands
  holodeck_floor      the piecewise cubic Bezier floor under them, shaped to that place's ground
  holodeck_contact    a round foot resting on that floor, and how far it may go before a face too high to step on
  holodeck_sequence   the order the room comes on in once its door has shut, and what it has charge of meanwhile
  holodeck_double     the second player's body, as the served place shows it
  holodeck_lead       the cord in its head and the battery on its back, as the served place shows them
  holodeck_door       the lifting wall's four-bar linkage: where its wall, arms and cylinders stand, the pressure its weight
                      asks of the cylinders and the oil they take

The floor's patches belong to the ground, not to the room: they are `PATCH` metres a side on a lattice of the served
place, and run across the room with it, so an edge keeps its shape as it comes. `PATCHES` a side reach one past the
room on every side; they share their edges, `CONTROLS` control heights a side, rows along x.
"""

import numpy as np

import display_panel_law
import avatar_battery
import avatar_cord
import dungeon
import dungeon_foes
import holodeck_double
import portal_door

from hot_light_rows import write_row_request

ROOM, HEIGHT = 4.0, 3.0
PATCH = 0.25
PATCHES = int(ROOM / PATCH) + 3
CONTROLS = 3 * PATCHES + 1
CORNERS = 4 * PATCHES              # the drawn surface's rows: each patch's own two ends and two between
BLOCK = PATCHES + 8                # patches a side of the ground the Geometry Filter hands over at once
GROUNDS = 84                       # points a side of it, a third of a patch apart
RISE = 1.35                        # the actuators' stroke
MIDDLE = 0.45                      # where in it whoever is in the room is kept, as the place climbs or falls
KERB = 0.45                        # a wall comes into the room as a kerb this high, and climbs to the whole stroke while it is there
TALL = 1.20                        # ground this far over the pit is a wall too
FOOT, BODY, STEP_UP = 0.10, 0.24, 0.202    # the walker's round foot, its half width, the most it steps up
NEAR = 11                          # patches a side the contact looks at
NEARS = 3 * NEAR + 1
SEEDS, LOOKS, REACH = 5, 14, 0.98  # places a side a contact is looked for from; places along each way it may go
RATE = 60.0

STAGES = (                         # what comes on, when after the interior is turned on, and over how long
    ("contact", 0.0, 0.05), ("sides", 0.9, 1.4), ("ends", 2.0, 1.4), ("ceiling", 3.2, 1.2), ("ground", 4.2, 1.4),
    ("rise", 5.8, 2.6), ("belt", 8.4, 1.0), ("outside", 1.4, 3.0))
LAST = max(start + span for _, start, span in STAGES)
PICTURES = ("wall +x", "wall -x", "wall +z", "wall -z", "ceiling", "ground", "out +x", "out -x", "out +z", "out -z", "stand front", "stand back")
SHOWN = dict(zip(PICTURES, ("ends", "ends", "sides", "sides", "ceiling", "ground", *["outside"] * 4, "sides", "outside")))

TILE, CELLS, TILES = 0.5, 6, 14     # the map server's tiles: metres and ground points a side; tiles a side of the block
assert CELLS * TILES == GROUNDS and 3 * (BLOCK - PATCHES) + CONTROLS <= GROUNDS
FACES = 64                         # the most triangles that touch a tile
FILL = 0.12                        # how far the ground beside is taken for ground where the place has none

#: The ground under the room, from the triangles of the place near it: a row of the block's first tile, then the triangles of
#: its tiles, `FACES` a tile, three corners each. A triangle only ever meets the points of its own tile. In every column the
#: ground is the highest face looking up that is not over reach of the room; it is solid there when the first face over
#: reach looks up too, for then its underside is in the ground; and where the place has no ground at all. The two and the
#: block's first patch go out as one message, so that whoever reads them never has half of it.
FILTER_SOURCE = f"""
def holodeck_filter_row(near, place, points_x, points_z, spread, spread_t, ground_at, solid_at, block_at, pair):
    faces = near[1:{FACES * TILES ** 2 + 1}, 0:9]
    to = place[:, 1:2] + {TALL!r}
    ax = faces[:, 0:1]
    ay = faces[:, 1:2]
    az = faces[:, 2:3]
    ux = faces[:, 3:4] - ax
    uy = faces[:, 4:5] - ay
    uz = faces[:, 5:6] - az
    vx = faces[:, 6:7] - ax
    vy = faces[:, 7:8] - ay
    vz = faces[:, 8:9] - az
    area = uz * vx - ux * vz
    flat = 1.0 - ((area.abs() - 1e-9) * 1e15).clamp(min=0.0, max=1.0)
    whole = area + flat
    # each face's three shares and its height are a part along x and a part along z
    x = points_x + near[0:1, 0:1] * {TILE!r} - ax
    z = points_z + near[0:1, 1:2] * {TILE!r} - az
    bx = x * (vz / whole) * -1.0
    bz = z * (vx / whole)
    cx = x * (uz / whole)
    cz = z * (ux / whole) * -1.0
    b = bx.reshape({FACES * TILES ** 2}, {CELLS}, 1) + (bz - flat * 1e9).reshape({FACES * TILES ** 2}, 1, {CELLS})
    c = cx.reshape({FACES * TILES ** 2}, {CELLS}, 1) + cz.reshape({FACES * TILES ** 2}, 1, {CELLS})
    miss = (b.minimum(c).minimum(1.0 - b - c) * -1e18).clamp(min=0.0, max=1e6)
    y = (ay + bx * uy + cx * vy).reshape({FACES * TILES ** 2}, {CELLS}, 1) + (bz * uy + cz * vy).reshape({FACES * TILES ** 2}, 1, {CELLS})
    down = (1.0 - (area * 1e15).clamp(min=0.0, max=1.0)).reshape({FACES * TILES ** 2}, 1, 1) * 1e6
    above = ((y - to) * 1e15).clamp(min=0.0, max=1e6)
    lower = y * -1.0 - miss + above - 1e6
    found = (y - miss - down - above).reshape({TILES ** 2}, {FACES}, {CELLS ** 2}).max(dim=1)
    faced = lower.reshape({TILES ** 2}, {FACES}, {CELLS ** 2}).max(dim=1)
    faced_up = (lower - down).reshape({TILES ** 2}, {FACES}, {CELLS ** 2}).max(dim=1)
    under = found.reshape({TILES}, {TILES}, {CELLS}, {CELLS}).swapaxes(1, 2).reshape({GROUNDS}, {GROUNDS})
    over = faced.reshape({TILES}, {TILES}, {CELLS}, {CELLS}).swapaxes(1, 2).reshape({GROUNDS}, {GROUNDS})
    over_up = faced_up.reshape({TILES}, {TILES}, {CELLS}, {CELLS}).swapaxes(1, 2).reshape({GROUNDS}, {GROUNDS})

    known = ((under + 5e5) * 1e9).clamp(min=0.0, max=1.0)
    height = known * under.clamp(min=-1e4)
    close = spread @ known @ spread_t
    beside = (spread @ height @ spread_t) / close.clamp(min=1e-30)
    solid = 1.0 - known * (1.0 - ((over_up + 5e5) * 1e9).clamp(min=0.0, max=1.0) * ((over_up - over + 1e-6) * 1e9).clamp(min=0.0, max=1.0))
    return ground_at @ (height + (1.0 - known) * beside) + solid_at @ solid + block_at @ (near[0:1, 0:2] * {TILE / PATCH!r}) @ pair
"""

MENU_RIM = 2.7                     # metres from the middle of a menu's page to its end: its gates are at 2.3 (holodeck_os)
BELT_SOURCE = f"""
def holodeck_belt_row(occupant, support, origin, place, belt, elapsed, running, risen, branch_v, bay, top_speed, centring, briskness, served, shown, seat, eye_slots, world_slots):
    dt = elapsed.clamp(min=1e-4, max=0.05)
    # which place: below 0 one that is made up, 0 the hall, 1 the level round the body outside, 2 and up the pages of the menu
    chosen = served[:, 0:1]
    menu = (chosen - 1.0).clamp(min=0.0, max=1.0)
    source = chosen.clamp(min=0.0, max=1.0) - menu
    eye_x = occupant[:, 0:1] - origin[:, 0:1]
    eye_y = occupant[:, 1:2] - origin[:, 1:2]
    eye_z = occupant[:, 2:3] - origin[:, 2:3]
    here = ((({ROOM / 2!r} - eye_x.abs()) * 1e9).clamp(min=0.0, max=1.0) * (({ROOM / 2!r} - eye_z.abs()) * 1e9).clamp(min=0.0, max=1.0)
            * (eye_y * 1e9).clamp(min=0.0, max=1.0) * (({HEIGHT!r} - eye_y) * 1e9).clamp(min=0.0, max=1.0))
    # at full power nobody outruns it; below 110 V it weakens, and under 60 V it stands still
    top = (top_speed * ((bay @ branch_v - 60.0) / 50.0).clamp(min=0.0, max=1.0)).clamp(min=1e-4, max=12.0)
    centring = centring.clamp(min=0.0, max=6.0)
    wish_x = here * running * top * ((occupant[:, 5:6] + centring * eye_x) / top * -1.0).tanh()
    wish_z = here * running * top * ((occupant[:, 6:7] + centring * eye_z) / top * -1.0).tanh()
    ease = (briskness * dt).clamp(min=0.0, max=1.0)
    belt_x = belt[:, 0:1] + ease * (wish_x - belt[:, 0:1])
    belt_z = belt[:, 1:2] + ease * (wish_z - belt[:, 1:2])
    # the place climbs or falls so that the ground here stays about the middle of the stroke; over a hole it does not
    # follow, nor over a wall that has come up under them, which they do not stand on
    stands = support[:, 3:4] - origin[:, 1:2]
    foot = occupant[:, 7:8] - origin[:, 1:2]
    on_it = 1.0 - ((stands - foot - {STEP_UP + 0.1!r}) * 1e9).clamp(min=0.0, max=1.0)
    climb = here * risen * on_it * (3.0 * (stands - {MIDDLE!r})).clamp(min=-1.2, max=1.2) * (stands * 10.0).clamp(min=0.0, max=1.0)
    # in the level the body outside takes the steps, and the room stands where its eyes are whoever's is inside
    place_x = (1.0 - source) * (place[:, 0:1] - dt * belt_x) + source * (seat[:, 0:1] - here * eye_x)
    place_y = place[:, 1:2] + dt * climb
    place_z = (1.0 - source) * (place[:, 2:3] - dt * belt_z) + source * (seat[:, 2:3] - here * eye_z)
    eye = (eye_x * eye_slots[0:1, :] + eye_y * eye_slots[1:2, :] + eye_z * eye_slots[2:3, :]
           + occupant[:, 3:4] * eye_slots[3:4, :] + occupant[:, 4:5] * eye_slots[4:5, :])
    world = (place_x * world_slots[0:1, :] + place_z * world_slots[1:2, :] + belt_x * world_slots[2:3, :]
             + belt_z * world_slots[3:4, :] + place_y * world_slots[4:5, :])
    moved = belt_x * world_slots[0:1, 0:2] + belt_z * world_slots[1:2, 0:2]
    # once the interior has gone off, or another place is chosen, the place begins again where it began
    keeps = ((running + risen) * 1e9).clamp(min=0.0, max=1.0) * (1.0 - ((chosen - shown).abs() * 1e9).clamp(min=0.0, max=1.0))
    along = keeps + source * (1.0 - keeps)
    # a page of the menu ends just past its gates
    out = (place_x * place_x + place_z * place_z).sqrt()
    rim = 1.0 - menu * (1.0 - {MENU_RIM!r} / out.clamp(min={MENU_RIM!r}))
    along = along * rim
    place_next = along * (place_x * world_slots[0:1, 0:3] + place_z * world_slots[2:3, 0:3]) + keeps * place_y * world_slots[1:2, 0:3]
    return place_next, moved, eye, world, (belt_x * belt_x + belt_z * belt_z).sqrt(), chosen.clamp(min=-1e6, max=1e6)
"""

#: `ground` is the served place's height at every control of the block that starts at patch `block`, and `solid` is 1 where
#: something stands higher than a head. The control heights are that ground's, each seam taking the mean of its two
#: neighbours where the ground runs on smoothly, which joins the patches without a bend, and its own height at an edge.
#:
#: What it draws is that of a great many small articulators over a bed of fluid, a sample of the surface each. The fluid
#: carries most of the skin; an articulator has the rest of it, the fluid's drag, and its share of whoever stands there. A
#: rising one takes force times speed over its efficiency, which is little under a light load and falls away toward the top
#: slew speed; a sinking one only its valve's part. All of them pay to hold still, with the square of the force. Under about
#: 110 V they are slower, and at 60 V their valves shut and the surface keeps its shape.
SKIN_PA, DRAG_PA_S_M, STALL_PA = 39.0, 120.0, 12000.0      # the weight left to them, the fluid's drag, and what holds them still
SLEW_M_S, PEAK, SLEWED, LIGHT, SINKING = 3.0, 0.72, 0.65, 0.06, 0.15
HOLD_W_M2, IDLE_W_M2 = 400.0, 4.0
DRIVE_A = 60.0                                             # the most their supply passes
SKID = 0.2                                                 # the belt's friction under a body
BODY_N, SOLE = 80.0 * 9.80665, 0.12                        # who stands there, and how wide the skin spreads them
SAMPLE_M2 = (PATCH / 4) ** 2
FLOOR_SOURCE = f"""
def holodeck_floor_row(area, place, eye, controls, start, elapsed, risen, retract, lift_speed, belt, branch_v, bay,
                       rows, block_rows, mean, mean_t, bend, bend_t, value, value_t, slope, slope_t, corners, pair):
    ground = area[0:{GROUNDS}, :]
    solid = area[{GROUNDS}:{2 * GROUNDS}, :]
    block = area[{2 * GROUNDS}:{2 * GROUNDS + 1}, 0:2]
    dt = elapsed.clamp(min=1e-4, max=0.05)
    at_x = ((place[:, 0:1] - {ROOM / 2!r}) / {PATCH!r}).floor() - 1.0
    at_z = ((place[:, 2:3] - {ROOM / 2!r}) / {PATCH!r}).floor() - 1.0
    from_x = (at_x - block[:, 0:1]).clamp(min=0.0, max={float(BLOCK - PATCHES)!r}) * 3.0
    from_z = (at_z - block[:, 1:2]).clamp(min=0.0, max={float(BLOCK - PATCHES)!r}) * 3.0
    take_x = (1.0 - (rows + from_x - block_rows).abs()).clamp(min=0.0)
    take_z = (1.0 - (rows + from_z - block_rows).abs()).clamp(min=0.0).swapaxes(0, 1)
    stands = take_x @ solid @ take_z
    over = take_x @ ground @ take_z - place[:, 1:2]
    wall = (stands + ((over - {TALL!r}) * 1e9).clamp(min=0.0, max=1.0)).clamp(min=0.0, max=1.0)
    low = over.clamp(min=0.0, max={TALL!r})
    kerb = (low * (1.0 - ((over - {TALL!r}) * 1e9).clamp(min=0.0, max=1.0)) + {KERB!r}).clamp(max={RISE!r})
    level = wall * {RISE!r} + (1.0 - wall) * low
    sharp_x = ((bend @ level).abs() * 40.0 - 1.0).clamp(min=0.0, max=1.0)
    joined = sharp_x * level + (1.0 - sharp_x) * (mean @ level)
    sharp_z = ((joined @ bend_t).abs() * 40.0 - 1.0).clamp(min=0.0, max=1.0)
    joined = sharp_z * joined + (1.0 - sharp_z) * (joined @ mean_t)

    # behind whoever is in the room the floor sinks, all but the ground they stand on
    x = (rows / 3.0 + at_x) * {PATCH!r} - place[:, 0:1] - eye[:, 0:1]
    z = ((rows / 3.0 + at_z) * {PATCH!r} - place[:, 2:3] - eye[:, 2:3]).swapaxes(0, 1)
    away = (x * x + z * z + 1e-9).sqrt()
    ahead = (x * eye[:, 3:4].cos() + z * eye[:, 3:4].sin()) / away
    turned = ((ahead + 0.55) / 0.5).clamp(min=0.0, max=1.0)
    far = ((away - 0.75) / 0.5).clamp(min=0.0, max=1.0)
    seen = 1.0 - retract.clamp(min=0.0, max=1.0) * far * far * (3.0 - 2.0 * far) * (1.0 - turned * turned * (3.0 - 2.0 * turned))
    wanted = risen * seen * joined

    # the heights held go on with their own ground as the lattice runs
    shift_x = (1.0 - (rows + 3.0 * (at_x - start[:, 0:1]) - rows.swapaxes(0, 1)).abs()).clamp(min=0.0)
    shift_z = (1.0 - (rows + 3.0 * (at_z - start[:, 1:2]) - rows.swapaxes(0, 1)).abs()).clamp(min=0.0).swapaxes(0, 1)
    kept_x = shift_x.sum(dim=1, keepdim=True)
    kept_z = shift_z.sum(dim=0, keepdim=True)
    held = shift_x @ controls @ shift_z
    held = held + (1.0 - kept_x * kept_z) * (wanted - risen * seen * wall * ({RISE!r} - kerb))
    volts = bay @ branch_v
    most = lift_speed.clamp(min=0.2, max=6.0) * dt * ((volts - 60.0) / 50.0).clamp(min=0.0, max=1.0)
    lifted = held + (wanted - held).clamp(min=-1e9, max=1e9) * (most / ((wanted - held).abs() + 1e-12)).clamp(max=1.0)
    across = lifted @ value_t
    walls = wall @ value_t
    lines_x = (corners + at_x) * {PATCH!r} - place[:, 0:1]
    lines_z = (corners + at_z) * {PATCH!r} - place[:, 2:3]
    slope_x = slope @ across
    slope_z = value @ (lifted @ slope_t)

    # each articulator stands still in the room while the ground runs over it
    inside = (({ROOM / 2!r} - lines_x.abs()) * 1e9).clamp(min=0.0, max=1.0) @ (({ROOM / 2!r} - lines_z.abs()) * 1e9).clamp(min=0.0, max=1.0).swapaxes(0, 1)
    speed = (value @ (lifted - held) @ value_t / dt - belt[:, 0:1] * slope_x - belt[:, 1:2] * slope_z).clamp(min={-SLEW_M_S!r}, max={SLEW_M_S!r})
    off_x = lines_x - eye[:, 0:1]
    off_z = lines_z - eye[:, 2:3]
    sole = ((off_x * off_x * {-0.5 / SOLE ** 2!r}).exp() @ (off_z * off_z * {-0.5 / SOLE ** 2!r}).exp().swapaxes(0, 1)) * inside
    force = ({SKIN_PA!r} + {DRAG_PA_S_M!r} * speed.abs()) * {SAMPLE_M2!r} + sole * ({BODY_N!r} / (sole.sum(dim=0, keepdim=True).sum(dim=1, keepdim=True) + 1.0))
    strain = force / {STALL_PA * SAMPLE_M2!r}
    slew = speed.abs() / {SLEW_M_S!r}
    rising = speed.clamp(min=0.0) * (strain + {LIGHT!r}) * {STALL_PA * SAMPLE_M2 / PEAK!r} / (1.0 - {SLEWED!r} * slew * slew * slew)
    sinking = (speed * -1.0).clamp(min=0.0) * force * {SINKING!r}
    still = (strain * strain * {HOLD_W_M2!r} + {IDLE_W_M2!r}) * {SAMPLE_M2!r}
    # and the belt drags its skin from under whoever stands there
    drags = (belt[:, 0:1] * belt[:, 0:1] + belt[:, 1:2] * belt[:, 1:2]).sqrt() * {SKID * BODY_N / PEAK!r}
    watts = ((rising + sinking + still) * inside).sum(dim=0, keepdim=True).sum(dim=1, keepdim=True) + drags
    floor_a = (watts / volts.clamp(min=60.0)).clamp(max={DRIVE_A!r}) * ((volts - 40.0) / 20.0).clamp(min=0.0, max=1.0)
    return (lifted, value @ across, slope_x, slope_z, value @ walls, lines_x, lines_z,
            at_x * pair[0:1, :] + at_z * pair[1:2, :], ((wanted - lifted).abs().max() * 1000.0).reshape(1, 1), floor_a)
"""

CONTACT_SOURCE = f"""
def holodeck_contact_row(controls, start, place, belt, occupant, origin, machine, seeds, ways, along, first, rows, held_rows,
                         starts, e0, e1, e2, e3, slots):
    size = {PATCH!r}
    radius = {FOOT!r}
    foot_x = occupant[:, 0:1]
    foot_z = occupant[:, 2:3]
    # the foot in patches of the held lattice, and the part of it that is near
    in_x = (foot_x - origin[:, 0:1] + place[:, 0:1]) / size - start[:, 0:1]
    in_z = (foot_z - origin[:, 2:3] + place[:, 2:3]) / size - start[:, 1:2]
    from_x = (in_x.floor() - {NEAR // 2}.0).clamp(min=0.0, max={float(PATCHES - NEAR)!r})
    from_z = (in_z.floor() - {NEAR // 2}.0).clamp(min=0.0, max={float(PATCHES - NEAR)!r})
    near = ((1.0 - (rows + 3.0 * from_x - held_rows).abs()).clamp(min=0.0) @ controls
            @ (1.0 - (rows + 3.0 * from_z - held_rows).abs()).clamp(min=0.0).swapaxes(0, 1))
    in_x = (in_x - from_x) * size
    in_z = (in_z - from_z) * size

    # Newton from every seed, each kept to its best place: a step that rests lower, as over an edge, is halved. Every patch
    # passed gives its last height less its first, so each sum is the one patch the point is in.
    dx = seeds[:, 0:1]
    dz = seeds[:, 1:2]
    rests = dx * 0.0 - 1e9
    gx = dx * 0.0
    gz = dx * 0.0
    step_x = dx * 0.0
    step_z = dx * 0.0
    for turn in range(9):
        tx = dx + step_x
        tz = dz + step_z
        keep = {0.995 * FOOT!r} / (tx * tx + tz * tz + 1e-18).sqrt().clamp(min={0.995 * FOOT!r})
        tx = tx * keep
        tz = tz * keep
        far = ((in_x + tx) / size).clamp(min=0.0, max={NEAR - 1e-9!r}) - starts
        t = far.clamp(min=0.0, max=1.0)
        s = 1.0 - t
        here = (far * 1e12 + 1.0).clamp(min=0.0, max=1.0) * ((1.0 - far) * 1e12).clamp(min=0.0, max=1.0)
        vx = first + (s * s * s - 1.0) @ e0 + (3.0 * t * s * s) @ e1 + (3.0 * t * t * s) @ e2 + (t * t * t) @ e3
        sx = ((here * -3.0 * s * s) @ e0 + (here * (3.0 * s * s - 6.0 * t * s)) @ e1
              + (here * (6.0 * t * s - 3.0 * t * t)) @ e2 + (here * 3.0 * t * t) @ e3) / size
        bx = ((here * 6.0 * s) @ e0 + (here * (6.0 * t - 12.0 * s)) @ e1
              + (here * (6.0 * s - 12.0 * t)) @ e2 + (here * 6.0 * t) @ e3) / (size * size)
        far = ((in_z + tz) / size).clamp(min=0.0, max={NEAR - 1e-9!r}) - starts
        t = far.clamp(min=0.0, max=1.0)
        s = 1.0 - t
        here = (far * 1e12 + 1.0).clamp(min=0.0, max=1.0) * ((1.0 - far) * 1e12).clamp(min=0.0, max=1.0)
        vz = first + (s * s * s - 1.0) @ e0 + (3.0 * t * s * s) @ e1 + (3.0 * t * t * s) @ e2 + (t * t * t) @ e3
        sz = ((here * -3.0 * s * s) @ e0 + (here * (3.0 * s * s - 6.0 * t * s)) @ e1
              + (here * (6.0 * t * s - 3.0 * t * t)) @ e2 + (here * 3.0 * t * t) @ e3) / size
        bz = ((here * 6.0 * s) @ e0 + (here * (6.0 * t - 12.0 * s)) @ e1
              + (here * (6.0 * s - 12.0 * t)) @ e2 + (here * 6.0 * t) @ e3) / (size * size)
        along_x = vx @ near
        rising = sx @ near
        hx = (rising * vz).sum(dim=1, keepdim=True)
        hz = (along_x * sz).sum(dim=1, keepdim=True)
        under = (radius * radius - tx * tx - tz * tz).clamp(min=1e-8).sqrt()
        there = (along_x * vz).sum(dim=1, keepdim=True) + under - radius
        ux = hx - tx / under
        uz = hz - tz / under
        cube = under * under * under
        hxx = ((bx @ near) * vz).sum(dim=1, keepdim=True) - 1.0 / under - tx * tx / cube
        hxz = (rising * sz).sum(dim=1, keepdim=True) - tx * tz / cube
        hzz = (along_x * bz).sum(dim=1, keepdim=True) - 1.0 / under - tz * tz / cube
        curl = hxx * hzz - hxz * hxz
        peak = (curl * 1e9).clamp(min=0.0, max=1.0) * (hxx * -1e9).clamp(min=0.0, max=1.0)
        safe = curl * peak + (1.0 - peak)
        next_x = peak * (hxz * uz - hzz * ux) / safe + (1.0 - peak) * 0.02 * ux
        next_z = peak * (hxz * ux - hxx * uz) / safe + (1.0 - peak) * 0.02 * uz
        up = ((there - rests) * 1e15).clamp(min=0.0, max=1.0)
        stay = 1.0 - up
        dx = up * tx + stay * dx
        dz = up * tz + stay * dz
        rests = up * there + stay * rests
        gx = up * hx + stay * gx
        gz = up * hz + stay * gz
        step_x = up * next_x + stay * 0.5 * step_x
        step_z = up * next_z + stay * 0.5 * step_z
    best = rests.max(dim=0, keepdim=True)
    chosen = ((rests - best) * 1e12 + 1.0).clamp(min=0.0, max=1.0)
    share = chosen / chosen.sum(dim=0, keepdim=True)
    tilt_x = (share * gx).sum(dim=0, keepdim=True)
    tilt_z = (share * gz).sum(dim=0, keepdim=True)

    # how far each way before a face higher than a step
    t = (((in_x + ways[:, 0:1]) / size).clamp(min=0.0, max={NEAR - 1e-9!r}) - starts).clamp(min=0.0, max=1.0)
    s = 1.0 - t
    wx = first + (s * s * s - 1.0) @ e0 + (3.0 * t * s * s) @ e1 + (3.0 * t * t * s) @ e2 + (t * t * t) @ e3
    t = (((in_z + ways[:, 1:2]) / size).clamp(min=0.0, max={NEAR - 1e-9!r}) - starts).clamp(min=0.0, max=1.0)
    s = 1.0 - t
    wz = first + (s * s * s - 1.0) @ e0 + (3.0 * t * s * s) @ e1 + (3.0 * t * t * s) @ e2 + (t * t * t) @ e3
    faces = ((wx @ near) * wz).sum(dim=1, keepdim=True)
    high = ((faces - best - {STEP_UP!r}) * 1e9).clamp(min=0.0, max=1.0)
    free = ((ways[:, 2:3] * high + 9.0 * (1.0 - high)).swapaxes(0, 1) * along + 9.0 * (1.0 - along)) * -1.0
    free = free.max(dim=1, keepdim=True) * -1.0
    return (machine * slots[0:1, :] + foot_x * slots[1:2, :] + foot_z * slots[2:3, :] + (origin[:, 1:2] + best) * slots[3:4, :]
            + tilt_x * slots[4:5, :] + tilt_z * slots[5:6, :] + belt[:, 0:1] * slots[6:7, :] + belt[:, 1:2] * slots[7:8, :]
            + free[0:1, :] * slots[8:9, :] + free[1:2, :] * slots[9:10, :] + free[2:3, :] * slots[10:11, :] + free[3:4, :] * slots[11:12, :]
            + occupant[:, 8:9] * slots[12:13, :] + occupant[:, 9:10] * slots[13:14, :])
"""

#: `clock` runs forward through the stages while the interior is on and four times as fast back when it is not, so the
#: room always leaves the way it came. The door is let go only at the start of the clock, and the interior comes on
#: only behind a shut door: asked for while the door stands open or is still closing, it waits for it, its lamp lit; asking for
#: the door to open again takes it back.
#: `awake`: the panels' lamps are lit from the clock's first moment, before any picture.
SEQUENCE_SOURCE = f"""
def holodeck_sequence_row(interior_press, door_press, dock, flash, dock_heard, flash_heard, station_door, openness, interior, wanted, clock, elapsed, starts, spans, shows, claim, contact_slot, picture_slot):
    dt = elapsed.clamp(min=0.0, max=0.1)
    shut = ((0.002 - openness) * 1e9).clamp(min=0.0, max=1.0)
    # the station inside is dead from the clock's first moment: then only the rack ends it
    alive = 1.0 - (clock * 1e9).clamp(min=0.0, max=1.0)
    door = (door_press + station_door * alive).clamp(max=1.0)
    # the remote counts its presses, by its contacts on the wall and by its light in a hand: a number after one heard is a press
    docked = ((dock - dock_heard) * 1e9).clamp(min=0.0, max=1.0) * ((dock_heard + 0.5) * 1e9).clamp(min=0.0, max=1.0)
    flashed = ((flash - flash_heard) * 1e9).clamp(min=0.0, max=1.0) * ((flash_heard + 0.5) * 1e9).clamp(min=0.0, max=1.0)
    turn = (interior_press + docked * alive + flashed).clamp(max=1.0)
    asked = (wanted - door).abs()
    meant = (interior - turn).abs() * (1.0 - asked * door)
    on = meant * shut * (1.0 - asked)
    ran = (clock + dt * (on * 5.0 - 4.0)).clamp(min=0.0, max={LAST!r})
    done = ((ran - starts) / spans).clamp(min=0.0, max=1.0)
    levels = done * done * (3.0 - 2.0 * done)
    begun = (levels * 1e9).clamp(min=0.0, max=1.0)
    has = claim + begun[:, 0:1] * contact_slot + (ran * 1e9).clamp(min=0.0, max=1.0) * picture_slot
    idle = 1.0 - (ran * 1e9).clamp(min=0.0, max=1.0)
    return meant, asked, ran, levels @ shows, levels[:, 5:6], levels[:, 6:7], has, asked * idle, 1.0 - idle, dock.clamp(min=-1.0), flash.clamp(min=-1.0)
"""

#: The room's panels (display_panel_law), a row each, the floor's membrane among them: it is the same layers cast in
#: silicone, with its electronics in the pit; and the reference copy on its stand. By each: its front's picture, its back's.
PANELS = {"panel_px": ("wall +x", "out +x"), "wall_panel": ("wall -x", "out -x"), "panel_pz": ("wall +z", "out +z"),
          "panel_nz": ("wall -z", "out -z"), "panel_top": ("ceiling", None), "floor_bay": ("ground", None),
          "reference": ("stand front", "stand back")}
STAND = (2.0, 1.5)
SIZES = np.array([[ROOM, HEIGHT]] * 4 + [[ROOM, ROOM]] * 2 + [STAND])
N = len(PANELS)
HALL, LIT = 0.50, 0.85             # the light round the room, and a core's own under a picture
SEAMS = 0.015                      # how much of it comes in when the wall is shut

#: What the Panel Driver asks of them and what it tells the projector. A panel's glass is milky until its picture comes, and
#: is then held half way: the room lights up white, and the place appears in it. `skins` is what a picture is worn with, from
#: what its panel reports: how much of it is there, how the core glows in the middle and at the rim, and what the glass sends
#: back of the light in the hall. Inside there is only as much of that as the open wall lets in, so the shut room is dark.
DRIVE_SOURCE = f"""
def holodeck_drive_row(screen_press, lamp_press, glass_press, screen_switch, lamp_switch, glass_switch, levels, awake, hold, glow,
                       openness, dim, within, front, back, of_front, of_back, slots):
    screens_on = (screen_switch - screen_press).abs()
    lamps_on = (lamp_switch - lamp_press).abs()
    glass_on = (glass_switch - glass_press).abs()
    there = (1.0 - dim).clamp(min=0.0, max=1.0)        # a game turns the lamps down on who has lost it, and they never quite fail the glass
    asked = levels.swapaxes(0, 1)
    ahead = front @ asked
    behind = back @ asked
    drive = (ahead * screens_on * slots[0:1, :] + behind * screens_on * slots[1:2, :] + (ahead * 0.0 + 1.0) * lamps_on * awake * there * slots[2:3, :]
             + ahead * glass_on * hold.clamp(min=0.0, max=1.0) * slots[3:4, :])
    of = of_front + of_back
    shown = of_front @ glow[:, 3:4] + of_back @ glow[:, 4:5]
    skins = (shown * slots[0:1, :] + (of @ glow[:, 0:1]) * slots[1:2, :] + (of @ glow[:, 1:2]) * slots[2:3, :]
             + (of @ glow[:, 2:3]) * {HALL!r} * (1.0 - within * {1.0 - SEAMS!r} * (1.0 - (openness * 4.0).clamp(min=0.0, max=1.0))) * slots[3:4, :])
    return screens_on, lamps_on, glass_on, drive, skins
"""


def drive_constants():
    front, back = (np.array([[pictures[side] == name for name in PICTURES] for pictures in PANELS.values()], float) for side in (0, 1))
    return {"front": front, "back": back, "of_front": front.T, "of_back": back.T, "slots": np.eye(4),
            "within": np.array([[not name.startswith(("out", "stand"))] for name in PICTURES], float)}


def panel_constants():
    wide, high = SIZES[:, :1], SIZES[:, 1:]
    return {**display_panel_law.constants(wide, high), "gain": LIT * display_panel_law.gain(wide, high)}


#: The room's mains: a breaker for each panel and a main one, on two legs of 120 V. The floor's own is as large as the most
#: its supply passes (DRIVE_A) asks for, with its own heavier copper: on a panel's 20 A it opened under a long run at a wall,
#: and whoever was inside walked out over a dead floor. The main carries that and the panels of the same leg.
#: The Avatar Charger hangs on the first leg behind the main breaker, on a fuse of its own. A pole's heat gathers with the square of
#: what it carries over its rating (dimmer_law's thermal breaker) and opens it; ten times the rating opens it at once. A press
#: opens a closed one, closes an open one, and sets a tripped one back, open. The legs sag with what they carry, and so does
#: each branch's own cord.
BREAKERS = ("main", *PANELS)
BRANCH_A, FLOOR_BRANCH_A, MAIN_A, BREAKER_S = 20.0, 70.0, 125.0, 30.0
LEG_OHM, BRANCH_OHM, FLOOR_OHM = 0.015, 0.060, 0.0094         # 1 AWG, 12 AWG and 4 AWG copper, there and back
BREAKERS_SOURCE = f"""
def holodeck_breakers_row({", ".join(f"{b}_press" for b in BREAKERS)}, line_v, load_a, floor_a, charger_a, bay, closed, tripped, heat, elapsed, which, rated, branches, legs, first_leg):
    dt = elapsed.clamp(min=0.0, max=0.1)
    pressed = {" + ".join(f"{b}_press * which[:, {k}:{k + 1}]" for k, b in enumerate(BREAKERS))}
    branch_a = (load_a + bay * floor_a) * (branches @ (closed * (1.0 - tripped)))
    leg_a = legs @ branch_a + charger_a * first_leg * closed[0:1, :] * (1.0 - tripped[0:1, :])
    most = (leg_a[0:1, :] + leg_a[1:2, :] + (leg_a[0:1, :] - leg_a[1:2, :]).abs()) * 0.5
    amps = branches.swapaxes(0, 1) @ branch_a + most * which[:, 0:1]
    warm = (heat + dt * (amps * amps - rated * rated)).clamp(min=0.0)
    slow = ((warm - rated * rated * {BREAKER_S!r}) * 1e9).clamp(min=0.0, max=1.0)
    fast = ((amps - rated * 10.0) * 1e9).clamp(min=0.0, max=1.0)
    out = 1.0 - (1.0 - tripped) * (1.0 - slow) * (1.0 - fast)
    tripped_now = out * (1.0 - pressed)
    closed_now = out * closed * (1.0 - pressed) + (1.0 - out) * (closed - pressed).abs()
    heat_now = warm * (1.0 - out)
    on = closed_now * (1.0 - tripped_now)
    leg_v = line_v * on[0:1, :] - leg_a * {LEG_OHM!r}
    branch_v = ((legs.swapaxes(0, 1) @ leg_v - branch_a * ({BRANCH_OHM!r} - bay * {BRANCH_OHM - FLOOR_OHM!r})) * (branches @ on)).clamp(min=0.0)
    return closed_now, tripped_now, heat_now, branch_v, leg_a[0:1, :] + leg_a[1:2, :], leg_v[0:1, :], {", ".join(f"on[{k}:{k + 1}, :]" for k in range(len(BREAKERS)))}
"""


def breakers_constants():
    return {"which": np.eye(N + 1), "rated": np.array([[MAIN_A]] + [[FLOOR_BRANCH_A if name == "floor_bay" else BRANCH_A] for name in PANELS]), "branches": np.eye(N + 1)[1:],
            "bay": np.array([[name == "floor_bay"] for name in PANELS], float), "legs": np.array([[k % 2 == leg for k in range(N)] for leg in (0, 1)], float), "first_leg": [[1.0], [0.0]]}


#: The wall hangs on two arms a side: the upper turns by `SWEEP` as it opens, the lower follows, and the wall between
#: their pins goes up and over. `openness` is taken with a little less and a little more, for the slopes that say what
#: the cylinders must hold and how much oil a step of the wall takes.
SWEEP, LUG = 1.75, 0.62            # rad; how far along the upper arm the cylinder's rod is pinned
UPPER, LOWER, BASE = (-1.15, 3.08), (-1.50, 2.86), (-1.18, 1.18)          # the pivots on the building
PIN_U, PIN_L, WALL = (-2.14, 2.86), (-2.14, 2.04), (-2.07, 1.50)          # on the shut wall: its two pins, its middle
WALL_KG, BORES_M2 = 680.0, 2 * np.pi * 0.040 ** 2
DOOR_SOURCE = f"""
def holodeck_door_row(openness, around, first, stands, upper0, lower0, cylinder0, parts0, parts1, parts2, parts3,
                      lug, was_x, was_y, at_x, at_y, ones, cosine, sine, along, up, one):
    o = (openness + around).clamp(min=0.0, max=1.0)
    turn = o * {-SWEEP!r}
    cu = turn.cos()
    su = turn.sin()
    ux = {UPPER[0]!r} + cu * upper0[:, 0:1] - su * upper0[:, 1:2]
    uy = {UPPER[1]!r} + su * upper0[:, 0:1] + cu * upper0[:, 1:2]
    # the lower pin: on the lower arm's circle and one wall's hold from the upper pin, on the outer side
    dx = ux - {LOWER[0]!r}
    dy = uy - {LOWER[1]!r}
    square = dx * dx + dy * dy
    arm = lower0[:, 0:1] * lower0[:, 0:1] + lower0[:, 1:2] * lower0[:, 1:2]
    a = (arm - {(PIN_U[1] - PIN_L[1]) ** 2!r} + square) / (2.0 * square)
    h = ((arm - a * a * square).clamp(min=0.0) / square).sqrt()
    side = 1.0 - 2.0 * ((dy * h * -1.0) * 1e12).clamp(min=0.0, max=1.0)
    lx = a * dx - side * dy * h
    ly = a * dy + side * dx * h
    hold = {PIN_U[1] - PIN_L[1]!r}
    wall_c = (dy - ly) / hold
    wall_s = (lx - dx) / hold
    lower_c = (lx * lower0[:, 0:1] + ly * lower0[:, 1:2]) / arm
    lower_s = (ly * lower0[:, 0:1] - lx * lower0[:, 1:2]) / arm
    # the cylinder: its barrel turns on its base, its rod follows the lug on the upper arm
    gx = {UPPER[0]!r} + {LUG!r} * (ux - {UPPER[0]!r}) - {BASE[0]!r}
    gy = {UPPER[1]!r} + {LUG!r} * (uy - {UPPER[1]!r}) - {BASE[1]!r}
    long = (gx * gx + gy * gy).sqrt()
    shut = (cylinder0[:, 0:1] * cylinder0[:, 0:1] + cylinder0[:, 1:2] * cylinder0[:, 1:2]).sqrt()
    rod_c = (gx * cylinder0[:, 0:1] + gy * cylinder0[:, 1:2]) / (long * shut)
    rod_s = (gy * cylinder0[:, 0:1] - gx * cylinder0[:, 1:2]) / (long * shut)
    # what turns about a point standing at p and now at q is moved by q - R p; one row a body
    c = parts0 @ (first @ wall_c) + parts1 @ (first @ cu) + parts2 @ (first @ lower_c) + parts3 @ (first @ rod_c)
    s = parts0 @ (first @ wall_s) + parts1 @ (first @ su) + parts2 @ (first @ lower_s) + parts3 @ (first @ rod_s)
    pin_y = {LOWER[1]!r} + ly
    qx = at_x + parts0 @ (first @ ({LOWER[0]!r} + lx)) + lug @ (first @ (gx + {BASE[0]!r})) + stands[:, 0:1]
    qy = at_y + parts0 @ (first @ pin_y) + lug @ (first @ (gy + {BASE[1]!r})) + stands[:, 1:2]
    px = was_x + stands[:, 0:1]
    py = was_y + stands[:, 1:2]
    poses = c @ cosine + s @ sine + (qx - c * px + s * py) @ along + (qy - s * px - c * py) @ up + ones @ one
    middle = pin_y + wall_s * {WALL[0] - PIN_L[0]!r} + wall_c * {WALL[1] - PIN_L[1]!r}
    span = o[2:3, :] - o[1:2, :]
    climbs = (middle[2:3, :] - middle[1:2, :]) / span
    swept = (long[2:3, :] - long[1:2, :]) / span * {BORES_M2!r}
    return poses, {WALL_KG * 9.81!r} * climbs / swept, swept
"""


def door_constants(stands):
    entry = lambda *at: [float(k in at) for k in range(16)]          # noqa: E731  a pose's sixteen numbers, column by column
    sine = np.zeros(16)
    sine[1], sine[4] = 1.0, -1.0
    lug0 = [UPPER[k] + LUG * (PIN_U[k] - UPPER[k]) - BASE[k] for k in (0, 1)]
    return {"around": [0.0, -1e-3, 1e-3], "first": [1.0, 0.0, 0.0], "stands": stands,
            "upper0": np.subtract(PIN_U, UPPER), "lower0": np.subtract(PIN_L, LOWER), "cylinder0": lug0,
            # the wall, the upper arm, the lower arm, the barrel, the rod: which turns with what, the point each turns about
            # as it hangs shut, and where that point stays (the wall's pin and the rod's lug are carried)
            "parts0": [1, 0, 0, 0, 0], "parts1": [0, 1, 0, 0, 0], "parts2": [0, 0, 1, 0, 0], "parts3": [0, 0, 0, 1, 1], "lug": [0, 0, 0, 0, 1],
            "was_x": [PIN_L[0], UPPER[0], LOWER[0], BASE[0], BASE[0] + lug0[0]], "was_y": [PIN_L[1], UPPER[1], LOWER[1], BASE[1], BASE[1] + lug0[1]],
            "at_x": [0.0, UPPER[0], LOWER[0], BASE[0], 0.0], "at_y": [0.0, UPPER[1], LOWER[1], BASE[1], 0.0], "ones": np.ones(5),
            "cosine": entry(0, 5), "sine": sine, "along": entry(12), "up": entry(13), "one": entry(10, 15)}


def bernstein(t):
    s = 1.0 - t
    return np.array([s ** 3, 3 * t * s * s, 3 * t * t * s, t ** 3]), np.array(
        [-3 * s * s, 3 * s * s - 6 * t * s, 6 * t * s - 3 * t * t, 3 * t * t])


def floor_constants():
    value, slope = np.zeros((CORNERS, CONTROLS)), np.zeros((CORNERS, CONTROLS))
    for p in range(PATCHES):
        for k in range(4):
            v, d = bernstein(k / 3)
            value[4 * p + k, 3 * p:3 * p + 4], slope[4 * p + k, 3 * p:3 * p + 4] = v, d / PATCH
    mean, bend = np.eye(CONTROLS), np.zeros((CONTROLS, CONTROLS))
    for k in range(3, CONTROLS - 1, 3):
        mean[k, k - 1:k + 2] = 0.5, 0.0, 0.5
        bend[k, k - 1:k + 2] = 1.0, -2.0, 1.0
    corners = (np.arange(PATCHES)[:, None] + np.arange(4) / 3).reshape(-1, 1)
    return {"rows": np.arange(CONTROLS)[:, None], "bay": np.array([[name == "floor_bay" for name in PANELS]], float), "block_rows": np.arange(GROUNDS)[None], "corners": corners, "pair": np.eye(2),
            **{n + t: m.T if t else m for n, m in (("mean", mean), ("bend", bend), ("value", value), ("slope", slope))
               for t in ("", "_t")}}


def filter_constants():
    at, tile = np.arange(GROUNDS), np.arange(TILES)
    spread = np.exp(-np.abs(at[:, None] - at[None]) * PATCH / 3 / FILL)
    points = tile[:, None] * TILE + np.arange(CELLS)[None] * PATCH / 3           # a point just off the lattice hits no seam
    return {"points_x": np.repeat(np.repeat(points, TILES, axis=0), FACES, axis=0) + 1.3e-7,
            "points_z": np.repeat(np.tile(points, (TILES, 1)), FACES, axis=0) + 1.7e-7, "spread": spread, "spread_t": spread.T,
            "ground_at": np.eye(GROUNDS * 2 + 1, GROUNDS), "solid_at": np.eye(GROUNDS * 2 + 1, GROUNDS, -GROUNDS),
            "block_at": np.eye(GROUNDS * 2 + 1)[:, -1:], "pair": np.eye(2, GROUNDS)}


def contact_constants(machine=1):
    side = np.linspace(-0.7, 0.7, SEEDS) * FOOT
    ahead = np.linspace(REACH / LOOKS, REACH, LOOKS)
    ways, along = [], []
    for w, (x, z) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
        for aside in (-0.8 * BODY, 0.0, 0.8 * BODY):
            for d in ahead:
                ways.append((x * d + abs(z) * aside, z * d + abs(x) * aside, d))
                along.append(np.eye(4)[w])
    return {"machine": machine, "seeds": np.stack(np.meshgrid(side, side, indexing="ij"), -1).reshape(-1, 2),
            "ways": ways, "along": np.array(along).T, "first": np.eye(NEARS)[:1], "rows": np.arange(NEARS)[:, None],
            "held_rows": np.arange(CONTROLS)[None], "starts": np.arange(NEAR)[None],
            **{f"e{k}": np.eye(NEARS)[3 * np.arange(NEAR) + k] for k in range(4)}, "slots": np.eye(14)}


def sequence_constants(machine, low, high, panels=1, first_panel=0):
    names = [name for name, _, _ in STAGES]
    shows = np.zeros((len(STAGES), len(PICTURES)))
    for k, picture in enumerate(PICTURES):
        shows[names.index(SHOWN[picture]), k] = 1.0
    if names[0] != "contact" or names[5:7] != ["rise", "belt"]:
        raise ValueError("The sequence law reads contact, rise and belt at 0, 5 and 6")
    return {"starts": [s for _, s, _ in STAGES], "spans": [s for _, _, s in STAGES], "shows": shows,
            "claim": [machine, 0, 0, *low, *high, first_panel, panels],
            "contact_slot": np.eye(11)[1], "picture_slot": np.eye(11)[2]}


ONE, S, W = (1, 1), len(STAGES), 4 * 3 * LOOKS
AREA = (GROUNDS, GROUNDS)
AREA_ROWS = 2 * GROUNDS + 1        # what the filter hands over at once: the ground, what is solid, and the block's first patch
DOUBLE_SOURCE = holodeck_double.SOURCE
LEAD_SOURCE = holodeck_double.LEAD_SOURCE
DUNGEON_PIECE_SOURCE, DUNGEON_FOES_SOURCE, DUNGEON_SPRITE_SOURCE = dungeon.SOURCE, dungeon_foes.FOES_SOURCE, dungeon_foes.SPRITE_SOURCE
AVATAR_CORD_SOURCE, AVATAR_JACKET_SOURCE, AVATAR_BATTERY_SOURCE = avatar_cord.SOURCE, avatar_cord.JACKET_SOURCE, avatar_battery.SOURCE
AVATAR_CHARGER_SOURCE = avatar_battery.CHARGER_SOURCE
#: The displays and the lamps on the rack's faces, as the diagnostic bench has its own: a digit is seven fitted strokes, each
#: shown or hidden by its pose, and a lamp is one. Every number is shown whole and is -1 while its unit has no supply, which
#: is a blank display. The numbers are read five times a second, as a meter's are, so a reading can be read; lamps follow at once.
#: `poses` has a row for each stroke, then one for each lamp, then one for each knob's pointer.
GAUGES, DIGITS, LAMPS, UNITS_LIT, KNOBS = 13, 3, 16, 9, 12
STROKES = GAUGES * DIGITS * 7
VALUES = GAUGES + 14               # the station's two lamps show what the Supervisor's two do
DISPLAY_VOLTS, DISPLAY_EVERY_S = 60.0, 0.2
_terms = lambda name, n, slots=None: " + ".join(f"{name}{k} * {slots or name + '_slots'}[{k}:{k + 1}, :]" for k in range(n))  # noqa: E731
DISPLAYS_SOURCE = f"""
def holodeck_displays_row({", ".join(f"n{k}" for k in range(VALUES))}, {", ".join(f"v{k}" for k in range(UNITS_LIT))},
                          {", ".join(f"k{k}" for k in range(KNOBS))}, knob_slots, knob_from, knob_rad, knob_cos, knob_sin, knob_still, knobs_at, glass_at, elapsed, since, held, n_slots, v_slots, gauges, gauge_unit, of_digit, tens, codes, glyphs, lamps, lamp_unit, strokes_at, lamps_at, stands, last):
    numbers = ({_terms("n", VALUES)}).swapaxes(0, 1)
    fed = ((({_terms("v", UNITS_LIT)}).swapaxes(0, 1) - {DISPLAY_VOLTS!r}) * 1e9).clamp(min=0.0, max=1.0)
    lit = gauge_unit @ fed
    waited = since + elapsed.clamp(min=0.0, max=1.0)
    due = ((waited - {DISPLAY_EVERY_S!r}) * 1e9).clamp(min=0.0, max=1.0)
    since_next = waited * (1.0 - due)
    held_next = held * (1.0 - due) + (gauges @ numbers) * due
    whole = (held_next.abs().clamp(min=0.0, max={float(10 ** DIGITS - 1)!r}) + 0.5).floor()
    shown = whole * lit - (1.0 - lit)
    places = ((of_digit @ whole) / tens + 1e-9).floor()
    digit = places - (places / 10.0 + 1e-9).floor() * 10.0
    strokes = ((1.0 - (digit - codes).abs()).clamp(min=0.0, max=1.0) @ glyphs) * (of_digit @ lit)
    on = ((lamps @ numbers - 0.5) * 1e9).clamp(min=0.0, max=1.0) * (lamp_unit @ fed)
    # a knob's pointer stands an eighth of a turn on for every step its number is from where it began, as its photograph has it
    turned = (({_terms("k", KNOBS, "knob_slots")}).swapaxes(0, 1) - knob_from) * knob_rad
    pointers = turned.cos() * knob_cos + turned.sin() * knob_sin + knob_still
    poses = glass_at @ ((strokes_at @ strokes.reshape({STROKES}, 1) + lamps_at @ on) * stands + last) + knobs_at @ pointers
    return poses, since_next, held_next, {", ".join(f"shown[{k}:{k + 1}, :]" for k in range(GAUGES))}, {", ".join(f"on[{k}:{k + 1}, :]" for k in range(LAMPS))}
"""


def knob_constants(knobs):
    """The pointers' part of the displays' ROM. `knobs`: the middle of each, x and y, the angle its pointer starts from beside how it is
    made, and the number it starts with and how much of it an eighth of a turn is."""
    x, y, off, begins, step = np.reshape(np.asarray(knobs, float), (KNOBS, 5)).T[:, :, None]
    at, every = np.eye(16)[:, None], np.eye(STROKES + LAMPS + KNOBS)
    return {"knob_slots": np.eye(KNOBS), "knob_from": begins - off * step / (np.pi / 4), "knob_rad": np.pi / 4 / step,
            "knob_cos": at[0] + at[5] - x * at[12] - y * at[13], "knob_sin": at[4] - at[1] - y * at[12] + x * at[13],
            "knob_still": at[10] + at[15] + x * at[12] + y * at[13], "glass_at": every[:, :STROKES + LAMPS], "knobs_at": every[:, STROKES + LAMPS:]}


def displays_constants(gauges, lamps, knobs):
    """`gauges` and `lamps`: which number each one shows, and which unit's supply lights it. `knobs`: see `knob_constants`."""
    import segment_display

    one = lambda rows, n: np.eye(n)[list(rows)]  # noqa: E731
    glyphs = np.array([[letter in segment_display.GLYPHS[str(d)] for letter in "abcdefg"] for d in range(10)], float)
    at = np.eye(STROKES + LAMPS)
    return {**knob_constants(knobs), "n_slots": np.eye(VALUES), "v_slots": np.eye(UNITS_LIT), "gauges": one([g[0] for g in gauges], VALUES),
            "gauge_unit": one([g[1] for g in gauges], UNITS_LIT), "of_digit": one([g for g in range(GAUGES) for _ in range(DIGITS)], GAUGES),
            "tens": np.array([[10.0 ** p] for _ in range(GAUGES) for p in range(DIGITS - 1, -1, -1)]), "codes": np.arange(10.0)[None],
            "glyphs": glyphs, "lamps": one([m[0] for m in lamps], VALUES), "lamp_unit": one([m[1] for m in lamps], UNITS_LIT),
            "strokes_at": at[:, :STROKES], "lamps_at": at[:, STROKES:],
            "stands": np.array([[float(k in (0, 5, 10)) for k in range(16)]]), "last": np.eye(16)[15:]}


#: where a law's text is, "module:NAME", when it is not here under its own name (a level that brings laws of its own adds both)
LAWS_FROM = {}
LAWS = {   # name: (source, {input: shape}, {output: shape})
    "holodeck_displays": (DISPLAYS_SOURCE, {
        **{f"n{k}": ONE for k in range(VALUES)}, **{f"v{k}": ONE for k in range(UNITS_LIT)}, **{f"k{k}": ONE for k in range(KNOBS)},
        "knob_slots": (KNOBS, KNOBS), "knob_from": (KNOBS, 1), "knob_rad": (KNOBS, 1), **{n: (KNOBS, 16) for n in ("knob_cos", "knob_sin", "knob_still")},
        "knobs_at": (STROKES + LAMPS + KNOBS, KNOBS), "glass_at": (STROKES + LAMPS + KNOBS, STROKES + LAMPS), "elapsed": ONE, "since": ONE, "held": (GAUGES, 1),
        "n_slots": (VALUES, VALUES),
        "v_slots": (UNITS_LIT, UNITS_LIT), "gauges": (GAUGES, VALUES), "gauge_unit": (GAUGES, UNITS_LIT), "of_digit": (GAUGES * DIGITS, GAUGES),
        "tens": (GAUGES * DIGITS, 1), "codes": (1, 10), "glyphs": (10, 7), "lamps": (LAMPS, VALUES), "lamp_unit": (LAMPS, UNITS_LIT),
        "strokes_at": (STROKES + LAMPS, STROKES), "lamps_at": (STROKES + LAMPS, LAMPS), "stands": (1, 16), "last": (1, 16)},
        {"glass_poses": (STROKES + LAMPS + KNOBS, 16), "since_next": ONE, "held_next": (GAUGES, 1), **{f"shown{k}": ONE for k in range(GAUGES)}, **{f"lamp{k}": ONE for k in range(LAMPS)}}),
    "holodeck_filter": (FILTER_SOURCE, {
        "near": (FACES * TILES ** 2 + 1, 9), "place": (1, 3), "points_x": (FACES * TILES ** 2, CELLS),
        "points_z": (FACES * TILES ** 2, CELLS), "spread": AREA, "spread_t": AREA,
        "ground_at": (AREA_ROWS, GROUNDS), "solid_at": (AREA_ROWS, GROUNDS), "block_at": (AREA_ROWS, 1), "pair": (2, GROUNDS)},
        {"area": (AREA_ROWS, GROUNDS)}),
    "holodeck_belt": (BELT_SOURCE, {
        "occupant": (1, 10), "support": (1, 14), "origin": (1, 3), "place": (1, 3), "belt": (1, 2), "elapsed": ONE, "running": ONE,
        "risen": ONE, "branch_v": (N, 1), "bay": (1, N), "top_speed": ONE, "centring": ONE, "briskness": ONE, "served": (1, 8), "shown": ONE, "seat": (1, 6),
        "eye_slots": (5, 5), "world_slots": (5, 5)},
        {"place_next": (1, 3), "belt_next": (1, 2), "eye": (1, 5), "world": (1, 5), "belt_speed": ONE, "shown_next": ONE}),
    "holodeck_floor": (FLOOR_SOURCE, {
        "area": (AREA_ROWS, GROUNDS), "place": (1, 3), "eye": (1, 5),
        "controls": (CONTROLS, CONTROLS), "start": (1, 2), "elapsed": ONE, "risen": ONE, "retract": ONE, "lift_speed": ONE,
        "belt": (1, 2), "branch_v": (N, 1), "bay": (1, N), "rows": (CONTROLS, 1), "block_rows": (1, GROUNDS), "mean": (CONTROLS, CONTROLS), "mean_t": (CONTROLS, CONTROLS),
        "bend": (CONTROLS, CONTROLS), "bend_t": (CONTROLS, CONTROLS), "value": (CORNERS, CONTROLS), "value_t": (CONTROLS, CORNERS),
        "slope": (CORNERS, CONTROLS), "slope_t": (CONTROLS, CORNERS), "corners": (CORNERS, 1), "pair": (2, 2)},
        {"controls_next": (CONTROLS, CONTROLS), "height": (CORNERS, CORNERS), "slope_x": (CORNERS, CORNERS),
         "slope_z": (CORNERS, CORNERS), "solid_at": (CORNERS, CORNERS), "lines_x": (CORNERS, 1), "lines_z": (CORNERS, 1), "start_next": (1, 2), "behind_mm": ONE, "floor_a": ONE}),
    "holodeck_contact": (CONTACT_SOURCE, {
        "controls": (CONTROLS, CONTROLS), "start": (1, 2), "place": (1, 3), "belt": (1, 2), "occupant": (1, 10), "origin": (1, 3),
        "machine": ONE, "seeds": (SEEDS ** 2, 2), "ways": (W, 3), "along": (4, W), "first": (1, NEARS), "rows": (NEARS, 1),
        "held_rows": (1, CONTROLS), "starts": (1, NEAR), **{f"e{k}": (NEAR, NEARS) for k in range(4)}, "slots": (14, 14)},
        {"support": (1, 14)}),
    "holodeck_door": (DOOR_SOURCE, {
        "openness": ONE, "around": (3, 1), "first": (1, 3), "stands": (1, 2), "upper0": (1, 2), "lower0": (1, 2), "cylinder0": (1, 2),
        **{n: (5, 1) for n in ("parts0", "parts1", "parts2", "parts3", "lug", "was_x", "was_y", "at_x", "at_y", "ones")}, **{n: (1, 16) for n in ("cosine", "sine", "along", "up", "one")}},
        {"poses": (5, 16), "load_pa": ONE, "swept_m3": ONE}),
    "holodeck_sequence": (SEQUENCE_SOURCE, {
        "interior_press": ONE, "door_press": ONE, "dock": ONE, "flash": ONE, "dock_heard": ONE, "flash_heard": ONE, "station_door": ONE, "openness": ONE, "interior": ONE, "wanted": ONE, "clock": ONE, "elapsed": ONE,
        "starts": (1, S), "spans": (1, S), "shows": (S, len(PICTURES)), "claim": (1, 11), "contact_slot": (1, 11), "picture_slot": (1, 11)},
        {"interior_next": ONE, "wanted_next": ONE, "clock_next": ONE, "levels": (1, len(PICTURES)), "risen": ONE, "running": ONE,
         "claims": (1, 11), "door_order": ONE, "awake": ONE, "dock_heard_next": ONE, "flash_heard_next": ONE}),
    "holodeck_drive": (DRIVE_SOURCE, {
        **{f"{n}_{what}": ONE for what in ("press", "switch") for n in ("screen", "lamp", "glass")}, "levels": (1, len(PICTURES)), "awake": ONE,
        "hold": ONE, "glow": (N, 5), "openness": ONE, "dim": ONE, "within": (len(PICTURES), 1), "front": (N, len(PICTURES)), "back": (N, len(PICTURES)), "of_front": (len(PICTURES), N),
        "of_back": (len(PICTURES), N), "slots": (4, 4)},
        {"screen_next": ONE, "lamp_next": ONE, "glass_next": ONE, "drive": (N, 4), "skins": (len(PICTURES), 4)}),
    "holodeck_breakers": (BREAKERS_SOURCE, {
        **{f"{b}_press": ONE for b in BREAKERS}, "line_v": ONE, "load_a": (N, 1), "floor_a": ONE, "charger_a": ONE, "bay": (N, 1), "closed": (N + 1, 1), "tripped": (N + 1, 1), "heat": (N + 1, 1),
        "elapsed": ONE, "which": (N + 1, N + 1), "rated": (N + 1, 1), "branches": (N, N + 1), "legs": (2, N), "first_leg": (2, 1)},
        {"closed_next": (N + 1, 1), "tripped_next": (N + 1, 1), "heat_next": (N + 1, 1), "branch_v": (N, 1), "room_a": ONE, "leg_volts": ONE,
         **{f"{b}_on": ONE for b in BREAKERS}}),
    "holodeck_double": holodeck_double.LAW, "holodeck_lead": holodeck_double.LEAD_LAW, "dungeon_piece": dungeon.LAW, "dungeon_foes": dungeon_foes.FOES_LAW, "dungeon_sprite": dungeon_foes.SPRITE_LAW,
    **avatar_cord.LAWS, **avatar_battery.LAWS, **portal_door.LAWS,
    **display_panel_law.batch(N),
}


def row_request(name, directory, *, turing_root=None):
    source, inputs, outputs = LAWS[name]
    return write_row_request(f"{name}_row", source, tuple(inputs), tuple(outputs), 1, directory, turing_root=turing_root,
                             shapes={**inputs, **outputs})


def reference(name, **values):
    """The law run as it is written, on AbstractTensor's eager backend."""
    from src.common.tensors.abstraction import AbstractTensor

    source, inputs, outputs = LAWS[name]
    scope = {}
    exec(source, scope)
    given = [AbstractTensor.get_tensor(np.asarray(values[n], np.float64).reshape(shape)) for n, shape in inputs.items()]
    found = scope[f"{name}_row"](*given)
    return {n: np.asarray(getattr(o, "data", o), np.float64).reshape(shape)
            for (n, shape), o in zip(outputs.items(), found if isinstance(found, tuple) else (found,), strict=True)}
