"""What every creature senses, suffers and does, written down for a network to learn from.

    python -m creature.record out/                       # every creature, every way of being troubled, a file each
    python -m creature.record out/ --only dog hen --runs 40

One file a creature, `<name>.npz`. The body it is about: `parent` (the pin each pin hangs from, -1 for the hips: the graph its
network is shaped by), `limits`, `peak`, `stiffness`, `kg`, `tall`. Then one row a sample, 30 a second for a weight 1 m up, in the
body's own measure (lengths of its height, times of its beat), each named in SENSED or DONE:

    sensed  joints, rates, felt (the share of its strength each drive is giving), feet (what each part bears, in its weights),
            ears (both), turning (of the head), up (at the head), being and leans (its centre and which way that stands),
            lever (from there to its weight), drift, tip (how urgent, how near the precipice, how much of that is ahead and to its side), eyes, pain, damage, indifference
    done    effort: what each drive was told, as a share of its strength; stepping: the foot that catches and the one that shifts;
            and taught: what the laws would have told it, which is the same unless a network was driving (nerves.Mind)
    about   run, time, trouble (which of TROUBLES), left (samples until it was down, or -1)
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

EVERY, LASTS = 8, 1200                         # ticks a sample, ticks a run
TROUBLES = "still", "nudged", "shoved", "thrown", "shaking", "twice", "slack"
SENSED = "joints", "rates", "felt", "feet", "ears", "turning", "up", "being", "leans", "lever", "drift", "eyes", "pain", "damage", "indifference", "tip"
DONE = "effort", "stepping", "taught"


def sample(one, was):
    """One row of what it senses and does; `was` carries the ears' last two places."""
    s, tall, beat = one.spans, one.tall, one.tall**.5
    n = len(s["sway"])
    peak = np.maximum(s["peak"], 1e-300)
    head = s["frame"].reshape(-1, 3, 3)[one.ease.pin]
    ears = s["pivot"].reshape(-1, 3)[one.ease.pin]+one.ease.ears @ head.T
    past = [*was[-2:], (ears, head.copy())]
    was[:] = past
    push = turn = np.zeros(3)
    if len(past) == 3:
        (a, _), (b, f), (c, g) = past
        dt = EVERY*one.dt
        push = (c-2*b+a)/dt**2/9.81 @ head                    # as the head feels it
        r = g @ f.T
        turn = .5*np.array([r[2, 1]-r[1, 2], r[0, 2]-r[2, 0], r[1, 0]-r[0, 1]])/dt*beat @ head
    weight, being = s["sense"][[15, 18, 16]], s["being"][:3]
    bears = np.bincount(s["contact"].astype(int), np.maximum(s["contact_n"], 0.), n+1)[:n+1]/(s["mass"].sum()*9.81)
    return {"joints": s["q"], "rates": s["v"][6:6+n]*beat, "felt": s["torque"]/peak, "feet": bears, "ears": np.broadcast_to(push, (2, 3)), "turning": turn, "up": head[1],
            "being": (being-s["hips"])/tall, "leans": s["being"][3:], "lever": (weight-being)/tall, "drift": s["sense"][12:15]/beat, "eyes": s["seen"], "pain": one.pain.now, "damage": one.pain.damage,
            "indifference": s["adrift"][1:2], "effort": s["sway"]*s["stiffness"]/peak, "stepping": [s["stride"][1], s["shift"][1]], "taught": one.laws*s["stiffness"]/peak,
            "tip": [*s["tip"][:2], s["tip"][2]*s["sense"][42]+s["tip"][3]*s["sense"][43], s["tip"][2]*s["sense"][43]-s["tip"][3]*s["sense"][42]]}


