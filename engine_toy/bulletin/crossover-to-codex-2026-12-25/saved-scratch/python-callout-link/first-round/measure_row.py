import subprocess, statistics, re, os, pathlib, time
here = pathlib.Path(__file__).parent
env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
def run(args, extra=None):
    t = time.perf_counter()
    out = subprocess.run([str(here/"row_harness.exe"), *args], cwd=here, capture_output=True, text=True, env={**env, **(extra or {})}).stdout
    wall = (time.perf_counter() - t) * 1e3
    g = lambda k: (lambda m: float(m.group(1)) if m else None)(re.search(k + r"=([\d.]+)", out))
    return wall, g("initialize_ms"), g("first_call_ms"), g("per_call_ns"), g("row_plugin_loadlibrary_ms")
triv = [str(here/"trivial_row.py"), str(here/"_nodus_dt_policy__d4d40518_cpython.dll")]
run(["trivial", "0", *triv])
rows = [run(["trivial", "0", *triv]) for _ in range(21)]
med = lambda i: statistics.median(r[i] for r in rows); mn = lambda i: min(r[i] for r in rows)
pers = sorted(run(["trivial", "2000000", *triv])[3] for _ in range(5))
print("trivial Python row through nodus_python_row.dll (python311.dll, installed Python)")
print(f"  process wall ms  min {mn(0):.1f} median {med(0):.1f}")
print(f"  initialize ms    min {mn(1):.2f} median {med(1):.2f}")
print(f"  first call ms    min {mn(2):.3f} median {med(2):.3f}")
print(f"  row plugin LoadLibrary ms  min {mn(4):.3f} median {med(4):.3f}")
print(f"  per call ns      min {pers[0]:.1f} median {statistics.median(pers):.1f}")
dt = ["dt", "1000", "C:/dev/Powershell/nodus/module_library/source/tools/_nodus_dt_policy.pyabi"]
rows = [run(dt, {"PYTHONPATH": "C:/dev/Powershell/turing"}) for _ in range(5)]
print("dt policy row (nodus.studio.dt.policy), 1000 calls")
print(f"  initialize ms    min {mn(1):.0f} median {med(1):.0f}")
print(f"  first call ms    min {mn(2):.1f} median {med(2):.1f}")
print(f"  per call us      min {mn(3)/1e3:.1f} median {med(3)/1e3:.1f}")
