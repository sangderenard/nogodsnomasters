"""Cost of stage_cpython_runtime's per-entry is_file() before its exclusions. 40 s limit."""
import sysconfig, time
from pathlib import Path
s = Path(sysconfig.get_path("stdlib"))
t = time.perf_counter(); a = sorted(s.rglob("*")); print(f"sorted(rglob): {time.perf_counter()-t:.2f} s, {len(a)} entries", flush=True)
ex = [p for p in a if "site-packages" in p.relative_to(s).parts]; keep = [p for p in a if "site-packages" not in p.relative_to(s).parts]
for name, group in (("kept side", keep), ("site-packages", ex)):
    t = time.perf_counter(); n = 0
    for p in group:
        p.is_file(); n += 1
        if time.perf_counter() - t > 40: break
    print(f"is_file on {name}: {time.perf_counter()-t:.2f} s for {n} of {len(group)}", flush=True)
