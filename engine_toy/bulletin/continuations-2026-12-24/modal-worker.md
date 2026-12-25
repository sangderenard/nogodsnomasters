# modal-worker: continuation report (2026-12-24)

Read `00-read-first.md` in this folder first. This report assumes it and does not repeat it.

## 0. In one paragraph

Your task was to make Modal the third Nodus instance beside the house and Oracle: build Nodus there, join a CPU worker
and a GPU worker to the house, with each side able to look at the other's graph, able to take work. What exists and was
checked: the app `tools/modal/nodus_worker.py`, a Nodus build on Modal, `link_udp_test` and `kit_test` with 0 failures
there, and two short joins (a 2-CPU container, then a T4 container) that showed as a peer named `Modal` on both graph
pages. That is the build and join part. The rest is owed: observation is one-way (the house sees Modal, Modal does not
see the house), no row, kit or law has ever run on the worker for anyone, the T4 was listed by `nvidia-smi` and did
nothing, the two workers cannot be joined at the same time, and a worker whose link drops stays gone. The single most
important thing owed is mutual observation (O1), which the owner asked for in so many words; the largest is that the
worker has never taken work (O5 to O9).

## 1. What you were asked

The owner's words, exactly:

- "while you keep working on evening let's start bringing in modal"
- "be sure we get the mutual observation permissions so i can see model when it's connected" (the owner wrote "model";
  Modal is meant)
- "modal will get gpu and cpu workers oracle cpu only"
- "for an end goal let's get modal, oracle, and my computer running the tensor library and workers, where we'll examine
  our rendering stack and identify steps we can reproduce in cpu kernels to run as gpu support"
- "once we get to using modal we can get to remote GPU systems as building on the system we're building now"
- "we have modal if you can find credentials you could send gpu work to it if we want to test"
- On linking in general: "i do not in any way want the link tailored to the game, linking is strictly to be clean base
  level nodus"

Key sentences of your brief: "a Linux container on Modal that builds Nodus, runs a Nodus worker (`frontend_shell`), and
joins the home house over a Nodus link, so it shows as its own sphere on the graph page and can take work. CPU first,
then a GPU container." The brief also set limits: "Do not move any house work onto it yet", do not build anywhere on
this PC, nothing left running, no secret of this PC stored on Modal without the owner's OK, ask before any GPU run
longer than a few minutes or anything over about a dollar.

The distinct things asked:

- A1. A Modal app file in the Nodus repository under `tools/modal/`, committed.
- A2. An image that builds `frontend_shell`, `nodus_row_build`, `nodus_row_host`, `kit_test`, `link_udp_test` without
  Torch.
- A3. `link_udp_test` and `kit_test` run inside the container.
- A4. Find which transport reaches home from a container, proven with a throwaway end.
- A5. Find out whether the house can hold Oracle and Modal at once; write exactly what the house must change.
- A6. A CPU worker joined to the house, seen in `/api/graph` under `peers`, labelled "Modal".
- A7. The same in a GPU container, with what GPU and Vulkan/GL it sees.
- A8. Mutual observation: the house sees Modal's graph and Modal sees the house's, on the local page and the public one.
- A9. Modal as a joined instance the way Oracle is one (it stays joined and can be relied on).
- A10. Both a CPU worker and a GPU worker.
- A11. Modal running the tensor library and workers and taking work, GPU work included.
- A12. All of it base-level Nodus, nothing tailored to the game or any product.
- A13. Money and secrets: short runs, nothing left running, no key of this PC on Modal, spend reported.
- A14. A final report with the command and its output for each thing that ran, what did not work, what the house must
  change, what was spent, how a worker is started again (one command), what is missing for it to take rows or a kit.

About A8: the later message from the main session said to start the worker "with graph sharing on in both directions,
exactly as Oracle's is". Those two halves disagree in the code. `SHARE_GRAPH=1` in `tools/linux/worker_host.sh` only
adds `--share-graph home` (Oracle lets the house look), and the house line for Oracle has only `--view-graph oracle`.
Oracle's observation is one-way too. The owner's words ask for mutual observation, so "as Oracle's is" does not satisfy
A8.

## 2. Where your work is

- Repository: Nodus, `C:\dev\Powershell\nodus`. Default branch `nogodsnomasters` at `d50c749`
  ("Merge branch 'claude/modal-worker' into nogodsnomasters"). Your work is merged.
- Branch `claude/modal-worker`, head `13e53e0`, two commits on `75da3e4`:
  - `14a7b5f` "Modal: a worker image built from this checkout's commit, its tests, and a join by rendezvous". Adds
    `tools/modal/nodus_worker.py` and one line in `include/canvas_abi.h` (`#include <stddef.h>`, which GCC needs for
    `size_t`).
  - `13e53e0` "Modal: the image holds the commit as a Git checkout; a test's output is shown as it comes". Changes
    `tools/modal/nodus_worker.py` only.
