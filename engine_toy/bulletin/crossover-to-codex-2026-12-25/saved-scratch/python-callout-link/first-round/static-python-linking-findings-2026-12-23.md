# Statically linked Python against Python rows as they are: findings (2026-12-23)

Measurement only. Nothing in `nodus/`, `turing/` or any running service was changed. All
scratch files are in
`C:\Users\alber\AppData\Local\Temp\claude\s\665465805327\scratchpad` (called `SP` below).
The machine was running the house during the timings, so read the numbers as ranges.

## 1. How a node calls Python today

Two paths exist. Only the first is in use by nodes on disk.

**A. Nodus Python row, target `cpython`** (`gp_python_row_deploy_and_load`,
`nodus/include/python_row_workflow.h`; the other targets `c`, `llvm`, `fortran` go through
Turing and carry no Python).
- Declared by a `.pyabi` descriptor (`NODUSPYROW`, `MODE INTERPRETED`, source path, module,
  callable, typed ports). Five exist in `nodus/module_library/source/tools/`.
- Generated `*_cpython.cpp` builds a 21.5 KB plugin DLL holding only the descriptor and an
  `ITool` that forwards to `nodus::python_row::Interpreter`.
- `Interpreter` lives in `nodus_python_row.dll` (265 KB in the house's build), which is
  linked against the import library of the installed `python311.dll`
  (`target_link_libraries(nodus_python_row PRIVATE Python3::Python ...)`, CMakeLists 1543).
- At `initialize` it calls plain `Py_Initialize()` (not isolated: the installed Python's
  site-packages and environment are used), then loads the row's `.py` from its file path
  with `importlib.util.spec_from_file_location`. Each call is `PyObject_CallObject`.
- So: dynamic use of the machine's installed interpreter, one interpreter for the process,
  shared by every Python row.

**B. Turing extraction contract rule `native_abi: cpython-c-api`**
(`turing/extraction_contracts/program_extraction.yaml` rules at lines 298-317: `_pickle.*`,
`json.loads`, `time.perf_counter`, `genericpath.exists`, `time.time`; `action: use_native`,
`shell_profiles: [python, cpython-c]`; documented in `turing/docs/PRIVATE_CPYTHON_SHELL.md`).
- The compile records each such call as an external-reference thunk. Under a full-native
  execution contract the same rule is refused (`extraction_contract.py` 1848-1877).
- For the `cpython-c` profile, `emit_private_cpython_adapter` (`src/compiler/cpython_runtime.py`)
  writes headerless C: `LoadLibraryW(L"python311.dll")` (POSIX: `dlopen`), about 25 C-API
  names resolved by `GetProcAddress`/`dlsym` into a table of function pointers, isolated
  `Py_Initialize`, and one thunk per call that imports the module, resolves the name and
  calls `PyObject_Call`. Python objects stay in a handle table on the C side.
- `stage_cpython_runtime` copies the interpreter DLL, VC runtime, a zip of the standard
  library, requested extension modules and installed distributions beside the artifact and
  writes `cpython-runtime.json`.
- So: dynamic again, but a private copy of the interpreter staged beside the node.
- No staged product (`cpython-runtime.json`) was found under `nodus/module_library`,
  `studio-game` or `turing/build`, so no node on disk uses path B today.

The contract also has `action: python_host_call` (print, files) and the execution fields
`host_runtime: python`, `unlowered_behavior: execute_in_python`; those keep the whole
program inside a Python host and are not a node calling out.

## 2. What "statically linked" can mean

| What is linked in | Windows (this machine) | Linux ARM (Oracle, Ubuntu 24.04 aarch64) |
|---|---|---|
| The interpreter | python.org 3.11 ships only import libraries (`libs/python311.lib`, 360 KB); no static library exists, it would need a CPython source build. MSYS2 3.12: import library only. The one static interpreter here is `C:\Strawberry\c\lib\libpython3.9.a` (21 MB, MinGW Python 3.9 shipped for gdb). Built and measured below. | `libpython3.12.a` (13.1 MB) and `libpython3.12-pic.a` (13.3 MB) are installed; the `-pic` one is what a shared-library node needs. `/usr/bin/python3.12` itself is a static link (7.85 MB, no libpython in `ldd`). Buildable with the gcc 13.3 there. Not built: no approval. |
| Extension modules (NumPy, torch, `_pickle` where it is a `.pyd`) | Not possible with what is here. Every `.pyd` imports `pythonXY.dll` by name, so under a static interpreter it loads a second, uninitialised interpreter. Measured: `math.sqrt` through the static 3.9 form exits 139 (crash); the dynamic form returns 1.414214. Static extension modules mean rebuilding each from source into the interpreter's built-in table; NumPy and torch have no supported build for that. | Ordinary `.so` modules resolve Python symbols from the process, so they work only if the static interpreter's symbols are global (linked into the host executable with exported symbols, or the node opened `RTLD_GLOBAL`). NumPy/torch themselves static: same answer as Windows. |
| Pure-Python modules frozen in | CPython 3.11+ already freezes its own startup modules. Freezing more needs a table of marshalled code given to the interpreter before start; no tool in this workspace does that. Turing stages a standard-library zip instead (3.2 MB). Not built. | Same. |

Existing support in the compiler: the adapter's POSIX loader already accepts an interpreter
whose symbols are in the process (`dlopen(NULL)` finds `Py_IsInitialized`), so a static
interpreter in the host would be used unchanged. But `discover_cpython_runtime` refuses an
interpreter with no shared library ("interpreter was built without a shared libpython"), so
the staging step has no static form today. Nodus's support library has no static form.

One interpreter per node is the other cost of the static form: two nodes each holding their
own interpreter in one process share nothing (separate GIL, separate modules, handles do not
cross), and extension modules can bind to only one of them.

## 3. Measurements

### Python row as it is (path A), house build of `nodus_python_row.dll`, Python 3.11.7

| | trivial row (`left - right, int(left + right)`) | `nodus.studio.dt.policy` (`_nodus_dt_policy.py`) |
|---|---|---|
| Row plugin DLL | 21,504 B | 21,504 B |
| Shared support | `nodus_python_row.dll` 265,216 B + `python311.dll` 5,785,880 B | same |
| `LoadLibrary` of one more row plugin | 0.41-0.45 ms | same |
| `initialize` (start Python + load module) | 25.8-31.3 ms | 2.31-2.34 s |
| First call | 0.02 ms | 2.0-2.4 ms (482 ms on the very first run) |
| Per call | 462-467 ns | 1.18-1.21 ms |

What the dt policy row brings in when it starts: 1,399 modules; torch 1.97 s of the 2.3 s,
networkx 0.22 s, numpy 0.08 s. Native images mapped: torch 38 DLLs, 3.73 GB; numpy 25.6 MB;
the interpreter and its own extension DLLs 14.8 MB. Python files read: site-packages
16.5 MB, standard library 4.9 MB, Turing source 1.1 MB (62 files).

### The contract's emitted adapter (path B), one thunk for `time.perf_counter`

Same emitted C in every row; only what it is linked or loaded against changes.

| Form | Node file | Beside it | First call (load + start + call) | Per call |
|---|---|---|---|---|
| Dynamic, Python 3.11, staged by `stage_cpython_runtime` (as it is) | 68,955 B | 9,219,697 B (DLL 5.79 MB, stdlib zip 3.23 MB, VC runtime 0.17 MB) | 12.3-17.0 ms | 481-580 ns |
| Dynamic, MinGW Python 3.9 (`libpython3.9.dll`) | 68,955 B | DLL 3,352,590 B + stdlib | 12.8-15.0 ms | 511-599 ns |
| Static, MinGW Python 3.9 (`libpython3.9.a` linked in), same adapter | 3,366,414 B stripped (16.2 MB unstripped) | stdlib only | 11.8-13.6 ms | 563-670 ns |
| Dynamic 3.9, calls bound at link time (my harness, not the adapter) | 68,475 B | DLL + stdlib | 12.6-13.4 ms | 546-558 ns |
| Static 3.9, calls bound at link time, `--gc-sections` (my harness) | 3,323,406 B | stdlib only | 13.0-13.6 ms | 552-566 ns |

Reading: linking the interpreter in moves its 3.3 MB from one shared file into every node
(node grows 69 KB to 3.37 MB, 49 times). Load time changes by under 1 ms, inside the noise.
Per call it is no faster; through the adapter it was about 10 % slower in both sessions,
bound directly it was equal. The linker drops almost nothing from the interpreter (43 KB of
3.37 MB) even when only eight functions are called. On ARM the static figure would be
about 8 MB per node against one shared 9.0 MB `libpython3.12.so.1.0` (sizes read on Oracle,
not built).

## Commands

Adapter text: `emit_private_cpython_adapter(({"symbol":"perf_thunk","identity":"time.perf_counter","argument_dtypes":[],"result_dtype":"float64"},), runtime_dll=...)`
run with the system Python 3.11 from `C:/dev/Powershell/turing`; staging:
`stage_cpython_runtime(discover_cpython_runtime(supplied=sys.executable), SP/dyn311, module_identities=("time.perf_counter",))` (took 63 s).

```
gcc -O2 -o dyn311/harness_dyn311.exe gen/h_dyn311.c
gcc -O2 -o dyn39/bin/harness_dyn39.exe gen/h_dyn39.c
gcc -O2 -o static39/bin/harness_static39.exe gen/h_static39.c -Wl,--whole-archive C:/Strawberry/c/lib/libpython3.9.a -Wl,--no-whole-archive -lversion -lshlwapi -lws2_32 -lm -Wl,--stack,2000000 -Wl,--export-all-symbols
strip static39/bin/harness_static39.exe
gcc -O2 gen/h_direct39.c -o dyn39/bin/direct_dyn39.exe -LC:/Strawberry/c/lib -lpython3.9.dll
gcc -O2 -DPY_STATIC gen/h_direct39.c -o static39/bin/direct_static39.exe C:/Strawberry/c/lib/libpython3.9.a -lversion -lshlwapi -lws2_32 -lm -Wl,--stack,2000000 -Wl,--gc-sections
python measure.py          (21 runs for load, 5 runs of 2,000,000 calls)
cl /nologo /std:c++20 /O2 /EHsc /MD /IC:\dev\Powershell\nodus /IC:\dev\Powershell\nodus\include row_harness.cpp /Fe:row_harness.exe /link C:\dev\Powershell\studio-game\build-next\Release\nodus_python_row.lib
python row/measure_row.py  (copies of the house's nodus_python_row.dll and nodus_tensor_core.dll, PYTHONPATH=C:/dev/Powershell/turing for the dt row)
python closure.py          (module and DLL sizes of the dt policy row)
```

gcc is Strawberry's MinGW-W64 13.2.0. Each compile took under 6 s. The static form names the
executable itself as `runtime_dll`, so the unmodified adapter resolves its table from the
linked-in interpreter.

## Not done

- No static build on the Oracle ARM host (it would be a build on the public machine). One
  read-only `ssh` listing was run there to read versions and file sizes.
- No Turing lowering or compiler build; the adapter text came from calling the emitter directly.
- No frozen-module build and no static NumPy/torch build (no tool here; a CPython or NumPy
  source build would be a long compile).
- The row was timed through `Interpreter::execute_table` in a scratch harness, not inside a
  running graph.

## Things noticed, not acted on

- `_nodus_dt_policy.py` imports torch on start (through `src.common.tensors`): 2 s and
  3.7 GB of DLLs for a row whose call does scalar arithmetic. Oracle's system Python has
  neither torch nor numpy.
- `stage_cpython_runtime` took 63 s for one `time` thunk on this machine.
