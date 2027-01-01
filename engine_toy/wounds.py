"""What a bullet does on its way through a body, and what becomes of the animal. There are no hit points.

The programs here know a body as numbers only (`creature.anatomy` lays one out): its flesh as points that know how far under the skin they
are, and its bones, organs and vessels as shapes, each carried by one of the bodies the animal is posed in. A bullet loses speed to what it
passes and leaves a hole there (`strike`); the animal is a row of quantities somebody could measure (`hurt`, `live`): blood, pressure, breath,
the heart, the nerves, and what is left of each limb.

Where the numbers are from. Looked up: resistance of 10% gelatin, 340 kg/m3 and 560 kPa (a published fit for bullets in gelatin), which
stands for flesh; skin gives way at 1.25 A/m + 22 m/s (Sperrazza and Kokinakis, A/m in cm2/g); the heart is .55% of a mammal and its blood 7%;
the heart pumps 187 M^.81 mL/min (Stahl 1967); with the brain's blood stopped a person is out after 5 to 10 s, 6.4 to 6.9 on average
(Rossen, Kabat and Anderson 1943); a loss of 15% of the blood changes little, from 30 to 40% the pressure falls and the mind clouds, and over
40% is fatal untreated (the ATLS classes). NOT looked up, and marked `assumed`: the other organs' sizes and places, bone's strength, how much
softer fat, lung and brain are than gelatin, how freely each tissue bleeds, and the pressures.
"""
import math

import numpy as np

# ------------------------------------------------------------------------------------------------ tissues
GELATIN = 340.0, 560e3                                  # half the density times the drag, kg/m3; the strength, Pa


def _skin_strength(thickness=0.0015, mass=0.008, diameter=0.00902):
    """What skin must resist with so that a service pistol's bullet is stopped by it under Sperrazza and Kokinakis's speed."""
    area = math.pi * diameter ** 2 / 4
    v = 1.25 * (area * 1e4) / (mass * 1e3) + 22.0
    return 0.5 * mass * v * v / (area * thickness)


#: resistance as above, and how freely a hole in it bleeds: 1 is an open vessel (the bleeding of every tissue but a vessel is assumed)
TISSUE = {
    "air": (0.0, 0.0, 0.0), "skin": (GELATIN[0], _skin_strength(), 0.001),
    "fat": (300.0, 300e3, 0.001), "muscle": (*GELATIN, 0.004), "gut": (320.0, 300e3, 0.006),              # fat and gut assumed
    "lung": (85.0, 100e3, 0.05),                        # a quarter as dense: assumed
    "liver": (*GELATIN, 0.10), "kidney": (*GELATIN, 0.25), "heart": (*GELATIN, 1.0),
    "brain": (GELATIN[0], 200e3, 0.10), "cord": (GELATIN[0], 200e3, 0.01), "vessel": (GELATIN[0], 1.0e6, 1.0),
    "bone": (580.0, 130e6, 0.003),                      # cortical bone's crushing strength: assumed
}
KINDS = tuple(TISSUE)
TABLE = np.array([TISSUE[k] for k in KINDS])
AIR, SKIN, FAT, MUSCLE, BONE = (KINDS.index(k) for k in ("air", "skin", "fat", "muscle", "bone"))
#: the part of a body each organ is of its mass. Heart: looked up. The rest: assumed, a person's round numbers
SHARE = {"heart": 0.0055, "lung": 0.016, "liver": 0.025, "kidney": 0.0042, "brain": 0.020}
DENSITY = {"heart": 1060.0, "lung": 250.0, "liver": 1060.0, "kidney": 1050.0, "brain": 1040.0}
BLOOD_SHARE, PRESSURE, BLOOD_KG_M3 = 0.07, 13300.0, 1060.0    # of the mass; Pa (100 mmHg), assumed the same for all mammals
#: what a shape is to the animal
PARTS = ("other", "heart", "left lung", "right lung", "brain", "neck cord", "cord", "spine", "neck spine", "arm bone.L", "arm bone.R", "leg bone.L", "leg bone.R")
HEART, LEFT_LUNG, RIGHT_LUNG, BRAIN, NECK_CORD, CORD, SPINE, NECK_SPINE, LIMB = range(1, 10)

# a row of `flesh`: place at rest, how deep, which body, how deep the fat goes there; of `shapes`: kind, part, body, whether round, radius, a, b, axes
FLESH, SHAPE = 6, 20
STEP = 0.0025                                           # m: how finely a bullet's way is looked at

# ------------------------------------------------------------------------------------------------ the bullet


