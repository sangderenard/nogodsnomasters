"""What the body does without being asked, as kernels of its step: the vibration law's memory and its say, tremor, the muscles' tension
(tranquilizer, bracing, joints that give way), the crouch, and knowing when it has come to rest.

Compiled with the rest, so the window and the page run the same thing; neither has a copy of its own. A host only sets the dials.

    recall     where every node was and what was pushed, a row a control sample; what the vibration chip is given
    heed       what that chip says, put with the rest
    tremble    the unsteady share of every muscle's torque
    ease       how calm the ears are, and from that every joint's tension and how far the knees bend
    rest       for how many ticks it has been still, and whether the solve ran away
"""
from __future__ import annotations

import math

import numpy as np

from . import law, resonance, tranquil, tremor

ROWS = resonance.WINDOW+resonance.LAG+1
WIDE = "(12 * __M__ + 3 * __N__)"
KEPT, FELT = tranquil.SLOW+2, 15
SCALES = "balance", "settle", "slack", "brace", "yields", "crouch"
#: `calm_set`: asked for, rows seen, whether the chip has something to say now
#: `ease_set`: the dials, then what it knows
EASE = {name: i for i, name in enumerate(("strength", "core", "local", "crouch", "calm", "low", "seen", "tolerance"))}

RECALL = '''
def recall(calm_set, hist, said, known, q, ghosts, sway, stiffness, scale_balance, free_axis, free_pivot, contact_carries, contact_n, step, sense, calm_axes, calm_pins, calm_carries, calm_load, calm_stiff, calm_damp, damping, whole_set):
    for old in range((__ROWS__ - 1) * __WIDE__):
        hist[old] = hist[old + __WIDE__]
    row = (__ROWS__ - 1) * __WIDE__
    for node in range(4 * __M__):
        for side in range(3):
            hist[row + side * 4 * __M__ + node] = ghosts[node * 3 + side]
    for pin in range(__N__):
        hist[row + 12 * __M__ + pin] = said[pin]
        hist[row + 12 * __M__ + __N__ + pin] = known[pin]
        hist[row + 12 * __M__ + 2 * __N__ + pin] = q[pin]
        sway[pin] = sway[pin] * scale_balance[pin]
        known[pin] = sway[pin] * stiffness[pin]
        said[pin] = 0.0
        calm_stiff[pin] = 0.0 if whole_set[0] > 0.5 else stiffness[pin]
        calm_damp[pin] = 0.0 if whole_set[0] > 0.5 else damping[pin]
        for way in range(3):
            calm_axes[pin * 3 + way] = free_axis[(pin + 6) * 3 + way]
            calm_pins[pin * 3 + way] = free_pivot[(pin + 6) * 3 + way]
    calm_set[1] = calm_set[1] + 1.0
    calm_set[2] = 1.0 if calm_set[0] > 0.5 and calm_set[1] > __ROWS__ + 0.5 and sense[34] > 0.5 else 0.0
    all_ = 0.0
    for point in range(__P__):
        calm_load[point] = max(contact_n[point], 0.0)
        all_ = all_ + calm_load[point]
        for joint in range(__N__):
            calm_carries[point * __N__ + joint] = contact_carries[point * __F__ + 6 + joint]
    all_ = max(all_, step[3])
    for share in range(__P__):
        calm_load[share] = calm_load[share] / all_
    return calm_set, hist, said, known, sway, calm_axes, calm_pins, calm_carries, calm_load, calm_stiff, calm_damp
'''

HEED = '''
def heed(calm_set, calm_out, scale_settle, stiffness, said, sway):
    for pin in range(__N__):
        said[pin] = calm_set[2] * scale_settle[pin] * calm_out[pin]
        sway[pin] = sway[pin] + said[pin] / stiffness[pin]
    return said, sway
'''

