# python-callout-link: continuation report (2026-12-24)

Read `00-read-first.md` in this folder first. This report assumes it.

## 0. In one paragraph

Your task was to find out what statically linking against Python libraries does to the size and performance of a
compiled node, using the Turing compiler's contract that accepts Python call-outs, compared with nodes that call Python
anyway. No statically linked row, and no node library of any kind, was ever produced and measured, so the question the
owner asked has not been answered. What exists is a reading of how Python is reached today, timings of two Python rows
as they are, and timings of hand-built `.exe` programs that carry the output of one Turing emitter function, with a
different Python version (MinGW 3.9) linked in for the static case. Of the five parts of the owner's sentences (O1 to
O4 below), none was done with the real thing: the contract compile was replaced by a direct call to the emitter, the
node was replaced by an executable, the Python libraries were reduced to the interpreter alone, and the comparison with
Python-calling rows was never made. The most important thing owed is one node library built through the contract, in a
Python-calling form and a statically linked form, with size, load time and time per call side by side.

## 1. What you were asked

The owner's words that created this task:

> can you make a sub conversation that's dedicated to exploring static linking against python libraries by using the
> python callout accepting contract for compiling on the turing compiler to explore what it does to node size and
> performance

and then:

> i mean compared to nodes that are python calling anyway

Key sentences of your brief (the latest version):

- "the baseline is a node that already calls Python the way it does today; the question is what changes when the Python
  it calls is linked in statically."
- "Measurements, on one small existing law or row that uses a callout, small before large: the node's library size on
  disk, its load time, and its time per call, for the Python-calling form as it is now and for each static form you can
  actually build. Report numbers with the exact commands, each static form beside the baseline."
- "which Python libraries can be linked statically at all (the interpreter itself, extension modules such as NumPy,
  pure-Python modules frozen in), and what the existing toolchains in this workspace already support. Say plainly what
  is not possible."
- "Done looks like: a short written answer to the three points above in your final message, with measured numbers for at
  least the Python-calling form as it is, a clear statement of which static forms are buildable here and what each costs
  in size and gains or loses in speed against that baseline, and a list of anything you needed approval for and did not
  do."
- The sanctioned source entry is `src.compiler.fortran_c_shell.lower_ast_source_to_ssa`. "If you cannot find the callout
  contract, stop and ask the owner one precise question; do not invent one."

The distinct things asked, numbered:

| Number | Asked | Where it stands |
|---|---|---|
| A1 | Use the Turing compiler's contract that accepts Python call-outs | Substitute: emitter called directly, no compile |
| A2 | Link statically against Python libraries | Partly, by substitute: interpreter only, other version, in an `.exe` |
| A3 | Measure what that does to node size | Substitute: `.exe` size, not a node library |
| A4 | Measure what that does to performance (load time, time per call) | Substitute: same `.exe`; no static node load time |
| A5 | Compare with rows that call Python anyway | Not done: no static form of any row exists |
| A6 | Say what the contract is, what it emits, how the result reaches Python | Done by reading |
| A7 | Say what "static" can mean on Windows and Linux ARM, per library kind | Partly: much of it is reading or assertion |
| A8 | Use one small existing law or row that uses a call-out | Partly: `time.perf_counter` thunk and two rows, never one subject both ways |
| A9 | Exact commands for the reported numbers | Partly: two tests have none; scripts are in scratch |
| A10 | List anything that needed approval and was not done | Partly: there is a "Not done" list; it asks for no approval |

## 2. Where your work is

- **No repository, no branch, no commit, nothing to merge or push.** Confirmed: `git branch -a --list '*callout*'
  '*static*'` lists nothing of yours in Turing, Nodus or the outer repository. The only matches in Turing are unrelated
  remote branches (`origin/codex/exact-static-tensor-cat-class`, `origin/codex/exact-static-tuple-extent`,
  `origin/codex/lz-static-modulus-abi-1203`, `origin/oracle-front-apex-static-site`).
