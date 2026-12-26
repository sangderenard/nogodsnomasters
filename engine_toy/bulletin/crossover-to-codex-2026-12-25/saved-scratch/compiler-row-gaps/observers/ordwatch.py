"""Observation: root's final graph (ids, parents, order receipts) when the field reads are loaded."""
import sys, pathlib, os, runpy, ast
sys.path.insert(0, "."); S = pathlib.Path(__file__).resolve().parents[1]
import threading; threading.Timer(105, lambda: (print("TIME LIMIT", flush=True), os._exit(3))).start()
import src.compiler.fortran_c_shell as f, src.compiler.precompile_to_ssa as p
o = p._inject_field_slot_access; done = []
def w(fn, **k):
    fr = sys._getframe(1); g = fr.f_locals.get("graph")
    if k.get("read_source_order") and "root" in fn.name:
        print("INJECT", k["field_ops"], k["read_source_order"], k["read_record_values"], flush=True)
        if not done and g is not None:
            done.append(1)
            print("GKEYS", sorted(g.graph), flush=True)
            for n, d in g.nodes(data=True):
                e = d.get("expr_obj")
                print("NODE", n, d.get("op") or d.get("type"), [(int(a), str(r)) for a, r in d.get("parents") or ()], "line", getattr(e, "lineno", None), {q: str(v)[:70] for q, v in d.items() if q not in ("expr_obj", "parents", "op", "type", "label", "children", "attributes")}, {q: str(v)[:60] for q, v in (d.get("attributes") or {}).items() if q in ("attribute", "source_type", "unroll_iteration", "loop_iteration", "effect_of", "source_node_id")}, flush=True)
    return o(fn, **k)
p._inject_field_slot_access = w
sys.argv = [str(S / "o1_probe.py"), sys.argv[1]]; runpy.run_path(sys.argv[0], run_name="__main__"); os._exit(0)
