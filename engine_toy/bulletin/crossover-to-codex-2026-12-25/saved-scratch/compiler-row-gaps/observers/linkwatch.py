"""Observation: every linked-member decision for calls out of root, with the line that asked."""
import sys, pathlib, os, runpy
sys.path.insert(0, "."); S = pathlib.Path(__file__).resolve().parents[1]
import threading; threading.Timer(105, lambda: (print("TIME LIMIT", flush=True), os._exit(3))).start()
import src.compiler.fortran_c_shell as f
o = f._linked_caller_member; seen = set()
def w(caller, record, cid, ctab, rtab, *a, **k):
    r = o(caller, record, cid, ctab, rtab, *a, **k)
    fr = sys._getframe(1); L = fr.f_locals
    t = lambda x: {int(i): [(q.name, tuple(q.value_ids)) for q in d.fields] for i, d in getattr(x, "records", {}).items()}
    line = f"LINK line {fr.f_lineno} {str(caller)[-20:]} -> {str(record.callee_symbol)[-34:]} formal {cid} => {r} args {record.argument_bindings} res {getattr(record, 'result_bindings', None)} frame {getattr(record, 'frame_bindings', None)} callee {t(ctab)} caller {t(rtab)} owners {dict(L['owner_by_slot']) if 'owner_by_slot' in L else None}"
    if line not in seen: seen.add(line); print(line, flush=True)
    return r
f._linked_caller_member = w
sys.argv = [str(S / "o1_probe.py"), sys.argv[1]]; runpy.run_path(sys.argv[0], run_name="__main__"); os._exit(0)
