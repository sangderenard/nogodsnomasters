"""The chip programmer: a source chip in, nodus chips out.

A machine on the bench (or in a rack) with an any-chip bed on its source side
and a gang of target sockets. Whatever goes in the source bed is a valid input
to the Turing compiler or already a nodus chip; what comes out in the target
sockets is a nodus chip of the kind the TARGET knob selects:

  row     a nodus row: small, its pinout is its API (its ports)
  table   a nodus table: a larger chip, its pinout is the table's external edges
  canvas  a nodus canvas: the big die, its pinout is its crossings

Its back carries LINK (an RJ45: the nodus contract socket / link the machine is
reached over, so a computer can hand it jobs and fetch what it bakes) and
SERIAL (a DE-9 console).

THE BED
  a universal ZIF socket takes any DIP to 48 pins, 0.3 or 0.6 in; a solderless
  breadboard takes any 0.3 in DIP with no matching socket at all. A board (a
  pcb.Machine) goes in as a DIP module, a small card on DIP pins, so a nested
  circuit is one insert, and the solver chip it compiles to is an insert again.

THE CONTRACTS (this module's real content; the mesh carries them)
  SOURCES   each source kind, the front end that reads it, and what it can become
  TARGETS   each target kind and what its pinout means
  route()   the stages (source kind, target kind) goes through, naming the tool for each
  ChipContract  one chip: its name, kind, pins (each a pcb.Signal), batch, settings, where it came
            from, its route, its status (blank, source, programmed, verified) and the artefact
            that stands for it once built. Every chip in the mesh carries its contract's record.
  Programmer.job()  a gang job: one source, N target sites, one contract each.

The programmer sends native row jobs on LINK to Nodus's Turing compile host.
The board supplies the pins, the source and its extraction contract. Nodus
compiles and adopts the result on the programmer's canvas. See CHIP_PROGRAMMER.md.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

import connector_bin as cbin
import connector_grid
import ic_parts
import lab_instrument as lab
import led_parts
import pcb
import print_labels
import synth_rack_parts as srp

# ---------------------------------------------------------------------
#  CONTRACTS
# ---------------------------------------------------------------------
#: each source kind: the front end that reads it, and the targets it can become
SOURCES = {
    "python": dict(reads="a Python function and what it reaches; its arguments are its pins",
                   front_end="the Turing compiler, its extraction contract's ingest_python route (the authored "
                             "Python and its reachable calls compiled; python_host_call only where the "
                             "contract names a callback)",
                   becomes=("row",)),
    "sympy": dict(reads="SymPy step equations (a law: its columns are its pins)",
                  front_end="Turing native_package (SymPy -> LLVM)",
                  becomes=("row",)),
    "abstract-tensor": dict(reads="an AbstractTensor function and its row request",
                            front_end="nodus tools/turing_row_tool_compiler.py (AbstractTensor -> LLVM row tool)",
                            becomes=("row",)),
    "javascript": dict(reads="one JavaScript function, JSDoc-typed (float64)",
                       front_end="Turing javascript_source_ingestion",
                       becomes=("row",)),
    "glsl": dict(reads="a GLSL shader stage", front_end="Turing glsl ingestion", becomes=("row",)),
    "board": dict(reads="a pcb.Machine: boards of chips, traces, connectors",
                  front_end="pcb.plan: each chip lowered by its kind, traces as the table's fields",
                  becomes=("row", "table", "canvas"),
                  note="nested: its chips are themselves sources; a board of one row is a row"),
    "row": dict(reads="a programmed nodus row", front_end="copy", becomes=("row", "table", "canvas"),
                note="an output is a valid insert: copied, or wrapped as a table or canvas"),
    "table": dict(reads="a programmed nodus table", front_end="copy", becomes=("table", "canvas")),
    "canvas": dict(reads="a programmed nodus canvas", front_end="copy", becomes=("canvas",)),
}
#: each target kind: what its pinout is
TARGETS = {
    "row": "its ports: a small chip, the pinout is its API",
    "table": "the table's external edges: rows inside, traces as its fields",
    "canvas": "its crossings: tables inside, cables as its edges, each table at its own speed",
}
#: the package each target is burned into (the blank that goes in a target site)
PACKAGES = {"row": ("plastic", 16, 0.3), "table": ("plastic", 40, 0.6), "canvas": ("ceramic", 48, 0.6)}


def route(source, target):
    """The stages a (source kind, target kind) job goes through, each (stage, tool). Refused when the source
    cannot become the target (a python prototype is a row only: it becomes more as part of a board)."""
    if source not in SOURCES:
        raise ValueError(f"unknown source kind {source!r}: one of {sorted(SOURCES)}")
    if target not in TARGETS:
        raise ValueError(f"unknown target kind {target!r}: one of {sorted(TARGETS)}")
    if target not in SOURCES[source]["becomes"]:
        raise ValueError(f"a {source} source becomes {SOURCES[source]['becomes']}, not a {target}"
                         + (": put it on a board" if source in ("python", "sympy", "abstract-tensor",
                                                                  "javascript", "glsl") else ""))
    stages = [("read", SOURCES[source]["front_end"])]
    if source in ("row", "table", "canvas"):
        if source != target:
            stages.append(("wrap", f"a {target} holding the {source} (its pinout carried out)"))
    elif source == "board":
        stages += [("plan", "pcb.plan: row order, each table's schedule, each cable's fifo"),
                   ("lower", "each chip by its kind (sympy / linear / nodus / python)"),
                   ("assemble", {"row": "--compile-table: the machine's rows compiled into one row",
                                 "table": "one nodus table: chips as rows, traces as fields",
                                 "canvas": "a nodus canvas: each machine a table, each cable an edge"}[target])]
    else:
        stages.append(("compile", "LLVM, the library behind a nodus row"))
    stages.append(("verify", "the built chip against its source on the same inputs"))
    return tuple(stages)


STATUSES = ("blank", "source", "programmed", "verified", "adopted")
LINK_PORT = 47711


@dataclass
class ChipContract:
    name: str
    kind: str                     # a SOURCES key: what the chip is now
    pins: tuple = ()              # pcb.Pin
    batch: int = 1
    settings: dict = field(default_factory=dict)
    origin: str = ""              # its source file, function or board
    status: str = "source"
    stages: tuple = ()            # its route, once programmed
    artefact: str = ""            # what stands for it once built (row tool id, table file, canvas file)

    def __post_init__(self):
        if self.status not in STATUSES:
            raise ValueError(f"status {self.status!r} not in {STATUSES}")
        if self.status != "blank" and self.kind not in SOURCES:
            raise ValueError(f"unknown chip kind {self.kind!r}")

    def pinout(self):
        """its pins as the table a datasheet prints: (number, name, direction, signal)."""
        return [(k + 1, p.name, p.direction,
                 f"{p.signal.element}x{p.signal.lanes} /{p.signal.frame} @{p.signal.rate_hz:g} {p.signal.meaning}")
                for k, p in enumerate(self.pins)]

    def record(self):
        return {"name": self.name, "kind": self.kind, "status": self.status, "batch": self.batch,
                "origin": self.origin, "settings": dict(self.settings), "artefact": self.artefact,
                "pinout": self.pinout(), "stages": [list(s) for s in self.stages]}


def blank(target):
    return ChipContract(f"blank-{target}", target, status="blank")


def from_chip(chip: pcb.Chip, origin=""):
    """A board chip as a source contract (its kind as SOURCES names it)."""
    kind = {"sympy": "sympy", "linear": "sympy", "nodus": "row", "python": "python"}[chip.kind]
    return ChipContract(chip.name, kind, tuple(chip.pins), chip.batch, dict(chip.settings), origin or chip.source)


def from_board(machine: pcb.Machine, origin=""):
    """A pcb.Machine as a source contract: its pins are the machine's connectors (what a cable reaches)."""
    chips = {c.name: c for b in machine.boards for c in b.chips}
    pins = []
    for con in machine.connectors:
        chip, _, pin = con.pin.partition(".")
        p = chips[chip].pin(pin)
        pins.append(pcb.Pin(con.name, p.direction, p.signal))
    return ChipContract(machine.name, "board", tuple(pins), origin=origin or f"pcb.Machine {machine.name}")


