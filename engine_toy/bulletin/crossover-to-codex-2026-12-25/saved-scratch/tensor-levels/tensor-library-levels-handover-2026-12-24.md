# Tensor library levels and worker choice — hand-over, 2026-12-24

## Update, later the same day: the owner's answers, and commit `cb4df9a`

The branch now has two commits on `6b8ae75`: `e25becf` (below) and `cb4df9a` (the budget). Same state: not pushed,
merged, submitted, built or run; the same `g++ -fsyntax-only` pass was repeated over the test and the library, no errors.

1. **Budget in the library: yes. Built in `cb4df9a`.** Request packet op 14 `Budget`: `request[3]` a law's program
   (0: every law), `request[4]` the time in ns an order should be back in (0: none, at most an hour). Saved with the
   row (still settings version 6; nothing has been built or saved with the earlier layout) and said on the `workers`
   port: `WorkerState` is now 13 words, `budget_ns` last. Rule (`budget_level_locked`, called per order in
   `send_laws_locked`): while the chosen worker's own answers at the order's level say one more order would be back
   later than the budget, the order is cut one level further, within what `Level`, the work packet and the law allow,
   and the worker is chosen again for that level. A level that worker has not answered yet is tried before anything
   is cut further. Nothing is remembered between orders, so they leave whole again when the worker is quick enough.
   Test stage 6 in `tests/library_levels_test.cpp`.
2. **Batch slot form** (owner: the fabric kernel is the one thing being standardized, so its form must be well
   thought out, universal and without overhead). Not designed yet. What is there: word 0 of a slot is its kind and
   also its payload's word count (7 work, 9 receipt); a work slot's two spare words carry the GPU adapter's identity,
   which the work row hands on to its job when the job takes an assigned identity. A receipt's nine words are all
   used ({status, device, batch, dispatch ns, work id, base, lease ns, total ns, steps run}). The CPU law row, of
   which the spring fabric is one layout, runs the same compiled form as the law worker
   (`void entry(void** buffers, int32_t* extents)`) over named input and output feeds, so a level there is the same
   record as `LawLevel` (an entry, places among the inputs, places among the outputs) on `CpuLawLayout`.
   Put to the owner, not built: widen the slot from 10 to 12 words, so a work slot is the library's U64[8] work
   packet as it is (level eighth), then the adapter's two words, one spare; and a receipt is its nine words, the
   level run, one spare. 16 bytes a slot, nothing per item; every batch reader and the tensor mint's blank size
   change together, and so must an older worker build (Oracle) before it shares batches.
3. **The level run, said back:** the owner wants at most a flag back to the library, nothing for calling code. On
   the law path that is already so: the answer carries the level only when it is not 0 (8 bytes), and the orderer is
   told nothing. A batch receipt has no such flag yet; it belongs to the slot form in 2.
4. **`level` on the graph policy: the owner thinks yes, after an explanation.** Not built: the policy is applied in
   `src/headless/nodus_headless_abi.cpp`, which the main session is editing, and it raises `graph_policy::kVersion`.
5. **The stray branch `tensor-library-levels` is deleted** (`reviews_branch_delete`, work discarded; it held no
   commit of its own).

---

Commit `e25becf` on `claude/tensor-library-levels` (Nodus), one commit on top of local `nogodsnomasters` `6b8ae75`.
Checkout folder: `C:/dev/Powershell/srv/state/content/checkouts/17/nodus/claude__tensor-library-levels`.
Not pushed, not merged, not submitted for review, **not built and not run**. The only check made is a
`g++ 13.2 -std=c++20 -fsyntax-only` pass (it writes nothing) over `tests/library_levels_test.cpp`,
`tests/fixtures/level_law.cpp`, `src/tensor_state_library_tool.cpp`, `module_library/source/tools/law_worker.cpp`,
`src/nodus_link_rows.cpp`, `include/law_worker.h` and `tools/native_console.h`: no errors. MSVC and Linux ARM64 have
not seen it. The existing `law_orders` test was traced against the new rule by reading only.

## 1. What exists (before this commit)

**The rule as written** — `TensorStateLibraryTool::choose_target_locked(program, lanes)`:
candidates are the worker targets allowed for the program (`program_targets_`), minus a remote lane that is not
ready, a law worker whose cable had no room this turn, and a law worker with `at_once` (64) orders out.
`score = (orders out there + 1) * (average total ns + 1)`, lowest wins. The average is the last 8 completions for
exactly `(api, device, program, lanes)`; a target with no completion yet has average 0. A worker that left work
unanswered is multiplied by 1e12 for a while.

