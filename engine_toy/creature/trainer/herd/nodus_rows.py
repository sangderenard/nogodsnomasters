"""The trainer's chips as Nodus row tools. A chip is already a native library with every buffer named; Nodus takes one as it is, given a NODUS BUFFER ABI
descriptor and a receipt (nodus/include/turing_product_adopter.h). Nothing is compiled here.
    nodus_rows.py [chip...]        from build/herd (or wherever the chips lie) into nodus-products/<chip>, each one then run through its descriptor alone
What a chip is given and what it says are columns of the table it sits in, by the names cards.py gives them; the rest is its own working room."""
import ctypes, hashlib, json, pathlib, pickle, shlex, shutil, sys
import numpy as np
CHIPS = "mind", "will", "move", "loss", "swing", "pose", "mind_back", "will_back", "move_back", "adam"
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def columns(k):
    """Every buffer the chip has, in the order it takes them: (value, role, column or nothing, shape)."""
    a = k["artifact"]; given, said = {int(i): n for n, i in k["ids"].items()}, {int(i): n for n, i in k["outs"].items()}; both = set(given) & set(said)
    if both or a.extent_order or a.shortfalls: raise ValueError((a.name, "a buffer both given and said, runtime extents, or shortfalls", both, a.extent_order, a.shortfalls))
    if any(t not in ("double", "float64") for t in (a.buffer_dtypes or ())): raise ValueError((a.name, a.buffer_dtypes))
    return [(int(i), "INPUT" if int(i) in given else "OUTPUT" if int(i) in said else "WORKSPACE", given.get(int(i)) or said.get(int(i)), tuple(s or (1,))) for i, s in zip(a.buffer_order, a.buffer_shapes, strict=True)]
def write(which, chips, out):
    k = pickle.load(open(chips/which/"chip.pickle", "rb")); a = k["artifact"]; rows = columns(k); home = out/which; back = home/"backend"; back.mkdir(parents=True, exist_ok=True); library = back/f"{a.name}.dll"; shutil.copyfile(k["library"], library)
    name = lambda i, c: "%"+(c or f"room_{i}"); text = ["NODUS BUFFER ABI V2", 'BACKEND "llvm"', f'TOOL "creature.{which}.llvm" "creature trainer: {which}"', f'ENTRY "{a.name}"', 'EXTENT_DTYPE "i32"']
    text += [f'VALUE {role} "{name(i, c)}" "f64" {len(s)} '+" ".join(map(str, s)) for i, role, c, s in rows]; text += [f'COLUMN "{name(i, c)}" "{c}"' for i, _, c, _ in rows if c]; text += [f'BUFFER "{name(i, c)}"' for i, _, c, _ in rows]
    abi = back/f"{a.name}.nodus_buffer_abi.txt"; abi.write_text("\n".join(text)+"\n", encoding="utf-8", newline="\n"); shutil.copyfile(pathlib.Path(__file__).with_name("adam.py" if which.startswith("adam") else "nets.py" if which.startswith("mind_") and which != "mind_back" else "cards.py"), home/"authored-source.py")
    rel = lambda p: p.relative_to(home).as_posix(); manifest = {"schema": "nodus-turing-row-tool-product-v1", "loadable": True, "backend": "llvm", "row_entry": a.name, "artifacts": [{"kind": "native-library", "path": rel(library), "sha256": digest(library)}, {"kind": "buffer-abi", "path": rel(abi), "sha256": digest(abi)}]}
    (home/"nodus-row-tool-product.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8", newline="\n")
    (home/"nodus-row-tool-product.receipt").write_text(f'NODUS ROW TOOL PRODUCT V1\nBACKEND "llvm"\nMANIFEST "nodus-row-tool-product.json"\nABI "{rel(abi)}"\nBINARY "{rel(library)}"\n', encoding="utf-8", newline="\n"); return home
def run(home, feed):
    """The product as a stranger sees it: its receipt, its descriptor, its library, and no pickle."""
    said = dict(shlex.split(l) for l in (home/"nodus-row-tool-product.receipt").read_text().splitlines()[1:]); entry, shape, role, column, order = None, {}, {}, {}, []
    for w in map(shlex.split, (home/said["ABI"]).read_text().splitlines()[1:]):
        if w[0] == "ENTRY": entry = w[1]
        elif w[0] == "VALUE": role[w[2]], shape[w[2]] = w[1], tuple(map(int, w[5:5+int(w[4])]))
        elif w[0] == "COLUMN": column[w[1]] = w[2]
        elif w[0] == "BUFFER": order.append(w[1])
    have = {v: np.array(feed[column[v]], float).reshape(shape[v]).copy() if role[v] == "INPUT" else np.zeros(shape[v]) for v in order}; call = getattr(ctypes.CDLL(str((home/said["BINARY"]).resolve())), entry); call.restype = None
    call((ctypes.c_void_p*len(order))(*(have[v].ctypes.data for v in order)), (ctypes.c_int32*1)(0)); return {column[v]: have[v] for v in order if role[v] == "OUTPUT"}
if __name__ == "__main__":
    import shared  # puts Turing on the path, as for every other script here
    from src.compiler.ssa_llvm_backend import prepare_artifact_execution
    chips, out = pathlib.Path("chips"), pathlib.Path("nodus-products"); bad = 0
    for which in sys.argv[1:] or CHIPS:
        home = write(which, chips, out); k = pickle.load(open(chips/which/"chip.pickle", "rb")); rows = columns(k); r = np.random.default_rng(5); feed = {c: r.uniform(.1, .9, s) for _, role, c, s in rows if role == "INPUT"}
        e = prepare_artifact_execution(k["artifact"], {i: np.ascontiguousarray(feed[c], float) for i, role, c, _ in rows if role == "INPUT"}); o = e.run().buffers; mine = run(home, feed); same = all(np.array_equal(np.asarray(o[i]).ravel(), mine[c].ravel(), equal_nan=True) for i, role, c, _ in rows if role == "OUTPUT"); bad += not same
        size = lambda want: 8e-6*sum(int(np.prod(s)) for _, role, _, s in rows if role == want); print(f"  {which:10s} {sum(x[1] == 'INPUT' for x in rows):3d} given {size('INPUT'):5.1f} MB, {sum(x[1] == 'OUTPUT' for x in rows):3d} said {size('OUTPUT'):5.1f} MB, room {size('WORKSPACE'):6.1f} MB: {'the same, bit for bit' if same else 'NOT the same'}", flush=True); del e, o, mine
    sys.exit(bad)