class Programmer:
    """The job logic: a source contract into a gang of `sites` target sockets."""

    def __init__(self, sites=4):
        self.sites = sites

    def job(self, source: ChipContract, target: str, sites=None):
        """One contract per site, each the source programmed to `target` (status programmed; the compile side
        makes the artefact and marks it verified)."""
        n = self.sites if sites is None else sites
        if not 1 <= n <= self.sites:
            raise ValueError(f"a gang of 1..{self.sites}, not {n}")
        stages = route(source.kind, target)
        artefact = {"row": f"nodus row tool chip.{source.name}", "table": f"nodus table {source.name}.table",
                    "canvas": f"nodus canvas {source.name}.canvas"}[target]
        return [replace(source, kind=target, status="programmed", stages=stages, artefact=artefact,
                        origin=source.origin or source.name) for _ in range(n)]

    def compile_wasm(self, source: ChipContract, equations, destination):
        """Export a scalar SymPy chip with its Turing-generated WebAssembly pinout."""
        import json
        from tempfile import TemporaryDirectory
        from zipfile import ZIP_DEFLATED, ZipFile

        from src.compiler.ssa_wasm_backend import emit_ssa_function_to_wasm
        from src.compiler.symbolic_equation_compiler import compile_sympy_equations

        if source.kind != "sympy" or source.batch != 1 or any(
                pin.direction not in ("in", "out") or pin.signal.element != "f64" or
                pin.signal.lanes != 1 or pin.signal.frame != 1 for pin in source.pins):
            raise ValueError("WebAssembly export requires a scalar f64 SymPy chip")
        name = source.settings.get("entry", source.name.replace("-", "_"))
        if not name.isascii() or not name.isidentifier():
            raise ValueError("WebAssembly entry must be an ASCII identifier")
        compiled = compile_sympy_equations(equations, name=name)
        artifact = emit_ssa_function_to_wasm(compiled.module, compiled.function.name)
        if not artifact.complete:
            reason = ", ".join(f"{fault.operation} ({fault.reason})" for fault in artifact.shortfalls)
            raise ValueError(f"{source.name}: Turing cannot emit WebAssembly for {reason}")
        inputs, outputs = ({pin.name for pin in source.pins if pin.direction == direction}
                           for direction in ("in", "out"))
        if inputs != set(artifact.input_names) or outputs != set(artifact.output_names):
            raise ValueError(f"{source.name}: WebAssembly ports differ from the board pinout")
        contract = {
            "schema": "turing.wasm-scalar-chip.v1",
            "chip": source.name, "source": source.origin, "entry": artifact.name,
            "module": f"{name}.wasm", "memory": "memory", "io_base": 0,
            "encoding": "little-endian f64",
            "inputs": dict(zip(artifact.input_names, artifact.input_offsets, strict=True)),
            "outputs": dict(zip(artifact.output_names, artifact.output_offsets, strict=True)),
            "imports": [{"module": item.module, "name": item.field, "kind": item.kind,
                         "parameters": item.parameter_types, "results": item.result_types}
                        for item in artifact.imports],
        }
        destination = Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        bundle = destination / f"{name}.zip"
        with TemporaryDirectory(dir=destination) as work:
            wat, wasm = artifact.write(work)
            archive_path = Path(work) / bundle.name
            with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as archive:
                for product in (wasm, wat):
                    archive.write(product, arcname=product.name)
                archive.writestr("pinout.json", json.dumps(contract, indent=2) + "\n")
                archive.writestr("README.txt", (
                    f"{name}\n\n"
                    f"Instantiate {wasm.name} with the imports in pinout.json. If the module imports\n"
                    "turing.turing_validation_error, supply an (i32) -> () function that reports\n"
                    "the error and aborts the call. Write inputs to the exported memory at the\n"
                    f"listed byte offsets, call {name}(0), and read the outputs at their offsets.\n"
                    "All slots hold little-endian IEEE 754 double-precision values.\n"
                    "The host owns clocks and any state carried from call to call.\n"
                ) + ("\n" + source.settings["wasm_notes"] if source.settings.get("wasm_notes") else ""))
            archive_path.replace(bundle)
        return bundle

    def burn(self, source, request=None, extraction_contract=None, *, jobs_dir, nodus_root=None, contract_id,
             port=LINK_PORT, wait_s=600., source_path=None, entry=None, batch=None, source_text=""):
        """Submit this chip's existing LLVM request to the powered Nodus programmer."""
        import json

        if source.kind not in ("python", "abstract-tensor"):
            raise ValueError(f"{source.name}: the native row job needs Python or AbstractTensor source")
        if request is None:
            place_job(jobs_dir, contract_id, entry=entry,
                      inputs=[pin.name for pin in source.pins if pin.direction in ("in", "state")],
                      outputs=[pin.name for pin in source.pins if pin.direction == "out"],
                      batch=int(batch or source.batch), source_path=source_path, source_text=source_text)
            result = submit(contract_id, jobs_dir, port=port or LINK_PORT, wait_s=wait_s)
            if result["status"] != "adopted":
                raise RuntimeError(f"burn {source.name}: {result['status']}: {result.get('error')}")
            product = Path(jobs_dir) / str(contract_id)
            request = json.loads((Path(jobs_dir) / f"{contract_id}.request.json").read_text(encoding="utf-8"))
            binding = bind_compiled_row(source,request,product)
            return replace(source, kind="row", status="adopted", stages=route(source.kind, "row"),
                           artefact=str(product), settings={**source.settings,"burn":result,"llvm_binding":binding})
        _check_request(source, request)
        if type(contract_id) is not int or not 0 < contract_id < 2**64:
            raise ValueError("A programmer contract needs a positive uint64 identity")
        jobs = Path(jobs_dir).resolve()
        product = jobs / str(contract_id)
        contract_file = jobs / f"{contract_id}.contract.yaml"
        request_file = jobs / f"{contract_id}.request.json"
        if product.exists():
            raise FileExistsError(product)
        with contract_file.open("xb") as handle:
            handle.write(extraction_contract.encode("utf-8"))
        request = {**request, "output_dir": str(product), "extraction_contract": str(contract_file),
                   "allow_uncompiled": False}
        with request_file.open("x", encoding="utf-8") as handle:
            json.dump(request, handle, indent=2)
        result = _submit(contract_id, product, Path(nodus_root) if nodus_root else NODUS_ROOT, port or LINK_PORT, wait_s)
        binding = bind_compiled_row(source,request,product)
        return replace(source, kind="row", status="adopted", stages=route(source.kind,"row"),
                       artefact=str(product), settings={**source.settings,"burn":result,"llvm_binding":binding})


