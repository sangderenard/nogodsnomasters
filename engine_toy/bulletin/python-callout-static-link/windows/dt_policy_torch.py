"""Import and call the dt policy row with torch available or blocked. usage: dt_policy_torch.py with|without  (cwd = nodus tools folder's parent repo)"""
import sys, time
sys.dont_write_bytecode = True
if sys.argv[1] == "without": sys.modules["torch"] = None      # "import torch" then raises ImportError, as on a machine without it
sys.path[:0] = [r"C:/dev/Powershell/nodus/module_library/source/tools", r"C:/dev/Powershell/turing"]
t = time.perf_counter(); import _nodus_dt_policy as row; a = time.perf_counter() - t
out = [row.steer(0.01, speed, 0.02, 0) for speed in (1.0, 2.0, 0.5, 40.0)]
t = time.perf_counter(); [row.steer(0.01, 1.0, 0.02, 0) for _ in range(200)]; b = (time.perf_counter() - t) / 200
print(sys.argv[1], "torch: import", round(a, 2), "s; per call", round(b * 1e3, 3), "ms; results", out)
