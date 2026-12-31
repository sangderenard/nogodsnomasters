"""Catching a fall with a foot: when the weight is heading past the edge of what it stands on, the foot that can best get there is
put down where the weight will be by then.

The weight on a fixed footing tips over like a stood-up pendulum. Where it is heading is x = place+speed/w, with w = sqrt(g/height),
and from a push point p it runs away as p+(x-p) e^(w t). A foot put at x stops it there. That is the mirror rule, the foot as far
beyond the weight as the old one is behind it, with the speed counted too: the two are the same when it tips over from rest.
"""
from __future__ import annotations

import math

import numpy as np

#: how long a foot is in the air (s for a weight 1 m up), how high it goes, and how far from under its hip it may land (of the weight's height)
AIR, LIFT, REACH = .30, .07, .62
#: how far past the edge the weight must be heading before a foot is lifted, and past where it is heading a foot is put (of the height)
EDGE, BEYOND = .0, .03
#: how much more a foot minds landing far from under its own hip than being carried far
OWN = 2.
AROUND = np.stack([np.cos(np.arange(24)*math.pi/12), np.sin(np.arange(24)*math.pi/12)])


def over(point, spots):
    """How far `point` is outside the hull of `spots` (x, z); less than 0 inside."""
    return (point @ AROUND-(spots @ AROUND).max(0)).max()