_ROLL = "\n".join(f"        raw = raw - {law_} if raw >= {law_} else raw" for law_ in (f"{2147483647.*2**k:.1f}" for k in range(14, -1, -1)))
TREMBLE = f'''
def tremble(shake_set, shake_seed, shake_soft, shake_slow, shake_fast, shake_one, shake_two, shake_free, torque, peak, shaken):
    level = shake_set[0]
    severe = shake_set[1]
    for draw in range(2 * __N__):
        raw = 16807.0 * shake_seed[draw]
{_ROLL}
        shake_seed[draw] = raw
    for pin in range(__N__):
        first = shake_seed[pin * 2] / 2147483647.0
        second = shake_seed[pin * 2 + 1] / 2147483647.0
        noise = (-2.0 * first.log()) ** 0.5 * (6.283185307179586 * second).sin()
        shake_soft[pin] = shake_soft[pin] + shake_set[2] * (noise - shake_soft[pin])
        shake_slow[pin] = shake_slow[pin] + shake_set[2] * (shake_soft[pin] - shake_slow[pin])
        shake_fast[pin] = shake_fast[pin] + shake_set[3] * (shake_slow[pin] - shake_fast[pin])
        ring = shake_set[5] * shake_one[pin] + shake_set[6] * shake_two[pin] + severe * noise
        shake_two[pin] = shake_one[pin]
        shake_one[pin] = ring
        shaken[pin] = level * max({tremor.SHARE} * abs(torque[pin]), {tremor.FLOOR} * peak[pin]) * (shake_slow[pin] - shake_fast[pin]) / shake_set[4] + severe * shake_free[pin] * {tremor.FORCE} * peak[pin] * ring / shake_set[7]
    return shake_seed, shake_soft, shake_slow, shake_fast, shake_one, shake_two, shaken
'''

EASES = f'''
def ease(ease_set, ease_ears, ease_felt, ease_used, ease_out, ease_reach, ease_gave, ease_bend, scale_slack, scale_brace, scale_yields, scale_crouch, frame, pivot, torque, peak, v, step, stand, target, tension, adrift):
    dt = 2.0 * step[0]
    beat = step[4] ** 0.5
    head = ease_ears[0]
    for old in range({KEPT-1} * {FELT}):
        ease_felt[old] = ease_felt[old + {FELT}]
    last = {KEPT-1} * {FELT}
    for cell in range(9):
        ease_felt[last + cell] = frame[head * 9 + cell]
    for ear in range(2):
        for side in range(3):
            ease_felt[last + 9 + ear * 3 + side] = pivot[head * 3 + side] + frame[head * 9 + side * 3] * ease_ears[1 + ear * 3] + frame[head * 9 + side * 3 + 1] * ease_ears[2 + ear * 3] + frame[head * 9 + side * 3 + 2] * ease_ears[3 + ear * 3]
    ease_set[6] = ease_set[6] + 1.0
    heard = 1.0 if ease_set[6] > {KEPT}.0 - 0.5 else 0.0
    push = 0.0
    for which in range(2):
        shoved = 0.0
        for way in range(3):
            c = 9 + which * 3 + way
            bent = 0.0
            for look in range({tranquil.SLOW}):
                bent = bent + ease_felt[look * {FELT} + c] - 2.0 * ease_felt[(look + 1) * {FELT} + c] + ease_felt[(look + 2) * {FELT} + c]
            bent = bent / {tranquil.SLOW}.0
            shoved = shoved + bent * bent
        push = max(push, shoved ** 0.5 / (dt * dt) / 9.81)
    turned = 0.0
    for row in range(3):
        for column in range(3):
            off = -1.0 if row == column else 0.0
            for along in range(3):
                now = 0.0
                was = 0.0
                for mean in range({tranquil.SLOW}):
                    now = now + ease_felt[(mean + 2) * {FELT} + row * 3 + along]
                    was = was + ease_felt[(mean + 1) * {FELT} + column * 3 + along]
                off = off + now * was / {tranquil.SLOW}.0 / {tranquil.SLOW}.0
            turned = turned + off * off
    turned = (0.5 * turned) ** 0.5 / dt * beat
    quiet = heard / (1.0 + (push / {tranquil.PUSH}) ** 2 + (turned / {tranquil.TURN}) ** 2)
    adrift[2] = heard * (1.0 - quiet)
    quiet = quiet if heard > 0.5 else ease_set[4]
    over = {tranquil.SETTLES} if quiet > ease_set[4] else {tranquil.WAKES}
    calm = ease_set[4] + (quiet - ease_set[4]) * min(1.0, dt / beat / over)
    ease_set[4] = calm
    fades = (-dt / beat / {tranquil.MINDS}).exp()
    for pin in range(__N__):
        pushing = min(abs(torque[pin]) / ({tranquil.HARD} * peak[pin]), 1.0) * calm
        ease_used[pin] = ease_used[pin] + ease_set[7] * dt / beat * (pushing * (1.0 - ease_used[pin]) / {tranquil.BUILDS} - ease_used[pin] / {tranquil.LEAKS})
        against = -torque[pin] / peak[pin] * v[6 + pin] * beat
        ease_gave[pin] = max(ease_gave[pin] * fades, max(min(against / {tranquil.GIVES}, 1.0), 0.0))
    crouches = ease_set[3] * (1.0 - calm)
    paces = 1.0 / {{DOWN}} if crouches > ease_set[5] else 1.0 / {{UP}}
    low = ease_set[5] + (crouches - ease_set[5]) * min(1.0, dt / beat * paces)
    ease_set[5] = low
    bends = 1.0 if ease_set[3] > 0.0 or low > 0.0001 else 0.0
    for joint in range(__N__):
        gives = 0.0
        for other in range(__N__):
            gives = max(gives, ease_reach[joint * __N__ + other] * ease_gave[other])
        braced = scale_brace[joint] * ease_set[1] * (1.0 - calm) * ease_out[joint] + scale_yields[joint] * ease_set[2] * gives
        tension[joint] = max(0.05, 1.0 - scale_slack[joint] * ease_set[0] * calm * (1.0 - ease_used[joint]) + braced)
        target[joint] = stand[joint] + scale_crouch[joint] * low * (ease_bend[joint] - stand[joint]) if bends > 0.5 else target[joint]
    return ease_set, ease_felt, ease_used, ease_gave, tension, target, adrift
'''

