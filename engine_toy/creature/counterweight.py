"""Counterweights: the limbs that carry nothing, swung to turn the weight back when the ground alone cannot.

A standing body is a mass on a lever of height h, and falls at w = sqrt(g/h). Where its weight is heading is
x = place + speed/w, from where it should stand. The ground's push at p and a turning of the body H' act on it as one
point, p - H'/(m g): the illusory centre. It comes back as fast as it can without rocking past when that point is at 2x,
the critical case of x" + 2w x' + w^2 x = 0, and there is no strength to choose.

Two things are asked of a swing and kept apart: the push it gives the weight, and all the turning it makes about the edge, the
limb's own spin with it. Round in circles is worth nothing at a steady pace; a circle only meets no stop.

The ground pushes only inside the footprint. While x is inside it the push is enough. What of x hangs over the edge is
owed twice over by turning, so by whatever is free to swing: head, trunk, arms, tail. Legs are for catching. Of all swings that
pay it, this is the one that takes least motion energy (Gauss's principle): light long limbs first, as far as each reaches.
A swing only borrows. When nothing hangs over the edge any more every limb is brought back, critically damped too.
"""
from __future__ import annotations

import numpy as np

from . import law, resonance

#: how much of the way to the edge of the footprint the ground is trusted with
EDGE = .85
#: how much of a joint's torque, and of the room to its stops, a swing may use
STRENGTH, ROOM = .8, .9
#: how much of the overhang the limbs push the weight back by, and how much turning about the edge they take up. A fall is put off
#: longest by turning alone: by 221 ms (person), 123 (horse), 67 (theropod), 40 (hen), the median of 13 to 16 falls each
PUSH, TURN = 0., 1.
#: how many times heavier a joint is at its stop or its top speed
#: At 30 a limb goes round instead of stopping, which so far holds no more of a shove than 0
CROWD = 0.
#: a joint with less room than this each way (rad) hits its stop before the swing has paid, and gives it all back
STROKE = 1.
#: lengths and speeds below are for a weight 1 m up, and go with its height
#: an overhang (m) that keeps the limbs out rather than coming back
AWAY = .01
#: a weight this near where it should be (m), and this slow (m/s), asks nothing of the limbs; a limb this near home (rad) is home
STILL, HOME = .02, 1e-3
#: what a turn costs whatever it moves, as so much of the mean joint's inertia. By motion energy alone a hand is as cheap to throw as the
#: arm is, and buys nothing: at 1e-4 a person's hands went stop to stop in a tenth of a second. Where to start: it is trained by creature
COST = 3.
#: a joint whose limb carries this much of the weight is a leg to stand on, not a counterweight
BEARS = .02


