"""Any body, live: one compiled step for every creature there is.

The five kernels of native.py and six more, all laid out for the largest body of a group. A smaller one leaves the rest of the pins
and points idle: a spare pin turns nothing and weighs only its rotor, a spare point hangs where no floor is. So nothing is compiled again
for a new creature, and what runs is one row of flat numbers in and out:

    herd = live.Herd([anybody.load("dog.glb"), anybody.load("hen.glb")])
    dog = herd[0]; dog.shove(.4, 0.); dog.step()

`CONTROL` is the controller, `dynamics.Dynamics` on "intent", with no branch and no place it cannot be compiled; `SETTLE` ends the
tick. `Herd.wasm()` is the same LLVM as a WebAssembly module, for a page.
"""
from __future__ import annotations

import math
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import aware, counterweight, crouch, dynamics, law, mindful, native, nerves, instinct, resonance, righting, tranquil, tremor, whole, yoke
from .crouch import Crouch
from .aware import Pain, Stepping
from .tremor import Tremor
from .tranquil import Tranquil

FEEL = '''
def feel(body, com, mass, contact, contact_at, contact_radius, frame, pivot, turn, hips, contact_n, role, trunk, goal_share, stance, ghost_at, sense, spots, coms, ghosts):
    dt = sense[17]
    tall = sense[47]
    beat = sense[48]
    total = 0.0
    wx = 0.0
    wy = 0.0
    wz = 0.0
    inner = 0.0
    cx = 0.0
    cy = 0.0
    cz = 0.0
    for part in range(__M__):
        up = body[part]
        px = pivot[up * 3] + frame[up * 9] * com[part * 3] + frame[up * 9 + 1] * com[part * 3 + 1] + frame[up * 9 + 2] * com[part * 3 + 2]
        py = pivot[up * 3 + 1] + frame[up * 9 + 3] * com[part * 3] + frame[up * 9 + 4] * com[part * 3 + 1] + frame[up * 9 + 5] * com[part * 3 + 2]
        pz = pivot[up * 3 + 2] + frame[up * 9 + 6] * com[part * 3] + frame[up * 9 + 7] * com[part * 3 + 1] + frame[up * 9 + 8] * com[part * 3 + 2]
        coms[part * 3] = px
        coms[part * 3 + 1] = py
        coms[part * 3 + 2] = pz
        for ghost in range(4):
            g = part * 12 + ghost * 3
            for side in range(3):
                ghosts[g + side] = pivot[up * 3 + side] + frame[up * 9 + side * 3] * ghost_at[g] + frame[up * 9 + side * 3 + 1] * ghost_at[g + 1] + frame[up * 9 + side * 3 + 2] * ghost_at[g + 2]
        total = total + mass[part]
        wx = wx + mass[part] * px
        wy = wy + mass[part] * py
        wz = wz + mass[part] * pz
        core = mass[part] * trunk[part]
        inner = inner + core
        cx = cx + core * px
        cy = cy + core * py
        cz = cz + core * pz
    wx = wx / total
    wy = wy / total
    wz = wz / total
    felt = total / 60.0
    cx = cx / inner
    cz = cz / inner
    low = hips[1]
    for pin in range(__N__):
        low = min(low, pivot[pin * 3 + 4])
    borne = 0.0
    footed = 0.0
    ground = 1000000.0
    gx = 0.0
    gz = 0.0
    for point in range(__P__):
        at = contact[point]
        sx = pivot[at * 3] + frame[at * 9] * contact_at[point * 3] + frame[at * 9 + 1] * contact_at[point * 3 + 1] + frame[at * 9 + 2] * contact_at[point * 3 + 2]
        sy = pivot[at * 3 + 1] + frame[at * 9 + 3] * contact_at[point * 3] + frame[at * 9 + 4] * contact_at[point * 3 + 1] + frame[at * 9 + 5] * contact_at[point * 3 + 2] - contact_radius[point]
        sz = pivot[at * 3 + 2] + frame[at * 9 + 6] * contact_at[point * 3] + frame[at * 9 + 7] * contact_at[point * 3 + 1] + frame[at * 9 + 8] * contact_at[point * 3 + 2]
        spots[point * 3] = sx
        spots[point * 3 + 1] = sy
        spots[point * 3 + 2] = sz
        borne = borne + contact_n[point]
        footed = footed + contact_n[point] * role[point]
        ground = min(ground, sy) if contact_n[point] > felt else ground
        gx = gx + goal_share[point] * sx
        gz = gz + goal_share[point] * sz
    stands = 1.0 if footed >= felt and footed >= 0.6 * borne else 0.0
    yaw = (turn[2] * turn[2] + turn[8] * turn[8] + 0.000000000001) ** 0.5
    s = turn[2] / yaw
    c = turn[8] / yaw
    gx = gx + c * stance[0] + s * stance[2]
    gz = gz - s * stance[0] + c * stance[2]
    slow = min(1.0, dt / (__FEEL_S__ * beat))
    keep = stands * slow
    driftx = sense[12] + keep * ((wx - sense[15]) / dt - sense[12])
    drifty = sense[13] + keep * ((wy - sense[18]) / dt - sense[13])
    driftz = sense[14] + keep * ((wz - sense[16]) / dt - sense[14])
    sense[12] = driftx
    sense[13] = drifty
    sense[14] = driftz
    sense[15] = wx
    sense[16] = wz
    sense[18] = wy
    lx = wx - cx - c * stance[3] - s * stance[5] + __LEVER_LEAD_S__ * beat * driftx
    lz = wz - cz + s * stance[3] - c * stance[5] + __LEVER_LEAD_S__ * beat * driftz
    away = (lx * lx + lz * lz) ** 0.5
    rise = max(wy - low, 0.3 * tall)
    pull = __LEVER_GAIN__ * away / (away + __EASE_M__ * tall) / rise
    sense[34] = stands
    sense[37] = pull * lz
    sense[38] = -pull * lx
    sense[39] = gx
    sense[40] = gz
    sense[41] = ground
    sense[42] = s
    sense[43] = c
    sense[44] = total * __G__
    return sense, spots, coms, ghosts
'''

