"""The creature's motion as a law: one tick, arrays in and arrays out.

Every shape is fixed when the skeleton is laid out, nothing branches on a value and nothing is written in
place, so the same text runs on NumPy and on AbstractTensor (`tensors`). This is the reference; native.py is
the same law with its loops kept, compiled, and is what a creature normally runs on. The state is the pins' angles and the free hips; a joint cannot come apart because no variable says
where its two halves are separately.

    (M + reflected rotor inertia + implicit drive terms) q'' = drives - gravity and gyroscopic load

then ground contact as impulses inside the friction cone, through the same matrix.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

GRAVITY = 9.81
CONTACT_ROUNDS = 60
DRIVE_ROUNDS = 4


class NumPy:
    """The operations the law uses, on plain arrays."""
    name = "numpy"
    array = staticmethod(lambda x: np.asarray(x, float))
    index = staticmethod(lambda x: np.asarray(x, int))
    host = staticmethod(np.asarray)
    concatenate, stack, where, einsum = map(staticmethod, (np.concatenate, np.stack, np.where, np.einsum))
    minimum, maximum, cross, solve = map(staticmethod, (np.minimum, np.maximum, np.cross, np.linalg.solve))
    sin, cos, sqrt, abs, sum, max = map(staticmethod, (np.sin, np.cos, np.sqrt, np.abs, np.sum, np.max))


def turing():
    """Turing's root, made importable, or None where it is not alongside."""
    here = Path(__file__).resolve()
    # a checkout of its own has no Turing beside it: then the one that is importable already
    for root in (here.parents[2] / "turing", here.parents[3] / "turing", here.parents[3] / "Turing", *map(Path, filter(None, sys.path))):
        if (root / "src/common/tensors").is_dir():
            if str(root) not in sys.path:
                sys.path.append(str(root))
            return root
    return None


def _abstract():
    """The same operations on Turing's AbstractTensor, or None where Turing is not alongside."""
    turing()
    try:
        from src.common.tensors import AbstractTensor as T
    except ImportError:
        return None

    class Abstract:
        name = "abstract"
        array = staticmethod(lambda x: T.tensor(np.asarray(x, float)))
        index = staticmethod(lambda x: np.asarray(x, int))
        host = staticmethod(lambda x: np.asarray(x.numpy() if hasattr(x, "numpy") else x))
        concatenate = staticmethod(lambda xs, axis=0: T.cat(list(xs), dim=axis))
        stack = staticmethod(lambda xs, axis=0: T.stack(list(xs), dim=axis))
        where, einsum = staticmethod(T.where), staticmethod(T.einsum)
        minimum = staticmethod(lambda a, b: T.minimum(a, b))
        maximum = staticmethod(lambda a, b: T.maximum(a, b))
        solve = staticmethod(lambda a, b: T.linalg.solve(a, b))
        cross = staticmethod(lambda a, b: T.linalg.cross(a, b))
        sin, cos = staticmethod(lambda x: x.sin()), staticmethod(lambda x: x.cos())
        sqrt, abs = staticmethod(lambda x: x.sqrt()), staticmethod(lambda x: x.abs())
        sum = staticmethod(lambda x, axis=None: x.sum(dim=axis))
        max = staticmethod(lambda x, axis=None: x.max(dim=axis))

    return Abstract


def tensors(prefer="numpy"):
    if prefer not in ("abstract", "numpy"):
        raise KeyError(prefer)
    if prefer == "numpy":
        return NumPy
    if (found := _abstract()) is None:
        raise ImportError("AbstractTensor needs the turing repository alongside, with its requirements")
    return found


def rotations(xp, axis, angle):
    """Rodrigues' rotation for a stack of unit axes and angles."""
    x, y, z = axis[:, 0], axis[:, 1], axis[:, 2]
    c, s = xp.cos(angle), xp.sin(angle)
    k = 1. - c
    rows = [c+x*x*k, x*y*k-z*s, x*z*k+y*s, y*x*k+z*s, c+y*y*k, y*z*k-x*s, z*x*k-y*s, z*y*k+x*s, c+z*z*k]
    return xp.stack(rows, 1).reshape(-1, 3, 3)


def carry(xp, m, v):
    return xp.einsum("bij,bj->bi", m, v)


