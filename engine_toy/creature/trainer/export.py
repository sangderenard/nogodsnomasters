"""The real creatures for the native trainer: Turing's kernels as LLVM, each animal as it stands, its mesh, the network's wiring and weights.

    TURING=... CREATURES=... CREATURE_NATIVE_CACHE=... python export.py [all]

Everything goes into build/. `all` also runs one try of every animal in Python, which compare.py holds the native loop against; without it
only the dog's. Compiles whatever the kernel cache does not have yet, which is hours the first time and a minute or two after that."""
import os, pathlib, re, sys, types
HERE = pathlib.Path(__file__).resolve().parent; OUT = HERE/"build"; LAW = OUT/"law"; WORKSPACE = pathlib.Path(os.environ.get("WORKSPACE", HERE.parents[2]))
sys.path[:0] = [os.environ.get("TURING", str(WORKSPACE/"turing")), os.environ.get("CREATURES", str(HERE.parents[1])), str(WORKSPACE/"spectral-analyzer")]
LAW.mkdir(parents=True, exist_ok=True); os.chdir(OUT)                                       # Turing leaves its helpers where it is run
import src.transmogrifier.ssa                                                                # Turing's `src`, before anybody else's
import numpy as np
from creature import hair, live, window, anybody, nerves, classroom, school, mindful, whole, record
from src.compiler.llvm_training_runtime import compile_native_graph_forward
sys.path.insert(0, str(HERE)); import steer
NAMES = ["Dog", "Hen", "Horse", "Cat"]
FILES = {f.stem.replace("-", " ").capitalize(): f for _, g, f in window.stock() if g in (0, 1)}


def chip():
    """The school's forward chip for one animal."""
    if classroom.Pupil._ahead is None:
        net = school.network(1); out, b = net.trace("school_ahead_1"); (OUT/"native").mkdir(exist_ok=True)
        classroom.Pupil._ahead = types.SimpleNamespace(native=compile_native_graph_forward(out, bindings=b, source=net.source, name="school_ahead_1", directory=OUT/"native"))
    return classroom.Pupil._ahead


def steering():
    net = steer.network(); out, b = net.trace("creature_steer")
    return compile_native_graph_forward(out, bindings=b, source=net.source, name="creature_steer", directory=OUT/"native")


def taught():
    """What the network knew once it had learned to copy the balance solver, and the measure its senses are in."""
    base, scale = classroom.general(); kept = np.load(HERE/"solver-taught.npz")
    return {k: np.array(kept[k], float) for k in school.fresh(base=base)}, scale


w, scale = taught(); weights = {**w, **scale}
bodies = [anybody.load(FILES[n]) for n in NAMES]; herd = live.Herd(bodies); e = herd.extents
school_chip, steer_chip, settle = chip().native, steering(), herd[0].calm.made
for f in LAW.glob("*.ll"): f.unlink()
pieces = {f"creature_{k}": a.llvm_ir for k, (_, a) in herd.kernels.items()}
swing = herd[0].swing.made
for a in (settle.artifact, school_chip.artifact, swing.artifact, steer_chip.artifact):
    pieces |= {a.name: a.llvm_ir, **dict(a.linked_llvm)}
for name, text in pieces.items():
    text = re.sub(r"^target triple.*$", "", text, flags=re.M)
    (LAW/f"{name}.ll").write_text(re.sub(r"= f(add|sub|mul) double", r"= f\1 reassoc nsz contract double", text))          # as the page's own build does
spans, bound = live.spans(e), herd.bound(); order = list(spans)
blob, lines = [], []
def put(a):
    at = sum(map(len, blob)); a = np.ascontiguousarray(a).ravel().astype("f8"); blob.append(a); return at
calls = [k for k in live.ORDER if k != "lead"]+["notice", "utter", "speak"]
lines.append(f"spans {len(order)}"); lines += [f"{n} {spans[n]}" for n in order]
lines.append(f"calls {len(calls)}"); lines += [f"{k.split(':')[0]} {int(k in live.PAIRED)} {len(bound[k])} "+" ".join(str(order.index(n)) for n in bound[k]) for k in calls]
def chipped(made, own):
    places = {i: k for k, i in enumerate(map(int, made.artifact.buffer_order))}
    sizes = [int(np.prod(s or (1,))) for s in made.artifact.buffer_shapes]
    lines.append(f"chip {made.artifact.name} {len(sizes)} {places[int(made.output_value_ids[0])]} "+" ".join(map(str, sizes)))
    names = [n for n, i in made.input_value_ids.items() if int(i) in places]
    lines.append(f"inputs {len(names)} "+" ".join(f"{n} {places[int(made.input_value_ids[n])]}" for n in names)); return names