- Not pushed: no remote branch contains `13e53e0`.
- Checkout folder: `C:/dev/Powershell/srv/state/content/checkouts/17/nodus/claude__modal-worker` (not opened for this
  report). Do not use any copy of it under `F:` (read-first, section 2).
- To continue: open `claude/modal-worker` with `checkout_open` and fast-forward inside that folder to the local default:
  `git -c safe.directory=<folder> -C <folder> merge --ff-only nogodsnomasters`. If the checkout system does not answer,
  tell the main session and stop.
- Your note: `C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\`
  `local_afc28e71-cc47-45c3-a941-aa4be2605b41\modal-worker-handover-2026-12-24.md` (one path, not inside the project,
  so not copied to `F:`). It contains paths to key files but no key or token value.
- Scratch folder `C:\Users\alber\AppData\Local\Temp\claude\s\193172788856\scratchpad\` can be lost at a restart or
  cleanup. It holds the only Modal client on this PC (`modal-venv`, modal 1.7.1, Python 3.11; present when this report
  was written) and your run logs, listed by name only for this report and not read: `tests-run2.log`, `tests-run3.log`,
  `join-proof1.log`, `join-gpu-proof1.log`, `join-house-cpu1.log`, `join-house-gpu1.log`, `gpu-report1.log`,
  `graph-house-with-modal.json`, and a `standin` folder.
- Outside every repository: the house side of your work is the `$modal` line in
  `studio-game/tools-2026-12-22/start-house.ps1` (line 9 on `C:`), written by the main session and not committed.
- Modal account: login in `~/.modal.toml` (do not open or print it). The image layers on Modal hold the built vcpkg
  packages and the Nodus source of your commit.

## 3. What exists, and how far each piece was actually checked

States use the words of read-first section 6. The Modal runs rest on your note and the main session's record; nobody
re-ran them for this report.

| Piece | Files | State | How checked, and limits |
|---|---|---|---|
| Modal app: image, `::tests`, `::join`, `::gpu` | `tools/modal/nodus_worker.py` | committed `14a7b5f`, `13e53e0`; merged | Read on the default branch |
| GCC fix | `include/canvas_abi.h` | committed `14a7b5f`; merged | The main session's `a24f4b5` is the same line |
| Build of the five targets, x86-64, g++ 13.3, no Torch | app `_build` | test passed (the tests below ran from it) | Modal, commit `13e53e0`, 141 steps. The merge `d50c749` was never built there (O17) |
| `link_udp_test` | container | test passed | Modal, `modal run ...::tests --kit-seconds 1000`, 0 failures, exit 0, 26.9 s |
| `kit_test` | container | test passed | Same command, 0 failures, exit 0, 102.2 s |
| UDP hole punch from Modal through the broker at `stichka.duckdns.org:47710` | app `_work`, console `link_udp` | committed; ran on Modal against a throwaway home end | CPU linked in 3.1 s, GPU in 2.4 s; hub link and rows cable `linked`. No command or output quoted in the note |
| CPU worker joined to the house | `join` | running on the public site for that run only; not running now | 12:17:42, linked in 2.1 s, 150 s, exit 0; both graph pages listed `Modal` (1 canvas, 14 tables, 12 edges) |
| T4 worker joined to the house | `join --gpu` | running on the public site for that run only; not running now | 12:20:45, linked in 2.1 s, 110 s, exit 0 |
| GPU report | `::gpu`, `_gpu_report` | committed; ran on Modal | `nvidia-smi`: Tesla T4, 15360 MiB, driver 620.70.10, CUDA 13.5. `vulkaninfo` and `eglinfo`: `llvmpipe` (CPU renderer) only |
| Rows offered on cable `modalrows` | app `_work`: `hub_cable`, `rows_offer` | committed; not checked | The cable reported `linked`; nothing was ever sent over it |
| Jobs cable (compiled laws) | none | does not exist | No `hub_cable` for jobs, no `worker_offer`, no x86-64 law library |
| House start options for Modal | `start-house.ps1` `$modal` | in place; not committed | Line read: two `--keep-link`, one `--hub-offer`, `--view-graph modal:2000:Modal`; no `--share-graph modal` |
| Spend | Modal billing | not checked | Note: nine runs, $0.46, covered by credits (`modal billing report --for today`) |

Nothing of this has been "actually played": nobody is recorded as having looked at the Modal sphere in the Play window
or a browser. What is recorded is the `/api/graph` listing. The house, gateway and broker have been down since 13:34,
so nothing of Modal can be seen or joined now.

## 4. What you were asked and have not done

### O1. Mutual observation: Modal cannot see the house (A8)

- **Asked:** "be sure we get the mutual observation permissions so i can see model when it's connected"; relayed to you
  as graph sharing "on in both directions".
- **What exists:** one direction. The worker runs `graph_share` on link `home` and the house runs
  `--view-graph modal:2000:Modal`. There is no `graph_view` step in `_work` and no `--share-graph modal` on the house.
- **Why the note says it was not done:** "This is one-way, as Oracle's is: the house sees Modal. For Modal to see the
  house as well, the house needs `--share-graph modal` and the worker a `graph_view`; say so if that is wanted."
- **Is that a reason?** No. It had already been asked, by the owner, before the note was written. It was put back to the
  main session as an option. The house half is blocked on the main session (one start option); your half has no blocker.
- **What your half needs**, from the code:
  1. A step `{"op":"graph_view","id":"home","name":"House","period_ms":2000}` in `_work`, after `link_udp`
     (`tools/native_console.h`, `graph_view`; period 500 to 600000 ms).
  2. The worker host started with `HOUSE_RUN_GRAPH=<file.html>` in its environment. Without a graph report,
     `take_peer_graph` in `src/headless/nodus_headless_abi.cpp` returns without keeping the peer
     (`!top->graph_report`), so `graph_view` alone would ask and discard every answer. `tools/native_host.h` reads that
     variable at start.
  3. Your note records that a host with `HOUSE_RUN_GRAPH` set has slow first steps and refuses an early console action
     with "action outcome uncertain". `_work` must handle that; today it records `error` and stops the worker.
  4. The app must read that report file in the container and put the peer's name and table count in its result, or
     nothing shows that Modal saw anything. Check the file's layout in `include/nodus_graph_dump.h`.
  5. Remember the house graph is large and crosses the link each period; report the link's byte counters.
- **What the main session needs:** add `'--share-graph','modal'` to `$modal` in `start-house.ps1`. The house is down,
  so this costs no extra restart if it goes in before the next start. Saved with the canvas once applied
  (`include/nodus_headless_abi.h`, above `nodus_headless_share_graph`).
- **Done means:** in one run, `http://127.0.0.1:8767/api/graph` and the public `.../marble-studio/api/graph` list peer
  `Modal`, and your `join` output shows the worker's own report listing peer `House` with a table count matching the
  house's.
