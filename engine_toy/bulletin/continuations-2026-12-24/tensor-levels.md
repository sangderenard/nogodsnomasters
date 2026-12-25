# tensor-levels: continuation report (2026-12-24)

## 0. In one paragraph

Your task was to give Nodus's tensor library and its workers contract-arranged quality levels that a job can be
stripped to, and to make the library choose workers well. What exists is two commits (`e25becf`, `cb4df9a`) on
`claude/tensor-library-levels` that add levels, a time budget and a new worker score on one path only: law orders sent
to `nodus.law.worker` rows. Neither commit has been built or run; the only check is a `g++ -fsyntax-only` pass, which
under the read-first page is "not checked". **The single most important thing owed: neither half of the owner's ask has
any effect on the running house.** The house builder (`tools/house_build/build_compute.cpp`) configures no law target.
The renderer's jobs go through the library in batches to batch workers; your code scores those targets exactly as
before and gives their jobs no level. The worker choice the owner saw and complained about is unchanged, and the levels
exist only on a path the house does not use. Of the 17 asked items in section 1, none has been checked by building or
running; several exist as committed code for the law path only.

## 1. What you were asked

The owner's words that created the task:

- "tensor library and it's workers need to have formal contract arranged levels that can be stripped for speed, so
  that not only should the library pick the right workers, it should be able to trim the job down under stress"
- "the tensor library is supposed to have some sense about it guiding which workers it choses, that seems like a poor
  choice"

The second sentence was said while looking at the running house, where the renderer's jobs go through the tensor
library to batch workers (GPU, CPU fabric, remote) and the library was seen choosing a worker badly. So the ask has
two halves: the library picks the right worker on the live house's real job path, and jobs carry formal,
contract-arranged levels that can be stripped under stress.

Key sentences of the brief: "make the library's choice of worker follow them"; "what a level is (which outputs, sizes,
precision or passes a job may drop at each), who declares them (the program's record, the job, the edge), how stress
is measured ... and how a level change is requested and answered on ports"; "Reuse the existing contract and policy
mechanisms; do not invent a parallel one"; "Build what is not in question: the worker choice using what the library
already measures, and the level carried on the job and honoured by at least the CPU law worker, with a test in
`nodus/tests`"; "levels and choices must be numbers on ports and contracts that something else can set" (a shadow
graph neural network is to drive load balancing later).

Distinct things asked:

- A1. Report what exists: the selection rule, what a worker declares, what a job declares, where the measured poor
  choice comes from.
- A2. Define a level: which outputs, sizes, precision or passes a job may drop at each.
- A3. Say who declares levels: the program's record, the job, the edge.
- A4. Say how stress is measured, including queue depth and time per item from the graph meter.
- A5. Say how a level change is requested and answered on ports.
- A6. Make the levels formal and contract-arranged, reusing the existing contract and policy mechanisms.
- A7. Bring real design choices to the owner as a short question.
- A8. The library picks the right worker, on the live house's job path.
- A9. The level is carried on the job and honoured by at least the CPU law worker.
- A10. The library can trim a job down under stress.
- A11. Levels and choices are numbers on ports and contracts that something else can set.
- A12. A test in `nodus/tests` in the style of `row_travel_test.cpp` and `work_cable_test.cpp`.
- A13. The standing rules: base Nodus with no house names, no graph stepping, Windows code in marked regions, builds
  on Linux ARM64, vectorized batches.
- A14. A plain statement of what was only read, what is committed, and that nothing was compiled.
- A15. (Later, from the owner: "yes widen to 12".) Widen the batch slot from 10 to 12 words.
- A16. Give the main session the exact targets to build and tests to run with expected output, and fix what fails.
- A17. Prepare the `graph_policy` change for `level` and `budget` as a patch description, not an edit.

## 2. Where your work is

- Repository: Nodus, `C:\dev\Powershell\nodus`. Default branch `nogodsnomasters`, at `d50c749`.
- Your branch: `claude/tensor-library-levels`, forked from `6b8ae75`. It is 2 commits ahead and 14 behind the default.
  Not merged, not pushed, not submitted for review.
  - `e25becf` "Tensor library: levels a law order can be stripped to, and a worker choice by expected time back"
    (9 files, +855/-58).
  - `cb4df9a` "Tensor library: a time budget under which it strips law orders by itself" (3 files, +118/-10).
- Whole branch against the default: 9 files, +963/-58: `CMakeLists.txt`, `include/law_worker.h`,
  `include/nodus_work_records.h`, `include/tensor_state_library_tool.h`,
  `module_library/source/tools/law_worker.cpp`, `module_library/source/tools/tensor_state_library.cpp`,
  `tests/fixtures/level_law.cpp`, `tests/library_levels_test.cpp`, `tools/native_console.h`.
- The main session's trial merge into the default had no conflicts. I did not merge; I confirmed that no file changed
  on the default since `6b8ae75` is also changed by your branch.
