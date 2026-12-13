"""The chip programmer's controller: a Nodus python row (NODUSPYROW, MODE INTERPRETED) that programs chips.

This is the program on the programmer's own controller chip. Nodus calls `programmer_row` every tick; the row
calls out to a Python process that runs the compile, so a tick never waits on it:

  job      bytes    the job, JSON (below); a new job (different bytes) is a new burn
  go       float64  the START button: a rising edge starts the job
  -> state float64  0 idle, 1 compiling, 2 programmed (built and loadable), 3 verified, -1 failed
  -> result bytes   JSON: the product directory, the library, its entry, the verify error, or the failure

The job (what the source bed holds and what the TARGET knob asks for):

  {"name": "envelope", "kind": "python",                  python or abstract-tensor (both go through Turing's
                                                            AST ingest; abstract-tensor may give source_text)
   "source_path": ".../chips/envelope_chip.py", "entry": "envelope_row",
   "inputs": ["gate", "level", "attack_s", "release_s", "dt"],   the chip's input pins, in its signature's order
   "outputs": ["level_next"],                                    its output pins
   "batch": 4,                                                   lanes per pin (each pin a float64 [batch])
   "target": "row",
   "products": ".../programmed"}                                 where burned chips are kept

The compile is Nodus's own: tools/turing_row_tool_compiler.py (Turing, AST ingest -> repository SSA -> LLVM),
run as `python turing_row_tool_compiler.py --request <job>/request.json` in a child process. A loadable product
is then verified: its library is loaded, its entry called on test inputs, and its outputs compared with the
source function run on the same inputs (numpy arrays standing in for the tensors). Only rows are burned here;
a table or canvas target is assembled from programmed rows by tools/compile_row_table.py.
"""
from __future__ import annotations

import ctypes
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

NODUS_ROOT = Path(os.environ.get("NODUS_ROOT", Path(__file__).resolve().parents[3] / "nodus"))
TURING_ROOT = Path(os.environ.get("TURING_ROOT", Path(__file__).resolve().parents[3] / "Turing"))
TENSOR_TYPE = "src.common.tensors.abstraction.AbstractTensor"
VERIFY_TOL = 1e-9
#: the interpreter the call-out runs (inside Nodus, sys.executable is the host, not Python)
PYTHON = os.environ.get("PROGRAMMER_PYTHON") or shutil.which("python3") or sys.executable

IDLE, COMPILING, PROGRAMMED, VERIFIED, FAILED = 0.0, 1.0, 2.0, 3.0, -1.0

_jobs: dict = {}            # job digest -> {"proc", "dir", "state", "result"}
_last_go = [0.0]


def _digest(job_bytes: bytes) -> str:
    return hashlib.sha256(job_bytes).hexdigest()[:16]


def _roots(job: dict):
    return Path(job.get("turing_root", TURING_ROOT)), Path(job.get("nodus_root", NODUS_ROOT))


def write_request(job: dict, directory: Path) -> Path:
    """The row compiler's request for `job`, with its extraction contract: each pin a float64 [batch] span."""
    import yaml
    turing_root, _ = _roots(job)
    directory.mkdir(parents=True, exist_ok=True)
    batch = int(job.get("batch", 1))
    contract = yaml.safe_load((turing_root / "extraction_contracts" / "program_extraction.yaml").read_text())
    contract["program_abi"] = {"records": {}, "bindings": [], "values": [
        {"function": job["entry"], "parameter": n, "storage": "span", "dtype": "float64", "rank": 1,
         "shape": [batch], "python_type": TENSOR_TYPE} for n in job["inputs"]]}
    (directory / "contract.yaml").write_text(yaml.safe_dump(contract))
    columns = [{"name": n, "role": "input", "dtype": "f64", "shape": [batch]} for n in job["inputs"]]
    columns += [{"name": n, "role": "output", "dtype": "f64", "shape": [batch]} for n in job["outputs"]]
    request = {"row_entry": job["entry"], "columns": columns, "backend": "llvm",
               "output_dir": str(directory / "product"), "turing_root": str(turing_root),
               "extraction_contract": str(directory / "contract.yaml"), "allow_uncompiled": False}
    if job.get("source_text"):
        request["source_text"] = job["source_text"]
    else:
        request["source_path"] = str(Path(job["source_path"]).resolve())
    path = directory / "request.json"
    path.write_text(json.dumps(request, indent=1))
    return path