**What a worker declares about itself to the library:** nothing. The library knows only which targets may run a
program, a law's buffers, and what it measures itself (send to answer, the worker's own `ms`, orders out, silence).
A law worker's `threads` and `pending` are its own settings and never reach the library.

**What a job declares:** card, base address, invocations, work id, Y invocations, an optional fixed target, program.
No deadline, no quality, no level.

**Faults in the rule**
1. An unmeasured worker scores `out + 1` (at most 65) against measured workers' scores in ns, so until its first
   answer is back it takes the whole burst, up to 64 orders.
2. The average under load already contains queue wait, and is multiplied by `out + 1` again; that product also
   assumes the worker takes orders one by one, which a law worker with a thread per processor does not.
3. The trip is never told apart from the work, though both are measured.
4. Each new lane count starts a fresh, unmeasured window.
5. None of it is a number anyone can set or read on a port.

**Where the measured 71–74 ms against 3.4 ms came from:** `row_travel_test` with a real worker on Oracle, through the
**work shift** row at route 0 ("send one whenever there is room away"), not through the tensor library. Route 1
(`ea185b6`) answered it there. The library's law path has never been cabled to a worker on the live house;
`configure_laws` is used only by the packets test and saved settings. In `tools/house_build/build_compute.cpp` each
Phong program is pinned to one graphics worker and no law target is configured, so the renderer's jobs have no
choice to make today. The library's rule has fault 1, which is the same mistake in another place.

## 2. The level contract, as built and as proposed

Built (the least-committal form, all of it numbers on existing ports and records):

| Who | Declares | Where |
|---|---|---|
| Program record | which levels exist: level k = another entry of the same compiled library, reading some of the program's inputs and writing some of its outputs | `LawProgram.levels` (worker settings, `worker_offer` JSON `levels`), `Library::Law.levels` |
| Job | how deep it may be stripped (0 = never) | work packet word 7 (U64[8]; U64[7] and U64[6] still taken) |
| Library | how far orders are stripped now, per program or for every law | request packet op 12 `Level`; settles `{card, program, 0, Ok/Invalid}` |
| Order | the level it left at | `WorkItem.level` |
| Answer | the level that was run | `WorkOutputs.level`; worker status 5 = "I have not that level" |

The level an order leaves at is the least of the three. A dropped output keeps its last value in the library. A
worker that answers 5 (or 3, as a worker built before levels does) gets that program whole from then on, and the
order is sent again whole. Routing numbers ride the same request packet (op 13 `Route`): trial, at once, patience,
and a per-worker lean in per mille. What the library knows of each worker (`WorkerState`, 12 words: out, samples,
alone ns, each ns, work ns, expected wait, level now, lean, silent) leaves on a trailing `workers` port each time an
answer changes it.

Stress, as it can be measured with what exists: the library's own expected wait per worker (now on the `workers`
port); the graph meter's `PathReading` for the order and settled cables (`occupancy`/`slots`, `refused`,
`full_ticks`); a table's `wall_seconds`/`runs`. A level change is requested with a `Level` packet and answered on
`settled`; the level in force is repeated in every `WorkerState`.

**The one question for the owner:** should the library itself strip a level when the expected time back at its best
worker is over a per-program budget (one more number on the same port, 0 = off), or should it only ever obey the
`Level` number something else writes (a board switch now, the shadow GNN later)? My recommendation is the budget
number in the library, since the owner's words are "it should be able to trim the job down under stress", with the
outside setter still able to write `Level` directly.

Not built, each a design choice or outside this task's files:
- a level word for batch slots (GPU and CPU fabric workers): the 10-word slot has no spare word (8–9 carry the
  adapter identity), so batch workers cannot be told a level without a slot-layout change;
- levels that change a buffer's size or precision: those need their own addresses;
- the level run, said per order to the orderer: `Settled` is four fixed words;
- a `level` setting on `graph_policy` Path/Table, so the policy hook's apply/confirm/revert carries it: it bumps
  `graph_policy::kVersion` and touches headless files the main session is editing.

## 3. What was built

- `include/nodus_work_records.h`: `WorkItem.level`, `WorkOutputs.level`; written last and only when not 0.
- `include/law_worker.h`: `LawLevel`, `LawProgram.levels`; settings version 2 only when a level is listed.
- `module_library/source/tools/law_worker.cpp`: runs the level's entry on the level's buffers; status 5.
- `tools/native_console.h`: `worker_offer` takes `levels`.
- `include/tensor_state_library_tool.h`, `module_library/source/tools/tensor_state_library.cpp`: ops 12/13, work
  packet word 7, `Law.levels`, the `workers` port, the new score for law targets, settings version 6 (only when a
  level or a routing number differs from before; otherwise 3/4/5 as it was).
