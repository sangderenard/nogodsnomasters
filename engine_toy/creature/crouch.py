"""The unsteadiness reflex: knees bent a little and arms put out, for as long as the ears feel trouble.

Lower, the weight has less of a lever to fall on; with the arms out there is more to turn against, and further to swing it. What a
crouch is follows from the body, whatever its legs: of all changes of pose that lower the weight with every foot where it is, the
trunk as it was and the weight over the same spot, it is the one that turns the joints least. It is worked out once for each body.
"""
from __future__ import annotations

import numpy as np

#: how far the weight comes down, and how far out the middle of a free limb goes, of the height of the weight and of the limb's length
DROP, OUT = .10, .25
#: the wide stance it goes down into: how far out each foot goes to its own side, and how far apart a pair stands fore and aft
WIDE, STAGGER = .12, .08
#: how long going down takes, and coming up again (s for a weight 1 m up)
DOWN, UP = .12, .8


def offsets(d, drop=DROP, out=OUT, rounds=60, wide=WIDE):
    """What to add to each simulated joint of `d` (dynamics) for the crouch, in its pins' order (rad)."""
    skeleton, pins, n = d.skeleton, d.pins, len(d.pins)
    parent, standing = skeleton.parent, [d.feet[f] for f in d.standing]
    rows = np.concatenate([np.asarray(f[-1], int) for f in standing]) if standing else np.zeros(0, int)
    if not len(rows):
        return np.zeros(n)
    middles, masses = np.asarray(skeleton.middles)-skeleton.heads, skeleton.masses
    on = d.bodies[d.contact_body]                                            # the bone under each point that can touch
    kids = {i: [k for k, up in enumerate(parent) if up == i] for i in range(len(parent))}

    def below(i):
        return [i]+[x for k in kids[i] for x in below(k)]
    legs, trunk = {b for f in range(len(d.feet)) for b in _up(parent, int(on[d.feet[f][-1][0]]))}, set(getattr(getattr(skeleton, "parts", None), "trunk", d.bodies[d.trunk]))
    limbs = [below(i) for i in range(len(parent)) if i not in legs | trunk and parent[i] in trunk and not set(below(i)) & ({d.head} | legs)]
    limbs = [b for b in limbs if len(b) > 1]

    def state(x):
        angles = d.angles.copy()
        angles[pins] += x[:n]
        root = d.root+x[n:n+3]
        w = x[n+3:]
        turn = _turn(w) @ d.turn
        r, at = skeleton.forward(angles, root, turn)
        spots = at[on[rows]]+np.einsum("bij,bj->bi", r[on[rows]], d.contact_at[rows])
        parts = at+np.einsum("bij,bj->bi", r, middles)
        com = masses @ parts/masses.sum()
        return np.concatenate([spots.ravel()/d.tall*30, com/d.tall*30, *[10*(r[b] @ held[b].T-np.eye(3))[[2, 0, 1], [1, 2, 0]] for b in held],
                               *[3*(masses[b] @ parts[b]/masses[b].sum())[:1]/d.tall for b in limbs]])
    held = {b: skeleton.forward(d.angles, d.root, d.turn)[0][b] for b in {d.chest, d.head}}
    base_x = np.zeros(n+6)
    base_goal = state(base_x)
    m = 3*len(rows)
    r0, at0 = skeleton.forward(d.angles, d.root, d.turn)
    parts0 = at0+np.einsum("bij,bj->bi", r0, middles)
    rest_spots = at0[on[rows]]+np.einsum("bij,bj->bi", r0[on[rows]], d.contact_at[rows])
    rest_ptp = []
    k0 = 0
    for f in standing:
        rest_ptp.append(float(np.ptp(rest_spots[k0:k0+len(f[-1]), 1])))
        k0 += len(f[-1])
    low, high = skeleton.lower[pins]-d.angles[pins], skeleton.upper[pins]-d.angles[pins]
    leg = np.array([skeleton.pins[p].bone in legs for p in pins])
    free = np.concatenate([np.where([skeleton.pins[p].bone in trunk or skeleton.pins[p].bone == d.head for p in pins], .2, 1.), np.full(6, 30.)])

    def _solve(cand_wide):
        goal = base_goal.copy()
        goal[m+1] -= 30*drop
        k, middle = 0, goal[:m].reshape(-1, 3).mean(0)
        for f in standing:
            spots = goal[3*k:3*(k+len(f[-1]))].reshape(-1, 3)                    # one foot: out to its own side, and forward or back of its pair
            aside, ahead = (spots.mean(0)-middle)[[0, 2]]
            spots[:, 0] += 30*cand_wide*np.sign(aside)*(abs(aside) > .5)
            spots[:, 2] += 30*STAGGER*(cand_wide/WIDE if WIDE > 0 else 0.)*(np.sign(ahead) if abs(ahead) > 2 else np.sign(aside))
            k += len(f[-1])
        for k, b in enumerate(limbs):
            middle_l = (masses[b] @ parts0[b]/masses[b].sum()-at0[b[0]])
            aside = (masses[b] @ parts0[b]/masses[b].sum())[0]-d.center_of_mass()[0]
            if abs(aside) > .05*d.tall:
                goal[m+3+3*len(held)+k] += 3*np.sign(aside)*out*2*np.linalg.norm(middle_l)/d.tall
        x = np.zeros(n+6)
        x[:n] = .15*leg*(low+high)                                              # a straight knee does not know which way to bend
        for _ in range(rounds):
            now = state(x)
            slope = np.stack([(state(x+1e-5*e)-now)/1e-5 for e in np.eye(n+6)], 1)
            step = goal-now+slope @ x                                           # the least change that gets there, from where it stood
            a = slope*free
            x = x+.5*(free*(a.T @ np.linalg.solve(a @ a.T+1e-3*np.eye(len(a)), step))-x)
            x[:n] = np.clip(x[:n], .9*np.minimum(low, 0), .9*np.maximum(high, 0))
        angles = d.angles.copy()
        angles[pins] += x[:n]
        r1, at1 = skeleton.forward(angles, d.root+x[n:n+3], _turn(x[n+3:]) @ d.turn)
        posed = at1[on[rows]]+np.einsum("bij,bj->bi", r1[on[rows]], d.contact_at[rows])
        max_tilt, kk = 0.0, 0
        for fi, f in enumerate(standing):
            tilt = float(np.ptp(posed[kk:kk+len(f[-1]), 1])) - rest_ptp[fi]
            max_tilt = max(max_tilt, tilt)
            kk += len(f[-1])
        leg_max = float(np.abs(x[:n][leg]).max()) if leg.any() else 0.0
        return x[:n], max_tilt, leg_max

    # Automatically narrow `wide` whenever kinematic leg limits would pry a standing foot sole off level
    best = None
    for scale in (1.0, 0.5, 0.25, 0.0):
        cand, max_tilt, leg_max = _solve(wide * scale)
        best = cand
        if max_tilt <= 0.006 * d.tall and leg_max <= 0.85:
            return cand
    return best


def _up(parent, i):
    out = []
    while i >= 0:
        out.append(i)
        i = parent[i]
    return out


def _turn(w):
    angle = np.linalg.norm(w)
    k = np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]])
    return np.eye(3)+(np.sin(angle)/angle*k+(1-np.cos(angle))/angle**2*k @ k if angle > 1e-12 else k)


class Crouch:
    """The dial of the crouch in `instinct.ease`: `strength` 1 is the whole of it at full alarm; 0 leaves the creature as it stands."""

    def __init__(self, one):
        self.one, self.pose = one, one.spans["stand"]

    def found(self):
        return self.one.spans["ease_bend"]

    @property
    def strength(self):
        return self.one.spans["ease_set"][3]

    @strength.setter
    def strength(self, x):
        self.one.spans["ease_set"][3] = x

    @property
    def amount(self):
        return self.one.spans["ease_set"][5]
