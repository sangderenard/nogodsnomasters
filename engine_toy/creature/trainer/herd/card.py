"""Bake a chip for every body at once, and certify it on every body: the forward against creature/law.py in that body's own order and size, every
gradient against differences of the same.   card.py ahead|back|loss|pose
`ahead`: the network with its memory and the body it drives; `back`: its reverse; `loss`: the removable card and its gradient; `pose`: where the bones are, to draw."""
from shared import *
from ops import chip_ops, Route, routed
from reverse import Program, reverse
import pickle, src.common.tensors.abstraction as ab
from src.compiler.llvm_training_runtime import compile_native_graph_forward
from src.compiler.ssa_llvm_backend import prepare_artifact_execution
which = sys.argv[1]; routed(); r = np.random.default_rng(3); BODY = "q", "hips", "turn", "v", "torque", "contact_n", "gates", "hidden"; FELT = (*BODY[:7], "quick", "slow"); SHOWN = "show_q", "show_turn", "show_high", "show_torque"
START = dict(standing=(-.003, .0), fallen=(-.04, .25))
SAYS_ = {"loss": ["loss", "lacks", "quick_after", "slow_after"], "pose": ["frame", "pivot"]}.get(which, ["want", *(a+"_after" for a in BODY)]); learns = which in ("back", "loss")
TAKES = {"loss": [*FELT, "counts", *SHOWN], "pose": ["q", "hips", "turn"]}.get(which, [*BODY, "goal", "motion", *shapes()]); WRT = {"loss": [*FELT], "back": [*BODY, *shapes()]}.get(which, []); SEEDED = {"loss": ["loss", "quick_after", "slow_after"], "back": SAYS_[1:]}.get(which, [])
def law_(xp, g, c, plan, dt):
    """What the chip does, for any body: one text for the chip and for what it is held to."""
    if which == "pose": return dict(zip(SAYS_, places(xp, plan, c, g["q"], g["hips"], g["turn"], 0.*xp.concatenate([c["zero"], c["zero"], g["q"]]))))
    if which == "loss": return dict(zip(SAYS_, score(xp, plan, c, g, g["counts"], {a[5:]: g[a] for a in SHOWN})))
    want, hidden, gates = mind(xp, c, g, g, g["goal"], g["motion"]); wide = 1e3+0.*c["floor"]
    o = body_law.tick(xp, plan, c, g["q"], g["hips"], g["turn"], g["v"], want, 1., {"height": c["floor"], "x0": -1.*wide, "x1": wide, "z0": -1.*wide, "z1": wide}, dt)
    return {"want": want, "q_after": o["q"], "hips_after": o["hips"], "turn_after": turned(xp, g["turn"], o["velocity"], dt), "v_after": o["velocity"], "torque_after": o["torque"], "contact_n_after": o["contact_n"], "hidden_after": hidden, "gates_after": gates}
class Native:
    """One body by itself: what a chip has to agree with."""
    def __init__(self, name):
        self.d = d = kin.kin(name); self.name = name; self.plan, c, plain = facts(d, name); k = {a: np.asarray(v, float) for a, v in d.constants.items()}; self.plain = plain; self.raw = {**k, **c}
        self.c = {**{a: plain_(v) for a, v in self.raw.items()}, **plain, **{a: float(k[a]) for a in ("friction", "heavy", "tall")}, "floor": np.array([d.skeleton.floor])}; self.n, self.p = len(d.pins), len(d.contact_n); self.sizes = self.n, len(d.mass), self.p
    def start(self, case, w):
        d, n, p = self.d, self.n, self.p; drop, tip = START[case]; lo, hi, peak = (self.raw[a] for a in ("lower", "upper", "peak"))
        out = {"q": np.clip(.02*r.normal(size=n)*(hi-lo), lo+1e-3, hi-1e-3), "hips": np.array(d.skeleton.heads[0])+[0, drop*d.tall, 0], "turn": dynamics.axis_rotation(np.array([0., 0., 1.]), tip) if tip else np.eye(3), "v": .3*d.tall**.5*r.normal(size=6+n), "torque": .3*peak*r.uniform(-1, 1, n),
               "contact_n": .2*self.plain["weight"]*np.maximum(r.normal(size=p), 0), "hidden": .3*r.normal(size=(n+1, MEMORY)), "quick": .3*r.normal(size=n), "slow": .3*r.normal(size=n), "goal": np.eye(len(GOALS))[1], "motion": np.eye(len(IDENTITIES))[r.integers(len(IDENTITIES))], "gates": r.uniform(.1, .9, LAYERS), "counts": r.uniform(.5, 1, len(WANTS)),
               "show_q": .2*r.normal(size=n), "show_turn": np.eye(3), "show_high": np.ones(1), "show_torque": .3*peak*r.normal(size=n), **w}
        return {a: out[a] for a in TAKES}
    def say(self, g): return {a: np.atleast_1d(np.asarray(v)) for a, v in law_(body_law.NumPy, {a: plain_(v) for a, v in g.items()}, self.c, self.plan, self.d.sample/2).items()}
