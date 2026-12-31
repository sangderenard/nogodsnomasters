"""What a creature knows of itself and the room, as kernels of its step: its two centres, its eyes, its pain, a foot put down to
catch a fall, and, on a robot, the cord it charges by.

All of it is compiled with the rest of the motion, so the window and the page run the same thing.

Two centres. The weight's (`sense` 15, 18, 16) is physics: it is wherever the parts put it. The other, `being` 0..2, is where the
body holds itself from: the trunk's middle, which it means to keep upright and facing its way whatever the weight does. `being` 3..5
is which way that centre is standing now; it wants straight up. The lever between the two is what hips and waist work on.

Stepping. The weight on a fixed footing tips over like a stood-up pendulum: it is heading for x = place+speed/w, w = sqrt(g/height),
and from a push point p it runs away as p+(x-p) e^(w t). A foot put at x stops it there. That is the mirror rule, the foot as far beyond
the weight as the old one is behind it, with the speed counted too. It asks nothing else first: when the weight is heading past its feet
a foot goes, the one that gets there most easily without landing short of it, and never across its own hip to the other side.

A foot that carries weight stiffens its leg and kicks off first, down and out towards the tip, which throws the weight back at the others.
Then it goes up, over and down along one smooth curve, still at both ends. As it comes down its leg stiffens from the foot to the hip
(or the shoulder) and damps harder, and that fades once it stands.

There are two urges to step, and they overlap. At the first of the trouble the off foot shifts a little, low and quick; the other makes
the catch, and need not wait for the shift to finish. They are the same kernels run on two sets of numbers (`BOUND`).

Tipping. `tip` 1 is how near the precipice it is, from where the weight is, how fast it goes and what holds it up: 0 where it stands at
rest, 1 when the weight is heading for the very edge of its feet, more beyond. `tip` 0 is how urgent that feels: next to nothing at
first, then steeply up about the edge, and never more than 1. `tip` 2 and 3 say which way.

Pose indifference. `adrift` 1 is how little the creature minds its resting pose now: it rises at once when the ears feel trouble and is
given up only as they settle. While it is up the pose does not pull; weight, righting and the other laws still do. `let_go` is each
joint's share of that, for training.

The cord. `Live.cord` True hangs it from the base of the skull (`socket`) to a plug in the floor. It is a chain of points: it swings,
lies on the floor and pulls out when the creature goes further than it reaches. It weighs nothing and pulls on nothing.

    python -m creature.aware dog.glb robot-dog.glb      # the same creature with a cord on it, to open anywhere

Eyes. Each has RAYS rays, thrown at random once and then fixed in the head. A ray says one number, how bright it is where it ends: the
floor is light and dark in slow waves and fades into a bright sky. Nothing here makes sense of it; that is for a network.
"""
from __future__ import annotations

import math

import numpy as np


#: a step: how long a foot is in the air (s for a weight 1 m up), how high it goes, how far past where the weight is heading it is put,
#: how much more it minds landing far from under its own hip than being carried far, how near the precipice (`tip` 1) it is when it goes,
#: and how far from its hip it may land (lengths of the weight's height). All but the last are `Stepping.k`, for training to set
AIR, LIFT, BEYOND, OWN, EDGE, REACH = .30, .12, .12, 2., .25, .62
#: a landing: how many times stiffer the leg braces, how many times more it damps, and how long that fades (s for a weight 1 m up)
FIRM, SOAK, HOLDS = 1., 2., .35
#: which foot goes: how much landing short of where the weight is heading counts against it, and how much being far from there does
MISS, NEAR = 6., 0.
#: a foot that carries weight launches the body before it lifts: the share of the push the launch works out to (`plan`), and how long it has
#: for it (s for a weight 1 m up). The launch is a parabola: up fast enough to be back at this height when the foot lands, along fast enough
#: to come to rest over where it lands, less what the other feet still carry; and the push is all that stands against that, gravity and the
#: speed it is already falling at included, over the time that is left
KICK, KICKS = 1., .12
#: the two urges to step, one of each a foot. The catch goes all the way. The shift is the other foot's: sooner, lower, quicker and only
#: part of the way, to ease the weight over; the catch may start once the shift is `waits` of the way through
KNOBS = "air", "lift", "beyond", "own", "edge", "firm", "soak", "holds", "miss", "near", "kick", "kicks", "part", "waits", "rests", "laden"
CATCH = AIR, LIFT, BEYOND, OWN, EDGE, FIRM, SOAK, HOLDS, MISS, NEAR, KICK, KICKS, 1., .95, .04, 1.
# `laden`: how much a foot is wanted for the weight on it. The catch hops the loaded foot out and widens the stance; the shift takes the other
SHIFT = .16, .03, 0., OWN, .12, FIRM, SOAK, .2, 0., 0., 0., 0., .6, 0., .3, -1.
#: the last of the three: once the catch is down, every foot on the ground pushes straight up together, and in the air the legs go to the wide
#: stance. How near the precipice it has been (remembered, `holds`, s for a weight 1 m up) for that to go, how much of the push the launch works
#: out to, how long the push has and how long the body is then in the air (s for a weight 1 m up), how firmly the legs go to the stance,
#: and how `steep` the urgency is: both hops push exp(steep*(how near the precipice - edge)) times as hard
LEAP = dict(edge=.25, strength=1., push=.12, air=.22, holds=.6, poses=30., steep=.45)
LEAPS = dict(edge=5, strength=6, push=7, air=8, holds=10, poses=12, steep=14)
#: how steeply the feeling of tipping (`tip` 0) rises about the precipice
STEEP = 4.
#: the resting pose let go: how much, how fast at trouble, and how slowly it is taken up again once the ears are quiet
LETS, GOES, RETURNS = .6, .05, .8
AROUND = np.stack([np.cos(np.arange(24)*math.pi/12), np.sin(np.arange(24)*math.pi/12)])
RAYS, FEET, CORD = 6, 7, 16             # rays an eye, feet (and row 0 for none), points along a cord
KINDS = "impact", "overextended", "overexerted", "jerked"
#: the two running means that `jerked` compares (s for a weight 1 m up)
QUICK, SLOW = .03, .4