def swinging(axes, pins_at, nodes_at, spots, root, carries, spot_carries, load, near, goal, mass, rotor, stiffness, damping, catches, peak, quick, low, high, hips, rates,
             part_turn, part_spin, away, going, ones_n, ones_6, side, six, every, two, four, step, size, snag, each, to_hips, to_pins, to_push, to_away, to_going, cost):
    """(torque, how far each joint has been swung from its pose, how fast), a row of 3 x pins.

    `part_turn` is how every part turns with the hips and with each joint, `part_spin` the same through its own moment of inertia.
    `nodes_at` are the centres of mass, `near` the footholds that can be pushed on, `hips` how the hips move and turn, `catches` 1 for every joint a foot hangs from.
    """
    reach, hung, carried, follow = resonance.planted(side, six, snag, ones_6, axes, pins_at, nodes_at, spots, root, carries, spot_carries, load)
    ones, goes = 0.*mass+1., to_hips @ follow+to_pins                                  # a turn of each joint, and what the hips do for it
    # every part's own moment, `part_spin` (joint by part's x, y, z), beside its mass on its lever
    inertia = goes.transpose(0, 1) @ (part_turn @ part_spin.transpose(0, 1)) @ goes
    for j in reach:
        inertia = inertia+j.transpose(0, 1) @ (mass*j)
    own = [(part_spin @ each[:, i:i+1]).transpose(0, 1) @ goes for i in range(3)]
    heft = ones_n @ (inertia*every) @ ones_n.transpose(0, 1)
    inertia = inertia+every*rotor+every*(cost*heft/rotor.shape[1])
    total = ones.transpose(0, 1) @ mass
    share = (mass/total).transpose(0, 1)
    at = [share @ (nodes_at @ side[:, i:i+1]) for i in range(3)]
    speed = [share @ (h @ rates.transpose(0, 1)+c @ hips.transpose(0, 1)) for h, c in zip(hung, carried)]
    spot = [spots @ side[:, i:i+1] for i in range(3)]
    count = near.transpose(0, 1) @ near+1e-9
    tall = _above(at[1]-(near.transpose(0, 1) @ spot[1])/count-.3*size)+.3*size
    pace = (law.GRAVITY/tall).sqrt()
    # where the weight is heading, and how much of that hangs over the footprint's edge
    x, z = at[0]-goal @ two[:, 0:1]+speed[0]/pace, at[2]-goal @ two[:, 1:2]+speed[2]/pace
    far = (x*x+z*z+1e-12*size*size).sqrt()
    x, z = x/far, z/far
    along = near*(10./size)*_above((spot[0]-goal @ two[:, 0:1])*x+(spot[2]-goal @ two[:, 1:2])*z)
    most = along*along
    most = most*most*most*most
    edge = .1*size*(ones_like(most) @ (most*along))/(ones_like(most) @ most+1e-30)          # the farthest foothold that way
    over = 2.*_above(far-EDGE*edge)
    # only a limb that bears no weight can be swung, and never a leg: one in the air is there to catch the fall
    bears = (load.transpose(0, 1) @ spot_carries)/BEARS
    bears = bears*bears
    free = (1.-catches)/(1.+bears*bears)
    # all the turning a joint makes about the edge it would tip over, the limb's own spin with it, as so much push on the weight
    node, floor = [nodes_at @ side[:, i:i+1] for i in range(3)], at[1]-tall
    rise, ahead, aside = (node[1]-floor)/tall, (node[0]-goal @ two[:, 0:1]-edge*x)/tall, (node[2]-goal @ two[:, 1:2]-edge*z)/tall
    turns = share @ (rise*reach[0]-ahead*reach[1])-own[2]/(total*tall), share @ (rise*reach[2]-aside*reach[1])+own[0]/(total*tall)
    moves = share @ reach[0], share @ reach[2]
    ways = 0.
    for i, row in enumerate((moves[0], moves[1], turns[0], turns[1])):
        ways = ways+(free*row).transpose(0, 1) @ four[i:i+1]
    # a joint near its stop, or its top speed, and still going that way grows heavy: the swing passes to the joint across it,
    # and the limb goes round instead of stopping
    middle, room = .5*(low+high), .5*(high-low)
    out, fast = (away-middle)/room, going/quick
    toward = .5*(1.+out*fast/(out*out*fast*fast+1e-4).sqrt())
    out, fast = out*out, fast*fast
    heavy = 1.+STROKE*STROKE/(room*room)+CROWD*(toward*out*out*out*out+fast*fast*fast*fast)
    held = inertia*(free.transpose(0, 1) @ free)+every*(1.-free*free)+every*((heavy-1.)*(ones_n @ (inertia*every)))
    best = resonance._solved(held, ways, every, ones_n, resonance.ROUNDS)*free.transpose(0, 1)
    got = ways.transpose(0, 1) @ best
    got = got+four*(1e-3*got)+four*(6e-4/total)
    owed = pace*pace*over
    ask = -PUSH*owed*(x*four[0:1]+z*four[1:2])+TURN*owed*(x*four[2:3]+z*four[3:4])
    want = (best @ resonance._solved(got, ask.transpose(0, 1), four, 0.*ask+1., resonance.BASE_ROUNDS)).transpose(0, 1)
    want = resonance._within(want, STRENGTH*peak/(ones_n @ (inertia*every)))
    rest = AWAY*AWAY*size*size/(AWAY*AWAY*size*size+over*over)
    hurry = want-rest*(pace*pace*away+2.*pace*going)
    there = middle+resonance._within(away+step*(going+step*hurry)-middle, room)
    pace_now = (there-away)/step
    push = stiffness*there+resonance._within(hurry @ inertia+damping*pace_now, STRENGTH*peak)
    return push @ to_push+there @ to_away+pace_now @ to_going


def ones_like(column):
    return (0.*column+1.).transpose(0, 1)


def _above(x):
    return .5*(x+(x*x).sqrt())


def tables(pins, parts):
    pick, free = np.eye(3*pins), np.eye(6+pins)
    return {"each": np.tile(np.eye(3), (parts, 1)), "to_hips": free[:, :6], "to_pins": free[:, 6:],
            "side": np.eye(3), "six": np.eye(6), "every": np.eye(pins), "two": np.eye(2), "four": np.eye(4), "ones_n": np.ones((1, pins)), "ones_6": np.ones((1, 6)),
            "to_push": pick[:pins], "to_away": pick[pins:2*pins], "to_going": pick[2*pins:]}


def vary(r, given):
    """Bodies falling, with their limbs part way out: what the chip is held to the NumPy law on."""
    tall = given["size"][0, 0]
    pace = tall**-.5
    out = {n: scale*r.normal(size=given[n].shape) for n, scale in (("hips", .2*pace*np.array([[tall]*3+[1.]*3])), ("rates", .2*pace), ("away", .02), ("going", .2*pace))}
    return {**out, "goal": given["goal"]+.05*tall*r.normal(size=(1, 2))}


def eager(**given):
    return np.asarray(swinging(**{n: np.asarray(v, float).view(resonance._Plain) for n, v in given.items()}))