w = fresh(1); w["output_weight"] = .2*r.normal(size=w["output_weight"].shape); w["L_out"] = .1*r.normal(size=w["L_out"].shape); w["direct_weight"] = .05*r.normal(size=w["direct_weight"].shape); w = w if which in ("ahead", "back") else {}
names = list(LAYOUT["slots"]); one = Native(names[0]); all_c, s = fitted(one.d, one.name); g0 = one.start("standing", w); laid = lambda a, v, s: spread(a if a in KINDS else a.replace("_after", ""), v, s)
class Asked(dict):
    read = set()
    def __getitem__(self, a): Asked.read.add(a); return dict.__getitem__(self, a)
prog = Program(f"creatures_{which}"); b = {a: O.input(prog, laid(a, v, s).shape) for a, v in g0.items()}; cb = {a: O.input(prog, v.shape) for a, v in all_c.items()}
assert not set(b) & set(cb), set(b) & set(cb)                             # an input and a constant may not share a name
with prog.activate(), ab.AbstractTensor.use_backend("ssa"):
    out = law_(chip_ops(lambda n: cb["identity"], cb["counted"]), b, cb, chip_plan(cb, Route), cb["dt"]); ahead = len(prog.block.instrs); seeds = {a: O.input(prog, out[a].shape) for a in SEEDED if a != "loss"}
    back = dict(zip(WRT, reverse(prog, {**b, **cb}, [(out[a], out[a].ones_like() if a == "loss" else seeds[a]) for a in SEEDED], [b[a] for a in WRT]))) if learns else {}
t = time.time(); where = pathlib.Path("chips")/which; where.mkdir(parents=True, exist_ok=True); says = [*SAYS_, *("d_"+a for a in back)]
made = compile_native_graph_forward([*(out[a] for a in SAYS_), *back.values()], bindings={**b, **cb, **{"g_"+a: v for a, v in seeds.items()}}, source=pathlib.Path(__file__).with_name("cards.py").read_text(), name=f"creatures_{which}", directory=where)
print(which, "instructions", ahead, len(prog.block.instrs), "baked in %.0f s" % (time.time()-t), flush=True); ids, outs = made.input_value_ids, dict(zip(says, made.output_value_ids))
pickle.dump({"ids": ids, "outs": outs, "library": str(made.artifact.library_path), "artifact": made.artifact}, open(where/"chip.pickle", "wb")); kept = {int(i) for i in made.artifact.buffer_order}; worst_all = 0.
for name in names:
    one = Native(name); c, s = fitted(one.d, name); line = f"  {name:13s}"
    for case in START:
        g = one.start(case, w); want = one.say(g); size = {"contact_n": 1/one.plain["weight"], "torque": 1/one.raw["peak"].max()}; gs = {a: r.normal(size=want[a].shape)*size.get(a[:-6], 1.) for a in seeds}
        feed = {**{a: laid(a, v, s) for a, v in g.items()}, **c, **{"g_"+a: laid(a, v, s) for a, v in gs.items()}}
        e = prepare_artifact_execution(made.artifact, {i: np.ascontiguousarray(feed[a], float) for a, i in ids.items() if int(i) in kept}); o = e.run().buffers; o = {a: np.array(o[i]) for a, i in outs.items()}
        if which == "pose": o = {"frame": o["frame"][np.r_[0, s+1]], "pivot": o["pivot"][np.r_[0, s+1]]}
        else: o = {a: gather(a[2:] if a[:2] == "d_" else a.replace("_after", ""), v, s, one.sizes) for a, v in o.items()}
        each = {a: np.abs(want[a]-o[a].reshape(want[a].shape)).max()/max(np.abs(want[a]).max(), 1e-3) for a in SAYS_}; line += ''.join(f' OFF {a} {v:.0e}' for a, v in each.items() if v > 1e-9)
        off = max(np.abs(want[a]-o[a].reshape(want[a].shape)).max()/max(np.abs(want[a]).max(), 1e-3) for a in SAYS_); line += f" {case}: touching {int((want.get('contact_n_after', np.zeros(1)) > 0).sum())}, forward off {off:.1e}"; worst = 0.; gs["loss"] = np.ones(1)
        for a in WRT:
            go = r.normal(size=np.shape(g[a])); go *= 1e-7*max(np.abs(g[a]).max(), 1e-1); at = lambda k: (lambda z: sum(float((z[m]*gs[m]).sum()) for m in SEEDED))(one.say({**g, a: g[a]+k*go}))
            rise, got = (at(1)-at(-1))/2, float((o["d_"+a].reshape(go.shape)*go).sum()); miss = abs(rise-got)/max(abs(rise), 1e-12); worst = max(worst, miss)
            if miss > 1e-4: line += f" OFF d_{a} {got:+.3e}/{rise:+.3e}"
        if WRT: line += f", gradients off {worst:.1e}"
    print(line, flush=True)
t = time.time(); [e.run() for _ in range(20)]; print("  a run takes %.2f ms" % ((time.time()-t)*50), "buffers %.0f MB" % (sum(int(np.prod(z or (1,))) for z in made.artifact.buffer_shapes)*8e-6), flush=True)