SEE = '''
def see(mass, trunk, coms, stance, frame, pivot, sense, height, eye_at, eye_way, eye_from, eye_to, seen, being):
    tall = sense[47]
    inner = 0.0
    cx = 0.0
    cy = 0.0
    cz = 0.0
    for part in range(__M__):
        core = mass[part] * trunk[part]
        inner = inner + core
        cx = cx + core * coms[part * 3]
        cy = cy + core * coms[part * 3 + 1]
        cz = cz + core * coms[part * 3 + 2]
    being[0] = cx / inner
    being[1] = cy / inner
    being[2] = cz / inner
    chest = stance[6]
    for row in range(3):
        being[3 + row] = frame[chest * 9 + row * 3] * stance[11] + frame[chest * 9 + row * 3 + 1] * stance[12] + frame[chest * 9 + row * 3 + 2] * stance[13]
    head = stance[7]
    floor = height[0]
    for eye in range(2):
        for side in range(3):
            eye_from[eye * 3 + side] = pivot[head * 3 + side] + frame[head * 9 + side * 3] * eye_at[eye * 3] + frame[head * 9 + side * 3 + 1] * eye_at[eye * 3 + 1] + frame[head * 9 + side * 3 + 2] * eye_at[eye * 3 + 2]
        for ray in range(__RAYS__):
            r = eye * __RAYS__ + ray
            dx = frame[head * 9] * eye_way[r * 3] + frame[head * 9 + 1] * eye_way[r * 3 + 1] + frame[head * 9 + 2] * eye_way[r * 3 + 2]
            dy = frame[head * 9 + 3] * eye_way[r * 3] + frame[head * 9 + 4] * eye_way[r * 3 + 1] + frame[head * 9 + 5] * eye_way[r * 3 + 2]
            dz = frame[head * 9 + 6] * eye_way[r * 3] + frame[head * 9 + 7] * eye_way[r * 3 + 1] + frame[head * 9 + 8] * eye_way[r * 3 + 2]
            above = max(eye_from[eye * 3 + 1] - floor, 0.0)
            far = above / max(-dy, 0.02)
            hits = 1.0 if dy < -0.02 else 0.0
            x = eye_from[eye * 3] + far * dx
            z = eye_from[eye * 3 + 2] + far * dz
            wx = 6.0 * x / tall
            wz = 6.0 * z / tall
            shade = 0.45 + 0.2 * (wx.sin() + wz.sin())
            seen[r] = 1.0 + hits * (shade - 1.0) / (1.0 + 0.25 * far / tall)
            long = hits * far + (1.0 - hits) * 2.0 * tall
            eye_to[r * 3] = eye_from[eye * 3] + long * dx
            eye_to[r * 3 + 1] = eye_from[eye * 3 + 1] + long * dy
            eye_to[r * 3 + 2] = eye_from[eye * 3 + 2] + long * dz
    return being, eye_from, eye_to, seen
'''

FOOTING = '''
def footing(foot_of, foot_many, foot_now, foot_load, marks, every, every_at, every_radius, frame, pivot, picked, contact_n):
    borne = 0.0
    for told in range(__P__):
        borne = borne + contact_n[told]
    for spot in range(__A__):
        up = every[spot]
        for side in range(3):
            marks[spot * 4 + side] = pivot[up * 3 + side] + frame[up * 9 + side * 3] * every_at[spot * 3] + frame[up * 9 + side * 3 + 1] * every_at[spot * 3 + 1] + frame[up * 9 + side * 3 + 2] * every_at[spot * 3 + 2]
        marks[spot * 4 + 1] = marks[spot * 4 + 1] - every_radius[spot]
        marks[spot * 4 + 3] = 0.0
    for slot in range(__P__):
        this = picked[slot]
        marks[this * 4 + 3] = 1.0 if contact_n[slot] > 0.02 * borne else marks[this * 4 + 3]
    for blank in range(__FEET__ * 4):
        foot_now[blank] = 0.0
    for none in range(__FEET__):
        foot_load[none] = 0.0
    for told2 in range(__P__):
        that = picked[told2]
        whose = foot_of[that]
        foot_load[whose] = foot_load[whose] + max(contact_n[told2], 0.0)
    for toe in range(__A__):
        f = foot_of[toe]
        foot_now[f * 4] = foot_now[f * 4] + marks[toe * 4] / foot_many[f]
        foot_now[f * 4 + 1] = foot_now[f * 4 + 1] + marks[toe * 4 + 1] / foot_many[f]
        foot_now[f * 4 + 2] = foot_now[f * 4 + 2] + marks[toe * 4 + 2] / foot_many[f]
        foot_now[f * 4 + 3] = max(foot_now[f * 4 + 3], marks[toe * 4 + 3])
    foot_now[3] = 0.0
    return marks, foot_now, foot_load
'''

PAST = '''
def past(tip, around, foot_of, foot_now, marks, sense):
    tall = sense[47]
    w = (__G__ / tall) ** 0.5
    vx = sense[12]
    vz = sense[14]
    hx = sense[15] + vx / w
    hz = sense[16] + vz / w
    stood = 0.0
    for sole in range(__FEET__ - 1):
        stood = stood + foot_now[(sole + 1) * 4 + 3]
    past = -1000000.0
    calm = -1000000.0
    wayx = 0.0
    wayz = 0.0
    for way in range(24):
        reach = -1000000.0
        for hull in range(__A__):
            g = foot_of[hull]
            along = marks[hull * 4] * around[way * 2] + marks[hull * 4 + 2] * around[way * 2 + 1]
            reach = max(reach, along) if g > 0.5 and (foot_now[g * 4 + 3] > 0.5 or stood < 0.5) else reach
        over = hx * around[way * 2] + hz * around[way * 2 + 1] - reach
        wayx = around[way * 2] if over > past else wayx
        wayz = around[way * 2 + 1] if over > past else wayz
        past = max(past, over)
        calm = max(calm, sense[39] * around[way * 2] + sense[40] * around[way * 2 + 1] - reach)
    near = min(max(1.0 + past / max(-calm, 0.02 * tall), 0.0), 4.0)
    steep = near ** tip[5]
    tip[0] = steep / (1.0 + steep)
    tip[1] = near
    tip[2] = wayx
    tip[3] = wayz
    tip[4] = past
    return tip
'''

