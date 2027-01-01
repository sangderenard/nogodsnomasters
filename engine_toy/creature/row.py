"""One creature as a row of a Nodus table: it holds its body and its state, and every turn it lives a little longer.

    python -m creature.row fox.glb out/                  # out/creature.pyrow, out/fox.body and out/fox.state
    python -m creature.row out/ --guests                 # the same for the House's own person and animals

`body` never changes. `state` is an input and an output, so it stays on the table between turns. `push_x` and `push_z` are a shove, in
metres a second, and `pose` is where every bone is: seven float32 a bone, its place and its turn (x, y, z, w), Y up, in metres,
in the order of the file's bones.

The step is live.py's compiled one. Its kernels are built once for all creatures, the first time any is asked for.
"""
from __future__ import annotations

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
BODY = (
    "before", "axis", "offset", "free_slide", "body", "com", "tensor", "mass", "carries", "step",
    "lower", "upper", "peak", "top_speed", "rotor", "drag", "stiffness", "damping", "stop",
    "height", "x0", "x1", "z0", "z1", "answers", "rights", "trunk", "stance", "slew",
    "every", "every_at", "every_radius", "every_carries", "every_role", "every_share", "ghost_at",
    "around", "eye_at", "eye_way", "foot_bone", "foot_k", "foot_many", "foot_of", "foot_side",
    "leg_first", "leg_of", "let_go", "shift_k",
    "ease_bend", "ease_ears", "ease_out", "ease_reach",
    "hurt_set", "hurt_weight", "shake_free", "shake_set",
    "scale_balance", "scale_brace", "scale_crouch", "scale_settle", "scale_slack", "scale_yields",
    "yoke_ends", "yoke_full", "yoke_lump", "yoke_to", "yoke_unit",
)
STATE = (
    "hips", "turn", "v", "q", "free_axis", "contact_n", "sense", "picked", "setpoint", "target",
    "stand", "sway", "want", "known", "said", "tension", "firm", "soak", "effort", "shaken", "torque",
    "whole_set", "whole_home", "whole_feet", "whole_grip", "whole_kick", "whole_pull", "whole_y", "whole_z",
    "adrift", "stride", "shift", "leap", "tip", "foot_brace", "foot_goal", "foot_load", "foot_now", "foot_rest",
    "shift_brace", "shift_goal", "shift_rest", "ease_set", "ease_felt", "ease_gave", "ease_used",
    "calm_set", "calm_out", "rest_set", "yoke",
    "hurt_bears", "hurt_now", "hurt_quick", "hurt_slow", "hurt_sum", "hurt_worst",
    "shake_seed", "shake_soft", "shake_slow", "shake_fast", "shake_one", "shake_two",
    "cord_set", "cord_at", "cord_was",
)
PORTS = {"INPUT": (("body", "bytes"), ("state", "bytes"), ("push_x", "float64"), ("push_z", "float64"), ("step_s", "float64")), "OUTPUT": (("state", "bytes"), ("pose", "bytes"))}

_ONE = None


def pack(body):
    """(body, state): the bytes of a standing creature. `body` is an `anybody.Body`, at its own size."""
    e = live.extents()
    spans, last, carrier = live.laid(body, e)
    heads = body.skeleton.heads
    bones = np.column_stack([last, heads, heads-heads[carrier]])
    return (np.concatenate([[len(bones)], *(spans[n] for n in BODY), bones.ravel()]).tobytes(),
            np.concatenate([[0.], *(spans[n] for n in STATE)]).tobytes())


def step(body, state, push_x, push_z, step_s):
    """The row: (state, pose) after `step_s` seconds and a shove."""
    global _ONE
    if _ONE is None:
        _ONE = live.Live.blank(live.Herd([]))
    s = _ONE.spans
    given, now = np.frombuffer(body), np.frombuffer(state)
    count, at = int(given[0]), 1
    for name in BODY:
        s[name][:] = given[at:at+s[name].size]
        at += s[name].size
    bones = given[at:].reshape(count, 7)
    owed, at = now[0], 1
    for name in STATE:
        s[name][:] = now[at:at+s[name].size]
        at += s[name].size
    s["v"][[0, 2]] += push_x, push_z
    # the controller speaks on every other tick, so a creature is always left after a pair of them
    pair = 2*s["step"][0]
    owed += max(step_s, 0.)
    pairs = int(owed/pair+1e-9)
    _ONE.ticks = 0
    for _ in range(2*pairs):
        _ONE.tick()
    _ONE.runs["motion"].run()                          # where that leaves every bone
    after = np.concatenate([[owed-pairs*pair], *(s[n] for n in STATE)])
    if not np.isfinite(after).all():
        raise ValueError("the creature's solve ran away")
    last = bones[:, 0].astype(int)
    turns = s["frame"].reshape(-1, 3, 3)[last]
    places = (s["pivot"].reshape(-1, 3)[last]+np.einsum("bij,bj->bi", turns, bones[:, 4:]))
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