def bind_compiled_row(source, request, product):
    """Check the emitted named boundary and expose the importer's LLVM buffer positions."""
    import json

    manifest = json.loads((product / "nodus-row-tool-product.json").read_text(encoding="utf-8"))
    abi = manifest.get("buffer_abi") or {}
    entry = request["row_entry"]
    if (not manifest.get("loadable") or abi.get("backend")!="llvm" or abi.get("row_entry")!=entry or
        abi.get("extent_dtype")!="i32"):
        raise ValueError(f"{source.name}: no loadable LLVM buffer ABI for {entry}")
    native = {buffer["ssa_value_id"]:buffer for buffer in abi["buffers"]}
    bindings = {}
    for role,order in (("input","arguments"),("output","outputs")):
        columns = [column for column in request["columns"] if column["role"] in (role,"inout")]
        actual = [native[index] for index in abi[order]]
        expected = [(c["name"], c["dtype"], c["shape"] if c["shape"] is not None
                     else [None] * c["rank"]) for c in columns]
        if ([(buffer["column"],buffer["dtype"],buffer["shape"]) for buffer in actual]!=expected or
            any(buffer["role"] not in (role,"inout") for buffer in actual)):
            raise ValueError(f"{source.name}: compiled LLVM {role} names, types or shapes differ from the chip request")
        bindings[role] = {buffer["column"]:buffer["position"] for buffer in actual}
    return {"symbol":abi["symbol"],"tool":abi["tool_id"],"extent_dtype":abi["extent_dtype"],**bindings}


def _check_request(source, request):
    from math import prod

    entry = source.origin.rpartition(":")[2]
    if request.get("row_entry") != entry or request.get("backend") != "llvm":
        raise ValueError(f"{source.name}: expected an LLVM request for {entry}")
    if not isinstance(request.get("source_text"),str) or not request["source_text"].strip():
        raise ValueError(f"{source.name}: the request needs the chip source from the server drive")
    if "source_path" in request or request.get("global_scope") or request.get("unstable_source_only"):
        raise ValueError(f"{source.name}: the request must define the board's row entry")

    inputs = [p for p in source.pins if p.direction == "in"]
    outputs = [p for p in source.pins if p.direction == "out"]
    state = [p for p in source.pins if p.direction == "state"]
    columns = request["columns"]
    input_columns = [c for c in columns if c["role"] in ("input","inout")]
    output_columns = [c for c in columns if c["role"] in ("output","inout")]
    settings = list(source.settings)
    if [c["name"] for c in input_columns] != [p.name for p in inputs+state]+settings:
        raise ValueError(f"{source.name}: compiler inputs do not match the board's input and state pins")
    output_names = [p.name for p in outputs] + [p.name if c["role"] == "inout" else f"{p.name}_next"
                                               for p,c in zip(state,output_columns[len(outputs):])]
    if len(output_columns) != len(outputs)+len(state) or [c["name"] for c in output_columns] != output_names:
        raise ValueError(f"{source.name}: compiler outputs do not match the board's output and state pins")
    for column,pin in (*zip(input_columns,inputs+state),*zip(output_columns,outputs+state)):
        shape = column.get("shape",[])
        if pin.signal == pcb.TENSOR_HANDLE and shape is None:
            # The FIFO carries one arena handle. Its tensor, not the handle,
            # supplies the span's element type, rank and runtime extents.
            rank = column.get("rank")
            if (type(rank) is not int or rank <= 0 or column["dtype"] not in pcb.STORAGE.values()):
                raise ValueError(f"{source.name}.{pin.name}: invalid tensor handle contract")
            ref = column.get("shape_from")
            if ref is not None or column["role"] == "output":
                if not any(c["name"] == ref and c.get("rank") == rank and
                           c.get("shape") is None and p.signal == pcb.TENSOR_HANDLE
                           for c,p in zip(input_columns, inputs+state)):
                    raise ValueError(f"{source.name}.{pin.name}: missing tensor extent source")
            continue
        if column["dtype"] != pcb.STORAGE[pin.signal.element] or shape is None or prod(shape) != pin.signal.stride:
            raise ValueError(f"{source.name}.{pin.name}: compiler shape or dtype differs from the board pin")
    for column in input_columns[len(inputs)+len(state):]:
        shape = column.get("shape",[])
        if column["dtype"] != "f64" or shape is None or prod(shape) not in (1,source.batch):
            raise ValueError(f"{source.name}.{column['name']}: compiler column differs from the board setting")


