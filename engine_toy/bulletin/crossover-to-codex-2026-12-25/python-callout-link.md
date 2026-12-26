# python-callout-link: crossover to Codex (2026-12-25)

Read `00-coordinator.md` first. **This lane is finished except for one measurement on Oracle's ARM machine** (section 6,
step 1). If nobody wants that number, the lane can be closed: the owner's decision does not wait for it.

Words used here:

- **Call-out**: a place in compiled code where the Turing compiler leaves a call to a Python function instead of
  compiling it. The rule that allows it is in `turing/extraction_contracts/program_extraction.yaml`
  (`native_abi: cpython-c-api`).
- **Node library**: the `.dll` or `.so` Nodus would load for one compiled row.
- **Python-calling form**: the node library opens Python's shared library. If the process already has Python loaded, it
  uses that one; otherwise it starts the private copy shipped beside it.
- **Static form**: Python itself is linked into the node library.

Each fact below is marked **[today]** (checked 2026-12-25 for this page) or **[record]** (from saved output or my earlier
report, not run again).

---

## 1. The task

**The owner's words, 2026-12-23, about 23:11 local (24th 05:11 UTC), as quoted in my brief:**

> exploring static linking against python libraries by using the python callout accepting contract for compiling on the
> turing compiler to explore what it does to node size and performance

> i mean compared to nodes that are python calling anyway

**The brief's three points** (from the main session, same time): what the call-out contract is today; what "statically
linked" can mean on Windows and Linux ARM, and what is not possible; measurements on one small law or row: "the node's
library size on disk, its load time, and its time per call, for the Python-calling form as it is now and for each static
form you can actually build", with exact commands.

**Later words from the owner, typed in this conversation (local time):**

| When | Words | Effect |
|---|---|---|
| 12-23 23:13 | "i'm pretty sure that what remains python doesn't compile to native only on the turing compiler" | Context: call-outs matter because those rows stay Python |
| 12-23 23:18 | "we're comparing this to using a python row in any ways that is currently done" | The baseline includes Nodus Python rows |
| 12-24 05:41 | "Okay, this exploration wasn't fruitful, thing is, we have a limited number of days where we have twice the credits and a reset, so let's brainstorm on what we can do while someone else is working on nodus" | **Replaced** by the 12-24 16:11 order below |
| 12-24 20:26 | "tell the main session it's on the hook for all folder path bullshit, do more work if it's there to do" | Passed on; the main session fixed the checkout service |

**Orders relayed by the main session:**

- 12-24 16:11, "on the owner's order: continue your original task." It carried the owner's answers (section 7) and this
  definition of done: "one node library built THROUGH the call-out contract ..., in a Python-calling form and a statically
  linked form, with file size, load time and time per call side by side, measured with the same Python version on both
  sides, and the commands written down so anyone can repeat them. Any run on Oracle goes through the main session."
- 12-24 20:45: "apply the staging patch to Turing, through a Turing checkout of its own, and run the runtime tests that
  cover staging. Commit it on your branch; do not submit it for review, and I will merge it. Do the same, as separate
  commits, for 'Python fails to start but the node still reports success' (it must report the failure, with a test) and
  for the dt policy row loading torch it does not need. ... The Oracle ARM timing is mine to run from your README."
- 12-25 19:24: this document, with the Oracle timing "set out so it can be run as written".

**Done looks like:** the Oracle numbers beside the PC's, in the table of section 6, reported to the coordinator.

## 2. State

| Part | State | How far | Where |
|---|---|---|---|
| What the contract is and how it reaches Python | Done | Written, from reading the code | workspace `7d6cfcf9c`, README |
| Node library in both forms, size, load time, time per call | Done on Linux x86-64 | Built through the contract and measured | same |
| Same for Windows | Half | Python-calling form measured; static form refused by the owner (no CPython build) | same |
| Comparison with Nodus Python rows | Done for two rows, Linux | Run through `Interpreter::execute_table` with integer inputs; bytes ports not timed | same, `rows/` |
| Which of the three rows that must stay Python a static Python could serve | Done | One yes (not as one file), one no, one not shown | same |
| Staging fix | Done | Tests passed; merged; on GitHub | turing `f7172857e` |
| Failed call-out reports its failure | Done | Tests passed; merged; on GitHub | turing `5c0a284f3` |
| dt policy row no longer loads torch | Done | Tests passed; merged; on GitHub | turing `9fbe8a5bb` |
| **Timing on Oracle ARM** | **Not started** | Steps rehearsed on x86-64 today; never run on ARM | section 6 |
| Time inside a running graph | Not done | Needs a host the coordinator owns. A call-out row cannot run on a table's fields in Nodus today (section 5) | |
| The three fixes on Linux | Not done | Tested on Windows only | |
| Compiler option for a static form | Not done | Not wanted: see the owner's decision | |

