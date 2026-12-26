# chip-rows-turing: Nodus's Python rows and the Turing compiler

Crossover document for Codex, written 2026-12-25 evening (local time). Read `00-coordinator.md` beside it first.
"Checked today" is marked **[checked]**; what comes from an earlier note or another session's report is marked **[reported]**.

**In short.** Nodus is a graph runtime in C++; a *row* is one unit of work in it. Fifteen rows are ordinary Python functions
that Nodus calls through the installed Python. This lane compiles them with Turing, the project's own Python compiler.
Three of the fifteen are native and have been compared bit for bit with their Python. None works with call-outs (a compiled
library that still calls Python for some functions). Twelve stay Python, each at a known compiler stop. The build step that
tries, compares and keeps a build is merged and works. The rest waits on the compiler, which is another lane
(`compiler-row-gaps.md`, branch `claude/row-compiler-gaps`).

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

A *lay* is the build that writes the house (the public game's world) as a Nodus canvas file.

### What done looks like

Every row has a kept result that is current. A row is native, or uses call-outs, when that build answers as the `.py` does and
is no slower; otherwise it is Python with the one construct that stopped it written down. No lay waits for a compile, and
the `.py` stays the only thing anyone edits.

## 2. State

| Part | State | How far, and where |
|---|---|---|
| All 15 rows submitted, native then call-outs | done | Run 2026-12-25; record in `turing/tools/python_rows/ROWS.md`, Turing `fd1af59bd` and `9b986b8bb` |
| 3 rows native and compared | done | Built and compared in the main checkout [reported]; the two printer radios are loaded in the running house **[checked]** |
| 12 rows stay Python | known stops | Section 3. They wait for the compiler lane |
| Build step (`nodus_row_build <row>.pyabi`) and the lay's target "best" | done, merged | Nodus `94f73c4`, `2ad59eb`; merged as `bb886a0` [reported] |
| Cache by the compiler files that took part | done, merged | Nodus `1c20899`; merged as `be1845643` [reported] |
| Bytes ports in the build step | done, merged | Nodus `94522089b`; merged as `abf4738f`, which is on `origin/claude/next-lay-together` **[checked]** |
| Call-outs take Python's lock | done, merged | Turing `19f2d2d2f`; merged as `811b91995` |
| Call-out results used in a row | **not done** | No row builds one, and Nodus could not load it for a real row. Section 6, step 4 |
| Call-outs with bytes ports | **not done** | Read only. Not a small Nodus change; section 6, step 4 |
| Dyno cell | tried once, stays Python | Stopped in the compiler after 44 s. Section 3 |
| Three libraries on Linux ARM | run on Oracle, passed [reported] | As libraries called from a Python script, **not** as rows of a running Nodus. Section 4 |
| ARM builds from `nodus_row_build` | **not started** | It builds for this PC only. Section 6, step 5 |
| Files each uncompiled row needs (the second route) | done for 8 rows | Proven by running; `turing/tools/python_rows/route2_files/`. Not run for the 3 rows that cannot leave this PC |
| Pulling the repositories (the third route) | proposal only | `turing/tools/python_rows/ROUTES_2_AND_3.md` |
| Plant engine's saved state | done, merged | Workspace `677d20c4a` on `claude/next-lay-together`. The Nodus copy of the chip is still the old one. Section 5 |
| Dyno cell at rest gives its last answer back | committed, **not live** | Workspace `a4e7ce7`. The running house uses the older file. Section 5 |
| `struct`, `frombuffer`, `tobytes` in the compiler | handed over, not mine | `compiler-row-gaps.md` |
| `tests/test_dynamic_byte_tensor_view.py::test_public_octets_same_dtype_uses_proved_dynamic_sequence_view` | not repaired | Out of date in two ways; also failed on Turing main `8296a50a9` |

## 3. The 15 rows

**Compiler positions** are at Turing `31ae61d5f`, where the run was made; the files are `src/compiler/glsl_deployment_strategy.py` (G),
`src/compiler/fortran_c_shell.py` (F) and `src/common/tensors/topological_reducer.py` (T). **Python lines** are in the row's
own `.py` unless another file is named. "Leaving" keeps as Python every call that leaves the row's module; "direct" keeps
every call the row's own function makes. In "Today", *in the house* means the row's library was loaded in the running house
(process 648) when I looked; *not in the house* means the running canvas does not name it **[checked]**.

| # | Row (`TOOL_ID`) and callable | What it does | Today | Native stop | Call-outs tried | Waits for |
|---|---|---|---|---|---|---|
| 1 | `chip.energy_controller.server.strategy_card.strategy`, `energy_strategy.strategy` | Decides each tick whether the city, the plant beside it, or the plant alone carries the estate | **native**, kept; not in the house | none; 38 to 47 s | not needed | nothing |
| 2 | `chip.filament-printer.radio`, `fab_chips.printer_wifi_frame` | Passes a print order across the filament printer's radio link | **native**, in the house | none; 17 to 24 s | not needed | nothing |
| 3 | `chip.printer-wifi.radio`, `fab_chips.printer_wifi_frame` | The same, on the sending side | **native**, in the house | none; 17 to 24 s | not needed | nothing |
| 4 | `chip.office-paper-wifi.radio`, `fab_chips.printer_wifi_frame` | The same for the office laser printer, with a bytes port | Python, in the house | 21 s, line 725 `return request`: final concordance refuses 3 findings on the bytes argument (type alternatives left on it). F:73168 | Nothing to leave: it calls nothing | Bytes argument passed through a called function. Cheapest to retry |
| 5 | `chip.sheet-brake.motion`, `fab_chips.sheet_cycle` | Steps the sheet-metal brake along its motion tape | Python, in the house | 79 s: `run_tape` returns different collections in return slot 0: line 519 returns `base`, lines 547-548 return `pos`. G:2583 | Yes. Leaving: the same. Direct: an indexed call-out result has no class (value 119), G:6131 | Two different lists returned from one place |
| 6 | `chip.sheet-cutter.motion`, `fab_chips.sheet_cutter_cycle` | The same for the sheet cutter, with tool changes | Python, in the house | 109 s: the same as 5 | Yes. Leaving: the same. Direct: final concordance refuses 12 findings (type tags of the call-out arguments), F:73168 | The same as 5 |
| 7 | `chip.filament-printer.motion`, `fab_chips.printer_cycle` | The same for the filament printer, with filament use | Python, in the house | 120 s: the same as 5 | Yes. Leaving: the same. Direct: input `cost` has no settled dtype, G:9511 | The same as 5 |
| 8 | `chip.server.panel_order`, `fab_chips.fabricator_pickup_row` | The Fabricator server: takes orders, runs jobs, hands out finished pieces. Reads and writes files | Python, in the house | 76 s: `incoming.files` read after a call that may store into it (`record_stored_by_call`), `engine_toy/server_os.py:541`. T:13519 | Yes. Leaving: bytes snapshot requires independent storage, F:24979. Direct: an indexed value in `pack` (line 141) has no dtype, G:9511 | Field reads after a storing call. `56b347ec4` works on this. It does file work: recommended to stay Python |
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

All stops were measured before `94522089b` and before the compiler branch's later commits. No row was submitted to
`claude/row-compiler-gaps`, so "works on this" above is read from its commit messages, not tried. Each of those commits has a
known fault (`compiler-row-gaps.md`, section 2).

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
- **The tests:** `tests/test_two_partition_field_declaration_views.py`, commit `584fa5445` on Turing branch `claude/class-field-two-views`, cut from
  `main`. Tests only. **It is marked so that `main` stays clean with it, and is safe to merge now:** 5 pass, and the 6 that show the two causes
  are strict expected failures (pytest `xfail`), which do not count as failed. When the rule is repaired those 6 are reported as failed
  until their `@UNREPAIRED` marks are taken off, so the repair and the removal belong in one commit. At the time of writing it was
  handed to the main session to merge; `git branch --contains 584fa5445` shows whether it is on `main`.
- `claude/row-compiler-gaps` at `56b347ec4` has changed that function, but not this rule **[checked]**, so expect the same stop there.
- Behind it are at least two more: the cell reads its state with `np.frombuffer(bytes(...))` and returns three `tobytes()` results.
- Both call-out tries were refused at once, as for every bytes row.
- **How long a full compile takes is not known.** This try ended after 44 s, and row 15, which uses the same engine code, had
  lowered nothing after 240 s.

## 4. How to work here

### Where things are

| What | Path |
|---|---|
| Nodus branch `claude/python-row-order`, head `94522089b`, clean, all merged | `F:\nogodsnomasters\srv\state\content\checkouts\17\nodus\claude__python-row-order` |
| Turing branch `python-rows-compiled`, head `9b986b8bb`, clean, all merged | `F:\nogodsnomasters\srv\state\content\checkouts\17\turing\python-rows-compiled` |
| Main Nodus checkout, on `claude/next-lay-together` | `F:\nogodsnomasters\nodus` |
| Main Turing checkout, on `main` | `F:\nogodsnomasters\turing` |
| Compiler lane's checkout, **with uncommitted edits of another session** | `F:\nogodsnomasters\srv\state\content\checkouts\17\turing\claude__row-compiler-gaps` |
| Kept results, one set per Nodus checkout (not in Git) | `F:\nogodsnomasters\nodus\module_library\products\python_rows\products\<row>\<time>-<try>\result.txt` |
| The row table, repros, tools | `turing\tools\python_rows\` (`README.md` lists them) |
| My scratch: a private build of the tools and the small bytes rows | `F:\scratch\python-rows\` |
| Copies of the scratch worth keeping: build scripts, run records, the dyno log | `saved-scratch\chip-rows-turing\` beside this file |
| Notes | `C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41\python-rows-*.md` |
| The report of 2026-12-24 | `engine_toy\bulletin\continuations-2026-12-24\chip-rows-turing.md`. Older than this one; its table of rows is out of date |

**These checkout folders are ours, not yours.** Codex signs in as operator-codex and cannot use them or a `claude/...` branch directly. Open
your own with `checkout_open`, branch `codex/python-rows`, in Nodus and in Turing (see `00-coordinator.md`, section 3). Nothing of this lane
needs merging into them: it is all on the default branches already, apart from the test in section 3 (`584fa5445`), which the main session
merges. Look in our folders only for the kept results and records; there are no uncommitted changes in mine.

`C:\dev\Powershell` is a link to `F:\nogodsnomasters`. Everything on both my branches is safe to merge and is merged. Do not
merge `claude/row-compiler-gaps` from this lane. Git in a checkout needs `-c safe.directory='*'`.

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
- `--limit=<seconds>` is for each try. `--repo=<Nodus folder>` keeps the result in that checkout.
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
from a Turing checkout; `saved-scratch\chip-rows-turing\rows.sh` holds the exact arguments for each of the 15.

### Tests

Python is the system 3.11 at `C:\Users\alber\AppData\Local\Programs\Python\Python311\python.exe`, not `turing\.venv`. No pip installs.

| Test | Where to run it | Last result |
|---|---|---|
| `python -m pytest -q tests/test_turing_row_tool_compiler.py` | Nodus checkout | 35 passed, 4 skipped, 2026-12-25 |
| `python_row_results_test`, `python_row_tool_test`, `turing_product_adopter_test` (CMake target `test_turing_product_adopter`) | build folder, `Release` | passed in my scratch build, 2026-12-25 |
| `python_row_workflow_test` | the same | **not run by me**. The main session said it would; I have not seen the result. It compiles a small row through the old C route (`tools.compile_project_catalogue`). Such a compile, left from a run started 19:02 on 2026-12-25, was stuck: section 8 |
| `python -m pytest -q tests/test_cpython_runtime.py` | Turing checkout | 14 passed, 2026-12-25 |
| `python -m pytest -q tests/test_python_row_scalar_ports.py` | Turing checkout | 6 passed, 2026-12-24. It compiles |

To rebuild the tools through CMake: targets `nodus_row_build` and the tests above in `studio-game\build-next`. That folder's programs
are used by the running house, so its builds belong to the coordinator. My way around it was `build.ps1` to `build4.ps1` in
the saved scratch: they compile only the changed files and link against the finished libraries, into `F:\scratch`.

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

**Call-outs have cost more than they gave.** The only call-out library that built was a control I wrote, one call to
`time.perf_counter`: 162,347 bytes plus 9.3 MB of Python beside it, 554 ns a call. That is larger than today's 24 KB plugin and no
faster than a Python row. "Smaller than it was" has not been met by any row.

**Small bytes rows, 2026-12-25** (`saved-scratch\chip-rows-turing\bytes`), each compiled in about 20 s:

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

- **The running house uses an older dyno cell file.** `nodus/module_library/source/tools/dyno_cell_chip.py` (08:04) lacks the shortcut that gives
  the last answer back when the cell is at rest; `engine_toy/dyno_cell_chip.py` (17:20) has it, measured at 2.6 us instead of 2.4 ms.
  The loaded library names the older file **[checked]**. A lay should bring the new one; I did not check that it does.
- `nodus/module_library/source/tools/generator_engine_chip.py` is also older than `engine_toy`'s, which holds the saved-state repair. The
  state is wider in the new one (4,100 to 4,416 doubles for the plant), so the card and the engine code must change in one lay.
- 13 other catalogue engines drift within five steps of a restore; battle damage is not in the saved state. A whole laid house,
  saved while running and reopened, was not tried.
- Lowering a module that is not on `sys.path` is not refused there. It ends in "a Ret in block entry returns none".
- A call-out to a function in one of our own plain `.py` files stops: "failed to harvest CPython module dependencies: module-unavailable".

**Tests that already failed before this lane's changes:** the `test_dynamic_byte_tensor_view.py` test named in section 2, and
`tests/test_partition_field_declaration_view.py::test_partition_view_then_complete_class_reads_the_annotation` on Turing `main` `785f14616` **[checked]**. It expects
a class cut down to one method to lose `__init__`; the compiler now keeps it (`8c6ae0d99`), so the test is out of date.

## 6. Next steps, in order

1. **Wait for the compiler lane, then retry only the row a fix covers.** Its document says today that **no commit on its branch is
   safe to merge yet**, and that no single repair is known to make a whole row compile: rows have several stops, one behind
   another. Its table "The 12 rows, and what unblocks them" ranks the repairs. Ask for the approval in section 7 first. When
   `claude/row-compiler-gaps` reports a commit as safe and it is on Turing `main`:
   rows 9 and 8 for the object repairs (`54268cc06` to `56b347ec4`); row 4 for bytes passed through a called function; rows 5, 6 and 7 together
   for `run_tape`; row 10 for `*packet`; row 13 for the bytes snapshot. Run the command in section 4 with `--limit=240`. Check: "result
   native" and 0 turns apart, or a new stop. Write the new stop into `turing/tools/python_rows/ROWS.md`.
2. **The dyno cell's stop: the test is written, the repair is the compiler lane's** (section 3, `584fa5445`). Check a repair with
   `python -m pytest -q tests/test_two_partition_field_declaration_views.py`: about 25 s, no compile. With the marks removed all 11 must pass; two
   different annotations for one field must still disagree.
3. **Rebuild the three native rows after any lay that changes the compiler or their files**, if the lay's log says "runs as Python:".
4. **Call-outs with bytes ports.** Read on 2026-12-25, nothing changed. **It is not a small Nodus change, so I made none.** The refusal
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
5. **Native rows on ARM.** After asking: let `nodus_row_build` name a target (`compile_artifact` in Turing takes `build_target`; see
   `turing/examples/nodus_laws/build.py`), keep the result per target, and have the kit carry it. The comparison has to run on that machine.
6. **Decide `nodus.graph.model`.** It was never submitted. I read it on 2026-12-25: it reads JSON, trains small networks with the project's own
   tensor library until a clock says stop, and keeps everything it learned in the module global `_mind`. **Recommendation: leave it Python**
   and do not spend a compile on it. Its work is already in the tensor library, and a result that depends on the clock cannot be
   compared turn by turn, which the build step requires.

## 7. Waiting on the owner

Approved for this work, quoted in section 1: the order native, call-outs, Python (4); cached builds with the Python as authority
(5); merging the bytes ports (6). The dyno approval (7) was for one try and is used.

| Question | Recommendation |
|---|---|
| May a row be compiled again after tonight? The permission of 2026-12-25 was for that night; before it the rule was "No Turing compile without asking me" | Yes, one row at a time, `--limit=240`, when a safe compiler commit covers its stop. Ask once per batch |
| Should the dyno cell be tried again? | Only after its 44 s stop and the numpy and `bytearray` stops are fixed. Then once, natively, 30 minutes at most |
| Do rows 8, 11 and 12 stay Python on this PC for good? | Yes: files on this PC, a live service with a secret, a Windows-only binary. The owner's answer so far is "for now" |
| Is it worth building call-outs with bytes (step 4)? | Not until a real row's call-out try gets through the compiler |

Always ask before: a push, a lay, a restart of the house or gateway, a build in `studio-game\build-next`, deleting anything, anything on
Oracle, a property export (it compiles the soil packing law, which is not approved). Never run Turing's interpreter lane, and
never edit generated files. The bridge's account secret is on this PC only, named by an environment variable; do not copy it.

## 8. Still running

Nothing. I started no process, test or remote job that is still going **[checked]**. One process of another session
was still there at 20:38: 17592, a Turing compile left from a `python_row_workflow_test` run started 19:02. Its parent is gone, and it had used 54 s of
processor time in 95 minutes and none while I watched. `Get-Process` does not list it; `Get-CimInstance Win32_Process` does. I did not stop it. The house (`frontend_shell.exe`, process 648) is not mine.

Nothing of mine needs cleaning up in the repositories. `F:\scratch\python-rows` (92 MB) and the kept results in my Nodus checkout
(`module_library\products\python_rows`, 372 MB) can go when the owner agrees; the main checkout has its own results.

## 9. First message

> You take over the lane "chip-rows-turing": Nodus's Python rows and the Turing compiler. Read
> `F:\nogodsnomasters\AGENTS.md`, then in `F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\` read
> `00-coordinator.md`, `chip-rows-turing.md` and `compiler-row-gaps.md`.
>
> The owner's rules: "make sure it tries to compile the python in the turing compiler, and then tries again allowing call-outs to
> python to see if it can get smaller than it was, then if that doesn't work it stays a python call out", and "on python rows we want
> cached builds that leave the python as the informational authority".
>
> You sign in to SpeakToMe as operator-codex, so do not work in the folders under `checkouts\17` or on `claude/...` branches. When you
> have something to change, open your own checkout: `checkout_open` with the repository (`nodus` or `turing`) and branch `codex/python-rows`.
> Nothing of the earlier lane needs merging into it; its work is already on the default branches.
>
> Three of 15 rows are native; 12 wait for compiler fixes that belong to the lane `compiler-row-gaps`. Do not compile anything yet. First
> tell me which rows a safe compiler commit now covers, and ask before retrying them, one at a time, with the command in section 4.
> No push, lay, restart, build in `build-next` or deletion without asking.
