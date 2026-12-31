"""One solve for the whole body: every joint and every foot at once, in one sum of forces.

What is unknown is how every joint speeds up and how hard the ground pushes at every foothold. Everything the creature wants is a
squared miss in the same sum: the weight brought back critically damped, its height, the trunk and head upright, the pose, the shake
cancelled, the feet that stand staying put, and every foot in the air on its curve. Nothing goes first and nothing is added after.
A counterweight is not a rule here: when the feet can push no harder, swinging the free limbs is what is left that lowers the sum.

What the body cannot do are limits of the same solve: the motion obeys the whole mass matrix, every motor its torque at the speed it
has and how fast torque builds, every joint its slew and its stops, and the ground only pushes, inside its friction.

What the shake canceller says (`said`) is a force the body is about to be thrown by, the other way round: the solve plans its
motors against it, inside the same limits, as it does against weight.

The answer is a torque for every motor (`effort`). No spring stands between: the drives make it, or as much of it as they can.

Three kernels: `wants` lays out the misses and the limits, `sums` adds them up and factors the sum, `solves` finds the least of it
within the limits (ADMM, from where the last one ended). Every row is in units of the body's own weight, height and motors.
"""
from __future__ import annotations

import numpy as np

#: how much each miss counts, and the limits. Where to start: they are parameters, for training to set
KNOBS = {"on": 1., "weight": 30., "height": 30., "chest": 24., "head": 4., "pose": 1., "plant": 100., "torque": .002, "force": .001, "foot": 60.,
         "rise": .05,        # how long a motor takes to build all its torque (s for a weight 1 m up)
         "slew": 1.,         # the fastest a joint may turn, in `slew`, the rate its drive is given
         "swing": 1.,        # 1 lets the limbs that carry nothing swing; 0 holds them to the pose
         "stood": 0., "fresh": 1., "miss": 0.,
         "kick": 3.}         # the push off by a loaded foot before it hops
AT = {name: i for i, name in enumerate(KNOBS)}
ROUNDS = 48
ROWS = 21                    # misses that are not a foothold's: weight 2, height 1, chest 3, head 3, two feet of 6