- **First step:** send the main session the one option to add, then add the `graph_view` step and the environment
  variable in `tools/modal/nodus_worker.py`.

### O2. The owner has not been shown Modal on the page (A6, A8)

- **Asked:** "so i can see model when it's connected"; "shows as its own sphere on the graph page".
- **What exists:** the API listing on both pages during two runs of 150 s and 110 s.
- **Why the note says it was not done:** it does not mention it.
- **Is that a reason?** Blocked on the main session (start the house and broker). Otherwise no blocker.
- **Done means:** with a worker joined long enough to look (ask the owner what length; 10 minutes on 2 CPUs is cents),
  the owner or a browser screenshot shows a separate sphere labelled `Modal` with edge readings, and 60 s after the
  worker leaves it is gone.
- **First step:** agree a time with the main session, then `join --seconds <n>`.

### O3. The worker does not stay joined (A9)

- **Asked:** bring Modal in "the way Oracle was brought in". Oracle's worker uses `--keep-link`, which dials again
  whenever the link closes, under `systemd-run` with `Restart=on-failure`.
- **What exists:** a one-shot rendezvous issued on this PC by `join`. `_work` breaks out on `closed` or `failed`.
  The function has `timeout=3600` and `min(seconds, 3300)`. The house side already redials by itself.
- **Why the note says it was not done:** "A worker that redials by itself (as Oracle's `--keep-link` does) needs the
  key file in the container, which is the owner's decision."
- **Is that a reason?** Partly. Storing the broker key on Modal is an owner decision. It was not put to the owner as a
  question in one sentence, and the designs that need no stored key were not examined.
- **What the decision exposes, to tell the owner:** every rendezvous key is derived from the broker's one key and the
  prefix (`link_broker.py` `rendezvous_key`), so a container holding `work.key` can open links under any prefix on that
  broker, Oracle's `nodus-work` included. A second broker with its own `--state-dir` and key, on another forwarded
  port, used only for Modal, would limit that; it is existing machinery and the main session's to run.
- **Designs to examine, none tried:**
  - Repeat the issue from this PC: the local `modal run` process already holds the key and the 5-minute limit applies
    only to each rendezvous. It would have to reach the running function with a fresh one, and the console would have
    to accept a second `link_udp` for id `home` (not verified; `link_renew` is for ticket dialers, not UDP).
  - Start `join` again in a loop from this PC. Works today but each start is a new container with an empty canvas, so
    rows and kits laid there are lost. That is not staying joined.
  - A peer grant: `POST /api/link/rendezvous/<prefix>` in `examples/meowdoku/server.py` issues rendezvous to a grant
    holder. The grant is itself a secret that would be stored on Modal, needs a service account in the site's database,
    and uses the site's key and broker (port 47702), not the one the house uses.
