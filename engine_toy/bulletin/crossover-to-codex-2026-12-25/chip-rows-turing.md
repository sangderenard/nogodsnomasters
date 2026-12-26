# chip-rows-turing: Nodus's Python rows and the Turing compiler

Crossover document for Codex, last checked 2026-12-25 at 21:30 local time. Read `00-coordinator.md` beside it first. The lane before you
has ended: all its work is on the default branches, and what you need beyond that is in this folder. "I" below is that lane.
"Checked today" is marked **[checked]**; what comes from an earlier note or another session's report is marked **[reported]**.

**In short.** Nodus is a graph runtime in C++; a *row* is one unit of work in it. Fifteen rows are ordinary Python functions
that Nodus calls through the installed Python. This lane compiles them with Turing, the project's own Python compiler.
Three of the fifteen are native and have been compared bit for bit with their Python. None works with call-outs (a compiled
library that still calls Python for some functions). Twelve stay Python, each at a known compiler stop. The build step that
tries, compares and keeps a build is on the default branch and works. The rest waits on the compiler, which is another lane
(`compiler-row-gaps.md`). **The first thing to do is to build the three native rows again:** the compiler changed on 2026-12-25 at 21:02, so
their kept builds no longer count, and the next lay would run them as Python.

## 1. The task

### The owner's words, in order (dates in UTC)

1. 2026-12-24 14:09, relayed: "you could try using the turing compiler on the engine sim core pieces we use, and if that doesn't work, you
   could get just the packages we strictly need or somehow auto detected, and if for some reason that doesn't work we'll figure
   out how to let nodus pull the superrepo and subrepos" and "if you run into compiler problems launch a subconvo to try to
   bring the compiler up where is needs to be".
2. 2026-12-24 17:16, relayed: "work a little harder, get the raw engine works and python compiling farther".
3. 2026-12-25 03:48, relayed as the owner's answer, not quoted: trace and fix the plant engine's incomplete saved state.
4. 2026-12-25 18:35, relayed: "make sure it tries to compile the python in the turing compiler, and then tries again allowing call-outs to
   python to see if it can get smaller than it was, then if that doesn't work it stays a python call out". **This is the rule
   for every row. It replaces the order in 1.**
5. 2026-12-25 22:55, relayed: "on python rows we want cached builds that leave the python as the informational authority".
   **This is the rule for the cache.**
6. 2026-12-26 00:59, relayed: "Merge it" (the bytes ports).
7. 2026-12-26 01:08, typed here: "Try it now" (one compile of the dyno cell, 30 minutes at most). **Used: that approval covered one try.**
8. 2026-12-26 01:24, relayed: "codex is going to take over all lanes with continuation documents from all sub agents and a coordinator's
   report from you with instructions to create a conversation tree matching this one and carrying on where it left off. ...
   we can burn down these credits getting things done and making the crossover documents".

### The brief this lane was started with (main session, 2026-12-24 14:09)

> Make Nodus's interpreted Python rows able to run on a machine that has none of this PC's Python tree, by compiling the
> callables they use with the Turing compiler, and bring the compiler up wherever it stops.

> 1. Lower the row's callable as written through the sanctioned entry, `src.compiler.fortran_c_shell.lower_ast_source_to_ssa`.
>    Valid Python must compile: do not rewrite the owner's Python to suit the compiler. If a callable needs a wrapper to present
>    its ports, that is the one-function wrapper AGENTS.md describes, not a new convention.
> 2. Where it stops, record the exact stop (message, stage, the construct). If the stop is a compiler lack, fix the compiler in
>    a Turing branch and say what you changed and what test covers it. If it is something a compiled row cannot be (file access,
>    json, a live service), say so plainly: that row goes to the owner's second option.
> 3. For each callable that compiles: build it for `windows-amd64` and `linux-arm64`, and prove parity against the Python
>    function on real inputs (several ticks of state, not one call), with numbers.
> 4. For the rows that cannot be compiled, work out the owner's second option and report it, without building it: the smallest
>    set of files each callable strictly needs, found automatically (follow imports, including those inside function bodies),
>    and what third-party packages remain.
> 5. Report how a compiled callable should become a Nodus row [...] as a proposal.

### What the main session changed later (its words, shortened only where marked)

- 2026-12-24 22:11. **Replaces "fix the compiler":** "you do NOT edit `src/compiler`, `src/transmogrifier` or `topological_reducer.py`
  any more." Compiler work went to `compiler-row-gaps`.
- 2026-12-25 18:35: "submit the module as written, native only; if that stops, submit it again with the call-out contract [...] and
  record the library's size and its time a call against today's all-Python row; if neither works or neither is better, it stays
  the Python call it is, and you write down the one construct that stopped it. Make that order what the row build itself does".
  Also: "no rewritten row sources, and `--def` cut-outs do not count as compiled".