- `tests/fixtures/level_law.cpp`, `tests/library_levels_test.cpp`, `CMakeLists.txt` (target `library_levels_test`,
  fixture `level_law`, after `test_tensor_state_library_packets`).

**The new score for a law worker:** expected time back = `alone + each * out`, from a line through its newest eight
`(orders ahead when sent, time away)` answers; times `lean / 1000`. Where all answers left with the same number
ahead, `each` is read as a whole order, as the old rule read it. Unmeasured with fewer than `trial` (1) orders out:
tried first. Unmeasured beyond that: after every measured worker, still taken when no measured worker can take the
order. GPU, CPU and remote batch targets are scored exactly as before.

**Test stages** (`library_levels_test <level_law library>`, the library row and two law worker rows in one process,
the second worker's orders optionally delayed): a cut order carries fewer bytes, writes only its level's output and
leaves the other; `Level` by request packet, refused for a program that is no law; work that allows no stripping
stays whole; a worker without the level answers and the order is resent whole, once; save and reload as version 6
with the same bytes; a burst of 6 with one worker unmeasured sends it exactly 1; both measured with one 200 ms away,
all 6 stay near; `lean` sends one the long way; `at once` 2 splits a burst of 5 as 2 + 2 + 1 waiting; a library with
no levels still saves as version 5; a level naming an output the law lacks is refused; no tensor left.

**Compatibility with the older worker on Oracle (`3628c25`):** a whole order is the bytes it always was. A cut order
is read by it as wrong inputs (status 3), and the library then sends that program whole to it.

## 4. Read only, not changed

`work_shift.cpp`, `cpu_fabric_dispatch.cpp`, `graph_policy.h`, `canvas_timing_snapshot.h`, `contract_negotiator.h`,
`nodus_market_offer.h`, `nodus_link_jobs.h`, `gpu_work_row_tool.h`, `tools/house_build/build_compute.cpp`,
`house/phong_board.cpp`, `work_cable_test.cpp`, `row_travel_test.cpp`, `tensor_state_library_packets_test.cpp`,
`scale_law.cpp`, `src/nodus_link_rows.cpp`, `cmake/auto_sources.cmake`. `row_worker.cpp` and the kit files were not
opened. Nothing in `C:/dev/Powershell/nodus`, the build tree, the house, the gateway or Oracle was touched.

## 5. Follow-ups, not done

- An empty branch `tensor-library-levels` (no `claude/` prefix, at `db8aee9`) was opened by mistake and its folder
  closed; the branch is still registered. Removing it needs the owner's OK.
- `tensor_state_library.cpp` includes `house/video_profile.h` and calls `nodus::video_profile::mark`: a house name
  in base Nodus code, there before this work.
- `serialize()` reads the cycle's state (`laws_`, now also the level and routing numbers) under `mutex_` only, as it
  did for `laws_` before; taking `cycle_mutex_` there would invert the lock order used by law answers.
- The house build configures no law targets, so nothing on the live house uses any of this until one is cabled.

## Update 2026-12-25: stopped by the checkout service

- Branch `claude/tensor-library-levels` is clean at `7a70eb3`. Nothing was committed after `cb4df9a`.
- `checkout_status` and `checkout_edit` answer 409 for Nodus since the drive switch: Git does not trust
  `F:/nogodsnomasters/nodus` for the account the service runs as.
- Ready to go in with one `checkout_edit`: `tensor-levels-slot12.patch` (12-word batch slot, 10 files). `git apply --check`
  passes against `7a70eb3`; syntax check only, not built, not tested.
- `tensor-levels-candidates-2026-12-25.md`: every program's candidates, scores and the faults found.
- `tensor-levels-graph-policy-patch-2026-12-25.md`: level and budget on the graph policy, for the main session.
- Not written: the restore-after-budget-cut test and fix, batch scoring, levels on the batch path, `serialize` lock order.

## Update 2026-12-25, later: three changes in the checkout folder, uncommitted

Diffs in this folder, in this order, each to be its own commit; they apply on `7a70eb3` and on `04ad348`:

1. `tensor-levels-slot12.patch`: the 12-word batch slot. Needs the full lay.
2. `tensor-levels-look-again.patch`: `Route` number 5, look again (usual value 64, 0 = never); `serialize` takes
   `cycle_mutex_` first; test stage 7. Library settings version 7 only where the number is not 64.
3. `tensor-levels-batch-score.patch`: batch workers scored as law workers are; lean and look again for them too; test
   stage 8 (CPU and a played remote lane, no GPU).

Syntax check only: nothing built, no test run. The checkout service still answered 409 for Nodus at the end.
To commit them one by one with `checkout_commit` (it commits everything in the folder), put the folder back to one step
at a time from these diffs.

Not done: carrying a level above 0 on the batch path (no batch worker strips a program), a real program with a level 1,
the graph policy change itself (the main session's files).

## Update 2026-12-25, after the slot went in as `1078586`

The folder's files are now `1078586` plus four diffs, in this order, each its own commit:

1. `tensor-levels-look-again.patch` (restore after a budget cut)
2. `tensor-levels-batch-score.patch`
3. `tensor-levels-batch-levels.patch`: a program that travels in batches can have levels
   (`configure_program_levels`, library settings version 8). Level, Budget and Look again hold for it. The slot carries
   the level; the work row hands it to the job on a ticket of eight words {card, base, invocations, work id, worker,
   adapter, node mask, level}, sent only when the level is not 0; the job answers ten words, the last the level it ran
   at. Its time is kept under that level. The "workers" port is there for such a library too, after its other ports.
   Test: `library_levels_test`, stages 9 and 10.
4. `tensor-levels-phong-strip.patch`: the Phong frame has three levels (`phong_level_drops` in `phong_board.h`): 1 drops
   multisampling and the lens's blur, 2 also highlights, 3 also shadows. Recorded exposures, panoramas, stills and views
   wider than a lens are always whole, and the receipt then says 0. A frame drawn without shadows owes the sun's map to
   the next whole one. The builder declares the levels. Test: `phong_raster_test <package> [picture file]`, last part.

The branch's own head is still `7a70eb3`: merge `claude/next-lay-together` first, then commit these one by one.

Nothing sets a level or a budget on the house yet, so it draws whole until the graph policy change is in (or a request
packet, op 12 or 14, program 0x50484f4e475f474c, is sent to a library order port). A stripped frame is quicker, so the
panel's AUTO stays on Marble Studio Phong longer.

`tests/phong_raster_test.cpp` does not compile with g++: `phong_raster.cpp` and `camera_rack.h` both have a
`CameraOptics`. That was so before; the Windows compiler built it on 2026-12-24.

## Update 2026-12-25: committed; the patches are history

This replaces what the sections above say about the branch head and about committing from the diffs.
`claude/tensor-library-levels` (Nodus), head `f44551b`: merge `93c942f` of `claude/next-lay-together` (`84b9868`), then

1. `4a0e008` look again (restore after a budget cut)
2. `ddca553` batch workers scored as law workers
3. `35b76a4` levels for programs that travel in batches
4. `f44551b` the Phong frame's three levels

Not pushed, not submitted (`reviews_submit` must not be called: it leads to a push the owner has not agreed to). Not built or
run; g++ syntax check only.

What each changes in saved sizes, ports and columns: 1 to 3 change none of the house as it is laid (settings version 7 is
written only where look-again is not 64; version 8 and the extra port "workers" only where a batch program has levels, and
only the house builder in 4 declares any). 4 does, at a lay: the library row gets the port "workers" after its others and
settings version 8. No batch slot, edge or table column changes in any of them.

Swapping into the running house (from reading, not tried): the house's library is inside `archive_library_session`. A
replacement is made and given its saved state while the old row is still alive, and it registers its rows under the same ids
in the same registry, which refuses a second one, so the replacement should be refused and the old row stay. The raster is no
table row but the job inside a `gpu_work_row`, so it cannot be named for a swap either. So all four belong in the next lay.

## Update 2026-12-25, evening: the resolution step

The four commits above are in the lay branch and phong_raster_test ran there (`studio-game/logs/photo-raster.log`, 1280x720,
medians): whole 49.5 ms, level 1 39.4, level 2 38.5, level 3 27.4. The table's level and budget are in too (`9075493`).

New: `f583f91` on `claude/tensor-library-levels`, on top of `bb886a0`. Level 4 draws the frame at 3/4 of its width and height,
level 5 at 1/2, into `Studio::small_`, enlarged into the feed's picture by a linear blit. `phong_level_steps` in `phong_board.h`
replaces `phong_level_drops`. Syntax check only; not built, not run. It changes no port, column or settings version; a library
already laid has 3 levels saved and keeps to 3 until it is laid again.

## 2026-12-25, 20:30

Head is `fe645fb` (lay branch `abf4738` merged, `f583f91` resolution, `fe645fb` table level: test in a running graph, and the setting passed to rows in their own process). Syntax check only. The full state is in `engine_toy/bulletin/crossover-to-codex-2026-12-25/tensor-levels.md`.

## 2026-12-25, 20:55

Head `01ff22a`, all four tests pass, ready to merge. Results in `engine_toy/bulletin/crossover-to-codex-2026-12-25/tensor-levels.md`, section 5. This lane has stopped.