- **Done means:** break the link during a run (the main session stops and starts its broker or the house) and the same
  container, with the same canvas, shows `linked` again without a new `join`; or the owner says one-shot is accepted.
- **First step:** ask the question in section 8, then read how `link_udp` treats an id that is already registered
  (`tools/native_console.h`, `apply_link`; `nodus_headless_register_link_udp_dialer`).

### O4. CPU and GPU workers cannot be joined at the same time (A10)

- **Asked:** "modal will get gpu and cpu workers".
- **What exists:** `worker` and `worker_gpu`, each `max_containers=1`, run one after the other. Both dial prefix
  `nodus-modal`, and your own finding is that one link holds one peer and the broker pairs one host with one dialer for
  a prefix.
- **Why the note says it was not done:** it is not listed as missing at all.
- **Is that a reason?** No blocker on your side; the house needs a second set of options (main session).
- **Done means:** two `join` runs overlap and `/api/graph` lists two Modal peers with different labels (for example
  `Modal` and `Modal GPU`), both `linked`.
- **First step:** give the main session the second set of lines: prefix `nodus-modal-gpu` (and `.rows`), link ids of
  their own, a hub offer, `--view-graph <id>:2000:<label>` and `--share-graph <id>`. Your `join` already takes
  `--prefix` and `--rows-cable`.

### O5. No row and no kit has ever been sent to the worker (A11)

- **Asked:** "can take work"; "running the tensor library and workers".
- **What exists:** `rows_offer` on the cable `rows`/`modalrows`, linked in both house joins. `kit_test` passing inside
  the container, which tests kits between instances inside that one container, not work from the house.
- **Why the note says it was not done:** "Nothing was sent because nothing on the house was directed at that link."
- **Is that a reason?** Half. Moving house work was forbidden by the brief and the later message ("no work moved onto
  it"). Sending a test row or a test kit to the worker was not forbidden, and you had a throwaway home end that could
  have done it without the house. The house case is blocked on the main session.
- **Done means:** a row (not Python) is sent as source over the rows cable, builds on the worker, and returns an answer
  equal to the same row's answer at home, with `bulk_tensors_sent` and `bulk_tensors_received` rising on `rows`; then
  one kit is laid there and its answer compared.
- **First step:** see how `tests/row_travel_test.cpp` sends rows to a real worker (the handoff records it giving right
  answers on Oracle) and run that against a joined Modal worker; then give the main session the exact call to direct a
  kit at link `modalrows`.

### O6. The x86-64 Linux law library has not been built, and nobody was asked (A11)

- **Asked:** "take work"; "kernels" on CPUs.
- **What exists:** `turing/examples/nodus_laws/build.py` and `light_sum.py`; the target `linux-amd64` in
  `turing/src/compiler/native_code_retention.py`. No library for it.
- **Why the note says it was not done:** "It needs one Turing compile, not run here."
- **Is that a reason?** Blocked by an approval you did not ask for. The brief forbade building on this PC and a compile
  needs the owner's OK. The correct action was to ask. "Not run here" is not an ask.
- **Done means:** the owner has said yes, the command
  `python examples/nodus_laws/build.py light_sum --id 1001 --target linux-amd64` has run once, and the `.so` and
  `light_sum.program.json` exist, with the time and output reported. Stop it and report if it passes two minutes.
  A refusal from the compiler is a compiler gap to report.
- **First step:** ask the owner (section 8). Name the command and that its output goes under
  `turing/build/nodus_laws/linux-amd64`, the script's default.

### O7. The image does not hold the law library or its program record (A11)

- **Asked:** follows from O6.
- **What exists:** nothing. `_image()` copies the provision script, `vcpkg.json` and the source only.
- **Why the note says it was not done:** waits on the compile.
- **Is that a reason?** Blocked on O6 only.
- **Done means:** the two files are in the image at a named folder and a run prints them with their sizes. They are
  build output: copy them into the image, do not commit them.
- **First step:** add an option to `_image()` or `join` for the law folder. Decide how the folder reaches the image
  build, since the app otherwise takes only committed files.

### O8. The app has no jobs cable: `hub_cable` for jobs and `worker_offer` (A11)

- **Asked:** follows from "take work".
- **What exists:** `_work` issues `link_udp`, `graph_share`, and for rows `hub_cable` and `rows_offer`.
- **Why the note says it was not done:** listed as needing the library first.
- **Is that a reason?** No for the code: both console actions exist (`tools/native_console.h`), and the edit can be
  written now and switched on by an option. Running it is blocked on O6.
- **Done means:** `join ... --jobs-cable modalwork --laws <file>` shows both actions answered and the jobs cable
  `linked` in the readings. `worker_offer` takes `programs` of `{id, library, entry, inputs, outputs[, concurrent]}`;
  `worker_host.sh` passes the same through `--offer-worker`.
- **First step:** add the two steps beside the rows steps in `_work`, with their own link in the reading loop.

### O9. No law order has been sent to Modal and no answer checked (A11)

- **Asked:** "running the tensor library and workers".
- **What exists:** your note gives the house lines: `--keep-link modalwork:udp-host:<broker>:nodus-modal.work:<key>`
  and `--hub-offer modal:modalwork:udp:<broker>`. They are not in `start-house.ps1`.
- **Why the note says it was not done:** waits on the library.
- **Is that a reason?** Blocked on O6, then on the main session (add the two options, direct the orders).
- **Done means:** an order for program 1001 goes over `modalwork`, the answer returns, and it matches the same law run
  on this PC or on Oracle for the same inputs. State the values or the largest difference.
- **First step:** hand the main session the two lines again once O8 is committed.

### O10. The GPU has done no work (A7, A11)

- **Asked:** "you could send gpu work to it if we want to test".
- **What exists:** `nvidia-smi` output. The Nodus build there has no Torch, so `frontend_shell` finds no CUDA device.
- **Why the note says it was not done:** it states "a Modal GPU worker can do CUDA work today and no Vulkan/GL work",
  and does not list a GPU job as missing.
- **Is that a reason?** Partly a real limit: Modal prints `GPU capability "graphics" isn't supported on Starter or Team
  plans.` That rules out GLSL and Vulkan, not CUDA. No CUDA program was run, so "can do CUDA work" is unproven (O11
  says what could run).
- **Done means:** one computation runs on the T4, its result is compared with the CPU result of the same inputs, and
  `nvidia-smi` or the program reports the device used. Or the owner accepts in writing that the T4 is not used.
- **First step:** write O11. Ask before any GPU run longer than a few minutes.

### O11. No written answer to "what GPU work can this worker take today?" (A11)

- **Asked:** "modal will get gpu and cpu workers"; "remote GPU systems as building on the system we're building now".
- **What the code shows:** none of the existing rows. The project's GPU rows and shaders are GLSL and Vulkan, which see
  only `llvmpipe` there. A search for CUDA found: `GP_MEM_BACKEND_CUDA` in `include/mem_backend.h`, reached through
  Torch (`src/mem_backend_torch.cpp`, not built); no CUDA use in `module_library`; and no CUDA or NVPTX backend among
  Turing's `accelerator_backends` and `src/compiler` files (those present are GLSL, SPIR-V, C, LLVM, wasm and others).
- **Why the note says it was not done:** it stops at "CUDA work only".
- **Is that a reason?** No. A written proposal costs nothing and was not made.
- **Done means:** a short statement to the owner that picks one and supports it: (a) the T4 on this plan is unusable
  for the rendering stack and Modal's value is processor count (then say what `cpu=` should be; it is fixed at 2 in
  `worker` and `worker_gpu`); (b) a named existing kernel that can run under CUDA, with the path that would run it; or
  (c) graphics capability through Modal's Enterprise support, with what it costs. Do not write a CUDA lane of your own.
  The project's direction is GPU work moving to CPU kernels, which favours (a).
