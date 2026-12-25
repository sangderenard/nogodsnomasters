# chip-rows-turing: continuation report (2026-12-24)

## 0. In one paragraph

Your task was to make Nodus's interpreted Python rows able to run on a machine that has none of this PC's Python tree,
by compiling their callables with Turing and repairing the compiler where it stops. There are 15 row descriptors. 4
compile and are built for `windows-amd64` and `linux-arm64` (`energy_strategy.strategy` and three
`fab_chips.printer_wifi_frame`; the four share three libraries per target). 4 more were submitted to the compiler and
stop. **7 of the 15 callables were never submitted at all.** No ARM library has been run. The second route the owner
named has raw file lists and no conclusion; the third was not looked at. The most important thing owed is that 11 rows
still cannot run off this PC and no route is yet written down that would make them.

Read `00-read-first.md` in this folder before this page.

## 1. What you were asked

The owner's words:

> "okay let's figure out what our python lack of portability is about"

> "you could try using the turing compiler on the engine sim core pieces we use, and if that doesn't work, you could
> get just the packages we strictly need or somehow auto detected, and if for some reason that doesn't work we'll
> figure out how to let nodus pull the superrepo and subrepos"

> "if you run into compiler problems launch a subconvo to try to bring the compiler up where is needs to be, we need
> to be using more fable to get more done"

> "get the raw engine works and python compiling farther"

Why it matters: Nodus rows written in Python cannot run on Oracle (Linux ARM) or Modal, because they import this PC's
Python tree (`engine_toy`, `pcb`, numpy, torch) and their generated binding has this PC's absolute path compiled in.
The kit planter goes without each of them on Oracle.

Key sentences of your brief: "Lower the row's callable as written through the sanctioned entry"; "Valid Python must
compile: do not rewrite the owner's Python to suit the compiler"; "prove parity against the Python function on real
inputs (several ticks of state, not one call), with numbers"; "For the rows that cannot be compiled, work out the
owner's second option and report it, without building it".

The distinct things asked:

- **A1** Lower each row's callable as written through `src.compiler.fortran_c_shell.lower_ast_source_to_ssa`,
  smallest first.
- **A2** For each stop, record the exact message, stage and construct.
- **A3** Where the stop is a compiler lack, fix it on a Turing branch and say what test covers it.
- **A4** Build each compiling callable for `windows-amd64` and `linux-arm64`.
- **A5** Prove parity with the Python function on real inputs, with numbers.
- **A6** For rows that cannot compile: the smallest set of files each callable strictly needs, found automatically
  (including imports inside function bodies), and the third-party packages that remain.
- **A7** The owner's third route (Nodus pulls the repositories), for rows that neither compile nor package. Your
  brief's numbered steps did not list it; the owner's words do.
- **A8** Propose how a compiled callable becomes a Nodus row.
- **A9** Report row by row, with branches and commits, saying for each thing committed, test passed or only read.
- **A10** Take the engine core the rows call (`fab_chips.py`, `fab_kpath.py`, parts of `pcb.py`, the engine sim)
  farther through the compiler, and name the most valuable lack to fix.
- **A11** Find why the two older bytes tests fail at your head, and whether they fail on Turing `main`.
- **A12** Lower `struct.pack`, `struct.iter_unpack`, `np.frombuffer(..., dtype)` and `ndarray.tobytes()`, so a bytes
  port can be read and written as float64 and int64 words.
- **A13** Then take the bytes rows: `print_packet`, `sheet_cycle` / `sheet_cutter_cycle` / `printer_cycle` (with the
  slice comprehension in `fab_kpath.unpack`), the slime stage.
- **A14** Write in your note what a compiled row needs at a bytes port.
- **A15** Give the main session the paths of the ARM libraries and the smallest run of each with known inputs and
  expected outputs.
- **A16** Leave dataclass state to the compiler session, and hand that session exact repro cases.

## 2. Where your work is

**Repository** Turing, `C:\dev\Powershell\turing`. **Branch** `python-rows-compiled`, head `618cfe89a`. Not merged, not
pushed (no remote branch contains `eacdf422a`), not submitted for review.

Your commits, oldest first:

| Commit | What it does |
|---|---|
| `625032a3e` | Merges local `main` (`7f16efcf2`) into the branch base (`a157f2746`). |
| `eacdf422a` | Four compiler repairs for `energy_strategy.strategy`; new test file; hazards entry. |
| `b3e4b96f7` | Seeds the runtime closure from the entry's exact pursuit root; one test. |
| `bbf2ec1cd` | Module constants written through `range`, `float`, `int`, `bool` become static bindings; one test. |
| `fd7f5ec60` | A span input declared exactly `builtins.bytes` is bytes, not bytes-or-tensor; one test. |
| `618cfe89a` | `frame_identity_book._post_reserved_storage_claim` cites the value the claim is about. |

Your own change against `7f16efcf2` is 9 files, 947 lines added, 40 removed.

Two facts about merging that your note does not say:

- `git log main..python-rows-compiled` shows 23 commits, not 6. The other 17 are Issues-page commits
  (`examples/meowdoku/web/issues.html`, `issues.js`) that are on `origin/main` (the pushed default, `a157f2746`) and
  not on local `main`. Merging your branch brings them with it. Tell the main session; the decision is its own.
