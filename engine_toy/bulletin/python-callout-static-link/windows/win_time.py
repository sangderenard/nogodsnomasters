"""Windows: load time, first call, time per call of the contract-built callout_node.dll. One fresh process per round.
usage: python win_time.py NODE.dll   (host = the row host's own position: python311.dll not already loaded)"""
import subprocess, sys, statistics, pathlib, re
here = pathlib.Path(__file__).parent; node = pathlib.Path(sys.argv[1]).resolve(); exe = node.parent / "win_host.exe"
subprocess.run(["gcc", "-O2", str(here / "win_host.c"), "-o", str(exe)], check=True)
rows = []
for _ in range(10):
    r = subprocess.run([str(exe), str(node)], capture_output=True, text=True, cwd=node.parent)
    m = re.match(r"load_ms=([\d.]+) first_ms=([\d.]+) per_call_ns=([\d.]+) ok=1", r.stdout)
    if not m: sys.exit(f"failed {r.returncode} {r.stdout} {r.stderr}")
    rows.append([float(x) for x in m.groups()])
for name, col in zip(("LoadLibrary ms", "first call ms", "per call ns"), zip(*rows)):
    print(f"{name}: median {statistics.median(col):.2f} ({min(col):.2f}-{max(col):.2f})")