- **First step:** read `src/kernels/kernel_cpu.cpp` and
  `module_library/source/tools/house/phong_raster.cpp`, the starting points `docs/SUPER_CANVAS_AUDIT_2026-12-23.md`
  names, and state what of them runs on a CPU worker and what, if anything, on CUDA.

### O12. The tensor library has not been run on Modal (A11)

- **Asked:** "get modal, oracle, and my computer running the tensor library and workers".
- **What exists:** `frontend_shell` and the row builder. Nothing shows the tensor state library (the rows that keep
  tensor laws and send law orders to workers) built or used there.
- **Why the note says it was not done:** it does not mention the tensor library.
- **Is that a reason?** No blocker stated; not done. Using it from home is the main session's step.
- **Done means:** the tensor library rows the house sends or uses build on the worker (give the list and each result),
  and one operation through it returns a checked answer.
- **First step:** ask the main session which rows make up the library as the house uses it, then build each on the
  worker with `nodus_row_build`. The separate `tensor-levels` branch is not yours.

### O13. The exact Python row failure on Modal is not recorded (A14)

- **Asked:** "what did not work and why".
- **What exists:** your note quotes Oracle's message, "was not built there: CMake Error: Cannot determine link
  language", and says "Modal would answer the same".
- **Why the note says it was not done:** Python rows are not built on a worker.
- **Is that a reason?** Fixing it is not yours (the `chip-rows-turing` worker has it). Reproducing it on Modal is, and
  has no blocker.
- **Done means:** the full error text from `nodus_row_build` on one `.py` row inside a Modal container, with the row's
  name and the commit, passed to the main session for the chip-rows worker to confirm it is the same failure.
- **First step:** add that build to a `tests`-style entry point (check the arguments in `tools/nodus_row_build.cpp`).