Where it is merged **[today]**:

- Workspace: `7d6cfcf9c` is in the default branch, `origin/nogodsnomasters`.
- Turing: the three commits came in with merge `420d2d926`, then `811b91995` into `main`; all are in `origin/main`.
- Nothing here is laid in the house by me. I did not check which house, if any, runs the dt policy row with the fix.

Another lane (python-rows, now `chip-rows-turing`) built on this: turing `19f2d2d2f` makes every call-out take Python's
lock itself, so it may be called from any thread. The same commit closed a hole I had seen and not fixed: if Python loaded
but lacked a needed function, only the first call was refused.

## 3. Where things are

| What | Full path |
|---|---|
| Report, timing kit, raw results | `F:\nogodsnomasters\engine_toy\bulletin\python-callout-static-link\` (`README.md` first) |
| Oracle script and its rehearsal output | `F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\saved-scratch\python-callout-link\` |
| Earlier hand-over (its section 4 is answered by the README) | `F:\nogodsnomasters\engine_toy\bulletin\continuations-2026-12-24\python-callout-link.md` |
| The fixes and their tests | `turing/src/compiler/cpython_runtime.py`, `turing/src/common/tensors/abstraction.py`, `turing/tests/test_cpython_runtime.py`, `turing/tests/test_torch_loads_only_on_request.py`, on Turing `main` |

All of it is on the default branches or in this folder. Nothing is waiting on another branch, in a checkout or in a
scratch folder, and there is nothing to merge.

`saved-scratch\python-callout-link\` holds:

- `oracle-arm-timing.sh` and two `rehearsal-x86_64-*` files: the script for section 6 and its trial run on this PC. The
  script uses the timing kit in the first row of the table, and nothing else.
- `fix-checks\`: `law_host.c` loads a node library the way Nodus's law worker does and prints the fault code;
  `raise_exe.py` builds a program with an uncaught `raise` (a Turing compile); `torch_row.py` shows when the dt policy row
  loads torch.
- `first-round\`: the programs and note of the discarded first round (section 5, "Dead ends"). Kept as a record. They
  name folders that no longer matter and are not meant to be run.

**Your own branch.** The Oracle timing needs none. For the README edit of step 3, open one with the SpeakToMe tools:
`checkout_open`, repository `workspace`, branch `codex/python-callout-link`. It starts from the default branch, which holds
everything above.

## 4. How to work here

- **The Oracle timing needs none of Turing or Nodus.** It compiles two saved source files with `gcc` and `gfortran`.
- **Compile through the contract** (a Turing compile: ask the owner first, one at a time, stop at two minutes), from the
  Turing root with `PYTHONPATH` set to it:

      python ..\engine_toy\bulletin\python-callout-static-link\contract_build.py OUT --library

  Python is `C:\Users\alber\AppData\Local\Programs\Python\Python311\python.exe`. `OUT` must be a scratch folder.
  Lowering took 8 to 16 s. Staging and the native build took 25 s on Windows before the staging fix, 2 to 3 s on Linux
  **[record]**. Good output ends with `product: ... callout_node.dll` and a file list.
- **The tests of the fixes** (they compile too, so the same rule holds):

      python -m pytest tests/test_cpython_runtime.py -q
      python -m pytest tests/test_torch_loads_only_on_request.py -q

  The first gave 14 passed after the lock change, by that commit's message. I did not run either again today.
- Never the interpreter lane, never `extraction_contract=None`, never edit generated files.

## 5. What was learned

### The answer

**Linking Python in statically does not make a node faster. It makes it one file.** The quicker start comes from freezing
five small start-up modules into the library, and the Python-calling form gains the same from that.

CPython 3.12.3 on both sides, WSL Ubuntu 24.04 on this PC, x86-64 **[record]**:

| Median of ten fresh processes (range) | Python-calling, as the compiler emits it | Python-calling, start-up modules frozen in | Static, start-up modules frozen in |
|---|---|---|---|
| Node library | 17,264 B | 42,352 B | 9,943,128 B |
| Total to ship | 19,105,615 B, 3 files | 9,097,464 B, 2 files | 9,943,128 B, 1 file |
| Load and first call | 12.70 ms (10.36-16.97) | 5.22 ms (4.46-6.23) | 5.52 ms (3.93-20.64) |
| Each further call | 541 ns (498-591) | 526 ns (482-644) | 544 ns (488-590) |

With several nodes in one folder, Python's shared library is shipped once. Each further Python-calling node adds 17 to
42 KB; each static one adds 9.9 MB.

**How it was measured.** The source is `import time; def root(): time.perf_counter(); return 1`, lowered and built by
`lower_ast_source_to_ssa`, `emit_module` and `compile_fortran_module_c_shell(library=True)`. `host.c` opens the library
the way Nodus opens a plugin (`dlopen`, `RTLD_NOW | RTLD_LOCAL`), times the opening and the first call, then takes 11
batches of 100,000 calls. The forms alternate, one fresh process each. For this table the installed Python was hidden, so
each form ran only on what is shipped with it.

Others **[record]**:

- Windows, Python 3.11.7, Python-calling form: library 58,697 B; load 0.25 ms, first call 16.9 ms, 586 ns a call.
- Nodus Python rows on Linux, Python-calling against static: a trivial row 336 against 396 ns a call; the idle path of
  `speaktome_bridge.exchange` 275 against 289 ns. Start times were about the same.
- Rows a static Python could serve: `speaktome_bridge.exchange` yes, but it needs five extension files and the library
  zip beside it; `fab_chips.fabricator_pickup_row` no, it needs numpy; `_nodus_studio_sampled_visibility.sample` not
  shown, it needs numpy and torch.

### The three fixes, in turing

| Commit | What was wrong | What it does now | Measured, Windows |
|---|---|---|---|
| `f7172857e` | `stage_cpython_runtime` asked the disk about all 80,739 entries under `Lib` before leaving out most of them | Asks last | 23.2 and 26.0 s before, 9.4 and 7.8 s after; same files staged |
| `5c0a284f3` | When Python did not start, or the function raised, the node returned 0 as if it had worked | Reports fault 100 with the call-out's name, through the error channel Nodus's `law_worker.cpp` reads | Real library: fault 0 with Python, 100 with Python removed |
| `9fbe8a5bb` | The dt policy row loaded torch just to do scalar arithmetic | torch is imported only when a torch tensor is asked for | Row import 2.6 s before, 0.58 s after; same four results |

Two things changed with the second fix. A host must read the **fault code**: the return value and the output still look
like success. And a standalone compiled program now ends with exit code 5 on any uncaught `raise`; it used to exit 0. The
Windows library measured 161,682 B with it, because it now carries the error runtime.

### Dead ends

- The first round (12-23) timed hand-built `.exe` files with a MinGW Python 3.9. That was a stand-in and its numbers do not
  count. Use only the table above.
- Static NumPy or torch: no static archive of either is installed here.
- Ubuntu's static Python archive refers to SHA-2 functions it does not contain, so a plain static link is refused at load.
  `static_support.c` works round it. Oracle's ARM archive has the same gap **[today]**.
- **The README's "Request to the main session: Oracle ARM" does not work as written**: `gfortran` is not installed there,
  so `time_forms.sh` stops with "missing gfortran". Section 6 replaces it.

### Known, not fixed

- The first tensor that has to pick a default backend still loads torch: `check_or_build_registry` in
  `turing/src/common/tensors/abstraction.py` registers every backend. The dt policy row never gets there.
- Staging still walks all of `site-packages`; it only stopped asking the disk about each file.
- Reported by the python-rows lane in `turing/tools/python_rows/ROWS.md`: a call-out library does nothing on a table's
  fields in Nodus, and a call-out cannot reach our own `.py` modules. **No Nodus row is kept as a call-out library today.**
  That work belongs to `chip-rows-turing` and `compiler-row-gaps`.

### Tests that failed without my changes too **[record, 12-24]**

- `test_speaktome_rest_dependency.py`: 2, because a checkout has no `speaktome` folder beside it.
- `test_abstract_tensor_operator_catalog.py`: 1. `test_abstract_tensor_state_machine.py`: 3.
- `test_dt_superstep.py::test_controller_reports_and_raises_on_persistent_failure` does not finish: stopped after several
  minutes with my change, and still running at 50 s without it. Leave it out of a run.

Not run: the whole of `test_fortran_c_shell.py`.

## 6. Next steps, in order

### Step 1. The call-out timing on Oracle's ARM machine

**Rules for that machine.** It serves the live speaktome.dev site.

- Never terminate, stop, restart or resize the instance, and never reboot it. The owner: "do not under any circumstances
  give up our vps".
- Do not touch `/srv/powershell` or its service, nor `/srv/nodus-worker`, `/srv/svc`, `nodus-worker` or `apache2`.
- `sudo` works there without a password. Do not use it. Install nothing.
- Lowest priority and one core; the script does this itself. Stop only what you started.
- The coordinator owns that machine. Tell it before you start.

**What is there [today, read only]:** Ubuntu 24.04.5, aarch64, 4 cores, load 0.1 to 0.2, 169 GB free. Python 3.12.3,
`libpython3.12-pic.a` (13,324,044 B), `libpython3.12.so.1.0` (9,029,168 B), gcc 13.3.0, and the expat and zlib development
files. **No gfortran.** The script therefore fetches Ubuntu's own gfortran packages with `apt-get download` (no root) and
unpacks them inside the scratch folder; the system is not changed. This is a download and a small build on that machine,
so it needs a yes first (section 7). I ran nothing there but reads.

**1a. See that the machine is quiet.** In Git Bash on this PC:

```bash
O="ssh -i $HOME/.ssh/oracle_nodus ubuntu@170.9.251.90"
$O 'uptime; ls -d ~/python-callout-timing 2>/dev/null'
```

Go on if the first load number is below 1. If the folder already exists, someone has been here: look before you write.

**1b. Send the kit and the script** (about 130 KB):

```bash
B=/f/nogodsnomasters/engine_toy/bulletin
tar -C $B/python-callout-static-link -cf - . | $O 'mkdir -p ~/python-callout-timing/kit && tar -C ~/python-callout-timing/kit -xf -'
tr -d '\r' < $B/crossover-to-codex-2026-12-25/saved-scratch/python-callout-link/oracle-arm-timing.sh | $O 'cat > ~/python-callout-timing/oracle-arm-timing.sh'
```

**1c. Run it and keep what it prints:**

```bash
mkdir -p /f/scratch/python-callout-timing
$O 'cd ~/python-callout-timing && bash oracle-arm-timing.sh 2>&1' | tee /f/scratch/python-callout-timing/oracle-output.txt
$O 'cat ~/python-callout-timing/work/times.txt' > /f/scratch/python-callout-timing/oracle-times.txt
```

The build and the runs took 18 s here at the same low priority; the download comes on top, and ARM may be slower. Build
and runs together are cut off at 300 s.

**Good output:** a table with a `dyn` line and a `static` line, 10 runs each, and then a line that is just `0`. That `0`
is the number of runs that gave a wrong answer or had no Python; anything else means the table must not be used.

**If it stops:**

- `apt-get download` finds no such file: the machine's package list is old. Do not run `apt update`; report it.
- "missing ...": report the name. Install nothing.
- A compile or link error stops the script before any timing. Keep the message.
- A library that builds but does not load does **not** stop it: its line is missing from the table and the last number is
  10 instead of 0. The reason is in `oracle-times.txt`. The other form's line is still good.
- Either one is a finding: that form, as written, does not work on ARM.

**To stop it early:** `$O 'pgrep -u ubuntu -af "[t]ime_forms|[c]allout_node"'`, then `$O 'kill <those ids>'`.

**1d. Compare.** Fill in the right-hand columns. `dyn` is the Python-calling form as the compiler emits it; `static`
has the frozen modules.

| | PC, Python-calling | PC, static | Oracle, Python-calling | Oracle, static |
|---|---|---|---|---|
| Node library | 17,264 B | 9,943,128 B | | |
| Total to ship | 19,105,615 B | 9,943,128 B | | |
| Load and first call | 11.74 ms (10.62-13.00) | 5.36 ms (4.46-8.68) | | |
| Each further call | 511 ns (488-536) | 519 ns (489-547) | | |

The PC columns are this same `time_forms.sh`, saved in `results/times_x86_64.txt` **[record]**. Today's rehearsal of the
Oracle script gave the same sizes, 10.74 against 4.87 ms, and 497 against 478 ns **[today]**.

What to look at:

1. **Static against Python-calling on Oracle**, time per call. On the PC the ranges overlap, which means no difference. If
   they overlap on ARM too, the PC's answer holds there.
2. **Load and first call**: is the static, frozen form again about half?
3. **Oracle against the PC**: this is the price of a call-out on that machine, and it is what matters for sending
   call-out rows there.

Say in the report that this times the call-out code **as generated on 2026-12-24**, before the failure report and the lock
were added. Both forms carry the same code, so points 1 and 2 stand. For point 3 see step 2.

**1e. Clean up.** Leave `~/python-callout-timing` until the numbers are written down. Then ask before removing that one
folder; nothing else was created.

### Step 2. Only if the coordinator wants today's code timed

This is a Turing compile, so ask the owner. Build the node again on Linux with `contract_build.py`, so that `callout_node.c`
and `callout_node.f90` carry the lock and the failure report. `time_forms.sh` must then also compile and link
`turing_validation_runtime.c` from the build folder, which it does not do now. Also add `PyGILState_Ensure`,
`PyGILState_Release` and `PyEval_SaveThread` to the list in `static_python.ld.in`; the static library already contains
them **[today]**. None of this has been tried.

### Step 3. Write it down and close the lane

Add the Oracle columns to `engine_toy/bulletin/python-callout-static-link/README.md`, replace its "Request to the main
session: Oracle ARM" with what was run, and report to the coordinator.

## 7. Waiting on the owner

**Open, one question:** may the timing kit be built and run once on Oracle, in a scratch folder, with gfortran unpacked
there and not installed? I recommend yes: it is about a minute at the lowest priority on an idle machine, and it changes
nothing in the system. The other way, `sudo apt install gfortran`, changes a public machine for one number; I advise
against it. Leaving the measurement out is also reasonable, since the decision below stands without it.

**Decided, do not ask again.** On 2026-12-24 the owner answered the gathered questions with "all your picks", meaning the
main session's recommendations:

- No CPython source build. No static NumPy or torch build.
- Small compiles for this measurement: yes, seconds each, one at a time, stop at two minutes. That was said to Claude;
  the coordinator's page says approvals do not carry over, so ask again.
- Call-outs through the Python that is already loaded stay as they are (as the main session put it to me on 12-25). The
  order for a row is in `00-coordinator.md`, section 8: compile it, then try it with call-outs, else it stays Python.

**Needs asking each time:** any Turing compile, any push or deletion, anything on Oracle beyond reading.

## 8. Still running

Nothing **[today]**. No server, timer or remote job was started, and my last background test run was stopped on 12-24.
Left on this PC, needed by nothing: the build folder `/root/callout-link` in the WSL distribution `Ubuntu24`, and
`engine_toy\bulletin\continuations-2026-12-24\saved-scratch\python-callout-link` (92 MB, mostly built Pythons, not in Git).
Both can go when the owner agrees.

## 9. First message

```
You are taking over the lane "python-callout-link": what linking Python statically does to a compiled node's size and
speed. The study is finished and merged. One measurement is left: the same timing on Oracle's ARM machine.
Read first: F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\00-coordinator.md, then
F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\python-callout-link.md.
Before touching Oracle, ask the owner the one question in section 7. On a yes, do section 6, step 1, exactly as written.
Rules there: never stop, restart, reboot or resize the instance; do not touch /srv or any service; no sudo; install
nothing; lowest priority; stop only what you started. It serves a live site.
No Turing compile and no push without the owner's yes. Do not reopen static CPython, NumPy or torch builds: decided, no.
Report the filled table from step 1d, whether the check line was 0, and anything that stopped, with its message.
Then do step 3 and close the lane. For that edit open your own checkout: checkout_open, repository workspace, branch
codex/python-callout-link. It starts from the default branch, which holds everything this lane made. Nothing has to be
merged first.
```