REST = '''
def rest(v, step, rest_set, ease_set, shake_set):
    beat = step[4] ** 0.5
    most = 0.0
    for free in range(__F__):
        most = max(most, abs(v[free]) / beat if free < 3 else abs(v[free]) * beat)
    waits = 1.0 if (ease_set[0] > 0.0 or ease_set[1] > 0.0) and ease_set[4] < 0.98 else 0.0
    still = 1.0 if most < 0.004 and shake_set[0] <= 0.0 and ease_set[5] < 0.02 and waits < 0.5 else 0.0
    rest_set[0] = (rest_set[0] + 1.0) * still
    rest_set[1] = 0.0 if most < 1000.0 else 1.0
    return rest_set
'''
KERNELS = {"recall": RECALL, "heed": HEED, "tremble": TREMBLE, "ease": EASES, "rest": REST}


def text(kernel):
    from . import crouch
    return KERNELS[kernel].replace("{DOWN}", str(crouch.DOWN)).replace("{UP}", str(crouch.UP)).replace("__WIDE__", WIDE).replace("__ROWS__", str(ROWS))


def spans(e):
    n, m, p = e["N"], e["M"], e["P"]
    return {"calm_set": 3, "hist": ROWS*(12*m+3*n), "calm_axes": 3*n, "calm_pins": 3*n, "calm_carries": p*n, "calm_load": p, "calm_stiff": n, "calm_damp": n, "calm_out": n, "rest_set": 2,
            "shake_set": 8, "shake_seed": 2*n, "shake_soft": n, "shake_slow": n, "shake_fast": n, "shake_one": n, "shake_two": n, "shake_free": n,
            "ease_set": 8, "ease_ears": 7, "ease_felt": KEPT*FELT, "ease_used": n, "ease_out": n, "ease_reach": n*n, "ease_gave": n, "ease_bend": n, **{"scale_"+k: n for k in SCALES}}


def seeded(s, seed=0):
    s["shake_seed"][:] = np.random.default_rng(seed).integers(1, 2147483646, len(s["shake_seed"]))


def lay(s, d, last, carrier, catches):
    """The constants of all this. `catches`: 1 for every joint a foot hangs from."""
    from . import crouch
    bones, n = d.skeleton, len(d.pins)
    s["calm_set"][0], s["ease_set"][EASE["tolerance"]], s["ease_set"][EASE["calm"]] = 1., 1., 1.        # it starts at ease: nothing has troubled it yet
    for name in SCALES:
        s["scale_"+name][:] = 1.
    # what the muscles' unsteadiness is made of (tremor.py)
    s["shake_set"][2:] = tremor.shaped(2*s["step"][0]/d.tall**.5)
    s["shake_free"][:] = 1-catches
    seeded(s)
    # the ears, and how tension spreads along the body's own graph (tranquil.py)
    i = bones.parts.head
    middle = .5*(np.array(bones.heads[i])+bones.tails[i])-bones.heads[carrier[i]]
    s["ease_ears"][:] = last[i], *(middle+np.array([[1., 0., 0.], [-1., 0., 0.]])*max(bones.bones[i].radius, .02*d.tall)).ravel()
    reach, out = tranquil.spreads(bones, len(s["ease_out"]))
    s["ease_reach"][:], s["ease_out"][:] = reach.ravel(), out
    s["ease_bend"][:n] = d.angles[d.pins]+crouch.offsets(d)
