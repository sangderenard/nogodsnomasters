"""law.tick, compiled: the same equations with their loops kept, lowered by Turing to native code.

law.py is the reference; this is its realisation in the form Turing lowers (flat float64 spans, loops over
fixed extents), the arrangement `linalg_kernels.SOLVE_SOURCE` has with `linalg.solve`. The five kernels work on
one shared set of spans, so nothing is copied between them. A build takes a minute or two and is kept on disk by
source and compiler; the extents depend on the skeleton's layout, not its size.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from . import law

#: surfaces a kernel looks at; unused places are filled with one nothing can reach
SURFACES = 8

MOTION = '''
def motion(before, axis, offset, hips, turn, v, q, frame, pivot, spin, bend, rush, free_axis, free_pivot):
    for cell in range(9):
        frame[cell] = turn[cell]
    for side in range(3):
        pivot[side] = hips[side]
        spin[side] = v[3 + side]
        bend[side] = 0.0
        rush[side] = 0.0
        for free in range(3):
            free_axis[(3 + free) * 3 + side] = 1.0 if free == side else 0.0
            free_pivot[(3 + free) * 3 + side] = hips[side]
    for pin in range(__N__):
        up = before[pin]
        here = pin + 1
        x = axis[pin * 3]
        y = axis[pin * 3 + 1]
        z = axis[pin * 3 + 2]
        c = q[pin].cos()
        s = q[pin].sin()
        k = 1.0 - c
        r00 = c + x * x * k
        r01 = x * y * k - z * s
        r02 = x * z * k + y * s
        r10 = y * x * k + z * s
        r11 = c + y * y * k
        r12 = y * z * k - x * s
        r20 = z * x * k - y * s
        r21 = z * y * k + x * s
        r22 = c + z * z * k
        for row in range(3):
            f0 = frame[up * 9 + row * 3]
            f1 = frame[up * 9 + row * 3 + 1]
            f2 = frame[up * 9 + row * 3 + 2]
            frame[here * 9 + row * 3] = f0 * r00 + f1 * r10 + f2 * r20
            frame[here * 9 + row * 3 + 1] = f0 * r01 + f1 * r11 + f2 * r21
            frame[here * 9 + row * 3 + 2] = f0 * r02 + f1 * r12 + f2 * r22
            free_axis[(6 + pin) * 3 + row] = f0 * x + f1 * y + f2 * z
            pivot[here * 3 + row] = pivot[up * 3 + row] + f0 * offset[pin * 3] + f1 * offset[pin * 3 + 1] + f2 * offset[pin * 3 + 2]
            free_pivot[(6 + pin) * 3 + row] = pivot[here * 3 + row]
        lx = pivot[here * 3] - pivot[up * 3]
        ly = pivot[here * 3 + 1] - pivot[up * 3 + 1]
        lz = pivot[here * 3 + 2] - pivot[up * 3 + 2]
        wx = spin[up * 3]
        wy = spin[up * 3 + 1]
        wz = spin[up * 3 + 2]
        ax = bend[up * 3]
        ay = bend[up * 3 + 1]
        az = bend[up * 3 + 2]
        ex = wy * lz - wz * ly
        ey = wz * lx - wx * lz
        ez = wx * ly - wy * lx
        rush[here * 3] = rush[up * 3] + ay * lz - az * ly + wy * ez - wz * ey
        rush[here * 3 + 1] = rush[up * 3 + 1] + az * lx - ax * lz + wz * ex - wx * ez
        rush[here * 3 + 2] = rush[up * 3 + 2] + ax * ly - ay * lx + wx * ey - wy * ex
        speed = v[6 + pin]
        tx = free_axis[(6 + pin) * 3] * speed
        ty = free_axis[(6 + pin) * 3 + 1] * speed
        tz = free_axis[(6 + pin) * 3 + 2] * speed
        bend[here * 3] = ax + wy * tz - wz * ty
        bend[here * 3 + 1] = ay + wz * tx - wx * tz
        bend[here * 3 + 2] = az + wx * ty - wy * tx
        spin[here * 3] = wx + tx
        spin[here * 3 + 1] = wy + ty
        spin[here * 3 + 2] = wz + tz
    return frame, pivot, spin, bend, rush, free_axis, free_pivot
'''

MASSES = '''
def masses(body, com, tensor, mass, carries, free_axis, free_slide, free_pivot, frame, pivot, spin, bend, rush, half, inertia, jv, jw, wv, ww, matrix, load):
    for clear in range(__F__):
        load[clear] = 0.0
    for part in range(__M__):
        up = body[part]
        for row in range(3):
            for column in range(3):
                half[part * 9 + row * 3 + column] = frame[up * 9 + row * 3] * tensor[part * 9 + column] + frame[up * 9 + row * 3 + 1] * tensor[part * 9 + 3 + column] + frame[up * 9 + row * 3 + 2] * tensor[part * 9 + 6 + column]
        for low in range(3):
            for wide in range(3):
                inertia[part * 9 + low * 3 + wide] = half[part * 9 + low * 3] * frame[up * 9 + wide * 3] + half[part * 9 + low * 3 + 1] * frame[up * 9 + wide * 3 + 1] + half[part * 9 + low * 3 + 2] * frame[up * 9 + wide * 3 + 2]
        rx = frame[up * 9] * com[part * 3] + frame[up * 9 + 1] * com[part * 3 + 1] + frame[up * 9 + 2] * com[part * 3 + 2]
        ry = frame[up * 9 + 3] * com[part * 3] + frame[up * 9 + 4] * com[part * 3 + 1] + frame[up * 9 + 5] * com[part * 3 + 2]
        rz = frame[up * 9 + 6] * com[part * 3] + frame[up * 9 + 7] * com[part * 3 + 1] + frame[up * 9 + 8] * com[part * 3 + 2]
        px = pivot[up * 3] + rx
        py = pivot[up * 3 + 1] + ry
        pz = pivot[up * 3 + 2] + rz
        wx = spin[up * 3]
        wy = spin[up * 3 + 1]
        wz = spin[up * 3 + 2]
        ax = bend[up * 3]
        ay = bend[up * 3 + 1]
        az = bend[up * 3 + 2]
        ex = wy * rz - wz * ry
        ey = wz * rx - wx * rz
        ez = wx * ry - wy * rx
        gx = rush[up * 3] + ay * rz - az * ry + wy * ez - wz * ey
        gy = rush[up * 3 + 1] + az * rx - ax * rz + wz * ex - wx * ez + __GRAVITY__
        gz = rush[up * 3 + 2] + ax * ry - ay * rx + wx * ey - wy * ex
        i00 = inertia[part * 9]
        i01 = inertia[part * 9 + 1]
        i02 = inertia[part * 9 + 2]
        i11 = inertia[part * 9 + 4]
        i12 = inertia[part * 9 + 5]
        i22 = inertia[part * 9 + 8]
        hx = i00 * wx + i01 * wy + i02 * wz
        hy = i01 * wx + i11 * wy + i12 * wz
        hz = i02 * wx + i12 * wy + i22 * wz
        mx = i00 * ax + i01 * ay + i02 * az + wy * hz - wz * hy
        my = i01 * ax + i11 * ay + i12 * az + wz * hx - wx * hz
        mz = i02 * ax + i12 * ay + i22 * az + wx * hy - wy * hx
        for free in range(__F__):
            carried = carries[part * __F__ + free]
            cell = (free * __M__ + part) * 3
            ux = free_axis[free * 3] * carried
            uy = free_axis[free * 3 + 1] * carried
            uz = free_axis[free * 3 + 2] * carried
            dx = px - free_pivot[free * 3]
            dy = py - free_pivot[free * 3 + 1]
            dz = pz - free_pivot[free * 3 + 2]
            vx = free_slide[free * 3] + uy * dz - uz * dy
            vy = free_slide[free * 3 + 1] + uz * dx - ux * dz
            vz = free_slide[free * 3 + 2] + ux * dy - uy * dx
            tx = i00 * ux + i01 * uy + i02 * uz
            ty = i01 * ux + i11 * uy + i12 * uz
            tz = i02 * ux + i12 * uy + i22 * uz
            jv[cell] = vx
            jv[cell + 1] = vy
            jv[cell + 2] = vz
            jw[cell] = ux
            jw[cell + 1] = uy
            jw[cell + 2] = uz
            wv[cell] = vx * mass[part]
            wv[cell + 1] = vy * mass[part]
            wv[cell + 2] = vz * mass[part]
            ww[cell] = tx
            ww[cell + 1] = ty
            ww[cell + 2] = tz
            load[free] = load[free] + mass[part] * (gx * vx + gy * vy + gz * vz) + mx * ux + my * uy + mz * uz
    for first in range(__F__):
        for second in range(first, __F__):
            total = 0.0
            for cells in range(__M3__):
                total = total + wv[first * __M3__ + cells] * jv[second * __M3__ + cells] + ww[first * __M3__ + cells] * jw[second * __M3__ + cells]
            matrix[first * __F__ + second] = total
    return jv, jw, matrix, load
'''

DRIVES = '''
def drives(matrix, load, v, q, want, step, lower, upper, peak, top_speed, rotor, drag, stiffness, damping, stop, passive, extra, ceiling, floor, live, torque, factor, change, after, effort, shaken, whole_set, target, tension, firm, soak):
    dt = step[0]
    power = step[1]
    summed = 1.0 if whole_set[0] > 0.5 else 0.0
    sprung = 1.0 - summed
    for free in range(6):
        passive[free] = -load[free]
        extra[free] = 0.0
    for pin in range(__N__):
        speed = v[6 + pin]
        past = max(lower[pin] - q[pin], 0.0) + min(upper[pin] - q[pin], 0.0)
        resting = 1.0 if past != 0.0 else 0.0
        hold = resting * stop[pin]
        rub = drag[pin] + resting * 2.0 * damping[pin]
        extra[6 + pin] = rotor[pin] + dt * rub + dt * dt * hold
        passive[6 + pin] = hold * (past - dt * speed) - rub * speed - load[6 + pin]
        fade = max(1.0 - abs(speed) / top_speed[pin], 0.0)
        ceiling[pin] = peak[pin] * fade if speed > 0.0 else peak[pin]
        floor[pin] = -peak[pin] * fade if speed < 0.0 else -peak[pin]
        live[pin] = 1.0
        torque[pin] = 0.0
    for turn in range(__DRIVE_ROUNDS__):
        for fresh in range(__F__):
            for cell in range(fresh, __F__):
                factor[fresh * __F__ + cell] = matrix[fresh * __F__ + cell]
            factor[fresh * __F__ + fresh] = matrix[fresh * __F__ + fresh] + extra[fresh]
            change[fresh] = passive[fresh]
        for motor in range(__N__):
            place = 6 + motor
            on_m = power * live[motor]
            corner = factor[place * __F__ + place]
            tight = tension[motor] * firm[motor] * stiffness[motor]
            damped = tension[motor] * soak[motor] * damping[motor]
            m_tight = tight if sprung > 0.5 else 0.35 * tension[motor] * min(firm[motor], 1.5) * stiffness[motor]
            m_damped = damped if sprung > 0.5 else 0.30 * tension[motor] * min(soak[motor], 1.5) * damping[motor]
            goal = target[motor] + (want[motor] - target[motor]) / tension[motor] if sprung > 0.5 else target[motor]
            stretch = min(max(target[motor] - q[motor], -0.05), 0.05)
            goal_err = (goal - q[motor]) if sprung > 0.5 else stretch
            factor[place * __F__ + place] = corner + on_m * (dt * m_damped + dt * dt * m_tight)
            pull = on_m * (m_tight * (goal_err - dt * v[place]) - m_damped * v[place] + summed * effort[motor] + shaken[motor])
            change[place] = passive[place] + pull + (1.0 - live[motor]) * torque[motor]
        for pivot in range(__F__):
            root = factor[pivot * __F__ + pivot] ** 0.5
            for along in range(pivot, __F__):
                factor[pivot * __F__ + along] = factor[pivot * __F__ + along] / root
            value = change[pivot] / factor[pivot * __F__ + pivot]
            change[pivot] = value
            for row in range(pivot + 1, __F__):
                share = factor[pivot * __F__ + row]
                change[row] = change[row] - share * value
                for column in range(row, __F__):
                    factor[row * __F__ + column] = factor[row * __F__ + column] - share * factor[pivot * __F__ + column]
        for back in range(__F__):
            line = __F__ - 1 - back
            total = change[line]
            for right in range(line + 1, __F__):
                total = total - factor[line * __F__ + right] * change[right]
            change[line] = total / factor[line * __F__ + line]
        for drive in range(__N__):
            later = v[6 + drive] + dt * change[6 + drive]
            tight_d = tension[drive] * firm[drive] * stiffness[drive]
            damped_d = tension[drive] * soak[drive] * damping[drive]
            m_tight_d = tight_d if sprung > 0.5 else 0.35 * tension[drive] * min(firm[drive], 1.5) * stiffness[drive]
            m_damped_d = damped_d if sprung > 0.5 else 0.30 * tension[drive] * min(soak[drive], 1.5) * damping[drive]
            aimed = target[drive] + (want[drive] - target[drive]) / tension[drive] if sprung > 0.5 else target[drive]
            stretch_d = min(max(target[drive] - q[drive], -0.05), 0.05)
            aim_err = (aimed - q[drive]) if sprung > 0.5 else stretch_d
            sprang = m_tight_d * (aim_err - dt * later) - m_damped_d * later
            asked = power * (sprang + summed * effort[drive] + shaken[drive])
            held = min(ceiling[drive], max(floor[drive], asked))
            torque[drive] = live[drive] * held + (1.0 - live[drive]) * torque[drive]
            live[drive] = 0.0 if abs(asked - held) > 0.000000001 * step[3] * step[4] else live[drive]
    for last in range(__F__):
        after[last] = v[last] + dt * change[last]
    return torque, factor, after
'''

TOUCH = '''
def touch(contact, contact_at, contact_radius, contact_carries, height, x0, x1, z0, z1, frame, pivot, free_axis, free_slide, free_pivot, factor, after, step, j, spread, aim, scale, offsets, response):
    dt = step[0]
    for point in range(__P__):
        up = contact[point]
        px = pivot[up * 3] + frame[up * 9] * contact_at[point * 3] + frame[up * 9 + 1] * contact_at[point * 3 + 1] + frame[up * 9 + 2] * contact_at[point * 3 + 2]
        py = pivot[up * 3 + 1] + frame[up * 9 + 3] * contact_at[point * 3] + frame[up * 9 + 4] * contact_at[point * 3 + 1] + frame[up * 9 + 5] * contact_at[point * 3 + 2] - contact_radius[point]
        pz = pivot[up * 3 + 2] + frame[up * 9 + 6] * contact_at[point * 3] + frame[up * 9 + 7] * contact_at[point * 3 + 1] + frame[up * 9 + 8] * contact_at[point * 3 + 2]
        ground = -1000.0
        for rest in range(__S__):
            inside = px >= x0[rest] and px <= x1[rest] and pz >= z0[rest] and pz <= z1[rest] and py >= height[rest] - 0.08 * step[4]
            ground = max(ground, height[rest]) if inside else ground
        gap = py - ground
        aim[point * 3] = 0.0
        aim[point * 3 + 1] = -gap / dt if gap > 0.0 else min(-0.15 * gap / dt, 0.5 * step[4] ** 0.5)
        aim[point * 3 + 2] = 0.0
        for free in range(__F__):
            carried = contact_carries[point * __F__ + free]
            ux = free_axis[free * 3] * carried
            uy = free_axis[free * 3 + 1] * carried
            uz = free_axis[free * 3 + 2] * carried
            dx = px - free_pivot[free * 3]
            dy = py - free_pivot[free * 3 + 1]
            dz = pz - free_pivot[free * 3 + 2]
            j[point * 3 * __F__ + free] = free_slide[free * 3] + uy * dz - uz * dy
            j[(point * 3 + 1) * __F__ + free] = free_slide[free * 3 + 1] + uz * dx - ux * dz
            j[(point * 3 + 2) * __F__ + free] = free_slide[free * 3 + 2] + ux * dy - uy * dx
    for row in range(__P3__):
        closing = 0.0
        for copy in range(__F__):
            spread[row * __F__ + copy] = j[row * __F__ + copy]
            closing = closing + j[row * __F__ + copy] * after[copy]
        offsets[row] = closing - aim[row]
        for ahead in range(__F__):
            value = spread[row * __F__ + ahead] / factor[ahead * __F__ + ahead]
            spread[row * __F__ + ahead] = value
            for under in range(ahead + 1, __F__):
                spread[row * __F__ + under] = spread[row * __F__ + under] - factor[ahead * __F__ + under] * value
        for back in range(__F__):
            line = __F__ - 1 - back
            total = spread[row * __F__ + line]
            for right in range(line + 1, __F__):
                total = total - factor[line * __F__ + right] * spread[row * __F__ + right]
            spread[row * __F__ + line] = total / factor[line * __F__ + line]
    for one in range(__P3__):
        for other in range(__P3__):
            meet = 0.0
            for freedom in range(__F__):
                meet = meet + j[one * __F__ + freedom] * spread[other * __F__ + freedom]
            response[one * __P3__ + other] = meet
        scale[one] = 1.0 / (response[one * __P3__ + one] + 0.000000001 / step[3]) ** 0.5
    return j, spread, offsets, response, scale
'''

CONTACT = '''
def contact(response, offsets, scale, spread, step, after, push, look, fresh, impulse, contact_n):
    dt = step[0]
    grip_limit = step[2]
    widest = 0.0
    for row in range(__P3__):
        push[row] = 0.0
        look[row] = 0.0
        wide = 0.0
        for column in range(__P3__):
            scaled = response[row * __P3__ + column] * scale[row] * scale[column]
            response[row * __P3__ + column] = scaled
            wide = wide + abs(scaled)
        widest = max(widest, wide)
    pace = 1.0 / widest
    momentum = 1.0
    for turn in range(__CONTACT_ROUNDS__):
        for point in range(__P__):
            across = offsets[point * 3] * scale[point * 3]
            upward = offsets[point * 3 + 1] * scale[point * 3 + 1]
            onward = offsets[point * 3 + 2] * scale[point * 3 + 2]
            for cell in range(__P3__):
                across = across + response[point * 3 * __P3__ + cell] * look[cell]
                upward = upward + response[(point * 3 + 1) * __P3__ + cell] * look[cell]
                onward = onward + response[(point * 3 + 2) * __P3__ + cell] * look[cell]
            free_x = (look[point * 3] - pace * across) * scale[point * 3]
            free_y = (look[point * 3 + 1] - pace * upward) * scale[point * 3 + 1]
            free_z = (look[point * 3 + 2] - pace * onward) * scale[point * 3 + 2]
            normal = max(free_y, 0.0)
            slip = (free_x * free_x + free_z * free_z + 0.000000000000000001 * step[3] * step[4]) ** 0.5
            grip = min(1.0, grip_limit * normal / slip)
            fresh[point * 3] = free_x * grip / scale[point * 3]
            fresh[point * 3 + 1] = normal / scale[point * 3 + 1]
            fresh[point * 3 + 2] = free_z * grip / scale[point * 3 + 2]
        following = 0.5 * (1.0 + (1.0 + 4.0 * momentum * momentum) ** 0.5)
        carry = (momentum - 1.0) / following
        for keep in range(__P3__):
            look[keep] = fresh[keep] + carry * (fresh[keep] - push[keep])
            push[keep] = fresh[keep]
        momentum = following
    for final in range(__P3__):
        impulse[final] = push[final] * scale[final]
        for free in range(__F__):
            after[free] = after[free] + spread[final * __F__ + free] * impulse[final]
    for report in range(__P__):
        contact_n[report] = impulse[report * 3 + 1] / dt
    return after, contact_n
'''
KERNELS = {"motion": MOTION, "masses": MASSES, "drives": DRIVES, "touch": TOUCH, "contact": CONTACT}
TICK = tuple(KERNELS)
SPANS, EXTRA = {}, {}       # another module's kernel: its spans, and anything else its cache should turn on


def extents(pins, bodies, points):
    f = 6+pins
    return {"N": pins, "F": f, "M": bodies, "M3": 3*bodies, "P": points, "P3": 3*points, "S": SURFACES}


def spans(e):
    """Every span's length, by name."""
    n, f, m, p, s = e["N"], e["F"], e["M"], e["P"], e["S"]
    return {"before": n, "axis": 3*n, "offset": 3*n, "hips": 3, "turn": 9, "v": f, "q": n, "frame": 9*n+9, "pivot": 3*n+3, "spin": 3*n+3, "bend": 3*n+3, "rush": 3*n+3,
            "free_axis": 3*f, "free_slide": 3*f, "free_pivot": 3*f, "body": m, "com": 3*m, "tensor": 9*m, "mass": m, "carries": m*f, "half": 9*m, "inertia": 9*m,
            "jv": 3*m*f, "jw": 3*m*f, "wv": 3*m*f, "ww": 3*m*f, "matrix": f*f, "load": f, "want": n, "step": 5, "lower": n, "upper": n, "peak": n, "top_speed": n, "rotor": n,
            "drag": n, "stiffness": n, "damping": n, "stop": n, "passive": f, "extra": f, "ceiling": n, "floor": n, "live": n, "torque": n, "factor": f*f, "change": f, "after": f,
            "contact": p, "contact_at": 3*p, "contact_radius": p, "contact_carries": p*f, "height": s, "x0": s, "x1": s, "z0": s, "z1": s, "j": 3*p*f, "spread": 3*p*f,
            "aim": 3*p, "scale": 3*p, "offsets": 3*p, "response": 9*p*p, "push": 3*p, "look": 3*p, "fresh": 3*p, "impulse": 3*p, "contact_n": p, "effort": n, "shaken": n, "whole_set": 17, "target": n, "tension": n, "firm": n, "soak": n}