BEARING = '''
def bearing(frame, stance, sense):
    dt = sense[17]
    s = sense[42]
    c = sense[43]
    stands = sense[34]
    beat = sense[48]
    keep = stands * min(1.0, dt / (__FEEL_S__ * beat))
    for which in range(2):
        up = stance[which + 6]
        b = which * 9 + 8
        for row in range(3):
            a0 = stance[b + row]
            a1 = stance[b + 3 + row]
            a2 = stance[b + 6 + row]
            sense[19 + row] = c * a0 + s * a2
            sense[22 + row] = a1
            sense[25 + row] = c * a2 - s * a0
        t00 = sense[19] * frame[up * 9] + sense[20] * frame[up * 9 + 1] + sense[21] * frame[up * 9 + 2]
        t01 = sense[19] * frame[up * 9 + 3] + sense[20] * frame[up * 9 + 4] + sense[21] * frame[up * 9 + 5]
        t02 = sense[19] * frame[up * 9 + 6] + sense[20] * frame[up * 9 + 7] + sense[21] * frame[up * 9 + 8]
        t10 = sense[22] * frame[up * 9] + sense[23] * frame[up * 9 + 1] + sense[24] * frame[up * 9 + 2]
        t11 = sense[22] * frame[up * 9 + 3] + sense[23] * frame[up * 9 + 4] + sense[24] * frame[up * 9 + 5]
        t12 = sense[22] * frame[up * 9 + 6] + sense[23] * frame[up * 9 + 7] + sense[24] * frame[up * 9 + 8]
        t20 = sense[25] * frame[up * 9] + sense[26] * frame[up * 9 + 1] + sense[27] * frame[up * 9 + 2]
        t21 = sense[25] * frame[up * 9 + 3] + sense[26] * frame[up * 9 + 4] + sense[27] * frame[up * 9 + 5]
        t22 = sense[25] * frame[up * 9 + 6] + sense[26] * frame[up * 9 + 7] + sense[27] * frame[up * 9 + 8]
        half = 1.0 / max(1.0 + t00 + t11 + t22, 0.05)
        hx = half * (t21 - t12)
        hy = half * (t02 - t20)
        hz = half * (t10 - t01)
        long = 2.0 / (1.0 + 0.28 * (hx * hx + hy * hy + hz * hz))
        nx = long * hx
        ny = long * hy
        nz = long * hz
        o = which * 6
        rx = sense[o + 3] + keep * ((nx - sense[o]) / dt - sense[o + 3])
        ry = sense[o + 4] + keep * ((ny - sense[o + 1]) / dt - sense[o + 4])
        rz = sense[o + 5] + keep * ((nz - sense[o + 2]) / dt - sense[o + 5])
        sense[o] = stands * nx + (1.0 - stands) * sense[o]
        sense[o + 1] = stands * ny + (1.0 - stands) * sense[o + 1]
        sense[o + 2] = stands * nz + (1.0 - stands) * sense[o + 2]
        sense[o + 3] = rx
        sense[o + 4] = ry
        sense[o + 5] = rz
        ex = nx + __UPRIGHT_LEAD_S__ * beat * rx
        ey = ny + __UPRIGHT_LEAD_S__ * beat * ry
        ez = nz + __UPRIGHT_LEAD_S__ * beat * rz
        far = (ex * ex + ey * ey + ez * ez) ** 0.5
        ease = far / (far + __EASE_RAD__)
        sense[28 + which * 3] = ex * ease
        sense[29 + which * 3] = ey * ease
        sense[30 + which * 3] = ez * ease
    return sense
'''

SHARE = '''
def share(sense, spots, pushes):
    tall = sense[47]
    inch = 10.0 / tall
    ground = sense[41]
    gx = sense[39]
    gz = sense[40]
    wx = sense[15]
    wy = sense[18]
    wz = sense[16]
    driftx = sense[12]
    driftz = sense[14]
    count = 0.0
    level = 0.0
    for near in range(__P__):
        inside = 1.0 if spots[near * 3 + 1] < ground + __NEAR__ * tall else 0.0
        pushes[near * 2 + 1] = inside
        count = count + inside
        level = level + inside * spots[near * 3 + 1]
    count = max(count, 1.0)
    level = level / count
    rise = max(wy - level, 0.3 * tall)
    fall = (rise / __G__) ** 0.5
    aimx = gx + __CATCH__ * (wx - gx) + __CHASE__ * driftx * fall
    aimz = gz + __CATCH__ * (wz - gz) + __CHASE__ * driftz * fall
    wide = 1.0
    for reach in range(__P__):
        ox = (spots[reach * 3] - aimx) * inch
        oz = (spots[reach * 3 + 2] - aimz) * inch
        wide = wide + pushes[reach * 2 + 1] * (ox * ox + oz * oz)
        pushes[reach * 2] = pushes[reach * 2 + 1] / count
    pace = 0.5 / wide
    for turnround in range(__SHARE_ROUNDS__):
        missx = 0.0
        missz = 0.0
        for miss in range(__P__):
            missx = missx + pushes[miss * 2] * (spots[miss * 3] - aimx) * inch
            missz = missz + pushes[miss * 2] * (spots[miss * 3 + 2] - aimz) * inch
        summed = 0.000000000001
        for fix in range(__P__):
            on = pushes[fix * 2 + 1]
            moved = pushes[fix * 2] - pace * ((spots[fix * 3] - aimx) * inch * missx + (spots[fix * 3 + 2] - aimz) * inch * missz) - pace * 0.01 * (pushes[fix * 2] - on / count)
            moved = max(moved, 0.0) * on
            pushes[fix * 2] = moved
            summed = summed + moved
        for whole in range(__P__):
            pushes[whole * 2] = pushes[whole * 2] / summed
    bearx = 0.0
    bearz = 0.0
    for bears in range(__P__):
        bearx = bearx + pushes[bears * 2] * spots[bears * 3]
        bearz = bearz + pushes[bears * 2] * spots[bears * 3 + 2]
    leanx = (wx - bearx) / rise
    leanz = (wz - bearz) / rise
    sense[35] = bearx
    sense[36] = bearz
    sense[45] = leanx
    sense[46] = leanz
    return sense, pushes
'''

