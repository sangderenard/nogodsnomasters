"""Observation: what ``add``'s graph is told about its record parameter, when the class surface starts."""
import sys, pathlib, os, runpy
sys.path.insert(0, "."); S = pathlib.Path(__file__).resolve().parents[1]
import threading; threading.Timer(100, lambda: (print("TIME LIMIT", flush=True), os._exit(3))).start()
import src.compiler.fortran_c_shell as f
orig = f._field_slot_ops; done = set()
def show(graph_obj, *a, **k):
    out = orig(graph_obj, *a, **k)
    g = getattr(graph_obj, "G", graph_obj); fr = sys._getframe(1)
    if any((d.get("attributes") or {}).get("attribute") == "total" for _, d in g.nodes(data=True)) or "total" in str(out[4:5]):
        key = (id(g), fr.f_lineno)
        if key not in done and len(done) < 40:
            done.add(key)
            print("OPS", fr.f_code.co_name, fr.f_lineno, "scope", str(g.graph.get("lexical_read_scope"))[:120], "ops", out[:2], "names", out[4], "| record_abi", str(g.graph.get("parameter_record_abi"))[:420], flush=True)
            for n, d in g.nodes(data=True):
                print("   ", n, d.get("op") or d.get("type"), [(int(p), str(r)) for p, r in d.get("parents") or ()], {q: str(v)[:70] for q, v in (d.get("attributes") or {}).items() if q in ("attribute","attribute_slot","field_declaration_cell","binding_name","class_ref","record_field_write","annotation")}, flush=True)
    return out
f._field_slot_ops = show
sys.argv = [str(S / "o1_probe.py"), sys.argv[1]]; runpy.run_path(sys.argv[0], run_name="__main__"); os._exit(0)
