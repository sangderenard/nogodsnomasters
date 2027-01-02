"""The board's last chip: ordinary Adam, every weight in one row, its gradient clipped to a length first. Adam's own two averages are the caller's."""
from cards import *
from reverse import Program
from nets import NETS
import pickle, src.common.tensors.abstraction as ab
from src.compiler.llvm_training_runtime import compile_native_graph_forward
from src.compiler.ssa_llvm_backend import prepare_artifact_execution
def adam(w, g, m, v, rate, most, one, two):
    """`one`, `two`: what is left of the averages' start, .9 and .999 to the number of steps."""
    size = ((g*g).sum()+1e-30).sqrt(); g = g*(most/(size+most)*1.)
    m, v = m*.9+g*.1, v*.999+g*g*.001
    return w-(m/(1.-one))/((v/(1.-two)).sqrt()+1e-8)*rate, m, v, size
if __name__ == "__main__":
    whose = next((a[4:] for a in __import__("sys").argv if a.startswith("net=")), "herd"); own = "" if whose == "herd" else "_"+whose          # every network card has an Adam as long as its own weights
    n = sum(int(np.prod(s)) for s in NETS[whose].shapes().values()); p = Program("creature_adam"+own); takes = "w", "g", "m", "v", "rate", "most", "one", "two"; b = {a: O.input(p, (n,) if a in "wgmv" else (1,)) for a in takes}
    with p.activate(), ab.AbstractTensor.use_backend("ssa"): out = adam(*b.values()); out = (*out[:3], out[3].reshape(1))
    where = pathlib.Path("chips")/("adam"+own); where.mkdir(parents=True, exist_ok=True); made = compile_native_graph_forward(out, bindings=b, source=open(__file__).read(), name="creature_adam"+own, directory=where)
    pickle.dump({"ids": made.input_value_ids, "outs": dict(zip(("w_after", "m_after", "v_after", "size"), made.output_value_ids)), "library": str(made.artifact.library_path), "artifact": made.artifact}, open(where/"chip.pickle", "wb"))
    r = np.random.default_rng(0); x = {a: r.normal(size=n) for a in "wgm"} | {"v": r.normal(size=n)**2, "rate": [1e-3], "most": [1.], "one": [.9**5], "two": [.999**5]}; x = {a: np.array(v, float) for a, v in x.items()}
    o = prepare_artifact_execution(made.artifact, {made.input_value_ids[a]: v for a, v in x.items()}).run().buffers; names = "w_after", "m_after", "v_after", "size"
    print("adam off %.1e" % max(np.abs(np.asarray(h).ravel()-np.array(o[i]).ravel()).max() for h, i in zip(adam(**{a: plain_(v) for a, v in x.items()}), made.output_value_ids)), n, "weights")