def _submit(contract_id, product, nodus_root, port, wait_s):
    import json
    import sys
    import time

    tools = str(nodus_root.resolve() / "tools")
    sys.path.insert(0,tools)
    try:
        from contract_service_peer import EnginePeer, ROLE_ENGINE, connect_loopback
    finally:
        sys.path.remove(tools)

    engine_id = 7

    class Producer:
        receipt = None

        def admitted(self, identifier):
            pass

        def route(self, result):
            if result[:2] != (contract_id,engine_id):
                return -1
            self.receipt = result
            return 1

    producer = Producer()
    engine = EnginePeer(connect_loopback(port,ROLE_ENGINE,engine_id),producer)
    deadline = time.monotonic()+wait_s
    try:
        if not engine.submit((contract_id,engine_id,1,0)):
            raise RuntimeError(f"LINK refused contract {contract_id}")
        while producer.receipt is None and engine.error is None and not engine.closed:
            engine.poll()
            if producer.receipt is not None or time.monotonic() >= deadline:
                break
            time.sleep(.05)
        if producer.receipt is None:
            raise RuntimeError(f"LINK contract {contract_id} returned no outcome: {engine.error or 'connection closed or timed out'}")
    finally:
        engine.close()
    result = json.loads((product / "compile-host.result.json").read_text(encoding="utf-8"))
    if (result.get("contract_id") != contract_id or result.get("status") != 1 or producer.receipt[-1] != 1 or
            not result.get("adoption",{}).get("plugin_loaded")):
        raise RuntimeError(f"Programmer contract {contract_id} did not load: {result}")
    return result


# ---------------------------------------------------------------------
#  RUNNING THE PROGRAMMER: Nodus's own machinery, nothing of ours in between
#
#  The controller chip is Nodus's Turing compile host (nodus/include/turing_compile_host_tool.h) attached to the
#  machine's contract pair: its `<prefix>.market` row drives it on the canvas lane. The job memory is the host's
#  job store (`<jobs>/<id>.request.json` in, product `<jobs>/<id>/` out). LINK is the canvas's contract port: a job
#  is a contract id an engine submits there. The canvas is made by nodus tools/add_contract_port.py and run by
#  nodus tools/run_canvas.py with the host attached.
# ---------------------------------------------------------------------
NODUS_ROOT = Path(__file__).resolve().parents[1] / "nodus"
TURING_ROOT = Path(__file__).resolve().parents[1] / "turing"
PREFIX, HOST_ID, ENGINE_ID = "chipprog", 1, 7
LOAN_TICKS = 36000          # market turns a compile may hold its loan: 10 minutes at 60 turns/s
TENSOR_TYPE = "src.common.tensors.abstraction.AbstractTensor"
#: the compile host's result codes (turing_compile_host_tool.h CompileStatus)
HOST_STATUS = {1: "adopted", 2: "compiled-not-adopted", 3: "existing-product", 4: "emitted-not-built",
               16: "request-missing", 17: "compile-failed", 18: "adopt-failed", 19: "cancelled"}


def make_canvas(directory, *, prefix=PREFIX, port=LINK_PORT, loan_ticks=LOAN_TICKS) -> Path:
    """The programmer's canvas, made by nodus tools/add_contract_port.py: its `<prefix> market` and
    `<prefix> worker` rows and LINK, the contract port on `port`. Its job memory is `<directory>/jobs`."""
    import subprocess
    directory = Path(directory)
    (directory / "jobs").mkdir(parents=True, exist_ok=True)
    canvas = directory / "programmer.nodus.txt"
    subprocess.run([sys.executable, str(NODUS_ROOT / "tools" / "add_contract_port.py"), "--out", str(canvas),
                    "--prefix", prefix, "--capacity", "4", "--port", str(port), "--loan", str(loan_ticks)],
                   cwd=NODUS_ROOT, check=True, stdout=subprocess.DEVNULL)
    return canvas


def run_argv(canvas, *, prefix=PREFIX, rate=60.0, python=None, ticks=None) -> list:
    """The command that powers the programmer on: nodus tools/run_canvas.py with the compile host attached to
    the machine's pair, adopting what it compiles. Its first stdout line names LINK's listen port."""
    import shutil
    jobs = Path(canvas).parent / "jobs"
    python = python or shutil.which("python3") or sys.executable
    argv = [python, str(NODUS_ROOT / "tools" / "run_canvas.py"), "--canvas", str(canvas), "--rate", str(rate),
            "--acquire", f"{prefix}:4:{LOAN_TICKS}", "--compile-host", f"{prefix}:{HOST_ID}:{jobs}",
            "--compile-adopt", "--compile-python", python, "--turing-root", str(TURING_ROOT)]
    return argv + (["--ticks", str(int(ticks))] if ticks else [])


def place_job(jobs_dir, contract_id: int, *, entry, inputs, outputs, batch=1, source_path="", source_text=""):
    """Write contract `contract_id`'s compile request into the job memory (what LINK's PUT delivers): the row
    compiler's request for `entry` (Turing AST ingest -> LLVM), each pin a float64 [batch] span, with its
    extraction contract beside it."""
    import json
    import yaml
    jobs = Path(jobs_dir)
    jobs.mkdir(parents=True, exist_ok=True)
    contract = yaml.safe_load((TURING_ROOT / "extraction_contracts" / "program_extraction.yaml").read_text())
    contract["program_abi"] = {"records": {}, "bindings": [], "values": [
        {"function": entry, "parameter": n, "storage": "span", "dtype": "float64", "rank": 1, "shape": [batch],
         "python_type": TENSOR_TYPE} for n in inputs]}
    contract_path = jobs / f"{contract_id}.contract.yaml"
    contract_path.write_text(yaml.safe_dump(contract))
    columns = [{"name": n, "role": "input", "dtype": "f64", "shape": [batch]} for n in inputs]
    columns += [{"name": n, "role": "output", "dtype": "f64", "shape": [batch]} for n in outputs]
    request = {"row_entry": entry, "columns": columns, "backend": "llvm", "output_dir": str(jobs / str(contract_id)),
               "turing_root": str(TURING_ROOT), "extraction_contract": str(contract_path), "allow_uncompiled": False}
    request.update({"source_text": source_text} if source_text else {"source_path": str(Path(source_path).resolve())})
    path = jobs / f"{contract_id}.request.json"
    path.write_text(json.dumps(request, indent=1))
    return path


