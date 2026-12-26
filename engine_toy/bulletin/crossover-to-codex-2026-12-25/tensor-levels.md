# Tensor levels: crossover document

Lane: quality levels for the jobs Nodus's tensor library hands out, and its choice of worker.
Written 2026-12-25, 20:00 local time; the test results are from 20:50; rewritten 21:30 for a job
that starts from the default branch. Everything this lane made is on Nodus's default branch (`nogodsnomasters`), merged as `adc3f3a`. "Checked today" means run or read today; the rest is marked.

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
| Level and budget on the graph policy | done by the main session | merged; test passed on a running graph (`library_stress_test`) | `9075493` |
| Proof that a table's level and budget reach a batch in a running graph | done | test passed (`library_stress_test`, 0 failures); merged `adc3f3a` | `fe645fb` |
| The same setting for a row in a process of its own (it was not told) | done | test passed (`row_process_test`, 0 failures); merged `adc3f3a` | `fe645fb` |
| Resolution: levels 4 and 5 (3/4 and 1/2 of width and height) | done | test passed and timed (`phong_raster_test`); merged `adc3f3a`, not played | `f583f91` |
| Pixel precision, the other half of the second step | not started | needs its own design | section 6 |
| Resolution or precision for jobs other than the live frame | not started | no program but the live frame has levels | |
| Which job and worker the owner saw chosen badly | open | needs the owner | section 7 |
| Levels seen in the house by the owner | not done | needs a lay and someone playing | |
| Stress taken from the graph's own meter | not started | the library uses its own answer times only | |
| Something that sets levels by itself (the balancing network, a board switch) | not started | the setting exists for it | |

## 3. Where things are

- Code: Nodus, default branch `nogodsnomasters`, from `adc3f3a` on. No other branch is needed. Your own is `codex/tensor-levels`;
  the checkout service starts it from the default branch and makes its folder,
  `F:\nogodsnomasters\srv\state\content\checkouts\18\nodus\codex__tensor-levels`.
- Nothing uncommitted is left anywhere.
- Beside this file, in `saved-scratch/tensor-levels/`:
  - `tensor-library-levels-handover-2026-12-24.md`: the old rule, the design, every step. History; this document overrides it.
  - `tensor-levels-candidates-2026-12-25.md`: every program, its possible workers, the scores before the fix.
  - `tensor-levels-graph-policy-patch-2026-12-25.md`: how level and budget went onto the graph policy; since built.
  - `level0.jpg` to `level5.jpg`: the live frame at every level, one view.
  - `test-outputs/`: what the four tests printed on 2026-12-25, and the raster's log from that morning.
  - `raster_wrap.cpp`: for the syntax check in section 4.
- The report of 2026-12-24: `engine_toy/bulletin/continuations-2026-12-24/tensor-levels.md` (its section 11 overrides its
  section 8). Its items O1, O3, O5 to O9, O13 to O15 and O19 are since done; O4, O10 to O12, O17, O18, O20 are not.
- **Do not call the checkout service's `reviews_submit`** unless the owner asks for a review: an unopposed submission is accepted
  after half an hour and then pushed.

The code, by file:
- `module_library/source/tools/tensor_state_library.cpp`, `include/tensor_state_library_tool.h`: `choose_target_locked` (which
  worker), `order_level_locked` (which level), `budget_level_locked`, `look_again_locked`, `deepest_level_locked`.
  `table_level_` and `table_budget_ns_` are the table's own setting, read each time the row runs.
- `include/gpu_work_row_tool.h`, `module_library/source/tools/gpu_work_row.cpp`: hands a job its level; carries back the one it ran.
- `module_library/source/tools/house/phong_board.h`: `phong_level_steps`, what each level of the live frame drops.
- `module_library/source/tools/house/phong_raster.cpp`: `Studio::strips`, `Studio::draw`, `prepare_small`.
- `tools/house_build/build_compute.cpp`: `configure_program_levels` tells the library the live frame has levels.

## 4. How to work here

Building: the owner's standing rule is no compile over a few seconds without their word for it. One tree,
`F:\nogodsnomasters\studio-game\build-next`, belongs to the coordinator's copy of the source. For your own checkout make your own tree, outside every
repository. Configuring took 19 s and downloads no package; `<source>` is your checkout folder, `<build>` your build folder:

```
cmake -S <source> -B <build> -G "Visual Studio 17 2022" -A x64 -DNODUS_ENABLE_TORCH=OFF -DNODUS_NO_DEPS=ON -DVCPKG_MANIFEST_INSTALL=OFF -DVCPKG_INSTALLED_DIR=C:/dev/Powershell/studio-game/inputs/vcpkg -DCMAKE_TOOLCHAIN_FILE=C:/vcpkg/scripts/buildsystems/vcpkg.cmake -DCMAKE_PREFIX_PATH=C:/dev/Powershell/studio-game/inputs/vcpkg/x64-windows -DEigen3_DIR=C:/dev/Powershell/fftfree/build/_deps/eigen-build -DNODUS_OPENSSL_ROOT=C:/dev/Powershell/nodus/dev_bundle/deps/openssl-4.0.3 -DNODUS_PYTHON_EXECUTABLE=C:/Users/alber/AppData/Local/Programs/Python/Python311/python.exe
```

