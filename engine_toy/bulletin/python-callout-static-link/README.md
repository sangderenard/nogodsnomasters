# Static linking of the Python a node calls: result (2026-12-24)

A statically linked node library exists and was measured. It was built by Turing's call-out contract
(`lower_ast_source_to_ssa`, `emit_module`, `compile_fortran_module_c_shell(library=True)`, contract
`extraction_contracts/program_extraction.yaml`), from `import time; def root(): time.perf_counter(); return 1`.
Both forms use CPython 3.12.3 on the same machine (WSL Ubuntu 24.04, x86-64).

**Answer: linking Python in statically does not make a node faster or smaller to ship. It makes it one file.** The faster
start and the missing zip come from freezing five start-up modules, and the Python-calling form gains the same from it:

| Ten alternating processes, medians (range) | Python-calling, as emitted | Python-calling + frozen | Static + frozen |
|---|---|---|---|
| Node library | 17,264 B | 42,352 B | 9,943,128 B |
| Total to ship | 19,105,615 B, 3 files | 9,097,464 B, 2 files | 9,943,128 B, 1 file |
| Load + first call | 12.70 ms (10.36-16.97) | 5.22 ms (4.46-6.23) | 5.52 ms (3.93-20.64) |
| Per call | 541 ns (498-591) | 526 ns (482-644) | 544 ns (488-590) |

All three were built through the contract and run with the installed Python hidden (`shared_support.c`,
`checks/wsl_shared_frozen.sh`, `results/measure_shared_frozen.txt`). With several nodes in a folder the shared library is
shipped once, so each further Python-calling node adds 42 KB and each static one 9.9 MB. The table below is an earlier run.

## The node, both forms (loaded as Nodus loads a plugin: `dlopen` with `RTLD_NOW | RTLD_LOCAL`)

Ten fresh processes each, alternating; 11 batches of 100,000 calls per process. Median (range).

| | Python-calling | Statically linked |
|---|---|---|
| Node library | 17,264 B | 9,943,128 B |
| Beside it | `libpython3.12.so.1.0` 9,055,112 B, `python312.zip` 10,033,239 B | nothing |
| Total to ship | 19,105,615 B, 3 files | 9,943,128 B, 1 file |
| `dlopen` | 0.16 ms (0.13-0.86) | 1.45 ms (1.07-2.18) |
| First call (starts Python) | 12.09 ms (10.46-40.33) | 3.93 ms (3.37-5.48) |
| Load + first call | 12.23 ms (10.73-41.19) | 5.13 ms (4.51-7.42) |
| Per call | 511 ns (468-547) | 525 ns (486-594) |

- Linking alone does not make the start faster. Static with the same zip beside it: 9.7 ms against 9.2 ms. The gain
  comes from freezing the five start-up modules (`encodings` and four of its parts, 25 KB) into the library.
- The static file runs with the installed Python hidden (private mount namespace over the standard library, the shared
  library and the program). It holds only built-in modules and those five; a row importing `json` needs the zip or more
  frozen modules.
- The Python-calling node's own size is what grows per node. The shared library and zip are per folder, so with several
  nodes the shared form is smaller: each static node carries its own 9.9 MB.
- Both also need system libraries: static adds `libexpat.so.1` and `libz.so.1`.
- Windows, Python-calling form only (3.11.7): `callout_node.dll` 58,697 B, 9,336,911 B in the folder with build files;
  `LoadLibrary` 0.25 ms, first call 16.9 ms, 586 ns per call. No static 3.11 library exists here (no CPython build).

## What the static form needed

The compiler was not edited. It has no static option; these went in through its existing `native_libraries` and
`native_object_sections` inputs:

1. `static_python.ld.in`: pulls the archive in, because the adapter resolves Python by name and the linker sees no use.
2. `make_frozen.py`: the frozen start-up modules.
3. `static_support.c`: (a) Ubuntu's `libpython3.12-pic.a` refers to 12 SHA-2 functions it does not contain, so
   `RTLD_NOW` refused the library; `_sha2` now raises ImportError and `hashlib` uses OpenSSL. (b) The adapter looks for
   an interpreter in the global scope, and Nodus loads with `RTLD_LOCAL` (`nodus/src/plugin_loader.cpp:42`), so the
   library puts itself in the global scope. (c) Python's home is set to the library's folder.