### O14. Oracle's counter restarted twice while you were joining (A5)

- **Asked:** a third instance must join beside Oracle without disturbing it.
- **What exists:** your observation: Oracle's `run` counter in `peers` started again at about 12:17:30 and 12:20:24,
  the second about 12 s after the Modal CPU worker left (it left at about 12:20:12).
- **Why the note says it was not done:** "Not looked into (Oracle is not mine to touch)."
- **Is that a reason?** Blocked on the main session for anything on Oracle. Not a reason to drop it: you can read the
  graph API and the logs, and you did not ask the main session to run the check with you.
- **Possible causes, none tested:** the first time is 29 s after the house restart and may be Oracle rejoining; the
  worker unit restarted (`Restart=on-failure`); or the house's report began Oracle's counting again because Oracle's
  graph changed (`offer_peer` in `include/nodus_graph_report.h`).
- **Done means:** the main session reads the Oracle unit's journal for both times; then one Modal join and leave is
  repeated while Oracle's peer reading and link counters are sampled before, during and 60 s after, with no restart of
  the counter, or the cause is named with the line of code.
- **First step:** send the main session the two times and ask for the journal and the house log lines around them.

### O15. The two older deployed apps are not accounted for (A13)

- **Asked:** nothing left deployed or running without the owner's OK; spend reported.
- **What exists:** the note: `speaktome-modal-front` and `nodus-subordinate-test`, "both idle, 0 containers", not
  touched. From the Turing source: `examples/meowdoku/deploy/modal/front_app.py` is a deployed web front behind
  `modal.speaktome.dev`, relayed by Oracle (`min_containers=0`; an authorised request starts a billed container);
  `subordinate_modal.py` is a "temporary" test of an earlier Nodus build on Modal.
- **Why the note says it was not done:** they were already there and are not yours.
- **Is that a reason?** Leaving them running is right. Not saying what they are and what they can cost is not. They may
  cost money and they hold names.
- **Done means:** the output of `modal app list` (read-only) with each app's state, one line on what each is, and the
  billing report's line for each. Stopping or deleting either needs the owner; recommend nothing is stopped for the
  front without the owner, since the subdomain depends on it.
- **First step:** `modal app list` from the scratch client.

### O16. The app depends on a Meowdoku package and a Turing path (A12)

- **Asked:** "linking is strictly to be clean base level nodus".
- **What exists** in `tools/modal/nodus_worker.py`: no house, game, studio or public-host name. It does have:
  line 23 (docstring: `examples/meowdoku/link_broker.py`); line 310, default Turing root
  `pathlib.Path(__file__).resolve().parents[3] / "turing"`, which assumes Turing sits beside the Nodus folder (true for
  `C:\dev\Powershell\nodus`, false for your checkout folder, hence `--turing-root`); line 312,
  `from meowdoku import link_broker`. `ROOT = "/srv/nodus-worker"` (line 41) copies Oracle's layout. Link ids `home`
  and `rows` are generic.
- **Why the note says it was not done:** it does not mention it.
- **Is that a reason?** The broker lives under Meowdoku in Turing and you were told to use what exists, so importing it
  is defensible. A base Nodus file that only works next to a product's Python package still has to be reported.
- **Done means:** the main session and owner have been told in one sentence; if they want it removed, the issuer comes
  from a base-level place. `include/nodus_link_udp.h` already has `rendezvous_key`; do not write a second issuer in
  Python without being asked.
- **First step:** report it with the three line numbers.

### O17. The merged commit has not been built or tested on Modal (A2, A3)

- **Asked:** build and test the worker.
- **What exists:** everything ran on `13e53e0` (on `75da3e4`). The house ran `d50c749`, which also has `1fea67f` (twin
  duty) and the lamp-shadow renderer. The two ends joined while on different commits.
- **Why the note says it was not done:** written before or without regard to the merge.
- **Is that a reason?** No blocker; the image rebuild repeats only the clone and build (about 4 minutes on 8 CPUs).
- **Done means:** `::tests` from the main checkout's `d50c749` (or later) with 0 failures; consider adding
  `graph_peer_test` to `TARGETS`, since observation is what you were asked to prove.
- **First step:** `modal run C:/dev/Powershell/nodus/tools/modal/nodus_worker.py::tests --kit-seconds 1000`. It costs
  cents.

### O18. `join` reports success when nothing linked, and does not check the console's answers (A14)

- **Asked:** a statement of each thing that actually ran, with its output.
- **What exists:** `join` (lines 303-319) prints the result and returns normally even when `linked` is false or
  `error` is set. `_work` stores each console answer without testing whether it was a refusal. `tests` does exit 1 on
  failure; `join` has no equal.
