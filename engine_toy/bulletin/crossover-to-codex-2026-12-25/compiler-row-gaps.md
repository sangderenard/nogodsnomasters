# compiler-row-gaps: crossover to Codex

Written 2026-12-25, evening, by the session that did this work. Times are local unless marked UTC. "Checked today"
means a command was run on 2026-12-25 and its output read. "By reading" means nobody ran it.

**The one thing to know first: everything is on Turing `main`.** You need no other branch, no folder of ours and nothing
outside `main` and this crossover folder. Two parts on `main` are **unfinished**: reading a returned dict by key, and two views of one class
field. Section 3 says what each still gets wrong. Neither has had the check set or the test files run on it.
(Coordinator, 22:40: both are on `main` now, `17bd579fb` and `f866a75b1`, with the unmarked test file. Run on them: the class-field file and
`test_class_record_identity` 12 of 12 and 26 of 26; `test_ir_sequence_tables` fails only on names in your list of known failures. Ten more older
branches came in after them; `leftover-work.md` lists them.)

In one paragraph: Nodus (the graph program) has rows written in Python. The Turing compiler should turn them into native
libraries, and stops on most of them. This task repairs the compiler where it stops. The first part, objects made from
`@dataclass`, is largely working and is on `main`. No further
Python row compiles yet because of it: 3 rows are native, 12 are not, the same as before.

## 1. The task

The quoted messages below name branches, folders and notes of the sessions that did this work. They are history. Do not go
there: section 3 lists what you use instead.

### 1a. The brief, word for word (main session, 2026-12-24 17:10 local, 22:10 UTC)

