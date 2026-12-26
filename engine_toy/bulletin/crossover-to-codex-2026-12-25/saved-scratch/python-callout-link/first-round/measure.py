import subprocess, time, statistics, re, sys, os, pathlib
base = pathlib.Path(__file__).parent
forms = [
    ("dyn311 (contract as it is: python311.dll staged beside node)", base/"dyn311"/"harness_dyn311.exe"),
    ("dyn39  (same adapter, libpython3.9.dll)", base/"dyn39"/"bin"/"harness_dyn39.exe"),
    ("static39 (same adapter, libpython3.9.a linked in)", base/"static39"/"bin"/"harness_static39.exe"),
] + [(n, base/p) for n, p in (
    ("direct-dyn39 (direct C API calls, import lib)", "dyn39/bin/direct_dyn39.exe"),
    ("direct-static39 (direct C API calls, static)", "static39/bin/direct_static39.exe"),
) if (base/p).exists()]
env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
def run(exe, n):
    t = time.perf_counter()
    out = subprocess.run([str(exe), str(n)], cwd=exe.parent, capture_output=True, text=True, env=env)
    wall = (time.perf_counter() - t) * 1e3
    first = float(re.search(r"first_call_ms=([\d.]+)", out.stdout).group(1))
    per = re.search(r"per_call_ns=([\d.]+)", out.stdout)
    return wall, first, float(per.group(1)) if per else None
for name, exe in forms:
    run(exe, 0)
    rows = [run(exe, 0) for _ in range(21)]
    walls = sorted(r[0] for r in rows); firsts = sorted(r[1] for r in rows)
    pers = sorted(run(exe, 2_000_000)[2] for _ in range(5))
    print(f"{name}\n  exe bytes {exe.stat().st_size}"
          f"\n  process wall ms  min {walls[0]:.1f}  median {statistics.median(walls):.1f}"
          f"\n  first call ms    min {firsts[0]:.2f}  median {statistics.median(firsts):.2f}"
          f"\n  per call ns      min {pers[0]:.1f}  median {statistics.median(pers):.1f}")