- 2026-12-25 20:15: "nodus_row_build runs the owner's order [...], keeps the result by the row's source and the compiler's version, and
  a lay only loads what is already there; a row without a current result stays Python and no lay ever waits for Turing." "A native
  row is used only after it has been compared with the Python row on the same inputs, bit for bit where the types allow it,
  otherwise with the difference stated." "A call-out library must take Python's lock itself before it calls".
- 2026-12-25 22:55. **Replaces "the compiler's version" (the commit):** "Use that record for the rows in place of the commit" (the
  compiler files that took part). "retry a row only when [compiler-row-gaps] reports a safe commit that covers what stopped it. The
  dyno cell is the one worth most."
- 2026-12-25 23:24: "bytes ports in the build step, on your branch with a test, since that is what keeps the dyno cell from even being
  tried."
- 2026-12-26 00:59: "Leave the dyno cell until compiler-row-gaps has the numpy and bytearray stops [...] No Turing compile from you meanwhile."
- 2026-12-26 01:24: "No Turing compile without asking me."
- Later the same evening. **Replaces the line above, for the night of 2026-12-25 only:** the main session asked the owner "Give me a standing yes tonight for merges,
  full lays, short Turing compiles and pushes?" and relays the answer "Yes, tonight". For this lane: "short compiles of the
  Python rows are allowed tonight, one at a time across all sessions. compiler-row-gaps has first claim on that slot, so look for a running compile
  (its test files or probes) before you start one, and stop anything that goes past two minutes." Merges and pushes stay the main
  session's. **Not used:** at 19:31 local a test file, by its name the compiler lane's, was running, and no row had a new compiler fix to try.

- 2026-12-26 03:21, the owner, relayed: "you don't have a branch anymore, nobody has a branch" and "leave a job that is ready to occupy". The lane before
  you ended with this.

