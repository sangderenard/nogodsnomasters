# Chip programmer: how to burn a chip

The chip programmer compiles a chip's source into a Nodus row: a real LLVM shared library with its Nodus buffer
ABI. It then loads the row and checks it against its source. It uses the same compiler every Nodus row tool goes
through, and nothing is mocked.

## What does the work

| Piece | File | Role |
|---|---|---|
| Controller chip | `engine_toy/chips/programmer_chip.py` | The program on the programmer's controller: a Nodus python row (`NODUSPYROW 2`, ports `job` bytes, `go` float64 in; `state` float64, `result` bytes out). On START it calls out to a child Python process that runs the compile, polls it each tick, then verifies. |
| Compiler | `nodus/tools/turing_row_tool_compiler.py` | Turing's AST ingest of the Python source, repository SSA, then LLVM. Writes the product (`nodus-row-tool-product.json`, `backend/<entry>.dll` (an ELF `.so` on Linux, despite the name), `<entry>.nodus_buffer_abi.txt`). |
| Machine logic | `engine_toy/chip_programmer.py` | `Programmer.burn(contract, ...)` builds the job from the chip's pins and runs the controller, returning the contract marked `verified` with its product directory as the artefact. |

## Rules for a chip source

- One function, the row entry. Its parameters are the input pins, in order; each is a float64 `[batch]` tensor.
- Use tensor operations only: `+ - * /`, `.abs() .clamp(min=, max=) .exp() .sin() .cos() .sqrt() .floor() .tanh()`.
  Turing compiles what it can reach from source.
- Return the outputs, a tensor or a tuple of tensors, in the order of the output pins.
- State is an input pin plus an output pin (`level` in, `level_next` out); the table carries it back.

Example: `engine_toy/chips/envelope_chip.py`.

## Burn one from Python (the automatic path)

```python
import chip_programmer as cp, pcb
sig = pcb.Signal("f64", 4, 64, 48000.0, "control")
chip = cp.ChipContract("envelope", "python", tuple(pcb.Pin(n, d, sig) for n, d in [
    ("gate", "in"), ("level", "state"), ("attack_s", "in"), ("release_s", "in"), ("dt", "in"),
    ("level_next", "out")]), batch=4)
burned = cp.Programmer().burn(chip, source_path="engine_toy/chips/envelope_chip.py",
                              entry="envelope_row", products="programmed")
burned.status      # "verified"
burned.artefact    # programmed/envelope-<hash>/product
```

Run with `PYTHONPATH=engine_toy:<Turing>`. The controller looks for Turing and Nodus beside the workspace
(`<parent>/Turing`, `<parent>/nodus`). Override with `TURING_ROOT` / `NODUS_ROOT`, or put `turing_root` /
`nodus_root` in the job.

## Burn one from a shell

Write a job file:

```json
{"name": "envelope", "kind": "python",
 "source_path": "/abs/path/engine_toy/chips/envelope_chip.py", "entry": "envelope_row",
 "inputs": ["gate", "level", "attack_s", "release_s", "dt"], "outputs": ["level_next"],
 "batch": 4, "target": "row", "products": "/abs/path/programmed"}
```

```
python engine_toy/chips/programmer_chip.py job.json
```

It prints the state (3 = verified) and the product directory, library, entry and verify error. It exits with 0
only when verified.

States: `0` idle, `1` compiling, `2` programmed (built and loadable, check not passed or not run), `3` verified,
`-1` failed (the result carries the compiler log tail).

## Deploy the controller into Nodus

```python
from nodus_graph.native import Graph
import programmer_chip
programmer_chip.descriptor("programmer_controller.noduspyrow")   # then set its header to NODUSPYROW 2 (bytes ports)
g = Graph("<nodus build>/libnodus_headless.so")
g.deploy_python_row("programmer_controller.noduspyrow", target="cpython", nodus_root="<nodus>",
                    module_library_root="<module library>")
```

This loads as `machine.chip-programmer.controller`. Done and checked here (2026-12-13):
- the deploy, once Nodus's `src/python_row_workflow.cpp` names the CPython wrapper with the platform library
  prefix (`lib<module>_cpython.so` on Linux), fixed in this push;
- the row ticks in a graph, taking the job and START and returning state and result tensors.

Still open: the in-graph burn stopped with `FileNotFoundError`. The retained copy Nodus runs lives in the module
library, so its default roots point nowhere. Pass `turing_root` / `nodus_root` in the job, which `_roots` now
reads; the in-graph run hasn't been repeated since that change.

## Other targets

- **Table or canvas:** assemble programmed rows with `nodus/tools/compile_row_table.py` (`route()` names the
  stages).
- **SymPy laws:** go through the machine bench path (Turing `tools/build_machine_bench.py`). They aren't burned by
  `burn()` yet.
