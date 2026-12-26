# Tensor levels: crossover document

Lane: quality levels for the jobs Nodus's tensor library hands out, and its choice of worker.
Written 2026-12-25, 20:00 local time. "Checked today" means run or read today; the rest is marked.

Words used here:
- **Tensor library**: the Nodus row (`tensor_state_library.cpp`) that keeps tensors on the graphics cards and hands out jobs.
- **Worker**: what runs a job: a graphics card, this PC's processor, or a remote machine's lane.
- **Batch worker**: gets jobs many at a time in a *batch*, a table of 12-word *slots*, one job a slot. The house uses these.
- **Law worker**: runs a compiled tensor law, one order at a time on a cable. The house uses none.
- **Level**: how far a job is stripped for speed. 0 is whole; each higher number drops something more.
- **Budget**: the time a job should be back in. A job expected later is stripped one level further.
- **Lay**: building the whole house canvas afresh with the house builder.

## 1. The task

The message that opened this lane (2026-12-24, from the main session) was lost when the conversation was summarized. What
follows is quoted from the summary, which kept its core word for word.

The owner, 2026-12-24:
- "tensor library and it's workers need to have formal contract arranged levels that can be stripped for speed, so that not
  only should the library pick the right workers, it should be able to trim the job down under stress"
- "the tensor library is supposed to have some sense about it guiding which workers it choses, that seems like a poor choice"

The brief: "Give Nodus's tensor library and its workers formal, contract-arranged quality levels that a job can be stripped
down to for speed, and make the library's choice of worker follow them." Also: "Reuse the existing contract and policy
mechanisms; do not invent a parallel one." A small neural network that watches the graph is to balance load later, "so
levels and choices must be numbers on ports and contracts that something else can set, not logic buried in a row."

The owner's answers, typed in this conversation 2026-12-24 11:14, to five numbered questions:
1. (may the library strip by itself under a time budget?) "budget in library"
2. (the form of a batch slot) "the fabric kernel i think is the only instance of something we're going to standardize so its
   form should be well thought out and universal without overhead"
3. (say back the level that ran?) "something fast, very fast, no overhead for that maybe just a little flag, i'm not sure how
   useful it is to calling code but a flag back to the library maybe right?"
4. (level on the graph policy?) "im not sure explain it more to me, i think yes". Later confirmed: yes.
5. (tidy up a stray branch?) "yes as we finish with things we always want to consolidate"

Relayed by the main session, 2026-12-24 evening. The owner answered the gathered questions with "all your picks":
- Level and budget go on the graph policy.
- "Under stress drop passes and samples first; resolution or pixel precision is a designed second step, not built first."
- Batch slot: "yes widen to 12". It lands with the next lay.

The owner, typed here 2026-12-25 19:24: **"start on the lower resolution step"**. This replaces "not built first".

The main session, 2026-12-25 19:28: check that level and budget "really reach the tensor library's batches in a running
graph; if not, make the small library change you said was left"; then the resolution step. "Test in a scratch graph, not the
live house." "Ask me before any Turing compile. No push, no merge."

**Done** means: a level or a budget set on the library's table makes the house's live frame cheaper while the graph is under
stress and lets it go whole again after; each level's time and what it changes in the picture are measured; the library sends
each job to the worker expected back first; and the owner has seen it work in the house.

## 2. State

| Part | State | How far | Where (Nodus) |
|---|---|---|---|
| Report of the old rule and its faults | done | written | notes, section 3 |
| Levels for law workers, set by a request packet | done | test passed; merged. No law worker in the house | `e25becf` |
| Time budget in the library | done | test passed; merged | `cb4df9a` |
| 12-word batch slot | done | test passed; merged | `1078586` |
| Whole again after a budget cut (one order in 64 "looks again") | done | test passed; merged | `4a0e008` |
| Batch workers scored by expected time back | done | test passed; merged | `ddca553` |
| Levels for batch programs, level that ran said back | done | test passed; merged | `35b76a4` |
| Phong live frame, levels 1 to 3 (passes, samples) | done | test passed and timed; merged. Not played | `f44551b` |
| Level and budget on the graph policy | done by the main session | merged. No test sets it on a running graph | `9075493` |
| Proof that a table's level reaches a batch in a running graph | half done | the path was read end to end, not run | section 6 |
| Resolution: levels 4 and 5 (3/4 and 1/2 of width and height) | half done | committed, syntax check only | `f583f91`, not merged |
| Pixel precision, the other half of the second step | not started | needs its own design | section 6 |
| Resolution or precision for jobs other than the live frame | not started | no program but the live frame has levels | |
| Which job and worker the owner saw chosen badly | open | needs the owner | section 7 |
| Levels seen in the house by the owner | not done | needs a lay and someone playing | |
| Stress taken from the graph's own meter | not started | the library uses its own answer times only | |
| Something that sets levels by itself (the balancing network, a board switch) | not started | the setting exists for it | |