- Your note:
  `C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41\tensor-library-levels-handover-2026-12-24.md`.
  It is outside the project folder, so it is not in the copy to the new drive and can be lost. Its body says
  `WorkerState` has 12 words and that the stray branch is still registered; its "Update" section and the code
  supersede both (13 words; branch deleted).
- Your note names no scratch files. Your old checkout folder is
  `C:\dev\Powershell\srv\state\content\checkouts\17\nodus\claude__tensor-library-levels`. Do not use any copy of it on
  `F:` (read-first page, section 2).
- To get a working folder: use `checkout_open` for your existing branch (read-first page, section 3). The code is safe
  in the repository on `C:`. Bring the default in with
  `git -c safe.directory=<folder> -C <folder> merge --ff-only` only on a branch with no commits of its own; yours has
  two, so merge `nogodsnomasters` into it through the checkout system, or leave the merge to the main session. If the
  checkout connector does not answer, tell the main session and stop.

## 3. What exists, and how far each piece was actually checked

"Syntax only" means `g++ 13.2 -std=c++20 -fsyntax-only`, which the read-first page counts as not checked.

| Piece | Files | State |
|---|---|---|
| `LawLevel` and `LawProgram.levels`; law worker settings version 2 when a level is listed | `include/law_worker.h` | committed `e25becf`; not checked (syntax only) |
| `WorkItem.level`, `WorkOutputs.level`, written last and only when not 0 | `include/nodus_work_records.h` | committed `e25becf`; not checked |
| Law worker runs the level's entry; answers status 5 for a level it lacks | `module_library/source/tools/law_worker.cpp` | committed `e25becf`; not checked (syntax only) |
| `worker_offer` accepts `levels` | `tools/native_console.h` | committed `e25becf`; not checked (syntax only) |
| Work packet of 8 words, the level word last | `tensor_state_library_tool.h`, `tensor_state_library.cpp` | committed `e25becf`; not checked |
| Request ops 12 `Level`, 13 `Route` | same two files | committed `e25becf`; not checked |
| Request op 14 `Budget`, `budget_level_locked` | same two files | committed `cb4df9a`; not checked |
| New score for law targets (`law_wait_locked`) | `tensor_state_library.cpp` | committed `e25becf`; not checked |
| Score for GPU, CPU and remote batch targets | `choose_target_locked` | restructured; same rule as before (compared by reading) |
| `workers` port, `WorkerState` (13 words) | same two files | committed; not checked; cabled to nothing |
| Saved settings version 6 | `tensor_state_library.cpp` | committed; not checked |
| Test `library_levels_test`, fixture `level_law` | `tests/`, `CMakeLists.txt` | committed; never compiled or run |
| Existing `law_orders` test against the new rule | `tests/tensor_state_library_packets_test.cpp` | not checked (read only) |
| MSVC build; Linux ARM64 build | none | not done |
| Anything on the running house or public site | none | none |

The wire form as it is on the branch, confirmed by reading:

- A request packet is a `U8[n]` tensor, n >= 96. The first 96 bytes are `U64[12]`; word 0 is the operation, word 1 the
  card (ignored by these three), and the result is `{card, request[3], 0, Ok 0 or Invalid 1}` on the settled pin, or on
  the order port's reply pin.