- **Why the note says it was not done:** not mentioned. Found by reading for this report.
- **Is that a reason?** No blocker.
- **Done means:** `join` exits non-zero when the hub or a requested cable never reaches `linked`, or a step is refused;
  show one failing run (a wrong prefix) exiting 1.
- **First step:** add the check after `_show(result)`.

### O19. The evidence and the restart command do not survive (A14)

- **Asked:** "with the command and its output"; "how a Modal worker is started again later (one command)".
- **What exists:** the command for `::tests`; a `join` command with a `<checkout>` placeholder and relative
  `modal-venv/Scripts/modal.exe`; outputs only in scratch logs.
- **Why the note says it was not done:** not mentioned.
- **Is that a reason?** No.
- **Done means:** your next report quotes the output lines for tests, join and GPU report (with no `link_id` or key),
  and gives one command that works from a fresh session, and says how the Modal client is obtained. Where the client
  should live is a question for the main session; do not install it system-wide or by hand against the project's rule
  in `speaktome/AGENTS_DO_NOT_PIP_MANUALLY.md`.
- **First step:** copy the needed lines out of the logs now, while they exist. The command from the main checkout,
  after the client is found again, is `modal run C:/dev/Powershell/nodus/tools/modal/nodus_worker.py::join --broker
  stichka.duckdns.org:47710 --prefix nodus-modal --key-file C:/Users/alber/.nodus/links/work.key --rows-cable
  modalrows --seconds 120` (add `--gpu` for the T4). Note that it builds the HEAD of the repository holding the file.

## 5. Claims in your notes that are not proven

- "A Modal GPU worker can do CUDA work today": only `nvidia-smi` ran. Proof: a CUDA program that computes and prints a
  checked result.
- "Modal would answer the same" about Python rows: inferred from Oracle. Proof: O13.
- "The worker already offers rows on the cable `modalrows`": the cable linked; no row crossed it. Proof: O5.
- "Bulk tensors and control messages flowed both ways" (throwaway home end): no counters quoted. Proof: the readings.
- "After the worker leaves, its last reading stays in `peers`": the code says the opposite. A peer silent for 30 s is
  erased (`include/nodus_graph_report.h`, lines 78, 104, `quiet` at line 124), and `graph_view_peer.cpp` hands on only
  answers that arrive. One of the two is wrong, and it decides whether the owner sees `Modal` only when it is
  connected. Proof: read `/api/graph` at 10 s, 60 s and 5 minutes after a worker leaves.
- "Oracle would hit the same on its next build" (GCC): moot, the fix is merged; Oracle has not been rebuilt, so neither
  form is checked.
- "Nothing of this PC is stored on Modal": true of keys and login by the design of the code; the image layers do hold
  the unpushed Nodus source of your commit. Say which you mean.
- "Both idle, 0 containers" and the $0.46 spend: not repeatable by a reader without the client. Proof: paste the
  command output.
- "The 10:31 `frontend_shell.exe` in `build-next/Release` has the older UDP code ... It links anyway": one observation
  on a copy; not yours to fix, and that build has been replaced since. Nothing to do unless the message returns.
- The house changes section is headed "only read, from the code; no rebuild": since then the options were applied and a
  peer appeared, so the view half is proven; the jobs lines are still only read.

## 6. What the main session has taken over

Do not do these, and do not wait silently on them:

- Starting the house, gateway and link broker again (all down since 13:34).
- The house's extra link and hub offer for jobs (you give the exact lines, O9; also O1 and O4).
- Directing rows or a kit at the `modalrows` link.
- Asking the owner for the one Turing compile (you still state the command and why, O6).
- Looking at Oracle's run counter with you (O14).

Already done by the main session: merged your branch at `d50c749`, added the `$modal` line, restarted the house with it.

## 7. Order of work from here

1. Save the output lines from your scratch logs and check the Modal client still exists (O19).
2. Send the main session, in one message: `--share-graph modal` (O1), the second set of lines for the GPU worker (O4),
   the two Oracle times (O14), the Meowdoku dependency (O16). Ask the owner the questions of section 8.
3. Write the `graph_view` step, `HOUSE_RUN_GRAPH`, and the printout of the worker's peers (O1).
4. Make `join` fail when it fails (O18).
5. Build and test the merged commit on Modal (O17), and in the same session capture the Python row error (O13).
6. `modal app list` and the two older apps (O15).
7. Write the GPU statement (O11); this needs no run and no one else.
8. Prove a row and a kit on the worker, with a throwaway home end if the house is still down (O5).
9. Write the jobs cable steps (O8); when the owner says yes, compile once (O6), put the library in the image (O7).
10. With the house up: mutual observation seen on both ends (O1), the owner shown the sphere (O2), an order and its
    answer checked (O9), rows from the house (O5), two workers at once (O4), Oracle undisturbed (O14).
11. Staying joined, by whichever way the owner allows (O3).
12. The tensor library on Modal (O12), then one GPU computation if O11 leaves one to run (O10).