Two such static nodes in one process, loaded `RTLD_NOW | RTLD_LOCAL`: both answered in 3 of 3 runs, and the second added
2.3 MB resident memory (`checks/wsl_two_final.sh`). The second finds the first one's interpreter in the global scope, so
by the adapter's rule they share it; sharing Python objects between them was not tested.

## Real Nodus Python rows, both forms

`nodus/src/python_row_tool.cpp`, unmodified, compiled once and linked both ways; timed through
`Interpreter::execute_table`, ten rounds, 500,000 calls each. The standard-library zip is beside both forms.

| | Python-calling | Static |
|---|---|---|
| `libnodus_python_row.so` | 151,432 B + 9,055,112 B shared library | 10,063,440 B |
| Trivial row: start / per call | 64.2 ms / 336 ns | 67.6 ms / 396 ns |
| `speaktome_bridge.exchange`, idle path: start / per call | 171 ms / 275 ns | 168 ms / 289 ns |

For rows the interpreter sits in the one support library, so row plugins do not grow. Bytes ports were not timed: they
need `nodus_tensor_core`, which was not built here. The bridge ran with integer stand-ins on `serial == completed`,
which returns before any request, session or credential.

## The three rows that cannot be compiled

| Row | Static Python serves it? | Evidence |
|---|---|---|
| `speaktome_bridge.exchange` | Yes, not as one file | Imports `speaktome_mcp.rest` and refuses a malformed request, no network used. Needs the zip and 5 extension files: `_ssl _hashlib _json _bz2 _lzma`. No live request was made. |
| `fab_chips.fabricator_pickup_row` | Not from static libraries | `ModuleNotFoundError: numpy`. Imports once NumPy's ordinary shared modules (68,892,949 B) are beside it. The row was not run. |
| `_nodus_studio_sampled_visibility.sample` | Not shown | Stops at `_spectral_kernels`, a native module absent on Linux here. Its import set also has numpy and torch (torch: 3.73 GB of DLLs on Windows). |

No static archive of a NumPy, torch or `_ssl` extension module is installed; NumPy ships only two helper archives.

## Correction to the note of 2026-12-23

"Extension modules cannot load under a static interpreter" was a Windows/MinGW result. On Linux, `_ssl` and NumPy load
and work against the static interpreter once its symbols are global. "No gain in load time" was measured without freezing.

## Defects found, nothing edited

- **A failed call-out reports success.** When the adapter cannot start Python, the thunk stores 0 and the node still
  returns 1 with its normal output (`failed:` in `emit_private_cpython_adapter`, `turing/src/compiler/cpython_runtime.py`).
  Seen with a static node loaded `RTLD_LOCAL`: only a line on stderr.
- **Slow staging (O13).** `stage_cpython_runtime` calls `is_file()` on all 80,739 entries under `Lib` before applying its
  exclusions; 77,704 are `site-packages`. That check alone took 25.2 s of a 25.3 s stage and native build with a warm
  cache. On a cold disk the stage alone ran past two minutes once, and two compiles were stopped at two minutes during it.
  Proposal, ready but not applied: `windows/staging-order.patch` asks `is_file()` last. Warm, alternating: 23.2 and
  26.0 s before, 9.4 and 7.8 s after; the staged files and all 679 archive members are identical. Most of the rest is
  walking `site-packages`, which the patch still does. Applies to Turing `main` at `8296a50a9`; no Turing test was run.
- **dt policy row loads torch (O12).** `_nodus_dt_policy` -> `src/common/dt_system/dt_controller.py` -> `src/common/__init__`
  -> `dt_system/dt.py` -> `src/common/tensors/abstraction.py:31` `import torch`, already inside a `try`. With torch
  blocked the row loads in 0.72 s instead of 3.0 s and gives identical results on four calls; per call 1.2 ms either way.
  Proposal: start a process that needs no torch row with torch unavailable, as Oracle already is. Making that import
  lazy in Turing is the wider fix and needs its own check of every torch user. Do not replace the controller.

## If a static form is wanted in the compiler (O9)

`discover_cpython_runtime` would have to accept an archive, `stage_cpython_runtime` would freeze modules instead of
copying the library and zip, and `emit_private_cpython_adapter` would take the interpreter from its own library instead
of `runtime_dll` (both call sites in `fortran_c_shell.py`). Needs the owner's word.

## Oracle ARM timing (2026-12-26)