def submit(contract_id: int, jobs_dir, *, port=LINK_PORT, wait_s=3600.0) -> dict:
    """Press PROGRAM from the network: submit contract `contract_id` on LINK as an engine (nodus
    tools/contract_service_peer.py EnginePeer) and wait for the compile host's result; returns its record
    (`<jobs>/<id>/compile-host.result.json`) with `status` named."""
    import json
    import time
    sys.path[:0] = [str(NODUS_ROOT / "tools"), str(NODUS_ROOT)]
    from contract_service_peer import ROLE_ENGINE, EnginePeer, connect_loopback
    got = {}

    class _Producer:
        def admitted(self, identifier):
            got["admitted"] = identifier

        def route(self, result):
            got["result"] = result
            return 1

    engine = EnginePeer(connect_loopback(port, ROLE_ENGINE, ENGINE_ID), _Producer())
    try:
        if not engine.submit((int(contract_id), ENGINE_ID, 1, 0)):
            raise RuntimeError(f"LINK refused contract {contract_id}")
        t0 = time.monotonic()
        while "result" not in got and engine.error is None and time.monotonic() - t0 < wait_s:
            engine.poll()
            time.sleep(0.05)
    finally:
        engine.close()
    if engine.error is not None:
        raise RuntimeError(f"LINK: {engine.error}")
    if "result" not in got:
        raise TimeoutError(f"contract {contract_id}: no result in {wait_s:.0f} s")
    record_path = Path(jobs_dir) / str(contract_id) / "compile-host.result.json"
    record = json.loads(record_path.read_text()) if record_path.exists() else {"status": got["result"][7]}
    record["status"] = HOST_STATUS.get(int(record["status"]), str(record["status"]))
    return record