def source(kernel, e):
    text = KERNELS[kernel]
    for name, value in {**e, "GRAVITY": law.GRAVITY, "DRIVE_ROUNDS": law.DRIVE_ROUNDS, "CONTACT_ROUNDS": law.CONTACT_ROUNDS}.items():
        text = text.replace(f"__{name}__", str(value))
    return text.strip()+"\n"


def parameters(text):
    return [name.strip() for name in text[text.index("(")+1:text.index(")")].split(",")]


def cache():
    """Where compiled things are kept."""
    return Path(os.environ.get("CREATURE_NATIVE_CACHE") or Path(tempfile.gettempdir())/"creature_native")


def _home(kernel, e):
    key = hashlib.sha256((source(kernel, e)+EXTRA.get(kernel, "")).encode()).hexdigest()[:24]
    return cache() / f"{kernel}_{key}"


def compile_kernel(kernel, e):
    """Lower, emit and compile one kernel into the cache."""
    root = law.turing()
    from src.compiler.extraction_contract import ExtractionContract
    from src.compiler.fortran_c_shell import lower_ast_source_to_ssa
    from src.compiler.native_law_kernels import route_compiler_record
    from src.compiler.ssa_llvm_backend import compile_artifact, emit_ssa_function_to_llvm

    text, sizes = source(kernel, e), SPANS.get(kernel, spans)(e)
    values = [{"function": kernel, "parameter": name, "storage": "span", "dtype": "float64", "rank": 1, "shape": [sizes[name]],
               "python_type": "src.common.tensors.abstraction.AbstractTensor"} for name in parameters(text)]
    sheets = root/"extraction_contracts"
    contract = ExtractionContract(sheets/"program_extraction.yaml").with_execution_file(
        sheets/"vehicle_full_native_execution.yaml").with_program_abi({"records": {}, "bindings": [], "values": values})
    name = f"creature_{kernel}"
    module, _, _ = lower_ast_source_to_ssa(text, kernel, name=name, extraction_contract=contract)
    entry = f"{name}__{kernel}"
    ids = {str(p): int(v) for p, v in module.functions[entry].metadata["parameter_names"]}
    artifact = emit_ssa_function_to_llvm(module, entry, entry_name=name)
    if artifact.shortfalls:
        raise RuntimeError(f"{kernel}: not lowered: {artifact.shortfalls!r}")
    home = _home(kernel, e)
    artifact = compile_artifact(artifact, directory=home)
    record = route_compiler_record()
    note = home/"kernel.json.part"
    note.write_text(json.dumps({
        "name": artifact.name, "library": Path(artifact.library_path).name, "llvm_ir": artifact.llvm_ir, "buffer_order": list(artifact.buffer_order),
        "buffer_shapes": [list(s) for s in artifact.buffer_shapes], "buffer_dtypes": list(artifact.buffer_dtypes),
        "extent_order": [list(r) for r in artifact.extent_order], "ids": ids, "compiler": [record.digest, record.modules]}), encoding="utf-8")
    note.replace(home/"kernel.json")