- Op 12 `Level`: `request[3]` a law program (0: every law), `request[4]` the level (0: whole, at most 64).
- Op 13 `Route`: `request[4]` picks the number and `request[5]` is its value: 1 trial, 2 at once, 3 patience in ms
  (all with `request[3]` 0), 4 lean in per mille (with `request[3]` the law worker's target).
- Op 14 `Budget`: `request[3]` a law program (0: every law), `request[4]` nanoseconds (0: none, at most one hour).
- These three are accepted only as request packets; a bare `U64[12]` push does not take them.
- Work packet: `U64[8]` `{card, base, invocations, work id, Y invocations, target, program, level}`. The level word is
  word 7 counting from 0: the deepest level the work may be stripped to. `U64[7]` and `U64[6]` are still taken.
- An order leaves at the least of the `Level` number, the work packet's word and the number of levels the law lists;
  a budget can then push it further within the last two.

What a level can express today: another entry in the same compiled library that reads a subset of the program's inputs
and writes a subset of its outputs. Every buffer keeps the dtype and shape the program declares ("each laid out as the
program declares that buffer"). An output the level does not write keeps its last value in the library.

## 4. What you were asked and have not done

### O1. The worker choice on the running house is unchanged (A8)

- **Asked:** "not only should the library pick the right workers"; "that seems like a poor choice".
- **What exists:** on the branch, `choose_target_locked` has a new rule for law targets only. The `else` branch for
  batch targets gives the same score as before: `(queued + 1) * (average_total_ns + 1)`.
- **Why the note says it was not done:** "GPU, CPU and remote batch targets are scored exactly as before", and "the
  renderer's jobs have no choice to make today".
- **Is that a reason?** No blocker: it was not done. The second statement covers the Phong programs only. In
  `build_compute.cpp` the four Phong programs (`phong_program + 0..3`) are pinned to `graphics.front()`, but the ray
  program is allowed on every `nodus.volunteer.work` board, the spring program on those and on the CPU target, and the
  archive replay program on its `candidate_targets`. Where the house has more than one such board, the library does
  choose, by the old rule. How many work boards the running house has: not verified. The Phong pin is itself a choice,
  made by the builder from board order and never measured.
- **Done means:** on the live house's own job path, the program-to-worker decisions can be read (which job, which
  candidates, the numbers, the pick), and the bad pick the owner saw no longer happens, observed on the running house.
- **First step:** list, from `lay_compute_rack` in `build_compute.cpp`, every program in `targets` with its candidate
  list, then apply the trial and measured-wait rule to the batch branch of `choose_target_locked`. If the bad pick is
  the Phong pin, the change is in the builder: give the Phong programs a candidate list, and say what each candidate
  needs (a `phong_raster` work row exists only on the first graphics board today).

### O2. The poor choice the owner saw was never identified (A1, A8)

- **Asked:** "where the measured poor choice comes from"; the owner's second sentence.
- **What exists:** your note traces the 71-74 ms (Oracle) against 3.4 ms (here) figure to `row_travel_test` through the
  work shift row, not the tensor library, and says route 1 (`ea185b6`) answered it there. The commit exists.
- **Why the note says it was not done:** it treats that measured case as the answer and states the house has no choice.
- **Is that a reason?** No. The owner was looking at the running house. A different row's measured case does not explain
  what was on that screen. Nothing was observed or reproduced on the house's path.
- **Done means:** the report names the job (program number), the worker chosen, the worker that should have been, and
  the numbers that led to the pick, or says exactly what the main session or owner must capture to find them.
- **First step:** read `raster_settings`, `phong_settings` and the `targets` map in `build_compute.cpp`; then ask the
  main session for the library's `outstanding`/`queued` lines and the `video_profile` `dispatch` marks from a run.

### O3. Batch targets still have the fault you diagnosed (A8)

- **Asked:** "the worker choice using what the library already measures".
- **What exists:** your note: "An unmeasured worker scores `out + 1` ... so until its first answer is back it takes the
  whole burst". You fixed it for law workers. For batch targets an unmeasured device still has `average = 0` and scores
  `queued + 1` against measured scores in nanoseconds.
- **Why the note says it was not done:** no reason given beyond "scored exactly as before".
- **Is that a reason?** No blocker: it was not done. Batch targets are the ones the house uses.
- **Done means:** a test stage with two batch targets, one measured and one not, in which a burst sends the unmeasured
  one only the trial number; run and passing.
- **First step:** in `choose_target_locked`, apply `law_trial_` (or a batch counterpart set by `Route`) in the batch
  branch; decide what `queued` means for a device from `inflight_by_device_`.

### O4. No law target is cabled on the house (A8, A10)

- **Asked:** both halves of the owner's sentence, on the running house.
- **What exists:** the law path in the library, `nodus.law.worker`, and `worker_offer`. `configure_laws` is called by
  no builder.
- **Why the note says it was not done:** "nothing on the live house uses any of this until one is cabled".
- **Is that a reason?** Partly blocked on the main session, which owns cabling a law target on the house (section 6).
  It is not a reason for leaving the work unprepared: you have not said which program could become a law order, with
  what buffers, to which worker, or what lines the builder needs. The house's large jobs are GPU draw jobs with no law
  form, so this route may never carry the renderer; say so plainly if that is the finding, and put the effort in O1 and
  O5.
- **Done means:** a written builder change (program number, `Library::Law` declaration, `LawProgram` record with its
  levels, the cables including the `workers` port) that the main session applies, then orders observed going to a law
  worker on the house.
- **First step:** pick the candidate among the house's compiled CPU laws (the spring law is the one your note names)
  and write its `Library::Law` and `LawProgram` records.

### O5. Batch jobs carry no level and no batch worker honours one (A9, A10)

- **Asked:** "tensor library and it's workers need to have formal contract arranged levels".
- **What exists:** nothing for batches. The work packet's level word is dropped when a work slot is filled
  (`fill_and_settle_locked` copies packet words 0 to 4, then target and program).
- **Why the note says it was not done:** "the 10-word slot has no spare word".
- **Is that a reason?** It was waiting on the slot width. The owner has now answered, so it no longer holds.
- **Done means:** a level set on a work packet reaches `gpu_work_row`, the job row and the volunteer lane, at least one
  real job runs cheaper at level 1, and a test shows it.
- **First step:** O6, then define how a job row receives the level (the work token is `U64[4]`, `U64[5]`, or the 7-word
  assigned form built in `GpuWorkRowTool::dispatch`).

### O6. The 12-word batch slot is not designed in full or built (A15)

- **Asked:** "yes widen to 12". Also recorded in your note from the owner: the form "must be well thought out,
  universal and without overhead".
- **What exists:** your proposal only. A work slot is: word 0 the kind, words 1 to 8 the library's 8-word work packet
  unchanged (level last), words 9 and 10 the GPU adapter's identity, word 11 spare. A receipt is: kind, its nine words,
  the level run, one spare. 16 more bytes a slot, nothing per item.
- **Why it was not done:** waiting on the owner.
- **Is that a reason?** No longer. This is now owed work.
- **Readers and writers of the slot on `nogodsnomasters` `d50c749`, all of which change together:**
  - `include/gpu_work_row_tool.h`: `VolunteerSlots::kWords` (10), the layout comment, `GpuWorkRowTool::Packet`
    (`U64[9]`, becomes the payload of the new width).
  - `module_library/source/tools/tensor_state_library.cpp`: its own private copies `kSlotWords`, `kSlotNull`,
    `kSlotWork`, `kSlotReceipt` (not `VolunteerSlots`); `fill_and_settle_locked` (reads receipts, writes work slots,
    adapter words now at `slot[8]`, `slot[9]`); in `cycle_step`: both tensor classifying lambdas, the acceptance of a
    blank from the mint, the read, fill and write of each batch in hand, the outbound publish (`words[s+6]`) and the
    `video_profile::mark` loop (`words[s+4]`, `words[s+1]`).
  - `module_library/source/tools/gpu_work_row.cpp`: `GpuWorkRowTool::takes`, `execute_inline`, `execute_stack`,
    `dispatch`. `dispatch` indexes the packet by position (`p[4]` Y, `p[7]` and `p[8]` adapter in the 7-word assigned
    token); with the level inserted the adapter moves to `p[8]` and `p[9]`.
  - `include/nodus_link_volunteer_lane.h`: the `Slot` alias, `execute_stack`, `receipt` (a 10-value initializer),
    `start`.
  - `module_library/source/tools/house/browser_phong_preview.h`: `prepare`, `admit`, `read_order` index a `Slot`;
    `browser_phong_preview_host.h` owns the lane.
  - `tools/house_build/build_compute.cpp`: the tensor mint, `MintSettings mint{14, 2, {8, 10, 0, 0}, 4}` (the blank
    size, `U64[8,10]`) and its note string.
  - Tests with a literal 10 or positional slot words: `tests/tensor_state_library_packets_test.cpp` (the assigned work
    ticket, `linked_volunteer`, the CPU and remote stages), `tests/archive_gl_replay_dispatch_test.cpp`,
    `tests/browser_phong_preview_volunteer_test.cpp`, `tests/spectral_t5_vulkan_test.cpp` (uses `kWords`, but
    initializes the first eight words positionally).
  - I did not find a reader of the batch tensor in `cpu_fabric_dispatch.cpp`, which takes a `U64[4]` work token.
    `src/gpu_work_row_tool.cpp` registers CPU work rows that use the same row code. Confirm both yourself and list them.
- **Hazard to state and handle:** the library destroys a blank whose width is wrong
  (`d.shape[1]==kSlotWords ... else nodus_tensor_destroy(blank)`), and the mint's size is saved in the laid house. New
  row libraries over a house saved with `U64[8,10]` would stop all batched GPU work. Say whether this needs a full lay
  (the owner's OK) and what the main session must do in what order.
- **Also to settle:** word 0 is both the kind and the payload's word count (7 work, 9 receipt). Say what it is with an
  8-word work payload and a level word in the receipt. An older worker build on Oracle must be rebuilt before it shares
  batches.
- **Done means:** one commit changing every item above, the mint size included; the packet, archive, browser preview
  and spectral tests passing on the built tree; `git grep` showing no remaining 10-word assumption.
- **First step:** make the library use `VolunteerSlots` instead of its private constants, then change the width.

### O7. A batch receipt says no level run (A5)

- **Asked:** "how a level change is requested and answered on ports".
- **What exists:** law answers carry the level; batch receipts do not.
- **Why the note says it was not done:** it belongs to the slot form.
- **Is that a reason?** No longer; same commit as O6. The owner wants at most a flag back to the library, nothing for
  calling code.
- **Done means:** the library reads the level run from a receipt and a test checks it.
- **First step:** add the word in `GpuWorkRowTool::Receipt` handling and in `LibraryVolunteerLane::receipt`.

### O8. The house's CPU worker has no levels (A9)

- **Asked:** "honoured by at least the CPU law worker".
- **What exists:** `nodus.law.worker` honours levels. The CPU worker the house lays (`cpu_fabric_dispatch` on the
  `nodus.volunteer.work.cpu` board) does not.
- **Why the note says it was not done:** noted only as something a level "there" would be, the same record on
  `CpuLawLayout`.
- **Is that a reason?** No blocker: it was not done. If you read "the CPU law worker" as `law_worker.cpp` only, say
  so and name the other as still owed for the running house.
- **Done means:** a CPU law row runs a level's entry on the level's feeds, with a test.
- **First step:** add the level record to `CpuLawSettings`/`CpuLawLayout` in `include/cpu_fabric_dispatch_tool.h` and
  state how its `U64[4]` token carries the level.

### O9. No real program lists a level (A2, A10)

- **Asked:** "it should be able to trim the job down under stress".
- **What exists:** the only level anywhere is the test fixture `level_law` / `level_law_plain` over 64 values.
- **Why the note says it was not done:** not mentioned.
- **Is that a reason?** No blocker stated: it was not done. Without a real program with a cheaper entry, `Level` and
  `Budget` can trim nothing.
- **Done means:** at least one of the project's own programs has a level 1, and the time with and without it is
  measured by the main session.
- **First step:** name the program and what level 1 drops, and how that entry is produced (the Turing compile path for
  it was not examined; do not hand-write generated code).

### O10. A level cannot reduce resolution or precision of what is moved (A2, A10)

- **Asked:** "which outputs, sizes, precision or passes a job may drop at each".
- **What exists:** outputs and inputs can be dropped, and since the level is a separate entry it may run fewer passes
  or compute internally at lower precision. Every buffer that is kept has the program's full shape and dtype.
- **Why the note says it was not done:** "levels that change a buffer's size or precision: those need their own
  addresses".
- **Is that a reason?** That states a design step, not a blocker. Judged for a renderer: this is not enough. A
  renderer under stress mainly needs fewer pixels, fewer samples or a narrower pixel format. Fewer samples or passes
  fits an entry. Fewer pixels does not: the output stays full size, so the bytes over a link do not shrink, and about
  45 of the 71-74 ms in your own measured case was the round trip. Today a level trims a job only by dropping a whole
  input or output, or by cheaper code over the same shapes.
- **Done means:** a level can declare a different shape or dtype for a buffer, the library holds it under its own
  address, the reader of that output learns which one is current, and a test shows fewer bytes for the same output
  role; or the owner has said this is not wanted.
- **First step:** write the record (per level, per buffer: dtype, shape, address rule) and put the one design question
  to the owner (section 8, question 3).

### O11. The levels are not arranged by contract (A3, A6)

- **Asked:** "formal contract arranged levels"; "who declares them (the program's record, the job, the edge)"; "Reuse
  the existing contract and policy mechanisms; do not invent a parallel one".
- **What exists:** the worker lists levels in its `worker_offer` record, and the builder lists them again by hand in
  `Library::Law.levels`. Nothing compares the two. A mismatch is found when an order fails (status 3 or 5), after which
  that worker gets the program whole until `configure_laws` is called again. The edge declares nothing.
  `contract_negotiator.h` and `nodus_market_offer.h` were read and not used. The level numbers are set by the
  library's own request operations, not by the graph policy.
- **Why the note says it was not done:** "the least-committal form".
- **Is that a reason?** No. It is the part the owner named. Either use the existing contract mechanism so a worker's
  offer tells the library which levels it has, or say exactly why that mechanism cannot carry it.
- **Done means:** a worker's levels reach the library from its offer with no second hand-written copy, a mismatch is
  refused when arranged and not when an order fails, and a test shows both.
- **First step:** trace what `nodus_headless_offer_worker` and the market offer carry back to the offering side.

### O12. Stress is not taken from the graph meter (A4)

- **Asked:** "how stress is measured (queue depth and time per item are already counted per table and per edge by the
  graph meter ...)".
- **What exists:** the library's own expected wait per law worker. Your note names `PathReading` (`occupancy`,
  `slots`, `refused`, `full_ticks`) and a table's `wall_seconds`/`runs` as available; nothing reads them.
