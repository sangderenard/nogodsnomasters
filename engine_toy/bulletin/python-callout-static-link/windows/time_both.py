"""Alternate before/after staging, warm. usage: time_both.py"""
import cProfile, importlib.util, io, pathlib, pstats, shutil, sys, time
here = pathlib.Path(__file__).parent; mods = {}
for w in ("before", "after"):
    s = importlib.util.spec_from_file_location("src.compiler.stage_" + w, here / (w + ".py")); m = importlib.util.module_from_spec(s); sys.modules[s.name] = m; s.loader.exec_module(m); mods[w] = m
start = time.perf_counter()
for i, w in enumerate(("before", "after", "before", "after", "after")):
    if time.perf_counter() - start > 70: break
    m = mods[w]; out = here / "out_time"; shutil.rmtree(out, ignore_errors=True); rt = m.discover_cpython_runtime(); pr = cProfile.Profile() if i == 4 else None
    t = time.perf_counter(); pr and pr.enable(); m.stage_cpython_runtime(rt, out, module_identities=("time.perf_counter",)); pr and pr.disable()
    print(w, "(profiled)" if pr else "", f"{time.perf_counter()-t:.2f} s", flush=True)
    if pr:
        b = io.StringIO(); pstats.Stats(pr, stream=b).sort_stats("cumulative").print_stats(16)
        print("\n".join(l[:130] for l in b.getvalue().splitlines() if l.strip()))