def _rest(points, bodies, joints, poses):
    """Places in the world as they are in the body at rest. A pose's rows are its axes, as long as the body is enlarged, and its place."""
    m = poses[bodies]
    return np.einsum("nij,nj->ni", m[:, :3, :3], points - m[:, 3, :3]) / (m[:, 0, :3] ** 2).sum(1)[:, None] + joints[bodies]


def along(line, flesh, shapes, joints, poses, spacing):
    """(shape or -1, kind, body) at every one of a line's places. Each is carried back to rest by the nearest flesh and looked up there."""
    bodies = flesh[:, 4].astype(int)
    size = np.sqrt((poses[bodies, 0, :3] ** 2).sum(1))
    posed = np.einsum("ni,nij->nj", flesh[:, :3] - joints[bodies], poses[bodies, :3, :3]) + poses[bodies, 3, :3]
    apart = np.sqrt(np.maximum((line ** 2).sum(1)[:, None] - 2.0 * line @ posed.T + (posed ** 2).sum(1), 0.0))
    near = apart.argmin(1)
    # every point knows how far it is under the skin, so a ball of that size about it is body
    outside = (apart - size * flesh[:, 3]).min(1) > 0.35 * spacing * size[near]
    own = bodies[near]
    rest = _rest(line, own, joints, poses)
    a, d, radius = shapes[:, 5:8], shapes[:, 8:11] - shapes[:, 5:8], shapes[:, 4]
    from_a = rest[:, None] - a[None]
    share = np.clip((from_a * d).sum(2) / np.maximum((d * d).sum(1), 1e-12), 0.0, 1.0)
    capsule = np.sqrt(((from_a - share[..., None] * d) ** 2).sum(2)) / np.maximum(radius, 1e-9)
    ball = np.sqrt((np.einsum("kij,nkj->nki", shapes[:, 11:20].reshape(-1, 3, 3), from_a) ** 2).sum(2))
    held = np.where(shapes[:, 3] > 0, ball, capsule) <= 1.0
    which = np.where(held.any(1), held.argmax(1), -1)
    soft = np.where(flesh[near, 3] < flesh[near, 5], FAT, MUSCLE)
    kind = np.where(which >= 0, shapes[which, 0].astype(int), soft)
    return np.where(outside, -1, which), np.where(outside, AIR, kind), own


def strike(muzzle, way, bullet, flesh, shapes, joints, poses, spacing, reach=30.0):
    """One bullet at a posed body. `bullet` is its speed there (m/s), mass, diameter, length, hardness (Pa) and yaw. Poncelet's resistance,
    integrated exactly over every step. Returns (passed, line, speeds): a row of `passed` is shape or -1, kind, body, metres, joules, hole (m2)."""
    v, mass, diameter, length, hardness, yaw = (float(n) for n in bullet)
    bodies = flesh[:, 4].astype(int)
    posed = np.einsum("ni,nij->nj", flesh[:, :3] - joints[bodies], poses[bodies, :3, :3]) + poses[bodies, 3, :3]
    ahead = (posed - muzzle) @ way
    off = np.sqrt(np.maximum(((posed - muzzle) ** 2).sum(1) - ahead ** 2, 0.0))
    size = np.sqrt((poses[bodies, 0, :3] ** 2).sum(1))
    near = (off < size * (flesh[:, 3] + 1.5 * spacing)) & (ahead > 0.0) & (ahead < reach)
    nothing = np.zeros((0, 6)), np.zeros((0, 3)), np.zeros(0)
    if not near.any():
        return nothing
    far = np.arange(max(ahead[near].min() - 0.10, 0.0), ahead[near].max() + 0.10, STEP)
    line = muzzle + far[:, None] * way
    which, kind, own = along(line, flesh, shapes, joints, poses, spacing)
    if not (kind > 0).any():
        return nothing
    face, wide, soft = math.pi * diameter ** 2 / 4, 1.0, hardness < 0.5e9
    passed, speeds, k = [], np.zeros(len(far)), 0
    for k in range(len(far)):
        speeds[k] = v
        if kind[k] == AIR:
            continue
        shown = face * wide ** 2 * min(abs(math.cos(yaw)) + max(1.0, length / diameter) * abs(math.sin(yaw)), 4.0)
        a, b, _ = TABLE[kind[k]]
        before = left = v * v
        if k == 0 or kind[k - 1] == AIR:                # the skin it goes in by, and its like where it comes out
            left -= 2 * TABLE[SKIN][1] * 0.0015 * shown / mass
        if left > 0.0:
            left = (left + b / a) * math.exp(-2 * a * shown * STEP / mass) - b / a
        left = max(left, 0.0)
        spent = 0.5 * mass * (before - left)
        if passed and passed[-1][0] == which[k] and passed[-1][1] == kind[k] and passed[-1][2] == own[k]:
            passed[-1][3] += STEP
            passed[-1][4] += spent
            passed[-1][5] = max(passed[-1][5], shown)
        else:
            passed.append([float(which[k]), float(kind[k]), float(own[k]), STEP, spent, shown])
            if kind[k] == BONE:                         # a bone throws it about
                yaw = min(yaw + 0.35 * min(length / diameter - 1.0, 1.5), math.pi / 2)
        if soft and wide < 1.6 and v > 250.0:           # bare lead opens up in the first flesh it meets
            wide = min(wide + 0.08, 1.6)
        v = math.sqrt(left)
        if v < 1.0:
            break
    return np.array(passed), line[:k + 1], speeds[:k + 1]