- **Why the note says it was not done:** not stated.
- **Is that a reason?** No blocker: it was not done. Stress at the consumer (a full cable behind the renderer) is
  invisible to the library's own timing.
- **Done means:** either a port through which a meter reading sets `Level` or `Budget`, demonstrated, or a written
  statement that the library's wait is the only stress measure, accepted by the owner.
- **First step:** say which row would turn a `PathReading` into a `Level` request and on which cable.

### O13. `level` and `budget` on the graph policy: no patch description (A6, A17)

- **Asked:** reuse the policy mechanism; prepare the change for the main session to apply.
- **What exists:** a one-line note that it bumps `graph_policy::kVersion` (now 4 in `include/graph_policy.h`).
- **Why the note says it was not done:** `src/headless/nodus_headless_abi.cpp` is the main session's file.
- **Is that a reason?** It is a reason not to edit that file. It is no reason not to write the patch description. The
  owner's confirmation is still open (section 8).
- **Done means:** a description giving the new fields on `graph_policy::Path` and/or `Table`, the new `kVersion`, what
  `run_graph_policy` and `built_policy` do with them for apply, confirm and revert, and how they reach the library.
- **First step:** read `struct Table`, `struct Path` and `run_graph_policy`.

### O14. Under a budget, orders may never return to whole (A10), found by reading

