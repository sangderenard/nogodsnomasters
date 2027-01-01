"""Bake a chip for every body at once, and certify it on every body: the forward against the same text on NumPy, every gradient against differences of the same.
    card.py mind|will|move|loss|swing|pose [back] [again] [net=linear|layers|...]
A tick is `mind`, then on the first of every pair `will`, then `move` (cards.py). `loss` and `swing` are the removable cards: what the body lacks, and the counterweights'
two wants; they carry their own gradients. `pose`: where the bones are, to draw. `back`: the chip's reverse. `again`: what is baked is held to its text again."""
from shared import *
from nets import NETS
from ops import chip_ops, Route, routed
from reverse import Program, reverse
import pickle, src.common.tensors.abstraction as ab
from src.compiler.llvm_training_runtime import compile_native_graph_forward
from src.compiler.ssa_llvm_backend import prepare_artifact_execution
from src.compiler.work_contract import PRESETS, scoped_work_contract
from src.common.tensors.accelerator_backends.ssa_backend import SSATensorOperations as O
whose = next((a[4:] for a in sys.argv if a.startswith("net=")), "herd"); NET = NETS[whose]      # `mind` is the one chip that is a network card's own; cards.mind is the card `herd`
which, learns = sys.argv[1], "back" in sys.argv or sys.argv[1] in ("loss", "swing"); file = which+("" if whose == "herd" else "_"+whose)+("_back" if "back" in sys.argv else ""); routed(); r = np.random.default_rng(3)
SHOW, POSED = ("show_on", "show_q", "show_torque"), ("show_q", "show_turn", "show_high", "show_torque"); SEEN = "q", "hips", "turn", "v", "torque", "contact_n"; FELT = (*SEEN, "gates", "quick", "slow", "stride", "shift"); OWN = (*SEEN, "target", "drift", "away", "going", "then")
#: what each is given that a gradient goes back to, what else it is given, and what it says
MOVES, TOLD, SAYS_ = {"mind": ((*SEEN, "pull", "gates", "hidden", *NET.shapes()), ("goal", "motion", *SHOW, "glass"), ("say", "gates_after", "hidden_after")),
    "will": ((*SEEN, *KEEPS, "say", "gates", "hist", "felt"), ("fresh", "show_on", "show_q"), (*HELD, *(a+"_after" for a in KEEPS), "row", "heard")),
    "move": (("q", "hips", "turn", "v", *HELD, "say", "gates"), SHOW, tuple(a+"_after" for a in SEEN)),
    "loss": (FELT, ("counts", *POSED), ("loss", "lacks", "quick_after", "slow_after")), "swing": (OWN, ("torque_still", "had", "counts"), ("loss", "lacks", "away_after", "going_after", "asked")), "pose": (("q", "hips", "turn"), (), ("frame", "pivot"))}[which]
TAKES, WRT, SEEDED = (*MOVES, *TOLD), MOVES if learns else (), tuple(a for a in SAYS_ if a not in ("lacks", "asked")) if learns else ()
START = dict(standing=(-.003, .0), fallen=(-.04, .25))
def law_(xp, g, c, plan, dt, inverse):
    """What the chip does: one text for the chip and for what it is held to."""
    show = {a[5:]: g[a] for a in g if a.startswith("show_")}; keyed = lambda d, tail="_after": {a+tail: v for a, v in d.items()}
    if which == "mind": said, hidden, gates = NET.mind(xp, plan, c, g, g, g["goal"], g["motion"], show, g["glass"]); return {"say": said, "gates_after": gates, "hidden_after": hidden}
    if which == "will": asks, pose = steered(xp, c, g["say"], g["gates"], show); held, after, row, ears = control.control(xp, plan, c, g, asks, pose, dt, inverse, g["hist"], g["felt"]); return {**{a: held[a] for a in HELD}, **keyed({a: after[a] for a in KEEPS}), "row": row, "heard": ears}
    if which == "move":
        wide = 1e3+0.*c["floor"]; o = moved(xp, plan, c, g, g["say"], g["gates"], show, {"height": c["floor"], "x0": -1.*wide, "x1": wide, "z0": -1.*wide, "z1": wide}, dt)
        return keyed({"q": o["q"], "hips": o["hips"], "turn": turned(xp, g["turn"], o["velocity"], dt), "v": o["velocity"], "torque": o["torque"], "contact_n": o["contact_n"]})
    if which == "loss": return dict(zip(SAYS_, score(xp, plan, c, g, g["counts"], show)))
    if which == "swing": ready, useful, away, going, asked = control.counterpoise(xp, plan, c, g, dt); lacks = xp.concatenate([ready, useful]); return {"loss": (lacks*g["counts"]).sum().reshape(1), "lacks": lacks, "away_after": away, "going_after": going, "asked": asked}
    return dict(zip(SAYS_, places(xp, plan, c, g["q"], g["hips"], g["turn"], 0.*xp.concatenate([c["zero"], c["zero"], g["q"]]))))