def run(herd, body, trouble, rng, mind=None):
    """One run: a dictionary of columns. `mind(one)` may put a network in charge; then only the laws of balance teach, with nothing else on."""
    from . import aware, live
    c = live.Live(herd, body)
    c.crouch.strength, c.ease.core = rng.choice([0., 1.], 2)
    c.stepping.strength, c.spans["adrift"][0] = float(rng.random() < .6), aware.LETS*(rng.random() < .5)
    c.ease.strength = .6*(trouble == "slack")
    c.tremor.level = str(rng.choice(["tired", "severe"])) if trouble == "shaking" else "normal"
    if mind:
        c.crouch.strength = c.ease.core = c.stepping.strength = c.spans["adrift"][0] = c.ease.strength = 0.
        c.mind = mind(c)
    hard = {"nudged": (.05, .3), "shoved": (.3, .7), "thrown": (.7, 1.5), "twice": (.2, .6), "shaking": (0., .4), "slack": (.05, .5)}.get(trouble, (0., 0.))
    when = {90+int(rng.integers(60))} | ({300+int(rng.integers(200))} if trouble == "twice" else set())
    rows, was, down = [], [], None
    for i in range(LASTS):
        if i in when:
            way, v = rng.uniform(0, 2*np.pi), rng.uniform(*hard)*c.tall**.5
            c.shove(v*np.sin(way), v*np.cos(way))
        c.tick()
        if not np.isfinite(c.spans["q"]).all() or abs(c.spans["v"]).max()*max(c.tall**.5, c.tall**-.5) > 1e4:
            break                                             # the solve itself broke: nothing past here is true
        if down is None and c.spans["turn"][4] < .5:
            down = i
        if i % EVERY == EVERY-1:
            rows.append({k: np.array(v, "f4") for k, v in sample(c, was).items()})
    out = {k: np.stack([r[k] for r in rows]) for k in (*SENSED, *DONE)}
    count = np.arange(len(rows))
    out["time"] = count.astype("f4")*EVERY/240
    out["left"] = np.where(down is None, -1, np.maximum((down or 0)//EVERY-count, 0)).astype("i4")
    return out


def record(args):
    name, group, file, folder, runs, seed = args
    from . import anybody, live, toys
    body = (toys if group == 2 else anybody).load(file)
    herd = live.Herd([body])
    d, s, rng = body.dynamics(), herd[0].spans, np.random.default_rng([seed, *Path(file).stem.encode()])
    n = len(d.pins)
    columns = []
    for k in range(runs):
        trouble = TROUBLES[k % len(TROUBLES)]
        rows = run(herd, body, trouble, rng)
        rows["run"], rows["trouble"] = np.full(len(rows["time"]), k, "i4"), np.full(len(rows["time"]), TROUBLES.index(trouble), "i4")
        columns.append(rows)
    out = {k: np.concatenate([c[k] for c in columns]) for k in columns[0]}
    for k in ("joints", "rates", "felt", "effort", "taught"): # the group's room, down to the pins this body has
        out[k] = out[k][:, :n]
    for k in ("feet", "pain", "damage"):
        out[k] = out[k][:, :n+1]
    path = Path(folder)/f"{'house-' if group == 2 else ''}{Path(file).stem}.npz"
    np.savez_compressed(path, **out, parent=s["before"][:n].astype("i4")-1, limits=np.stack([s["lower"][:n], s["upper"][:n]], 1), peak=s["peak"][:n], stiffness=s["stiffness"][:n], kg=s["mass"].sum(), tall=herd[0].tall,
                        names=np.array([d.skeleton.bones[b].name for b in d.pin_bone]))
    fell = sum(int((c["left"] >= 0).any()) for c in columns)
    return f"{name}: {len(out['time'])} samples of {runs} runs, {fell} falls, {path.stat().st_size/1e6:.1f} MB"


def main():
    from . import live, window
    ask = argparse.ArgumentParser(prog="creature.record")
    ask.add_argument("folder", type=Path)
    ask.add_argument("--only", nargs="*", default=[])
    ask.add_argument("--runs", type=int, default=len(TROUBLES)*6)
    ask.add_argument("--hands", type=int, default=3)
    ask.add_argument("--seed", type=int, default=0)
    said = ask.parse_args()
    said.folder.mkdir(parents=True, exist_ok=True)
    every = [x for x in window.stock() if not said.only or x[2].stem in said.only]
    from . import anybody, toys
    live.Herd([(toys if every[0][1] == 2 else anybody).load(every[0][2])])      # so what must be built is built once
    with ProcessPoolExecutor(said.hands) as hands:
        for line in hands.map(record, [(*x, said.folder, said.runs, said.seed) for x in every]):
            print(line, flush=True)


if __name__ == "__main__":
    main()