# ------------------------------------------------------------------------------------------------ the animal
MASS, BLOOD, PRESS, MIND, BREATH, PUMP, LUNG_L, LUNG_R, BREATHES, GREY, ARM_L, ARM_R, LEG_L, LEG_R, SECONDS, OUT, SHOTS, GREY_M3 = range(18)
HOLES = 24
VITALS = 18 + 3 * HOLES                                 # then a hole is: how freely it runs (m2), whether it closes, and when it was made
LASTS, SHORT, CLOTS = 6.7, 0.55 * PRESSURE, 240.0       # s without blood; Pa under which the brain goes short (assumed); s a small hole bleeds (assumed)


def fresh(kg, grey_m3):
    """An unhurt animal of that mass, with a brain that big."""
    v = np.zeros(VITALS)
    v[BLOOD:LEG_R + 1] = 1.0
    v[MASS], v[PRESS], v[GREY_M3] = kg, PRESSURE, grey_m3
    return v


def awake(v):
    return v[MIND] > 0.0 and v[GREY] > 0.5


def alive(v):
    return v[OUT] < 240.0 and v[GREY] > 0.0


def strength(v, limb):
    """What is left of a limb's push (`limb` ARM_L to LEG_R)."""
    return v[limb] * (0.7 * min(v[PRESS] / PRESSURE, 1.0) + 0.3) if awake(v) else 0.0


def hurt(v, passed, shapes):
    """Put a bullet's holes in it."""
    v = v.copy()
    heart_m3 = SHARE["heart"] * v[MASS] / DENSITY["heart"]
    for n, (which, kind, _, metres, joules, hole) in enumerate(passed):
        kind, part = int(kind), int(shapes[int(which), 1]) if which >= 0 else 0
        vessel = KINDS[kind] in ("vessel", "heart")
        holes = v[18:].reshape(HOLES, 3)
        # what it went right through has a hole on either side; of a vessel narrower than the bullet only so much is open
        new = hole * TABLE[kind, 2] * (0.55 if KINDS[kind] == "vessel" else 1.0) * (2.0 if vessel and n + 1 < len(passed) else 1.0)
        slot = int(holes[:, 0].argmin())                # the least of them is forgotten when there are too many
        if new > holes[slot, 0]:
            holes[slot] = new, 0.0 if vessel else 1.0, v[SECONDS]
        torn = hole * metres + joules / 2.0e6           # m3 crushed, and torn by the stretch about it: assumed, 2 J to the cm3
        if part == HEART:
            v[PUMP] = max(0.0, v[PUMP] - 6.0 * torn / heart_m3)
        elif part in (LEFT_LUNG, RIGHT_LUNG):           # a lung with a hole in it falls in
            v[LUNG_L + part - LEFT_LUNG] = max(0.0, v[LUNG_L + part - LEFT_LUNG] - 0.55)
        elif part == BRAIN:
            v[GREY] = max(0.0, v[GREY] - 8.0 * torn / v[GREY_M3] - 0.55)
        elif part == NECK_CORD or part == NECK_SPINE and joules > 60.0:             # its splinters reach the cord
            v[ARM_L:LEG_R + 1], v[BREATHES] = 0.0, 0.0
        elif part == CORD or part == SPINE and joules > 60.0:
            v[LEG_L:LEG_R + 1] = 0.0
        elif part >= LIMB and joules > 3.0:             # a broken limb bears nothing
            v[ARM_L + part - LIMB] = min(v[ARM_L + part - LIMB], 0.1)
    return v