WANTS = '''
def wants(whole_set, whole_feet, whole_grip, whole_unit, whole_a, whole_b, whole_c, whole_diag, matrix, v, mass, body, coms, contact_carries, spots, pushes, pivot, spin, bend, rush, wv, stride, shift, foot_now, leg_of, sense, rotor, step):
    tall = step[4]
    dt = 2.0 * step[0]
    g = __G__
    fresh = whole_set[14]
    total = 0.0
    for part in range(__M__):
        total = total + mass[part]
    for old in range(__ROWS__ * __F__ + 3 * __P__ * __F__):
        whole_a[old] = 0.0
    for blank in range(__ROWS__ + 3 * __P__):
        whole_b[blank] = 0.0
    for clear in range(__F__ * __D__):
        whole_c[clear] = 0.0
    for unit in range(__F__):
        whole_diag[unit] = matrix[unit * __F__ + unit]
    for motor in range(__N__):
        whole_diag[6 + motor] = whole_diag[6 + motor] + rotor[motor]
    for size in range(__F__):
        whole_unit[size] = 1.0 / whole_diag[size] ** 0.5
    for which in range(2):
        whole_feet[which * 16] = stride[1] if which < 1 else shift[1]
        whole_feet[which * 16 + 1] = stride[19] if which < 1 else shift[19]
        for tell in range(9):
            whole_feet[which * 16 + 2 + tell] = stride[28 + tell] if which < 1 else shift[28 + tell]
        whole_feet[which * 16] = whole_feet[which * 16] if whole_feet[which * 16] > 0.5 and whole_feet[which * 16 + 1] >= 0.0 else 0.0
        landing = whole_feet[which * 16]
        for corner in range(3):
            whole_feet[which * 16 + 11 + corner] = foot_now[landing * 4 + corner]
    one = whole_feet[0]
    two = whole_feet[16]
    count = 0.0
    floor = 0.0
    lowest = 1000000.0
    for under in range(__P__):
        lowest = min(lowest, spots[under * 3 + 1])
    for near in range(__P__):
        flying = 0.0
        for joint in range(__N__):
            its = leg_of[joint]
            flying = 1.0 if contact_carries[near * __F__ + 6 + joint] > 0.0 and its > 0.5 and (its == one or its == two) else flying
        holds = pushes[near * 2 + 1] * (1.0 - flying)
        holds = 0.0 if fresh > 0.5 and spots[near * 3 + 1] > lowest + 0.03 * tall else holds
        whole_grip[near] = holds
        count = count + holds
        floor = floor + holds * spots[near * 3 + 1]
    floor = floor / count if count > 0.0 else lowest
    whole_set[13] = sense[18] - floor if fresh > 0.5 else whole_set[13]
    rise = max(sense[18] - floor, 0.3 * tall)
    pace = (g / rise) ** 0.5
    ex = sense[15] - sense[39]
    ey = rise - whole_set[13]
    ez = sense[16] - sense[40]
    dx = 0.0
    dy = 0.0
    dz = 0.0
    for lump in range(__M__):
        up = body[lump]
        rx = coms[lump * 3] - pivot[up * 3]
        ry = coms[lump * 3 + 1] - pivot[up * 3 + 1]
        rz = coms[lump * 3 + 2] - pivot[up * 3 + 2]
        wx = spin[up * 3]
        wy = spin[up * 3 + 1]
        wz = spin[up * 3 + 2]
        cx = wy * rz - wz * ry
        cy = wz * rx - wx * rz
        cz = wx * ry - wy * rx
        dx = dx + mass[lump] / total * (rush[up * 3] + bend[up * 3 + 1] * rz - bend[up * 3 + 2] * ry + wy * cz - wz * cy)
        dy = dy + mass[lump] / total * (rush[up * 3 + 1] + bend[up * 3 + 2] * rx - bend[up * 3] * rz + wz * cx - wx * cz)
        dz = dz + mass[lump] / total * (rush[up * 3 + 2] + bend[up * 3] * ry - bend[up * 3 + 1] * rx + wx * cy - wy * cx)
    vx = 0.0
    vy = 0.0
    vz = 0.0
    side = whole_set[1] ** 0.5 / g
    tops = whole_set[2] ** 0.5 / g
    for free in range(__F__):
        jx = 0.0
        jy = 0.0
        jz = 0.0
        for add in range(__M__):
            jx = jx + wv[(free * __M__ + add) * 3]
            jy = jy + wv[(free * __M__ + add) * 3 + 1]
            jz = jz + wv[(free * __M__ + add) * 3 + 2]
        vx = vx + jx / total * v[free]
        vy = vy + jy / total * v[free]
        vz = vz + jz / total * v[free]
        whole_a[free] = side * jx / total * whole_unit[free]
        whole_a[__F__ + free] = side * jz / total * whole_unit[free]
        whole_a[2 * __F__ + free] = tops * jy / total * whole_unit[free]
    whole_b[0] = side * (-2.0 * pace * vx - pace * pace * ex - dx)
    whole_b[1] = side * (-2.0 * pace * vz - pace * pace * ez - dz)
    whole_b[2] = tops * (-4.0 * pace * vy - 4.0 * pace * pace * ey - dy)
    return whole_set, whole_feet, whole_grip, whole_unit, whole_a, whole_b, whole_c, whole_diag
'''
HOLDS = '''
def holds(whole_set, whole_home, whole_feet, whole_unit, whole_a, whole_b, v, mass, body, carries, free_axis, free_slide, free_pivot, frame, spin, bend, leg_of, stance, sense, step):
    tall = step[4]
    beat = tall ** 0.5
    g = __G__
    s_y = sense[42]
    c_y = sense[43]
    total = 0.0
    for part in range(__M__):
        total = total + mass[part]
    stiff = 8.0 / beat
    for upright in range(2):
        bone = stance[6 + upright]
        h = upright * 9
        sb = upright * 9 + 8
        for col in range(3):
            a0 = stance[sb + col]
            a1 = stance[sb + 3 + col]
            a2 = stance[sb + 6 + col]
            whole_home[h + col] = c_y * a0 + s_y * a2
            whole_home[h + 3 + col] = a1
            whole_home[h + 6 + col] = c_y * a2 - s_y * a0
        b = bone * 9
        t21 = whole_home[h + 6] * frame[b + 3] + whole_home[h + 7] * frame[b + 4] + whole_home[h + 8] * frame[b + 5]
        t12 = whole_home[h + 3] * frame[b + 6] + whole_home[h + 4] * frame[b + 7] + whole_home[h + 5] * frame[b + 8]
        t02 = whole_home[h] * frame[b + 6] + whole_home[h + 1] * frame[b + 7] + whole_home[h + 2] * frame[b + 8]
        t20 = whole_home[h + 6] * frame[b] + whole_home[h + 7] * frame[b + 1] + whole_home[h + 8] * frame[b + 2]
        t10 = whole_home[h + 3] * frame[b] + whole_home[h + 4] * frame[b + 1] + whole_home[h + 5] * frame[b + 2]
        t01 = whole_home[h] * frame[b + 3] + whole_home[h + 1] * frame[b + 4] + whole_home[h + 2] * frame[b + 5]
        much = (whole_set[3] if upright < 1 else whole_set[4]) ** 0.5 * tall / g
        whole_b[3 + upright * 3] = much * (stiff * stiff * 0.5 * (t21 - t12) - 2.0 * stiff * spin[bone * 3] - bend[bone * 3])
        whole_b[4 + upright * 3] = 0.25 * much * (stiff * stiff * 0.5 * (t02 - t20) - 2.0 * stiff * spin[bone * 3 + 1] - bend[bone * 3 + 1])
        whole_b[5 + upright * 3] = much * (stiff * stiff * 0.5 * (t10 - t01) - 2.0 * stiff * spin[bone * 3 + 2] - bend[bone * 3 + 2])
        own = 0.0
        for seek in range(__M__):
            own = seek * 1.0 if body[seek] == bone and mass[seek] > 0.0 else own
        for turns in range(__F__):
            bears = carries[own * __F__ + turns] * much * whole_unit[turns]
            whole_a[(3 + upright * 3) * __F__ + turns] = bears * free_axis[turns * 3]
            whole_a[(4 + upright * 3) * __F__ + turns] = 0.25 * bears * free_axis[turns * 3 + 1]
            whole_a[(5 + upright * 3) * __F__ + turns] = bears * free_axis[turns * 3 + 2]
    quick = 16.0 / beat
    soft = 0.3 * tall
    for swing in range(2):
        foot = whole_feet[swing * 16]
        flies = whole_set[9] ** 0.5 / g if foot > 0.5 else 0.0
        o = swing * 16
        f0 = 0.0
        f1 = 0.0
        f2 = 0.0
        f3 = 0.0
        f4 = 0.0
        f5 = 0.0
        for limb in range(__F__):
            part_of = 1.0 if limb < 6 or leg_of[max(limb - 6, 0)] == foot else 0.0
            ax = free_axis[limb * 3]
            ay = free_axis[limb * 3 + 1]
            az = free_axis[limb * 3 + 2]
            lx = whole_feet[o + 11] - free_pivot[limb * 3]
            ly = whole_feet[o + 12] - free_pivot[limb * 3 + 1]
            lz = whole_feet[o + 13] - free_pivot[limb * 3 + 2]
            k0 = part_of * (free_slide[limb * 3] + ay * lz - az * ly)
            k1 = part_of * (free_slide[limb * 3 + 1] + az * lx - ax * lz)
            k2 = part_of * (free_slide[limb * 3 + 2] + ax * ly - ay * lx)
            k3 = part_of * soft * ax
            k4 = part_of * soft * ay
            k5 = part_of * soft * az
            f0 = f0 + k0 * v[limb]
            f1 = f1 + k1 * v[limb]
            f2 = f2 + k2 * v[limb]
            f3 = f3 + k3 * v[limb]
            f4 = f4 + k4 * v[limb]
            f5 = f5 + k5 * v[limb]
            r = (9 + swing * 6) * __F__ + limb
            whole_a[r] = flies * k0 * whole_unit[limb]
            whole_a[r + __F__] = flies * k1 * whole_unit[limb]
            whole_a[r + 2 * __F__] = flies * k2 * whole_unit[limb]
            whole_a[r + 3 * __F__] = flies * k3 * whole_unit[limb]
            whole_a[r + 4 * __F__] = flies * k4 * whole_unit[limb]
            whole_a[r + 5 * __F__] = flies * k5 * whole_unit[limb]
        whole_b[9 + swing * 6] = flies * (quick * quick * whole_feet[o + 2] + 2.0 * quick * (whole_feet[o + 8] - f0))
        whole_b[10 + swing * 6] = flies * (quick * quick * whole_feet[o + 3] + 2.0 * quick * (whole_feet[o + 9] - f1))
        whole_b[11 + swing * 6] = flies * (quick * quick * whole_feet[o + 4] + 2.0 * quick * (whole_feet[o + 10] - f2))
        whole_b[12 + swing * 6] = flies * (quick * quick * whole_feet[o + 5] - 2.0 * quick * f3)
        whole_b[13 + swing * 6] = flies * (quick * quick * whole_feet[o + 6] - 2.0 * quick * f4)
        whole_b[14 + swing * 6] = flies * (quick * quick * whole_feet[o + 7] - 2.0 * quick * f5)
    return whole_home, whole_a, whole_b
'''
GRIPS = '''
def grips(whole_set, whole_grip, whole_unit, whole_a, whole_b, whole_c, whole_low, whole_high, whole_said, whole_diag, matrix, load, v, mass, contact, contact_carries, spots, free_axis, free_slide, free_pivot, pivot, spin, bend, rush, peak, step):
    tall = step[4]
    dt = 2.0 * step[0]
    g = __G__
    fresh = whole_set[14]
    total = 0.0
    for part in range(__M__):
        total = total + mass[part]
    push = 0.25 * total * g
    count = 0.0
    for touching in range(__P__):
        count = count + whole_grip[touching]
    stays = (whole_set[6] / max(count, 1.0)) ** 0.5 / g
    for grip in range(__P__):
        on = whole_grip[grip]
        s0 = 0.0
        s1 = 0.0
        s2 = 0.0
        for way in range(__F__):
            borne = contact_carries[grip * __F__ + way] * on
            gx = spots[grip * 3] - free_pivot[way * 3]
            gy = spots[grip * 3 + 1] - free_pivot[way * 3 + 1]
            gz = spots[grip * 3 + 2] - free_pivot[way * 3 + 2]
            m0 = borne * (free_slide[way * 3] + free_axis[way * 3 + 1] * gz - free_axis[way * 3 + 2] * gy)
            m1 = borne * (free_slide[way * 3 + 1] + free_axis[way * 3 + 2] * gx - free_axis[way * 3] * gz)
            m2 = borne * (free_slide[way * 3 + 2] + free_axis[way * 3] * gy - free_axis[way * 3 + 1] * gx)
            s0 = s0 + m0 * v[way]
            s1 = s1 + m1 * v[way]
            s2 = s2 + m2 * v[way]
            line = (__ROWS__ + grip * 3) * __F__ + way
            whole_a[line] = stays * m0 * whole_unit[way]
            whole_a[line + __F__] = stays * m1 * whole_unit[way]
            whole_a[line + 2 * __F__] = stays * m2 * whole_unit[way]
            whole_c[way * __D__ + __F__ + grip * 3] = -push * m0
            whole_c[way * __D__ + __F__ + grip * 3 + 1] = -push * m1
            whole_c[way * __D__ + __F__ + grip * 3 + 2] = -push * m2
        at = contact[grip]
        qx = spots[grip * 3] - pivot[at * 3]
        qy = spots[grip * 3 + 1] - pivot[at * 3 + 1]
        qz = spots[grip * 3 + 2] - pivot[at * 3 + 2]
        ox = spin[at * 3]
        oy = spin[at * 3 + 1]
        oz = spin[at * 3 + 2]
        ux = oy * qz - oz * qy
        uy = oz * qx - ox * qz
        uz = ox * qy - oy * qx
        whole_b[__ROWS__ + grip * 3] = stays * on * (-s0 / (4.0 * dt) - (rush[at * 3] + bend[at * 3 + 1] * qz - bend[at * 3 + 2] * qy + oy * uz - oz * uy))
        whole_b[__ROWS__ + grip * 3 + 1] = stays * on * (-s1 / (4.0 * dt) - (rush[at * 3 + 1] + bend[at * 3 + 2] * qx - bend[at * 3] * qz + oz * ux - ox * uz))
        whole_b[__ROWS__ + grip * 3 + 2] = stays * on * (-s2 / (4.0 * dt) - (rush[at * 3 + 2] + bend[at * 3] * qy - bend[at * 3 + 1] * qx + ox * uy - oy * ux))
    for across in range(__F__):
        for down in range(__F__):
            small = min(across, down)
            large = max(across, down)
            mixed = matrix[small * __F__ + large] if across != down else whole_diag[across]
            whole_c[across * __D__ + down] = mixed * whole_unit[down]
    for limit in range(__F__):
        its_size = total * g if limit < 3 else total * g * tall
        its_size = its_size if limit < 6 else peak[max(limit - 6, 0)]
        long = 0.0
        for cell in range(__D__):
            long = long + whole_c[limit * __D__ + cell] * whole_c[limit * __D__ + cell]
        scale = 1.0 / long ** 0.5
        for even in range(__D__):
            whole_c[limit * __D__ + even] = whole_c[limit * __D__ + even] * scale
        whole_said[limit] = scale
        whole_said[__F__ + limit] = scale * its_size
        whole_low[limit] = -load[limit] * scale
        whole_high[limit] = -load[limit] * scale
    return whole_a, whole_b, whole_c, whole_low, whole_high, whole_said
'''
BOUNDS = '''
def bounds(whole_set, whole_feet, whole_unit, whole_low, whole_high, whole_said, whole_diag, whole_pull, load, v, q, target, mass, leg_of, adrift, let_go, tension, firm, soak, slew, drag, peak, top_speed, lower, upper, said, step):
    tall = step[4]
    beat = tall ** 0.5
    dt = 2.0 * step[0]
    g = __G__
    fresh = whole_set[14]
    total = 0.0
    for part in range(__M__):
        total = total + mass[part]
    one = whole_feet[0]
    two = whole_feet[16]
    stiff = 8.0 / beat
    brake = 20.0 / beat
    for pin in range(__N__):
        f = 6 + pin
        speed = v[f]
        held = load[f] + drag[pin] * speed + said[pin]
        fade = max(1.0 - abs(speed) / top_speed[pin], 0.0)
        ceiling = peak[pin] * fade if speed > 0.0 else peak[pin]
        bottom = -peak[pin] * fade if speed < 0.0 else -peak[pin]
        builds = 1000000.0 if fresh > 0.5 else dt / (whole_set[10] * beat)
        before = min(max(whole_pull[pin], bottom), ceiling)
        most = min(ceiling, before + peak[pin] * builds)
        least = max(bottom, before - peak[pin] * builds)
        whole_low[f] = (least - held) * whole_said[f]
        whole_high[f] = (most - held) * whole_said[f]
        fast = whole_set[11] * slew[pin]
        top = min((fast - speed) / (6.0 * dt), brake * brake * (upper[pin] - q[pin]) - 2.0 * brake * speed)
        low = max((-fast - speed) / (6.0 * dt), -brake * brake * (q[pin] - lower[pin]) - 2.0 * brake * speed)
        middle = 0.5 * (top + low)
        crossed = 1.0 if low > top else 0.0
        whole_low[__F__ + pin] = (middle if crossed > 0.5 else low) / whole_unit[f]
        whole_high[__F__ + pin] = (middle if crossed > 0.5 else top) / whole_unit[f]
        leg = leg_of[pin]
        air = 1.0 if leg > 0.5 and (leg == one or leg == two) else 0.0
        idle = 1.0 if leg < 0.5 else 0.0
        cares = whole_set[5] * (1.0 - 0.99 * air) * (1.0 + 20.0 * idle * (1.0 - whole_set[12])) / (total * g * g)
        minds = 1.0 - min(max(adrift[0] * adrift[1] * let_go[pin], 0.0), 1.0)
        spring = stiff * stiff * tension[pin] * firm[pin] * minds
        rub = 2.0 * stiff * (tension[pin] * firm[pin]) ** 0.5 * soak[pin] ** 0.5
        aims = spring * (target[pin] - q[pin]) - rub * speed
        whole_said[2 * __F__ + pin] = cares
        whole_said[2 * __F__ + __N__ + pin] = cares * aims / whole_unit[f]
    return whole_low, whole_high, whole_said
'''