# ---------------------------------------------------------------------
#  THE TRIAL: can a python chip be compiled now?
# ---------------------------------------------------------------------
def _reached(fn):
    """Every callable `fn`'s source calls, resolved where it is defined (its module's globals; attribute
    chains on modules and classes), and everything those reach in turn while they are Python defined beside
    it. (qualified name, callable) in the order met."""
    import ast
    import inspect
    import textwrap
    out, seen, todo = [], set(), [fn]
    home = inspect.getsourcefile(fn)
    home_dir = home.rsplit("/", 1)[0] if home else ""
    while todo:
        f = todo.pop(0)
        if id(f) in seen:
            continue
        seen.add(id(f))
        out.append((f"{getattr(f, '__module__', '?')}.{getattr(f, '__qualname__', repr(f))}", f))
        if not inspect.isfunction(f):
            continue
        src = inspect.getsourcefile(f) or ""
        if not src.startswith(home_dir):
            continue                                       # pursued only through the chip's own source tree
        try:
            tree = ast.parse(textwrap.dedent(inspect.getsource(f)))
        except (OSError, TypeError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            chain, cur = [], node.func
            while isinstance(cur, ast.Attribute):
                chain.insert(0, cur.attr)
                cur = cur.value
            if not isinstance(cur, ast.Name):
                continue
            obj = f.__globals__.get(cur.id, __builtins__.get(cur.id) if isinstance(__builtins__, dict)
                                    else getattr(__builtins__, cur.id, None))
            for a in chain:
                obj = getattr(obj, a, None)
            if obj is not None and callable(obj):
                todo.append(obj)
    return out


def trial(source: str, turing_root=None) -> dict:
    """The programmer's first stage for a python chip ("module:function"): the Turing compiler's extraction
    contract asked about the chip's function and every call it reaches. Its source tree (the chip's module and
    the modules beside it that it reaches) is declared, as the programmer's source bed declares the chip.

    verdict  compiles   every reached call is ingested from source or is native: the compile can run now
             host-calls  nothing refused, but some calls stay Python host calls (the output ports, the shell)
             refused     something reached is refused: the decisions say what and why
    Nothing is built here: the compile itself is the next stage (route(), the compile side)."""
    import importlib
    import inspect
    from pathlib import Path
    mod_name, _, fn_name = source.partition(":")
    mod = importlib.import_module(mod_name)
    fn = getattr(mod, fn_name)
    try:
        from src.compiler.extraction_contract import ExtractionAction, ExtractionContract
    except ImportError as e:
        return {"source": source, "verdict": "no-compiler", "why": str(e), "decisions": []}
    if turing_root is None:
        import src
        turing_root = Path(src.__file__).resolve().parents[1]
    reached = _reached(fn)
    home = Path(inspect.getsourcefile(fn)).parent
    declared = {}
    for _q, f in reached:
        m = inspect.getmodule(f)
        path = getattr(m, "__file__", "") or ""
        if path and Path(path).resolve().parent == home.resolve():
            declared[m.__name__] = path
    contract = ExtractionContract(Path(turing_root) / "extraction_contracts" / "program_extraction.yaml")
    contract = contract.with_sources(sorted(declared.items()))
    decisions = []
    for q, f in reached:
        d = contract.decide(f)
        decisions.append({"call": q, "action": d.action.value, "rule": d.rule_id,
                          **({"reason": d.parameters["reason"]} if "reason" in d.parameters else {})})
    acts = {d["action"] for d in decisions}
    verdict = ("refused" if ExtractionAction.REJECT.value in acts else
               "host-calls" if ExtractionAction.PYTHON_HOST_CALL.value in acts else "compiles")
    return {"source": source, "verdict": verdict, "declared": sorted(declared), "decisions": decisions}


# ---------------------------------------------------------------------
#  THE MACHINE
# ---------------------------------------------------------------------
#: the demo chips in its sockets: what each is, as a contract
_ENVELOPE = pcb.Signal("f64", 4, 1, 48000., "control")
DEMO_PYTHON = ChipContract("envelope", "python",
                           tuple(pcb.Pin(name, "in", _ENVELOPE)
                                 for name in ("gate", "level", "attack_s", "release_s", "dt"))
                           + (pcb.Pin("level_next", "out", _ENVELOPE),),
                           origin="chips/envelope_chip.py:envelope_row")


def _demo_board():
    """A small two-chip board (an oscillator and its level) as the nested source."""
    v = pcb.Signal("f64", 1, 64, 48000.0, "voltage")
    osc = pcb.Chip("osc", "nodus", (pcb.Pin("freq", "in", pcb.Signal("f64", 1, 64, 48000.0, "control")),
                                    pcb.Pin("out", "out", v)), source="tone_kernel.row_request")
    vca = pcb.Chip("vca", "sympy", (pcb.Pin("in", "in", v), pcb.Pin("gain", "in", pcb.Signal("f64", 1, 64, 48000.0,
                                                                                         "control")),
                                    pcb.Pin("out", "out", v)), source="vca_law")
    board = pcb.Board("voice", [osc, vca], [pcb.Trace("osc.out", ("vca.in",))])
    return pcb.Machine("voice", [board], [pcb.Connector("FREQ", "osc.freq"), pcb.Connector("GAIN", "vca.gain"),
                                          pcb.Connector("OUT", "vca.out")])


def export_notebook(destination, turing_root):
    """Use the source socket chip's pins for the notebook's compiler request."""
    import json
    import yaml

    folder = destination / "workbench"
    folder.mkdir(exist_ok=True)
    source, name = DEMO_PYTHON.origin.rsplit(":", 1)
    authored = (Path(__file__).resolve().parent / source).read_text(encoding="utf-8")
    columns = [{"name":pin.name, "role":{"in":"input", "out":"output"}[pin.direction],
                "dtype":pcb.STORAGE[pin.signal.element], "shape":[pin.signal.stride]}
               for pin in DEMO_PYTHON.pins]
    request = {"row_entry":name, "columns":columns, "backend":"llvm", "allow_uncompiled":False}
    _check_request(DEMO_PYTHON, {**request, "source_text":authored})
    contract = yaml.safe_load((turing_root / "extraction_contracts" / "program_extraction.yaml").read_text(encoding="utf-8"))
    contract["program_abi"] = {"records":{}, "bindings":[], "values":[
        {"function":name, "parameter":column["name"], "storage":"span", "dtype":"float64",
         "rank":1, "shape":column["shape"], "python_type":"src.common.tensors.abstraction.AbstractTensor"}
        for column in columns if column["role"] == "input"]}
    (folder / "source.py").write_text(authored, encoding="utf-8")
    (folder / "request.json").write_text(json.dumps(request, indent=2)+"\n", encoding="utf-8")
    (folder / "extraction-contract.yaml").write_text(yaml.safe_dump(contract), encoding="utf-8")
    return {key:f"workbench/{name}" for key,name in (("source","source.py"),
            ("request","request.json"),("contract","extraction-contract.yaml"))}


def export_board_notebooks(nodes, destination, turing_root):
    """Keep the placed board's existing row factory and compiler ABI with each document."""
    import json
    from functools import partial
    from hot_light_rows import row_request as hot_light_request, write_dimmer_table
    from sync_rows import row_request as sync_request
    import room_edit_rows
    import pond_rows
    import soil_profile_rows
    import structural_rows
    import weather_rows

    factories = {
        **{f"structure-{stage}": (structural_rows.LABELS[stage], structural_rows.origin(stage),
                                  partial(structural_rows.row_request, stage)) for stage in structural_rows.STAGES},
        **{f"weather-{stage}":(f"Roof {stage} card",weather_rows.origin(stage),partial(weather_rows.row_request,stage))
           for stage in weather_rows.STAGES},
        **{f"pond-{stage}":(f"Pond {stage} card",pond_rows.origin(stage),partial(pond_rows.row_request,stage))
           for stage in pond_rows.STAGES},
        room_edit_rows.NAME: ("Room edit card",room_edit_rows.ORIGIN,room_edit_rows.row_request),
        soil_profile_rows.NAME: ("Soil profile card",soil_profile_rows.ORIGIN,soil_profile_rows.row_request),
        "dimmer": ("Dimmer pack", "hot_light_rows.row_request('dimmer_row', batch={batch})",
                   partial(hot_light_request,"dimmer_row")),
        "sync": ("Flash sync distributor", "sync_rows.row_request(batch={batch})", sync_request),
    }
    notebooks = []
    for node in nodes:
        if not (record := node.get("pcb_machine")):
            continue
        for board in record["boards"]:
            for chip in board["chips"]:
                if chip["name"] not in factories:
                    continue
                label, declaration, factory = factories[chip["name"]]
                batch = chip["batch"]
                if chip["source"] != declaration.format(batch=batch):
                    continue
                folder = destination / "workbench" / "chips" / node["identity"] / board["name"] / chip["name"]
                path = factory(folder,batch=batch,turing_root=turing_root)
                request = json.loads(path.read_text(encoding="utf-8"))
                source, contract = folder / "source.py", Path(request.pop("extraction_contract"))
                source.write_text(request.pop("source_text"),encoding="utf-8")
                for key in ("output_dir","turing_root"):
                    request.pop(key,None)
                path.write_text(json.dumps(request,indent=2)+"\n",encoding="utf-8")
                book = {"label":label,"board":node["identity"],
                        **{k:p.relative_to(destination).as_posix() for k,p in
                           (("source",source),("request",path),("contract",contract))}}
                if chip["name"]==soil_profile_rows.NAME:
                    book["label"] += f" {node['soil_profile_slot']+1}"
                if chip["name"] in ("dimmer",room_edit_rows.NAME,soil_profile_rows.NAME) or chip["name"].startswith(("pond-","weather-","structure-")):
                    machine = pcb.machine_from_record(record)
                    table=(write_dimmer_table(machine,folder,None) if chip["name"]=="dimmer"
                           else room_edit_rows.socket_table(machine,folder) if chip["name"]==room_edit_rows.NAME
                           else soil_profile_rows.socket_table(machine,folder) if chip["name"]==soil_profile_rows.NAME
                           else weather_rows.socket_table(chip["name"].removeprefix("weather-"),machine,folder)
                           if chip["name"].startswith("weather-")
                           else structural_rows.socket_table(chip["name"].removeprefix("structure-"),machine,folder)
                           if chip["name"].startswith("structure-")
                           else pond_rows.socket_table(chip["name"].removeprefix("pond-"),machine,folder))
                    book["socket_table"] = table.relative_to(destination.resolve()).as_posix()
                    book["socket_class"] = (folder/f"{machine.name}.table-class.txt").relative_to(destination).as_posix()
                notebooks.append(book)
    return notebooks


def programmer_machine() -> pcb.Machine:
    """The chip programmer's controller, job memory, and LINK board."""
    import fab_chips as fc

    pins = [("job", "in", fc.JOB_HANDLE), ("go", "in", fc.BIT),
            ("state", "out", fc.CTRL), ("result", "out", fc.INT)]
    pins += [(f"site_{k}", "in", fc.BIT) for k in range(1, 5)]
    controller = pcb.Chip("controller", "nodus", fc._pins(pins),
                          source="nodus TuringCompileHost (include/turing_compile_host_tool.h) on chipprog.market",
                          settings={"part":"40-pin DIP module", "prefix":PREFIX, "host_id":HOST_ID,
                                    "loan_ticks":LOAN_TICKS, "link_port":LINK_PORT, "adopt":True}, bus=("jobmem",))
    board = pcb.Board("controller", [controller, fc.nvram(("controller.state",))],
                      [pcb.Trace("jobmem.handle", ("controller.job",))])
    connectors = [replace(fc.NET_JACK, name="link"),
                  pcb.Connector("PROGRAM", "controller.go", "chip-programmer.button_program", "panel-control"),
                  pcb.Connector("STATE", "controller.state", kind="lamp"),
                  pcb.Connector("LCD", "controller.result", kind="lcd")]
    connectors += [pcb.Connector(f"SITE {k}", f"controller.site_{k}", kind="zif-lever") for k in range(1, 5)]
    return pcb.Machine("chip-programmer", [board, fc.network_board()], connectors, klass="background",
                       ribbons=[fc.network_ribbon()])


def export_programmer(nodes, destination, nodus_root, *, existing_canvas=None):
    """Package LINK using the contract port defined by the placed controller."""
    import subprocess
    import shutil
    import sys

    [placed] = [node for node in nodes if node.get("pcb_machine", {}).get("name") == "chip-programmer"]
    controller = pcb.machine_from_record(placed["pcb_machine"]).chips()["controller"]
    settings = controller.settings
    capacity = sum(pin.name.startswith("site_") for pin in controller.pins)
    canvas = destination / "programmer.nodus.txt"
    if existing_canvas is not None:
        ports = [line.split() for line in existing_canvas.read_text(encoding="utf-8").splitlines()
                 if line.startswith("CONTRACT_PORT ")]
        expected = [settings["prefix"],str(capacity),str(settings["link_port"]),str(settings["loan_ticks"])]
        if len(ports)!=1 or len(ports[0])!=9 or [*ports[0][1:3],*ports[0][-2:]]!=expected:
            raise ValueError("The retained programmer canvas disagrees with the installed LINK board")
        shutil.copyfile(existing_canvas,canvas)
    else:
        subprocess.run([sys.executable, "-B", str(nodus_root / "tools" / "add_contract_port.py"),
                        "--out", str(canvas.resolve()), "--prefix", settings["prefix"], "--capacity", str(capacity),
                        "--port", str(settings["link_port"]), "--loan", str(settings["loan_ticks"])],
                       cwd=destination, check=True)
    return {"board":placed["identity"], "canvas":canvas.name, "capacity":capacity, "prefix":settings["prefix"],
            "host_id":settings["host_id"], "loan_ticks":settings["loan_ticks"], "port":settings["link_port"],
            "adopt":settings["adopt"]}


def _label(identity, text, x, y, face, h=0.0026, ink="pad-white"):
    return print_labels.decal(identity, text, (x, y, face + 0.0001), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), h, ink=ink)