GOALS = '''
def goals(stride, other, foot_of, foot_k, foot_now, foot_load, foot_rest, foot_goal, foot_side, leg_first, marks, free_pivot, sense):
    tall = sense[47]
    beat = sense[48]
    w = (__G__ / tall) ** 0.5
    vx = sense[12]
    vz = sense[14]
    hx = sense[15] + vx / w
    hz = sense[16] + vz / w
    foot = stride[1]
    flies = 1.0 if foot > 0.5 else 0.0
    time = stride[2]
    borne = 0.000000000001
    for sole in range(__FEET__ - 1):
        borne = borne + foot_load[sole + 1]
    for pick in range(__FEET__ - 1):
        one = pick + 1
        air = foot_k[one * 16] * beat
        mine = flies if foot == one * 1.0 else 0.0
        left = max(air - mine * time, 0.0)
        near = 1000000000.0
        px = hx
        pz = hz
        for hold in range(__A__):
            h = foot_of[hold]
            lent = 1.0 if h > 0.5 and other[1] == h else 0.0
            bears = max(flies * foot_rest[h] + (1.0 - flies) * foot_now[h * 4 + 3], lent)
            mx = marks[hold * 4] + lent * (other[8] - foot_now[h * 4])
            mz = marks[hold * 4 + 2] + lent * (other[9] - foot_now[h * 4 + 2])
            ax = mx - hx
            az = mz - hz
            gap = ax * ax + az * az if bears > 0.5 and h != one * 1.0 else 1000000000.0
            px = mx if gap < near else px
            pz = mz if gap < near else pz
            near = min(near, gap)
        grown = 2.718281828459045 ** (w * left)
        ex = (hx - px) * grown
        ez = (hz - pz) * grown
        long = max((ex * ex + ez * ez) ** 0.5, 0.000000001)
        more = 1.0 + foot_k[one * 16 + 2] * tall / long
        ex = px + ex * more
        ez = pz + ez * more
        aimx = ex
        aimz = ez
        root = leg_first[one]
        jx = free_pivot[root * 3] + vx * left
        jz = free_pivot[root * 3 + 2] + vz * left
        ox = ex - jx
        oz = ez - jz
        inward = max(-foot_side[one] * (ox * sense[43] - oz * sense[42]), 0.0)
        ox = ox + foot_side[one] * inward * sense[43]
        oz = oz - foot_side[one] * inward * sense[42]
        wide = max((ox * ox + oz * oz) ** 0.5, 0.000000001)
        keep = min(1.0, __REACH__ * tall / wide)
        ex = jx + keep * ox
        ez = jz + keep * oz
        part = foot_k[one * 16 + 12]
        foot_goal[one * 2] = foot_now[one * 4] + part * (ex - foot_now[one * 4])
        foot_goal[one * 2 + 1] = foot_now[one * 4 + 2] + part * (ez - foot_now[one * 4 + 2])
        tx = ex - foot_now[one * 4]
        tz = ez - foot_now[one * 4 + 2]
        cost = foot_k[one * 16 + 3] * keep * wide + (tx * tx + tz * tz) ** 0.5
        ax = aimx - ex
        az = aimz - ez
        bx = hx - foot_now[one * 4]
        bz = hz - foot_now[one * 4 + 2]
        cost = cost + foot_k[one * 16 + 8] * (ax * ax + az * az) ** 0.5 + foot_k[one * 16 + 9] * (bx * bx + bz * bz) ** 0.5
        cost = cost - foot_k[one * 16 + 15] * tall * foot_load[one] / borne
        cost = cost if near < 100000000.0 and leg_first[one] > 0.5 else 1000000.0
        taken = 1.0 if other[1] == one * 1.0 or (stride[27] > 0.5 and other[26] == one * 1.0) else 0.0
        foot_goal[__FEET__ * 2 + one] = 1000000.0 if taken > 0.5 else cost
    return foot_goal
'''

DECIDE = '''
def decide(stride, other, leap, tip, foot_bone, foot_k, foot_now, foot_load, foot_rest, foot_goal, leg_first, frame, sense):
    beat = sense[48]
    dt = sense[17]
    past = tip[4]
    busy = 1.0 if other[1] > 0.5 else 0.0
    asked = stride[0]
    foot = stride[1] if asked > 0.0 else 0.0
    flies = 1.0 if foot > 0.5 else 0.0
    wait = stride[3] - dt
    time = stride[2]
    best = 1000000.0
    chosen = 0.0
    edge = 1000000.0
    for pick in range(__FEET__ - 1):
        one = pick + 1
        cost = foot_goal[__FEET__ * 2 + one]
        chosen = one * 1.0 if cost < best else chosen
        best = min(best, cost)
        edge = min(edge, foot_k[one * 16 + 4]) if leg_first[one] > 0.5 else edge
    mine = 1.0 if chosen != other[1] else 0.0
    feels = max(tip[1], leap[9] * (1.0 - stride[27]))
    free = 1.0 if leap[1] < 0.5 and leap[11] < 0.5 and (leap[3] < 0.5 or stride[27] > 0.5) else 0.0
    goes = 1.0 if free > 0.5 and asked > 0.0 and mine > 0.5 and flies < 0.5 and wait <= 0.0 and best < 100000.0 and past < 100000.0 and feels >= edge and (busy < 0.5 or (stride[27] < 0.5 and other[19] >= foot_k[chosen * 16 + 13])) else 0.0
    stride[26] = chosen
    foot = chosen if goes > 0.5 else foot
    borne = 0.000000000001
    for sole in range(__FEET__ - 1):
        borne = borne + foot_load[sole + 1]
    load = foot_load[foot]
    loaded = min(1.0, 2.0 * load / borne)
    time = -foot_k[foot * 16 + 11] * beat * loaded if goes > 0.5 else time
    stride[4] = stride[4] + goes
    for corner in range(3):
        stride[5 + corner] = foot_now[foot * 4 + corner] if goes > 0.5 else stride[5 + corner]
    bone = foot_bone[foot]
    for cell in range(9):
        stride[10 + cell] = frame[bone * 9 + cell] if goes > 0.5 else stride[10 + cell]
    for rest in range(__FEET__):
        others = foot_now[rest * 4 + 3] if foot != rest * 1.0 else 0.0
        foot_rest[rest] = others if goes > 0.5 else foot_rest[rest]
    stride[1] = foot
    stride[2] = time
    stride[3] = wait
    return stride, foot_rest
'''

