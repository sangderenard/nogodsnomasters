"""Bake a chip for one animal and certify it: forward against the NumPy reading of the same text, every gradient against differences.
card.py <animal> ahead|back|loss, the board's parts (learning_chips): `ahead` is the forward, the network with its memory and the body it drives;
`back` its reverse, what the end of the tick is worth coming in (`g_`) and a gradient for every weight and for the state it began in going out; `loss` the
removable card that says what a body lacks, and the gradient of that for its state."""
from cards import *
from ops import chip_ops
from reverse import Program, reverse
import pickle, src.common.tensors.abstraction as ab
from src.compiler.llvm_training_runtime import compile_native_graph_forward
from src.compiler.ssa_llvm_backend import prepare_artifact_execution
name, which = sys.argv[1:3]; d = animal(name); plan, c, plain = facts(d, name); n, p = len(d.pins), len(d.contact_n); r = np.random.default_rng(3)
lo, hi = d.constants["lower"], d.constants["upper"]; weight = plain["weight"]
k = {a: np.asarray(v, float) for a, v in d.constants.items()}; plain |= {a: float(k.pop(a)) for a in ("friction", "heavy", "tall")}; c = {**k, **c}; dt = d.sample/2
STATE = "q", "hips", "turn", "v", "torque", "contact_n", "hidden", "quick", "slow"
START = dict(standing=(-.003, .0), fallen=(-.04, .25))
def start(case):
    """A body to be held to: on its feet with a knock, or low and tipped."""
    drop, tip = START[case]; about = dynamics.axis_rotation(np.array([0., 0., 1.]), tip) if tip else np.eye(3)
    q = np.zeros(n)+.02*r.normal(size=n)*(hi-lo); return {"q": np.clip(q, lo+1e-3, hi-1e-3), "hips": np.array(d.skeleton.heads[0])+[0, drop*d.tall, 0], "turn": about, "v": .3*r.normal(size=6+n), "torque": .3*k["peak"]*r.uniform(-1, 1, n),
        "contact_n": .2*weight*np.maximum(r.normal(size=p), 0), "hidden": .3*r.normal(size=(n+1, MEMORY)), "quick": .3*r.normal(size=n), "slow": .3*r.normal(size=n)}
w = fresh(1); w["output_weight"] = .2*r.normal(size=w["output_weight"].shape); w["direct_weight"] = .05*r.normal(size=w["direct_weight"].shape); floor = np.array([d.skeleton.floor])
def asked(case): return {**start(case), "goal": np.array([0., 1., 0., 0.]), "counts": r.uniform(.5, 1, len(WANTS)), "floor": floor, "show_q": .2*r.normal(size=n), "show_turn": np.eye(3), "show_high": np.ones(1), "show_torque": .3*k["peak"]*r.normal(size=n), **w}
BODY = STATE[:7]; FELT = "q", "hips", "turn", "v", "torque", "contact_n", "quick", "slow"; learns = which != "ahead"; of_loss = which == "loss"
mine = {*FELT, "counts", "show_q", "show_turn", "show_high", "show_torque"} if of_loss else {*BODY, "goal", "floor", *w}
def given_for(case): return {a: v for a, v in asked(case).items() if a in mine}
given_ = given_for("standing"); wrt = [*FELT] if of_loss else [*BODY, *w]; says = ["loss", "lacks", "quick_after", "slow_after"] if of_loss else ["want", *(a+"_after" for a in BODY)]
seeded = [] if not learns else ["loss", "quick_after", "slow_after"] if of_loss else says[1:]
def drive(xp, g, c):
    """One tick of a try: what the network says, and what the body does about it."""
    want, hidden = mind(xp, c, g, g, g["goal"]); wide = 1e3+0.*g["floor"]
    o = body_law.tick(xp, plan, c, g["q"], g["hips"], g["turn"], g["v"], want, 1., {"height": g["floor"], "x0": -1.*wide, "x1": wide, "z0": -1.*wide, "z1": wide}, dt)
    return {"want": want, "q_after": o["q"], "hips_after": o["hips"], "turn_after": turned(xp, g["turn"], o["velocity"], dt), "v_after": o["velocity"], "torque_after": o["torque"], "contact_n_after": o["contact_n"], "hidden_after": hidden}