OWE = '''
def owe(mass, carries, contact_carries, free_axis, free_pivot, stiffness, answers, rights, sense, spots, coms, pushes, sway):
    stands = sense[34]
    ax = __UPRIGHT_GAIN__ * sense[28] + sense[37]
    ay = __UPRIGHT_GAIN__ * sense[29]
    az = __UPRIGHT_GAIN__ * sense[30] + sense[38]
    leanx = sense[45]
    leanz = sense[46]
    weight = sense[44]
    for motor in range(__N__):
        place = 6 + motor
        ux = free_axis[place * 3]
        uy = free_axis[place * 3 + 1]
        uz = free_axis[place * 3 + 2]
        qx = free_pivot[place * 3]
        qy = free_pivot[place * 3 + 1]
        qz = free_pivot[place * 3 + 2]
        owes = 0.0
        for load in range(__M__):
            down = carries[load * __F__ + place] * mass[load] * __G__
            owes = owes + down * (uz * (coms[load * 3] - qx) - ux * (coms[load * 3 + 2] - qz))
        for under in range(__P__):
            force = contact_carries[under * __F__ + place] * pushes[under * 2] * weight
            dx = spots[under * 3] - qx
            dy = spots[under * 3 + 1] - qy
            dz = spots[under * 3 + 2] - qz
            owes = owes - force * (ux * (dy * leanz - dz) + uy * (dz * leanx - dx * leanz) + uz * (dx - dy * leanx))
        upright = answers[motor] * (ux * ax + uy * ay + uz * az) + __HEAD_GAIN__ * rights[motor] * (ux * sense[31] + uy * sense[32] + uz * sense[33])
        upright = max(-__EFFORT_MOST__, min(__EFFORT_MOST__, upright))
        effort = upright + owes / stiffness[motor]
        sway[motor] = stands * max(-__EFFORT_MOST__, min(__EFFORT_MOST__, effort))
    return sway
'''

SETTLE = '''
def settle(after, step, v, hips, turn, q, setpoint, target, slew, swing):
    dt = step[0]
    for free in range(__F__):
        v[free] = after[free]
    for side in range(3):
        hips[side] = hips[side] + dt * after[side]
    for pin in range(__N__):
        q[pin] = q[pin] + dt * after[6 + pin]
        most = slew[pin] * dt
        setpoint[pin] = setpoint[pin] + max(-most, min(most, target[pin] - setpoint[pin]))
    x = 0.5 * dt * after[3]
    y = 0.5 * dt * after[4]
    z = 0.5 * dt * after[5]
    k = 2.0 / (1.0 + x * x + y * y + z * z)
    for column in range(3):
        a = turn[column]
        b = turn[column + 3]
        c = turn[column + 6]
        d = y * c - z * b
        e = z * a - x * c
        f = x * b - y * a
        swing[column] = a + k * (d + y * f - z * e)
        swing[column + 3] = b + k * (e + z * d - x * f)
        swing[column + 6] = c + k * (f + x * e - y * d)
    long = (swing[0] * swing[0] + swing[1] * swing[1] + swing[2] * swing[2]) ** 0.5
    a0 = swing[0] / long
    a1 = swing[1] / long
    a2 = swing[2] / long
    along = a0 * swing[3] + a1 * swing[4] + a2 * swing[5]
    b0 = swing[3] - along * a0
    b1 = swing[4] - along * a1
    b2 = swing[5] - along * a2
    wide = (b0 * b0 + b1 * b1 + b2 * b2) ** 0.5
    b0 = b0 / wide
    b1 = b1 / wide
    b2 = b2 / wide
    turn[0] = a0
    turn[1] = a1
    turn[2] = a2
    turn[3] = b0
    turn[4] = b1
    turn[5] = b2
    turn[6] = a1 * b2 - a2 * b1
    turn[7] = a2 * b0 - a0 * b2
    turn[8] = a0 * b1 - a1 * b0
    return v, hips, turn, q, setpoint
'''
CHOOSE = '''
def choose(frame, pivot, every, every_at, every_radius, every_carries, every_role, every_share, every_n, heights, picked, contact, contact_at, contact_radius, contact_carries, role, goal_share, contact_n):
    for point in range(__A__):
        at = every[point]
        heights[point] = pivot[at * 3 + 1] + frame[at * 9 + 3] * every_at[point * 3] + frame[at * 9 + 4] * every_at[point * 3 + 1] + frame[at * 9 + 5] * every_at[point * 3 + 2] - every_radius[point]
        every_n[point] = 0.0
    for told in range(__P__):
        was = picked[told]
        every_n[was] = contact_n[told]
    for slot in range(__P__):
        low = 10000000.0
        which = 0.0
        for look in range(__A__):
            under = heights[look] < low
            which = look * 1.0 if under else which
            low = heights[look] if under else low
        picked[slot] = which
        this = picked[slot]
        heights[this] = 100000000.0
        contact[slot] = every[this]
        contact_radius[slot] = every_radius[this]
        role[slot] = every_role[this]
        goal_share[slot] = every_share[this]
        contact_n[slot] = every_n[this]
        for side in range(3):
            contact_at[slot * 3 + side] = every_at[this * 3 + side]
        for free in range(__F__):
            contact_carries[slot * __F__ + free] = every_carries[this * __F__ + free]
    return every_n, picked, contact, contact_at, contact_radius, contact_carries, role, goal_share, contact_n
'''
SAID = {name: getattr(dynamics, name) for name in ("FEEL_S", "UPRIGHT_LEAD_S", "EASE_RAD", "LEVER_LEAD_S", "LEVER_GAIN", "EASE_M", "UPRIGHT_GAIN", "HEAD_GAIN", "EFFORT_MOST")}
SAID.update(NEAR=righting.NEAR, CATCH=righting.CATCH, CHASE=righting.CHASE, SHARE_ROUNDS=righting.ROUNDS, G=law.GRAVITY)
CONTROL = {"choose": CHOOSE, "feel": FEEL, "bearing": BEARING, "share": SHARE, "owe": OWE}
for name, value in SAID.items():
    CONTROL = {kernel: text.replace(f"__{name}__", str(value)) for kernel, text in CONTROL.items()}
AWARE = {k: v.replace("__N1__", "(__N__ + 1)").replace("__RAYS__", str(aware.RAYS)).replace("__FEET__", str(aware.FEET)).replace("__CORD__", str(aware.CORD)).replace("__REACH__", str(aware.REACH))
         .replace("__DROP__", str(crouch.DROP)).replace("__G__", str(law.GRAVITY)) for k, v in {**aware.KERNELS, **mindful.KERNELS, **{k: whole.text(k) for k in whole.KERNELS}, **{k: instinct.text(k) for k in instinct.KERNELS}, "yoke": yoke.YOKE}.items()}
