"""Observation: root's calls and call records, each time the linked-member rule is asked, plus graph nodes once."""
import sys, pathlib, os, runpy
sys.path.insert(0, "."); S = pathlib.Path(__file__).resolve().parents[1]
import threading; threading.Timer(105, lambda: (print("TIME LIMIT", flush=True), os._exit(3))).start()
import src.compiler.fortran_c_shell as f
o = f._exact_structural_value_origin; seen = set(); done = []
def w(graph, vid, *a, **k):
    L = sys._getframe(1).f_locals
    if "descriptors_by_owner" in L and "root" in str(L.get("function_name")):
        if not done:
            done.append(1)
            for n, d in L["graph"].nodes(data=True): print("NODE", n, "vid", d.get("value_id"), d.get("op") or d.get("type"), [(int(p), str(r)) for p, r in d.get("parents") or ()], "line", getattr(d.get("expr_obj"), "lineno", None), {q: str(v)[:90] for q, v in (d.get("attributes") or {}).items() if q in ("attribute_slot", "field_state_cell", "call_receiver_field_state_cells", "class_ref", "result_class_ref")}, flush=True)
        fn = L["function"]
        s = "CALLS " + str([(None if i.res is None else int(i.res.id), str(i.attributes.get("callee"))[-26:], i.attributes.get("plan_callsite_id"), [int(x.id) for x in i.args]) for b in fn.blocks.values() for i in b.instrs if i.op == "Call"])
        r = "RECS " + str([(c.callsite_id, str(c.callee_symbol)[-26:], c.argument_bindings, c.result_bindings) for c in (L.get("call_records") or {}).get(L["function_name"], ())])
        for x in (s, r):
            if x not in seen: seen.add(x); print(x, flush=True)
    return o(graph, vid, *a, **k)
f._exact_structural_value_origin = w
sys.argv = [str(S / "o1_probe.py"), sys.argv[1]]; runpy.run_path(sys.argv[0], run_name="__main__"); os._exit(0)