def numbers(counted):
    """NumPy's words as the chip has them: law.tick's one sum along rows finds the pace of its contact rounds, and goes by the points a body has."""
    class Words(body_law.NumPy): sum = staticmethod(lambda x, axis=None: np.sum(x if axis != 1 else x*counted, axis))
    for a in ("concatenate", "stack", "where", "einsum", "minimum", "maximum", "cross", "solve", "max"): setattr(Words, a, staticmethod(lambda *x, _f=getattr(body_law.NumPy, a), **k: np.asarray(_f(*x, **k)).view(Plain)))
    return Words
class Body:
    """One body in the chip's own places: what a chip has to agree with, in NumPy. That those places change nothing is held by hold.py and, for the body, check.py."""
    def __init__(self, name):
        self.d = d = kin.kin(name); self.name = name; self.c, self.s = fitted(d, name); self.cp = {a: plain_(v) for a, v in self.c.items()}; self.plan = chip_plan(self.c, lambda m: np.argmax(m, 1)); self.keeps = begins(name, self.s); self.xp = numbers(self.c["counted"]); self.has = np.zeros(SLOTS); self.has[self.s] = 1.
    def start(self, case, w):
        d, c, s, has = self.d, self.c, self.s, self.has; n, tall, beat = SLOTS, d.tall, d.beat; drop, tip = START[case]; lo, hi, peak = c["lower"], c["upper"], c["peak"]; real = np.arange(POINTS) < len(d.contact_n); weight = float(c["weight"][0]); k = {a: np.array(v, float) for a, v in self.keeps.items()}; few = lambda z: z*r.normal(size=n)*has
        k.update(drift=.1*beat*r.normal(size=3), was=np.array(d.skeleton.heads[0])+.01*tall*r.normal(size=3), calm=np.array([.4]), low=np.array([.3]), level=np.array([.2]), used=.2*r.uniform(size=n)*has, gave=.2*r.uniform(size=n)*has, said=few(.01)*peak, known=few(.1)*peak, pull=few(.1)*peak, seen=np.array([60.]), listened=np.array([30.]))
        k["foot_brace"], k["shift_brace"] = .5*r.uniform(size=k["foot_brace"].shape), .5*r.uniform(size=k["shift_brace"].shape); k["y"] = .2*r.normal(size=k["y"].shape); k["z"] = .2*r.normal(size=k["z"].shape); leg = int(np.flatnonzero(c["has_leg"])[0]); step = k["stride" if case == "standing" else "shift"]; step[1:4] = leg, .1*beat, 0.
        step[5:8] = [0., d.skeleton.floor, 0.]; step[8:10] = .1*tall, .2*tall; step[10:19] = np.eye(3).ravel(); step[19:22] = .4, .3*beat, d.skeleton.floor; step[28:31] = .03*tall, .02*tall, -.03*tall
        edge = np.minimum(1e-3, .25*(hi-lo)); q = np.clip(.02*r.normal(size=n)*(hi-lo)*has, lo+edge, hi-edge)*has;                       # never just on a stop: there is no slope there
        z = 12*PARTS+3*n; row = .002*tall*r.normal(size=(control.HIST-1, z)).cumsum(0)*.3; ears_ = np.tile(np.r_[np.eye(3).ravel(), np.zeros(6)], (control.KEPT-1, 1))+.003*r.normal(size=(control.KEPT-1, control.FELT))
        out = {**k, "q": q, "hips": np.array(d.skeleton.heads[0])+[0, drop*tall, 0], "turn": dynamics.axis_rotation(np.array([0., 0., 1.]), tip) if tip else np.eye(3), "v": .3*tall**.5*r.normal(size=6+n)*np.r_[np.ones(6), has], "torque": .3*peak*r.uniform(-1, 1, n)*has, "contact_n": weight*(lambda z: z/z.sum())(r.uniform(.2, 1., POINTS)*(c["role"]+.02*(real-c["role"]) if case == "standing" else real)),       # standing is on its feet, or half the control law sleeps through the test; the rest touch lightly, for a point that carries nothing is on the edge of touching and has no slope
              
               "hidden": .3*r.normal(size=(n+1, MEMORY))*np.r_[1., has][:, None], "gates": r.uniform(.1, .9, LAYERS+1), "quick": few(.3), "slow": few(.3), "goal": np.eye(len(GOALS))[1], "motion": np.eye(len(IDENTITIES))[r.integers(len(IDENTITIES))], "glass": np.array([1., .2*tall, 1.6*tall, 0., -1.]), "fresh": np.zeros(1), "say": .4*r.normal(size=(n+1, SAYS)),
               "effort": few(.1)*peak, "tight": .35*c["stiffness"], "damped": .3*c["damping"], "target": np.clip(q+few(.03), lo+edge, hi-edge)*has, "hist": row, "felt": ears_, "counts": {"loss": np.array([.3, .4, .5, .6, .5, .7, .5, .1, .9, .1, .5]), "swing": np.array([.6, .7])}.get(which), "show_on": np.ones(1), "show_q": few(.2), "show_turn": np.eye(3), "show_high": np.ones(1), "show_torque": few(.3)*peak,
               "away": few(.03), "going": few(.1), "then": few(.05), "torque_still": few(.1)*peak, "had": np.ones(1), **w}
        return {a: np.asarray(out[a], float) for a in TAKES}
    def say(self, g): return {a: np.atleast_1d(np.asarray(v)) for a, v in law_(self.xp, {a: plain_(v) for a, v in g.items()}, self.cp, self.plan, self.d.sample/2, lambda a: np.linalg.inv(np.asarray(a)).view(Plain)).items()}