def start(job: dict, directory: Path) -> subprocess.Popen:
    """The call-out: the compile in its own Python process (its log in <directory>/compile.log)."""
    request = write_request(job, directory)
    _, nodus_root = _roots(job)
    log = open(directory / "compile.log", "w")
    return subprocess.Popen([PYTHON, "-W", "ignore", str(nodus_root / "tools" / "turing_row_tool_compiler.py"),
                             "--request", str(request)], cwd=str(nodus_root), stdout=log, stderr=subprocess.STDOUT)


def _source_function(job: dict):
    if job.get("source_text"):
        space: dict = {}
        exec(compile(job["source_text"], f"<{job['name']}>", "exec"), space)
        return space[job["entry"]]
    spec = importlib.util.spec_from_file_location(f"chip_{job['name']}", job["source_path"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, job["entry"])


def call_product(product: Path, inputs: dict) -> dict:
    """Run a burned row: load its library, hand its entry one float64 buffer per BUFFER line of its ABI."""
    import numpy as np
    manifest = json.loads((product / "nodus-row-tool-product.json").read_text())
    backend = product / "backend"
    abi_path = next(backend.glob("*.nodus_buffer_abi.txt"))
    lib_path = next(p for p in backend.iterdir() if p.suffix in (".dll", ".so", ".dylib"))
    values, names, order, entry = {}, {}, [], manifest["row_entry"]
    for line in abi_path.read_text().splitlines():
        part = line.split()
        if not part:
            continue
        if part[0] == "ENTRY":
            entry = part[1].strip('"')
        elif part[0] == "VALUE":
            values[part[2].strip('"')] = (part[1], [int(d) for d in part[5:]] or [1])
        elif part[0] == "COLUMN":
            names[part[1].strip('"')] = part[2].strip('"')
        elif part[0] == "BUFFER":
            order.append(part[1].strip('"'))
    arrays = []
    for ssa in order:
        role, shape = values[ssa]
        a = (np.ascontiguousarray(np.broadcast_to(np.asarray(inputs[names[ssa]], dtype=np.float64), shape))
             if role == "INPUT" else np.zeros(shape, dtype=np.float64))
        arrays.append(a)
    lib = ctypes.CDLL(str(lib_path))
    fn = getattr(lib, entry)
    fn.restype = None
    fn.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
    buffers = (ctypes.c_void_p * len(arrays))(*[a.ctypes.data for a in arrays])
    fn(buffers, None)
    return {names[s]: a for s, a in zip(order, arrays) if values[s][0] == "OUTPUT"}


def verify(job: dict, product: Path) -> float:
    """The burned chip against its source on the same inputs: the largest difference over every output.
    The source runs on numpy arrays (the tensor operations a row uses: + - * /, abs, clamp, exp, ...)."""
    import numpy as np

    class T(np.ndarray):                     # numpy with the AbstractTensor methods a row source calls
        def clamp(self, min=None, max=None):
            return np.clip(self, min, max).view(T)
        def exp(self): return np.exp(self).view(T)
        def sin(self): return np.sin(self).view(T)
        def cos(self): return np.cos(self).view(T)
        def sqrt(self): return np.sqrt(self).view(T)
        def log(self): return np.log(self).view(T)
        def floor(self): return np.floor(self).view(T)
        def tanh(self): return np.tanh(self).view(T)

    rng = np.random.default_rng(7)
    batch = int(job.get("batch", 1))
    inputs = {n: rng.uniform(0.05, 1.0, batch) for n in job["inputs"]}
    got = call_product(product, inputs)
    want = _source_function(job)(*[inputs[n].view(T) for n in job["inputs"]])
    want = want if isinstance(want, tuple) else (want,)
    return float(max(np.max(np.abs(np.asarray(w) - got[n])) for n, w in zip(job["outputs"], want)))


def poll(key: str) -> None:
    j = _jobs[key]
    if j["state"] != COMPILING or j["proc"] is None or j["proc"].poll() is None:
        return
    product = j["dir"] / "product"
    try:
        manifest = json.loads((product / "nodus-row-tool-product.json").read_text())
    except (OSError, ValueError):
        manifest = {"loadable": False}
    if j["proc"].returncode != 0 or not manifest.get("loadable"):
        tail = (j["dir"] / "compile.log").read_text().splitlines()[-6:]
        j.update(state=FAILED, result={"error": "the compile made no loadable row", "log": tail,
                                       "build_error": manifest.get("build_error")})
        return
    lib = next((p for p in (product / "backend").iterdir() if p.suffix in (".dll", ".so", ".dylib")), None)
    j.update(state=PROGRAMMED, result={"product": str(product), "library": str(lib),
                                       "entry": manifest.get("row_entry")})
    try:
        err = verify(j["job"], product)
        j["result"]["verify_max_error"] = err
        j["state"] = VERIFIED if err <= VERIFY_TOL else FAILED
        if j["state"] == FAILED:
            j["result"]["error"] = f"the burned row differs from its source by {err:g}"
    except Exception as e:                      # programmed, but the check itself could not run
        j["result"]["verify_error"] = f"{type(e).__name__}: {e}"


def programmer_row(job: bytes, go: float):
    """The row: (state, result). A rising edge on `go` with a job starts it; every tick polls it."""
    rising = go >= 0.5 and _last_go[0] < 0.5
    _last_go[0] = go
    if not job:
        return IDLE, b""
    key = _digest(bytes(job))
    if key not in _jobs and rising:
        spec = json.loads(bytes(job))
        directory = Path(spec.get("products", "programmed")) / f"{spec['name']}-{key}"
        try:
            _jobs[key] = {"job": spec, "dir": directory, "state": COMPILING, "result": {},
                          "proc": start(spec, directory)}
        except Exception as e:                  # the job could not start: say why on the result port
            _jobs[key] = {"job": spec, "dir": directory, "state": FAILED, "proc": None,
                          "result": {"error": f"could not start: {type(e).__name__}: {e}"}}
    if key not in _jobs:
        return IDLE, b""
    poll(key)
    j = _jobs[key]
    return j["state"], json.dumps({"name": j["job"]["name"], **j["result"]}).encode()


def run(job: dict, *, timeout_s=3600.0, period_s=1.0) -> tuple:
    """Drive the row as the machine's table would: press START once, then tick until it settles."""
    import time
    data = json.dumps(job).encode()
    state, result = programmer_row(data, 1.0)
    t0 = time.time()
    while state == COMPILING and time.time() - t0 < timeout_s:
        time.sleep(period_s)
        state, result = programmer_row(data, 0.0)
    return state, json.loads(result or b"{}")


def descriptor(path) -> Path:
    """This chip's NODUSPYROW descriptor, for Nodus to deploy it as a row (nodus_graph.turing)."""
    sys.path.insert(0, str(NODUS_ROOT))
    from nodus_graph.turing import PythonRowPort, write_python_row_descriptor
    return write_python_row_descriptor(
        path, tool_id="machine.chip-programmer.controller", tool_name="Chip programmer controller",
        source_path=__file__, module_name="programmer_chip", callable_name="programmer_row",
        inputs=[PythonRowPort("job", "bytes", "JOB"), PythonRowPort("go", "float64", "START")],
        outputs=[PythonRowPort("state", "float64"), PythonRowPort("result", "bytes")])


if __name__ == "__main__":                      # python programmer_chip.py job.json : burn one job from a shell
    state, result = run(json.loads(Path(sys.argv[1]).read_text()))
    print(json.dumps({"state": state, **result}, indent=1))
    sys.exit(0 if state == VERIFIED else 1)