A *lay* is the build that writes the house (the public game's world) as a Nodus canvas file.

### What done looks like

Every row has a kept result that is current. A row is native, or uses call-outs, when that build answers as the `.py` does and
is no slower; otherwise it is Python with the one construct that stopped it written down. No lay waits for a compile, and
the `.py` stays the only thing anyone edits.

## 2. State

Everything marked "on the default branch" is on GitHub: `nogodsnomasters` for Nodus and the workspace, `main` for Turing **[checked]**.

| Part | State | How far, and where |
|---|---|---|
| All 15 rows submitted, native then call-outs | done | Run 2026-12-25; record in `turing/tools/python_rows/ROWS.md`, on the default branch |
| 3 rows native and compared | done, **now out of date** | Kept builds of 2026-12-25 18:59 to 19:05. Nine compiler files have changed since (Turing `1e7c6585b`), so none is current **[checked]**. Section 6, step 1 |
| 12 rows stay Python | known stops | Section 3. They wait for the compiler lane |
| Build step (`nodus_row_build <row>.pyabi`) and the lay's target "best" | done | On the default branch: Nodus `94f73c4`, `2ad59eb` |
| Cache by the compiler files that took part | done | On the default branch: Nodus `1c20899` |
| Bytes ports in the build step | done | On the default branch: Nodus `94522089b` |
| Call-outs take Python's lock | done | On the default branch: Turing `19f2d2d2f` |
| Test for the dyno cell's stop | done; the repair is not | On the default branch: Turing `d2e8c316d`. Section 3 |
| Call-out results used in a row | **not done** | No row builds one, and Nodus could not load it for a real row. Section 6, step 5 |
| Call-outs with bytes ports | **not done** | Read only. Not a small Nodus change; section 6, step 5 |
| Dyno cell | tried once, stays Python | Stopped in the compiler after 44 s. Section 3 |
| Three libraries on Linux ARM | run on Oracle, passed [reported] | As libraries called from a Python script, **not** as rows of a running Nodus. Section 4 |
| ARM builds from `nodus_row_build` | **not started** | It builds for this PC only. Section 6, step 6 |
| Files each uncompiled row needs (the second route) | done for 8 rows | Proven by running; `turing/tools/python_rows/route2_files/`. Not run for the 3 rows that cannot leave this PC |
| Pulling the repositories (the third route) | proposal only | `turing/tools/python_rows/ROUTES_2_AND_3.md` |
| Plant engine's saved state | done | On the default branch: workspace `677d20c4a`. The Nodus copy of the chip is still the old one. Section 5 |
| Dyno cell at rest gives its last answer back | done; running in the house not checked | On the default branch: workspace `a4e7ce7`. Section 5 |
| `struct`, `frombuffer`, `tobytes` in the compiler | the compiler lane's | `compiler-row-gaps.md` |
| `tests/test_dynamic_byte_tensor_view.py::test_public_octets_same_dtype_uses_proved_dynamic_sequence_view` | not repaired | Out of date in two ways; it already failed on Turing `main` at `8296a50a9` |

## 3. The 15 rows

**Compiler positions** are at Turing `31ae61d5f`, where the run was made; the files are `src/compiler/glsl_deployment_strategy.py` (G),
`src/compiler/fortran_c_shell.py` (F) and `src/common/tensors/topological_reducer.py` (T). **Python lines** are in the row's
own `.py` unless another file is named. "Leaving" keeps as Python every call that leaves the row's module; "direct" keeps
every call the row's own function makes. In "Today", *in the house* means the row's library was loaded in the house that ran on
2026-12-25 at 19:00; *not in the house* means that canvas did not name it. A lay may have changed this since.

| # | Row (`TOOL_ID`) and callable | What it does | Today | Native stop | Call-outs tried | Waits for |
|---|---|---|---|---|---|---|
| 1 | `chip.energy_controller.server.strategy_card.strategy`, `energy_strategy.strategy` | Decides each tick whether the city, the plant beside it, or the plant alone carries the estate | **native**, kept; not in the house | none; 38 to 47 s | not needed | nothing |
| 2 | `chip.filament-printer.radio`, `fab_chips.printer_wifi_frame` | Passes a print order across the filament printer's radio link | **native**, in the house | none; 17 to 24 s | not needed | nothing |
| 3 | `chip.printer-wifi.radio`, `fab_chips.printer_wifi_frame` | The same, on the sending side | **native**, in the house | none; 17 to 24 s | not needed | nothing |
| 4 | `chip.office-paper-wifi.radio`, `fab_chips.printer_wifi_frame` | The same for the office laser printer, with a bytes port | Python, in the house | 21 s, line 725 `return request`: final concordance refuses 3 findings on the bytes argument (type alternatives left on it). F:73168 | Nothing to leave: it calls nothing | Bytes argument passed through a called function. Cheapest to retry |
| 5 | `chip.sheet-brake.motion`, `fab_chips.sheet_cycle` | Steps the sheet-metal brake along its motion tape | Python, in the house | 79 s: `run_tape` returns different collections in return slot 0: line 519 returns `base`, lines 547-548 return `pos`. G:2583 | Yes. Leaving: the same. Direct: an indexed call-out result has no class (value 119), G:6131 | Two different lists returned from one place |
| 6 | `chip.sheet-cutter.motion`, `fab_chips.sheet_cutter_cycle` | The same for the sheet cutter, with tool changes | Python, in the house | 109 s: the same as 5 | Yes. Leaving: the same. Direct: final concordance refuses 12 findings (type tags of the call-out arguments), F:73168 | The same as 5 |
| 7 | `chip.filament-printer.motion`, `fab_chips.printer_cycle` | The same for the filament printer, with filament use | Python, in the house | 120 s: the same as 5 | Yes. Leaving: the same. Direct: input `cost` has no settled dtype, G:9511 | The same as 5 |
| 8 | `chip.server.panel_order`, `fab_chips.fabricator_pickup_row` | The Fabricator server: takes orders, runs jobs, hands out finished pieces. Reads and writes files | Python, in the house | 76 s: `incoming.files` read after a call that may store into it (`record_stored_by_call`), `engine_toy/server_os.py:541`. T:13519 | Yes. Leaving: bytes snapshot requires independent storage, F:24979. Direct: an indexed value in `pack` (line 141) has no dtype, G:9511 | Field reads after a storing call. The compiler's `56b347ec4` works on this. It does file work: recommended to stay Python |
| 9 | `chip.freight_lift_control.controller`, `freight_lift_control.step` | Drives the freight elevator: hydraulic ram, pump, oil heat, gates, locks | Python, in the house | 83 s: an attribute read in `step` (value 67) has no class. The compiler names no line; an earlier try stopped at `pack.oil_l` (line 89). G:6131 | Yes, both: an attribute of a call-out result (value 114) has no class. Python objects cannot be read for a field | Dataclass objects returned by functions. `54268cc06` to `56b347ec4` work on this |
| 10 | `chip.office-laser.laser`, `office_printer.print_packet` | The office laser printer's board: job number, counters, jams, result | Python, in the house | 33 s: no call record reaches `order` of `print_single_sheet(*packet)`, line 91 (function at line 76). G:9511 | Yes. Leaving: the same. Direct: an indexed call-out result has no class (value 7), G:6131 | A call with `*packet`, then bytes read and written as integers (`pcb.unpack`, `pcb.pack`) |
| 11 | `chip.speaktome-bridge.firmware`, `speaktome_bridge.exchange` | The rack's line to the SpeakToMe service: JSON in, HTTPS call, JSON out | Python, in the house | 185 s: `_dispatch` returns different collections, lines 110, 112 and 122. G:2583 | Yes. Leaving: the same. Direct: `ssa_block_geometry` revised without a changed source, F:27726 | Nothing: a live service with an account's secret. Recommended to stay Python |
| 12 | `nodus.studio.geometry.sampled_visibility`, `_nodus_studio_sampled_visibility.sample` | Traces rays from a camera into the house's geometry and says what each hits | Python, in the house | 88 s: loop exit state has no ingested control ownership; no line named. G:37158 | Yes, both: module global `_scene` (line 108) has no class, G:6131 | Nothing: it wraps a Windows-only binary, `_spectral_kernels`. Recommended to stay Python |
| 13 | `nodus.studio.slime.stage`, `_nodus_slime_stage.stage` | One of the four stages of a time step of the slime simulation | Python; not in the house | 27 s: bytes snapshot before its authored return requires independent storage; no line named. The returns are lines 26, 41 and 45. F:24979 | Yes, both: the same | Bytes made from an input and returned beside others; then numpy `frombuffer` and `tobytes` |
| 14 | `nodus.studio.dt.policy`, `_nodus_dt_policy.steer` | Picks the next time step from the last one's measured speed | Python; not in the house | Not finished in 240 s, still extracting dispatch subgraphs. Not shown to be a loop, not shown to end | Yes, both, 22 s: an indexed call-out result has no dtype (value 26) | Compile time of the pursued time-step system. It also keeps `_controller` in a module global (line 10 on), outside its ports |
| 15 | `chip.cat_plant.cat-plant.control_panel.engine_card.engine`, `generator_engine_chip.three_phase_plant` | The estate's generator: the whole engine simulation, one period a call | Python; not in the house | Not finished in 240 s, still collecting definitions, nothing lowered | Yes. Leaving: not finished in 240 s. Direct, 26 s: an indexed call-out result has no dtype (value 24) | The same engine code as the dyno cell, below |

Two more Python rows exist that were not in the count of 15:

| Row | What it does | Today | Tried |
|---|---|---|---|
| `chip.clinical_service_bay.dyno_console.dyno-console.card.cell`, `dyno_cell_chip.dyno_cell` | The garage's engine test cell: engine, two drums, desk controls | Python, in the house. The most expensive Python row: 2.8 ms a turn at rest, 13 ms running [reported, main session] | Once, below |
| `nodus.graph.model`, `_nodus_graph_model.think` | Learns from graph timings which settings to try next | Python; not in the house | Never tried by me |

All stops were measured on 2026-12-25 before 13:40 local, at Turing `31ae61d5f`. The compiler commits named above are on `main` since 21:02 that
evening; **no row has been tried with them**, so "works on this" is read from their messages.

### The dyno cell's stop, 2026-12-25 19:09 local, 44 seconds

```
ValueError: class_field_declaration disagreement for ('engine_cycle_sim', 'EngineCycleSim', '_node_conditions'):
recorded=FieldFact(storage='instance', annotation='dict', permissions=()),
proposed=FieldFact(storage='instance', annotation='', permissions=())
```

- **In the Python:** `engine_toy/engine_cycle_sim.py:905` declares `self._node_conditions: dict = {}` in `__post_init__`. Line 2578
  (`reset_damage`) assigns it alone, and line 1572 (`_apply_node_effects`) in a pair: `self._node_conditions, self._effects = ...`. That
  is ordinary Python. Do not change it to get past the compiler.
- **In the compiler:** `src/transmogrifier/graph/graph_express2.py`, `_class_schema_from_ast`, about lines 2214 to 2243. The compiler sees
  a class both whole and cut down to some methods. A view without the type is accepted only if its statements are a strict
  subset of the recorded view's.
- **What each view cited** (read from the try's identity log, then reproduced with the compiler's own functions, no compile): the
  recorded view is the whole class as written and cites lines 905 and 2578. A pair on the left declares no field there. The
  refused view cites one statement: line 1572, after the compiler had split the pair into single assignments. So neither
  holds the other. A class cut down to one method keeps `__init__` but not `__post_init__`, where a dataclass declares its fields.
- **A second cause behind it:** the splitter numbers its temporary names from zero in every tree, so the same statement gets another
  revision of its source record. Views are compared by exact revision, so a statement both views cite is not recognised.
- **The tests:** `tests/test_two_partition_field_declaration_views.py`, on Turing `main`. At `672a0eb2e`, 2026-12-25 21:25: 5 pass and 6 are strict expected
  failures (pytest `xfail`, the `@UNREPAIRED` marks), which show the two causes and do not count as failed **[checked]**. When the
  rule is repaired, those 6 are reported as failed until the marks are taken off, so both belong in one commit.
- **The repair** is written but was not on `main` when I looked: `compiler-row-gaps.md`, section 6, step 4. The coordinator said it goes in that
  night and that they take the marks off. If the marks are gone and all 11 tests pass, it is in.
- Behind it are at least two more: the cell reads its state with `np.frombuffer(bytes(...))` and returns three `tobytes()` results.
- Both call-out tries were refused at once, as for every bytes row.
- **How long a full compile takes is not known.** This try ended after 44 s, and row 15, which uses the same engine code, had
  lowered nothing after 240 s.

## 4. How to work here

### Where things are

**You need no branch, checkout or scratch folder of the lane before you.** Sign in is operator-codex. Open your own checkout with
`checkout_open`, branch `codex/python-rows`, repository `nodus` or `turing`; it starts from the default branch, which holds everything.
Your folders are then `F:\nogodsnomasters\srv\state\content\checkouts\18\<repository>\codex__python-rows`.

| What | Path |
|---|---|
| Main working copies, the coordinator's: read them, do not edit in them | `F:\nogodsnomasters` (workspace), `F:\nogodsnomasters\nodus`, `F:\nogodsnomasters\turing` |
| The row table, small test programs, tools | `turing\tools\python_rows\` (`README.md` lists them) |
| Kept results, one set per Nodus checkout (not in Git) | `<nodus>\module_library\products\python_rows\products\<row>\<time>-<try>\result.txt` |
| Saved scripts, small rows, run records, the dyno log, my notes, every instruction received | `saved-scratch\chip-rows-turing\` beside this file; its `README.md` lists them |
| The report of 2026-12-24 | `engine_toy\bulletin\continuations-2026-12-24\chip-rows-turing.md`. Older than this one; its table of rows is out of date |

`C:\dev\Powershell` is a link to `F:\nogodsnomasters`. Git in a checkout needs `-c safe.directory='*'`. Put scratch of your own under
`F:\scratch\<a name of yours>`, never in a repository.

Files that matter in Nodus: `tools/row_build/python_row.cpp` (tries, comparison), `tools/turing_row_tool_compiler.py` (the driver that calls
Turing), `src/artifact_importer.cpp` (writes the C++ wrapper of a compiled library), `src/turing_product_adopter.cpp` (loads it),
`src/python_row_results.cpp` (when a kept result holds), `src/python_row_workflow.cpp` (the lay's choice),
`include/row_payloads.h` and `include/compiled_payloads.h` (bytes).

### Build and compare a row

`nodus_row_build` does everything: native, then the two call-out tries, then the comparison, then the record. **It compiles, so
ask first (section 7).** One at a time. In PowerShell:

```powershell
$env:PYTHONPATH = 'C:/dev/Powershell/engine_toy'
$env:PATH = 'C:/dev/Powershell/studio-game/build-next/Release;C:/dev/Powershell/studio-game/inputs/vcpkg/x64-windows/bin;' + $env:PATH
& C:/dev/Powershell/studio-game/build-next/Release/nodus_row_build.exe C:/dev/Powershell/nodus/module_library/source/tools/energy_strategy.pyabi --turing=C:/dev/Powershell/turing
```

- Without `--again` it prints the kept result if that is still current and compiles nothing. This is also how to look at a row.
- `--limit=<seconds>` is for each try. `--repo=<Nodus folder>` keeps the result in that checkout. The house uses only results kept in the
  main Nodus working copy, which is what the command above fills.
- In Git Bash, `saved-scratch/chip-rows-turing/rb.sh <row>.pyabi ...` sets the same paths.
- `--bytes=<port>:<n>` fixes the length of a bytes port that takes one length only. The dyno cell needs `--bytes=engine:34040 --bytes=held:120`.
- `PYTHONPATH` must name the folder of the modules the row imports; otherwise they are not admitted and the compile stops.
- The descriptors (`.pyabi`) of all rows: `find nodus/module_library -name '*.pyabi'`. They are written by a lay and are not in Git.

Good output ends with lines like these:

```
turns on the stack: 4000 turns, 60000 values, 0 turns apart, 0 refused by both
turns on a table's fields, their state handed on: 4000 turns, 60000 values, 0 turns apart, 0 refused by both
row chip.energy_controller.server.strategy_card.strategy
result native
```

"stays Python" is a normal result; the lines above it say what each try came to. A build is kept only when no turn differs
and it is no slower than the Python. A row that is about as fast either way can come out differently from run to run.

**When a kept result stops holding:** the row's `.py`, a module it imports, or a compiler file named in its record (about 356) has
changed. The row then runs as Python, and the lay says which file changed. Build it once more. The three native rows take about 90 s together.

**To run the native and call-out tries on Turing alone**, without Nodus: `python tools/python_rows/row_order.py <row>.pyabi <out folder> <modules>`
from a Turing checkout; `saved-scratch\chip-rows-turing\rows.sh` holds the exact arguments for 14 of the 15. Rows 2 and 3 are the same callable
and are submitted once.

### Tests

Python is the system 3.11 at `C:\Users\alber\AppData\Local\Programs\Python\Python311\python.exe`, not `turing\.venv`. No pip installs.

| Test | Where to run it | Last result |
|---|---|---|
| `python -m pytest -q tests/test_turing_row_tool_compiler.py` | Nodus checkout | 35 passed, 4 skipped, 2026-12-25 |
| `python_row_results_test`, `python_row_tool_test`, `turing_product_adopter_test` (CMake target `test_turing_product_adopter`) | build folder, `Release` | passed, 2026-12-25, in a private build of the same sources |
| `python_row_workflow_test` | the same | **no result known**. It compiles a small row through the old C route (`tools.compile_project_catalogue`). A run started 19:02 on 2026-12-25 hung in that compile and was stopped that evening |
| `python -m pytest -q tests/test_cpython_runtime.py` | Turing checkout | 14 passed, 2026-12-25 |
| `python -m pytest -q tests/test_two_partition_field_declaration_views.py` | Turing checkout | 5 passed, 6 expected failures, 2026-12-25. No compile |
| `python -m pytest -q tests/test_python_row_scalar_ports.py` | Turing checkout | 6 passed, 2026-12-24. It compiles |

To rebuild the tools through CMake: targets `nodus_row_build` and the tests above in `studio-game\build-next`. That folder's programs
are used by the running house, so ask the coordinator to build there, from your branch.

### The Linux ARM side

- Turing builds a library for ARM from this PC: `python tools/python_rows/build_row.py <row>.pyabi linux-arm64` from a Turing checkout. It compiles.
- Three such libraries are in Git in `turing\tools\python_rows\arm\`: `energy_strategy.strategy` (2,616 bytes) and `printer_wifi_frame` for int64 and for bytes (1,848 bytes each).
  The bytes one came from a cut-out of the one function, which does not count as compiling row 4.
- To check them on an ARM Linux machine, copy the `arm` folder and run `python3 run_rows_arm.py .` in it. It needs only Python's
  standard library and holds its own expected values. Good output ends with `failures: 0`.
- **Result on Oracle, 2026-12-24 [reported by the main session]:** energy strategy, 4 cases of 15 results, bit for bit; both printer
  libraries unchanged on 6 payloads; 0 failures.
- They were built on 2026-12-24 and do not follow the cache rule: nothing tells you when their `.py` changes.
- **Not done:** no compiled Python row has run inside a Nodus on ARM. `nodus_row_build` builds for the machine it runs on and needs a
  Turing checkout there, and a kit (the bundle of rows Nodus sends to another machine) does not carry the compiled library.
  I did not check whether kits have changed since 2026-12-24.
- Rows that stay Python need a Python 3.11 and their files there. The proven file lists for 8 rows are in `route2_files\`: 1 to 3 files
  for rows 5, 6, 7 and 13; 64 to 99 files and torch for rows 9, 10 and 14; 354 files for row 15. They were proven on Windows only.
- Rows 8, 11 and 12 should stay on this PC; the reasons are in `ROUTES_2_AND_3.md`, section 2.

## 5. What was learned

**Numbers.** Measured on this PC; Python time first, compiled second, microseconds a turn through Nodus.

| Row | On the stack | On a table's fields |
|---|---|---|
| Energy strategy | 15.4, 6.1 | 3.8, 2.0 |
| The two printer radios | 2.8 to 3.7, 0.6 | 0.5 to 0.7, 0.2 |

The inputs were drawn at random, not recorded from the house. With infinities and not-a-numbers, 24 of energy's not-a-numbers
have other bits; nothing else differed. Today's Python callables alone, a call: rows 5 to 7, 7 to 13 us; row 9, 12.9 us; row 10, 1.7 us;
row 13, 7.3 us; row 14, 973 us; row 15, 16.4 ms. So rows 14, 15 and the dyno cell are where a compile would matter most.

**Call-outs have cost more than they gave.** The only call-out library that built was a control I wrote (`saved-scratch\chip-rows-turing\control\ctl_clock.py`), one call to
`time.perf_counter`: 162,347 bytes plus 9.3 MB of Python beside it, 554 ns a call. That is larger than today's 24 KB plugin and no
faster than a Python row. "Smaller than it was" has not been met by any row.

**Small bytes rows, 2026-12-25** (`saved-scratch\chip-rows-turing\bytes`; `run.sh kept sixth` runs them again), each compiled in about 20 s:

- These compile and answer as Python does: reading bytes, `len`, new bytes built in a `bytearray`, bytes given back beside a number.
- These stop:
  - a slice returned through a called function: "owned sequence has no validated public ownership escape contract". The build
    always calls the row through a wrapper, so no row can return a slice;
  - a slice beside a number: the compiler calls the program complete but states no length or owner. The driver refuses it;
  - the row's own `bytearray` result beside a second result: ConcordanceRefusal, heap owner;
  - numpy `frombuffer` or `tobytes` on bytes: ValueError;
  - a parameter annotated `int` that is given a uint8 port: "incompatible physical call inputs". Without the annotation it works.

**Dead ends.**

- Submitting a whole large module (`fab_chips.py`) did not finish in 100 s. A one-function wrapper that imports the callable is how the
  driver does it now; the row's own Python is unchanged.
- Cutting one function out of its module (`build_row.py --def`) compiled row 4. It was counted as native for a while, wrongly.
- Matching the whole Turing commit in the cache sent all three rows back to Python after an unrelated commit.
- A wrapper generated for Windows without `NOMINMAX` fails on `max`; write `(std::numeric_limits<T>::max)()`.

**Faults found and not fixed.**

- **The dyno cell's shortcut at rest may not be live yet.** At 19:30 the house still ran the older file, without it (2.4 ms a turn instead of 2.6 us). The
  file in `nodus/module_library/source/tools/` is the new one since that evening **[checked]**. Whether a house was laid with it I do not know.
- **`nodus/module_library/source/tools/generator_engine_chip.py` is still older than `engine_toy`'s [checked]**, which holds the saved-state repair. The
  state is wider in the new one (4,100 to 4,416 doubles for the plant), so the card and the engine code must change in one lay. The
  details are in `saved-scratch\chip-rows-turing\notes\plant-engine-state-2026-12-24.md`.
- 13 other catalogue engines drift within five steps of a restore; battle damage is not in the saved state. A whole laid house,
  saved while running and reopened, was not tried.
- Lowering a module that is not on `sys.path` is not refused there. It ends in "a Ret in block entry returns none".
- A call-out to a function in one of our own plain `.py` files stops: "failed to harvest CPython module dependencies: module-unavailable".

**Tests that already failed before this lane's changes:** the `test_dynamic_byte_tensor_view.py` test named in section 2, and
`tests/test_partition_field_declaration_view.py::test_partition_view_then_complete_class_reads_the_annotation` on Turing `main`, still at `672a0eb2e` **[checked]**. It expects
a class cut down to one method to lose `__init__`; the compiler now keeps it (`8c6ae0d99`), so the test is out of date.

## 6. Next steps, in order

1. **Build the three native rows again**, before the next lay, after asking (section 7). Run the command in section 4 on `energy_strategy.pyabi` and on the two
   `fab_chips.pyabi` of the printer radios: `nodus/module_library/products/house/printer-wifi/module_library/chip.filament-printer.radio.pyrow/source/tools/`, and
   the same with `chip.printer-wifi.radio.pyrow`. About 90 s together. Do it after the last compiler change of the day, because each change to a
   compiler file that took part ends them again. Check: "result native", 0 turns apart. If a row no longer compiles, the
   compiler has gone backwards: tell the compiler lane.
2. **Retry the rows whose stop the compiler lane has worked on**, now that its work is on `main`: row 9 first, then row 8, both for the
   object repairs (`54268cc06` to `56b347ec4`). Use `--limit=240`. Its document says that no single repair is known to make a whole row
   compile: rows have several stops, one behind another, and its table "The 12 rows, and what unblocks them" ranks the
   repairs. A new stop is a useful result: write it into `turing/tools/python_rows/ROWS.md`. Later, as repairs land: row 4 for bytes passed
   through a called function; rows 5, 6 and 7 together for `run_tape`; row 10 for `*packet`; row 13 for the bytes snapshot.
3. **The dyno cell**, when its class-field repair is on `main` (section 3 says how to see it). Expect a stop at `np.frombuffer` next.
4. **Read the lay's log** after every lay: "runs as Python:" names a row whose kept build no longer holds, and the file that changed.
5. **Call-outs with bytes ports.** Read on 2026-12-25, nothing changed. **It is not a small Nodus change, so I made none.** The refusal
   at `tools/turing_row_tool_compiler.py:1377` is the first of five things in the way:
   1. **Nodus's wrapper for Fortran products is too narrow for any of the 15 rows.** `src/artifact_importer.cpp`, `generate_wrapper_source`
      (line 961) takes exactly one output, float64 ports only, no lengths, and only the stack, not a table's fields. Removing
      the refusal alone would move the stop here. This also holds for rows with no bytes at all: row 14 has one int64 input.
   2. **The buffer wrapper refuses Fortran.** The wrapper that handles bytes, other types, several outputs and tables is
      `generate_buffer_wrapper_source`. `parse_buffer_abi` (line 462) accepts only backends `c` and `llvm`, and
      `turing_product_adopter.cpp` (lines 526 and 565) sends Fortran to the narrow one.
   3. **The two call differently.** A buffer program is `void entry(void** buffers, int32_t* extents)`. A Fortran product takes each value as
      its own argument, scalars by value, as its `.api.yaml` says (`role`, `passing`, `c_type`, `extent`).
   4. **The buffer loader does not add the folders of the Fortran runtime.** The narrow wrapper does, from `runtime_dependencies`.
   5. **Turing cannot pass bytes to Python.** `src/compiler/cpython_runtime.py`, `emit_private_cpython_adapter` (line 662), takes numbers,
      handles and text (`unicode-codepoints`) as arguments, refuses any other sequence, and has no bytes result. The rows' own
      calls need both: `pcb.unpack(request)`, `fab_kpath.unpack(tape)`, `pcb.pack(...)`. This is the compiler lane's.

   Items 1 to 4 have one answer that uses what is there. In the driver, for a Python row on Fortran, write the
   existing buffer descriptor from the product's `.api.yaml`, together with a small C function of the buffer form that calls the Fortran
   entry with its arguments. Link it in through `compile_fortran_module_c_shell(native_object_sections=...)`, which exists for that. Then let
   `parse_buffer_abi` and the adopter accept `fortran` with a buffer descriptor, and carry `runtime_dependencies` across. Not
   tried; two things to check first: that the C function is exported from the library, and that Turing's Fortran emits a
   program with a bytes input at all.
   How to check: a C fixture in `tests/turing_product_adopter_test.cpp` for the importer, a driver test with a made-up artifact, and then
   one small approved compile of a float64 control with a call-out, compared by `nodus_row_build`.

   **Recommendation: do not start this yet.** In the Turing-only run, where this refusal does not apply, every call-out try of a real
   row stopped in the compiler. With items 1 to 4 done, no row would change. Start when a row's call-out try lowers.
6. **Native rows on ARM.** After asking: let `nodus_row_build` name a target (`compile_artifact` in Turing takes `build_target`; see
   `turing/examples/nodus_laws/build.py`), keep the result per target, and have the kit carry it. The comparison has to run on that machine.
7. **Decide `nodus.graph.model`.** It was never submitted. I read it on 2026-12-25: it reads JSON, trains small networks with the project's own
   tensor library until a clock says stop, and keeps everything it learned in the module global `_mind`. **Recommendation: leave it Python**
   and do not spend a compile on it. Its work is already in the tensor library, and a result that depends on the clock cannot be
   compared turn by turn, which the build step requires.

## 7. Waiting on the owner

Approved for this work, quoted in section 1: the order native, call-outs, Python (4); cached builds with the Python as authority
(5); merging the bytes ports (6). The dyno approval (7) was for one try and is used.

| Question | Recommendation |
|---|---|
| May the three native rows be built again (step 1), and rows 9 and 8 retried (step 2)? The owner's permission for short compiles was for the night of 2026-12-25 only; before it the rule was "No Turing compile without asking me" | Yes to both: one row at a time, `--limit=240`. Step 1 is needed to keep what already worked. Ask once per batch |
| Should the dyno cell be tried again? | Only after its 44 s stop and the numpy and `bytearray` stops are fixed. Then once, natively, 30 minutes at most |
| Do rows 8, 11 and 12 stay Python on this PC for good? | Yes: files on this PC, a live service with a secret, a Windows-only binary. The owner's answer so far is "for now" |
| Is it worth building call-outs with bytes (step 5)? | Not until a real row's call-out try gets through the compiler |

Always ask before: a push, a lay, a restart of the house or gateway, a build in `studio-game\build-next`, deleting anything, anything on
Oracle, a property export (it compiles the soil packing law, which is not approved). Never run Turing's interpreter lane, and
never edit generated files. The bridge's account secret is on this PC only, named by an environment variable; do not copy it.

## 8. Still running

Nothing: no process, test or remote job of this lane **[checked]**, 2026-12-25 21:26.

## 9. First message

> You take over the lane "chip-rows-turing": Nodus's Python rows and the Turing compiler. Read
> `F:\nogodsnomasters\AGENTS.md`, then in `F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\` read
> `00-coordinator.md`, `chip-rows-turing.md` and `compiler-row-gaps.md`.
>
> The owner's rules: "make sure it tries to compile the python in the turing compiler, and then tries again allowing call-outs to
> python to see if it can get smaller than it was, then if that doesn't work it stays a python call out", and "on python rows we want
> cached builds that leave the python as the informational authority".
>
> The lane before you has ended. Everything it made is on the default branches or in that crossover folder; you need none of its branches or
> folders. You sign in to SpeakToMe as operator-codex. When you have something to change, open your own checkout with
> `checkout_open`, repository `nodus` or `turing`, branch `codex/python-rows`; it starts from the default branch.
>
> Three of 15 rows have been native, but the compiler changed afterwards, so their kept builds must be made again before the next lay
> (section 6, step 1). The other 12 stop in the compiler. Do not compile anything yet. First check that nothing else is
> compiling, then ask me for step 1 and step 2 together, one row at a time, with the command in section 4.
> No push, lay, restart, build in `build-next` or deletion without asking.
