"""The layer that steers the balance solver: what the school's brain knows at a joint, through two small linear layers with bias and tanh,
says how strong each law is there, how much the solver cares for each thing it balances, and a little effort of its own.

Its last layer starts at nothing, and then every answer is 0: the solver exactly as it was written. What it learns is where to depart
from that. The brain under it is the school's own (`school.forward`), as taught, and is not moved.
"""
import numpy as np
from creature import aware, nerves, school

#: what is said of every joint, 0 to twice as strong: the laws that take a strength for each (live.LAWS; counterweights have none in the sum).
#: 1 for those that are off as a creature stands: they begin at 0, and only an answer above 0 turns them on
LAWS = {"scale_balance": 0, "scale_settle": 0, "scale_slack": 1, "scale_brace": 1, "scale_yields": 1, "scale_crouch": 1, "let_go": 1}
#: what those are off by, and what a page's buttons (live.DIALS) turn them on to, in the same order: (span, which, value)
DIALS = ("ease_set", 0, .6), ("ease_set", 1, 1.), ("ease_set", 2, 1.), ("ease_set", 3, 1.), ("adrift", 0, aware.LETS)
#: what is said once, by the brain's own row, a tenth to ten times: how much the one sum (whole.KNOBS) cares
CARES = "weight", "height", "chest", "head", "pose"
SAYS = len(LAWS)+1+len(CARES)                     # the one between is the joint's own effort
WIDE = 16
TRUNK = tuple(school.BASE)+("A", "C")
OWN = {"L": (nerves.HIDDEN, WIDE), "b": (1, WIDE), "M": (WIDE, SAYS), "c": (1, SAYS)}


def forward(x, near, up, down, branch, brain, worth, judged, parted, every, E, S1, G1, N1, U1, D1, I1, W1, S2, G2, N2, U2, D2, I2, W2, S3, G3, N3, U3, D3, I3, W3, A, C, P, Q, V, R, L, b, M, c):
    """(nodes, SAYS), each -1 to 1."""
    e = school.forward(x, near, up, down, branch, brain, worth, judged, parted, every, E, S1, G1, N1, U1, D1, I1, W1, S2, G2, N2, U2, D2, I2, W2, S3, G3, N3, U3, D3, I3, W3, A, C, P, Q, V, R)
    return ((e@L+b).tanh()@M+c).tanh()


def network():
    from learning_chips import Network, Port
    t, h = nerves.NODES, nerves.HIDDEN
    bare = {"worth": (t, h), "judged": (t, h), "parted": (h, h), "every": (h, 1), "P": (h, h), "Q": (1, h), "V": (h, school.JUDGES), "R": (school.JUDGES, h)}
    of_school = {p.name: p.shape for p in school.network(1).ports}
    names = forward.__code__.co_varnames[:forward.__code__.co_argcount]
    return Network("creature_steer", forward, tuple(Port(n, {**of_school, **bare, **OWN}[n], n in OWN) for n in names))


def given(asks, weights):
    """What the chip is given beside `x` and its own layers: the school's brain, with every one of its cells heard instead of its heads."""
    h, t = nerves.HIDDEN, nerves.NODES
    return {**{n: asks[n] for n in ("near", "up", "down", "branch", "brain")}, **{n: weights[n] for n in TRUNK}, "worth": np.ones((t, h)), "judged": np.zeros((t, h)), "parted": np.eye(h),
            "every": np.ones((h, 1)), "P": np.eye(h), "Q": np.ones((1, h)), "V": np.zeros((h, school.JUDGES)), "R": np.zeros((school.JUDGES, h))}


def fresh(seed=0):
    r = np.random.default_rng(seed)
    return {"L": r.normal(size=OWN["L"])/np.sqrt(nerves.HIDDEN), "b": .3*r.normal(size=OWN["b"]), "M": np.zeros(OWN["M"]), "c": np.zeros(OWN["c"])}