PLAN = '''
def plan(stride, foot_k, foot_now, foot_load, foot_goal, foot_brace, leg_of, sense, q, target, setpoint, stand):
    beat = sense[48]
    dt = sense[17]
    ground = sense[41] if sense[41] < 100000.0 else 0.0
    foot = stride[1]
    wait = stride[3]
    flies = 1.0 if foot > 0.5 else 0.0
    time = stride[2] + flies * dt
    whole = foot_k[foot * 16] * beat
    t = time / whole
    aims = 1.0 if flies > 0.5 and t < 0.75 else 0.0
    stride[8] = foot_goal[foot * 2] if aims > 0.5 else stride[8]
    stride[9] = foot_goal[foot * 2 + 1] if aims > 0.5 else stride[9]
    goalx = foot_goal[foot * 2]
    goalz = foot_goal[foot * 2 + 1]
    borne = 0.000000000001
    for sole in range(__FEET__ - 1):
        borne = borne + foot_load[sole + 1]
    kept = 1.0 - foot_load[foot] / borne
    left = max(dt - time, 0.35 * foot_k[foot * 16 + 11] * beat + dt)
    reach = whole + (sense[47] / __G__) ** 0.5
    gox = (goalx - sense[15]) / reach
    goz = (goalz - sense[16]) / reach
    goy = 0.5 * __G__ * whole * (1.0 - kept)
    weight = sense[44]
    pushes = 1.0 if flies > 0.5 and t < 0.0 else 0.0
    strong = foot_k[foot * 16 + 10]
    ax_p = min(max(strong * (gox - sense[12]) / left, -0.8 * __G__), 0.8 * __G__)
    ay_p = min(max(strong * (goy - sense[13]) / left, -0.3 * __G__), 0.35 * __G__)
    az_p = min(max(strong * (goz - sense[14]) / left, -0.8 * __G__), 0.8 * __G__)
    upward = min(max(weight * (1.0 - kept + ay_p / __G__), 0.0), 1.35 * weight)
    stride[23] = -min(max(weight * ax_p / __G__, -0.8 * weight), 0.8 * weight) if pushes > 0.5 else stride[23]
    stride[24] = -upward if pushes > 0.5 else stride[24]
    stride[25] = -min(max(weight * az_p / __G__, -0.8 * weight), 0.8 * weight) if pushes > 0.5 else stride[25]
    stride[37] = ax_p
    stride[38] = ay_p
    stride[39] = az_p
    touches = 1.0 if t > 0.6 and foot_now[foot * 4 + 3] > 0.5 else 0.0
    lands = 1.0 if flies > 0.5 and (touches > 0.5 or t > 1.6) else 0.0
    for pin in range(__N__):
        leg = leg_of[pin]
        stays = 1.0 if leg > 0.5 and (leg == foot or foot_now[leg * 4 + 3] > 0.5) else 0.0
        stays = stays * lands
        target[pin] = q[pin] if stays > 0.5 else target[pin]
        setpoint[pin] = q[pin] if stays > 0.5 else setpoint[pin]
        stand[pin] = q[pin] if stays > 0.5 else stand[pin]
    for leaf in range(__FEET__):
        braces = 1.0 if flies > 0.5 and leaf * 1.0 == foot and (t > 0.75 or t < 0.0) else 0.0
        fades = max(1.0 - dt / (foot_k[leaf * 16 + 7] * beat), 0.0)
        foot_brace[leaf] = max(braces, foot_brace[leaf] * fades)
    stride[1] = 0.0 if lands > 0.5 else foot
    stride[2] = time
    stride[3] = foot_k[foot * 16 + 14] * beat if lands > 0.5 else wait
    stride[19] = t
    stride[20] = whole
    stride[21] = ground
    return stride, foot_brace, target, setpoint, stand
'''

LEG = '''
def leg(stride, foot_bone, foot_k, foot_now, leg_of, leg_j, leg_a, frame, free_axis, free_pivot, sense):
    tall = sense[47]
    beat = sense[48]
    foot = stride[1]
    flies = 1.0 if foot > 0.5 else 0.0
    share = 0.0
    t = min(max(stride[19], 0.0), 1.0)
    late = max(stride[19] - 1.0, 0.0)
    whole = max(stride[20], 0.000000001)
    still = 1.0 - t
    share = t * t * t * (10.0 - 15.0 * t + 6.0 * t * t)
    rate = 30.0 * t * t * still * still / whole
    hump = 16.0 * t * t * still * still
    climb = 32.0 * t * still * (1.0 - 2.0 * t) / whole
    rise = foot_k[foot * 16 + 1] * tall
    wayx = stride[8] - stride[5]
    wayy = stride[21] - stride[6]
    wayz = stride[9] - stride[7]
    ax = foot_now[foot * 4]
    ay = foot_now[foot * 4 + 1]
    az = foot_now[foot * 4 + 2]
    soft = 0.3 * tall
    bone = foot_bone[foot]
    t21 = stride[16] * frame[bone * 9 + 3] + stride[17] * frame[bone * 9 + 4] + stride[18] * frame[bone * 9 + 5]
    t12 = stride[13] * frame[bone * 9 + 6] + stride[14] * frame[bone * 9 + 7] + stride[15] * frame[bone * 9 + 8]
    t02 = stride[10] * frame[bone * 9 + 6] + stride[11] * frame[bone * 9 + 7] + stride[12] * frame[bone * 9 + 8]
    t20 = stride[16] * frame[bone * 9] + stride[17] * frame[bone * 9 + 1] + stride[18] * frame[bone * 9 + 2]
    t10 = stride[13] * frame[bone * 9] + stride[14] * frame[bone * 9 + 1] + stride[15] * frame[bone * 9 + 2]
    t01 = stride[10] * frame[bone * 9 + 3] + stride[11] * frame[bone * 9 + 4] + stride[12] * frame[bone * 9 + 5]
    for blank in range(48):
        leg_a[blank] = 0.0
    leg_a[6] = stride[5] + share * wayx - ax
    leg_a[14] = stride[6] + share * wayy + rise * hump - 0.2 * tall * late - ay
    leg_a[22] = stride[7] + share * wayz - az
    leg_a[30] = soft * 0.5 * (t21 - t12)
    leg_a[38] = soft * 0.5 * (t02 - t20)
    leg_a[46] = soft * 0.5 * (t10 - t01)
    leg_a[7] = rate * wayx - sense[12]
    leg_a[15] = rate * wayy + rise * climb
    leg_a[23] = rate * wayz - sense[14]
    for told in range(6):
        stride[28 + told] = leg_a[told * 8 + 6]
    stride[34] = rate * wayx
    stride[35] = rate * wayy + rise * climb
    stride[36] = rate * wayz
    for pin in range(__N__):
        on = 1.0 if flies > 0.5 and leg_of[pin] == foot else 0.0
        free = pin + 6
        rx = ax - free_pivot[free * 3]
        ry = ay - free_pivot[free * 3 + 1]
        rz = az - free_pivot[free * 3 + 2]
        leg_j[pin * 6] = on * (free_axis[free * 3 + 1] * rz - free_axis[free * 3 + 2] * ry)
        leg_j[pin * 6 + 1] = on * (free_axis[free * 3 + 2] * rx - free_axis[free * 3] * rz)
        leg_j[pin * 6 + 2] = on * (free_axis[free * 3] * ry - free_axis[free * 3 + 1] * rx)
        leg_j[pin * 6 + 3] = on * soft * free_axis[free * 3]
        leg_j[pin * 6 + 4] = on * soft * free_axis[free * 3 + 1]
        leg_j[pin * 6 + 5] = on * soft * free_axis[free * 3 + 2]
    return stride, leg_j, leg_a
'''

