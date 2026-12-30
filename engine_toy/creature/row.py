"""One creature as a row of a Nodus table: it holds its body and its state, and every turn it lives a little longer.

    python -m creature.row fox.glb out/                  # out/creature.pyrow, out/fox.body and out/fox.state
    python -m creature.row out/ --guests                 # the same for the House's own person and animals

`body` never changes. `state` is an input and an output, so it stays on the table between turns. `push_x` and `push_z` are a shove, in
metres a second, and `pose` is where every bone is: seven float32 a bone, its place and its turn (x, y, z, w), Y up, in metres,
in the order of the file's bones.

The step is live.py's compiled one. Its kernels are built once for all creatures, the first time any is asked for.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
if __package__ in (None, ""):                          # Nodus loads this file by its path
    if str(HERE.parents[1]) not in sys.path:
        sys.path.insert(0, str(HERE.parents[1]))
    __package__ = "creature"
    import creature                                    # noqa: F401

import numpy as np

from . import live
from .skeleton import quaternion

#: what a body is, and what of it goes on from one turn to the next; every other span is worked out anew each step
BODY = ("before", "axis", "offset", "free_slide", "body", "com", "tensor", "mass", "carries", "step", "lower", "upper", "peak", "top_speed", "rotor", "drag", "stiffness", "damping", "stop",
        "height", "x0", "x1", "z0", "z1", "answers", "rights", "trunk", "stance", "slew", "every", "every_at", "every_radius", "every_carries", "every_role", "every_share")
STATE = ("hips", "turn", "v", "q", "free_axis", "contact_n", "sense", "picked", "setpoint", "target")
#: the controller speaks on every other tick, so a creature is always left after a pair of them
PAIR_S = 1/120
PORTS = {"INPUT": (("body", "bytes"), ("state", "bytes"), ("push_x", "float64"), ("push_z", "float64"), ("step_s", "float64")), "OUTPUT": (("state", "bytes"), ("pose", "bytes"))}

_ONE = None


def pack(body):
    """(body, state): the bytes of a standing creature. `body` is an `anybody.Body`, at its own size."""
    alike, scale = body.alike()
    e = live.extents()
    spans, last, carrier = live.laid(alike, e)
    heads = alike.skeleton.heads
    bones = np.column_stack([last, heads, heads-heads[carrier]])
    return (np.concatenate([[scale, len(bones)], *(spans[n] for n in BODY), bones.ravel()]).tobytes(),
            np.concatenate([[0.], *(spans[n] for n in STATE)]).tobytes())


def step(body, state, push_x, push_z, step_s):
    """The row: (state, pose) after `step_s` seconds and a shove."""
    global _ONE
    if _ONE is None:
        _ONE = live.Live.blank(live.Herd([]))
    s = _ONE.spans
    given, now = np.frombuffer(body), np.frombuffer(state)
    scale, count = given[0], int(given[1])
    at = 2
    for name in BODY:
        s[name][:] = given[at:at+s[name].size]
        at += s[name].size
    bones = given[at:].reshape(count, 7)
    owed, at = now[0], 1
    for name in STATE:
        s[name][:] = now[at:at+s[name].size]
        at += s[name].size
    # it is solved at one size, where lengths are `scale` times its own and time runs by the root of that
    s["v"][[0, 2]] += push_x*math.sqrt(scale), push_z*math.sqrt(scale)
    owed += max(step_s, 0.)*math.sqrt(scale)
    pairs = int(owed/PAIR_S+1e-9)
    _ONE.ticks = 0
    for _ in range(2*pairs):
        _ONE.tick()
    _ONE.runs["motion"].run()                          # where that leaves every bone
    after = np.concatenate([[owed-pairs*PAIR_S], *(s[n] for n in STATE)])
    if not np.isfinite(after).all():
        raise ValueError("the creature's solve ran away")
    last = bones[:, 0].astype(int)
    turns = s["frame"].reshape(-1, 3, 3)[last]
    places = (s["pivot"].reshape(-1, 3)[last]+np.einsum("bij,bj->bi", turns, bones[:, 4:]))/scale
    pose = np.column_stack([places, [quaternion(r) for r in turns]]).astype("<f4")
    return after.tobytes(), pose.tobytes()


def descriptor():
    """This row for Nodus: include/python_row_tool.h, version 2."""
    lines = ["NODUSPYROW 2", "MODE INTERPRETED", 'TOOL_ID "nodus.creature.step"', 'TOOL_NAME "Creature"', f'SOURCE "{HERE.as_posix()}"', 'MODULE "_nodus_creature"', 'CALLABLE "step"']
    return "\n".join(lines+[f'{way} "{name}" {kind}' for way, ports in PORTS.items() for name, kind in ports])+"\n"


def main(args):
    import tempfile
    from . import anybody, toys
    guests = "--guests" in args
    *files, out = [a for a in args if a != "--guests"]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out/"creature.pyrow").write_text(descriptor(), encoding="utf-8")
    with tempfile.TemporaryDirectory() as made:
        if guests:
            import subprocess
            subprocess.run([sys.executable, HERE.parents[1]/"guest_avatars/build.py", made], check=True)
            files += [Path(made)/f"{k}.glb" for k in toys.KIN]
        for file in map(Path, files):
            body = toys.load(file) if file.stem in toys.KIN else anybody.load(file)
            for kind, data in zip(("body", "state"), pack(body)):
                (out/f"{file.stem}.{kind}").write_bytes(data)
            print(out/file.stem, len(body.skeleton.bones), "bones")


if __name__ == "__main__":
    main(sys.argv[1:])