native.KERNELS.update(**CONTROL, **AWARE, settle=SETTLE)
#: a tick, in order; which points are lowest is looked at, and the controller speaks, on the first of every pair
ORDER = ("motion", "yoke", *CONTROL, "see", "recall", "heed", "tremble", "ease", "footing", "past", "bout", "goals", "goals:shift", "decide:shift", "decide", "plan:shift", "plan", "leg:shift", "reach:shift", "carry:shift", "leg", "reach", "carry", "poise", "masses", "wants", "holds", "grips", "bounds", "launch", "sums", "solves", "drives", "touch", "contact", "settle", "hurt", "rest", "lead")
#: room for every creature on the tree
ROOM = {"pins": 72, "bodies": 28, "points": 20, "every": 40}
PAIRED = ("yoke", *CONTROL, "see", "recall", "heed", "tremble", "ease", "footing", "past", "bout", "launch", *(k for k in ORDER if k.split(":")[0] in ("goals", "decide", "plan", "leg", "reach", "carry", *whole.KERNELS)))


def spans(e):
    n, m, p, a = e["N"], e["M"], e["P"], e["A"]
    return {**native.spans(e), **aware.spans(e), **mindful.spans(e), **whole.spans(e), **instinct.spans(e), **yoke.SPANS, "role": p, "answers": n, "rights": n, "trunk": m, "goal_share": p, "stance": 26, "sense": 49, "spots": 3*p, "coms": 3*m, "ghosts": 12*m, "ghost_at": 12*m, "pushes": 2*p, "sway": n,
            "setpoint": n, "target": n, "slew": n, "swing": 9, "every": a, "every_at": 3*a, "every_radius": a, "every_carries": a*e["F"], "every_role": a, "every_share": a, "every_n": a, "heights": a, "picked": p}


native.SPANS.update({kernel: spans for kernel in (*CONTROL, *AWARE, "settle")})


def extents(room=ROOM):
    return {**native.extents(room["pins"], room["bodies"], room["points"]), "A": room["every"]}


def laid(body, e):
    """A body's constants and first state, laid into the group's room: {span: values}."""
    d = body.dynamics()
    n, m, p, f = len(d.pins), len(d.bodies), len(d.contact_body), e["F"]
    if n > e["N"] or m > e["M"] or p > e["A"]:
        raise ValueError(f"{n} pins, {m} parts and {p} points do not fit in {e['N']}, {e['M']} and {e['A']}")
    s = {name: np.zeros(size) for name, size in spans(e).items()}
    k = {name: np.asarray(v) for name, v in d.constants.items()}
    for name in ("axis", "offset", "com", "tensor", "mass", "lower", "upper", "peak", "top_speed", "rotor", "drag", "stiffness", "damping", "stop"):
        s[name][:k[name].size] = k[name].ravel()
    s["axis"][3*n::3] = 1.                                          # the idle: pins that carry nothing, points above nothing
    for name in ("peak", "top_speed", "rotor", "drag", "stiffness", "damping", "stop"):
        s[name][n:] = 1.
    s["lower"][n:], s["upper"][n:] = -1., 1.
    s["before"][:n], s["body"][:m], s["every"][:p] = d.plan["before"], d.plan["body"], d.plan["contact"]
    s["every_at"][:3*p], s["every_radius"][:p], s["every_radius"][p:] = k["touch"].ravel(), k["touch_radius"], -1e4
    for name, table in (("carries", k["carries"]), ("every_carries", k["touch_carries"])):
        rows = s[name].reshape(-1, f)
        rows[:len(table), :6], rows[:len(table), 6:6+n] = 1., table
    s["free_slide"][[0, 4, 8]] = 1.
    s["step"][:] = d.sample/2, 1., k["friction"], d.heavy, d.tall
    s["sense"][47:] = d.tall, d.beat
    s["ghost_at"][:12*m] = resonance.ghosts(d.mass, d.com, d.tensor).ravel()
    for name, nowhere in (("height", -1e6), ("x0", 1.), ("x1", -1.), ("z0", 1.), ("z1", -1.)):
        s[name][:] = nowhere
        s[name][0] = np.asarray(d._surfaces()[name])[0]
    # what every part is for
    last, carrier = [0]*len(d.skeleton.bones), list(range(len(d.skeleton.bones)))
    for c, bone in enumerate(d.pin_bone):
        last[bone] = c+1
    for i, up in enumerate(d.skeleton.parent):
        if not last[i] and up >= 0:
            last[i], carrier[i] = last[up], carrier[up]
    column = {pin: c for c, pin in enumerate(d.pins)}
    for foot, (*_, row) in enumerate(d.feet):
        s["every_role"][row] = 1.
        if foot in d.standing:
            s["every_share"][row] = 1/len(row)/len(d.standing)
    for pin in d.waist:
        s["answers"][column[pin]] = .5
    for foot in d.standing:
        for pin in d.hips[foot]:
            s["answers"][column[pin]] = -.5
    for pin in d.neck:
        s["answers"][column[pin]], s["rights"][column[pin]] = 0., .5
    s["trunk"][d.trunk] = 1.
    s["stance"][:3], s["stance"][3:6] = d.stance, d.lever_asked
    s["stance"][6:8] = last[d.chest], last[d.head]
    s["stance"][8:17], s["stance"][17:26] = d.bearing[d.chest].ravel(), d.bearing[d.head].ravel()
    x, y, z = d.center_of_mass()
    s["sense"][[15, 16, 18]], s["sense"][17] = (x, z, y), d.sample
    s["hips"][:], s["turn"][:] = d.root, d.turn.ravel()
    s["q"][:n] = s["setpoint"][:n] = s["target"][:n] = d.angles[d.pins]
    s["slew"][:n] = .8*d.skeleton.rate[d.pins]
    aware.lay(s, body, e, last, carrier)
    whole.lay(s)
    yoke.lay(s, d, last, carrier, e)
    instinct.lay(s, d, last, carrier, (s["every_role"] @ s["every_carries"].reshape(e["A"], -1)[:, 6:]) > 0)
    return s, last, carrier


#: what a chip is given anew each time, and where in a creature's own numbers that is: {chip: {its input: (span, from where)}}
GIVEN = {"settle": {"hist": ("hist", 0), "axes": ("calm_axes", 0), "pins_at": ("calm_pins", 0), "nodes_at": ("ghosts", 0), "spots": ("spots", 0), "root": ("hips", 0), "spot_carries": ("calm_carries", 0), "load": ("calm_load", 0), "stiffness": ("calm_stiff", 0), "damping": ("calm_damp", 0)},
         "needs": {"hist": ("hist", 0), "load": ("calm_load", 0)}, "mind": {"x": ("mind_x", 0)}}
