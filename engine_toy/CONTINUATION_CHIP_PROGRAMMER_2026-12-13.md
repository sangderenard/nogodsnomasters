# Continuation: the chip programmer, and how to do this work correctly (2026-12-13)

This report is mostly about **how** to work on machines, boards and chips in this system, and what not to do.
The chip programmer is the worked example. Read the rules first; they come from the owner, and breaking them
has cost whole sessions.

---

## 1. The rules

**Nodus is the runtime.** A machine is a nodus piece. When a machine runs, nodus runs it: its rows, tables,
canvases, contract pairs and hosts. Python is a compile source, a prototype in a socket, or a reference, never
the thing that runs.

**The board design is what runs.** A machine's boards (`pcb.Machine`: chips, pins, traces, connectors) say what
runs and how it is wired. A chip's code takes exactly its pins. If the design and the code disagree, fix the
design or the chip, never the glue between them.

**The design makes its own chips.** Every chip a board needs is produced from the design through the real
pipeline: compiled by the compiler, adopted and loaded by nodus. Nothing is deployed or wired by hand.

**Configure, don't write.** Where nodus or Turing already has a tool, a host or a configuration for something,
use it the normal way. Pass its flags, place its request files, declare its ports. Do not write a Python class,
script, wrapper or descriptor that does the same job beside it. Before writing anything, search nodus
(`include/`, `tools/`, `nodus_graph/`) and Turing (`tools/`, `src/compiler/`). Nodus runs Python in several
ways and has hosts for most jobs.

**No hidden workarounds.** No symlinks, renamed files, environment-variable tricks or copied binaries to make
something load. If a tool has a bug, fix the tool's source (example: nodus commit 2a6bb51, the CPython row
wrapper name on Linux).

**The compiler is a library with no command line of yours.** Never judge how long a compile takes, and never
"speed it up" by avoiding it. Python chips compile through Turing's AST ingest route.

**No lambdify, and no stepping laws in Python.**

**Don't spend hours testing working systems.** Run what proves the change, once.

**If you can't find the normal way, stop and ask.** Don't invent a stand-in and call it done.

---

## 2. The chip programmer, done correctly (verified)

nodus already contains the whole programmer. The machine's parts map onto it like this:

| Machine part (board design) | What it is in nodus |
|---|---|
| Controller chip | `TuringCompileHost` (`nodus/include/turing_compile_host_tool.h`), attached to the machine's contract pair, driven by its `chipprog.market` row on the canvas lane |
| Job memory (`jobmem`) | the compile host's `jobs_dir`: a job is `<jobs>/<id>.request.json`, its product `<jobs>/<id>/` |
| LINK (RJ45) | the canvas's contract port, 127.0.0.1:47711, where engines submit contracts |
| PROGRAM | an engine submitting a contract id on LINK |
| Result (LCD) | the host's record `<jobs>/<id>/compile-host.result.json` (status 1 = Adopted) |

In the board design (`chip_programmer.programmer_machine()`), the controller chip is kind `nodus`, with source
"nodus TuringCompileHost (include/turing_compile_host_tool.h) on chipprog.market".

### Running it: nodus's own tools, nothing in between

```
# 1. the programmer's canvas: its chipprog market and worker rows and LINK (the contract port)
python nodus/tools/add_contract_port.py --out <dir>/programmer.nodus.txt \
    --prefix chipprog --capacity 4 --port 47711 --loan 36000

# 2. power it on: the canvas with the compile host attached, adopting what it compiles
NODUS_HEADLESS_LIB=<nodus build>/libnodus_headless.so \
python nodus/tools/run_canvas.py --canvas <dir>/programmer.nodus.txt --rate 60 \
    --acquire chipprog:4:36000 --compile-host chipprog:1:<dir>/jobs --compile-adopt \
    --compile-python $(which python3) --turing-root <Turing checkout>

# 3. a job: the row compiler's request in the job memory, as <dir>/jobs/<id>.request.json
#    (row_entry, columns, backend llvm, turing_root, extraction_contract, source_path or source_text)

# 4. PROGRAM: an engine submits contract <id> on LINK
#    (nodus/tools/contract_service_peer.py EnginePeer over connect_loopback(47711, ROLE_ENGINE, id))
```

`--loan` / LOAN_TICKS must cover the longest compile at the market rate: 36000 turns is 10 minutes at 60/s.

### What it did (contract 100, the envelope chip `chips/envelope_chip.py:envelope_row`)

The compile host took contract 100 from LINK, ran nodus's compiler driver (Turing AST ingest → LLVM), and
adopted the product on the canvas lane. Its record:

```
{"status":1, "contract_id":100, "tool_id":"imported.envelope_row.llvm_ver_20261213_123922_f7c7",
 "wall_seconds":10.8, "adoption":{"receipt_validated":1, "wrapper_imported":1, "wrapper_staged":1,
 "plugin_loaded":1}}
```

The product directory holds `backend/envelope_row.dll` (an ELF on Linux), `envelope_row.nodus_buffer_abi.txt`
and `nodus-row-tool-product.receipt`. The canvas's module library gained
`bin/libimported_envelope_row_llvm.so`.

### Code that supports this in engine_toy (`chip_programmer.py`)

These only launch nodus's tools, write the request file, and submit:

- `make_canvas(dir)`: runs `tools/add_contract_port.py`.
- `run_argv(canvas)`: the `tools/run_canvas.py` command above.
- `place_job(jobs, id, ...)`: writes `<id>.request.json` and its extraction contract.
- `submit(id, jobs)`: an `EnginePeer` on LINK; returns the host's record.
- `Programmer.burn(...)`: `place_job` then `submit`.

Not yet run: `burn()` and `submit()` as committed. The verified run used the same steps from a scratch
script. Check whether these helpers should exist at all, or be replaced by the system's normal configuration
(section 4).

---

## 3. What went wrong this session (don't repeat it)

| Mistake | Why it was wrong | Status |
|---|---|---|
| A hand-written controller as a Python row (`chips/programmer_chip.py`) that ran the compiler with `subprocess.Popen` and checked the product with ctypes | nodus already has the compile host; this duplicated it outside the system | removed |
| A hand-written `NODUSPYROW` descriptor for that row | descriptors come from the design (`pcb.write_python_rows`) or not at all | removed |
| Hand-built `GraphDefinition` scripts to "run the machine in nodus" | that's a graph of mine, not the machine's | scratch only, never committed |
| A symlink to make a CPython row wrapper load | a hidden workaround; the bug was in nodus | symlink removed; nodus fixed in 2a6bb51 |
| Board pins (`job` handle, `go`, `state`, `result`, `site_1..4`) not matching the chip's function (`job` bytes, `go`) | the design and the chip disagreed; `pcb.check_python_chips` would refuse it | fixed: the controller chip is now the compile host |
| A `ProgrammerLink` Python class on the server, plus a hand-made REST endpoint list, to submit jobs | bespoke code; not the normal configuration | reverted, never committed |
| Asking the owner to choose between options I'd invented, instead of finding what exists | wasted time | — |

---

## 4. Open, and how to approach each

1. **The server machine and its REST chip (the owner's instruction).** Make a server machine configured to use
   the programmer's port 47711. Its REST chip carries the commands the programmer needs:
   - obtain a compiled chip;
   - compile a board with chips in it.

   It must be configured **the normal way the owner's system configures a server**. I couldn't find that way:
   - nodus's headers and tools have no REST or HTTP server row;
   - the only REST routing is `engine_toy/rest_chip.Router`, marked as a prototype;
   - the server machine (`server_parts.server()`) and `server_os.Server` are engine_toy objects.

   Ask the owner which file or tool configures a server, then configure it there. Candidates already in nodus:
   an engine on the prefix via `run_canvas.py --cron PREFIX:ENGINE_ID:JOBS_DIR` with a `cron.table`, or an
   `EnginePeer` connected to the contract port. Do not write a class for it.

2. **A board's chips into its machine's table.** The machine path (`Turing/src/compiler/machine_product.py` →
   `Turing/tools/build_machine_bench.py`) takes law and row stages, with hosts `tool` and `law`. It never reads a
   `pcb.Machine`, and has no host for a python chip. For "the design makes the chips the boards need", the
   origin has to read the boards, and each python chip has to be compiled by the programmer (above) and adopted.
   That's a change to Turing's compiler path: agree with the owner who does it before starting.

3. **`server_os.ChipDeploy`** still sends python chips to the programmer with the old `PUT /job` and
   `GET /state` trial. Once item 1 has its normal configuration, it should submit through that instead.

---

## 5. Where things are

- **nodus:** `src/python_row_workflow.cpp` fix (2a6bb51), on `claude/great-wright-fv56a8` and on
  `nogodsnomasters`. The build used here is a ninja tree in the cloud scratchpad; rebuild locally.
- **engine_toy:**
  - `chip_programmer.py`: the board design and the helpers above;
  - `chips/envelope_chip.py`: the demo chip;
  - `CHIP_PROGRAMMER.md`: the how-to, pointing here;
  - this report.
- **Not committed (scratchpad):** the scratch scripts and the run directories.