def _load(kernel, e):
    """A cached kernel, or None if there is none or another compiler built it."""
    law.turing()
    from src.compiler.native_law_kernels import PieceCompilerRecord, piece_staleness
    from src.compiler.ssa_llvm_backend import LLVMFunctionArtifact
    home = _home(kernel, e)
    if not (home/"kernel.json").is_file():
        return None
    saved = json.loads((home/"kernel.json").read_text(encoding="utf-8"))

    class Built:
        compiler = PieceCompilerRecord(saved["compiler"][0], tuple(tuple(r) for r in saved["compiler"][1]))
    if piece_staleness(Built) or not (home/saved["library"]).is_file():
        return None
    return saved["ids"], LLVMFunctionArtifact(
        name=saved["name"], llvm_ir=saved["llvm_ir"], buffer_order=tuple(saved["buffer_order"]), buffer_shapes=tuple(tuple(s) for s in saved["buffer_shapes"]),
        buffer_dtypes=tuple(saved["buffer_dtypes"]), extent_order=tuple(tuple(r) for r in saved["extent_order"]), shortfalls=(), library_path=(home/saved["library"]).resolve())


def kernels(e, wanted=TICK):
    """These, building the missing ones side by side, each in its own process."""
    if missing := [k for k in wanted if _load(k, e) is None]:
        print(f"[creature] compiling {', '.join(missing)} (kept in {_home(missing[0], e).parent})", file=sys.stderr, flush=True)
        code = "import sys, json; from creature import hair, live, native; native.compile_kernel(sys.argv[1], json.loads(sys.argv[2]))"
        logs = {}
        jobs = {}
        waiting, running = list(missing), {}
        while waiting or running:
            while waiting and len(running) < max(1, (os.cpu_count() or 2)-1):
                k = waiting.pop(0)
                logs[k] = tempfile.TemporaryFile("w+")
                running[k] = subprocess.Popen([sys.executable, "-W", "ignore", "-c", code, k, json.dumps(e)], cwd=Path(__file__).resolve().parents[1], stdout=logs[k], stderr=subprocess.STDOUT)
            for k in list(running):
                try:
                    running[k].wait(timeout=.2)
                except subprocess.TimeoutExpired:
                    continue
                jobs[k] = running.pop(k).returncode
        for k in missing:
            if jobs[k] or _load(k, e) is None:
                logs[k].seek(0)
                raise RuntimeError(f"{k} did not compile:\n{logs[k].read()[-3000:]}")
    return {k: _load(k, e) for k in wanted}