- **Asked:** trim under stress. Your commit message says orders "leave whole again as soon as the worker is expected
  back in time".
- **What exists:** `budget_level_locked` compares the budget with `law_wait_locked(target, program, 0, out)`, built from
  the worker's newest eight whole-order answers. While orders are being cut, no whole order goes to that worker, so
  those eight samples never change. If the whole-order time with nothing ahead is over the budget (one cold first call
  or one network stall can do that), every strippable order stays cut until the budget is raised, work with level word 0
  goes there, or the laws are reconfigured. Test stage 6 restores whole orders only by raising the budget to an hour.
- **Why the note says it was not done:** not noticed; the note says "Nothing is remembered between orders".
- **Is that a reason?** No. The timing windows are memory. This contradicts the stated behavior. Not confirmed by a run.
- **Done means:** a test stage where a worker is slow, then quick, under one unchanged budget, and orders leave whole
  again.
- **First step:** reproduce it in stage 6, then fix with a rule whose number is settable (for example a whole trial
  every so often, or expiring old samples); no hidden constant.

### O15. A worker once measured slow is not measured again (A8)

- **Asked:** the library picks the right worker.
- **What exists:** `law_timings_` for a worker changes only when it answers. A worker whose last samples are slow is
  passed over until the others' queues make it the cheapest, so a recovered worker can be left unused. The batch rule
  has the same shape.
