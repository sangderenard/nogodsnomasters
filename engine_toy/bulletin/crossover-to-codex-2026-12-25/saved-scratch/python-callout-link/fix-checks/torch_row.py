"""Load and call the dt policy row; say when torch comes in. usage: torch_row.py TURING_ROOT"""
import sys, time, traceback
sys.dont_write_bytecode = True; sys.path[:0] = [r"C:/dev/Powershell/nodus/module_library/source/tools", sys.argv[1]]
class Watch:
    def find_spec(self, name, path=None, target=None):
        if name == "torch":
            print("torch asked for by:", [f"{f.filename.replace(chr(92),'/').split('/src/')[-1]}:{f.lineno}" for f in traceback.extract_stack() if "/src/" in f.filename.replace(chr(92), "/")][-3:])
sys.meta_path.insert(0, Watch())
t = time.perf_counter(); import _nodus_dt_policy as row; a = time.perf_counter() - t
print(f"import {a:.2f} s, torch loaded {'torch' in sys.modules}")
print("results", [row.steer(0.01, s, 0.02, 0) for s in (1.0, 2.0, 0.5, 40.0)], "torch loaded after calls", "torch" in sys.modules)
from src.common.tensors.abstraction import AbstractTensor
x = AbstractTensor.tensor([1.0, 2.0]); print("a tensor", type(x).__name__, "torch loaded after a tensor", "torch" in sys.modules)