SUMS = '''
def sums(whole_set, whole_a, whole_b, whole_c, whole_said, whole_kick, whole_k, whole_g, load, v, drag):
    for clear in range(__D__ * __D__):
        whole_k[clear] = 0.0
    for blank in range(__D__):
        whole_g[blank] = 0.0
    for miss in range(__ROWS__ + 3 * __P__):
        asked = whole_b[miss]
        for one in range(__F__):
            by = whole_a[miss * __F__ + one]
            whole_g[one] = whole_g[one] + by * asked
            for other in range(one, __F__):
                whole_k[one * __D__ + other] = whole_k[one * __D__ + other] + by * whole_a[miss * __F__ + other]
    for limit in range(__F__):
        size = whole_said[__F__ + limit]
        costs = whole_set[7] / __N__ / (size * size) if limit > 5 else 0.0
        holds = load[limit] * whole_said[limit] if limit > 5 else 0.0
        heavy = costs + (__STRICT__ if limit < 6 else __RHO__)
        for first in range(__D__):
            with_ = whole_c[limit * __D__ + first]
            whole_g[first] = whole_g[first] - costs * with_ * holds
            share = heavy * with_
            for second in range(first, __D__):
                whole_k[first * __D__ + second] = whole_k[first * __D__ + second] + share * whole_c[limit * __D__ + second]
    for pin in range(__N__):
        whole_k[(6 + pin) * __D__ + 6 + pin] = whole_k[(6 + pin) * __D__ + 6 + pin] + whole_said[2 * __F__ + pin] + __RHO__ * __EASY__
        whole_g[6 + pin] = whole_g[6 + pin] + whole_said[2 * __F__ + __N__ + pin]
    for push in range(3 * __P__):
        whole_k[(__F__ + push) * __D__ + __F__ + push] = whole_k[(__F__ + push) * __D__ + __F__ + push] + whole_set[8] + __RHO__
    for hop in range(__P__):
        for lane in range(3):
            spot = __F__ + hop * 3 + lane
            whole_k[spot * __D__ + spot] = whole_k[spot * __D__ + spot] + whole_set[16] * whole_kick[hop * 4]
            whole_g[spot] = whole_g[spot] + whole_set[16] * whole_kick[hop * 4 + 1 + lane]
    for root in range(__D__):
        whole_k[root * __D__ + root] = whole_k[root * __D__ + root] + 0.0000001
        corner = whole_k[root * __D__ + root] ** 0.5
        for along in range(root, __D__):
            whole_k[root * __D__ + along] = whole_k[root * __D__ + along] / corner
        for row in range(root + 1, __D__):
            less = whole_k[root * __D__ + row]
            for column in range(row, __D__):
                whole_k[row * __D__ + column] = whole_k[row * __D__ + column] - less * whole_k[root * __D__ + column]
    return whole_k, whole_g
'''

