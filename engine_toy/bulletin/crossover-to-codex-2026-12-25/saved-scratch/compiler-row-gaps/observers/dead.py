"""Observation: each verdict on ``add``'s formals as dead record handles."""
import sys, pathlib, os, runpy
sys.path.insert(0, "."); S = pathlib.Path(__file__).resolve().parents[1]
import threading; threading.Timer(100, lambda: (print("TIME LIMIT", flush=True), os._exit(3))).start()
import src.compiler.fortran_c_shell as f
o = f._is_dead_conceptual_record_argument
def shown(arg, ids, used, *a, **k):
    r = o(arg, ids, used, *a, **k); L = sys._getframe(1).f_locals; n = str(L.get("function_name") or L.get("symbol") or getattr(L.get("function"), "name", ""))
    if "add" in n or "add" in str(getattr(sys._getframe(2).f_locals.get("function"), "name", "")): print("DEAD?", n[-40:], "line", sys._getframe(1).f_lineno, int(arg.id), arg.dtype, "->", r, "in ids", int(arg.id) in ids, "used", int(arg.id) in used, {q: str(v)[:50] for q, v in (arg.accounting or {}).items()}, flush=True)
    return r
f._is_dead_conceptual_record_argument = shown
sys.argv = [str(S / "o1_probe.py"), sys.argv[1]]; runpy.run_path(sys.argv[0], run_name="__main__"); os._exit(0)