- **Why the note says it was not done:** not mentioned.
- **Is that a reason?** No blocker: it was not done. Found by reading; not confirmed by a run.
- **Done means:** a test where the far worker becomes near and gets work again with no change to `lean`.
- **First step:** same mechanism as O14.

### O16. Nothing was built or run, and no build list was handed over (A12, A16)

- **Asked:** a test; and for the main session, what to build and run.
- **What exists:** the test and the fixture, never compiled beyond syntax.
- **Why the note says it was not done:** you do not build; the main session owns the one build tree. That is correct
  and is not held against you.
- **Is that a reason?** For not running, yes: blocked on the main session. For having no build list with expected
  output, no.
- **Starting list, which you must check and complete:** targets `level_law`, `library_levels_test`,
  `test_tensor_state_library_packets` (it contains `law_orders` and has no `add_test`, so run the executable), the law
  worker row, the tensor library row, the native host that includes `tools/native_console.h`. Expected:
  `library_levels_test <path to level_law>` ends `library_levels_test: 0 failures`, exit 0; the packet test ends
  `0 failures`, exit 0.
- `tensor_state_library_tool.h` changed the class layout (`WorkPacket` is 8 words, new members). Other files include it:
  `cpu_fabric_dispatch_tool.h`, `gpu_fabric_dispatch_tool.h`, `gpu_shader_job_tool.h`, `kernel_library_session.h`,
  `kernel_pipeline_tool.h`, `law_feed_tools.h`, the archive rows and others. Say which row libraries must be rebuilt
  together so no stale one shares a library object.
- **Done means:** the main session runs your list once and gets the stated output; failures are fixed and rerun.
- **First step:** `git grep -l "tensor_state_library_tool.h\|nodus_work_records.h\|law_worker.h"` on your branch and
  turn the result into targets.

### O17. The test does not use real cables (A12)

- **Asked:** a test "written in the style of the existing ones (`row_travel_test.cpp`, `work_cable_test.cpp`)".
- **What exists:** a hand-made rig in one process that joins the ports itself and delays tokens to imitate distance.
  It does not call `nodus_headless_offer_worker`, so the `levels` JSON and the link record path are untested.
- **Why the note says it was not done:** not mentioned.
- **Is that a reason?** No blocker: it was not done.
- **Done means:** a stage in the style of `work_cable_test.cpp` in which a level order crosses a real link to an offered
  law worker and its answer comes back.
- **First step:** extend `tests/work_cable_test.cpp` with a `LawProgram` that lists a level.

### O18. `tensor_state_library.cpp` includes a house header (A13)

- **Asked:** "no house, game or Meowdoku names in this code".
- **What exists:** `#include "house/video_profile.h"` and `nodus::video_profile::mark` calls, there before your work.
- **Why the note says it was not done:** listed under "Follow-ups, not done"; the parked summary says "Left alone".
- **Is that a reason?** No. It breaks the rule in the file you are changing.
- **Done means:** the include and calls replaced by a base Nodus profiling hook, or a written proposal naming where
  `video_profile` should live and every includer, sent to the main session.