WATCHES = {span for chip in GIVEN.values() for span, _ in chip.values()} | {"calm_out", "mind_out"}
#: a page's buttons, and the numbers each sets: {button: [(span, which, its value when on, or one a level)]}
DIALS = {"settle": [("calm_set", 0, 1.)], "swing": [("whole_set", whole.AT["swing"], 1.)], "ease": [("ease_set", 0, .6)], "brace": [("ease_set", 1, 1.), ("ease_set", 3, 1.)], "step": [("stride", 0, 1.), ("shift", 0, 1.), ("leap", 0, 1.)],
         "yoke": [("yoke", 0, 1.)], "lets": [("adrift", 0, aware.LETS)], "tremor": [("shake_set", 0, tremor.LEVELS), ("shake_set", 1, {n: float(n == "severe") for n in tremor.LEVELS})], "mind": []}
#: what `resonance.needing` is given
NEEDS = ("cos_now", "sin_now", "cos_before", "sin_before", "turn_cos", "turn_sin", "gain", "turn", "bins", "rate", "hist", "load", "to_needs")


#: every law's say at every joint is multiplied by `Live.scale[law]`, one number a joint. All 1 to start with: what they ought to be
#: is not ours to guess. They are parameters: training sets them and they stay put while it runs.
LAWS = "balance", "settle", "swing", "slack", "brace", "yields", "crouch", "indifference"


