"""The righting effort, worked out on purpose: where the ground should push, and what every drive owes for it.

A standing body is a mass on a lever. Its weight falls at `now + lead*drift`, and the ground can only push inside
the feet. So: choose the point under the feet that turns the fall round, share the body's weight among the
contacts so that it bears there, and ask each pin for exactly the torque that holds its own part of the body up
against that push. That one solve is the gravity load, the lever and the illusory centre together, for any pose.
What no choice of contacts can give is left to the trunk (`left`, the lever still unanswered, in metres).
"""
from __future__ import annotations

import math

import numpy as np

from . import law
from .resonance import lever_torque

GRAVITY = 9.81
#: how far past the fall the ground's push is put, for where the weight is and for where it is going (m/m). The
#: drives' own stiffness already pushes back on a lean, so 1 of the first is the load exactly held
CATCH, CHASE = 1., 1.
#: a contact this near the lowest one can be pushed on, loaded or not (m)
NEAR = .012
ROUNDS = 40


def share(xp, at, wanted, weight, inside, tall=1.):
    """Upward push at each contact, adding up to the weight and bearing at `wanted` (x, z) as nearly as they can.

    Projected gradient on the pushes: all are upward, and only contacts with `inside` = 1 may push.
    """
    n = at.shape[0]
    x = (at-wanted.reshape(1, 2))/(.1*tall)
    count = xp.sum(inside)
    push = inside/count
    pace = .5/(xp.sum(inside*xp.sum(x*x, axis=1))+1.)
    for _ in range(ROUNDS):
        miss = xp.sum(push.reshape(n, 1)*x, axis=0)
        push = push-pace*(x @ miss)-pace*.01*(push-inside/count)
        push = xp.maximum(push, 0.*push)*inside
        push = push/(xp.sum(push)+1e-12)
    return weight*push


def owed(xp, axes, pins_at, coms, masses, carries, contacts_at, contact_carries, force):
    """The torque each pin owes: its load of weight, less what the ground's push already does for it."""
    down = xp.stack([0.*masses, -GRAVITY*masses, 0.*masses], 1)
    return -1.*lever_torque(xp, axes, pins_at, coms, carries, down)-lever_torque(xp, axes, pins_at, contacts_at, contact_carries, force)


class Righting:
    """The intentional controller: a setpoint offset for every simulated pin, solved from the body as it is."""

    def __init__(self, dynamics, *, tensors="numpy"):
        self.d, self.xp = dynamics, law.tensors(tensors)
        self.stiffness = self.xp.host(dynamics.constants["stiffness"])
        self.wanted = self.left = None

    def effort(self, rotations, positions, weight, drift):
        """(offsets, rad) for the asked stance, given where the weight is and how it is moving."""
        d, xp = self.d, self.xp
        i = d.bodies[d.contact_body]
        at = positions[i]+np.einsum("cij,cj->ci", rotations[i], d.contact_at)-d.contact_radius[:, None]*[0., 1., 0.]
        inside = (at[:, 1] < at[d.contact_n > d.felt, 1].min(initial=np.inf)+NEAR*d.tall).astype(float)
        if d.contact_n.sum() < d.felt:
            return np.zeros(len(d.pins))
        floor = (at[:, 1]*inside).sum()/inside.sum()
        # a mass on a lever falls away from its support at sqrt(g/h): where it is heading is what must be caught
        pace = math.sqrt(GRAVITY/max(weight[1]-floor, .3*d.tall))
        goal = d.goal(rotations, positions)
        self.wanted = (goal+CATCH*(weight-goal)+CHASE*drift/pace)[[0, 2]]
        total = d.mass.sum()*GRAVITY
        up = xp.host(share(xp, xp.array(at[:, [0, 2]]), xp.array(self.wanted), total, xp.array(inside), d.tall))
        bears = (up[:, None]*at[:, [0, 2]]).sum(0)/up.sum()
        self.left = self.wanted-bears
        # the push goes through the weight, so it holds the body up without spinning it
        lean = (weight[[0, 2]]-bears)/max(weight[1]-floor, .3*d.tall)
        force = np.stack([up*lean[0], up, up*lean[1]], 1)
        axes = d.skeleton.pin_axes(d.angles, rotations)[d.pins]
        coms = positions[d.bodies]+np.einsum("bij,bj->bi", rotations[d.bodies], d.com)
        torque = owed(xp, *map(xp.array, (axes, positions[d.pin_bone], coms, d.mass, d.carries, at, d.carries[d.contact_body], force)))
        return xp.host(torque)/self.stiffness