class Stepping:
    """Watches one creature of a herd. `strength` 0 leaves its feet where they are."""

    def __init__(self, one, strength=0.):
        self.one, self.strength = one, strength
        d, s, n = one.body.dynamics(), one.spans, len(one.spans["sway"])
        self.tall, self.beat = one.tall, one.tall**.5
        self.feet = [np.asarray(d.feet[f][-1], int) for f in range(len(d.feet))]
        carries = s["every_carries"].reshape(len(s["every"]), -1)[:, 6:6+n] > 0
        by = np.array([carries[rows].any(0) for rows in self.feet])
        self.legs = [np.flatnonzero(b & (by.sum(0) == 1)) for b in by]
        self.bone = [int(s["every"][rows[0]]) for rows in self.feet]
        self.foot, self.wait, self.steps = None, 0., 0
        # parameters, for training to set: how each foot moves, one number a foot
        k = len(self.feet)
        self.k = {name: np.full(k, value) for name, value in (("air", AIR), ("lift", LIFT), ("beyond", BEYOND), ("own", OWN), ("edge", EDGE))}

    def watch(self, seconds):
        s, tall, beat = self.one.spans, self.tall, self.beat
        if not self.strength:
            return
        sense, spots = s["sense"], self._spots()
        flat = spots[:, [0, 2]]
        w = math.sqrt(9.81/tall)
        com = np.array([sense[15], sense[16]])
        speed = sense[[12, 14]].copy()
        heading = com+speed/w
        ground = sense[41] if sense[41] < 1e5 else 0.
        bears = np.zeros(len(spots), bool)                                  # which are tracked changes as it moves: `picked` says
        bears[s["picked"][s["contact_n"] > .02*s["contact_n"].sum()].astype(int)] = True
        k = self.k
        self.wait -= seconds
        if self.foot is None:
            down = [f for f, rows in enumerate(self.feet) if bears[rows].any()]
            if self.wait > 0 or not down:
                return
            under = np.concatenate([flat[self.feet[f]] for f in down])
            if over(heading, under) < k["edge"].min()*tall:
                return
            best = None
            for f, rows in enumerate(self.feet):
                rest = [g for g in down if g != f]
                if not rest or not len(self.legs[f]):
                    continue
                air = k["air"][f]*beat
                goal = self._goal(f, rest, heading, w, air)
                hip = s["free_pivot"].reshape(-1, 3)[6+self.legs[f][0]][[0, 2]]+speed*air
                cost = k["own"][f]*np.linalg.norm(goal-hip)+np.linalg.norm(goal-flat[rows].mean(0))
                if best is None or cost < best[0]:
                    best = cost, f, rest
            if best is None:
                return
            _, f, self.rest = best
            self.foot, self.time, self.steps = f, 0., self.steps+1
            self.start = spots[self.feet[f]].mean(0)
            self.level = s["frame"].reshape(-1, 3, 3)[self.bone[f]].copy()
            self.end = self._goal(f, self.rest, heading, w, k["air"][f]*beat)
        f, rows, leg = self.foot, self.feet[self.foot], self.legs[self.foot]
        air = k["air"][f]*beat
        self.time += seconds
        t = self.time/air
        if (t > .6 and bears[rows].any()) or t > 1.6:                       # down: this is how it stands now
            for g, legs in enumerate(self.legs):
                if g == f or bears[self.feet[g]].any():
                    s["target"][legs] = s["setpoint"][legs] = self.one.crouch.pose[legs] = s["q"][legs]
            self.foot, self.wait = None, .04*beat
            return
        if t < .75:
            self.end = self._goal(f, self.rest, heading, w, air-self.time)
        self._carry(f, rows, leg, min(t, 1.), air, ground, max(t-1., 0.))

    def _spots(self):
        """Where every point that can touch the ground is, at its lowest."""
        s = self.one.spans
        on = s["every"].astype(int)
        at = s["pivot"].reshape(-1, 3)[on]+np.einsum("bij,bj->bi", s["frame"].reshape(-1, 3, 3)[on], s["every_at"].reshape(-1, 3))
        at[:, 1] -= s["every_radius"]
        return at

    def _goal(self, f, rest, heading, w, left):
        """Where the weight will be heading when this foot is down, if the others push it back as well as they can."""
        s = self.one.spans
        flat = self._spots()[:, [0, 2]]
        hold = np.concatenate([flat[self.feet[g]] for g in rest])
        push = hold[np.argmin(np.linalg.norm(hold-heading, axis=1))]
        away = (heading-push)*math.exp(w*max(left, 0.))
        goal = push+away*(1+self.k["beyond"][f]*self.tall/max(np.linalg.norm(away), 1e-9))
        hip = s["free_pivot"].reshape(-1, 3)[6+self.legs[f][0]][[0, 2]]+s["sense"][[12, 14]]*max(left, 0.)
        far = np.linalg.norm(goal-hip)
        return goal if far < REACH*self.tall else hip+(goal-hip)*REACH*self.tall/far

    def _carry(self, f, rows, leg, t, air, ground, late):
        """Drives set to take the foot along its way, as flat as it was."""
        s, tall = self.one.spans, self.tall
        at = self._spots()[rows].mean(0)
        share, rate = t*t*(3-2*t), 6*t*(1-t)/air
        rise = self.k["lift"][f]*tall
        want = np.array([self.start[0], self.start[1], self.start[2]])
        end = np.array([self.end[0], ground, self.end[1]])
        aim = want+share*(end-want)
        aim[1] += rise*4*t*(1-t)-.1*tall*late*2
        pace = rate*(end-want)
        pace[1] += rise*4*(1-2*t)/air
        axes, pins = s["free_axis"].reshape(-1, 3)[6+leg], s["free_pivot"].reshape(-1, 3)[6+leg]
        turn = self.level @ s["frame"].reshape(-1, 3, 3)[self.bone[f]].T
        tilt = .5*np.array([turn[2, 1]-turn[1, 2], turn[0, 2]-turn[2, 0], turn[1, 0]-turn[0, 1]])
        soft = .3*tall
        j = np.concatenate([np.cross(axes, at-pins).T, soft*axes.T])
        # the weight carries the foot along already. Not the hips' own turning: the leg makes that, and the two would drive each other
        carried = np.array([s["sense"][12], 0., s["sense"][14], 0., 0., 0.])
        back = j.T @ np.linalg.inv(j @ j.T+1e-3*tall*tall*np.eye(6))
        off = back @ np.concatenate([aim-at, soft*tilt])
        fast = back @ (np.concatenate([pace, np.zeros(3)])-carried)
        most = 12/self.beat
        fast = np.clip(fast, -most, most)
        goal = np.clip(s["q"][leg]+off, s["lower"][leg], s["upper"][leg])
        mine = goal-s["setpoint"][leg]+s["damping"][leg]/s["stiffness"][leg]*fast
        calm = self.one.calm
        was = s["sway"][leg].copy()
        s["sway"][leg] += self.strength*(mine-calm.torque[leg]/s["stiffness"][leg])
        calm.known[leg] += (s["sway"][leg]-was)*s["stiffness"][leg]+calm.torque[leg]
        calm.torque[leg] = 0.