def tick(xp, plan, k, q, hips, turn, v, want, powered, surface, dt):
    """One substep. `plan` is the layout (index arrays), `k` the constants, both from dynamics.Dynamics."""
    n = plan["pins"]
    up = k["up"]
    # ---- out along the chains, level by level: frames, axes, and the motion the present speeds imply
    frame, pivot = turn.reshape(1, 3, 3), hips.reshape(1, 3)
    spin, bend, rush = v[3:6].reshape(1, 3), k["zero"].reshape(1, 3), k["zero"].reshape(1, 3)
    axes = []
    for rows, before in plan["levels"]:
        R = frame[before]
        axis = carry(xp, R, k["axis"][rows])
        arm = carry(xp, R, k["offset"][rows])
        w, a = spin[before], bend[before]
        turned = axis * v[6:][rows].reshape(-1, 1)
        axes.append(axis)
        pivot = xp.concatenate([pivot, pivot[before] + arm])
        rush = xp.concatenate([rush, rush[before] + xp.cross(a, arm) + xp.cross(w, xp.cross(w, arm))])
        bend = xp.concatenate([bend, a + xp.cross(w, turned)])
        spin = xp.concatenate([spin, w + turned])
        frame = xp.concatenate([frame, xp.einsum("bij,bjk->bik", R, rotations(xp, k["axis"][rows], q[rows]))])
    axes, pins_at = xp.concatenate(axes), pivot[1:]

    # ---- every segment's mass on every freedom
    body = plan["body"]
    R = frame[body]
    reach = carry(xp, R, k["com"])
    com = pivot[body] + reach
    inertia = xp.einsum("bij,bkj->bik", xp.einsum("bij,bjk->bik", R, k["tensor"]), R)

    def moves(points, carries):
        """How each freedom moves these points: (points, 3, freedoms)."""
        d = points - hips.reshape(1, 3)
        m = points.shape[0]
        about = xp.cross(k["eye"].reshape(1, 3, 3) + 0.*d.reshape(m, 1, 3), d.reshape(m, 1, 3) + 0.*k["eye"].reshape(1, 3, 3))
        arms = points.reshape(m, 1, 3) - pins_at.reshape(1, n, 3)
        pinned = xp.cross(axes.reshape(1, n, 3) + 0.*arms, arms) * carries.reshape(m, n, 1)
        slide = k["eye"].reshape(1, 3, 3) + 0.*about
        return xp.concatenate([slide, about, pinned], 1).swapaxes(1, 2)

    jv = moves(com, k["carries"])
    m = com.shape[0]
    zero = 0.*k["carries"][:, :3].reshape(m, 3, 1) + k["zero"].reshape(1, 1, 3)
    jw = xp.concatenate([zero, k["eye"].reshape(1, 3, 3) + zero, axes.reshape(1, n, 3)*k["carries"].reshape(m, n, 1)], 1).swapaxes(1, 2)
    weighted = jv * k["mass"].reshape(m, 1, 1)
    turned = xp.einsum("bij,bjk->bik", inertia, jw)
    f = 6+n
    matrix = weighted.reshape(3*m, f).swapaxes(0, 1) @ jv.reshape(3*m, f) + turned.reshape(3*m, f).swapaxes(0, 1) @ jw.reshape(3*m, f)
    w, a = spin[body], bend[body]
    x = rush[body] + xp.cross(a, reach) + xp.cross(w, xp.cross(w, reach)) + GRAVITY*up
    moment = carry(xp, inertia, a) + xp.cross(w, carry(xp, inertia, w))
    load = x.reshape(1, 3*m) @ weighted.reshape(3*m, f) + moment.reshape(1, 3*m) @ jw.reshape(3*m, f)
    load = load.reshape(f)

    # ---- the drives, solved with the masses they move so a stiff one cannot ring
    qd, peak = v[6:], k["peak"]
    six = 0.*v[:6]
    stiff, damp = powered*k["stiffness"], powered*k["damping"]
    past = xp.maximum(k["lower"]-q, 0.*q) + xp.minimum(k["upper"]-q, 0.*q)
    on_stop = xp.where(past != 0, 1.+0.*q, 0.*q)
    stop, stop_damp = on_stop*k["stop"], on_stop*2.*k["damping"]
    base = matrix + diagonal(k, xp.concatenate([six, k["rotor"] + dt*(k["drag"]+stop_damp) + dt*dt*stop]))
    passive = xp.concatenate([six, stop*(past-dt*qd) - (k["drag"]+stop_damp)*qd]) - load
    # what a motor can still make at this speed, in the direction it is already turning
    fade = xp.maximum(1.-xp.abs(qd)/k["top_speed"], 0.*qd)
    ceiling = peak*xp.where(qd > 0, fade, 1.+0.*qd)
    floor = -1.*peak*xp.where(qd < 0, fade, 1.+0.*qd)
    live, torque = 1.+0.*q, 0.*q
    for _ in range(DRIVE_ROUNDS):
        solved = base + diagonal(k, xp.concatenate([six, live*(dt*damp + dt*dt*stiff)]))
        push = live*(stiff*(want-q-dt*qd) - damp*qd) + (1.-live)*torque
        change = xp.solve(solved, passive + xp.concatenate([six, push]))
        later = qd + dt*change[6:]
        asked = stiff*(want-q-dt*later) - damp*later
        held = xp.minimum(ceiling, xp.maximum(floor, asked))
        torque = live*held + (1.-live)*torque
        live = live*xp.where(xp.abs(asked-held) > 1e-9*k["heavy"]*k["tall"], 0.*q, 1.+0.*q)
    after = v + dt*change

    # ---- contact: accelerated projected gradient on the impulses, rows ordered x, y, z per point
    p = plan["contact"].shape[0]
    at = pivot[plan["contact"]] + carry(xp, frame[plan["contact"]], k["touch"]) - k["touch_radius"].reshape(p, 1)*up
    flat = at.reshape(p, 1, 3)
    s = surface["height"].shape[0]
    height = surface["height"].reshape(1, s)
    inside = ((flat[:, :, 0] >= surface["x0"].reshape(1, s)) & (flat[:, :, 0] <= surface["x1"].reshape(1, s))
              & (flat[:, :, 2] >= surface["z0"].reshape(1, s)) & (flat[:, :, 2] <= surface["z1"].reshape(1, s))
              & (flat[:, :, 1] >= height - .08*k["tall"]))
    ground = xp.max(xp.where(inside, height + 0.*flat[:, :, 0], -1e3 + 0.*height + 0.*flat[:, :, 0]), axis=1)
    gap = at[:, 1] - ground
    aim = xp.where(gap > 0, -1.*gap/dt, xp.minimum(-.15*gap/dt, .5*k["tall"]**.5+0.*gap))
    j = moves(at, k["touch_carries"]).reshape(3*p, f)
    spread = xp.solve(solved, j.swapaxes(0, 1))
    response = j @ spread
    # each row in its own units, so a fingertip and a sole converge alike
    scale = 1./xp.sqrt(xp.einsum("ii->i", response) + 1e-9/k["heavy"])
    a = response * scale.reshape(3*p, 1) * scale.reshape(1, 3*p)
    b = ((j @ after) - (aim.reshape(p, 1)*up).reshape(3*p)) * scale
    pace = 1./xp.max(xp.sum(xp.abs(a), axis=1), axis=0)
    push, look, momentum = 0.*b, 0.*b, 1.
    for _ in range(CONTACT_ROUNDS):
        free = ((look - pace*((a @ look) + b))*scale).reshape(p, 3)
        normal = xp.maximum(free[:, 1], 0.*free[:, 1])
        slip = xp.sqrt(free[:, 0]*free[:, 0] + free[:, 2]*free[:, 2] + 1e-18*k["heavy"]*k["tall"])
        grip = xp.minimum(1.+0.*slip, k["friction"]*normal/slip)
        fresh = xp.stack([free[:, 0]*grip, normal, free[:, 2]*grip], 1).reshape(3*p)/scale
        following = .5*(1. + (1.+4.*momentum*momentum)**.5)
        look = fresh + (momentum-1.)/following*(fresh-push)
        push, momentum = fresh, following
    impulse = push*scale
    after = after + spread @ impulse
    # the ground's push moved the pins too, and a drive answers the motion it ends the tick with
    torque = live*(stiff*(want-q-dt*after[6:]) - damp*after[6:]) + (1.-live)*torque
    return {"velocity": after, "hips": hips + dt*after[:3], "q": q + dt*after[6:], "torque": torque,
            "contact_n": impulse.reshape(p, 3)[:, 1]/dt}


def diagonal(k, values):
    return k["identity"] * values.reshape(-1, 1)