## 3. Where things are

- Checkout folder: `F:\nogodsnomasters\srv\state\content\checkouts\17\nodus\claude__tensor-library-levels`
  (the same folder also shows under `C:\dev\Powershell\...`, a link).
- Branch: `claude/tensor-library-levels`, head `7e2c79a` when this was written: `f583f91` plus a merge of
  `claude/next-lay-together` (`abf4738`). No uncommitted files.
- Safe to merge: it is the lay branch plus `f583f91`, which changes no port, column or saved settings version. It has not been
  built, so build and run `phong_raster_test` before it goes near the house.
- Not pushed. **Do not call the checkout service's `reviews_submit`**: an unopposed submission is accepted after half an hour
  and then pushed, and the owner has agreed to no push.
- Notes: `C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41\`
  - `tensor-library-levels-handover-2026-12-24.md`: the old rule, the design, every step since.
  - `tensor-levels-candidates-2026-12-25.md`: every program, its possible workers, the old scores.
  - `tensor-levels-graph-policy-patch-2026-12-25.md`: the policy change, since built by the main session.
  - `tensor-levels-*.patch`: history; all are committed.
- Yesterday's report: `F:\nogodsnomasters\engine_toy\bulletin\continuations-2026-12-24\tensor-levels.md` (section 11 overrides
  section 8). Its items O1, O3, O5 to O9, O13 to O15 and O19 are since done in code; O4, O10 to O12, O17, O18, O20 are not.
- Raster test log with the level times: `F:\nogodsnomasters\studio-game\logs\photo-raster.log`.

The code, by file:
- `module_library/source/tools/tensor_state_library.cpp`, `include/tensor_state_library_tool.h`: `choose_target_locked` (which
  worker), `order_level_locked` (which level), `budget_level_locked`, `look_again_locked`, `deepest_level_locked`.
  `table_level_` and `table_budget_ns_` are the table's own setting, read each time the row runs.
- `include/gpu_work_row_tool.h`, `module_library/source/tools/gpu_work_row.cpp`: hands a job its level; carries back the one it ran.
- `module_library/source/tools/house/phong_board.h`: `phong_level_steps`, what each level of the live frame drops.
- `module_library/source/tools/house/phong_raster.cpp`: `Studio::strips`, `Studio::draw`, `prepare_small`.
- `tools/house_build/build_compute.cpp`: `configure_program_levels` tells the library the live frame has levels.

## 4. How to work here

Building: the owner's standing rule is no compile over a few seconds without their word for it. Until now only the main
session built, in `F:\nogodsnomasters\studio-game\build-next` (a Visual Studio tree of the lay branch):

```powershell
cmake --build F:\nogodsnomasters\studio-game\build-next --config Release --target library_levels_test level_law phong_raster_test
```

Running (no Python and no environment variables needed; the programs are in `build-next\Release`):

| Command | Good output | Time |
|---|---|---|
| `library_levels_test.exe level_law.dll` | last line `library_levels_test: 0 failures` | under a minute |
| `test_tensor_state_library_packets.exe` | last line `0 failures` | under a minute |
| `test_volunteer_cycle.exe <glslangValidator> <nodus folder> <nodus\module_library> <work folder>` | `PASSED: 16 packets of 2 programs ...` | not timed; it builds one row |
| `phong_raster_test.exe <package folder> <picture file>` | `ok   phong_raster levels: 3 of them` (5 with `f583f91`) | not timed |

A package folder is for example `F:\nogodsnomasters\studio-game\lit-photo-house\game`. The raster test also writes
`<picture file>.level<k>.bmp`, one a level.

Syntax check without building, about a minute, from the checkout folder:

```
g++ -std=c++20 -fsyntax-only -DNOMINMAX -DWIN32_LEAN_AND_MEAN -DNODUS_REPO_ROOT="x" -D_WIN32_WINNT=0x0A00 -DNTDDI_VERSION=0x0A000000 -I. -Iinclude -Isrc -Imodule_library/source/tools -Itests -Isrc/headless -Ithird_party <file>
```

`tests/phong_raster_test.cpp` does not pass that check as it stands: `phong_raster.cpp` and `camera_rack.h` both define
`CameraOptics`. The Visual Studio compiler takes it. With g++, rename one with a `#define` around the include.

Rules of this lane:
- Commit only on the branch above, through the SpeakToMe checkout service, never a hand-made Git worktree.
- Source files have Windows line endings; keep them.
- A row never steps a graph or waits for an answer. A test program may step its own graph, as a host does.
- No house names in the library, the slots or the work row. House choices belong in `build_compute.cpp`.
- Rebuild together everything that includes `tensor_state_library_tool.h`: the class layout is shared.
- No graphics work on Oracle. No Modal runs: they cost money.