- **First step:** `git grep -n "video_profile" nogodsnomasters` to size the move.

### O19. `serialize()` reads changing state without the lock that guards it (A13)

- **Asked:** correct code on your branch.
- **What exists:** `serialize` takes `mutex_` only and walks `laws_`, `level_now_`, `lean_`, `budget_ns_`, and reads
  `law_trial_`, `law_at_once_`, `law_patience_ms_`, all guarded by `cycle_mutex_`.
- **Why the note says it was not done:** "as it did for `laws_` before"; taking `cycle_mutex_` there "would invert the
  lock order".
- **Is that a reason?** No. Before your work nothing changed `laws_` during a run; now request packets change the maps
  while the row runs, so a save at the same time can walk a map being modified. Taking `cycle_mutex_` first and
  `mutex_` second is the same order as the law answer path, so it does not invert it. Verify no caller of `serialize`
  already holds either lock.
- **Done means:** `serialize` locks in the cycle-then-library order, with the order written where the locks are
  declared.
- **First step:** change the first line of `TensorStateLibraryTool::serialize`.

### O20. The numbers are on ports that nothing is cabled to (A11)

- **Asked:** "levels and choices must be numbers on ports and contracts that something else can set".
- **What exists:** `Level`, `Route`, `Budget` requests and the `workers` output port. No builder, board switch or row
  sends the requests or reads the port. Batch routing has no settable number at all. `workers` reports only after a
  measured answer, so a change of level or budget is not seen there until then.
- **Why the note says it was not done:** "a board switch now, the shadow GNN later".
- **Is that a reason?** The GNN is later work by the owner's statement. A way for someone to set and read the numbers on
  the house today was not provided.
- **Done means:** the builder change that cables a setter and a reader, applied and seen to change behavior.
- **First step:** include those cables in the O4 builder description, for the batch numbers of O3 too.

## 5. Claims in your notes that are not proven

- "A whole order is the bytes it always was" and "a record of a whole program is the bytes it always was": from reading
  the encoder. Proof: a test that compares encoded bytes, or a new library against the Oracle worker built at `1fea67f`.
- "A cut order is read by [the older Oracle worker] as wrong inputs (status 3)": from reading. Proof: a run against
  that build. Note also that status 3 for a real input mismatch on a cut order is answered the same way, by resending
  whole.
- "Settings without levels are written as the version they were": stages 1, 3 and 5 of the test assert it; never run.
- All the test stage descriptions in the note describe intent. No stage has ever executed. Stage 4 also depends on real
  timing (a 200 ms delay, 1 ms sleeps); run it more than once.
- "No errors" from `g++ -fsyntax-only`: says nothing about linking. `library_levels_test` declares
  `nodus::link::register_shared_rows` itself and relies on the link to provide it. Proof: the MSVC and ARM builds.
- "GPU, CPU and remote batch targets are scored as before": I read the restructured branch and it looks equivalent.
  Proof: the packet test passing.
- The `law_orders` test "traced against the new rule": not checked until run.
- "Orders leave whole again as soon as the worker is expected back in time": see O14; I believe it is false in the case
  described there.
- "The renderer's jobs have no choice to make today": true of the Phong programs as read in `build_compute.cpp`, not
  shown for the ray, spring and archive programs (O1).
- The answers recorded as the owner's in your note (budget in the library: yes; `level` on the graph policy: "thinks
  yes"): the second has not been confirmed to the main session.

## 6. What the main session has taken over

Do not do these, and do not wait for them before starting O-items that do not need them:

- Merging your branch into `nogodsnomasters`.
- Building with MSVC, and on Oracle's ARM.
- Running `library_levels_test` and the law order test. You get the failures back.
- The `graph_policy` edit, if the owner approves it (you write the description, O13).
- Cabling a law target on the house (you write what it needs, O4).

The build tree, the running house, the gateway, the link broker and Oracle are the main session's (read-first page,
section 4). The house is stopped since the restart, so nothing on it can be observed until the main session starts it.

## 7. Order of work from here

1. Hand the main session the build and test list so the two existing commits can be compiled and run in one pass (O16).
2. Fix the budget recovery defect and add its test stage (O14), then the stale-sample case (O15), which shares the fix.
3. Fix the `serialize` lock order (O19).
4. Identify what the owner saw on the house's job path (O2), and list every program's candidates (O1).
5. Fix the batch scoring: trial limit for unmeasured batch targets, settable numbers, test (O3, O1, part of O20).
6. Widen the batch slot to 12 words across every reader and writer, with the receipt's level flag (O6, O7), and write
   what this means for the saved house's mint and for Oracle.