The [Oracle timing script](../crossover-to-codex-2026-12-25/saved-scratch/python-callout-link/oracle-arm-timing.sh)
ran once on Ubuntu ARM64 with CPython 3.12.3 and GNU Fortran 13.3.0. From the remote benchmark directory
`~/python-callout-timing`, with the kit in `./kit`, the command was:

    bash oracle-arm-timing.sh

The script unpacked gfortran packages in that directory and ran `time_forms.sh` at nice level 19 on core 3.
The PC columns below use the same timing kit and are from [the saved x86-64 run](results/times_x86_64.txt).
Times are medians with the observed range across ten fresh processes per form.

| | PC, Python-calling | PC, static | Oracle, Python-calling | Oracle, static |
|---|---|---|---|---|
| Node library | 17,264 B | 9,943,128 B | 71,384 B | 9,992,744 B |
| Total to ship | 19,105,615 B | 9,943,128 B | 18,986,887 B | 9,992,744 B |
| Load + first call | 11.74 ms (10.62–13.00) | 5.36 ms (4.46–8.68) | 18.59 ms (18.18–29.66) | 7.67 ms (7.41–19.45) |
| Per call | 511 ns (488–536) | 519 ns (489–547) | 1,065.80 ns (1,017.90–1,115.90) | 1,196.55 ns (1,183.30–1,266.50) |

The check line was `0`. All 20 processes returned the expected result with Python initialized, and the script completed.
On Oracle, the static form with frozen start-up modules took 59% less time to load and make the first call by median.
Its subsequent calls took 12% longer by median, and the observed ranges did not overlap. Oracle's median per-call
times were 2.09× the PC's for the Python-calling form and 2.31× for the static form.

Both forms use call-out code generated on 2026-12-24, before the failure reporting and Python lock changes.
Console output and per-process timings are in `F:/scratch/python-callout-timing` on the PC.

## Commands used here

From the Turing repository root, `PYTHONPATH` set to it:

    python contract_build.py OUT --library                                                  # Python-calling
    bash time_forms.sh callout_node.c callout_node.f90 WORK                                  # makes WORK/frozen.o, support.o, static_python.ld
    python contract_build.py OUT2 --library --native-library WORK/static_python.ld \
        --c-object WORK/frozen.o --c-object WORK/support.o                                   # static
    ./host ./callout_node.so 11 100000 --local                                               # one timing process, run in the node's folder

Compile times: lowering 8-16 s, staging and native build 2-3 s on Linux and 25 s on Windows. The Linux environment is a
virtual environment with numpy 2.3.5, sympy 1.13.1, networkx 3.6.1, joblib 1.5.3, PyYAML, cffi, tqdm, colorama.
`rows/`, `windows/` and `checks/` hold the other scripts; those in `checks/` and `rows/` name this PC's scratch paths.
`results/` holds the raw output.

## Not done

- Time inside a running graph: needs a host the main session owns. Asked for here.
- Static on Windows, static NumPy or torch: refused by the owner.

## Each thing asked

| | Asked | State |
|---|---|---|
| A1 | Use the call-out contract | Done with the real thing |
| A2 | Link Python libraries statically | Done for the interpreter and five frozen modules, Linux x86-64; extension modules not |
| A3 | Node size | Done with the real thing |
| A4 | Load time, time per call | Done with a timing host; not inside a running graph |
| A5 | Compare with rows that call Python | Done with Nodus's row support library, two rows; Bytes ports not |
| A6 | Say what the contract is | Done by reading (note of 2026-12-23) |
| A7 | What static can mean, Windows and Linux ARM | Linux x86-64 and Oracle ARM measured, Windows by inventory |
| A8 | One small existing law or row, both ways | Done: `speaktome_bridge.exchange`, idle path, integer stand-ins |
| A9 | Exact commands | Done, above; raw output in `results/` |
| A10 | Approval list | Next table |

| Needed approval | From | Answer | Not done for want of it |
|---|---|---|---|
| Small compiles | Owner | Yes | Nothing |
| CPython source build | Owner | No | Static form on Windows |
| Static NumPy or torch | Owner | No | One-file form of the two rows that need them |
| Run on Oracle ARM | Owner | Approved and run once on 2026-12-26 | |
| Time inside a running graph | Main session | Asked here | In-graph cost |
| Edits to Turing (staging order, failed call-out, static option) | Owner | Not asked before; proposed here | Nothing edited |