def live(v, dt):
    """The next moment. Blood runs out of the holes as its pressure drives it, the heart pumps what is left, and the brain lasts as long as it is fed."""
    v = v.copy()
    pumps = 187.0 * v[MASS] ** 0.81 * 1e-6 / 60.0       # m3/s at rest
    volume = BLOOD_SHARE * v[MASS] / BLOOD_KG_M3
    # half of it gone and nothing comes back to the heart; the vessels draw tight as the first third goes
    fills = min(max((v[BLOOD] - 0.45) / 0.40, 0.0), 1.0)
    tight = 1.0 + 0.6 * min((1.0 - v[BLOOD]) / 0.30, 1.0)
    beats = v[PUMP] if v[GREY] > 0.0 and v[OUT] < 90.0 else 0.0
    v[PRESS] += (PRESSURE * min(beats * fills * tight, 1.15) - v[PRESS]) * min(dt / 1.2, 1.0)
    holes = v[18:].reshape(HOLES, 3)
    open_ = holes[:, 0] * np.where(holes[:, 1] > 0, np.exp(-(v[SECONDS] - holes[:, 2]) / CLOTS), 1.0)
    runs = 0.6 * float(open_.sum()) * math.sqrt(max(2 * v[PRESS] / BLOOD_KG_M3, 0.0))
    runs = min(runs, 1.5 * pumps * max(beats * fills, 0.15))                        # no more leaves than is pumped and drains
    v[BLOOD] = max(v[BLOOD] - runs * dt / volume, 0.0)
    works = 0.5 * (v[LUNG_L] + v[LUNG_R]) * v[BREATHES] * (1.0 if v[OUT] < 30.0 else 0.0)
    v[BREATH] += (min(works / 0.4, 1.0) - v[BREATH]) * min(dt / 60.0, 1.0)
    fed = min(v[PRESS] / SHORT, 1.0) * v[BREATH] * (0.25 + 0.75 * min(v[BLOOD] / 0.6, 1.0))
    v[MIND] = min(max(v[MIND] + (fed - 0.55) / 0.55 * dt / LASTS, 0.0), 1.0)
    v[OUT] = 0.0 if awake(v) else v[OUT] + dt
    v[SECONDS] += dt
    return v


# ------------------------------------------------------------------------------------------------ the chip
SPOTS, MARKS = 24, 8                                    # of blood on the ground, and of bullets in stone, before the first is used again
GUTTER = 4.0e-5                                         # m3 of blood that make a spot
NUMBER, SPOT, MARK, OWED, SPILT = range(5)              # of `record`: which animal this is, the next of each, the blood not yet on the ground, and how often
AIR_DRAG = 0.5 * 1.204 * 0.30                           # kg/m3: half the air's density times a pistol bullet's drag (assumed .30)


def stopped(at, way, walls, poses, round_=None):
    """(metres to the first stone that way, its face). A row of `walls` is the piece it goes with, or -1 for what never moves, and its box.
    `round_`: the middle and the radius of a round room among those."""
    piece = walls[:, 0].astype(int)
    still = piece < 0
    m = np.where(still[:, None, None], np.eye(4), poses[piece])
    o, d = np.einsum("nij,nj->ni", m[:, :3, :3], at - m[:, 3, :3]), m[:, :3, :3] @ way
    d = np.where(np.abs(d) < 1e-9, 1e-9, d)
    a, b = (walls[:, 1:4] - o) / d, (walls[:, 4:7] - o) / d
    near, far = np.minimum(a, b), np.maximum(a, b)
    into, out = near.max(1), far.min(1)
    into = np.where((into <= out) & (into > 1e-4), into, np.inf)
    k = int(into.argmin())
    if not np.isfinite(into[k]):
        return np.inf, np.array([0.0, 1.0, 0.0])
    side = int(near[k].argmax())
    far, face = float(into[k]), -math.copysign(1.0, d[k, side]) * m[k, side, :3]
    if round_ is not None and still[k]:                 # a round wall is solid as steps, and it is hit where it is round
        x, z, radius = round_
        p, q = np.array([at[0] - x, at[2] - z]), np.array([way[0], way[2]])
        a, b, c = float(q @ q), float(p @ q), float(p @ p) - radius * radius
        if a > 1e-9 and c < 0.0:
            t = (-b + math.sqrt(b * b - a * c)) / a
            if abs(t - far) < 0.45 and abs(face[1]) < 0.5:
                out = p + t * q
                return t, np.array([-out[0], 0.0, -out[1]]) / radius
    return far, face


def _flat(at, up, turn, size):
    """Something flat lying on a face, so turned and so large."""
    a = np.cross(up, (0.0, 0.0, 1.0) if abs(up[2]) < 0.9 else (1.0, 0.0, 0.0))
    a /= np.linalg.norm(a)
    b = np.cross(a, up)
    out = np.eye(4)
    out[0, :3], out[2, :3] = size * (math.cos(turn) * a + math.sin(turn) * b), size * (math.cos(turn) * b - math.sin(turn) * a)
    out[1, :3], out[3, :3] = size * up, at + 0.004 * up
    return out.ravel()