- Local `main` (`8296a50a9`) has one commit your branch lacks (`examples/meowdoku/link_broker.py` and its test).

**Working folder.** Your old checkout is
`C:\dev\Powershell\srv\state\content\checkouts\17\turing\python-rows-compiled`. Get the branch into a working folder
with `checkout_open` and then move that folder to your existing branch, as section 3 of the read-first page says. Do
not run Git in a copied checkout folder under `F:`. The Turing copy on `F:` was incomplete at 16:10, so take the branch
from the repository on `C:` unless the main session says the copy is verified. If the checkout connector does not
answer, say so and stop.

**Notes** (outside the project, so not part of the drive copy), in
`C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41\`:
`python-rows-compiled-handover-2026-12-24.md`, `python-rows-import-sets-2026-12-24.jsonl`,
`python-rows-static-reach-2026-12-24.txt`, `python-rows-tools\`. The repository holds one note of its own:
`docs/hazards/20261224T164229Z_python-rows-compiled.md`.

**Scratch, which a reboot or cleanup can clear,** in
`C:\Users\alber\AppData\Local\Temp\claude\s\938885010598\scratchpad\`:

- `build\` holds the built libraries and their `row.program.json` files.
- These exist only here: `bytes_cases.py`, `bytes_run.py`, `words\` (five small programs), `rootrepro\` (which
  `python-rows-tools\root_repro.py` needs), `row_whole.py`, the `trap*.py` scripts.
- `build_row.py`, `parity.py` and `piece.py` here are newer than the copies in `python-rows-tools\`. The preserved
  `build_row.py` has no `--def` option and no `.bytes` folder suffix, and the preserved `parity.py` cannot declare a
  bytes port. The preserved copies cannot reproduce the builds you report (see O22).

Your scripts and every `.pyabi` `SOURCE` line name `C:/dev/Powershell` paths. A run from `F:` still reads `C:`.

## 3. What exists, and how far each piece was actually checked

Verified against the branch: the six commits exist and change the files named; the six tests named for
`tests/test_python_row_scalar_ports.py` exist (five functions, one of them run twice by parameter); the functions named
below exist on the branch. The library files and `row.program.json` files are present in scratch. I ran nothing.

| Piece | Files | State |
|---|---|---|
| Posting a constant lifted out of a non-entry block; same-dtype merge arms keep their dtype; merge sources read by value are preserved; comparison results stated `bool`; `uint8` joins as int | `precompile_to_ssa.py`, `ssa_numeric_joins.py`, `ssa_record_return_state.py`, `identity_concordance.py` | committed `eacdf422a`; test passed: `test_python_row_scalar_ports.py` (6 passed at `fd7f5ec60`), `test_ssa_numeric_joins.py` (6 passed at `b3e4b96f7`) |
| New audit `conditional-value-reader-preservation-disagreement` | `identity_concordance.py` | committed; no test of its own |
| Exact pursuit root (`_exact_pursuit_root_address`) | `fortran_c_shell.py` | committed `b3e4b96f7`; test passed (in the six) |
| Module constants through builtins | `graph_express2.py` | committed `bbf2ec1cd`; test passed (in the six) |
| Declared bytes span input is bytes | `fortran_c_shell.py` | committed `fd7f5ec60`; test passed (in the six) |
| Lease claim cites the value | `frame_identity_book.py` | committed `618cfe89a`; test passed: `test_direct_bytes_forwarding_executes_owned_native_result`, 2 passed in 34.34 s. Nothing else run after it |
| `energy_strategy.strategy`, host | `python-rows-tools\row_energy.py` | 3000 ticks of fed-back state, 15 outputs each, 0 mismatches. Script in notes; not a repository test |
| `energy_strategy.strategy`, `windows-amd64` library | `python-rows-tools\call_dll.py` | reported: 2000 random single ticks through the buffer entry, 0 mismatches |
| `energy_strategy.strategy`, `linux-arm64` library | 2,616 bytes | built; not run |
| `printer_wifi_frame`, int64 | `row_fn.py` | reported: host build of the callable's own text, 7 values, 0 mismatches. The library file in `build\` has no recorded run |
| `printer_wifi_frame`, int64 and bytes, `linux-arm64` | 1,848 bytes each | built; not run |
| `printer_wifi_frame`, bytes, `windows-amd64` | `build\...printer_wifi_frame.bytes\` | built; not checked (see section 5) |
| Import-time file lists | `row_imports.py`, the `.jsonl` | run once per descriptor, 15 lines, no errors |
| Static reach lists | `row_closure.py`, the `.txt` | run once; disagrees with the import lists (O19) |
| Compiled-row proposal and bytes-port needs | your note | written; nothing built |

Row by row, the latest state of all 15:

| # | Descriptor tool id | Callable | State |
|---|---|---|---|
| 1 | `chip.energy_controller.server.strategy_card.strategy` | `energy_strategy.strategy` | compiles, both targets, host parity; ARM not run |
| 2 | `chip.filament-printer.radio` | `fab_chips.printer_wifi_frame` (int64) | compiles, both targets; ARM not run |
| 3 | `chip.printer-wifi.radio` | same, int64 | compiles (same library as 2; the source files are byte-identical); ARM not run |
| 4 | `chip.office-paper-wifi.radio` | same, bytes | compiles, both targets; ARM not run |
| 5 | `chip.freight_lift_control.controller` | `freight_lift_control.step` | stops at 73 s (O1) |
| 6 | `nodus.studio.dt.policy` | `_nodus_dt_policy.steer` | did not finish in 2 minutes (O2) |
| 7 | `chip.office-laser.laser` | `office_printer.print_packet` | stops (O5) |
| 8 | `nodus.studio.slime.stage` | `_nodus_slime_stage.stage` | stops (O11) |
| 9 | `chip.sheet-brake.motion` | `fab_chips.sheet_cycle` | **never submitted** (O10) |
| 10 | `chip.sheet-cutter.motion` | `fab_chips.sheet_cutter_cycle` | **never submitted** (O10) |
| 11 | `chip.filament-printer.motion` | `fab_chips.printer_cycle` | **never submitted** (O10) |
| 12 | `chip.cat_plant.cat-plant.control_panel.engine_card.engine` | `generator_engine_chip.three_phase_plant` | **never submitted** (O12) |
| 13 | `nodus.studio.geometry.sampled_visibility` | `_nodus_studio_sampled_visibility.sample` | **never submitted** (O13) |
| 14 | `chip.server.panel_order` | `fab_chips.fabricator_pickup_row` | **never submitted** (O14) |
| 15 | `chip.speaktome-bridge.firmware` | `speaktome_bridge.exchange` | **never submitted** (O15) |

On rewriting: I found no rewritten row source and no change to any row's Python. `piece.py --wrap` submits a generated
one-function wrapper (`from fab_chips import f` / `def row(...): return f(...)`) with the module admitted by name and
path; that is the wrapper `AGENTS.md` describes. `--def` (in `piece.py`, `row_fn.py` and the scratch `build_row.py`)
submits only the text of the callable's `def`, cut out of the module. For the three-line `printer_wifi_frame` it is
equivalent; it is not "the module as written" and must not be how any other row is declared compiled.

## 4. What you were asked and have not done

### O1. `freight_lift_control.step` does not compile (A1, A10)
- **Asked:** lower it, third in the smallest-first order.
- **What exists:** two stops repaired (`b3e4b96f7`, `bbf2ec1cd`). It now stops at 73 s: "value 67 (GetAttr in function
  'step') was consumed as a host scalar but class resolution returned missing_source_value_class", at `pack.oil_l`,
  where `pack = freight_lift_cabinet().hpu`. Behind it: a factory returning a dataclass with a bare `list` field is
  refused whole, and a dataclass method that stores into `self` followed by a field read is the pinned refusal
  `record_stored_by_call`. What lies after (the dict returned by `pack.step`, `math.asin`) has not been seen.
- **Why the note says:** dataclass state; the main session assigned it to a separate compiler session.
- **Is that a reason?** For the dataclass stops, yes: blocked on the main session. That session (`compiler-row-gaps`)
  has not been started; the owner has to start it. It is not a reason to leave the rest of the row unmapped.
- **Done means:** the row lowers from its `SOURCE` file, both targets build, and several ticks of fed-back state match
  Python with 0 mismatches.
- **First step:** nothing in `src/compiler` for dataclasses. Hand over the repros (O21). After the session lands, rerun
  `python-rows-tools\row_freight.py actuators,bench,freight_access,machines`.

### O2. `_nodus_dt_policy.steer` did not finish and was never diagnosed (A1, A2, A3)
- **Asked:** lower it; your brief also says a compile past about two minutes is to be stopped and its cause found.
- **What exists:** three stack samples at about 40, 70 and 100 s in three different phases (source ingestion, entry
  digest, deployment strategy). The scratch file `dt_policy.out` holds them.
- **Why the note says:** "it is the size of the pursued dt system, not one loop".
- **Is that a reason?** No blocker: it was not diagnosed. Three samples do not show where the time goes, and you have no
  phase timings. Your `dt_policy.out` and `freight.out` also begin with a warning that the Nodus tensor core was not
  connected in the checkout (`NODUS_TENSOR_CORE` unset), so `AbstractTensor` ran on its pure-Python backends. Whether
  that affects compile time is not measured; find out before drawing a conclusion.
- **Separately:** `steer` keeps `_controller = STController()` in a module global, which is state outside its ports. A
  stateless compiled entry has nowhere to keep it. Your note names this and proposes nothing.
- **Done means:** a stated cause of the time, with per-phase seconds; then either a lowering under two minutes or the
  named construct that stops it; and one sentence on where `_controller` lives in the compiled form.
- **First step:** rerun once with the `progress=` callback printing timestamps (as `probe.py` does) and
  `NODUS_TENSOR_CORE` pointing at an existing core library, if the main session names one. Do not build one. Stop at two
  minutes. Do not use `faulthandler.dump_traceback_later`; you observed it crash the compiling process.

### O3. The whole `fab_chips.py` module does not finish (A3)
- **Asked:** same rule on long compiles.
- **What exists:** over 2 minutes for the 990-line file; a sample at 45 s in the source-evidence digest and two in
  `_planned_scalar_dtypes` (75 s, 105 s); every function in the module is reduced, though the entry reaches one.
- **Why the note says:** not diagnosed; you worked around it with `--wrap`.
- **Is that a reason?** No blocker: it was not diagnosed. The wrapper is legitimate, but the compiled-row adapter is
  proposed to take "the source the `SOURCE` file" (your own proposal), which is exactly the case that does not finish.
- **Done means:** either the module lowers for `printer_wifi_frame` within the limit, or your proposal states that the
  adapter must submit the wrapper with admitted modules, and the main session has been told.
- **First step:** time the phases with `fab_chips` submitted whole, then read `_planned_scalar_dtypes` in
  `src/compiler/glsl_deployment_strategy.py` (line 2957) to see why unreached functions are planned.

### O4. A typed port rebound to module constants in the entry function (A3)
- **Asked:** fix compiler stops in the compiler.
- **What exists:** repros `A_branch_const_then_int` and `B_compare_and_assign` in `python-rows-tools\mini.py`: "native
  union Phi has an incoming value without exact type evidence". The class page says each version is exactly
  `builtins.int`; the `value_type_abi` rows say float-or-int with a float64 slot. The same code in a helper works.
- **Why the note says:** "Not traced further."
- **Is that a reason?** No blocker: it was not done. It is not dataclass work and it is assigned to nobody else.
- **Done means:** both cases build and `mini_parity.py` reports 0 mismatches; one test in
  `tests/test_python_row_scalar_ports.py`.
- **First step:** trap the writer of the `value_type_abi` row for one of the three versions of `mode`.

### O5. `office_printer.print_packet` does not compile (A1, A13)
- **Asked:** first of the bytes rows.
- **What exists:** reaches final concordance and stops: "the source returns 1 value(s), but a Ret in block entry returns
  none" (11.4 s). The bytes come from `pcb.pack`, `b"".join(struct.pack(...))`.
- **Why the note says:** nothing lowers `struct.pack`; the usage limit ended the session.
- **Is that a reason?** The usage limit was a real limit and no longer holds. It depends on O6 and O7.
- **Done means:** the row lowers, builds for both targets, and returns byte-identical `printed` for several real
  request packets.
- **First step:** O7's `join` case, which is this stop with no `engine_toy` around it.

### O6. No lowering for `struct`, `frombuffer` or `tobytes` (A12)
- **Asked:** "Take your second lack yourself now, on your branch: lowering struct.pack / struct.iter_unpack /
  np.frombuffer(..., dtype) / ndarray.tobytes() ... with the compiler's own int64-per-byte bytes."
- **What exists:** nothing lowered. `struct.iter_unpack("<q", bytes(request))` stops with "region value 11 has no settled
  dtype". You listed what there is to build on: the `bitand`, `bitor`, `shl`, `shr` operators; `bitcast`, declared for
  32-bit pairs only (`abstraction_methods/bit_reinterpretation.py`, `python_identity_programs.py`); and
  `PYTHON_IDENTITY_PROGRAMS`, where a Python callable gets a compiler meaning.
- **Why the note says:** the usage limit; and an open design question, because the meaning of these calls depends on a
  literal format or dtype argument and no existing entry does that.
- **Is that a reason?** The limit was real and is over. The design question is put to the owner in section 8(a). It does
  not stop the work in O7, O8 or O9, or small round-trip cases for the bit operators and a 64-bit `bitcast`.
- **Done means:** programs on a bytes port that unpack int64 and float64 words and pack them back lower, run natively
  and equal Python byte for byte, including negative integers and non-integral floats; tests committed.
- **First step:** put `words\w_unpack.py` and `words\w_pack.py` (scratch; copy them first) into the test file as failing
  cases. When the owner answers 8(a), add the identity entries that way.

### O7. Four more bytes stops (A3, A12, A13)
- **Asked:** same, and "bring the compiler up wherever it stops".
- **What exists:** each run once, on a bytes port declared int64 per byte:
  `return len(request)` at the entry (also for a NumPy span and a list span: "a Ret in block entry returns none");
  a comprehension over `data = bytes(request)` (unaccounted formal);
  `b"".join(<generator of bytes>)` (Ret returns none);
  `bytes([a & 255, ...])` ("alias of 7 which is never defined").
- **Why the note says:** listed as stops; no reason given for leaving them.
- **Is that a reason?** No blocker: it was not done. None needs the identity-table decision. `len` of a span returning
  nothing is a small program with a large reach.
- **Done means:** all four lower and match Python, each with a test.
- **First step:** `return len(request)` (`words\len1.py`), then `b"".join(...)`.

### O8. `fab_kpath.unpack` (A10, A13)
- **Asked:** "they also need the slice comprehension in fab_kpath.unpack".
- **What exists:** stops at 27 s, "List 61 lacks one exact element producer", at
  `deltas = [body[k * s:(k + 1) * s] for k in range(a)]`, a comprehension of array slices with a run-time count.
  `fab_kpath.fraction` compiles.
- **Why the note says:** listed only. **Is that a reason?** No blocker: it was not done.
- **Done means:** `unpack` lowers as written and matches Python on real tapes of more than one axis.
- **First step:** a small repro of a list of run-time-counted slices; none is preserved.

### O9. `fab_chips.home_cycle` and `fab_chips._lanes` (A10, A13)
- **Asked:** get the engine core the rows call farther.
- **What exists:** `home_cycle` behind a wrapper stops at 28 s: "returned sequence views disagree about dynamic
  capacity: caller ... sequence=12, callee ... sequence=64" (the returned `base` list). `_lanes` on a bytes port stops
  at 12 s in final concordance, 5 findings on the union parameter of `isinstance(x, (bytes, bytearray))`.
- **Why the note says:** listed only. **Is that a reason?** No blocker: it was not done.
- **Done means:** both lower through the wrapper and match Python; small repros committed as tests.
- **First step:** `_lanes`: read the rule you wrote in `fd7f5ec60` (a declared bytes span is that class) and check why
  it does not reach a callee formal. Treat that as a guess until you have watched the writer.

### O10. `sheet_cycle`, `sheet_cutter_cycle`, `printer_cycle` were never submitted (A1, A2, A13)
- **Asked:** lower each row's callable.
- **What exists:** only stops in functions they call. There is no statement of what the three callables themselves do.
- **Why the note says:** "Not tried" (second pass); later passes map pieces only.
- **Is that a reason?** No blocker: it was not done. A stop in a piece does not show the first stop of the caller.
- **Done means:** three recorded results from the three callables: lowered, or message, seconds and construct.
- **First step:** `piece.py --wrap` (scratch version, which knows the `B` bytes kind) on `engine_toy/fab_chips.py` for
  `sheet_cycle`, one at a time.

### O11. `_nodus_slime_stage.stage` (A1, A13)
- **Asked:** third of the bytes rows.
- **What exists:** stops at 14 s, "bytes snapshot before its authored return requires independent storage"
  (`_immutable_bytes_result_source`, `fortran_c_shell.py`); the numpy calls before it were ingested.
- **Why the note says:** listed only. **Is that a reason?** No blocker: it was not done. It also needs O6.
- **Done means:** lowers with its four bytes inputs; several stages with state fed back match Python.
- **First step:** reduce the snapshot stop to a program of a few lines.

### O12. `generator_engine_chip.three_phase_plant` was never submitted (A1, A10)
- **Asked:** "the engine sim core pieces we use" is the owner's own wording for what to compile first.
- **What exists:** nothing compiled. The callable is 61 lines and keeps a cached `EngineCycleSim` object in a module
  dictionary; statically it reaches 396 files.
- **Why the note says:** "Not tried."
- **Is that a reason?** No blocker: it was not done. The expectation that it will hit dataclass or module-state stops is
  not an observed result.
- **Done means:** one run of the callable through the wrapper with its recorded stop or lowering.
- **First step:** `piece.py --wrap` on `generator_engine_chip.py`; stop at two minutes.

### O13. `_nodus_studio_sampled_visibility.sample` was never submitted (A1, A2)
- **Asked:** same. **What exists:** nothing compiled; 1883 lines by your brief's trace.
- **Why the note says:** not compilable by what it is: a module-global scene built from a folder on disk.
- **Is that a reason?** Not a tool limit that was observed; it is a judgement from reading. It may be right that the
  `folder` port (a path on disk) cannot be a compiled entry's input, but the part that computes `mask` was not tried.
- **Done means:** either an observed stop naming the file access, or the compute part identified by function name with
  its own result, plus a route for the row (O19, O20).
- **First step:** read `sample` and list which functions touch the disk and which only compute.

### O14. `fab_chips.fabricator_pickup_row` was never submitted (A1, A2)
- **Asked:** same. **What exists:** nothing compiled.
- **Why the note says:** a module-global job controller with its store and server.
- **Is that a reason?** A judgement from reading, not an observed stop. The row's inputs and outputs are bytes and
  numbers; the note does not say which of its state is outside them.
- **Done means:** the module-global objects named, the files it reads and writes at call time named, and a route for the
  row with its file list (the import run saw 3 files, the static trace 494, and neither is a run of the callable).
- **First step:** list the `json`, `pathlib` and `workbench` imports inside the body and every path they touch.

### O15. `speaktome_bridge.exchange` was never submitted (A1, A2)
- **Asked:** same. **What exists:** nothing compiled.
- **Why the note says:** HTTP to a live service (`urllib`, `ssl`).
- **Is that a reason?** Yes for a fully compiled row: a network call to a service is not numeric code, and your brief
  said such rows go to the second route. It is not a reason to stop there.
- **Done means:** the second route written for it: its 4 files (`speaktome_bridge.py`,
  `speaktome/speaktome_man/__init__.py`, `speaktome/speaktome_mcp/rest.py`, `server.py`), which of them a call really
  needs, what address and credential a machine without this PC would use, and whether it should run there at all.
- **First step:** read the three in-body imports and what `exchange` does with each. Print no key or token.

### O16. The second older bytes test still fails (A11)
- **Asked:** "First find out why the two older bytes tests fail at your head, and say whether they fail on turing main".
- **What exists:** `test_direct_bytes_forwarding_...` repaired.
  `tests/test_dynamic_byte_tensor_view.py::test_public_octets_same_dtype_uses_proved_dynamic_sequence_view` still
  fails: it asserts `value_aliases[8] == 0` (aliases are now `{4: 0, 5: 0}`), and past that line writes to
  `page.cells[...]`, now a read-only view (`packed_edges.py:451`, `TypeError`). Scratch `e13.txt` holds a drafted
  replacement for the first assertion that was not committed.
- **Why the note says:** "The test is out of date twice; left as is."
- **Is that a reason?** No blocker: it was not done. If the test is out of date, state the property it was guarding and
  test that; if the property no longer holds, that is a compiler fault.
- **Done means:** the test passes and you say what each half now checks.
- **First step:** replace the value-number assertion as drafted, then express the tampering step through whatever the
  book offers for writing a cell.

### O17. The compiler changes are barely re-checked (A3, A9)
- **Asked:** say what you changed and what test covers it.
- **What exists:** `frame_identity_book.py` is shared by every lowering and was followed by one test (two parameter
  forms). Even your own six-test file and `test_ssa_numeric_joins.py` were not rerun after it. The joins test was last
  run before `bbf2ec1cd` and `fd7f5ec60`, both of which change the front end. There is no record that
  `tools/audit_identity_concordance.py` was run, which `turing/AGENTS.md` asks before and after. The new audit kind has
  no test. The hazards entry stops at `fd7f5ec60`, so it still reports the forwarding test as failing.
- **Why the note says:** "Nothing else re-run after this edit."
- **Is that a reason?** The usage limit ended the session; it no longer holds. No broad sweep is wanted.
- **Done means:** at `618cfe89a` or later, `tests/test_python_row_scalar_ports.py`, `test_ssa_numeric_joins.py`,
  `test_forwarded_local_bytes.py` and `test_class_construction_refusals.py` run with counts stated; the audit run
  stated; a new hazards file (made with `python tools/hazards_log.py new`) recording the fourth pass.
- **First step:** run those four files, one at a time.

### O18. Expected values and smallest runs for the ARM libraries (A15)
- **Asked:** "Tell me the paths of those libraries and the smallest way to run each with known inputs and expected
  outputs (a few values)".
- **What exists:** paths, entry signatures and buffer order are in your note. Expected values are not: it says to call
  the Python function yourself and points at `call_dll.py`, which loads Turing-tree helpers and `engine_toy`.
- **Why the note says:** no reason given.
- **Is that a reason?** No blocker: it was not done, and computing them is a short host run.
- **Done means:** in your note, for each library, literal input values and literal expected results. For
  `energy_strategy` at least three ticks that reach grid, parallel and island, all 19 inputs and all 15 results, with
  results 0, 6, 9 and 14 marked as int64. For the two `printer_wifi_frame` libraries the expected result is the input:
  state one int64 value and one byte sequence as int64 elements, `extents` NULL.
- **First step:** run the Python `strategy` for three chosen input sets and write the numbers into the note.

### O19. The second route has data and no conclusion (A6)
- **Asked:** "work out the owner's second option and report it" with "the smallest set of files each callable strictly
  needs" and "what third-party packages remain".
- **What exists:** import-time lists for all 15 (the `.jsonl`), static reach (the `.txt`), one table in your note.
- **Why the note says:** nothing; it presents two methods and calls static reach an upper bound.
- **Is that a reason?** No blocker: it was not finished. For no row is there one list that says "copy these files,
  install these packages, and the call works". Specifically:
  - No list was checked by running a callable against only those files.
  - The two methods disagree. For `office_printer` the import run loaded 84 files and the static "import chain as
    written" found 72; for `freight_lift_control` 99 against 87. The static tool therefore misses files. For
    `_nodus_dt_policy` it is 63 loaded against 447, and for the visibility row 14 against 80.
  - The static tool lists workspace packages (`src`, `core`, `graph_express2`, `contract_service_peer`, `rest`) as third
    party, so its package lists are wrong.
  - The long file lists in the `.txt` are cut off mid-name. Use `row_closure.py --json` for complete lists.
  - **The visibility row's import set contains `spectral-analyzer/_spectral_kernels.cp311-win_amd64.pyd`, a Windows
    binary that cannot load on Linux ARM.** Your note does not mention it.
  - Your table omits `torchgen` and `typing_extensions`, which the `.jsonl` records.
  - Nothing says whether numpy, torch, networkx or cffi exist on Oracle ARM, or how the absolute path compiled into the
    binding is replaced on another machine.
  - Much of the weight comes from module-level imports the callable never uses. Your note observes this and draws no
    consequence for the packaging route.
- **Done means:** for each of the 11 rows that do not compile, one file list with total size, one third-party list,
  whether it can run on Linux ARM and why, and a proof: the callable run in a fresh interpreter whose path holds only a
  copy of those files (in your scratch folder) returns what it returns here.
- **First step:** `energy_strategy` and the slime stage are trivial (1 to 2 files); prove the method on the slime stage
  and `fab_chips` (3 files, numpy), then take the large ones.

### O20. The third route was not looked at (A7)
- **Asked:** "if for some reason that doesn't work we'll figure out how to let nodus pull the superrepo and subrepos".
- **What exists:** nothing. Your note does not mention it.
- **Why the note says:** no reason given. Your brief's numbered steps stopped at the second route.
- **Is that a reason?** The owner said "we'll figure out", so no design is to be built without him. Three rows that you
  say cannot compile need a concrete proposal under route 2 or 3, and you owe it, not a list of rows.
- **Done means:** a written proposal: which rows need it; which repositories and directories each needs
  (`engine_toy` is tracked by the outer repository `nogodsnomasters`; Turing and `speaktome` are separate
  repositories); what a pull can reach today, given that local default branches are far ahead of GitHub and a push is
  the owner's alone; how paths and secrets are handled.
- **First step:** after O19, take the rows O19 cannot serve and write one paragraph per row.

### O21. Repro cases for the compiler session are not handed over (A16)
- **Asked:** "This worker does not do it, but must hand that session exact repro cases."
- **What exists:** `python-rows-tools\mini.py` holds cases `H` to `M`. Your note reports results for `H` (matches),
  `I` and `J` (refused) and `L` (`record_stored_by_call`). No result is recorded for `K` or `M`.
- **Why the note says:** it points at `mini.py`.
- **Is that a reason?** Partly done. A new conversation cannot tell which case must pass, what it prints now or how to
  run it.
- **Done means:** for each of `H` to `M`: the command, the current message or result verbatim, and the expected
  behaviour; plus the pinned test it touches (`tests/test_class_construction_refusals.py`, around line 70, "The
  dataclass constructor currently has no class-navigation slot"). Give it to the main session for `compiler-row-gaps`,
  whose report says it branches from `python-rows-compiled`.
- **First step:** run `mini.py H_direct_object_fields I_factory_optional_field J_factory_plain_field
  K_factory_mutated_list L_method_dict_result M_factory_method_dict` once from the checkout.

### O22. Your evidence is in a folder that can be cleared (A9)
- **Asked:** A9 requires results a reader can rely on; a result nobody can rerun cannot be relied on.
- **What exists:** the scratch-only files and newer script versions listed in section 2.
- **Why the note says:** "The scripts I used are copied to `python-rows-tools/`".
- **Is that a reason?** The statement is not true for the later passes.
- **Done means:** every script behind a claim is either a committed test or a current copy in the notes folder.
- **First step:** copy `build_row.py`, `parity.py`, `piece.py`, `bytes_cases.py`, `bytes_run.py`, `words\`,
  `rootrepro\` into `python-rows-tools\`, before any other work.

## 5. Claims in your notes that are not proven

1. **"The bytes one was run on the host on four payloads."** The only surviving script with four payloads,
   `bytes_run.py`, lowers its own `def root(request): return request` into a temporary folder. It does not load the
   built library and does not lower `fab_chips.printer_wifi_frame`. I found no script that runs the bytes library.
   Proof: load `build\...bytes\windows-amd64\...dll` through its entry with known int64 elements.
2. **"All three `printer_wifi_frame` descriptors compile and are built."** The files exist and the source copies are
   byte-identical. How the bytes library was lowered (whole module, wrapper or `--def`) is not recorded. Proof: the
   build command in the note.
3. **"Each has ONE buffer."** Confirmed by the four `row.program.json` files.
4. **"Both older bytes tests fail on Turing main `8296a50a9` exactly as on this branch."** No command and no location of
   the run are stated. Proof: the command, the folder it ran in and the two failure lines.
5. **"`freight_lift_control` ... 73 s" and the other stops of the third pass.** "Each stop was run once." Scratch holds
   some outputs (`freight.out` is older than the final stop). Proof: one command per stop.
6. **"engine_toy's objects are all dataclasses with storing methods."** Counts of dataclasses are given; which have
   storing methods is not shown. Proof: name the class and method for each one a row reaches.
7. **"It is the size of the pursued dt system, not one loop."** Inferred from three samples (O2).
8. **"Three rows are not compilable by what they are."** Read, not run (O13, O14, O15).
9. **The compiled-row proposal's gaps 2, 3 and 5** (result types, build target, bytes columns) say "Not tried".
10. **Parity for `energy_strategy`** is real but lives in `row_energy.py` outside the repository. No committed test
    lowers the actual `energy_strategy.py`; the six tests use reduced programs. A later compiler change can break the
    one compiled row without any test failing.

## 6. What the main session has taken over

Do not do these, and do not wait on them:

- Copying the ARM libraries out of scratch (the three for `linux-arm64`, covering the four compiled descriptors) and
  running them on Oracle against the Python functions' own answers. You still owe the expected values (O18).
- The Nodus side of a compiled row: port classes taken from the row's column list; a bytes port handed in as U8 where
  the compiled entry wants one int64 per byte; a returned input that shares its buffer with its output; a build target
  for the row adapter `nodus/tools/turing_row_tool_compiler.py`.
- Whether Oracle's 182 row libraries include the Python rows: they do not. The house log shows the kit planter going
  without each one ("was not built there: CMake Error"). Ignore the earlier message that suggested otherwise.

One item of your proposal is not on that list: the result-type conversion (`energy_strategy` returns int64 where four
ports say float64 or uint8, and the adapter refuses the disagreement). Tell the main session in your next report so
that it is owned by someone.

Dataclass state belongs to `compiler-row-gaps`, not yet started. Every merge, every Nodus build, Oracle and any restart
belong to the main session.

## 7. Order of work from here

1. Copy the scratch-only evidence into `python-rows-tools\` (O22).
2. Write the expected values for the ARM libraries and send them (O18).
3. Re-run the four test files and the concordance audit; write the hazards entry (O17).
4. Send the dataclass repros with their current results (O21).
5. Submit the seven never-submitted callables, one compile at a time, and record each result (O10, O12, O13, O14, O15).
   This comes before further repairs, so that the choice of repair rests on all 15 rows.
6. The bytes stops that need no decision: `len`, `join`, `bytes([...])`, the comprehension (O7), then `_lanes` and
   `home_cycle` (O9), `unpack` (O8).
7. The entry-function constant rebinding (O4) and the second bytes test (O16).
8. Words lowering (O6), after the owner answers 8(a); then `print_packet` (O5), the three cycles (O10), slime (O11).
9. Route 2 to a proven conclusion (O19), then the route 3 proposal (O20).
10. Diagnose the two long compiles (O2, O3).
11. `freight_lift_control.step` once the dataclass session has landed (O1).

## 8. Needs the owner

**(a)** Should `struct.pack`, `struct.iter_unpack`, `np.frombuffer` and `ndarray.tobytes` go in as new
`PYTHON_IDENTITY_PROGRAMS` entries built on the existing `shl` / `shr` / `bitand` / `bitor` / `bitcast` operators, with
`bitcast` widened to 64-bit pairs, or by another route?
- Your recommendation: the former. Note to the owner that no existing entry takes its meaning from a literal format
  argument, so this adds that ability, and that the extraction contract has no action pointing a C-implemented standard
  library call at Python source.
- Owner's answer: none yet. Meanwhile do steps 1 to 7 of section 7.

**(b)** What should run `fab_chips.fabricator_pickup_row` (module-global job controller and server),
`_nodus_studio_sampled_visibility.sample` (module-global scene from a folder on disk) and `speaktome_bridge.exchange`
(a live HTTP service) off this PC: shipped files (route 2), pulled repositories (route 3), or nothing?
- Your recommendation: none given, and you owe one (O19, O20). Consider also `_nodus_dt_policy.steer`, which keeps
  state in a module global.
- Meanwhile: all compile work on the other rows continues.

## 9. Rules that apply to this task in particular

- **One compile entry, never the interpreter lane.** Only `lower_ast_source_to_ssa`. `call_dll.py` and `row_energy.py`
  run the Python function in CPython as the reference; that is not the compiler's interpreter lane, which stays unused.
- **Valid Python must compile.** Do not edit `fab_chips.py`, `fab_kpath.py`, `machines.py` or a row's `.py` to get past
  a stop. Reduced repros are for tests; a reduced repro passing does not make a row compile.
- **One compile at a time; stop over two minutes and report.** Whole-module submissions are the likely breach.
- **No broad test sweeps.** Run named files.
- **Fix identities, not intermediaries.** Your stops are concordance findings: repair the pass that wrote the record.
- **Never patch generated content.** No hand edits to a generated binding, `.ll` file or wrapper to make a row load.
- **Use system `python` 3.11,** not `turing/.venv`; no pip installs.
- **Checkout system only.** No `git worktree add`. On `F:`, do not use copied checkout folders.
- **No Nodus build, no house restart, no push, no deletion, nothing on Oracle.**
- **No new build directories and no logs in a repository.** Libraries and outputs stay in your scratch folder.
- **Never print or commit a key or token** (relevant to `speaktome_bridge` and route 3).
- **Plain words.** Say "tensor law" or "tensor row"; name stops by function and message.

## 10. What your next report must contain

The main session asked for at most 20 lines for the bytes work; send that, and put the detail in your note. It must state:

1. All 15 rows, each with one of: compiled (both targets, parity numbers, what ran where) or the exact stop (message,
   seconds, construct). No row may read "not tried".
2. Your branch head and each new commit, and that nothing was pushed; the 17 foreign commits a merge would carry.
3. For each compiler change: the test name, the command, the pass and failure counts, at which commit.
4. The result of the four test files and the concordance audit after `618cfe89a` (O17).
5. The second bytes test: passing, with what it now checks, or why not.
6. Words lowering: which of the four calls lower, with a byte-for-byte run; or the owner question still open.
7. Each ARM library: full path, inputs, expected outputs.
8. Which scripts and repros are preserved, and where.
9. Route 2: per row, files, size, packages, Linux ARM verdict, and how it was proven by running.
10. Route 3: the written proposal, or the sentence from the owner that removes it.
11. The result-type conversion, raised with the main session.
12. The repros sent for the dataclass session, with current messages.
13. For every item of section 4 still open: what you tried, where it stopped, and what is needed to finish.

## 11. The owner's answers, 2026-12-24 evening (these override section 8 where they differ)

The owner answered the gathered questions with "all your picks" (the main session's recommendations), with one
exception about the soil banks. For this task that means:

- `struct.pack`, `struct.iter_unpack`, `np.frombuffer`, `ndarray.tobytes`: **yes**, as new identity-table entries built on the existing shift, mask and bitcast operators, with bitcast widened to 64-bit pairs.
- The three rows that cannot compile by their nature (`fabricator_pickup_row`, `_nodus_studio_sampled_visibility.sample`, `speaktome_bridge.exchange`): **they stay on this PC for now**; kits go without them elsewhere, as today. You still owe the written proposal (what each would need to run elsewhere), so the owner can change this later on facts.
- The compiler session for dataclass state is **approved to start**.

Do not ask any of these again. A question that is still listed as unanswered stays open.
