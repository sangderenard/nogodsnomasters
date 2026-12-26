"""Observation: each caller slot chosen for a frame binding of root, with the line that chose it."""
import sys, pathlib, os, runpy
sys.path.insert(0, "."); S = pathlib.Path(__file__).resolve().parents[1]
import threading; threading.Timer(105, lambda: (print("TIME LIMIT", flush=True), os._exit(3))).start()
import src.compiler.fortran_c_shell as f
code = None
def find(c):
    global code
    for k in c.co_consts:
        if hasattr(k, "co_name"):
            if "owner_by_slot" in k.co_varnames + k.co_cellvars: code = k
            find(k)
top = f._class_surface_ssa_program.__code__
if 'owner_by_slot' in top.co_varnames + top.co_cellvars: code = top
else: find(top)
print("WATCH code", code and code.co_name, code and code.co_firstlineno, flush=True)
last = {}
def local(frame, event, arg):
    L = frame.f_locals; o = L.get("owner_by_slot")
    if o is not None and "root" in str(L.get("caller_symbol")):
        now = (dict(o), dict(L.get("slot_by_owner") or {}))
        if now != last.get("v"):
            last["v"] = now
            print("SLOT line", frame.f_lineno, "callee", str(getattr(L.get("record"), "callee_symbol", ""))[-34:], "owners", now[0], "slots", now[1], "linked_owner", L.get("linked_owner"), "source_id", L.get("source_id"), "owner", L.get("owner"), flush=True)
    return local
def glob(frame, event, arg):
    return local if frame.f_code is code else None
sys.settrace(glob)
sys.argv = [str(S / "o1_probe.py"), sys.argv[1]]; runpy.run_path(sys.argv[0], run_name="__main__"); os._exit(0)
