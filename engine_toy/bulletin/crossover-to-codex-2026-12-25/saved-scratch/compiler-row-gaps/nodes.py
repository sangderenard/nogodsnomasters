"""Observation only: nodes.py CASE ... : print graph nodes of every function when host scalars are checked."""
import sys, runpy, pathlib
sys.path.insert(0, str(pathlib.Path.cwd()))
import src.compiler.glsl_deployment_strategy as g
orig = g._refuse_unsettled_host_scalars
seen = set()
def show(G, tag):
    if tag in seen: return
    seen.add(tag)
    print("GRAPH", tag, "outputs", G.graph.get("function_outputs"))
    for n, d in G.nodes(data=True):
        a = {k: v for k, v in (d.get("attributes") or {}).items() if k not in ("source_text",) and len(str(v)) < 160}
        print("  ", n, d.get("label"), d.get("type"), "parents", d.get("parents"), a)
import inspect
def hook(*a, **k):
    f = inspect.currentframe().f_back
    for v in list(a) + list(k.values()):
        G = getattr(v, "G", None)
        if G is not None: show(G, str(G.graph.get("function_name") or G.graph.get("name") or id(G)))
        try:
            for e in list(getattr(v.function_table, "entries", {}).values()) if hasattr(v, "function_table") else ():
                GG = getattr(getattr(e, "graph", None), "G", None)
                if GG is not None and len(GG) < 40: show(GG, str(GG.graph.get("function_name") or getattr(e, "name", id(GG))))
        except Exception as x: print("ft", x)
    return orig(*a, **k)
g._refuse_unsettled_host_scalars = hook
runpy.run_path(str(pathlib.Path(__file__).with_name("o1_probe.py")), run_name="__main__")