REACH_ = '''
def reach(leg_j, leg_a, sense):
    tall = sense[47]
    for down in range(6):
        for across in range(6):
            both = 0.001 * tall * tall if down == across else 0.0
            for joint in range(__N__):
                both = both + leg_j[joint * 6 + down] * leg_j[joint * 6 + across]
            leg_a[down * 8 + across] = both
    for col in range(6):
        for row in range(6):
            take = leg_a[row * 8 + col] / leg_a[col * 8 + col] if row != col else 0.0
            for cell in range(8):
                leg_a[row * 8 + cell] = leg_a[row * 8 + cell] - take * leg_a[col * 8 + cell]
    return leg_a
'''

CARRY = '''
def carry(stride, leg_of, leg_j, leg_a, sense, q, lower, upper, setpoint, stiffness, damping, sway, known, said):
    beat = sense[48]
    foot = stride[1]
    flies = 1.0 if foot > 0.5 else 0.0
    most = 12.0 / beat
    for drive in range(__N__):
        off = 0.0
        fast = 0.0
        for side in range(6):
            off = off + leg_j[drive * 6 + side] * leg_a[side * 8 + 6] / leg_a[side * 9]
            fast = fast + leg_j[drive * 6 + side] * leg_a[side * 8 + 7] / leg_a[side * 9]
        fast = min(max(fast, -most), most)
        goal = min(max(q[drive] + off, lower[drive]), upper[drive])
        moves = stride[0] if flies > 0.5 and leg_of[drive] == foot else 0.0
        kick = leg_j[drive * 6] * stride[23] + leg_j[drive * 6 + 1] * stride[24] + leg_j[drive * 6 + 2] * stride[25]
        kicks = 1.0 if stride[19] < 0.0 else 0.0
        mine = moves * (1.0 - kicks) * (goal - setpoint[drive] + damping[drive] / stiffness[drive] * fast - said[drive] / stiffness[drive])
        mine = mine + moves * kicks * kick / stiffness[drive]
        sway[drive] = sway[drive] + mine
        known[drive] = known[drive] + mine * stiffness[drive]
        known[drive] = known[drive] + said[drive] if moves > 0.0 and kicks < 0.5 else known[drive]
        said[drive] = 0.0 if moves > 0.0 and kicks < 0.5 else said[drive]
    return sway, known, said
'''

POISE = '''
def poise(setpoint, sway, q, leg_of, foot_brace, shift_brace, foot_k, shift_k, adrift, let_go, sense, step, want, firm, soak):
    beat = sense[48]
    dt = step[0]
    alarm = adrift[2]
    level = adrift[1]
    pace = adrift[3] if alarm > level else adrift[4]
    level = level + min(dt / (pace * beat), 1.0) * (alarm - level)
    adrift[1] = level
    for pin in range(__N__):
        leg = leg_of[pin]
        brace = foot_brace[leg]
        eases = shift_brace[leg]
        firm[pin] = 1.0 + max(foot_k[leg * 16 + 5] * brace, shift_k[leg * 16 + 5] * eases)
        soak[pin] = 1.0 + max(foot_k[leg * 16 + 6] * brace, shift_k[leg * 16 + 6] * eases)
        free = min(max(adrift[0] * level * let_go[pin], 0.0), 1.0)
        want[pin] = setpoint[pin] + (free * (q[pin] - setpoint[pin]) + sway[pin]) / firm[pin]
    return adrift, want, firm, soak
'''

HURT = '''
def hurt(contact, contact_n, q, v, lower, upper, torque, peak, stiffness, sense, hurt_set, hurt_quick, hurt_slow, hurt_weight, hurt_bears, hurt_now, hurt_worst, hurt_sum):
    beat = sense[48]
    dt = hurt_set[1]
    for blank in range(__N1__):
        hurt_now[blank * 4] = 0.0
    for point in range(__P__):
        on = contact[point]
        hurt_now[on * 4] = hurt_now[on * 4] + max(contact_n[point], 0.0) / hurt_set[0]
    for part in range(__N1__):
        hurt_now[part * 4] = max(hurt_now[part * 4] - 1.0, 0.0)
    for pin in range(__N__):
        real = 1.0 if stiffness[pin] > 0.0 else 0.0
        room = max(upper[pin] - lower[pin], 0.000000001)
        over = max(max(lower[pin] - q[pin], q[pin] - upper[pin]), 0.0)
        hurt_now[pin * 4 + 5] = real * over / room
        hurt_now[pin * 4 + 6] = real * abs(torque[pin]) / max(peak[pin], 1e-300)
        fast = v[pin + 6] * beat
        hurt_quick[pin] = hurt_quick[pin] + hurt_set[2] * (fast - hurt_quick[pin])
        hurt_slow[pin] = hurt_slow[pin] + hurt_set[3] * (fast - hurt_slow[pin])
        apart = hurt_quick[pin] - hurt_slow[pin]
        hurt_now[pin * 4 + 7] = real * apart * apart
    for cell in range(__N1__ * 4):
        hurt_worst[cell] = max(hurt_worst[cell], hurt_now[cell])
        hurt_sum[cell] = hurt_sum[cell] + hurt_weight[cell] * max(hurt_now[cell] - hurt_bears[cell], 0.0) * dt
    return hurt_now, hurt_worst, hurt_sum, hurt_quick, hurt_slow
'''

