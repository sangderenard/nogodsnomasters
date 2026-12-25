# Read first: where everything stands, and the rules every worker report assumes (2026-12-24, 17:00 local)

This folder holds one continuation report per worker session. Each report is written to be read cold, by the same
session resumed or by a new conversation that has none of the old one's memory. Read this page, then your own
report, then the documents your report names.

Written by the main session ("operator-claude"). Where a report and this page disagree, this page wins on machine
state and rules; your report wins on your own task.

## 1. What happened today

- The PC was restarted at 13:34 local. That ended every running program of ours: the game house, its gateway and
  the main session's link broker. They have not been started again. The public page
  `https://stichka.duckdns.org:8766/marble-studio/` answers 503 until they are.
- Oracle was not restarted. Its worker (`nodus-worker`, Nodus `1fea67f`) is running and its copy of the House stands
  stopped at about 5 to 7 percent of one processor.
- The owner is moving the project to a new drive. `C:\dev\Powershell` is being copied to `F:\nogodsnomasters`
  (`robocopy`, started 14:52). At the time of writing the copy is still running.
- Every worker session is stopped. None has uncommitted work in its checkout (checked with `git status` in every
  checkout at 15:15).

## 2. The two drives

| | `C:\dev\Powershell` (old) | `F:\nogodsnomasters` (new) |
|---|---|---|
| State | Complete. Every branch and checkout is here. | A copy in progress. |
| Nodus | `nogodsnomasters` at `d50c749` | arrived whole, same commit |
| spectral-analyzer | `nogodsnomasters` at `cbac23c` | arrived whole, same commit |
| Turing | `main` at `8296a50a9` | incomplete at 16:10 (181 files missing or different) |
| Outer repository | `nogodsnomasters` at `6b7c14a` | copied at `0bd29e2`, incomplete at 16:10 |
| Build tree `studio-game/build-next` | works | all files arrived, but it is tied to `C:/dev/Powershell/nodus` |
| Saved house and package | work | incomplete at 16:35 |

Three facts about the new drive that will bite anyone who assumes it "just works":

1. **The build tree on `F:` still builds the `C:` sources.** Its cache says `CMAKE_HOME_DIRECTORY=C:/dev/Powershell/nodus`.
   A build run from it compiles the old drive's files into the new drive's folder and says nothing. It must be
   configured again from the `F:` sources before any build there. That is the main session's job.
2. **The saved house names `C:\dev\Powershell` paths about 1,400 times** (row libraries, the package, its own folder).
   A house started from the `F:` copy still loads its rows from `C:`. Running truly from `F:` needs a full lay there,
   and a full lay needs the owner's OK.
3. **Every copied checkout folder still points at the `C:` repository.** A Git working folder records its
   repository's full path. Running Git inside a copied checkout under `F:\nogodsnomasters\srv\state\content\checkouts`
   changes the repository on `C:`. Do not use the copied checkout folders.

Nothing has been merged, built, laid, started, deleted or pushed since the restart.

## 3. Where you work

- Branch work goes through the SpeakToMe checkout system (`checkout_open`, `checkout_edit`, `checkout_commit`,
  `checkout_status`, `checkouts_list`), one folder per branch. This rule is absolute. Never run `git worktree add`
  yourself and never make a working folder by hand, on either drive.
- The checkout system has no setting of its own for where its folders go. They are always
  `<state folder>\content\checkouts\<account>\<repository>\<branch>`, and the state folder is the one the SpeakToMe
  service was started with (today `C:\dev\Powershell\srv\state`). Checkouts move to the new drive when the owner
  starts the service with its state folder there. That is the owner's step.
- At the time of writing the checkout system's connector was not answering (connection timed out after the restart).
  If it does not answer for you: tell the main session and stop. Do not work around it.
- Your branch itself is safe in its repository on `C:` whatever happens to a working folder. Your report names the
  branch and the commit to continue from.
- A folder opened by `checkout_open` starts from the pushed default branch, not the local one. Local default
  branches are far ahead of GitHub (Nodus by 258 commits). Fast-forward inside the folder:
  `git -c safe.directory=<folder> -C <folder> merge --ff-only <default branch>`, or check out your existing branch
  as your report says.