def judge(xp, g, c): return dict(zip(says, score(xp, plan, c, g, g["counts"], {a[5:]: g[a] for a in g if a[:5] == "show_"})))
law_ = judge if of_loss else drive
class Asked(dict):
    """Which constants a law really reads: a chip has no others."""
    read = set()
    def __getitem__(self, a): Asked.read.add(a); return dict.__getitem__(self, a)
law_(body_law.NumPy, {a: plain_(v) for a, v in given_.items()}, Asked({**{a: plain_(v) for a, v in c.items()}, **plain})); c = {a: v for a, v in c.items() if a in Asked.read}
prog = Program(f"creature_{which}"); b = {a: O.input(prog, np.shape(v)) for a, v in {**given_, **c}.items()}; shape_of = law_(body_law.NumPy, {a: plain_(v) for a, v in given_.items()}, {**{a: plain_(v) for a, v in c.items()}, **plain})
with prog.activate(), ab.AbstractTensor.use_backend("ssa"):
    out = law_(chip_ops(lambda n: b["identity"]), b, {**b, **plain}); ahead = len(prog.block.instrs)
    for a in says: assert tuple(out[a].shape) == tuple(np.shape(shape_of[a])), (a, out[a].shape, np.shape(shape_of[a]))
    seeds = {a: O.input(prog, out[a].shape) for a in seeded if a != "loss"}
    one = out["loss"].ones_like() if which == "loss" else None
    back = dict(zip(wrt, reverse(prog, b, [(out[a], one if a == "loss" else seeds[a]) for a in seeded], [b[a] for a in wrt]))) if learns else {}
t = time.time(); where = pathlib.Path("chips")/name/which; where.mkdir(parents=True, exist_ok=True); names = [*says, *("d_"+a for a in back)]
made = compile_native_graph_forward([*(out[a] for a in says), *back.values()], bindings={**b, **{"g_"+a: v for a, v in seeds.items()}}, source=pathlib.Path(__file__).with_name("cards.py").read_text(), name=f"creature_{name.lower()}_{which}", directory=where)
print(name, which, "instructions", ahead, len(prog.block.instrs), "baked in %.0f s" % (time.time()-t), flush=True); ids, outs = made.input_value_ids, dict(zip(names, made.output_value_ids))
pickle.dump({"ids": ids, "outs": outs, "library": str(made.artifact.library_path), "artifact": made.artifact}, open(where/"chip.pickle", "wb"))
kept = {int(i) for i in made.artifact.buffer_order}; cc = {**{a: plain_(v) for a, v in c.items()}, **plain}
for case in START:
    given_ = given_for(case); shape_of = law_(body_law.NumPy, {a: plain_(v) for a, v in given_.items()}, cc); size = {"contact_n": 1/weight, "torque": 1/k["peak"].max()}
    g = {a: r.normal(size=np.shape(shape_of[a]))*size.get(a[:-6], 1.) for a in seeds}
    e = prepare_artifact_execution(made.artifact, {i: np.ascontiguousarray({**given_, **c, **{"g_"+a: v for a, v in g.items()}}[a], float) for a, i in ids.items() if int(i) in kept}); o = e.run().buffers; o = {a: np.array(o[i]) for a, i in outs.items()}
    print(" ", case, "touching", int((np.asarray(shape_of.get("contact_n_after", given_["contact_n"])) > 0).sum()), "forward off %.1e" % max(np.abs(np.asarray(shape_of[a])-o[a]).max()/max(np.abs(np.asarray(shape_of[a])).max(), 1.) for a in says), flush=True); g["loss"] = 1.; worst = 0.
    for a in wrt if learns else ():
        go = r.normal(size=np.shape(given_[a])); go *= 1e-7*max(np.abs(given_[a]).max(), 1e-1)
        def say(s): z = law_(body_law.NumPy, {m: plain_(v+s*go if m == a else v) for m, v in given_.items()}, cc); return sum(float((np.asarray(z[m])*g[m]).sum()) for m in seeded)
        rise, got = (say(1)-say(-1))/2, float((o["d_"+a]*go).sum()); off = abs(rise-got)/max(abs(rise), 1e-12); worst = max(worst, off); off > 1e-4 and print("     OFF d_%s chip %+.5e law %+.5e" % (a, got, rise), flush=True)
    if learns: print("    gradients for %d inputs, worst off %.1e" % (len(wrt), worst), flush=True)
t = time.time(); [e.run() for _ in range(20)]; print("  a run takes %.2f ms" % ((time.time()-t)*50), flush=True)
