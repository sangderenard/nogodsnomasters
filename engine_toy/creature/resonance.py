"""Cancelling a body's shake: what every joint's LOCATION is doing at its resonance, and the force that opposes it.

A window of joint locations goes through an FFT. The band's power is how hard each joint shakes (RMS). One
sample's turn of a bin's phase is the shake's true frequency, between bins as well as on them, so the shake can
be carried forward to the moment a drive will answer it. The force that opposes it there is the compensation vector. It
is held, turning at the shake's own frequency, and grows by what shake is left, so a steady shake is cancelled
and not only damped. The joints' lever arms make it drive torque.

`phasors` and `cancel` are laws like law.py's: fixed shapes, no branches, the same text on NumPy and AbstractTensor.
"""
from __future__ import annotations

import numpy as np

from . import law

#: samples looked at, and the bins that are shake: below them is sway and the pose itself, which balance owns
WINDOW, BINS = 32, (2, 12)
#: how much of the shake's own inertia force is put against it, how much of that is added to the held vector every
#: sample and how much of the held vector is let go, and the least shake worth answering (m, RMS)
GAIN, GATHER, RELEASE, LEAST = .3, .2, .02, 2e-5


def basis(window=WINDOW, bins=BINS):
    """The windowed transform about the window's middle, as real tables: samples by bins."""
    n = np.arange(window)-.5*(window-1)
    hann = .5+.5*np.cos(2*np.pi*n/window)
    turn = 2*np.pi*np.arange(*bins)/window
    return {"cos": hann[:, None]*np.cos(np.outer(n, turn)), "sin": -hann[:, None]*np.sin(np.outer(n, turn)), "turn": turn,
            "hann": hann, "at": n, "power": 2./(window*(hann**2).sum()), "half": .5*(window-1)}


def phasors(xp, k, x):
    """Real and imaginary parts, (bins, signals), of a window (samples, signals)."""
    return k["cos"].swapaxes(0, 1) @ x, k["sin"].swapaxes(0, 1) @ x


def cancel(xp, k, now, before, lead):
    """(RMS, velocity per sample at `lead` samples from now, the same a quarter turn on, turn per sample) of each signal's shake.

    `now` and `before` are windows one sample apart. Every bin that sees the shake gives its own estimate of it,
    and they are averaged by power, so nothing is chosen by a comparison.
    """
    a, b = phasors(xp, k, now)
    c, d = phasors(xp, k, before)
    power = a*a+b*b
    bins, signals = power.shape
    # how far past its own bin's turn each phase went in the one sample: the shake's offset from the bin
    size = xp.sqrt(power*(c*c+d*d))+1e-30
    re, im = (a*c+b*d)/size, (b*c-a*d)/size
    cos1, sin1 = xp.cos(k["turn"]).reshape(bins, 1), xp.sin(k["turn"]).reshape(bins, 1)
    slip = im*cos1-re*sin1
    slip = slip+slip*slip*slip/6.
    most = 1.5*k["bin"]
    slip = xp.minimum(most+0.*slip, xp.maximum(-1.*most+0.*slip, slip))
    turn = k["turn"].reshape(bins, 1)+slip
    # the window's own gain that far off the bin
    samples = k["at"].shape[0]
    gain = xp.sum(k["hann"].reshape(samples, 1, 1)*xp.cos(k["at"].reshape(samples, 1, 1)*slip.reshape(1, bins, signals)), axis=0)
    ahead = turn*(k["half"]+lead)
    u, v = xp.cos(ahead), xp.sin(ahead)
    # d/dt of 2/gain Re((a+ib) e^(i turn t)), at the moment asked for
    speed, quarter = -2.*turn*(a*v+b*u)/gain, -2.*turn*(a*u-b*v)/gain
    near = 1.-slip*slip/(most*most)                 # a bin that far off hardly sees the shake: leave it out
    weight = power*power*near*near
    total = xp.sum(weight, axis=0)+1e-300
    return (xp.sqrt(k["power"]*xp.sum(power, axis=0)), xp.sum(weight*speed, axis=0)/total, xp.sum(weight*quarter, axis=0)/total, xp.sum(weight*turn, axis=0)/total)


def lever_torque(xp, axes, pins_at, joints_at, carries, force):
    """What forces at joint locations ask of each pin: axis . (arm x force), over the joints it carries."""
    n, j = axes.shape[0], joints_at.shape[0]
    arm = joints_at.reshape(j, 1, 3)-pins_at.reshape(1, n, 3)
    push = force.reshape(j, 1, 3)+0.*arm
    return xp.sum(xp.sum(xp.cross(arm, push)*axes.reshape(1, n, 3), axis=2)*carries, axis=0)


class Canceller:
    """Watches a body's joint locations and answers with a setpoint offset for every simulated pin."""

    def __init__(self, dynamics, hz, *, lead=1., tensors="numpy"):
        self.d, self.hz, self.lead, self.gain, self.gather = dynamics, float(hz), float(lead), GAIN, GATHER
        self.xp = xp = law.tensors(tensors)
        self.k = {name: xp.array(value) for name, value in basis().items()}
        self.k["bin"] = 2*np.pi/WINDOW
        d = dynamics
        self.joints = d.bodies[1:]                         # the hips are the body's root, not a joint
        self.carries = d.carries[1:]
        self.stiffness = xp.host(d.constants["stiffness"])
        self.reset()

    def reset(self):
        self.seen, self.window = 0, np.zeros((WINDOW+1, 3*len(self.joints)))
        self.rms, self.hertz, self.force = np.zeros(len(self.joints)), np.zeros(len(self.joints)), np.zeros((len(self.joints), 3))
        self.held = np.zeros((2, len(self.joints), 3))      # the held vector, and itself a quarter turn on

    def watch(self, rotations, positions):
        """One more sample. Returns the setpoint offset (rad) of each simulated pin, zero until the window is full."""
        d, xp = self.d, self.xp
        self.window = np.roll(self.window, -1, axis=0)
        at = positions[self.joints]
        self.window[-1] = (at-positions[0]).ravel()
        self.seen += 1
        if self.seen <= WINDOW:
            return np.zeros(len(d.pins))
        middle = self.window.mean(0)
        rms, speed, quarter, turn = map(xp.host, cancel(xp, self.k, xp.array(self.window[1:]-middle), xp.array(self.window[:-1]-middle), self.lead))
        rms, speed, quarter, turn = (x.reshape(-1, 3) for x in (rms, speed, quarter, turn))
        self.rms = np.sqrt((rms**2).sum(1))
        self.hertz = (turn*rms**2).sum(1)/np.maximum((rms**2).sum(1), 1e-30)*self.hz/(2*np.pi)
        heed = self.rms/(self.rms+LEAST)
        against = -self.gain*d.mass[1:, None]*turn*self.hz**2*heed[:, None]*np.array([speed, quarter])
        real, imaginary = self.held
        c, s = np.cos(turn), np.sin(turn)
        self.held = (1-RELEASE)*np.array([c*real+s*imaginary, c*imaginary-s*real])+self.gather*against
        self.force = against[0]+self.held[0]
        axes = d.skeleton.pin_axes(d.angles, rotations)[d.pins]
        torque = xp.host(lever_torque(xp, xp.array(axes), xp.array(positions[d.pin_bone]), xp.array(at), xp.array(self.carries), xp.array(self.force)))
        return torque/self.stiffness