7. Carry the level through batch workers and the house's CPU fabric row (O5, O8).
8. Give one real program a level 1 (O9).
9. Make the levels come from the worker's offer by contract (O11).
10. Write the builder description for a law target and the control cables (O4, O20).
11. Write the `graph_policy` patch description (O13) and the meter-to-`Level` route (O12).
12. Write the size and precision level record and ask question 3 (O10).
13. Add the real-cable test stage (O17) and deal with the house header (O18).

## 8. Needs the owner

Answered, do not ask again:

- Batch slot from 10 to 12 words: "yes widen to 12". Owed work (O6).
- Budget in the library (the library strips by itself under a per-program time budget): yes, as your note records;
  built in `cb4df9a`.
- The level run is said back at most as a flag to the library, nothing for calling code (your note).

Open. None of these stops the other work.

1. Should `level` and `budget` go on the graph policy? Your recommendation: yes; your note says the owner "thinks yes"
   but the main session has no confirmation. Meanwhile: write the patch description (O13).
2. Which job and which worker did you see chosen badly in the running house? No recommendation. Meanwhile: list the
   candidates per program and fix the fault already known in batch scoring (O1, O3).
3. Under stress, may a render job drop resolution or pixel precision (needing second-size buffers), or only outputs,
   samples and passes? No recommendation recorded. Meanwhile: give a real program a level that drops passes or an
   output (O9).
4. If widening the slot needs a full lay of the house (to change the tensor mint's size), is that lay approved? The main
   session should ask this once your O6 description says whether it is needed. Meanwhile: build and test the change on
   the branch.

The owner also asked for a rundown of questions "so we can better tune this". Add to your next report any tuning
choice you find yourself making (trial count, at-once limit, patience, lean, how often a slow worker is retried), each
as one sentence with your recommendation.

## 9. Rules that apply to this task in particular

- **Never drive the graph as a subroutine.** A library that waits for a worker's answer or steps a graph to measure a
  worker would break this. Orders are requested on a port and answered on a later tick.
- **Use what is here.** The likely breach is already visible: a second level-arranging and level-setting mechanism
  beside the contract negotiator and the graph policy (O11, O13).
- **Linking and work sharing are base Nodus.** No "Phong", house or game names in the library, the slot form or the
  records. The house-specific choices belong in `build_compute.cpp`, which you describe for the main session.
- **Nothing outside the canvas.** A board switch for `Level` is rows and cables, on a powered, timed board if it is a
  control desk; not a host-side flag.
- **Never hand-edit generated content or a saved canvas.** The mint size in the saved house changes by the builder and
  a lay, not by editing the file.
- **Do not send Oracle GPU work.** A test of levels on Oracle uses the CPU law worker only.
- **Do not touch** `src/headless/nodus_headless_kits.inl`, `nodus_headless_copy.inl`, `kit_plant.cpp`, `kit_pack.cpp`,
  the kit parts of `row_worker.cpp`, or `nodus_headless_abi.cpp`.
- **Do not build** and do not make a build directory.
- **Plain words.** "Level", "law target", "batch slot" and "work slot" each need one sentence of definition where you
  report to the owner. A law worker runs a tensor law (compiled from AbstractTensor Python or the like); do not call it
  a tensor row.
- **Report with the read-first words only.** A syntax pass is "not checked".

## 10. What your next report must contain

1. Branch and commit hashes, ahead and behind counts, merged or not, pushed or not.
2. For every commit: what was compiled or run, by whom, on which machine, the command, the failure count; otherwise
   "committed; not checked".
3. The build targets and test commands with expected output (O16), and the row libraries that must be rebuilt together.
4. For O1 to O3: the table of the house's programs and candidate workers, what the owner's bad pick was or what is
   needed to find it, and the batch rule's test result.
5. For O6 and O7: each file and function changed, the meaning of word 0, the mint size, whether a lay is needed, and
   what Oracle needs.
6. For O14 and O15: the test stage that reproduces each, before and after.
7. For every other O-item: done with its evidence, or where it stopped (file, function, message) and what is needed.
8. A sentence that states plainly whether any of it has an effect on the running house.
9. The open questions of section 8 not yet answered, and the tuning questions for the owner.

## 11. The owner's answers, 2026-12-24 evening (these override section 8 where they differ)

The owner answered the gathered questions with "all your picks" (the main session's recommendations), with one
exception about the soil banks. For this task that means:

- Level and time budget go on the graph policy: **yes**. Write the patch description; the main session applies it in `nodus_headless_abi.cpp` and raises `graph_policy::kVersion`.
- Under stress a render job drops **passes and samples first**. Dropping resolution or pixel precision is a second step, because it needs second-size buffers; design it, do not build it first.
- Batch slot: **12 words** (given earlier). It goes in with the next full lay, because it changes the tensor mint's saved size.
- Full lay: **yes, once the merged build is clean**.
- Still unanswered: which job and which worker the owner saw chosen badly. List every program's candidates so the owner can point at it.

Do not ask any of these again. A question that is still listed as unanswered stays open.