LEAD = '''
def lead(frame, pivot, step, height, cord_set, cord_at, cord_was):
    up = cord_set[0]
    long = cord_set[7]
    dt = step[0]
    floor = height[0] + 0.012 * step[4]
    last = (__CORD__ - 1) * 3
    for node in range(__CORD__):
        low = 1.0 if cord_at[node * 3 + 1] <= floor + 0.001 * step[4] else 0.0
        glide = 0.6 if low > 0.5 else 0.996
        for side in range(3):
            now = cord_at[node * 3 + side]
            fall = -__G__ * dt * dt if side == 1 else 0.0
            cord_at[node * 3 + side] = now + glide * (now - cord_was[node * 3 + side]) + fall
            cord_was[node * 3 + side] = now
        cord_at[node * 3 + 1] = max(cord_at[node * 3 + 1], floor)
    for corner in range(3):
        cord_at[corner] = pivot[up * 3 + corner] + frame[up * 9 + corner * 3] * cord_set[1] + frame[up * 9 + corner * 3 + 1] * cord_set[2] + frame[up * 9 + corner * 3 + 2] * cord_set[3]
    ax = cord_at[0] - cord_set[4]
    ay = cord_at[1] - cord_set[5]
    az = cord_at[2] - cord_set[6]
    away = (ax * ax + ay * ay + az * az) ** 0.5
    cord_set[8] = 0.0 if away > long else cord_set[8]
    link = long / (__CORD__ - 1)
    for turn in range(24):
        for end in range(3):
            cord_at[last + end] = cord_set[4 + end] if cord_set[8] > 0.5 else cord_at[last + end]
        for bond in range(__CORD__ - 1):
            dx = cord_at[bond * 3 + 3] - cord_at[bond * 3]
            dy = cord_at[bond * 3 + 4] - cord_at[bond * 3 + 1]
            dz = cord_at[bond * 3 + 5] - cord_at[bond * 3 + 2]
            size = max((dx * dx + dy * dy + dz * dz) ** 0.5, 0.000000001)
            slack = (size - link) / size
            mine = 0.0 if bond == 0 else 0.5
            rest = 1.0 if bond == 0 else 0.5
            cord_at[bond * 3] = cord_at[bond * 3] + mine * slack * dx
            cord_at[bond * 3 + 1] = cord_at[bond * 3 + 1] + mine * slack * dy
            cord_at[bond * 3 + 2] = cord_at[bond * 3 + 2] + mine * slack * dz
            cord_at[bond * 3 + 3] = cord_at[bond * 3 + 3] - rest * slack * dx
            cord_at[bond * 3 + 4] = max(cord_at[bond * 3 + 4] - rest * slack * dy, floor)
            cord_at[bond * 3 + 5] = cord_at[bond * 3 + 5] - rest * slack * dz
    for close in range(3):
        cord_at[last + close] = cord_set[4 + close] if cord_set[8] > 0.5 else cord_at[last + close]
    return cord_set, cord_at, cord_was
'''

#: a kernel run again on other numbers: `name:what`, and which span stands for which of its own names
_CATCH = {"other": "shift"}
_SHIFT = {"other": "stride", "stride": "shift", "foot_k": "shift_k", "foot_goal": "shift_goal", "foot_rest": "shift_rest", "foot_brace": "shift_brace", "leg_j": "shift_j", "leg_a": "shift_a"}
BOUND = {"goals": _CATCH, "decide": _CATCH, **{f"{k}:shift": _SHIFT for k in ("goals", "decide", "plan", "leg", "reach", "carry")}}
BOUT = '''
def bout(leap, stride, shift, tip, foot_now, sense):
    beat = sense[48]
    dt = sense[17]
    held = max(tip[1], leap[9] * (-dt / (leap[10] * beat)).exp())
    stood = 0.0
    for foot in range(__FEET__ - 1):
        stood = stood + foot_now[(foot + 1) * 4 + 3]
    landed = 1.0 if stride[4] > leap[13] and stride[1] < 0.5 else 0.0
    leap[13] = stride[4] if landed > 0.5 else leap[13]
    due = 1.0 if landed > 0.5 and leap[0] > 0.0 and tip[1] >= max(leap[5], 0.85) else leap[3]
    begins = 1.0 if due > 0.5 and shift[1] < 0.5 and stood > 0.5 and leap[1] < 0.5 and leap[11] < 0.5 else 0.0
    time = 0.0 if begins > 0.5 else leap[2] + dt
    pushing = 1.0 if begins > 0.5 else leap[1]
    ends = 1.0 if pushing > 0.5 and time >= leap[7] * beat else 0.0
    flying = 1.0 if ends > 0.5 else leap[11]
    time = 0.0 if ends > 0.5 else time
    down = 1.0 if flying > 0.5 and ((time > 0.4 * leap[8] * beat and stood > 0.5) or time > 1.5 * leap[8] * beat) else 0.0
    leap[1] = 0.0 if ends > 0.5 else pushing
    leap[2] = time
    leap[3] = 0.0 if begins > 0.5 else due
    leap[4] = leap[4] + begins
    leap[9] = tip[1] if down > 0.5 else held
    leap[11] = 0.0 if down > 0.5 else flying
    leap[15] = min(max((leap[14] * max(tip[1] - leap[5], 0.0)).exp(), 1.0), 1.5)
    return leap
'''
#: a hop's push is one more force in the sum, beside balance, height, pose and planting; it takes the place of none of them
LAUNCH = '''
def launch(leap, stride, sense, whole_set, whole_b, whole_kick, whole_grip, whole_said, leg_of, contact_carries, spots, ease_set):
    tall = sense[47]
    beat = sense[48]
    weight = sense[44]
    push = 0.25 * weight
    hops = 1.0 if stride[1] > 0.5 and stride[19] < 0.0 else 0.0
    leaps = 1.0 if leap[1] > 0.5 else 0.0
    left = max(leap[7] * beat - leap[2], 0.35 * leap[7] * beat + sense[17])
    urge = min(max(leap[15], 1.0), 1.5)
    strong = leap[6] * urge
    ax = -strong * sense[12] / left if leaps > 0.5 else urge * stride[37]
    ay = strong * (0.5 * __G__ * leap[8] * beat - sense[13]) / left if leaps > 0.5 else urge * stride[38]
    az = -strong * sense[14] / left if leaps > 0.5 else urge * stride[39]
    ax = min(max(ax, -0.8 * __G__), 0.8 * __G__)
    ay = min(max(ay, -0.3 * __G__), 0.55 * __G__)
    az = min(max(az, -0.8 * __G__), 0.8 * __G__)
    many = 0.0
    floor = 0.0
    lowest = 1000000.0
    count = 0.0
    for near in range(__P__):
        its = 0.0
        for joint in range(__N__):
            its = 1.0 if contact_carries[near * __F__ + 6 + joint] > 0.0 and leg_of[joint] > 0.5 and leg_of[joint] == stride[1] else its
        gives = whole_grip[near] * (1.0 if leaps > 0.5 else hops * its)
        whole_kick[near * 4] = gives
        many = many + gives
        count = count + whole_grip[near]
        floor = floor + whole_grip[near] * spots[near * 3 + 1]
        lowest = min(lowest, spots[near * 3 + 1])
    floor = floor / count if count > 0.0 else lowest
    fx = min(max(weight * ax / __G__ if leaps > 0.5 else -urge * stride[23], -0.8 * weight), 0.8 * weight)
    fy = min(max(weight * (1.0 + ay / __G__) if leaps > 0.5 else -urge * stride[24], 0.0), 1.55 * weight)
    fz = min(max(weight * az / __G__ if leaps > 0.5 else -urge * stride[25], -0.8 * weight), 0.8 * weight)
    for point in range(__P__):
        portion = whole_kick[point * 4] / max(many, 1.0) / push
        whole_kick[point * 4 + 1] = portion * fx
        whole_kick[point * 4 + 2] = portion * fy
        whole_kick[point * 4 + 3] = portion * fz
    rise = max(sense[18] - floor, 0.3 * tall)
    pace = (__G__ / rise) ** 0.5
    side = whole_set[1] ** 0.5 / __G__
    tops = whole_set[2] ** 0.5 / __G__
    goes = 1.0 if many > 0.5 and (leaps > 0.5 or hops > 0.5) else 0.0
    whole_b[0] = whole_b[0] + goes * side * ax
    whole_b[1] = whole_b[1] + goes * side * az
    whole_b[2] = whole_b[2] + goes * tops * ay - 4.0 * pace * pace * tops * __DROP__ * tall * ease_set[5]
    firm = leap[12] if leap[11] > 0.5 else 1.0
    for pin in range(__N__):
        whole_said[2 * __F__ + pin] = whole_said[2 * __F__ + pin] * firm
        whole_said[2 * __F__ + __N__ + pin] = whole_said[2 * __F__ + __N__ + pin] * firm
    return whole_b, whole_kick, whole_said
'''
KERNELS = {"bout": BOUT, "launch": LAUNCH, "see": SEE, "footing": FOOTING, "past": PAST, "goals": GOALS, "decide": DECIDE, "plan": PLAN, "leg": LEG, "reach": REACH_, "carry": CARRY, "poise": POISE, "hurt": HURT, "lead": LEAD}