## 4. Who owns what

The main session owns, and you do not touch:

- the one build tree (`studio-game/build-next`) and every Nodus build;
- the running house, its gateway, the link broker, the start scripts under `studio-game/tools-2026-12-22`;
- Oracle (`/srv/nodus-worker`) and anything run there;
- every merge into a default branch;
- the full lay, restarts, and anything on the public site.

The owner alone decides: a full lay, any push, any deletion, Apache, anything that costs money on Modal beyond a few
cents, and every question your report lists under "Needs the owner".

You own: the code and tests on your branch, and the truth of what you report about them.

## 5. Rules that have cost the most when ignored

- **Never drive the graph as a subroutine.** No `nodus_headless_step` or `run_to_quiescence` inside a row, a table, a
  canvas or a shell function to "get an answer back". Request on a port, read on a later tick. A test or tool that
  *is* the host may step.
- **Use what is here.** If a mechanism exists, use it as spelled. No stand-in, no wrapper that duplicates it, no
  "simpler" version, no convention of your own. If you are told something exists, it exists: find it.
- **Nothing outside the canvas.** Game behaviour is rows and cables. The shell puts input on ports and presents frames.
- **Row tools live in `nodus/module_library/source/tools`.** Generated bindings are build output; never hand-edit
  generated content or a saved canvas.
- **Link, kit, work-sharing and duty code is base Nodus.** No house, game or Meowdoku name in it.
- **Chips only on powered, timed boards.** A control desk with no board, no power and no clock is geometry.
- **Turing:** the only compile entry is `src.compiler.fortran_c_shell.lower_ast_source_to_ssa`. Never run the
  interpreter lane. Valid Python must compile: a refusal is a compiler gap to report, not a reason to rewrite the
  Python. One compile at a time, seconds long; stop anything over two minutes and report it. No broad test sweeps.
- **No new build directories, no logs in a repository root, no scratch files in the workspace root.**
- **Windows-only code sits in marked regions**, so the same source builds on Linux ARM (Oracle) and x86-64 (Modal).
- **Oracle has no graphics card.** Do not send it GPU work. The direction of this project is GPU work moving to CPU
  kernels, never the reverse.
- **Never print, log or commit a key or token.**
- **Plain words.** No private shorthand, no adopted jargon. Say which "abstract tensor" you mean: a tensor law is
  AbstractTensor Python that Turing lowers; a tensor row is a Nodus row.

The full text is `AGENTS.md` at the workspace root, `speaktome/AGENTS.md`, and `nodus/docs`.

## 6. How to report, and what does not count

For every item say exactly how far it got, using only these words:

- **committed** (branch and commit),
- **test passed** (which test, on which machine, the command, the count of failures),
- **running on the public site**,
- **actually played** (someone used it in a Play window or the browser).

What does not count as a check, and must be reported as "not checked":

- "read the code and it looks right";
- a syntax-only compiler pass;
- a test that exists but was not run;
- a result from a stand-in when the real thing was available;
- "the main session will build it".

"Not done" is not a result. For each thing you were asked and did not do, your report to the owner must say what you
tried, where exactly it stopped (file, function, message), and what precisely is needed to finish. Moving owed work
under a heading such as "left alone", "not covered", "out of scope" or "for later" does not discharge it. Only the
owner removes an item.

Do not stop on a question unless nothing else can move. Ask it once, in one sentence, and carry on with the rest.

## 7. Decisions the owner has already given (do not ask again)

- Tensor library batch slot: **widen from 10 to 12 words** (2026-12-24).
- Soil: universal to the ground volume of the map; every cell outside the house can be dug and filled; the wall dig
  banks are only a prototype (2026-12-24).
- Power: the power card already exists. It is the power board. Only the rear rocker is added to it. Do not design a
  new card (2026-12-24).