## 5. What was learned

- Times of the live frame at 1280 x 720 on this PC's NVIDIA card, medians of 24 draws, from this morning's log: whole 49.5 ms;
  level 1 (no antialiasing, no lens blur) 39.4; level 2 (also no highlights) 38.5; level 3 (also no shadows) 27.4. Pixels
  that changed by more than 2 of 255: 13 %, 14 %, 38 %. An earlier run was slower throughout (93 ms whole), with other work on the card.
- Level 2 saves about 1 ms, so it is hardly worth a step of its own.
- Resolution comes after shadows, as the owner chose, so levels 4 and 5 have no shadows either: light passes through walls.
- Old scoring faults, all fixed: a worker that had never answered took every job; waiting was counted twice; a worker once
  slow was never tried again.
- **The library cannot be swapped into a running house** (read, not tried). It sits inside `archive_library_session`; the new
  one is made while the old one lives, and registers the same row names, which is refused. It needs a lay or a restart. The
  raster is a job inside a `gpu_work_row`, so a swap cannot name it either.
- A house laid with three levels keeps to three, whatever the raster can do. Five need a lay.
- A level below 4 changes nothing for recorded exposures, panoramas, stills or views wider than a lens: always whole.
- Fault found, not fixed: a row that runs in a process of its own is not told its table's level (`src/row_process.cpp` passes
  on publish, consume, can_publish, connected and batch, but not `stress`). The house's library does not run that way as far as I read.
- Fault found, not fixed: `tensor_state_library.cpp` includes `house/video_profile.h`, a house name in base code.
- A faster frame makes the Phong panel's AUTO shader stay on the best shader longer.

## 6. Next steps, in order

1. **Prove the table's level reaches a batch.** The path, read today: `graph_policy.h` Table `level`, `budget` ->
   `gp_canvas_set_module_stress` -> `canvas_abi_table_step.inl` `mod.stress` -> `thread_manager.cpp` `row_port_stress` ->
   `tensor_state_library.cpp` (`table_level_`) -> `order_level_locked` -> slot word 8 -> work row -> job. Write a test that
   makes a small graph as `tests/volunteer_cycle_test.cpp` does, with a job that notes its level, sets the table's level and
   then its budget through `nodus_headless_graph_policy`, and checks what the job was told.
2. **Build and run `f583f91`**: `phong_raster_test` with a package. It must print `levels: 5 of them`. Look at `level4.bmp` and
   `level5.bmp`. Note the times here.
3. Pass `stress` on to rows in their own process (`src/row_process.cpp`, beside `Op::Batch`), with a case in that file's test.
4. Merge into the lay branch; lay a house; set level 1 to 5 on the library's table on the house's graph page
   (`tools/house_graph.py`, field `level`) and have someone play it. Then a budget instead of a level.
5. Pixel precision: the lens target is 32-bit float a channel (`CameraLensPass::target`, `GL_RGBA32F`); 16-bit from level 1 up
   is the obvious first try. Measure before keeping it.
6. Take stress from the graph's own meter, or let the balancing network set the table's level through the policy.

## 7. Waiting on the owner

- **Which job and worker looked badly chosen?** The likely ones are the spring, ray and archive jobs; the live frame has only
  one possible card. The rule itself is fixed, so I recommend asking only if a bad choice is seen again.
- **May this lane build?** The main session says to build in the lane's own checkout; the owner's own rule asks for their word.
  Recommended: yes, for the test programs named in section 4.
- **Should resolution drop before shadows?** The owner chose passes first. Recommended: decide by looking at the level 3 and
  level 4 pictures; the order is one line in `phong_board.h`.
- Tuning numbers now in use, all settable: look again after 64 orders; 1 trial order to an unknown worker; 64 orders at once.
- Approved, do not ask again: "budget in library"; level and budget on the graph policy; the 12-word slot; passes and samples
  first, then resolution ("start on the lower resolution step").
- Always needs asking: any push, any deletion, any Modal run, a restart of the house, a Turing compile.

## 8. Still running

Nothing. This lane started no server, no remote job and no background process.

## 9. First message

> You take over the lane "tensor levels" of the SpeakToMe project. Read
> `F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\00-coordinator.md`, then `tensor-levels.md` beside it,
> then the first section of `F:\nogodsnomasters\AGENTS.md`. Work on branch `claude/tensor-library-levels` in
> `F:\nogodsnomasters\srv\state\content\checkouts\17\nodus\claude__tensor-library-levels`. Start at section 6, the first step
> not marked done. Do not push, do not submit for review, do not touch the running house. Before any compile longer than a few
> seconds, check that the owner has allowed it. After each commit, update `tensor-levels.md`: section 2, section 5 for
> anything measured, and section 6.