def spans(e):
    n, a = e["N"], e["A"]
    t = 4*(n+1)
    return {"being": 6, "eye_at": 6, "eye_way": 6*RAYS, "eye_from": 6, "eye_to": 6*RAYS, "seen": 2*RAYS,
            "leap": 16, "stride": 40, "shift": 40, "other": 40, "tip": 6, "shift_k": 16*FEET, "shift_rest": FEET, "shift_goal": 3*FEET, "shift_brace": FEET, "shift_j": 6*n, "shift_a": 48, "around": 48, "foot_of": a, "foot_bone": FEET, "foot_many": FEET, "foot_k": 16*FEET, "foot_now": 4*FEET, "foot_rest": FEET, "foot_goal": 3*FEET, "foot_side": FEET, "foot_load": FEET, "foot_brace": FEET, "adrift": 5, "let_go": n, "firm": n, "soak": n,
            "leg_of": n, "leg_first": FEET, "marks": 4*a, "stand": n, "leg_j": 6*n, "leg_a": 48, "known": n, "said": n,
            "hurt_set": 4, "hurt_quick": n, "hurt_slow": n, "hurt_weight": t, "hurt_bears": t, "hurt_now": t, "hurt_worst": t, "hurt_sum": t,
            "cord_set": 9, "cord_at": 3*CORD, "cord_was": 3*CORD}


def _reach(d, rows):
    """Where these points are as it stands."""
    turns, places = d.skeleton.forward(d.angles, d.root, d.turn)
    return [places[b]+turns[b] @ at for b, at in ((d.bodies[d.contact_body[r]], d.contact_at[r]) for r in rows)]


def eyes(middle, size):
    """(where the two eyes are, which way their rays go), both as the head is turned."""
    rng = np.random.default_rng(7)
    at = middle+size*np.array([[.5, .15, .8], [-.5, .15, .8]])
    way = np.array([[.5, -.35, 1.], [-.5, -.35, 1.]])[:, None]+.8*rng.uniform(-1, 1, (2, RAYS, 3))
    return at, way/np.linalg.norm(way, axis=-1, keepdims=True)


def socket(rig, skeleton):
    """The base of the skull, on the skin behind where the head joins: up a neck that stands, on top of one that lies."""
    i = skeleton.parts.head
    joint, up = np.asarray(skeleton.heads[i], float), skeleton.parent[i]
    neck = joint-skeleton.heads[up] if up >= 0 else np.array([0., 1., 0.])
    size = max(skeleton.bones[i].radius, 1e-6)
    skin = np.concatenate([p.positions for m in rig.meshes for p in m.primitives])-joint
    out, along = (2, 1) if abs(neck[1]) >= abs(neck[2]) else (1, 2)
    sign = -1. if out == 2 else 1.
    near = skin[(abs(skin[:, 0]) < .6*size) & (abs(skin[:, along]) < .6*size) & (np.linalg.norm(skin, axis=1) < 3*size)]
    place = np.zeros(3)
    place[out] = sign*(max((sign*near[:, out]).max(), .3*size) if len(near) else size)
    return joint+place


