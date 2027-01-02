"""law.tick, one real animal, as a tensor program: every constant and state an input, the layout's index arrays fixed."""
import os, sys, pathlib, time
sys.path[:0] = [os.environ["TURING"], os.environ["CREATURES"], os.path.join(os.environ["WORKSPACE"], "spectral-analyzer")]
import src.transmogrifier.ssa
import numpy as np
from creature import law, anybody, window, dynamics
from src.common.tensors.accelerator_backends.ssa_backend import SSATensorOperations as O, SSATensorProgram
FILES = {f.stem.replace("-", " ").capitalize(): f for _, g, f in window.stock() if g in (0, 1)}
STATE = "q", "hips", "turn", "v", "want"
def animal(name):
    s = anybody.load(FILES[name]); s = getattr(s, "skeleton", s)
    return dynamics.Dynamics(s, tensors="numpy")
def given(d):
    n = len(d.pins); k = {"k_"+a: np.asarray(b, float) for a, b in d.constants.items()}
    flat = {"height": np.array([d.skeleton.floor]), "x0": np.array([-1e3]), "x1": np.array([1e3]), "z0": np.array([-1e3]), "z1": np.array([1e3])}
    st = {"q": np.zeros(n), "hips": np.array(d.skeleton.heads[0], float), "turn": np.eye(3), "v": np.zeros(6+n), "want": np.zeros(n)}
    return {**st, **k, **{"s_"+a: b for a, b in flat.items()}}
def call(xp, d, x, dt, powered=1.):
    k = {a[2:]: v for a, v in x.items() if a.startswith("k_")}; s = {a[2:]: v for a, v in x.items() if a.startswith("s_")}
    out = law.tick(xp, d.plan, k, x["q"], x["hips"], x["turn"], x["v"], x["want"], powered, s, dt)
    return {**out, "turn": turned(xp, x["turn"], out["velocity"], dt)}
def turned(xp, turn, v, dt):
    """The hips' rotation after the tick, as live.SETTLE has it (Cayley: it stays a rotation)."""
    u = v[3:6]*(.5*dt); none = 0.*u[0:1]; x, y, z = u[0:1], u[1:2], u[2:3]
    about = xp.concatenate([none, -1.*z, y, z, none, -1.*x, -1.*y, x, none]).reshape(3, 3); once = about @ turn
    return turn + (2./(1.+xp.sum(u*u))) * (once + about @ once)