def take(stones, quarry, launch, launch_came, elapsed, flesh, shapes, joints, walls, rim, beast, vitals, spots, record):
    """The chip. `stones` is where every piece stands, `quarry` which animal is there (0: none), the first of its bodies among them and how
    large it is, then where it stands, `launch` what has left a muzzle (ActorShotLaunch). `rim`: see `stopped`. `beast`: its kilograms, its brain and how finely its flesh is known. It
    keeps the animal's quantities, the blood on the ground and the marks in the stone, and tells `life`: which animal, what is left of its
    four limbs, whether it is awake, whether it lives, and how many have hit it."""
    poses = np.frombuffer(stones).reshape(-1, 4, 4)
    number, first, size = np.frombuffer(quarry)[:3]
    v, spots, record = np.frombuffer(vitals).copy(), np.frombuffer(spots).reshape(-1, 16).copy(), np.frombuffer(record).copy()
    kg, grey, spacing = np.frombuffer(beast)
    if number and number != record[NUMBER]:
        v, record[NUMBER], record[OWED] = fresh(kg * size ** 3, grey * size ** 3), number, 0.0
    boxes = np.frombuffer(walls).reshape(-1, 7)
    here = number and number == record[NUMBER]

    def spill(at, size_):
        record[SPILT] += 1
        down, up = stopped(at, np.array([0.0, -1.0, 0.0]), boxes, poses)
        if down < 3.0:
            k = int(record[SPOT])
            spots[k] = _flat(at - (0.0, down, 0.0), up, 2.4 * record[SPILT], size_)
            record[SPOT] = (k + 1) % SPOTS

    if launch_came:
        shot = np.frombuffer(launch)
        if not np.frombuffer(launch, np.uint32, 1)[0]:  # the trigger board let it go
            muzzle, way = shot[10:13], shot[13:16]
            fast = float(np.linalg.norm(way))
            way, (mass, diameter, length, hardness, yaw) = way / fast, shot[16:21]
            wall, face = stopped(muzzle, way, boxes, poses, np.frombuffer(rim))
            left = fast
            if here:
                body = poses[int(first):int(first) + len(joints) // 24]
                bones, insides, held = np.frombuffer(flesh).reshape(-1, FLESH), np.frombuffer(shapes).reshape(-1, SHAPE), np.frombuffer(joints).reshape(-1, 3)
                far = max(float(np.linalg.norm(body[0, 3, :3] - muzzle)), 0.0)
                bullet = fast * math.exp(-AIR_DRAG * math.pi * diameter ** 2 / 4 / mass * far), mass, diameter, length, hardness, yaw
                passed, line, speeds = strike(muzzle, way, bullet, bones, insides, held, body, spacing, wall)
                if len(passed):
                    v = hurt(v, passed, insides)
                    v[SHOTS] += 1
                    left = float(speeds[-1])
                    for at in (line[0], line[-1]):
                        spill(at, 1.3)
            if np.isfinite(wall) and left > 40.0:
                k = SPOTS + int(record[MARK])
                spots[k] = _flat(muzzle + wall * way, face, 1.7 * record[MARK], 1.0)
                record[MARK] = (record[MARK] + 1) % MARKS
    if here:
        before = v[BLOOD]
        for _ in range(4):
            v = live(v, min(elapsed, 0.2) / 4)
        record[OWED] += (before - v[BLOOD]) * BLOOD_SHARE * v[MASS] / BLOOD_KG_M3
        if record[OWED] > GUTTER:
            trunk = poses[int(first), 3, :3]
            spill(trunk + (0.12 * math.sin(2.1 * record[SPILT]), 0.1, 0.12 * math.cos(3.7 * record[SPILT])), min((record[OWED] / GUTTER) ** 0.5 * 0.7, 2.0))
            record[OWED] = 0.0
    life = np.array([record[NUMBER], *(strength(v, k) for k in range(ARM_L, LEG_R + 1)), awake(v), alive(v), v[SHOTS]], float)
    return life.tobytes(), v.tobytes(), spots.tobytes(), record.tobytes()


def start():
    """How its fields begin: nothing there, and every spot out of sight."""
    away = np.eye(4)
    away[3, 1] = -400.0
    return {"vitals": fresh(100.0, 3e-4).reshape(1, -1), "spots": np.array([away.ravel()] * (SPOTS + MARKS)), "record": np.zeros((1, 5))}