w = {a: (.3*r.normal(size=v.shape)/np.sqrt(max(v.shape[0], 1)) if not v.any() else v) for a, v in NET.fresh(1).items()} if which == "mind" else {}
if __name__ == "__main__":
    names = list(LAYOUT["slots"]); one = Body(names[0]); g0 = one.start("standing", w); prog = Program(f"creatures_{file}"); b = {a: O.input(prog, v.shape) for a, v in g0.items()}; cb = {a: O.input(prog, v.shape) for a, v in one.c.items()}; assert not set(b) & set(cb), set(b) & set(cb)          # an input and a constant may not share a name
    where = pathlib.Path("chips")/file; tells = [] if "back" in sys.argv else list(SAYS_)
    if "again" in sys.argv: k = pickle.load(open(where/"chip.pickle", "rb")); artifact, ids, outs = k["artifact"], k["ids"], k["outs"]; seeds = {a: 0 for a in SEEDED if a != "loss"}                                       # only held to its text again
    else:
        # A chip with a gradient is written down in the repository's own operations, whatever contract compiles it: each of those has a reverse. TURING_WORK_CONTRACT=eigen then
        # has Eigen multiply the matrices, while its whole broadcasting operations, which have no reverse, are not made.
        with scoped_work_contract(PRESETS["develop"] if learns else None), prog.activate(), ab.AbstractTensor.use_backend("ssa"):
            ops = chip_ops(lambda n: cb["identity"], cb["counted"]); out = law_(ops, b, cb, chip_plan(cb, Route), cb["dt"], ops.inverse); ahead = len(prog.block.instrs); seeds = {a: O.input(prog, out[a].shape) for a in SEEDED if a != "loss"}
            back = dict(zip(WRT, reverse(prog, {**b, **cb}, [(out[a], out[a].ones_like() if a == "loss" else seeds[a]) for a in SEEDED], [b[a] for a in WRT]))) if learns else {}
        t = time.time(); where.mkdir(parents=True, exist_ok=True); says = [*tells, *("d_"+a for a in back)]; print(file, "instructions", ahead, len(prog.block.instrs), flush=True)
        made = compile_native_graph_forward([*(out[a] for a in tells), *back.values()], bindings={**b, **cb, **{"g_"+a: v for a, v in seeds.items()}}, source=pathlib.Path(__file__).with_name("cards.py" if whose == "herd" else "nets.py").read_text(encoding="utf8"), name=f"creatures_{file}", directory=where)
        print(file, "baked in %.0f s" % (time.time()-t), "buffers %.0f MB" % (sum(int(np.prod(z or (1,))) for z in made.artifact.buffer_shapes)*8e-6), flush=True); ids, outs = made.input_value_ids, dict(zip(says, made.output_value_ids)); pickle.dump({"ids": ids, "outs": outs, "library": str(made.artifact.library_path), "artifact": made.artifact}, open(where/"chip.pickle", "wb")); artifact = made.artifact
    kept = {int(i) for i in artifact.buffer_order}
    # what is exactly nothing is left at that: most of the control law's memories have a corner there, and a difference is no slope at a corner
    for name in names:
        one = Body(name); line = f"  {name:13s}"
        for case in START:
            g = one.start(case, w); want = one.say(g); gs = {a: r.normal(size=want[a].shape)/max(np.abs(want[a]).max(), 1e-3) for a in seeds}; feed = {**g, **one.c, **{"g_"+a: v for a, v in gs.items()}}; e = prepare_artifact_execution(artifact, {i: np.ascontiguousarray(feed[a], float) for a, i in ids.items() if int(i) in kept}); o = e.run().buffers; o = {a: np.array(o[i]) for a, i in outs.items()}
            each = {a: np.abs(want[a]-o[a].reshape(want[a].shape)).max()/max(np.abs(want[a]).max(), 1e-3) for a in tells}; line += ''.join(f' OFF {a} {v:.0e}' for a, v in each.items() if not v <= 1e-7); line += f" {case}:"+(f" forward off {max(each.values()):.1e}" if each else ""); gs["loss"] = np.ones(1); worst = 0.; noise = 2e-15*max(1., sum(np.abs(want[m]*gs[m]).sum() for m in SEEDED))                  # a difference of two sums is no finer than that
            for a in WRT:
                go = r.normal(size=np.shape(g[a]))*(1. if a != "contact_n" and which != "will" else np.asarray(g[a]) != 0); scale = np.abs(g[a]).max(); go = go*(1e-6 if which == "will" else 1e-7)*(scale if scale > 0 else .1); at = lambda k: (lambda z: sum(float((z[m]*gs[m]).sum()) for m in SEEDED))(one.say({**g, a: g[a]+k*go})); rise, got = (at(1)-at(-1))/2, float((o["d_"+a].reshape(go.shape)*go).sum()); miss = max(abs(rise-got)-noise, 0.)/max(abs(rise), 1e-9); worst = max(worst, miss)
                if not miss <= 1e-4: line += f" OFF d_{a} {got:+.3e}/{rise:+.3e}"
            if WRT: line += f" gradients off {worst:.1e}"
        print(line, flush=True)
    e.run(); t = time.time(); [e.run() for _ in range(10)]; print("  a run takes %.2f ms" % ((time.time()-t)*100), flush=True)