- Dyno: Engine Sim gets a second drum for the garage; if the drums are geared together, add that too (2026-12-24).
- Modal gets GPU and CPU workers; Oracle is CPU only.
- The public site is read-only but shows everything; editing is from this machine and the head only.
- Linking is strictly base-level Nodus.
- 2026-12-24 evening, "all your picks" on the gathered questions (`01-questions-for-the-owner.md` has every row):
  level and budget go on the graph policy; bytes-as-words through identity-table entries; the three uncompilable
  rows stay on this PC for now; the compiler session starts; small Turing compiles are allowed for the static-linking
  measurement, the Modal law library and the dyno chip (seconds long, one at a time); no CPython, NumPy or torch
  static builds; lamp bounce is the only new shader control; the faceplate is a new product version; the automatic
  switch to the fast shader is wanted with adjustable values; no key of this PC on Modal; the T4 stays unused until
  a CUDA kernel exists; the full lay is approved once the merged build is clean; the merge and first build happen on
  `C:` now; the service's state folder moves to `F:` when the copy has finished (the owner's restart).
- **Soil banks: not removed yet.** The owner wants to talk first about soil "at large" having compaction and
  displacement as a continuous material, alongside the voxel regions. Nobody designs that alone.

## 8. The reports in this folder

| File | Worker | Its work is on |
|---|---|---|
| `chip-rows-turing.md` | Python rows compiled by Turing | Turing `python-rows-compiled` `618cfe89a` |
| `compiler-row-gaps.md` | Compiler: dataclass state and bytes words (never started) | to branch from `python-rows-compiled` |
| `python-callout-link.md` | Static linking of Python call-outs | notes only |
| `tensor-levels.md` | Levels a worker can strip under load | Nodus `claude/tensor-library-levels` `cb4df9a` |
| `fast-base-shader.md` | Fast live shader and cartoon shader | merged: Nodus `ea41317`, spectral-analyzer `cbac23c`, Turing `7f16efcf2`, outer `10f006c` |
| `modal-worker.md` | A Nodus worker on Modal | Nodus `claude/modal-worker` `13e53e0`, merged as `d50c749` |
| `grounds-power-dyno.md` | Soil, power switch, dyno, floor edges | Nodus `claude/house-next-lay` `a17e380`; outer `c9a9035` |

Related, on the old drive until the copy completes:

- `engine_toy/bulletin/handoff-2026-12-22-evening.md`: the main session's running handoff (newest sections last).
- `engine_toy/bulletin/unfinished-2026-12-24.md`: everything unfinished, gathered.
- `engine_toy/bulletin/sessions-parked-2026-12-24.md`: the 152 open items as the workers' own notes state them.
- The workers' own notes:
  `C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41\`
  (not inside the project folder, so not in the copy).

## 9. Found while these reports were written (2026-12-24, 17:45)

Each report was written by a reader who checked the worker's notes against its branch and ran nothing. Things they
found that change who does what, or that a worker's own notes did not say:

**Assignments made here**

- The result-type conversion for compiled rows (`energy_strategy` returns int64 where four ports say float64 or
  uint8, and the adapter refuses) is the main session's, with the rest of the Nodus side of a compiled row.
- `compiler-row-gaps` may change `turing/src/common/tensors/topological_reducer.py` on its branch. The dataclass work
  needs it. It is the only session that edits that file; `chip-rows-turing` does not.
- `python-rows-compiled` is 23 commits ahead of local `main`, but only 6 are the worker's. The other 17 are
  Issues-page commits from `origin/main`. The main session brings `origin/main` into local `main` first, so the
  worker's merge carries only its own six.
- The 12-word batch slot changes the tensor mint's saved size (`U64[8,10]` in `build_compute.cpp`). New row
  libraries over a house saved with the old size would destroy the blanks and stop batched GPU work. So the widening
  goes in with the next full lay and is not put on a house saved before it.
- Modal's CPU worker and GPU worker cannot be joined at the same time: both dial the prefix `nodus-modal`. The house
  needs a second link set. The worker names the prefixes; the main session adds the lines to `start-house.ps1`.
- The merge commit `d50c749` has never been built on Modal. Everything there ran on `13e53e0`.

**Statements in workers' notes that the code contradicts**

- Modal: "the last reading stays in `peers` after the worker leaves". `nodus/include/nodus_graph_report.h` drops a
  peer that has been silent for 30 s.
- Modal: the main session's own message asked for graph sharing "as Oracle's is". Oracle's is one-way too: the house
  looks at Oracle; Oracle does not see the house. Mutual observation is owed for both.
- Tensor levels: "orders leave whole again as soon as the worker is quick enough". The whole-order timing samples do
  not refresh while orders are being cut, so by reading the code they may never go back. Not confirmed by a run.
- Tensor levels: "the renderer's jobs have no choice to make today" holds for the four Phong programs only. The ray,
  spring and archive-replay programs have several candidate targets.
- Shader: the note speaks of ten live shader files; the renderer loads nine (`live_screen_copy.frag.glsl` is packaged
  and never loaded). The web live page serves only `studio.*` and uses none of the new shaders.
- Python rows: the scripts "copied to `python-rows-tools\`" are older than the scratch versions, and several existed
  only in scratch. The branch's hazards entry still reports as failing a test that `618cfe89a` repaired.
- Grounds: the handoff's after-lay check says the fabricator rack's machines go off at their rockers; on the branch
  `build_fabricators.cpp` lays those boards with always-on latches.

**Found by reading, not in any worker's notes**

- Dyno: with two drums, HOLD RPM drives only the rear brake; a pull leaves the front brake applied; an engine change
  does not reset the front brake or the drum sync.
- Floor edges: the audit does not model jumping, and the owner's complaint was about jumping out of the map.
- Static linking: the three rows that cannot compile need numpy, torch or `_ssl`; the static form the worker built
  crashed on an extension module, so as built it could serve none of them.
- 7 of the 15 Python row callables were never submitted to the compiler at all.

**Kept safe**

- `saved-scratch/` in this folder holds copies of the two workers' scratch folders that were the only copy of files
  their notes rely on (the compiled row libraries, `bytes_cases.py`, the static-linking harnesses).

**Out of date elsewhere**

- `engine_toy/bulletin/unfinished-2026-12-24.md` still lists the cartoon floor arc and blobs and says the shader is
  not in the game. The shader report here is newer.

Nothing in this folder is committed. The copy of the outer repository to this drive was still running when these
files were written, so they are plain files in the folder until the main session commits them.

## 10. The move to the new drive (added 16:45, after the copy finished)

The owner's choice: leave a link at the old path. `C:\dev\Powershell` becomes a link to `F:\nogodsnomasters`, so
every script, task, saved house, build tree and Git link keeps working with no path changed. Until that switch has
happened, **`C:` is still the live copy**: work there as before, and do not touch anything under `F:` except this
folder.

- The switch is the owner's act, from an elevated prompt: `switch-to-new-drive.ps1` in this folder (stop Apache and
  the SpeakToMe tasks, copy what changed with permissions, rename the old folder aside, make the link, start again,
  check; `-Undo` puts it back; `-DeleteOld` deletes the old folder afterwards). It has been parsed, never run.
- **Every session's own program is closed by the switch** (`-CloseEverything`): each one stands in
  `C:\dev\Powershell` even when idle, and Windows refuses the rename while anything does. All seven sessions were
  stopped at 16:41 and their leftover background commands ended (chip-rows' compile started 16:35, grounds' two
  `room3` audits started 16:41: run them again). A session starts again, with its history, when it is next sent
  a message. If you are reading this after the switch: check `C:\dev\Powershell` is a link, check your checkout's
  `git status`, then carry on from your report.
- After the switch nothing changes for you: the same `C:\dev\Powershell\...` paths, now on the fast drive.
- Found while checking: the first copy did not carry permissions. On `F:` every account on this PC could read and
  change the service's state, including `srv\state\secrets`. The secrets folder on `F:` was locked to the owner and
  the service account at 16:40; the rest is put right by the switch script's copy (`/SECFIX`).
- 17,313 files on `C:` are newer than the copy (the build tree, the service's state, Git data); 240 files could not
  be read the first time (the service's own files, which need the elevated copy).
- Nodus branch `claude/next-lay-together` (`7a70eb3`) holds `claude/tensor-library-levels` and
  `claude/house-next-lay` merged and built. `library_levels_test` passes (0 failures). Nothing is laid; the house,
  gateway and broker stay down until after the switch.