## 8. Needs the owner

1. **May the link broker's key file be stored in the Modal container so the worker can redial by itself?** You gave no
   recommendation. Tell the owner that the key opens links under every prefix on that broker, so a separate broker and
   key for Modal is the narrower choice. Meanwhile: stay with rendezvous from this PC; everything except O3 proceeds.
2. **Should Modal also see the house's graph?** Already answered: yes, mutual ("be sure we get the mutual observation
   permissions"). Do not ask again. Do O1.
3. **May one Turing compile be run for `light_sum` on `linux-amd64`?** The main session asks. Recommendation: yes, it
   is one small law, and without it Modal can take rows only. Meanwhile: O5 and O8.
4. **After the statement of O11: is the T4 to be left unused on this plan, or is Modal's Enterprise graphics feature
   wanted?** Meanwhile: CPU work.
5. **May either older Modal app be stopped?** Ask only if O15 shows one costing money. Meanwhile: leave both.

Standing money rule, ask before: any GPU run longer than a few minutes, anything over about a dollar, leaving anything
running or deployed, storing any key of this PC on Modal.

## 9. Rules that apply to this task in particular

- **Money.** A `join` with a large `--seconds`, a GPU join left to reach 3300 s, a `modal deploy`, or a redial loop on
  this PC that keeps starting containers would each break the money rule.
- **Keys.** Putting `work.key` in the image, a Modal secret or a volume without the owner's yes; or pasting a log that
  holds a `link_id` and key into a report. `_work` removes them from `steps`; check anything else you quote.
- **No builds on this PC.** The law compile (O6) and any Nodus build here need the OK; `build-next` is the main
  session's.
- **Not yours.** Do not start, stop or restart the house, gateway or broker, do not edit `start-house.ps1`, do not
  touch Oracle. Testing a dropped link (O3) means asking the main session.
- **Linking is base Nodus.** No house, game or Meowdoku name in the app's link ids, cables or defaults.
- **Use what is here.** Do not invent a third transport, a second rendezvous issuer, a CUDA lane, or your own graph
  report to get mutual observation; `graph_share`, `graph_view` and the report exist.
- **Never drive the graph as a subroutine.** Checking an answer (O5, O9) means publishing and reading on later ticks,
  not calling a step or run-to-quiescence function until it appears.
- **Turing.** One compile, the public entry only (`build.py` uses `lower_ast_source_to_ssa`), stop past two minutes.
- **Checkout system only**, and no commit on `nogodsnomasters`; the main session merges. No push.

## 10. What your next report must contain

Each with the word from read-first section 6 and the evidence:

1. Mutual observation: the house's `peers` entry for `Modal` and the worker's own entry for the house, from one run,
   with both table counts (O1).
2. Whether the owner or a screenshot saw the sphere, and what `/api/graph` showed after the worker left (O2, section 5).
3. Redial: the owner's answer, what was built, and the break-and-rejoin output, or the accepted limit (O3).
4. CPU and GPU workers joined at once: the two peer names and states, or the exact blocker (O4).
5. A row sent over `modalrows` and a kit: names, tensor counters, answers compared (O5).
6. The law compile: the owner's answer, the command, time, output and file sizes (O6, O7).
7. The jobs cable actions, the law order and the answer's largest difference from home (O8, O9).
8. The GPU statement and, if there was one, the GPU computation and its comparison (O10, O11).
9. The tensor library rows built on Modal, with each result (O12).
10. The Python row error text, with row name and commit (O13).
11. Oracle's counter: journal lines, the repeat run's samples, the cause or "not found" with what was read (O14).
12. `modal app list` output and what each app is (O15).
13. The Meowdoku and Turing path dependency: what was decided (O16).
14. `::tests` on the merged commit: command and failure counts (O17).
15. `join` exit status on success and on a forced failure (O18).
16. The one command that starts a worker from a fresh session, where the client is, and the output lines quoted (O19).
17. Spend for your runs from the billing report, and that nothing is deployed or running, with the command that showed
    it.

## 11. The owner's answers, 2026-12-24 evening (these override section 8 where they differ)

The owner answered the gathered questions with "all your picks" (the main session's recommendations), with one
exception about the soil banks. For this task that means:

- The broker's key on Modal: **no**. Redial by a fresh short-lived rendezvous issued from the house, or propose a separate broker and key for Modal.
- One Turing compile for the x86-64 Linux law library (`light_sum`, `linux-amd64`): **yes**. The main session runs it.
- The T4 on this plan (CUDA only): **leave it unused** until a CUDA kernel exists. Modal's value for now is CPU count. The paid graphics feature is not wanted.
- The two older deployed apps: **may be stopped if they cost money, after you report what they are**.
- Modal seeing the house's graph: **yes** (given earlier: mutual observation).

Do not ask any of these again. A question that is still listed as unanswered stays open.