def lay(s, body, e, last, carrier):
    """The first state of all this, into the spans of a creature."""
    d, bones = body.dynamics(), body.skeleton
    n, tall, beat = e["N"], d.tall, d.beat
    i = bones.parts.head
    base = np.asarray(bones.heads[carrier[i]], float)
    size = max(bones.bones[i].radius, .02*tall)
    at, way = eyes(.5*(np.array(bones.heads[i])+bones.tails[i])-base, size)
    s["eye_at"][:], s["eye_way"][:] = at.ravel(), way.ravel()
    s["around"][:] = AROUND.T.ravel()
    s["foot_many"][:] = 1.
    s["foot_k"].reshape(FEET, 16)[:], s["shift_k"].reshape(FEET, 16)[:] = CATCH, SHIFT
    s["shift"][27], s["tip"][5] = 1., STEEP
    for name, place in LEAPS.items():
        s["leap"][place] = LEAP[name]
    s["adrift"][:], s["let_go"][:], s["firm"][:], s["soak"][:] = (0., 0., 0., GOES, RETURNS), 1., 1., 1.
    feet = [np.asarray(f[-1], int) for f in d.feet][:FEET-1]
    carries = s["every_carries"].reshape(e["A"], -1)[:, 6:] > 0
    by = np.array([carries[rows].any(0) for rows in feet]).reshape(len(feet), n)
    for f, rows in enumerate(feet, 1):
        s["foot_of"][rows], s["foot_many"][f], s["foot_bone"][f] = f, len(rows), s["every"][rows[0]]
        leg = np.flatnonzero(by[f-1] & (by.sum(0) == 1))
        s["leg_of"][leg] = f
        s["leg_first"][f] = 6+leg[0] if len(leg) else 0.
        out = np.mean([_reach(d, rows)[k][0] for k in range(len(rows))])-bones.heads[0][0]
        s["foot_side"][f] = np.sign(out) if abs(out) > .02*tall else 0.              # a foot stays on its own side
    s["stand"][:] = s["target"]
    s["hurt_set"][:] = s["mass"].sum()*9.81, s["step"][0]/beat, 1-math.exp(-s["step"][0]/beat/QUICK), 1-math.exp(-s["step"][0]/beat/SLOW)
    s["hurt_weight"][:] = 1.
    port = socket(body.rig, bones)
    long = 1.9*max(port[1], tall)
    plug = np.array([port[0]+.55*long, float(s["height"][0])+.012*tall, port[2]-.4*long])
    s["cord_set"][:] = last[i], *(port-base), *plug, long, 1.
    s["cord_at"].reshape(-1, 3)[:] = port+np.linspace(0, 1, CORD)[:, None]*(plug-port)
    s["cord_was"][:] = s["cord_at"]


def fitted(rig, skeleton, *, radius=None, sides=8):
    """The rig as a robot: with a power cord out of the base of the skull, a mesh of its own that hangs down its back."""
    from dataclasses import replace

    from .gltf_io import Mesh, Primitive
    port, i = socket(rig, skeleton), skeleton.parts.head
    r = radius or .16*max(skeleton.bones[i].radius, 1e-4)
    floor = min(p.positions[:, 1].min() for m in rig.meshes for p in m.primitives)
    drop, t = port[1]-floor, np.linspace(0, 1, 24)
    path = port+np.c_[0*t, -drop*(1-np.cos(t*math.pi/2))*.9, -.35*drop*np.sin(t*math.pi/2)]
    path = np.concatenate([[port+[0, 0, .5*r]], path])
    wide = np.r_[2.2*r, 2.2*r, np.full(len(t)-3, r), 1.8*r, 1.8*r]
    ahead = np.gradient(path, axis=0)
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    side = np.tile([1., 0., 0.], (len(path), 1))
    turn = 2*math.pi*np.arange(sides)/sides
    normal = np.cos(turn)[None, :, None]*side[:, None]+np.sin(turn)[None, :, None]*np.cross(ahead, side)[:, None]
    at = (path[:, None]+wide[:, None, None]*normal).reshape(-1, 3)
    faces = [(a*sides+k, a*sides+(k+1) % sides, (a+1)*sides+(k+1) % sides, (a+1)*sides+k) for a in range(len(path)-1) for k in range(sides)]
    faces = [t for a, b, c, d in faces for t in ((a, c, b), (a, d, c))]+[(0, k, k+1) for k in range(1, sides-1)]
    end = (len(path)-1)*sides
    faces += [(end, end+k+1, end+k) for k in range(1, sides-1)]
    joints = np.zeros((len(at), 4), int)
    joints[:, 0] = i
    cord = Primitive(at, normal.reshape(-1, 3), np.array(faces), joints, np.tile([1., 0., 0., 0.], (len(at), 1)), len(rig.materials))
    material = {"name": "Power cord", "pbrMetallicRoughness": {"baseColorFactor": [.03, .03, .035, 1.], "metallicFactor": 0., "roughnessFactor": .5}}
    return replace(rig, meshes=[*rig.meshes, Mesh("Power cord", [cord])], materials=[*rig.materials, material])


class Stepping:
    """A creature's steps, as its kernels keep them. `strength` 0 leaves its feet where they are; `k` is one row a foot, for training."""

    def __init__(self, one):
        self.s = one.spans
        self.rows = [np.flatnonzero(self.s["foot_of"] == f) for f in range(1, FEET) if (self.s["foot_of"] == f).any()]
        self.k, self.shift = ({name: self.s[urge].reshape(FEET, 16)[1:, i] for i, name in enumerate(KNOBS)} for urge in ("foot_k", "shift_k"))

    #: `shifts` is the small one's own strength
    shifts = property(lambda self: self.s["shift"][0], lambda self, value: self.s["shift"].__setitem__(0, value))

    def _both(self, value):
        self.s["stride"][0] = self.s["shift"][0] = self.s["leap"][0] = value

    strength = property(lambda self: self.s["stride"][0], _both)
    leaps = property(lambda self: int(self.s["leap"][4]))
    steps = property(lambda self: int(self.s["stride"][4]))
    #: which foot is in the air, if one is; where it left from, and where it is going (x, z)
    foot = property(lambda self: int(self.s["stride"][1])-1 if self.s["stride"][1] else None)
    start = property(lambda self: self.s["stride"][5:8])
    end = property(lambda self: self.s["stride"][8:10])

    def at(self, foot):
        return self.s["foot_now"].reshape(-1, 4)[foot+1, :3]


class Pain:
    """What hurts: a row for the hips and one for every pin, a column for each of KINDS, each in the body's own measure.

        impact        what the ground gives the part this pin carries, in weights of the whole body, beyond bearing its weight
        overextended  how far it is forced past its stop, of its whole range
        overexerted   the share of its strength it is using
        jerked        how far its quick speed differs from its slow one: the squared gap between two running means

    `now` is how sharp each is, `worst` the sharpest it has been, `damage` what has added up. `weight`, and `bears` (what is taken
    without harm), are parameters for training: all 1 and 0 here.
    """

    def __init__(self, one):
        table = lambda name: one.spans["hurt_"+name].reshape(-1, len(KINDS))
        self.now, self.worst, self.damage, self.weight, self.bears = map(table, ("now", "worst", "sum", "weight", "bears"))
        self.means = one.spans["hurt_quick"], one.spans["hurt_slow"]

    def clear(self):
        for table in (self.now, self.worst, self.damage, *self.means):
            table[:] = 0.

    @property
    def total(self):
        return float(self.damage.sum())


if __name__ == "__main__":
    import sys

    from . import anybody, gltf_io
    one = anybody.load(sys.argv[1])
    gltf_io.write(fitted(one.rig, one.skeleton), sys.argv[2], name=sys.argv[2].rsplit("/", 1)[-1].rsplit(".", 1)[0])