SOLVES = '''
def solves(whole_set, whole_c, whole_low, whole_high, whole_said, whole_unit, whole_grip, whole_k, whole_g, whole_x, whole_r, whole_y, whole_z, whole_pull, effort, load, v, drag, peak, top_speed, step, stiffness, damping, q, target, tension, firm, soak, known, said):
    grips = 0.9 * step[2]
    fresh = whole_set[14]
    dt = 2.0 * step[0]
    for forget in range(__F__ + __N__ + 3 * __P__):
        whole_y[forget] = whole_y[forget] * (1.0 - fresh)
        whole_z[forget] = whole_z[forget] * (1.0 - fresh)
    worst = 0.0
    for turn in range(__WHOLE_ROUNDS__):
        for start in range(__D__):
            whole_x[start] = whole_g[start]
        for row in range(__F__):
            heavy = __STRICT__ if row < 6 else __RHO__
            pulls = heavy * whole_z[row] - whole_y[row]
            for cell in range(__D__):
                whole_x[cell] = whole_x[cell] + pulls * whole_c[row * __D__ + cell]
        for pin in range(__N__):
            whole_x[6 + pin] = whole_x[6 + pin] + __RHO__ * __EASY__ * whole_z[__F__ + pin] - whole_y[__F__ + pin]
        for push in range(3 * __P__):
            whole_x[__F__ + push] = whole_x[__F__ + push] + __RHO__ * whole_z[__F__ + __N__ + push] - whole_y[__F__ + __N__ + push]
        for ahead in range(__D__):
            value = whole_x[ahead] / whole_k[ahead * __D__ + ahead]
            whole_x[ahead] = value
            for after in range(ahead + 1, __D__):
                whole_x[after] = whole_x[after] - whole_k[ahead * __D__ + after] * value
        for back in range(__D__):
            line = __D__ - 1 - back
            total = whole_x[line]
            for right in range(line + 1, __D__):
                total = total - whole_k[line * __D__ + right] * whole_x[right]
            whole_x[line] = total / whole_k[line * __D__ + line]
        worst = 0.0
        for limit in range(__F__):
            got = 0.0
            for by in range(__D__):
                got = got + whole_c[limit * __D__ + by] * whole_x[by]
            whole_r[limit] = got
            strict = __STRICT__ if limit < 6 else __RHO__
            mixed = 1.6 * got - 0.6 * whole_z[limit]
            kept = min(max(mixed + whole_y[limit] / strict, whole_low[limit]), whole_high[limit])
            whole_y[limit] = whole_y[limit] + strict * (mixed - kept)
            whole_z[limit] = kept
            worst = max(worst, abs(got - kept))
        for joint in range(__N__):
            slot = __F__ + joint
            easy = __RHO__ * __EASY__
            blend = 1.6 * whole_x[6 + joint] - 0.6 * whole_z[slot]
            bound = min(max(blend + whole_y[slot] / easy, whole_low[slot]), whole_high[slot])
            whole_y[slot] = whole_y[slot] + easy * (blend - bound)
            whole_z[slot] = bound
        for foothold in range(__P__):
            p = __F__ + __N__ + foothold * 3
            w = __F__ + foothold * 3
            m0 = 1.6 * whole_x[w] - 0.6 * whole_z[p]
            m1 = 1.6 * whole_x[w + 1] - 0.6 * whole_z[p + 1]
            m2 = 1.6 * whole_x[w + 2] - 0.6 * whole_z[p + 2]
            px = m0 + whole_y[p] / __RHO__
            py = m1 + whole_y[p + 1] / __RHO__
            pz = m2 + whole_y[p + 2] / __RHO__
            rad = (px * px + pz * pz + 0.0000000000000001) ** 0.5
            on_g = whole_grip[foothold]
            zero_c = 1.0 if py <= -grips * rad or on_g < 0.5 else 0.0
            in_c = 1.0 if rad <= grips * py and zero_c < 0.5 else 0.0
            ny = (py + grips * rad) / (1.0 + grips * grips)
            sc = grips * ny / rad
            z0 = 0.0 if zero_c > 0.5 else (px if in_c > 0.5 else px * sc)
            z1 = 0.0 if zero_c > 0.5 else (py if in_c > 0.5 else ny)
            z2 = 0.0 if zero_c > 0.5 else (pz if in_c > 0.5 else pz * sc)
            whole_y[p] = whole_y[p] + __RHO__ * (m0 - z0)
            whole_y[p + 1] = whole_y[p + 1] + __RHO__ * (m1 - z1)
            whole_y[p + 2] = whole_y[p + 2] + __RHO__ * (m2 - z2)
            whole_z[p] = z0
            whole_z[p + 1] = z1
            whole_z[p + 2] = z2
    whole_set[15] = worst
    for motor in range(__N__):
        f = 6 + motor
        held = load[f] + drag[motor] * v[f] + said[motor]
        asked = min(max(whole_r[f], whole_low[f]), whole_high[f]) / whole_said[f] + held
        m_tight = 0.35 * tension[motor] * min(firm[motor], 1.5) * stiffness[motor]
        m_damped = 0.30 * tension[motor] * min(soak[motor], 1.5) * damping[motor]
        stretch = min(max(target[motor] - q[motor], -0.05), 0.05)
        passive_m = min(max(m_tight * stretch - m_damped * v[f], -0.45 * peak[motor]), 0.45 * peak[motor])
        effort[motor] = asked - passive_m if whole_set[0] > 0.5 else 0.0
        whole_pull[motor] = asked
        known[motor] = asked - said[motor] if whole_set[0] > 0.5 else known[motor]
    whole_set[14] = 0.0
    return whole_set, whole_x, whole_r, whole_y, whole_z, whole_pull, effort, known
'''
KERNELS = {"wants": WANTS, "holds": HOLDS, "grips": GRIPS, "bounds": BOUNDS, "sums": SUMS, "solves": SOLVES}


