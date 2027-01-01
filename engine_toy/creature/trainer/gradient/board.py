"""Everything the native loop is given: board.txt and board.bin. Each chip's file, its places and the constants that stay in them; each body as it stands; the examples in forces."""
from cards import *
import pickle
NAMES = [a for a in ("Dog", "Hen", "Horse", "Cat") if (pathlib.Path("chips")/a/"back"/"chip.pickle").exists()]; blob, lines = [], []
def put(a): at = sum(map(len, blob)); blob.append(np.ascontiguousarray(a, float).ravel()); return at
def chip(which, where, fixed):
    k = pickle.load(open(where/"chip.pickle", "rb")); a = k["artifact"]; place = {int(i): s for s, i in enumerate(a.buffer_order)}; sizes = [int(np.prod(s or (1,))) for s in a.buffer_shapes]
    assert all(t in ("double", "float64") for t in (a.buffer_dtypes or ())), a.buffer_dtypes
    named = {n: place[int(i)] for n, i in {**k["ids"], **{"="+n: i for n, i in k["outs"].items()}}.items() if int(i) in place}
    lines.append(f"chip {which} {a.name} {pathlib.Path(k['library']).resolve().as_posix()} {len(sizes)} "+" ".join(map(str, sizes))); lines.append(f"{len(named)} "+" ".join(f"{n} {s}" for n, s in named.items()))
    own = [n for n in named if n in fixed]; lines.append(f"{len(own)} "+" ".join(f"{n} {put(fixed[n])}" for n in own))
w = fresh(); lines.append(f"weights {len(w)} "+" ".join(f"{n} {v.size}" for n, v in w.items())+f" {put(np.concatenate([v.ravel() for v in w.values()]))}"); lines.append(f"wants {len(WANTS)} "+" ".join(WANTS))
chip("adam", pathlib.Path("chips/adam"), {}); lines.append(f"animals {len(NAMES)}")
for a in NAMES:
    d = animal(a); plan, c, plain = facts(d, a); c = {**{k: np.asarray(v, float) for k, v in d.constants.items()}, **c, "floor": np.array([d.skeleton.floor])}; z = np.load(f"forces_{a}.npz"); n = len(d.pins)
    lines.append(f"{a} {n} {len(d.contact_n)} {d.sample/2!r} {float(d.tall)!r} {plain['weight']!r} {plain['stands']!r} {put(d.skeleton.heads[0])} {put(d.constants['peak'])}")
    for which in ("ahead", "back", "loss"): chip(which, pathlib.Path("chips")/a/which, c)
    motions = sorted({k.split("/")[0] for k in z.files}); lines.append(f"examples {len(motions)}")
    for m in motions: lines.append(f"{m.replace(' ', '-')} {len(z[m+'/q'])} {float(z[m+'/seconds'])!r} "+" ".join(str(put(z[f'{m}/{k}'])) for k in ("q", "hips", "turn", "v", "torque", "contact_n", "want", "goes")))
np.concatenate(blob).tofile("board.bin"); open("board.txt", "w").write("\n".join(lines)+"\n"); print("board:", NAMES, sum(map(len, blob))*8/1e6, "MB")