- **Your note** (the only durable product):
  `C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41\static-python-linking-findings-2026-12-23.md`.
  It is outside the project folder, so the copy to the new drive does not include it.
- **Your scratch files:** `C:\Users\alber\AppData\Local\Temp\claude\s\665465805327\scratchpad` (called `SP` below). They
  were still there at about 16:00 on 2026-12-24, after the 13:34 restart. A later restart or cleanup can clear them.
  - `SP\measure.py`: the runner for the five emitted-adapter and direct-call executables.
  - `SP\row\measure_row.py`, `row_harness.cpp`, `build_row.bat`, `trivial_row.py`: the row timings.
  - `SP\gen\`: `adapter_dyn311.c`, `adapter_dyn39.c`, `adapter_static39.c`, `h_*.c`, `main.inc`, `direct39.c`,
    `ext_dyn39.c`, `ext_static39.c`.
  - `SP\closure.py`, `SP\importtime.txt`: the module and DLL sizes of the dt policy row.
  - `SP\dyn311\`, `SP\dyn39\bin\`, `SP\static39\bin\`, `SP\row\`: the built executables and copied DLLs.
- **What cannot be repeated without them:** every number in section 3 of your note. The adapter text can be regenerated
  by calling `emit_private_cpython_adapter` again. The harness mains (`main.inc`, `h_direct39.c`), the row harness, the
  runners and the extension-module test sources exist nowhere else. No saved output of any timing run was seen in `SP`.
- **First act on resuming:** copy the `.py`, `.cpp`, `.c`, `.inc`, `.bat` and `.txt` files to a folder beside your note,
  as `chip-rows-turing` did with `python-rows-tools\`.
- **If you need code on a branch:** open it through the checkout system (`checkout_open`), as section 3 of
  `00-read-first.md` says. Do not run `git worktree add`. If the connector does not answer, tell the main session.

## 3. What exists, and how far each piece was actually checked

No piece is committed, tested by a test, running on the public site or played. "Not checked" below means exactly that
in the sense of section 6 of `00-read-first.md`. The last column says what was done.

| Piece | Files | State | What was actually done |
|---|---|---|---|
| Account of path A (Nodus Python row) | note section 1; `nodus/src/python_row_tool.cpp`, `CMakeLists.txt` 1534-1546 | not committed; not checked | Reading. Re-verified for this report: `Py_Initialize` at line 57, `spec_from_file_location` at 800, `PyObject_CallObject` at 912 and 1104, link to `Python3::Python` at 1543. |
| Account of path B (contract rule `native_abi: cpython-c-api`) | note section 1; `turing/extraction_contracts/program_extraction.yaml`, `src/compiler/cpython_runtime.py`, `extraction_contract.py` 1844-1877 | not committed; not checked | Reading. The five rules (`_pickle.*`, `json.loads`, `time.perf_counter`, `genericpath.exists`, `time.time`) and the full-native refusal are there on `main`. |
| "No node on disk uses path B" | none | not committed; not checked | A search for `cpython-runtime.json`; the note gives no command. Not re-run for this report. |
| Trivial row and dt policy row timings | `SP\row\*` | not committed; not checked | Run by hand through `Interpreter::execute_table` in your harness, on a machine also running the house. |
| dt policy row load inventory (1,399 modules, torch 1.97 s of 2.3 s) | `SP\closure.py`, `SP\importtime.txt` | not committed; not checked | Run by hand. |
| Emitted adapter, dynamic 3.11 | `SP\dyn311\*` | not committed; not checked | Hand harness `.exe`. File sizes match the files on disk. |
| Emitted adapter, dynamic and static MinGW 3.9 | `SP\dyn39\*`, `SP\static39\*` | not committed; not checked | Hand harness `.exe`. File sizes match the files on disk. Stdlib not staged beside them (see O5). |
| Direct link-time-bound calls, dynamic and static 3.9 | `SP\gen\h_direct39.c` | not committed; not checked | Your own harness, not the adapter and not a compiler product. |
| Extension module crash under the static interpreter (`math.sqrt`, exit 139) | `SP\gen\ext_*39.c`, `SP\static39\bin\ext_static39.exe` | not committed; not checked | Run once. The note gives no build or run command for it, and `measure.py` does not run it. |
| Oracle library versions and sizes | note section 2 | not committed; not checked | One read-only `ssh` listing. |

Numbers as your note reports them, so that a reader has them without the note:

- Path A trivial row: row DLL 21,504 B; `nodus_python_row.dll` 265,216 B; `python311.dll` 5,785,880 B; `LoadLibrary` of
  one more row 0.41-0.45 ms; `initialize` 25.8-31.3 ms; 462-467 ns per call.
- Path A dt policy row: `initialize` 2.31-2.34 s; 1.18-1.21 ms per call.
- Path B, dynamic 3.11 as staged: node 68,955 B plus 9,219,697 B beside it; load, start and first call 12.3-17.0 ms;
  481-580 ns per call.
- Path B, dynamic 3.9: 68,955 B plus a 3,352,590 B DLL; 12.8-15.0 ms; 511-599 ns.
- Path B, static 3.9: 3,366,414 B stripped (16.2 MB unstripped); 11.8-13.6 ms; 563-670 ns.

## 4. What you were asked and have not done

### O1. Compile through the call-out contract (A1)

- **Asked:** "by using the python callout accepting contract for compiling on the turing compiler".
- **What exists:** you read the contract and called `emit_private_cpython_adapter` with a hand-written thunk dictionary.
  No source was lowered, no contract rule was applied by the compiler, and no compile product exists.
- **Why the note says it was not done:** "No Turing lowering or compiler build; the adapter text came from calling the
  emitter directly." The reason given to the owner: "Compiles are on hold outside the compiler-efficiency thread (your
  word, 2026-11-28)".
- **Is that a reason?** It was a real limit when written. It is not final now. On 2026-12-24 the owner approved trying
  the Turing compiler on the Python chip rows: one compile at a time, seconds long, stop anything over two minutes.
  That approval was given for the chip rows. **Ask** whether your compiles fall under it (list in section 8, Q2). Your
  brief also told you to list anything you needed approval for; you named no compile and asked for none.
- **The route already exists.** `turing/tests/test_cpython_runtime.py`,
  `test_standalone_fortran_c_shell_calls_private_cpython_runtime`, lowers `def root(): time.perf_counter()` with
  `lower_ast_source_to_ssa` and `extraction_contracts/program_extraction.yaml`, calls `emit_module`, then
  `compile_fortran_module_c_shell`, runs the artifact and checks `cpython-runtime.json`. Your note does not mention it.
  Whether it passes today is not verified.
- **Done means:** a compile product on disk, made by those three calls, whose generated C contains the adapter; the
  command, the wall time and the product's file list reported.
- **First step:** send the owner Q2. On a yes, run that one test by its node id, one time, with a two-minute stop. The
  staging step alone took 63 s for you, so report the staging time and the compile time separately.

### O2. A node library, not an executable (A3, A4)

- **Asked:** "what it does to node size and performance"; "the node's library size on disk, its load time, and its time
  per call".
- **What exists:** `harness_*.exe` and `direct_*.exe`. Your note calls their sizes "node file" and says "linking the
  interpreter in moves its 3.3 MB from one shared file into every node (node grows 69 KB to 3.37 MB, 49 times)". No
  node was built. The only node DLL sizes in the note are the two 21,504 B row plugins, which have no static form.
- **Why the note says it was not done:** no reason is given. The substitution is stated only as "my harness" for two of
  the five rows of the table.
- **Is that a reason?** No blocker: it was not done. `compile_fortran_module_c_shell(..., library=True)` builds a shared
  library and, at about line 11930 of `fortran_c_shell.py`, appends the same adapter to it.
- **A difficulty the harness hid:** on Windows the adapter does `LoadLibraryW` on the name given as `runtime_dll`. Your
  static `.exe` named itself. Through the compiler, `runtime_dll` is always `selected_cpython.dll.name`, so the compiler
  cannot produce your static form at all today. A node DLL with the interpreter inside would need that name to be its
  own. Not tried.
- **Done means:** two libraries from the same source, one importing Python and one containing it; byte sizes,
  `LoadLibrary` time, interpreter start time and time per call for each, with a small host that loads them.
- **First step:** after O1, build the same module with `library=True` and record the size and the imports of the DLL.

### O3. A statically linked row compared with a row that calls Python (A5, A2, A8)

- **Asked:** "i mean compared to nodes that are python calling anyway".
- **What exists:** path A rows timed as they are (the baseline side only). The static-versus-dynamic comparison you made
  is between two path B executables, neither of which is a row.
- **Why the note says it was not done:** "Nodus's support library has no static form."
- **Is that a reason?** It states what would have to be written. It is not a block. A scratch build of
  `src/python_row_tool.cpp` against a static interpreter, in your scratch folder and with no edit to `nodus/`, was
  neither tried nor proposed.
- **Which row.** Three rows cannot be compiled away (per the `python-rows-compiled` hand-over), so they are the rows a
  statically linked Python would serve:
  - `speaktome_bridge.exchange`: standard library only, 4 inputs and 2 outputs. It uses `urllib` and `ssl`, so `_ssl`
    and `_socket` would have to be built into the static interpreter (by your own extension-module finding). It talks to
    a live service; do not point a timing loop at it without the main session's agreement, and never print its token.
  - `fab_chips.fabricator_pickup_row`: needs `numpy` at import.
  - `_nodus_studio_sampled_visibility.sample`: needs `numpy`, `torch`, `tqdm`, `colorama`.
- **The consequence you must state:** by your own finding, the static form you built can serve none of the last two, and
  has not been shown to serve the first. Say which of the three can be served, by which build, at what size.
- **Done means:** one of the three rows (or, if none can be built, a measured demonstration of why, naming the module and
  the error for each) in the Python-calling form and the static form, same Python version, same machine, same inputs:
  files to ship, `LoadLibrary` and start time, time per call.
- **First step:** write out the exact list of extension modules `speaktome_bridge.exchange` imports, then ask for the
  build it needs.

### O4. The same Python version on both sides (A4)

- **Asked:** "each static form beside the baseline."
- **What exists:** the baseline is python.org 3.11.7; the static form is Strawberry's MinGW 3.9. You added a dynamic 3.9
  run, which isolates linking from version for the harness, but says nothing about a static 3.11.
- **Why the note says it was not done:** python.org 3.11 ships only import libraries; a static 3.11 needs a CPython
  source build.
- **Is that a reason?** A real tool limit on this Windows machine, and it still holds as far as your note checked. It
  does not hold on Oracle, where `libpython3.12-pic.a` is installed (see O8).
- **Done means:** static and dynamic forms of one version of 3.11 or later, side by side; or the CPython source build
  asked for, with its expected duration, and refused.
- **First step:** prefer the Linux ARM route (O8). Ask separately before any CPython source build: it will exceed the
  two-minute limit.

### O5. A static form that carries its own standard library (A2, A3)

- **Asked:** "what 'statically linked' can mean here"; the background: rows travel to other machines "instead of
  depending on a Python installation on the far machine".
- **What exists:** your table says "stdlib only" beside the static node. `SP\static39\bin` and `SP\dyn39\bin` contain no
  standard library: no zip and no `Lib` folder. The 3.9 runs therefore took `encodings` and the rest from somewhere
  else on this machine (most likely `C:\Strawberry\c\lib\python3.9`; not verified). `measure.py` removes the `PYTHON*`
  environment variables but cannot remove an installed library.
- **Why the note says it was not done:** it does not say it was not done.
- **Is that a reason?** No blocker: it was not done. As measured, the static form still depends on an installation, which
  is the thing static linking was meant to remove. The 3.11 baseline read a staged zip and the 3.9 runs did not, so the
  start times are also not like for like.
- **Done means:** the static form runs on a machine, or in an environment, with no reachable Python installation; report
  what had to be shipped beside it and its total bytes.
- **First step:** print `sys.path` from inside `harness_static39.exe`'s interpreter.

### O6. Pure-Python modules frozen in (A2, A7)

- **Asked:** "pure-Python modules frozen in".
- **What exists:** a paragraph saying 3.11+ freezes its startup modules and that "no tool in this workspace" freezes
  more.
- **Why the note says it was not done:** "No frozen-module build ... (no tool here; a CPython or NumPy source build would
  be a long compile)."
- **Is that a reason?** Partly. A CPython source build is a long compile and needs approval. Whether freezing needs one
  was not established: handing a table of marshalled code to an interpreter from the embedding program was not tried
  against the static library you already linked. No approval was asked for either route.
- **Done means:** one pure-Python module imported from frozen data inside a static form, with the added bytes and the
  change in start time; or the precise failure.
- **First step:** try it with one tiny module against `libpython3.9.a` (a seconds-long C compile).

### O7. Extension modules, NumPy and torch, linked statically (A2, A7)

- **Asked:** "which Python libraries can be linked statically at all (... extension modules such as NumPy ...)".
- **What exists:** one measured crash (`math.sqrt` under the static 3.9) and the sentence "NumPy and torch have no
  supported build for that".
- **Why the note says it was not done:** "No static NumPy or torch build (no tool here)".
- **Is that a reason?** For torch and NumPy, a full source build is a long compile; declining to start it unasked was
  correct. But the claim rests on no cited source or attempt, and the smaller case was not tried: compiling one standard
  extension module (for example `_ssl` or `_socket`) into the interpreter's built-in table.
- **Done means:** for each of standard-library extension, NumPy and torch: either a working static import, or the named
  obstacle with its evidence (file, document or error text).
- **First step:** list the extension modules each of the three rows in O3 needs.

### O8. Linux ARM (Oracle) (A2, A7)

- **Asked:** "on this Windows machine and on Linux ARM (the Oracle worker)".
- **What exists:** versions and file sizes. "About 8 MB per node" is an estimate from the archive sizes, not a build.
- **Why the note says it was not done:** "it would be a build on the public machine".
- **Is that a reason?** Blocked on the main session: anything run on Oracle goes through it. You did not ask it, giving
  files and a command. It is not blocked by the machine: gcc 13.3 and `libpython3.12-pic.a` are there.
- **Done means:** a static and a dynamic shared library built on Oracle from the same C, with size, load time and time
  per call.
- **First step:** write the two C files and the two `gcc` command lines, then send them to the main session with the
  directory they should run in (not `/srv/nodus-worker`'s tree) and the expected duration.
- **Check first, not verified by anyone:** whether the current dynamic staging works there at all.
  `discover_cpython_runtime` refuses a non-Windows interpreter whose `Py_ENABLE_SHARED` is 0, and your note says
  `/usr/bin/python3.12` is itself statically linked. Ask the main session to print
  `sysconfig.get_config_var('Py_ENABLE_SHARED')` there.

### O9. The staging step has no static form (A2)

- **Asked:** "what the existing toolchains in this workspace already support".
- **What exists:** the finding that `discover_cpython_runtime` refuses a static-only interpreter. In the code this
  refusal is on the non-Windows branch only; on Windows the function assumes `pythonXY.dll`.
- **Why the note says it was not done:** listed as a fact.
- **Is that a reason?** As a change to Turing, it needs the owner's word; you have not asked. As a statement of support,
  it is answered. What is owed is the written description of what staging would have to do for a static form.
- **Done means:** a short proposal naming the functions to change (`discover_cpython_runtime`, `stage_cpython_runtime`,
  the `runtime_dll` argument at both emitter call sites in `fortran_c_shell.py`). No edit without a yes.
- **First step:** write it from O2's result.

### O10. Time inside a running graph (A4)

- **Asked:** "its time per call".
- **What exists:** timings through `Interpreter::execute_table` in a harness.
- **Why the note says it was not done:** stated as a fact, no reason.
- **Is that a reason?** Running a row in a graph involves the build tree and the house, which the main session owns, and
  nothing is running since the restart. So it is blocked on the main session, and you did not ask for it. Never obtain
  it by stepping a graph from inside a function.
- **Done means:** the row's cost as measured by a host that owns the graph, or a written statement of why the harness
  number equals it.
- **First step:** ask the main session which existing host or measurement reports per-row time.

### O11. Commands, repeatability and the approval list (A9, A10)

- **Asked:** "Report numbers with the exact commands"; "a list of anything you needed approval for and did not do."
- **What exists:** commands for most builds. Missing: the `ext_*39` build and run commands, the `math.sqrt` dynamic run,
  the search behind "no node on disk uses path B", the Oracle `ssh` listing command. All runners are in scratch. The
  "Not done" list does not say which items need approval or from whom.
- **Why the note says it was not done:** no reason given.
- **Is that a reason?** No blocker: it was not done.
- **Done means:** the scripts copied somewhere durable, every number traceable to a command, and a table of "needs
  approval, from whom, expected duration".
- **First step:** copy the files listed in section 2.

### O12. The dt policy row imports torch on start (written proposal owed)

- **Asked:** not in the brief. You found it; the main session requires at least a written proposal, because it affects
  the running house.
- **What exists:** "`_nodus_dt_policy.py` imports torch on start (through `src.common.tensors`): 2 s and 3.7 GB of DLLs
  for a row whose call does scalar arithmetic. Oracle's system Python has neither torch nor numpy." The file's imports
  are `src.common.dt_system.dt_controller` (`STController`, `Targets`, `step_with_dt_control_used`) and
  `dt_scaler.Metrics`.
- **Why the note says it was not done:** "Things noticed, not acted on".
- **Is that a reason?** Not editing `nodus/` or `turing/` was correct under your brief. A proposal needs no edit.
- **Related:** `chip-rows-turing` reports that compiling `_nodus_dt_policy.steer` did not finish in two minutes, and
  that it keeps a module-global `_controller`. The dt system is used as is; do not propose a replacement controller.
- **Done means:** half a page: which import pulls in torch (the chain, from `SP\importtime.txt`), the options that use
  what already exists, their cost, which you recommend, and what happens to this row on Oracle today.
- **First step:** read the chain out of `importtime.txt` before it is cleared.

### O13. `stage_cpython_runtime` took 63 s (written proposal owed)

- **Asked:** same as O12.
- **What exists:** one timing, for one `time` thunk, producing a manifest with five files.
- **Why the note says it was not done:** "Things noticed, not acted on".
- **Is that a reason?** No edit was permitted without a yes; a diagnosis and proposal were not blocked.
- **Done means:** where the 63 s goes (candidates in the function: the `rglob` and zip of the standard library,
  `_stage_installed_dependencies`, `_stage_pe_dependency_closure` searching `PATH`; which one is not known), from one
  profiled run, and a proposed fix.
- **First step:** run the same staging call once under `cProfile` into your scratch folder.

## 5. Claims in your notes that are not proven

| Claim | Why it is not proven | What would prove it |
|---|---|---|
| "node grows 69 KB to 3.37 MB, 49 times" | These are executables, and only one call identity. | O2: two node libraries from one compile. |
| "into every node" | One program was built. | Two static node libraries loaded in one process, sizes and behaviour recorded. |
| Two nodes with their own interpreters "share nothing", extensions bind to only one | Reasoned, not run. | The same two-library run. |
| "Load time changes by under 1 ms, inside the noise" | Different stdlib sources (O5), a busy machine, an `.exe`. | Repeat on a quiet machine with staged stdlib on both sides. |
| "about 10 % slower in both sessions" through the adapter | The ranges overlap (511-599 ns against 563-670 ns), the machine was loaded, and no run output was saved. | Alternating runs, medians and spread recorded to a file. |
| "bound directly it was equal" | Same, and with your own harness. | Same. |
| "The linker drops almost nothing (43 KB of 3.37 MB)" | The two executables compared differ in harness as well as in flags (`--whole-archive` against `--gc-sections`). | One harness linked both ways. |
| "Every `.pyd` imports `pythonXY.dll` by name" and so loads a second interpreter | One `math.sqrt` crash, no import table listing and no debugger trace recorded. | `objdump -p` on the module and the loaded-module list at the crash. |
| "no static library exists" for python.org 3.11 and MSYS2 3.12 | Directory reading; command not given. | The listing commands in the report. |
| "NumPy and torch have no supported build for that" | No source cited, nothing tried. | The project documents, or an attempt. |
| "No tool in this workspace" freezes modules | Search not recorded. | The `git grep` that was run. |
| "a static interpreter in the host would be used unchanged" on POSIX | Read from `_posix_cpython_loader`; never run. | O8. |
| "about 8 MB per node" on ARM | Estimate from archive sizes. | O8. |
| "no node on disk uses path B" | Command not given. | The command and its output. |
| Path A size table lists `nodus_python_row.dll` and `python311.dll` as shared support | It omits `nodus_tensor_core.dll` (5,790,720 B), which the library links and which you copied into `SP\row`. | Report the full dependent DLL list of the row. |
| All timings | Taken once, on a machine also running the house, no saved output. | Rerun from the copied scripts with output saved. |

## 6. What the main session has taken over

Nothing of yours. Two boundaries apply:

- Every run on Oracle goes through the main session. Ask it, giving the exact files and the command.
- The `chip-rows-turing` worker is compiling the same Python rows with Turing on branch `python-rows-compiled`
  (`618cfe89a`; 4 of 15 compile). Do not repeat that work. Yours is the distinct question of statically linking the
  Python runtime and libraries for rows that cannot be compiled away. Its hand-over note,
  `python-rows-compiled-handover-2026-12-24.md` in the same notes folder, holds each row's import set; use it.

## 7. Order of work from here

The static-linking question is still owed unless the owner removes it. The list of seven other lanes in your last
message is a separate offer (section 8); it does not replace this.

1. Copy your scripts and sources out of scratch (O11). Needs no approval.
2. Ask Q2 (compile approval) and, to the main session, the Oracle request. Carry on without waiting.
3. Without compiling: read `sys.path` handling for O5, list the extension modules of the three rows (O3, O7), read the
   torch import chain (O12).
4. Write the two proposals (O12, O13). The profiled staging run for O13 involves no compile.
5. On approval, compile through the contract (O1).
6. Build the node library in both forms (O2), with a staged standard library on both sides (O5).
7. Linux ARM, same version both sides, through the main session (O8, O4).
8. The row comparison (O3), with the extension-module result for it (O7).
9. Frozen module trial (O6), staging description (O9), in-graph timing request (O10).
10. Final answer to the owner: one table, Python-calling against static, size and speed, and what cannot be done.

## 8. Needs the owner

A question never stops work that does not depend on it.

**Q1. Which lane, if any, from the seven in your last message?** Unanswered. They were: compiler silent wrong answers;
colour science; electronics boards as SymPy laws; dt policy row off Python; Token Orchard to LLVM; engine_toy engine
bays and pump truck; housekeeping. All are outside your task. No recommendation is recorded in your note. Meanwhile:
do the static-linking work above. Do not start a lane.

**Q2. Do your compiles fall under the 2026-12-24 approval (one at a time, seconds long, stop over two minutes)?** The
compiles you need, from your note's "Not done" list:

| Compile | For | Expected size |
|---|---|---|
| Turing lowering plus `compile_fortran_module_c_shell` of the `time.perf_counter` function (executable, then `library=True`) | O1, O2 | Not measured; staging alone was 63 s |
| `gcc` links of that C with and without the static interpreter, here | O2, O5 | Your earlier ones took under 6 s each |
| `cl` or `gcc` scratch build of the row support code and one row, static | O3 | Not measured; not in `build-next` |
| `gcc` static and dynamic libraries on Oracle (main session runs them) | O8 | Not measured |
| One frozen-module trial | O6 | Seconds if no CPython build is needed |

**Q3. Is a CPython source build wanted (static 3.11 on Windows, built-in `_ssl`/`_socket`)?** It is a long compile and
is outside the two-minute limit. No recommendation in your note. Meanwhile: use the Linux static `libpython3.12-pic.a`.

**Q4. Is a static NumPy or torch build wanted at all?** Your note says there is no tool here and no supported build.
No answer from the owner. Meanwhile: report those two rows as not servable by a static form, with the evidence of O7.

## 9. Rules that apply to this task in particular

- **Use what is here.** The compile route is `lower_ast_source_to_ssa`, `emit_module`,
  `compile_fortran_module_c_shell`. Calling an emitter by hand and writing your own harness is how this task ended up
  measuring a substitute. A harness to time a product is acceptable; a harness in place of the product is not.
- **One compile at a time, seconds long, stop over two minutes, ask first.** No broad test sweeps: one named test.
- **Never run the interpreter lane.** It is not a fallback when a compile is refused. A refusal is a compiler gap to
  report with its message.
- **Do not use `extraction_contract=None`** to get a compile through. Name `program_extraction.yaml`.
- **No new build directories** and nothing in `studio-game/build-next`. Scratch builds go in your scratch folder.
- **Do not edit `nodus/`,** do not patch generated `*_cpython.cpp` or `*.pyabi` files, and do not touch the Codex
  worktree `native-ray-cross-diagnostic`.
- **Never drive the graph as a subroutine** to obtain an in-graph timing.
- **Oracle** serves the public project and has no graphics card. Nothing runs there except through the main session.
- **Keys and tokens:** `speaktome_bridge.exchange` talks to a live service. Never print or log its credential.
- **Turing and `compile_fortran_module_c_shell` stage files into the directory you give.** Give it a scratch folder.

## 10. What your next report must contain

1. Whether a statically linked row, or node library, now exists and was measured: yes or no, first line. Evidence: the
   file paths and byte sizes.
2. Each of A1 to A10: done with the real thing, done with a named substitute, or not done.
3. For the contract compile (O1): the command, contract file, wall time of staging and of compiling, product file list.
4. For each form: files to ship and their bytes, `LoadLibrary` time, interpreter start time, time per call with median
   and spread, the Python version, the machine, the command, and the path of the saved output.
5. For the static form: proof that it ran with no installed Python reachable, and where its standard library came from.
6. For each of the three rows that cannot be compiled: whether a static Python can serve it, and the evidence.
7. For Linux ARM: what was run through the main session, the files and command given, and the result; or the date and
   content of the request and that it is unanswered.
8. The two written proposals (O12, O13), or where they are.
9. The approval table: what needed approval, from whom, granted or not, and what was not done for want of it.
10. Where your scripts now live, outside the session scratch folder.
11. For every item not done: what you tried, where it stopped (file, function, message) and what is needed to finish.
    Only the owner removes an item.

## 11. The owner's answers, 2026-12-24 evening (these override section 8 where they differ)

The owner answered the gathered questions with "all your picks" (the main session's recommendations), with one
exception about the soil banks. For this task that means:

- The small compiles the measurement needs (seconds each, one at a time, stop over two minutes): **yes**.
- A CPython source build (static 3.11 on Windows): **no**. Use the Linux static library that already exists.
- A static NumPy or torch build: **no**. Report the rows that need them as not servable by a static form, with the evidence.
- The seven other lanes: **none until the static-linking question is answered**.

Do not ask any of these again. A question that is still listed as unanswered stays open.