class Tick:
    """The compiled tick for one Dynamics: its constants laid into the shared spans once, its state each call."""

    def __init__(self, plan, constants, bodies, points):
        if law.turing() is None:
            raise ImportError("the compiled tick needs the turing repository alongside, with its requirements")
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution
        n, host = plan["pins"], np.asarray
        e = extents(n, bodies, points)
        self.spans = s = {name: np.zeros(size) for name, size in spans(e).items()}
        s["before"][:] = plan["before"]
        s["body"][:], s["contact"][:] = plan["body"], plan["contact"]
        for name in ("axis", "offset", "com", "tensor", "mass", "lower", "upper", "peak", "top_speed", "rotor", "drag", "stiffness", "damping", "stop"):
            s[name][:] = host(constants[name]).ravel()
        s["contact_at"][:], s["contact_radius"][:] = host(constants["touch"]).ravel(), constants["touch_radius"]
        for name, table in (("carries", constants["carries"]), ("contact_carries", constants["touch_carries"])):
            s[name][:] = np.hstack([np.ones((len(table), 6)), table]).ravel()
        s["free_slide"][[0, 4, 8]] = 1.
        s["tension"][:] = s["firm"][:] = s["soak"][:] = 1.
        s["step"][2:] = constants["friction"], constants["heavy"], constants["tall"]
        self.runs = []
        for kernel, (ids, artifact) in kernels(e).items():
            feeds = {ids[name]: s[name] for name in parameters(source(kernel, e)) if ids[name] in artifact.buffer_order}
            run = prepare_artifact_execution(artifact, feeds)
            for name in parameters(source(kernel, e)):
                if ids[name] in artifact.buffer_order and not np.shares_memory(run.buffers[ids[name]], s[name]):
                    raise RuntimeError(f"{kernel}: {name} was copied, not shared")
            self.runs.append(run)

    def __call__(self, q, hips, turn, v, want, powered, surface, dt):
        s = self.spans
        if len(surface["height"]) > SURFACES:
            raise ValueError(f"at most {SURFACES} surfaces")
        s["q"][:], s["hips"][:], s["turn"][:], s["v"][:], s["want"][:] = q, hips, np.ravel(turn), v, want
        s["step"][:2] = dt, powered
        for name, nowhere in (("height", -1e3), ("x0", 1.), ("x1", -1.), ("z0", 1.), ("z1", -1.)):
            s[name][:] = nowhere
            s[name][:len(surface[name])] = surface[name]
        for run in self.runs:
            run.run()
        after = s["after"].copy()
        # the ground's push moved the pins too, and a drive answers the motion it ends the tick with
        answer = powered*(s["stiffness"]*(want-q-dt*after[6:])-s["damping"]*after[6:])
        torque = s["live"]*answer+(1-s["live"])*s["torque"]
        return {"velocity": after, "hips": hips+dt*after[:3], "q": q+dt*after[6:], "torque": torque, "contact_n": s["contact_n"].copy()}