def _character_lcd(identity, x, y, face, lines):
    """A 20 x 4 character LCD module behind its window: the black bezel, the yellow-green glass, its text."""
    parts = [cbin._box(f"{identity}.bezel", (x, y, face + 0.0012), (0.047, 0.017, 0.0012), np.eye(3),
                       "black_matte_paint", role="panel-screen"),
             cbin._box(f"{identity}.glass", (x, y, face + 0.0025), (0.0385, 0.0115, 0.0002), np.eye(3),
                       "lcd-reflector", role="panel-screen", character_display={"columns": 20, "rows": 4})]
    for j, text in enumerate(lines):
        parts.append(print_labels.decal(f"{identity}.line_{j}", text.ljust(20)[:20],
                                        (x - 0.0365, y + 0.0078 - j * 0.0052, face + 0.0028), (1.0, 0.0, 0.0),
                                        (0.0, 0.0, 1.0), 0.0032, ink="pad-black", align="left"))
    return parts


def chip_programmer(*, rack=True, target="canvas", sites=4, live=False):
    """The programmer as built: SOURCE bed (a ZIF holding the nested board's DIP module, a breadboard with the
    python prototype chip), `sites` TARGET ZIFs (the gang job's results, the last site a blank waiting), the
    LCD, PROGRAM / VERIFY / BLANK CHECK, the TARGET and GANG knobs; LINK and SERIAL on its back."""
    ident = "chip-programmer"
    m, (cx, cy), face = srp.rack_chassis(ident, "Chip programmer", "any source chip in, nodus rows, tables and "
                                         "canvases out", units=3, depth=0.16, rated_w=40.0, rack=rack)
    down, out = (0.0, -1.0, 0.0), (0.0, 0.0, 1.0)
    prog = Programmer(sites)
    board_src = from_board(_demo_board(), "a voice board (pcb.Machine)")
    results = [] if live else prog.job(board_src, target, sites - 1)
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["chip_programmer"] = {"sources": sorted(SOURCES), "targets": dict(TARGETS), "sites": sites,
                                       "target": target, "link": "nodus contract socket / nodus link over RJ45"}

    # --- SOURCE ---------------------------------------------------------
    sx = cx - 0.185
    zp, seat = ic_parts.zif(f"{ident}.source_zif", (sx, cy - 0.006, face), down, out, pins=48)
    m.parts += zp
    m.parts += ic_parts.dip_module(f"{ident}.source_module", ic_parts.seat_at(seat, 24), down, out, pins=24,
                                   marking="VOICE", contract=board_src.record())
    m.parts.append(_label(f"{ident}.source_label", "SOURCE", cx - 0.155, cy + 0.052, face, 0.0034))
    bp, straddle = ic_parts.breadboard(f"{ident}.breadboard", (cx - 0.130, cy - 0.006, face), down, out, columns=30)
    m.parts += bp
    m.parts += ic_parts.dip(f"{ident}.python_chip", straddle(6, 16), down, out, pins=16, marking="PY\nENV",
                            contract=DEMO_PYTHON.record())
    m.parts.append(_label(f"{ident}.bed_note", "ANY 0.3 DIP", cx - 0.130, cy - 0.054, face, 0.0022))
    m.parts.append(cbin._box(f"{ident}.divider", (cx - 0.090, cy, face + 0.0001), (0.0006, 0.055, 0.0001),
                             np.eye(3), "white-enamel", role="panel-screen"))

    # --- TARGETS --------------------------------------------------------
    m.parts.append(_label(f"{ident}.target_label", "TARGETS", cx - 0.005, cy + 0.052, face, 0.0034))
    for k in range(sites):
        tx = cx - 0.065 + k * 0.040
        zp, seat = ic_parts.zif(f"{ident}.site_{k + 1}", (tx, cy - 0.012, face), down, out,pins=48,locked=not live)
        zp[0].attributes["socket"]["site"] = k + 1
        m.parts += zp
        if live:
            pins = ic_parts.ROW_DIP_PINS
            package = ic_parts.dip(f"{ident}.site_{k + 1}.chip", ic_parts.seat_at(seat,pins), down, out,
                                   pins=pins, marking="ROW")
            package[0].attributes["programmer_target"] = {"site":k+1,"socket":zp[0].identity}
            m.parts += package
            state = "idle"
        elif k < len(results):
            kind, pins, rows = PACKAGES[results[k].kind]
            m.parts += ic_parts.dip(f"{ident}.site_{k + 1}.chip", ic_parts.seat_at(seat, pins), down, out,
                                    pins=pins, rows=rows, kind=kind, marking=f"{results[k].kind.upper()}\nVOICE",
                                    contract=results[k].record())
            state = ("busy", "pass", "fail")[1]
        else:
            kind, pins, rows = PACKAGES[target]
            m.parts += ic_parts.dip(f"{ident}.site_{k + 1}.chip", ic_parts.seat_at(seat, pins), down, out,
                                    pins=pins, rows=rows, kind=kind, blank=True, contract=blank(target).record())
            state = "busy"
        for j, (name, colour) in enumerate((("busy", "amber"), ("pass", "green"), ("fail", "red"))):
            led = led_parts.led(ident, f"site_{k + 1}_{name}", tx - 0.008 + j * 0.008, cy + 0.036, face, colour,
                                {"column": f"site_{k + 1}_{name}", "threshold": 0.5})
            if live and name == "pass":
                led.attributes["programmer_result_mesh"] = package[0].identity
            elif name != state:
                led.material = led_parts.DARK[led.material]
            m.parts.append(led)
        m.parts.append(_label(f"{ident}.site_{k + 1}_label", str(k + 1), tx, cy + 0.044, face, 0.0028))

    # --- CONTROL --------------------------------------------------------
    lx = cx + 0.150
    done = len(results)
    lines = ["SOURCE      NOTEBOOK", "TARGET      ROW DIP", "GREEN   PICK UP CHIP", "LINK         47711"] if live else [
        "SRC  BOARD  VOICE", f"TGT  {target.upper():6s} x{sites - 1}",
        f"PASS {done}/{sites - 1}  BLANK {sites - done}", "LINK UP  10.0.0.40"]
    m.parts += _character_lcd(f"{ident}.lcd", lx, cy + 0.030, face, lines)
    for k, name in enumerate(("program", "verify", "blank check")):
        bx = lx - 0.032 + k * 0.032
        m.parts.append(lab.push_button(ident, name.replace(" ", "_"), bx, cy - 0.006, face,
                                       {"control_role": "button", "setting": name.replace(" ", "_"),
                                        "control_label": name.upper()}))
        m.parts.append(_label(f"{ident}.{name.replace(' ', '_')}_label", name.upper(), bx, cy - 0.019, face, 0.0022))
    for k, (name, positions, at) in enumerate((("target", tuple(TARGETS), tuple(TARGETS).index(target)),
                                               ("gang", (1, 2, 3, 4), sites - 2))):
        kx = lx - 0.020 + k * 0.040
        parts, lines = lab.knob(ident, name, kx, cy - 0.040, face,
                                {"control_role": "knob", "setting": name, "control_positions": list(positions),
                                 "control_label": name.upper()}, angle_deg=-60.0 + 120.0 * at / (len(positions) - 1))
        m.parts += parts
        m.lines += lines
        m.parts.append(_label(f"{ident}.{name}_label", name.upper(), kx, cy - 0.057, face, 0.0022))
        for j, p in enumerate(positions):          # the knob's position legends round its top
            a = np.radians(90.0 + 60.0 - 120.0 * j / (len(positions) - 1))
            m.parts.append(_label(f"{ident}.{name}_pos_{j}", str(p).upper()[:6], kx + 0.017 * np.cos(a),
                                  cy - 0.040 + 0.014 * np.sin(a), face, 0.0016))

    # --- BACK -----------------------------------------------------------
    (x0, x1, y0, y1), back = connector_grid.back_region(m)
    yb = 0.5 * (y0 + y1)
    import server_parts
    import fabricator
    link = server_parts.fit_rj45(m, "link", "LINK", at=(x1 - 0.012, yb))
    link.attributes.update({"link": {"carries": "nodus contract socket / nodus link", "jobs": True},
                            "job_files": ["contract", "source"]})
    fabricator.own_boards(m, "programmer", circuit=programmer_machine())
    m.parts += cbin.dsub(f"{ident}.serial", (x1 - 0.050, yb, back), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), shell="E",
                         gender="female", mount="panel")
    for name, x in (("LINK", x1 - 0.012), ("SERIAL", x1 - 0.050)):
        m.parts.append(print_labels.decal(f"{ident}.{name.lower()}_label", name, (x, yb - 0.014, back - 0.0001),
                                          (-1.0, 0.0, 0.0), (0.0, 0.0, -1.0), 0.0026, ink="pad-white"))
    return m


CHIP_PROGRAMMER_PARTS = {
    "chip-programmer": lambda: chip_programmer(),
    "chip-programmer/bench": lambda: chip_programmer(rack=False),
}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

for _kind, (_package, _pins, _width) in PACKAGES.items():
    # a chip is the kind the TARGET knob selects, burned into its package on the programmer
    manufacture.declare(f"chip/{_kind}", make="Studio", model=f"nodus-{_kind}-{_package}-{_pins}pin", version="1",
                        lot="blank-wafer-1", batch="0", made_by=manufacture.FABRICATOR["programmer"])