> Background (from the session that started this one):
> This workspace (`C:\dev\Powershell`, being copied to `F:\nogodsnomasters` on a new drive) is the SpeakToMe project. Turing (`C:\dev\Powershell\turing`, its own Git repository, default branch `main`) is a Python compiler: Python source is lowered to SSA and built into native libraries. Nodus (`nodus/`, C++) is a graph runtime of tables and rows that runs a game house on this PC and shares work with a Linux ARM server (Oracle) and with Modal. Fifteen of the house's rows are written in Python and import this PC's Python tree, so they cannot run on the other machines. The owner's order was to try compiling them with Turing first: "you could try using the turing compiler on the engine sim core pieces we use", and "if you run into compiler problems launch a subconvo to try to bring the compiler up where is needs to be". You are that sub-conversation. Another session ("chip-rows-turing", branch `python-rows-compiled`) tried the rows: 4 of 15 compile, and it wrote down where the compiler stops. It keeps the rows themselves, the row adapter and the runs on ARM; you own the compiler changes. The main session ("operator-claude") started you; it owns every merge into `main`, all Nodus builds, the running house and Oracle, and it answers your questions. The owner approved small Turing compiles for this work on 2026-12-24. The PC was restarted today, the house is down, and a file copy to the new drive is running, so keep disk use modest. Report honestly: reading code or a syntax-only pass is "not checked".
>
> Task:
> Bring the Turing compiler far enough that Nodus's Python rows, and the `engine_toy` objects they use, compile through its one sanctioned entry. Your full instructions are already written; read them before anything else, in this order:
>
> 1. `F:\nogodsnomasters\engine_toy\bulletin\continuations-2026-12-24\00-read-first.md` (machine state, the two drives, who owns what, what does and does not count as a check, the owner's decisions).
> 2. `F:\nogodsnomasters\engine_toy\bulletin\continuations-2026-12-24\compiler-row-gaps.md` (your task, item by item: 23 owed items O1 to O23, each with what "done" means and a first step; section 11 holds the owner's answers and overrides section 8).
> 3. `C:\dev\Powershell\turing\AGENTS.md` and the opening of `C:\dev\Powershell\turing\TEST_BASELINE_AND_HAZARDS.md`.
> 4. The rows worker's note it draws on: `C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41\python-rows-compiled-handover-2026-12-24.md`, and the saved copy of its small test programs in `F:\nogodsnomasters\engine_toy\bulletin\continuations-2026-12-24\saved-scratch\chip-rows-turing\` (`bytes_cases.py` and others).
>
> The task in short, in this order:
> - First: `@dataclass` instances as mutable objects in compiled code. Today a dataclass method that stores into `self` followed by a field read is refused (`record_stored_by_call`), a dataclass with a bare `list`, bare `dict`, quoted annotation or `list[Record]` field is refused whole (`machines.Machine` has seven), and `freight_lift_control.step` stops at `pack.oil_l`. The refusal is in `_class_schema_from_ast` in `src/transmogrifier/graph/graph_express2.py` (near line 2082). Carry dataclass fields on the compiler's EXISTING instance-state route (the one an authored `__init__` class already uses; your report names where it was found by reading and says it is not verified). Do not invent a second route. If no existing route can carry it, stop and say so with the evidence.
> - Then: bytes read and written as words (`struct.pack`, `struct.iter_unpack`, `np.frombuffer`, `ndarray.tobytes`) as new `PYTHON_IDENTITY_PROGRAMS` entries built on the existing `shl`/`shr`/`bitand`/`bitor`/`bitcast` operators with `bitcast` widened to 64-bit pairs. The owner approved this route.
> - Then: the smaller stops listed in your report, and the two compiles that did not finish in two minutes, which you diagnose as suspected loops (sample the stack; do not wait them out).
>
> Hard rules for this task:
> - The only compile entry is `src.compiler.fortran_c_shell.lower_ast_source_to_ssa`. Never run the interpreter lane. Valid Python must compile: never rewrite a row's or `engine_toy`'s Python to get around a refusal.
> - One compile at a time, seconds long; stop anything over two minutes and report it. No broad test sweeps: run the named tests for what you touched.
> - `tests/test_class_construction_refusals.py` pins the dataclass refusal on purpose. Do not edit or delete it. Add new tests beside it, and tell the main session exactly which of its assertions your change contradicts; it may be replaced only after that is acknowledged.
> - You may change files under `turing/src/compiler`, `turing/src/transmogrifier`, and `turing/src/common/tensors/topological_reducer.py`, plus tests. Nothing in Nodus, nothing in `engine_toy`.
> - Do not touch the other agent's uncommitted compiler work at `C:/Users/alber/.codex/worktrees/native-ray-cross-diagnostic/turing`.
>
> Where to work: open a checkout through the SpeakToMe checkout system (`checkout_open`) for Turing, branch `claude/row-compiler-gaps`, and bring it to the head of the existing local branch `python-rows-compiled` (`618cfe89a`) with a fast-forward merge inside the folder, since `checkout_open` starts from the pushed default. Never make a working folder by hand. If the checkout connector does not answer, say so in one line to the main session and use the time to do the reading and to write the smallest repro program for each owed item (those need no checkout).
>
> Done, for the first report back: for O1 to O3, either a dataclass case that compiles through the one entry with a named test that passes (command, count of failures), or the exact place and reason the existing route cannot carry it. Say for every item whether it is committed, test passed, or only read. Keep that report to 30 lines.
>
> Shared notes folder for this group of sessions (outside the repo; read siblings' notes there, leave hand-over notes or large findings there instead of pasting them into messages): C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41

The brief points to `F:\nogodsnomasters\engine_toy\bulletin\continuations-2026-12-24\compiler-row-gaps.md`. That file
describes each item O1 to O23 (section 4), and is still the reference for them. Its section 7 (order of work) is
replaced by the order in the brief above, and its section 8 (questions) by the owner's answers in its section 11.

### 1b. The owner's own words

| Date | Words | Meaning here |
|---|---|---|
| before 2026-12-24 | "if you run into compiler problems launch a subconvo to try to bring the compiler up where is needs to be, we need to be using more fable to get more done" | why this task exists |
| before 2026-12-24 | "get the raw engine works and python compiling farther" | the aim |
| before 2026-12-24 | "you could try using the turing compiler on the engine sim core pieces we use" | the aim |
| 2026-12-24 evening | "all your picks" | approves the main session's recommendations; section 7 lists the ones for this task |
| 2026-12-25 | "keep that compiler work exploring solutions to its own problems" | carry on through the list |
| 2026-12-25 evening | "codex is going to take over all lanes with continuation documents from all sub agents and a coordinator's report from you with instructions to create a conversation tree matching this one and carrying on where it left off. ... we can burn down these credits getting things done and making the crossover documents" | this document |
| 2026-12-25 evening | "Yes, tonight", to the main session's question "Give me a standing yes tonight for merges, full lays, short Turing compiles and pushes?" | short compiles allowed that night only; merges and pushes stayed the main session's |
| 2026-12-25 evening | "sorry you can get everyone's documents finalized and their work stopped and everything merged and pushed" | why the last check was kept short |
| 2026-12-25 21:21 | "YOU ARE RELINQUISHING ALL YOUR WORK. ... YOUR WORK AND ALL YOUR DOCUMENTATION IS TO BE PRESENTED TO THE COORDINATING CONVERSATION TO PRESENT WITH PROMPT TO CODEX. ... YOU ARE TO LEAVE A JOB THAT IS READY TO OCCUPY" (said in another conversation, passed on to all) | this session is over; the lane is yours |
| 2026-12-25 evening | "get all work merged all of it as incomplete as any of it is, everything at the bleeding brink on the default of the repos" (to the main session) | why two unfinished repairs are on `main` |

### 1c. Later instructions from the main session, word for word

These are the main session's words, not the owner's, except where they quote the owner.

**2026-12-25 01:22 UTC**

> From the main session: the drive switch is done. `C:\dev\Powershell` is now a link to `F:\nogodsnomasters` (fast drive); every path is unchanged. You were stopped for the switch a few minutes into your first turn. Start again at full speed from your brief and `F:\nogodsnomasters\engine_toy\bulletin\continuations-2026-12-24\compiler-row-gaps.md` (section 11 has the owner's answers).
>
> New since your brief:
> - The SpeakToMe checkout connector answers again, so open your checkout now (`checkout_open`, Turing, branch `claude/row-compiler-gaps`, fast-forward it to `python-rows-compiled` at `618cfe89a`). A folder `claude__row-compiler-gaps` may already exist from your first minutes: check it with `git status` and reuse it.
> - The rows session (`chip-rows-turing`, `local_594daa75-9bd4-4d2c-815b-a75bd00bc9aa`) has 40 small repro cases in one file with a runner and is sending you the path. Use them as your test inputs rather than writing your own.
> - That session also compiles; two compiles at once run several times slower. If a compile is slow, check whether another is running before calling it a loop.
> First report (30 lines or fewer): dataclass state items O1 to O3, each as committed, test passed (command, failure count), or the exact place the existing route cannot carry it.

**2026-12-25 02:50 UTC**

> From the main session: the checkout service answers again; commit what you were holding through your checkout, then carry on with the dataclass state items. Report each as committed, test passed (command and failure count), or the exact place the existing route cannot carry it.

**2026-12-25 21:07 UTC**

> From the main session, on the four assertions in test_class_construction_refusals.py: yes, replace them on your own branch. The owner's standing rule is that valid Python must compile, so a refusal of a program that now matches Python is no longer the right expectation. This is my decision, not a new word from the owner.
>
> Conditions:
> - Replace only those four, each with a test that compiles the same program and compares its results with Python on several inputs, including the edge that made it refused before.
> - Keep every other refusal in that file as it is. Name the four, old and new, in the commit message.
> - Commit only after the 240 probes and the 14 test files show no new fault, with the field-loop fix and its test in the same commit.
>
> I am not merging claude/row-compiler-gaps at any commit so far. When there is one you consider safe, name it, say what it was checked against, and say what is still refused. Then go on with the string-key read of a dict result and the freight row, as you planned.

**2026-12-25 22:06 UTC**

> The owner's word, exactly: "keep that compiler work exploring solutions to its own problems". So carry on as you planned: the 240 probes and the test files, one commit with the field-loop fix and the four replaced tests if nothing new fails, then the string-key read of a dict result, the freight row, and the rest of your list. Nothing of yours is merged until you name a commit you consider safe and say what it was checked against. Note: I am merging into Turing main, exporting the house and laying it now, so keep to one compile at a time, as you do.

**2026-12-26 01:24 UTC**

> From the main session: Codex takes over every lane soon, so I need a crossover document from you, and please keep working meanwhile. The owner, word for word: "codex is going to take over all lanes with continuation documents from all sub agents and a coordinator's report from you with instructions to create a conversation tree matching this one and carrying on where it left off. ... we can burn down these credits getting things done and making the crossover documents".
>
> What it must hold: F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\_what-each-document-must-hold.md (read it first). Write F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\compiler-row-gaps.md straight into that folder; commit nothing in that checkout, I commit it.
>
> Order: write the document now while your 16 test files run, then, when they report, make the single commit if there are no new failures, update the document, and carry on with the string-key read of a dict result and the freight row. Say plainly which commit is the first one safe to merge, or that there is none yet.
>
> One new stop for your list, from chip-rows-turing today: the dyno cell stops after 44 s because the compiler has two descriptions of the class field `_node_conditions` (engine_cycle_sim.py declares it with a type at line 905 and assigns it without one at 1572 and 2578) and refuses to choose. That is ordinary Python, so it is the compiler's to fix. The exact error and the rule's place are in chip-rows-turing's hand-over note in the shared notes folder (python-rows-native-callout-python-2026-12-25.md or the compiled-handover beside it). Also on your list from there: a slice returned from the row, a row's own bytearray beside a second result, numpy frombuffer/tobytes on bytes, an int parameter given a uint8 port. Rank these by how many of the 12 Python rows each one unblocks. The rule of one short compile at a time stays; no push, no merge.

**2026-12-26 01:30 UTC**

> From the main session. I asked the owner "Give me a standing yes tonight for merges, full lays, short Turing compiles and pushes?" and they answered "Yes, tonight". For you: short Turing compiles are allowed tonight, one at a time, and you have first claim on that slot; chip-rows-turing gives way to you. When your branch has a commit you call safe to merge, tell me its hash and the test results: I review and merge it into Turing main tonight and rebuild the native rows after it. Merges and pushes stay mine.

**2026-12-26 01:32 UTC**

> From the main session: your document is what was asked for; I checked it against the branch. One correction for sections 3 and 9: Codex signs in as operator-codex and cannot use our checkout folders or claude/... branches directly. The first message must tell it to open its own checkout (checkout_open, Turing, branch codex/row-compiler-gaps) and checkout_merge from claude/row-compiler-gaps, and name our folder only as the place where uncommitted work may still lie. If your last step is not committed when you stop, say that Codex applies your saved patch there. I will tell the owner about the four replaced refusal tests. Carry on with your list.

Replaced: the brief's "Do not edit or delete" the pinned refusal test. The main session acknowledged four named
replacements (message of 21:07 UTC above). Every other refusal in that file stays.

### 1d. What done looks like

Each item O1 to O23 is closed by: a program that failed before, a test that compiles it through
`src.compiler.fortran_c_shell.lower_ast_source_to_ssa`, builds it and compares it with ordinary Python on several
inputs, and a commit. An item that cannot be closed is reported with the file, function and exact message where it stops.
The whole task is done when the 12 remaining rows compile, or each has such a report.

## 2. State

The work for O1 to O4 was committed up to `763ae2e23`, and all 373 check programs and 16 test files were run on that commit.
`c0485bdd0` added what `main` then held, and is on `main` since `1e7c6585b`. The two unfinished repairs came on top of that. O5 to O22 are not
started.

### The check of `c0485bdd0`, before it went to `main`

A short check, kept to about 15 minutes on the owner's word to stop. In this table "main" is `main` as it was then, `503a33d88`,
without this work. It was made without the two unfinished repairs.

| Programs | `763ae2e23` | `c0485bdd0` | `main` |
|---|---|---|---|
| all 373 | 235 right, 134 refused, 4 wrong | not all run | not all run |
| 12 that `main` gets wrong | 12 refused | 12 refused | 12 wrong |
| the 4 known wrong ones | 4 wrong | 4 wrong | 4 wrong |
| 47 others refused on the branch | 47 refused | not run | 47 refused |
| 4 of the 235 right ones | 4 right | 4 right | not run |

So 20 programs ran on `c0485bdd0`, each with the same result as on `763ae2e23`, and 63 ran on `main`, none of them right.

| Test files on `c0485bdd0` | Result |
|---|---|
| test_class_construction_refusals | 7 passed |
| test_record_field_rebinding | 10 passed |
| test_python_row_scalar_ports | 6 passed |
| test_native_conditional_call_result | 1 passed |
| test_frame_aliased_result_concordance | 4 passed |
| test_mapping_get_normalization | 3 passed |
| test_stored_callable_defaults | 7 passed |

**Not run on `c0485bdd0`:**
- 9 of the 16 test files: `test_row_dataclass_state` (150 tests, 39 min), `test_loop_composer`, `test_precompile_to_ssa`,
  `test_native_authored_snapshot`, `test_record_return_site_identity`, `test_ssa_object_operations`,
  `test_precompile_contract_rows`, `test_ir_sequence_tables`, and `test_ssa_optional_values`, which was cut off by the time limit.
  All ran on `763ae2e23` with no new failure.
- 353 of the 373 programs on the merge.
- 75 programs that the branch refuses, on `main`. If one of them is right on `main`, it is now refused. None of the 63 that ran is.
- The three native rows on the merge.

Why the short check is worth something: apart from the branch's own changes, `main` differs in the compiler only in how the C
launcher is written and built, the Fortran failure packet, the CPython call-out runtime and the loading of torch, none of which is lowering.

"Refused" below means the compiler stops with a named message instead of building a wrong library.

| Item | What | State | How far |
|---|---|---|---|
| O1 | A method stores into `self`, then a field is read | half | Works on the existing instance-slot route: methods, free functions, second names for one object, objects held by objects, loops, returned objects. Commits `fc4352d62` to `56b347ec4` plus the last step. **Not done:** a method that loops on its own field. **Unfinished on `main`:** reading a returned dict by a string key (section 3) |
| O2 | A dataclass with a bare `list`, bare `dict`, quoted type or `list[Record]` field | half | The object can be built, passed and returned. **Not done:** appending to, changing, searching or comparing the list or dict through the field; it is refused |
| O3 | The result of a factory call has a class | half | `cabinet().hpu`, then reading and writing its fields, works in the probes. **Not done:** `freight_lift_control.step` itself has not been tried on this code. Reading a returned object's list or dict is refused |
| O4 | The pinned refusal tests | done, committed in `763ae2e23` | Four replaced after acknowledgement, the rest unchanged; 7 passed |
| O5 | `struct.pack` | not started | Route approved. Order of work put O1 to O4 first |
| O6 | `struct.iter_unpack` | not started | the same |
| O7 | `np.frombuffer` | not started | the same |
| O8 | `ndarray.tobytes` | not started | the same |
| O9 | A comprehension of array slices (`fab_kpath.unpack`) | not started | not reached |
| O10 | `isinstance(x, (bytes, bytearray))` over a bytes port (`fab_chips._lanes`) | not started | not reached |
| O11 | A dynamic list returned through a call (`fab_chips.home_cycle`) | not started | not reached |
| O12 | probe case `A_branch_const_then_int` | not started | not reached |
| O13 | probe case `B_compare_and_assign` | not started | not reached |
| O14 | `return len(request)` at the entry | not started | not reached |
| O15 | A comprehension over `data = bytes(request)` | not started | not reached |
| O16 | `b"".join(<generator>)` | not started | not reached |
| O17 | `bytes([..])` | not started | not reached |
| O18 | `office_printer.print_packet` | not started | Newer stop than the brief's: no call record reaches `order` of `print_single_sheet(*packet)` |
| O19 | `_nodus_slime_stage.stage` | not started | Stops on the bytes snapshot |
| O20 | `_nodus_dt_policy.steer` did not finish | not started | Not finished in 240 s in the rows session's run; not sampled by me |
| O21 | Whole-module `fab_chips.py` did not finish | not started | Not finished in 260 s in the rows session's run; not sampled by me |
| O22 | The two older bytes tests | not started | `tests/test_dynamic_byte_tensor_view.py::test_public_octets_same_dtype_uses_proved_dynamic_sequence_view` fails. It asserts `value_aliases[8]`, but the aliases are now `{4: 0, 5: 0}`; then it assigns into `page.cells`, a read-only view (`packed_edges.py:451`). Reported by the rows session |
| O23 | Close-out for each gap | half | Tests, hazards notes and a baseline exist for O1 to O4. The final report is not written |

Why O5 to O23 are untouched: each repair of O1 to O3 exposed programs that then built and gave wrong answers. Those had
to be found and repaired or refused first.

Nothing here is running in the house or played.

### The commits

Repository Turing. All of these are on `main`; the last column says why none of the earlier ones should be gone back to.

| Commit | What | Fault it had by itself |
|---|---|---|
| `fc4352d62` | Dataclass objects on the slot route | a function that reads a field before calling something that stores it gives the wrong answer |
| `f24338fb2` | Repairs faults that exposed | the same |
| `54268cc06` | Objects a function returns; field reads in execution order | the same |
| `909ec9241` | Direct writes reach the calls that receive the object | the same |
| `76b49f39d` | Objects held by objects | the same |
| `56b347ec4` | Field reads keep their value across a later store | a `while` loop whose test reads a stored field never ends |
| `763ae2e23` | Loop tests load again; returned objects' lists refused; bare `list` and `dict` fields; the four replaced refusal tests | none known that `618cfe89a` did not have |
| `c0485bdd0` | `main` (`785f14616`) merged in; no conflict | none known, on the partial check above |

## 3. Where things are

| What | Where |
|---|---|
| The code | Turing `main`. Your own checkout of it: see "Getting the work" |
| Turing's repository on this PC | `F:\nogodsnomasters\turing` (`C:\dev\Powershell` is a link to `F:\nogodsnomasters`). Do not work in it directly |
| Notes on every step, with tables of right and wrong programs | `docs\hazards\20261225T015126Z_claude-row-compiler-gaps.md` in Turing |
| Tests | `tests\test_row_dataclass_state.py` (150), `tests\test_class_construction_refusals.py`, `tests\test_two_partition_field_declaration_views.py` in Turing |
| The rows' list, their small programs and their tools | `tools\python_rows\` in Turing: `ROWS.md`, `REPROS.md`, `submit_row.py`, `row_energy.py` |
| Everything else this lane needs ("the saved folder") | `F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\saved-scratch\compiler-row-gaps\` |
| Item descriptions O1 to O23 | `F:\nogodsnomasters\engine_toy\bulletin\continuations-2026-12-24\compiler-row-gaps.md` |

**Getting the work.** `checkout_open` with repository Turing, branch `codex/row-compiler-gaps`. It starts from `main`, which holds
everything. In it, `git log` must show `c0485bdd0`.

**What is in the saved folder**

| Name | What |
|---|---|
| `o1_probe.py`, `mini.py`, `gcases.py` | 695 small programs and their runner; `gcases.py` holds the 16 for returned lists and dicts |
| `names.txt`, `sweep-2026-12-25.txt` | the 373 programs used as the check set, and their results on `763ae2e23` |
| `many.sh`, `names.sh`, `baseline-618cfe89a\` | run many programs; run test files and show only failures the original code did not have |
| `head_plugin.py` | lets the probe use the compiler of an older commit |
| `row_freight.py`, `probe.py`, `parity.py` | the freight row, and what it needs |
| `nodes.py`, `formals.py`, `chwatch.py`, `observers\` | print one thing while a program compiles: its graph, its inputs, its calls. The first line of each says which |
| `merge-c0485bdd0\` | the outputs of the comparison in section 2 |
| `unfinished-returned-dict\`, `unfinished-class-field-views\` | the two unfinished repairs as patches against `c0485bdd0`, and the test file that belongs to the second |
| `notes-from-the-rows-session\` | the two notes the brief and section 5 refer to |
| `REPROS.md` | the rows session's list of small programs |
| `uncommitted-after-56b347ec4.patch` | an older copy of what became `763ae2e23`; not needed |

### The two unfinished repairs on `main`

The coordinator is putting both on `main` from the saved patches, late on 2026-12-25; at 21:28 they were not there yet. To see that they are there:
`git grep -n _returned_mapping_ids -- src` and `git grep -n same_authored_class -- src` must each find something. If one does not, apply
its patch with `git apply`. Both apply together to `c0485bdd0` and to `main` at `755e56118`, tried without changing either. They touch different files. **They were never run together, and no check program outside these lists has run on either.**

**A. Reading a returned dict by key** (`fortran_c_shell.py`, `glsl_deployment_strategy.py`, `ir_sequence_tables.py`,
`resident_sequence_materialization.py`)

| Program in `gcases.py` or `o1_probe.py` | Result with the repair |
|---|---|
| `g_dict_str_int`, `g_dict_str_ann`, `g_dict_int`, `g_dict_len` | right, 16 inputs each |
| `d_local`, a local dict of floats | right, 25 inputs; run with the first part of the repair only |
| `h_mixed`, floats beside one bool, the shape the freight row returns | **refused**: "column 0 is declared a key but holds 'unknown'" |
| `d_free`, float values, parameters without types | **refused** (`missing_source_value_class`); run before the last part of the repair |
| `d_free_both`, `d_init_method`, `L_method_dict_result`, `M_factory_method_dict` | **not run with the repair**. Refused before it |
| `h_two_calls`, `h_store_after`, `h_loop`, `h_formal`, `h_two_returns`, `h_get`, `h_missing` | **never run**. Any of them may build and give a wrong answer |

It has no tests of its own yet. It also changes programs that worked before: a dict display returned to a caller is now
growable storage in both functions. No test file was run on that.

**B. Two views of one class field**, the `_node_conditions` rule (`_class_schema_from_ast` in `graph_express2.py`). An assignment
without a type states no type, so it cannot contradict another view of the same class, meaning one whose `class` statement stands at the
same place in its module. Two different types still disagree, and so does a class of that name written elsewhere.

- Checked: its test file with the six expected-failure marks taken off, plus one new test, and `tests/test_class_record_identity.py`: all pass.
- No program is known that it gets wrong. **Not checked:** the dyno cell it was written for, any compile at all, and every
  other test file.
- The test file on `main` came (`d2e8c316d`) with six strict expected-failure marks. With the repair in place those six report as
  failures ("XPASS(strict)"). The version without marks is in `unfinished-class-field-views\`; it must replace the one on `main`, if that still has the marks.
- `tests/test_partition_field_declaration_view.py::test_partition_view_then_complete_class_reads_the_annotation` fails at line 55
  with and without it.

### What else came onto `main`

On 2026-12-25 at 21:27 `main` also received eight merges of other branches (`672a0eb2e` to `755e56118`). Two are in the same area as this work: `9de6f4d85`
(reading a field of an object a function builds itself) and `c199b462a` (storing the exit field of a returned object). No check program and no
test file of this lane has run on `main` with them.

The test runs write logs under `artifacts\identity_logs\` in the checkout they run in, up to 1.3 GB.

## 4. How to work here

- Python is the system one, 3.11 with `llvmlite`:
  `C:\Users\alber\AppData\Local\Programs\Python\Python311\python.exe`. Not `turing\.venv`.
- Run from your own checkout folder. No environment variable is needed.
- Git needs `git -c safe.directory='*' ...` here.
- The source files have Windows line endings. Keep them.
- One compile at a time on this PC, across all sessions. Stop anything over two minutes. Do not edit compiler files while
  tests run.
- Never run the interpreter lane, the whole test suite, the corpus or the fuzzer.
- Never write a value number into a test: they change between runs of the compiler.
- Do not touch `C:\Users\alber\.codex\worktrees\native-ray-cross-diagnostic\turing`: another agent's uncommitted work.
- Commit on your own branch, `codex/row-compiler-gaps`. Pushing needs the owner, merging is the coordinator's.

The scripts are for Git Bash. From the checkout, with

```
D="F:/nogodsnomasters/engine_toy/bulletin/crossover-to-codex-2026-12-25/saved-scratch/compiler-row-gaps"
```

| Purpose | Command | Time | Good output |
|---|---|---|---|
| One program, built and compared with Python | `python -u "$D/o1_probe.py" L_method_dict_result --build` | 5 to 60 s | `BUILT` and no `MISMATCH` line. `STOP` is a refusal, with its message |
| Several programs | `bash "$D/many.sh" NAME NAME ...` | the same each | one line each |
| The check set | `bash "$D/many.sh" $(cat "$D/names.txt")` | about 75 minutes with nothing else compiling; run in the background | compare with `sweep-2026-12-25.txt`: 235 right, 134 refused, 4 wrong, without the two unfinished repairs |
| The same program on an older compiler | put `O1_HEAD=1 O1_REV=618cfe89a` before the command | the same | tells whether a fault is new |
| Test files, new failures only | `bash "$D/names.sh" mytag test_class_construction_refusals test_precompile_to_ssa` | see below | no `NEW FAILURE` line |
| One test | `python -m pytest -p no:cacheprovider -q tests/test_row_dataclass_state.py -k loop_test` | seconds to minutes | `passed` |
| The freight row | `python -u "$D/row_freight.py" actuators,bench,freight_access,machines` | stops itself near 118 s | `LOWERED`; anything else is the next stop |
| A new notes file | `python tools/hazards_log.py new` | 1 s | a file in `docs/hazards/` |

Other options of `o1_probe.py`: `--dump` (print the program's SSA), `--audit` (print the final findings), `--trace`.

Test file results on `763ae2e23`, before it went to `main` (section 2 says which ran again):

| Test file | Result | Same failures as the original |
|---|---|---|
| test_class_construction_refusals | 7 passed (105 s) | yes |
| test_row_dataclass_state | 150 passed (39 min) | new file |
| test_record_field_rebinding | 10 passed (3 min) | yes |
| test_python_row_scalar_ports | 6 passed (81 s) | yes |
| test_native_conditional_call_result | 1 passed (23 s) | yes |
| test_frame_aliased_result_concordance | 4 passed (2 s) | yes |
| test_precompile_to_ssa | 9 failed, 136 passed (16 s) | yes, the same 9 |
| test_loop_composer | 20 failed, 97 passed (4 min) | yes, the same 20 |
| test_native_authored_snapshot | 6 failed, 1 passed (3 min) | yes, the same 6 |
| test_record_return_site_identity | 9 failed, 8 errors, 1 passed (6 min) | yes, the same |
| test_ssa_object_operations | 20 failed, 13 passed (11 min) | yes, the same 20 |
| test_ssa_optional_values | 3 failed, 14 passed (4 min) | yes, the same 3 |
| test_precompile_contract_rows | 1 failed, 7 passed (50 s) | yes, the same one |
| test_ir_sequence_tables | 11 failed, 45 passed (4 min) | yes, the same 11 |
| test_mapping_get_normalization | 3 passed | yes |
| test_stored_callable_defaults | 7 passed | yes |

The names of the failures were compared, not only the counts.

`tests/test_loop_composer.py::test_declared_tuple_parameter_resolves_isinstance_schema_guard` is left out by `names.sh`:
it did not finish in ten minutes, on the original code either.

A row can also be compiled the way Nodus does it: `nodus_row_build <row>.pyabi --turing=<Turing checkout>` with
`PYTHONPATH=C:/dev/Powershell/engine_toy`. That is from the rows session's note; I have not run it.

## 5. What was learned

### How objects are carried

There is one route, and it is the one classes with a written `__init__` already used. A field of an object is a numbered
slot; a read is a load, a write is a store. `_normalize_dataclass_constructor` (`ast_control_normalization.py`) writes out
the `__init__` of a dataclass that needs it. `_inject_field_slot_access` (`precompile_to_ssa.py`) puts in the loads and
stores. The reducer decides which calls may store into an object (`parameter_may_store`, `callee_may_store`,
`held_object_may_store`). Do not add a second route.

### Mistakes that cost time

- **A refusal removed too early gives wrong answers.** `fc4352d62` let more programs through than the slot route could
  carry. After each change, run the check set and compare it with the last list. Do not trust the tests alone.
- **A load may not be reused in a loop's test.** The test runs again after the body, so it must load again
  (`loop_test_reads`). `56b347ec4` missed this.
- **A returned object does not bring its list or dict with it.** Reading it gave a length of 0. This was already wrong at
  `618cfe89a` for `list[int]` and `dict[int, int]`. It is refused now (`returned_collection_read`). The final check had
  missed it because the empty input was marked as accounted for (`compiler_frame_orphaned_descriptor`,
  `fortran_c_shell.py`, near line 24177).
- **My list of probe names was typed by hand and was incomplete.** Build it from the table in `o1_probe.py`.

### Wrong answers known and not repaired

All four give the same number of wrong answers at `618cfe89a`, so this work did not cause them.

| Probe | Wrong | What |
|---|---|---|
| `D_uint8_and_not`, `E_int64_and_not` | 45 of 125 | `a and not b`. Cause not known. It may be how the probe passes the flag, not the compiler |
| `init_put_plain`, `init_put_return` | 12 of 16 | A class with a written `__init__` is stored into through a parameter with no type |

### Refused by name

- A method that loops on its own field: `while self.n < 9: self.n = self.n + 2` (`loop_test_field_reload`).
- Reading a returned object's list or dict (`returned_collection_read`).
- A returned object with exactly one number beside a list.
- Writing number fields of a returned object that also holds an object, or whose factory has no return type
  (`returned_object_write`).
- `acc: Acc | None = None` left at its default.
- Appending to, setting in, searching or comparing a bare `list` or `dict` field.
- One object given to two parameters of a call.
- A dataclass with a base class, `__post_init__`, decorator arguments, or a default that is not a literal.
- `float32` slots.
- Reading a returned dict by a string key, in the shapes section 3 lists as refused.

### The 12 rows, and what unblocks them

The row list is the rows session's, run on 2026-12-25 (`tools\python_rows\ROWS.md` on `main`). The counts below come **from reading
the rows' source and that session's stops, not from a compile**. A row usually has several stops, one behind another, so
**no single repair below is known to make a whole row compile**. The dyno cell is a 13th row, not in that list of 12.

| Rank | Construct | Rows of the 12 that contain it | Is it the first stop now? |
|---|---|---|---|
| 1 | numpy `frombuffer` on bytes (O7) | 6: `sheet_cycle`, `sheet_cutter_cycle`, `printer_cycle`, `sample`, `stage`, `three_phase_plant`; also the dyno cell | not shown for any |
| 2 | `struct.pack` with `b"".join(generator)`, and `struct.iter_unpack` (O5, O6, O16), through `pcb.pack` and `pcb.unpack` | at least 4: the three sheet and printer cycles, `print_packet`; `fabricator_pickup_row` has a stop inside `pack` when tried with calls left in Python | no, but near |
| 3 | Different collections returned from one function | 4: the three cycles (`run_tape`), `exchange` (`_dispatch`) | **yes, for all 4** |
| 4 | A returned dict read by string key (part of O1) | 5: the three cycles (`ch["dt"]` from `kp.unpack`), the freight row (`supply["pressure_pa"]`), `exchange` | not shown; the freight row's first stop is an object field |
| 5 | A slice beside a number, returned from a called function | 3: the three cycles, inside `kp.unpack`, held in a list and a dict | no |
| 6 | numpy `tobytes` (O8) | 3: `stage`, `sample`, `three_phase_plant`; also the dyno cell | not shown for any |
| 7 | Two descriptions of the class field `_node_conditions` (repair on `main`, unfinished) | 1: `three_phase_plant` uses the same `EngineCycleSim` class; also the dyno cell | **yes, for the dyno cell, before the repair** |
| 8 | A row's own `bytearray` beside a second result | 1: `stage` (`_into`, which returns `bytes(out)`) | the near relation "bytes snapshot before its authored return requires independent storage" is |
| 9 | A slice of bytes returned from the row itself | 0 found | no |
| 10 | A parameter marked `int` given a uint8 port | 0: no row function read marks its parameters | no |

Each remaining row's first stop:

| Row | First stop |
|---|---|
| `fab_chips.sheet_cycle`, `sheet_cutter_cycle`, `printer_cycle` | `run_tape` returns different collections in return slot 0 (`_refuse_divergent_collection_returns`, `glsl_deployment_strategy.py:2549`) |
| `fab_chips.printer_wifi_frame` with bytes | final check refuses 3 findings on the bytes argument |
| `fab_chips.fabricator_pickup_row` | `incoming.files` read after a call that may store into it (`record_stored_by_call`) |
| `_nodus_studio_sampled_visibility.sample` | loop exit state has no ingested control ownership (`_fold_callsite_structural_values`) |
| `freight_lift_control.step` | GetAttr value 67 has no class. That run used the code before this work |
| `office_printer.print_packet` | no call record reaches `order` of `print_single_sheet(*packet)` |
| `_nodus_slime_stage.stage` | bytes snapshot before its return needs independent storage |
| `speaktome_bridge.exchange` | `_dispatch` returns different collections |
| `_nodus_dt_policy.steer`, `generator_engine_chip.three_phase_plant` | not finished in 240 s |

`sample`, `fabricator_pickup_row` and `exchange` read this PC's disk or call a live service, so they cannot run on another
machine even when they compile. That lowers their worth.

The exact dyno cell stop, after 44 s, before the repair:

```
ValueError: class_field_declaration disagreement for ('engine_cycle_sim', 'EngineCycleSim', '_node_conditions'):
recorded annotation='dict', proposed annotation=''
```

`engine_toy/engine_cycle_sim.py` declares it at line 905 with a type (`self._node_conditions: dict = {}`) and assigns it
at 1572 (in a tuple) and 2578 without one. The rule is in `_class_schema_from_ast`,
`src/transmogrifier/graph/graph_express2.py`, near lines 2214 to 2260. It accepted a view of the class without the type
only when that view's statements were a strict part of the recorded ones; repair B above changes that.

## 6. Next steps, in order

1. **Find out what `main` does now.** Check that both repairs are there (section 3), and that the class-field test file is the one without marks. Then
   run, one at a time: the `g_...`, `h_...`, `d_...`, `L_method_dict_result` and `M_factory_method_dict` programs;
   `tests/test_two_partition_field_declaration_views.py`, `tests/test_partition_field_declaration_view.py` and
   `tests/test_class_record_identity.py`; the 16 test files of section 4 with `names.sh`; the check set, compared with
   `sweep-2026-12-25.txt`. Also `tests/test_sequence_contract_concordance.py` and `tests/test_tuple_key_native_gap.py`, which call a
   function repair A changed; how they stood before is not recorded. A program that was right or refused and is now wrong
   comes before everything else: repair it, or refuse it by name.
2. **Finish reading a returned dict.** Repair or refuse whatever step 1 shows, then:
   - Mixed float and bool values (`h_mixed`). The caller's table has no column types, probably because the values have no single class
     (`linked_mapping_row_dtypes` and `component_element` in `_settle_linked_dynamic_sequences`). Python's bool must still read
     back as a bool.
   - Parameters without types that hold floats (`d_free`). Older than this work: the same program with a list (`g_list_float`) is refused at
     `618cfe89a` too.
   - Then `L_method_dict_result` and `M_factory_method_dict`. Add tests beside the others in `test_row_dataclass_state.py`.
   - Learned on the way: a local dict of floats was refused because the lookup wrote a whole-number 0 for an absent key into a float
     column (`lower_table_lookup`), not because of its key column, as an earlier version of this document said.
3. **The freight row.** Run `row_freight.py` (section 4). Record the new first stop. It is the row nearest to what this
   work repairs.
4. **The dyno cell** belongs to the lane `chip-rows-turing`. Tell it when repair B is on `main`. Its document says that a new try needs the
   owner's yes, and that `np.frombuffer` is the next stop to expect, so do O5 to O8 first.
5. **Bytes as words, O5 to O8.** Entries in `PYTHON_IDENTITY_PROGRAMS`
   (`src/transmogrifier/graph/python_identity_programs.py`, near 123), with `bitcast` (near 182, today only 32-bit pairs)
   widened to 64-bit pairs; see `src/common/tensors/abstraction_methods/bit_reinterpretation.py`. Settle O22 first, since
   it is the same area. Then O16, O15 and O17.
6. **Different collections from one function** (`run_tape`, `_dispatch`). First find a small program with the rows' own
   message: the rows session's `divergent_list_returns` stops later, with another one.
7. O10, O9, O11 (rest of the three cycles), then O12, O13, O14.
8. O20 and O21: sample the stack from a second thread while it runs, stop at two minutes, and report where the time goes.
   Do not wait them out.
9. O18, O19, then the other refusals in section 5.
10. The final report, as section 10 of the item file asks.

After every step: check set, named test files, one commit, one entry in the notes file.

## 7. Waiting on the owner

No question is open. If a bare `list` field must be changed from compiled code (rest of O2) and no existing layout can
hold it, the brief says to ask and not invent one. My recommendation is to leave it refused until a row needs it.

What the owner approved for this task, on 2026-12-24 with "all your picks" (from section 11 of the item file):

- Start this session: yes.
- "The bytes-as-words route through identity-table entries: **yes**."
- The test that pins the dataclass refusal "**may be replaced by tests of the new behaviour, after the owner has seen the
  conflict**". The main session acknowledged four replacements on 2026-12-25 and wrote: "This is my decision, not a new
  word from the owner." The main session said it will tell the owner about these four.
- Editing `src/common/tensors/topological_reducer.py`: yes (main session's assignment).
- Small Turing compiles for this work: yes (stated in the brief).
- Putting both unfinished repairs on `main` as they are: yes (section 1b).

Still needs asking: any push, any deletion (for example the 1.3 GB of test logs), and any change to a refusal beyond the
four.

## 8. Still running

Nothing. No remote job, server or timer was started, and this session does not continue.

## 9. First message

```
You are taking over the task "compiler-row-gaps": make the Turing Python compiler accept Nodus's Python rows.
Read first: F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\00-coordinator.md, then
F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\compiler-row-gaps.md, then turing\AGENTS.md.
Open your own checkout: checkout_open, repository Turing, branch codex/row-compiler-gaps. It starts from main, and main
holds all the work; its log must show c0485bdd0. The tools and saved files are in saved-scratch\compiler-row-gaps
beside the document. You need nothing else: the branches, folders and notes named in the quoted messages are history.
Two repairs on main are unfinished: reading a returned dict by key, and two views of one class field. Section 3 says what
each still gets wrong. Start with section 6, step 1: find out what main does now, before you build on it.
Rules: the only compile entry is src.compiler.fortran_c_shell.lower_ast_source_to_ssa; never the interpreter lane; never
change a row's Python to get around a refusal; one compile at a time, two minutes at most; no push, no merge into
main, no deletion. A refusal is better than a wrong answer: after every change compare results with Python.
Report each item as committed, test passed (command and failure count), or the exact place it stops.
```