inputs = chipped(settle, None); fed = live.GIVEN["settle"]
lines.append(f"fed {len([n for n in inputs if n in fed])} "+" ".join(f"{n} {order.index(fed[n][0])} {fed[n][1]}" for n in inputs if n in fed))
asked = chipped(school_chip, None); params = [n for n in asked if n in w]
lines.append(f"weights {len(params)} "+" ".join(f"{n} {w[n].size} {put(w[n])}" for n in params))
swung = chipped(swing, None)
steered = chipped(steer_chip, None); own = steer.fresh()
lines.append(f"steering {len(steer.LAWS)} "+" ".join(f"{k} {v}" for k, v in steer.LAWS.items())+f" {len(steer.DIALS)} "+" ".join(f"{a} {i} {v}" for a, i, v in steer.DIALS)+f" {len(steer.CARES)} "+" ".join(str(whole.AT[k]) for k in steer.CARES)+f" {len(own)} "+" ".join(f"{n} {v.size} {put(v)}" for n, v in own.items()))
lines.append(f"facts {nerves.NODES} {nerves.ASKED} {len(school.SKILLS)} {school.WIDE} {classroom.EFFORT} {record.EVERY}")
lines.append(f"animals {len(NAMES)}")
reference = {}
for name, body, one in zip(NAMES, bodies, herd):
    s = one.spans
    for c, column in enumerate(classroom.way(np.random.default_rng(0), float(s["hips"][1]), hard=0.).T): s[("height", "x0", "x1", "z0", "z1")[c]][:] = column
    # that is a path 2.4 m wide, and a horse thrown sideways rolls off it and falls for ever: lessons are on open floor
    floors = np.flatnonzero(s["x0"] < s["x1"]); s["x0"][floors], s["x1"][floors] = -1e3, 1e3; s["z0"][floors[0]], s["z1"][floors[-1]] = -1e3, 1e3
    parents = [(s["before"][:len(body.dynamics().pins)].astype(int)-1).tolist()]
    start = {n: v.copy() for n, v in s.items()}
    if name == "Dog" or len(sys.argv) > 1:                            # the same try in Python, to hold the native loop against
        one.mind = classroom.Pupil(one, name, weights); rows = []
        for i in range(768):
            if i == 48: one.pain.clear(); one.shove(0., .2*one.tall**.5)
            one.tick(); rows.append([s["being"][4], s["sense"][16], s["sense"][18], s["hurt_sum"].sum(), np.abs(s["sway"]).sum()])
        reference[name] = np.array(rows); one.mind = None
        for n, v in start.items(): s[n][:] = v
        rows = []                                                       # and the solver's own, with no network
        for i in range(768):
            if i == 48: one.pain.clear(); one.shove(0., .2*one.tall**.5)
            one.tick(); rows.append([s["being"][4], s["sense"][16], s["sense"][18], s["hurt_sum"].sum(), np.abs(s["effort"]).sum()])
        reference[name+", solver"] = np.array(rows)
        for n, v in start.items(): s[n][:] = v
    mindful.lay(one, weights); whole.put(s, on=0., swing=1.)
    asks = school.asks([name], parents, np.zeros((1, nerves.NODES, nerves.FEATURES)))
    x = window.Standing(name, 0, one); sk = body.skeleton; rest = np.array([b[2] for b in body.rig.bones], float)
    local = sk.heads-sk.heads[one.carrier]-rest
    lines.append(f"{name} {float(one.dt)!r} {float(one.tall)!r} {put(np.concatenate([s[n] for n in order]))} {put(x.vertices)} {len(x.vertices)} {x.vertices.shape[1]} {put(x.faces)} {x.faces.size} {len(one.last)} {put(np.asarray(one.last))} {put(local)} {float(x.high/x.size)!r} {float(x.wide/x.size)!r}")
    lines.append("settle "+" ".join(f"{n} {put(one.calm.k[n])}" for n in inputs if n not in fed))
    lines.append("school "+" ".join(f"{n} {put(asks[n])}" for n in asked if n not in w and n != "x"))
    lines.append("swing "+" ".join(f"{n} {put(np.asarray(one.swing.k[n], float))}" for n in swung))
    lines.append("steer "+" ".join(f"{n} {put(v)}" for n, v in steer.given(asks, w).items() if n in steered))
    print(name, "dt", one.dt, "tall", one.tall, "vertices", len(x.vertices), "bones", len(one.last), flush=True)
np.concatenate(blob).tofile(OUT/"creatures.bin"); (OUT/"creatures.txt").write_text("\n".join(lines)+"\n")
NEAR = [settle.artifact.name, school_chip.artifact.name, swing.artifact.name, steer_chip.artifact.name]
fns = sorted({k.split(":")[0] for k in calls})
(OUT/"law.h").write_text("// made by export.py: what Turing compiled\n#pragma once\nextern \"C\" {\n"+"".join(f"void {f}(void**, long long);\n" for f in [*("creature_"+k for k in fns), *NEAR])
    +"}\nusing Law = void (*)(void**, long long);\nstruct Named { const char* name; Law run; };\nstatic const Named LAWS[] = {"+", ".join(f'{{"{k}", creature_{k}}}' for k in fns)+"".join(f', {{"{n}", {n}}}' for n in NEAR)+"};\n")
np.savez(OUT/"reference.npz", **reference)
print("EXPORTED", sum(map(len, blob))*8/1e6, "MB", flush=True)