class Calm:
    """What settles a creature's shake (resonance.settling), on the spans of its step: one chip for every creature."""

    def __init__(self, one, e, hz):
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution
        s, n, m, p = one.spans, e["N"], 4*e["M"], e["P"]
        self.s, self.felt, self.scale = s, s["step"][3], one.scale
        self.hist, self.torque, self.known = s["hist"].reshape(instinct.ROWS, -1), s["said"], s["known"]      # what it says at each pin now, and what the drives were told in all
        pins = lambda name, width: s[name].reshape(-1, width)[6:]
        self.k = {**resonance.tables(m, n), **resonance.scales(s["step"][3:], hz), "ones_n": np.ones((1, n)), "ones_6": np.ones((1, 6)), "carries": np.repeat(s["carries"].reshape(e["M"], -1)[:, 6:], 4, 0),
                  "mass": np.repeat(s["mass"], 4)[:, None]/4, "rotor": s["rotor"][None].copy(), "most": resonance.STRENGTH*s["peak"][None],
                  # these are the creature's own numbers, kept by `instinct.recall`
                  "hist": self.hist, "axes": s["calm_axes"].reshape(n, 3), "pins_at": s["calm_pins"].reshape(n, 3), "nodes_at": s["ghosts"].reshape(m, 3), "spots": s["spots"].reshape(p, 3), "root": s["hips"][None],
                  "spot_carries": s["calm_carries"].reshape(p, n), "load": s["calm_load"][:, None],
                  "stiffness": s["calm_stiff"][None], "damping": s["calm_damp"][None]}                               # the sum has no springs to allow for
        self.look = lambda: {"axes": pins("free_axis", 3), "pins_at": pins("free_pivot", 3), "nodes_at": s["ghosts"].reshape(m, 3), "spots": s["spots"].reshape(p, 3),
                             "root": s["hips"][None], "spot_carries": s["contact_carries"].reshape(p, -1)[:, 6:], "load": np.maximum(s["contact_n"], 0.)[:, None]}
        for kernel in ("motion", "choose", "feel"):                     # one look at it standing
            one.herd.run(kernel, s)
        for name, value in self.look().items():
            self.k[name][:] = value
        self.k["load"][:], self.k["stiffness"][:], self.k["damping"][:] = 1/p, s["stiffness"], s["damping"]
        made = self.made = resonance.chip({k: v for k, v in self.k.items() if k != "hist"}, {"hist": self.hist, "load": self.k["load"]})
        self.run = prepare_artifact_execution(made.artifact, {i: self.k[name] for name, i in made.input_value_ids.items()})
        self.out = made.output_value_ids[0]

    def needs(self):
        """(resonance.needing as a chip, what it is given)."""
        n, m = len(self.torque), len(self.k["mass"])
        pick = np.concatenate([np.kron(np.eye(3*m//4), np.ones((4, 1)))*np.tile(self.k["mass"], (3, 1)), np.zeros((3*n, 3*m//4))])
        k = {**{name: self.k[name] for name in (*resonance.tables(m, n), "rate", "hist", "load")}, "to_needs": pick}
        k = {name: v for name, v in k.items() if name in NEEDS}
        return resonance.chip({name: v for name, v in k.items() if name not in ("hist", "load")}, {"hist": k["hist"], "load": k["load"]}, resonance.needing), k

    @property
    def on(self):
        return self.s["calm_set"][0] > .5

    @on.setter
    def on(self, x):
        self.s["calm_set"][0] = x

    def say(self):
        """What settles it, when it has seen enough and stands."""
        if self.s["calm_set"][2] > .5:
            self.s["calm_out"][:] = self.run.run().buffers[self.out].ravel()


class Swing:
    """What turns a creature back when the ground cannot (counterweight.swinging), on the same spans: one chip for all."""

    def __init__(self, one, e, hz, *, tensors="compiled"):
        self.s, self.on, self.calm, self.scale = one.spans, True, one.calm, one.scale
        s, n, m, p = one.spans, e["N"], e["M"], e["P"]
        self.torque, self.state = np.zeros(n), {"away": np.zeros((1, n)), "going": np.zeros((1, n))}
        row = lambda name: s[name][None]
        shared = {name: self.calm.k[name] for name in ("axes", "pins_at", "spots", "root", "spot_carries", "load", "rotor", "stiffness", "damping", "size", "snag")}
        self.k = {**counterweight.tables(n, m), **shared, **self.state, "carries": s["carries"].reshape(m, -1)[:, 6:].copy(), "mass": s["mass"][:, None].copy(), "catches": ((s["every_role"] @ s["every_carries"].reshape(e["A"], -1)[:, 6:]) > 0)[None].astype(float), "peak": row("peak"), "quick": row("top_speed"), "step": np.full((1, 1), 1/hz), "nodes_at": np.zeros((m, 3)),
                  "cost": np.full((1, 1), counterweight.COST), "near": np.ones((p, 1)), "goal": np.zeros((1, 2)), "low": np.zeros((1, n)), "high": np.zeros((1, n)), "part_turn": np.zeros((6+n, 3*m)), "part_spin": np.zeros((6+n, 3*m)), "hips": np.zeros((1, 6)), "rates": np.zeros((1, n))}
        room = lambda: counterweight.ROOM*np.stack([np.minimum(s["lower"]-s["target"], 0.), np.maximum(s["upper"]-s["target"], 0.)])
        self.look = lambda: {**self.calm.look(), "nodes_at": s["coms"].reshape(m, 3), "near": s["pushes"].reshape(p, 2)[:, 1:], "goal": s["sense"][None, 39:41],
                             "low": room()[:1], "high": room()[1:], "part_turn": s["jw"].reshape(6+n, -1), "part_spin": s["ww"].reshape(6+n, -1), "hips": s["v"][None, :6], "rates": s["v"][None, 6:6+n]}
        self.see()
        self.k["near"][:], self.k["load"][:] = 1., 1/p
        self.k = {name: np.ascontiguousarray(v, float) for name, v in self.k.items()}
        self.state = {name: self.k[name] for name in self.state}
        if tensors != "compiled":
            self.run = lambda: counterweight.eager(**self.k)
            return
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution
        made = self.made = resonance.chip(self.k, {"load": self.k["load"]}, counterweight.swinging, counterweight.vary)
        run, out = prepare_artifact_execution(made.artifact, {i: self.k[name] for name, i in made.input_value_ids.items()}), made.output_value_ids[0]
        self.run = lambda: run.run().buffers[out]

    def see(self):
        for name, value in self.look().items():
            self.k[name][:] = value

    def watch(self):
        """After the controller has spoken: add what swings its free limbs, and note how far they are out."""
        s, sense = self.s, self.s["sense"]
        self.torque = 0.*self.torque
        moved = abs(sense[[12, 14]]).max() > counterweight.STILL*sense[48] or abs(sense[[15, 16]]-sense[[39, 40]]).max() > counterweight.STILL*sense[47]
        if not (self.on and sense[34]) or not (moved or abs(self.state["away"]).max() > counterweight.HOME):
            for value in self.state.values():
                value *= .9
            return
        self.see()
        self.k["load"] /= max(self.k["load"].sum(), self.calm.felt)
        self.torque, away, going = np.asarray(self.run()).reshape(3, -1).copy()
        self.torque *= self.scale["swing"]
        self.state["away"][:], self.state["going"][:] = away, going
        self.calm.known += self.torque                   # the shake it leaves is not a tremor
        s["sway"] += self.torque/s["stiffness"]


class Live:
    """One creature of a herd, standing."""

    def __init__(self, herd, body):
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution
        self.herd = herd
        self.body = body
        self.ticks, self.shaking = 0, 0.               # shaking: what its drives do that it does not know of (rad)
        self.spans, self.last, self.carrier = laid(body, herd.extents)
        self.dt, self.tall = self.spans["step"][[0, 4]]                         # (s), and how high its weight stands (m)
        self.scale = {**{law: self.spans["scale_"+law] for law in instinct.SCALES}, "swing": np.ones(len(self.spans["sway"])), "indifference": self.spans["let_go"]}
        self.calm = Calm(self, herd.extents, .5/self.dt)
        self.swing = Swing(self, herd.extents, .5/self.dt)
        self.crouch = Crouch(self)                     # `crouch.strength` 1 bends its knees and puts its arms out at any trouble
        self.tremor = Tremor(self)                     # `tremor.level`: off, normal, tired or severe
        self.ease = Tranquil(self)                     # `ease.strength` 0 leaves every drive as stiff as it was built
        self.stepping = Stepping(self)                 # `stepping.strength` 1 puts a foot where the weight is falling
        self.pain = Pain(self)                         # what every joint suffers
        self.cord = False                              # a robot's: `cord` True hangs it from the base of the skull, plugged into the floor
        self.summed = True                             # one sum of forces for everything (whole.py); a network that drives speaks to the springs instead
        self.known = None                              # the network it has learned (`learn`), heard or not
        self.mind = None                               # nerves.Mind: a network that says the effort in place of the laws
        self.laws = np.zeros(len(self.spans["sway"]))  # what the laws said last, whoever was heard (rad)
        self.runs = {}
        for kernel in ORDER:
            ids, artifact = herd.kernels[kernel.split(":")[0]]
            feeds = {ids[name]: self.spans[aware.BOUND.get(kernel, {}).get(name, name)] for name in native.parameters(native.source(kernel.split(":")[0], herd.extents)) if ids.get(name) in artifact.buffer_order}
            run = prepare_artifact_execution(artifact, feeds)
            if any(not np.shares_memory(run.buffers[i], v) for i, v in feeds.items()):
                raise RuntimeError(f"{kernel}: a span was copied, not shared")
            self.runs[kernel] = run

    @classmethod
    def blank(cls, herd):
        """A creature with zeroed spans bound to `herd`'s compiled LLVM kernels, for stateless row execution (`creature.row`)."""
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution
        self = cls.__new__(cls)
        self.herd = herd
        self.body = None
        self.ticks, self.shaking = 0, 0.
        self.spans = {name: np.zeros(size) for name, size in spans(herd.extents).items()}
        self.last, self.carrier = [], []
        self.dt, self.tall = 1/240, 1.
        self.scale = {**{law: self.spans["scale_"+law] for law in instinct.SCALES}, "swing": np.ones(len(self.spans["sway"])), "indifference": self.spans["let_go"]}
        self.calm = None
        self.swing = None
        self.crouch = Crouch(self)
        self.tremor = Tremor(self)
        self.ease = Tranquil(self)
        self.stepping = Stepping(self)
        self.pain = Pain(self)
        self.cord = False
        self.summed = True
        self.known = None
        self.mind = None
        self.laws = np.zeros(len(self.spans["sway"]))
        self.runs = {}
        for kernel in ORDER:
            ids, artifact = herd.kernels[kernel.split(":")[0]]
            feeds = {ids[name]: self.spans[aware.BOUND.get(kernel, {}).get(name, name)] for name in native.parameters(native.source(kernel.split(":")[0], herd.extents)) if ids.get(name) in artifact.buffer_order}
            run = prepare_artifact_execution(artifact, feeds)
            if any(not np.shares_memory(run.buffers[i], v) for i, v in feeds.items()):
                raise RuntimeError(f"{kernel}: a span was copied, not shared")
            self.runs[kernel] = run
        return self

    def tick(self):
        """`dt` seconds: 1/240 s for a body whose weight stands 1 m up, less for a smaller one, as the root of its height."""
        s = self.spans
        shaken = np.any(self.shaking)
        summed = self.summed and not self.mind
        whole.put(s, on=float(summed), swing=float(bool(self.swing.on)) if self.swing is not None else 1.0)
        for kernel in ORDER:
            if kernel in PAIRED and self.ticks % 2:
                continue
            if kernel == "lead" and not self.cord:
                continue
            if kernel == "heed" and self.calm is not None:
                self.calm.say()
            if kernel == "tremble" and not self.summed and self.swing is not None:  # in the sum a counterweight needs no law of its own
                self.swing.watch()
            if kernel == "poise" and not self.ticks % 2:
                self.laws[:] = s["sway"]
                if self.mind:
                    s["sway"][:] = self.mind.say(self.laws)
                    s["known"] += (s["sway"]-self.laws)*s["stiffness"]
            if kernel == "drives" and shaken:
                s["shaken"] += self.shaking*s["stiffness"]
            self.runs[kernel].run()
        if shaken:
            s["shaken"] -= self.shaking*s["stiffness"]
        self.ticks += 1
        if self.mind:
            self.mind.watch()

    def fresh(self):
        """Its numbers as it was first stood up, with what it has learned."""
        s = laid(self.body, self.herd.extents)[0]
        if self.known is not None:
            for name in mindful.OWN:
                s[name][:] = self.spans[name]
            s["mind_set"][0] = 0.
        return s

    def learn(self, weights):
        """Give it a network of its own, for `mind` or for a page to put in charge."""
        self.known = mindful.lay(self, weights)

    def step(self, seconds=1/120):
        for _ in range(round(seconds/self.dt)):
            self.tick()

    def shove(self, x, z):
        """Set it moving (m/s). What a body withstands goes as the root of its height: `one.tall**.5`."""
        self.spans["v"][[0, 2]] += x, z

    def pose(self):
        """(turns, places) of every bone."""
        s, heads = self.spans, self.body.skeleton.heads
        turns = s["frame"].reshape(-1, 3, 3)[self.last]
        return turns, s["pivot"].reshape(-1, 3)[self.last]+np.einsum("bij,bj->bi", turns, heads-heads[self.carrier])


def _few(a):
    return [round(float(x), 12) for x in a]


def _drawn(rig):
    """A rig for the page: places in 1/32000 of its size, the bones and colour of each, its faces, and for a skin its weights."""
    import base64
    import zlib
    prims = [p for m in rig.meshes for p in m.primitives]
    size = float(max(np.abs(p.positions).max() for p in prims))
    first = np.cumsum([0]+[len(p.positions) for p in prims])
    text = lambda a, kind: base64.b64encode(zlib.compress(np.asarray(a, kind).tobytes(), 9)).decode()
    ink = lambda p: np.rint(255*np.array(rig.materials[p.material]["pbrMetallicRoughness"].get("baseColorFactor", (.7, .7, .7, 1.))[:3])**(1/2.2))
    weights = np.concatenate([p.weights for p in prims])
    soft = {} if (weights[:, 0] > .999).all() else {"w": text(np.rint(255*weights), "u1")}
    joints = np.concatenate([p.joints for p in prims])
    return {"size": size, "names": [b[0] for b in rig.bones], "p": text(np.concatenate([np.rint(p.positions/size*32000) for p in prims]), "<i2"),
            "f": text(np.concatenate([p.faces+k for p, k in zip(prims, first)]), "<u2" if first[-1] < 65536 else "<u4"), "wide": bool(first[-1] >= 65536),
            "j": text(joints if soft else joints[:, 0], "u1"), "c": text(np.concatenate([np.tile(ink(p), (len(p.positions), 1)) for p in prims]), "u1"), **soft}


#: 64 bits by 64 bits into 128: the compiler asks for it when it folds a loop's index sums, and this machine has no library
WIDE = '''
typedef unsigned long long u; typedef unsigned __int128 uu;
uu __multi3(uu a, uu b) {
    u al = (u)a, ah = (u)(a >> 64), bl = (u)b, bh = (u)(b >> 64), low = 0xffffffffull;
    u x = (al & low) * (bl & low), y = (al >> 32) * (bl & low) + (x >> 32), z = (al & low) * (bl >> 32) + (y & low);
    return ((uu)((al >> 32) * (bl >> 32) + (y >> 32) + (z >> 32) + al * bh + ah * bl) << 64) | (z << 32) | (x & low);
}
'''


class Herd(list):
    def __init__(self, bodies, room=ROOM):
        law.turing()
        self.extents = extents(room)
        self.kernels = native.kernels(self.extents, tuple(dict.fromkeys(k.split(":")[0] for k in (*ORDER, *mindful.KERNELS))))
        super().__init__(Live(self, b) for b in bodies)

    def run(self, kernel, spans):
        """One kernel, once, on these spans."""
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution
        ids, artifact = self.kernels[kernel]
        prepare_artifact_execution(artifact, {ids[n]: spans[n] for n in native.parameters(native.source(kernel, self.extents)) if ids[n] in artifact.buffer_order}).run()

    def wasm(self):
        """The kernels as one WebAssembly module: the LLVM Turing wrote, for another machine."""
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            files, chips = [], [chip.artifact for chip, _ in self.chips().values()]
            for kernel, artifact in [(k, a) for k, (_, a) in self.kernels.items()]:
                files.append(Path(folder)/f"{kernel}.ll")
                text = re.sub(r"^target triple.*$", "", artifact.llvm_ir, flags=re.M)
                files[-1].write_text(re.sub(r"= f(add|sub|mul) double", r"= f\1 reassoc nsz contract double", text))       # so sums may go two at a time
            for name, llvm in [piece for a in chips for piece in ((a.name, a.llvm_ir), *a.linked_llvm)]:
                files.append(Path(folder)/f"{name}.ll")
                text = re.sub(r"^target triple.*$", "", llvm, flags=re.M)
                files[-1].write_text(re.sub(r"= f(add|sub|mul) double", r"= f\1 reassoc nsz contract double", text))
            out = Path(folder)/"law.wasm"
            files.append(Path(folder)/"wide.c")
            files[-1].write_text(WIDE)
            given = Path(folder)/"given.txt"                              # what the page hands in; anything else missing stops the build here
            given.write_text("\n".join(("sin", "cos", "pow", "exp", "log", "tanh", "turing_validation_error")))
            machine = ["clang", "--target=wasm32-unknown-unknown", "-O3", "-msimd128", "-mbulk-memory", "-nostdlib", "-Wno-override-module"]
            with ThreadPoolExecutor(os.cpu_count()) as hands:
                list(hands.map(lambda f: subprocess.run([*machine, "-c", str(f), "-o", str(f)+".o"], check=True), files))
            subprocess.run([*machine, "-Wl,--no-entry", f"-Wl,--allow-undefined-file={given}", "-Wl,--import-memory", "-Wl,--export=__heap_base", "-Wl,-z,stack-size=1048576",
                            *(f"-Wl,--export=creature_{k}" for k in self.kernels), *(f"-Wl,--export={a.name}" for a in chips), *(str(f)+".o" for f in files), "-o", str(out)], check=True)
            return out.read_bytes()

    def bound(self):
        """{kernel, as in ORDER: the spans it is given, in the order it takes them}."""
        out = {}
        for kernel in (*ORDER, *mindful.KERNELS):
            ids, artifact = self.kernels[kernel.split(":")[0]]
            name = {i: n for n, i in ids.items()}
            out[kernel] = [aware.BOUND.get(kernel, {}).get(name[i], name[i]) for i in artifact.buffer_order]
        return out

    def chips(self):
        """{name: (the chip, what the first creature gives it)} of the laws that watch."""
        one = self[0]
        return {"settle": (one.calm.made, one.calm.k), "needs": one.calm.needs(),
                "mind": (nerves.Mind.chip().native, {"x": one.spans["mind_x"], **mindful.given(one.known)})}

    def _told(self, c, p):
        """What a page is told of one creature, beside its numbers. `p`: its `taxonomy.Plan`, or its name and the file is drawn as it is."""
        return {"mind": c.known is not None, "kg": float(c.body.skeleton.masses.sum()), **({"name": p, "drawn": _drawn(c.body.rig)} if isinstance(p, str) else {"name": p.name, "hide": list(map(float, p.hide)), "bones": p.page()["bones"]}),
                "parts": {b.name: [int(c.last[i]), [round(float(x), 6) for x in c.body.skeleton.heads[c.carrier[i]]]] for i, b in enumerate(c.body.skeleton.bones)}}

    def _fixed(self, chip, made):
        return [n for n in made.input_value_ids if n not in GIVEN[chip]]

    def packed(self, which, name):
        """One creature by itself, for a page that is already there: what `page` says of it, with all its own numbers."""
        import base64
        import zlib
        c, pack = self[which], lambda tables: base64.b64encode(zlib.compress(np.concatenate([np.ravel(t).astype(float) for t in tables]).tobytes(), 9)).decode()
        fresh = c.fresh()
        used = {n for names in self.bound().values() for n in names} | {"want", "setpoint", "sway", "stand"} | WATCHES
        first = [n for n in fresh if n in used and fresh[n].any()]
        chips = {}
        for chip, (made, _) in self.chips().items():
            if chip == "mind":                                             # it comes without a network
                continue
            k = {"settle": lambda: c.calm.k, "needs": lambda: c.calm.needs()[1], "mind": lambda: mindful.given(c.known)}[chip]()
            own = self._fixed(chip, made)
            chips[chip] = {"own": own, "each": pack([k[n] for n in own])}
        return {"kind": "creature-stable-v1", "creature": self._told(c, name), "first": first, "start": pack([fresh[n] for n in first]), "chips": chips}

    def _given(self, pack):
        """The chips' constants for a page: one table for what is alike in every creature, and each creature's own."""
        out = {}
        for chip, (made, _) in self.chips().items():
            given = [{"settle": lambda c: c.calm.k, "needs": lambda c: c.calm.needs()[1], "mind": lambda c: mindful.given(c.known)}[chip](c) for c in self]
            places = {i: k for k, i in enumerate(map(int, made.artifact.buffer_order))}
            fixed, some = self._fixed(chip, made), [k for k, c in enumerate(self) if c.known is not None] if chip == "mind" else None
            given = given if some is None else [given[k] for k in some or [0]]
            same = [n for n in fixed if all(np.array_equal(g[n], given[0][n]) for g in given)]
            own = [n for n in fixed if n not in same]
            out[chip] = {"name": made.artifact.name, "sizes": [int(np.prod(shape or (1,))) for shape in made.artifact.buffer_shapes], "out": places[int(made.output_value_ids[0])],
                         "inputs": {n: places[int(i)] for n, i in made.input_value_ids.items() if int(i) in places}, "same": same, "own": own,
                         "table": pack([given[0][n] for n in same]), "each": pack([g[n] for g in given for n in own]), **({} if some is None else {"which": some})}
        return out

    def page(self, plans):
        """One page where they all stand and can be shoved. `plans`: each one's `taxonomy.Plan`, or for a body of rigid parts its name."""
        import base64
        import json
        import zlib
        from .maker import HERE
        e, text = self.extents, lambda b: base64.b64encode(b).decode()
        sizes = spans(e)
        order = self.bound()
        fresh = [c.fresh() for c in self]
        pack = lambda tables: text(zlib.compress(np.concatenate([np.ravel(t).astype(float) for t in tables] or [np.zeros(0)]).tobytes(), 9))
        used = {n for names in order.values() for n in names} | {"want", "setpoint", "sway", "stand"} | WATCHES
        first = [n for n in sizes if n in used and any(s[n].any() for s in fresh)]
        said = {"sizes": {n: sizes[n] for n in sizes if n in used}, "kernels": order, "order": ORDER, "paired": PAIRED, "first": first, "wasm": text(self.wasm()), "chips": self._given(pack),
                "room": {n: e[n] for n in "NMP"}, "pours": yoke.POURS, "given": GIVEN, "dials": DIALS, "levels": list(tremor.LEVELS), "networks": json.loads(Path(__file__).with_name("networks.json").read_text(encoding="utf-8"))["networks"], "notices": nerves.EVERY, "rays": aware.RAYS, "kinds": aware.KINDS,
                "start": text(zlib.compress(np.concatenate([s[n] for s in fresh for n in first]).tobytes(), 9)),
                "creatures": [self._told(c, p) for c, p in zip(self, plans)]}
        page = Path(__file__).with_name("live.html").read_text(encoding="utf-8")
        return page.replace("/*SOLVE*/", (HERE/"solve.js").read_text(encoding="utf-8")).replace("/*HERD*/", json.dumps(said, separators=(",", ":")))