def text(kernel):
    return KERNELS[kernel].replace("__ROWS__", str(ROWS)).replace("__D__", "(__F__ + 3 * __P__)").replace("__WHOLE_ROUNDS__", str(ROUNDS)).replace("__STRICT__", "40.0").replace("__RHO__", "0.5").replace("__EASY__", "0.02")


def spans(e):
    n, f, p = e["N"], e["F"], e["P3"]
    d, r = f+p, ROWS+p
    return {"whole_set": 17, "whole_kick": 4*e["P"], "whole_home": 18, "whole_feet": 32, "whole_grip": e["P"], "whole_unit": f, "whole_a": r*f, "whole_b": r, "whole_c": f*d, "whole_low": f+n, "whole_high": f+n, "whole_said": 2*f+2*n,
            "whole_diag": f, "whole_pull": n, "whole_k": d*d, "whole_g": d, "whole_x": d, "whole_r": f, "whole_y": f+n+p, "whole_z": f+n+p, "tension": n, "effort": n, "shaken": n}


def lay(s):
    s["whole_set"][:] = list(KNOBS.values())
    s["tension"][:] = 1.


def put(s, **knobs):
    """Set some of what the solve minds, by name."""
    for name, value in knobs.items():
        s["whole_set"][AT[name]] = value