The four test programs and their helpers took 410 s from nothing, with four jobs while another build ran. Set `TMP` and `TEMP` to a
folder of your own first, so two builds do not share one:

```
cmake --build <build> --config Release --target library_levels_test level_law library_stress_test phong_raster_test row_process_test apart_row nodus_row_host -- /m:4 /p:CL_MPCount=1 /v:m /nologo /nodeReuse:false
```

Running (no Python and no environment variables needed; the programs are in the tree's `Release` folder, run from there):

| Command | Good output | Time |
|---|---|---|
| `library_levels_test.exe level_law.dll` | last line `library_levels_test: 0 failures` | under a minute |
| `test_tensor_state_library_packets.exe` | last line `0 failures` | under a minute |
| `test_volunteer_cycle.exe <glslangValidator> <nodus folder> <nodus\module_library> <work folder>` | `PASSED: 16 packets of 2 programs ...` | not timed; it builds one row |
| `library_stress_test.exe` | last line `library_stress_test: 0 failures` | under a minute |
| `row_process_test.exe <work folder> apart_row.dll` (needs `nodus_row_host.exe` beside it) | last line `row_process_test: 0 failures` | under 2 min; its two `[row fault]` lines are meant |
| `phong_raster_test.exe <package folder> <picture file>` | `ok   phong_raster levels: 5 of them`, exit 0 | 18 s |

A package folder is for example `F:\nogodsnomasters\studio-game\lit-photo-house\game`. The raster test also writes
`<picture file>.level<k>.bmp`, one a level.

Syntax check without building, about a minute, from the checkout folder:

```
g++ -std=c++20 -fsyntax-only -DNOMINMAX -DWIN32_LEAN_AND_MEAN -DNODUS_REPO_ROOT="x" -D_WIN32_WINNT=0x0A00 -DNTDDI_VERSION=0x0A000000 -I. -Iinclude -Isrc -Imodule_library/source/tools -Itests -Isrc/headless -Ithird_party <file>
```

`tests/phong_raster_test.cpp` does not pass that check as it stands: `phong_raster.cpp` and `camera_rack.h` both define
`CameraOptics`. The Visual Studio compiler takes it. With g++, check `raster_wrap.cpp` (section 3) instead, which renames one.

Rules of this lane:
- Commit only on `codex/tensor-levels`, through the SpeakToMe checkout service, never a hand-made Git worktree.
- Source files have Windows line endings; keep them.
- A row never steps a graph or waits for an answer. A test program may step its own graph, as a host does.
- No house names in the library, the slots or the work row. House choices belong in `build_compute.cpp`.
- Rebuild together everything that includes `tensor_state_library_tool.h`: the class layout is shared.
- No graphics work on Oracle. No Modal runs: they cost money.

## 5. What was learned

Results on this PC, 2026-12-25 20:50, of the commit that was merged (`01ff22a`, now inside `adc3f3a`). The merge commit itself was
not built by this lane:

| Test | Result |
|---|---|
| `library_stress_test` | pass, 0 failures. Jobs were told 0 with nothing set, 1 with level 1 on the library's table, 2 with a 1 s budget, 0 again when taken off, and 0 with the setting on the work table |
| `row_process_test` | pass, 0 failures |
| `library_levels_test` | pass, 0 failures |
| `phong_raster_test` with `lit-photo-house\game` | pass, exit 0, `levels: 5 of them` |

The live frame at 1280 x 720 in that run (medians of 24 draws; the card was also in use by something else, 46 % when looked at):

| Level | Drops | Drawn at | Median | Least | Pixels changed by more than 2 of 255 |
|---|---|---|---|---|---|
| 0 | nothing | 1280 x 720 | 54.0 ms | 53.2 | 0 % |
| 1 | antialiasing, lens blur | 1280 x 720 | 41.9 ms | 40.7 | 13.1 % |
| 2 | also highlights | 1280 x 720 | 41.0 ms | 39.4 | 14.0 % |
| 3 | also shadows | 1280 x 720 | 29.2 ms | 28.0 | 38.3 % |
| 4 | also pixels | 960 x 540 | 22.9 ms | 21.7 | 38.2 % |
| 5 | also pixels | 640 x 360 | 15.2 ms | 13.8 | 39.1 % |

The pictures (`saved-scratch/tensor-levels/level0.jpg` to `level5.jpg`), looked at by the agent, not by the owner: the view stays in
place at every level. At level 1 thin cables break into dashes. At level 3 the lost shadows change the picture most: walls and lawn
go flat and light passes through. Level 4 is close to level 3; at level 5 edges and thin posts are visibly coarse.

- Times of the live frame at 1280 x 720 on this PC, medians of 24 draws, from the log of that morning: whole 49.5 ms;
  level 1 (no antialiasing, no lens blur) 39.4; level 2 (also no highlights) 38.5; level 3 (also no shadows) 27.4. Pixels
  that changed by more than 2 of 255: 13 %, 14 %, 38 %. An earlier run (`garage-raster.log`,
  another package, 2026-12-24) had medians of 93, 72, 70 and 38 ms, but its fastest draws were 51, 40, 39 and 28; why was not looked into.
- Level 2 saves about 1 ms, so it is hardly worth a step of its own.
- Resolution comes after shadows, as the owner chose, so levels 4 and 5 have no shadows either: light passes through walls.
- Old scoring faults, all fixed: a worker that had never answered took every job; waiting was counted twice; a worker once
  slow was never tried again.
- **The library cannot be swapped into a running house** (read, not tried). It sits inside `archive_library_session`; the new
  one is made while the old one lives, and registers the same row names, which is refused. It needs a lay or a restart. The
  raster is a job inside a `gpu_work_row`, so a swap cannot name it either.
- A house laid with three levels keeps to three, whatever the raster can do. Five need a lay.
- No level changes a panorama, a high-range (linear) capture or a picture that belongs to no feed: `Studio::strips` leaves them whole.
- `fe645fb` changed what a house and `nodus_row_host.exe` say to each other: always build the two together.
- Fault found, fixed in `fe645fb`: a row that runs in a process of its own was not told its table's level and budget.
- Fault found, not fixed: such a row also cannot say how many packets it still holds (`ToolRowPortAccess::holds`;
  `src/row_process.cpp` does not pass it on), so its table is not run again for them within a tick.
- Fault found, not fixed: `tensor_state_library.cpp` includes `house/video_profile.h`, a house name in base code.
- A faster frame makes the Phong panel's AUTO shader stay on the best shader longer.

## 6. Next steps, in order

1. Show the owner `level3.jpg`, `level4.jpg` and `level5.jpg` and ask the question of section 7 about the order. If they want
   resolution before shadows, change `phong_level_steps` in `module_library/source/tools/house/phong_board.h`; `phong_raster_test`
   checks it.
2. When a house laid from `adc3f3a` or later is running: set level 1 to 5 on the library's table on the house's graph page
   (`tools/house_graph.py`, field `level`) and have someone play it. Then a budget (field `budget`, in microseconds) instead of a
   level: the frame should get cheaper under load and go whole again after.
3. Pass `holds` on for rows in their own process: `src/row_process.cpp`, in the way `Op::Stress` is, with a case in
   `tests/row_process_test.cpp`.
4. Pixel precision: the lens target is 32-bit float a channel (`CameraLensPass::target`, `GL_RGBA32F`); 16-bit from level 1 up
   is the obvious first try. Measure with `phong_raster_test` before keeping it.
5. Levels for the spring, ray and archive jobs (`configure_program_levels` in `tools/house_build/build_compute.cpp`, and a job
   that reads its level). First decide what each may drop: that is the owner's to say.
6. Take stress from the graph's own meter, or let the balancing network set the table's level through the policy.
7. Take `house/video_profile.h` out of `tensor_state_library.cpp`: no house names in base code.

## 7. Waiting on the owner

- **Which job and worker looked badly chosen?** The likely ones are the spring, ray and archive jobs; the live frame has only
  one possible card. The rule itself is fixed, so I recommend asking only if a bad choice is seen again.
- **Should resolution drop before shadows?** The owner chose passes first. By the figures in section 5 the lost shadows change the
  picture far more than the lost pixels do, so I recommend resolution first; the order is one line in `phong_board.h`.
- Tuning numbers now in use, all settable: look again after 64 orders; 1 trial order to an unknown worker; 64 orders at once.
- Approved, do not ask again: "budget in library"; level and budget on the graph policy; the 12-word slot; passes and samples
  first, then resolution ("start on the lower resolution step").
- Always needs asking: any compile over a few seconds, any push, any deletion, any Modal run, a restart of the house, a Turing
  compile. What the owner allowed on the evening of 2026-12-25 ("Yes, tonight") was for that evening.
- To be deleted with the owner's OK, needed by nobody: `F:\scratch\tensor-levels` (424 MB, this lane's old build tree).

## 8. Still running

Nothing. No process, server or remote job of this lane is left.

## 9. First message

> You take over the job "tensor levels" of the SpeakToMe project. Read
> `F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\00-coordinator.md`, then `tensor-levels.md` beside it, then
> the first section of `F:\nogodsnomasters\AGENTS.md`. All earlier work is on Nodus's default branch. With the `speaktome` tools call
> `checkout_open` with repository `nodus` and branch `codex/tensor-levels`; it starts from the default branch. Work in the folder it
> makes and commit with `checkout_commit`. Start at section 6, the first step not marked done. Do not push, do not call
> `reviews_submit`, do not touch the running house. Before any compile longer than a few seconds, check that the owner has allowed
> it. After each commit, update `tensor-levels.md`: section 2, section 5 for anything measured, and section 6.
