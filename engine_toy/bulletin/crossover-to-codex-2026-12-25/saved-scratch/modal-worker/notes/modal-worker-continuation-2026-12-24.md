# Modal worker: continuation, 2026-12-24 afternoon

Follows `modal-worker-handover-2026-12-24.md`. Item numbers (O1...) are those of
`engine_toy/bulletin/continuations-2026-12-24/modal-worker.md`.

## Blocked: the checkout system

The `speaktome` connector of this session failed to connect after the PC restart ("connection timed out after 30000ms").
It is a user-configured server, so only the owner can reconnect it (this session's MCP servers, Reconnect). Until then
nothing can be edited or committed on `claude/modal-worker`. The branch folder was fast-forwarded to `d50c749` (the
documented step) and holds no uncommitted change.

The app changes are written and syntax-checked (`python -m py_compile`) but **not committed and never run**:
`modal-worker-draft-nodus_worker.py` in this folder (112 lines added, 23 removed against `d50c749`). It holds:

- O1: `--view NAME` on `join`. The worker host is started with `HOUSE_RUN_GRAPH`, asks `graph_view` on `home`, and the
  run reports `sees` (each peer in the worker's own report: name, ticks, canvases, tables) and the links' byte counters.
- O18: `join` exits 1 with the reasons when a link asked for never links, a console action is refused, the worker
  errors, or `--view` saw nothing. A refused action is now read as a refusal, not as a crash of the client.
- O8: `--jobs-cable NAME` asks `hub_cable` (cable `jobs`) and `worker_offer` (id `jobs`) with every
  `*.program.json` in the image's `/srv/nodus-worker/laws`.
- O7: the image takes built laws from the folder named in the environment variable `NODUS_MODAL_LAWS` when it is
  made (`add_local_dir`, last layer, so the Nodus build layer is not repeated).
- O13: `::row --source PATH` runs `nodus_row_build` on one row of the checkout in the container and prints all of it.

`_peers_seen` (the reader of the report) was tried on the saved house graph of 12:18 and returned
`Modal: 1 canvas, 14 tables` and `Oracle: 101 canvases, 964 tables`.

## House start lines (for the main session; `start-house.ps1`)

Mutual observation and the jobs cable for the CPU worker, replacing `$modal`:

```powershell
$modal=@('--keep-link',"modal:udp-host:${broker}:nodus-modal:$key",
         '--keep-link',"modalrows:udp-host:${broker}:nodus-modal.rows:$key",
         '--keep-link',"modalwork:udp-host:${broker}:nodus-modal.work:$key",
         '--hub-offer',"modal:modalrows:udp:$broker",
         '--hub-offer',"modal:modalwork:udp:$broker",
         '--view-graph','modal:2000:Modal',
         '--share-graph','modal')
```

A second worker at the same time (O4) needs a link set of its own, because one link holds one peer and the broker pairs
one host with one dialer for a prefix:

```powershell
$modal2=@('--keep-link',"modal2:udp-host:${broker}:nodus-modal2:$key",
          '--keep-link',"modal2rows:udp-host:${broker}:nodus-modal2.rows:$key",
          '--keep-link',"modal2work:udp-host:${broker}:nodus-modal2.work:$key",
          '--hub-offer',"modal2:modal2rows:udp:$broker",
          '--hub-offer',"modal2:modal2work:udp:$broker",
          '--view-graph','modal2:2000:Modal2',
          '--share-graph','modal2')
```

The second worker then joins with `--prefix nodus-modal2 --rows-cable modal2rows --jobs-cable modal2work`. The set is
named by number, not "gpu": the T4 stays unused, and the second worker is a second CPU container until a CUDA kernel
exists. The app's `max_containers=1` is per function (`worker`, `worker_gpu`); two CPU workers at once also need that
limit raised to 2, which is one more line of the draft to change.

For Oracle to be mutual as well (not edited, `tools/linux/worker_host.sh`): the unit needs
`--setenv=HOUSE_RUN_GRAPH=$folder/graph.html` on its `systemd-run` line and `--view-graph home:2000:<name>` beside
`--share-graph home`; the house needs `--share-graph oracle`.

The variable is named `HOUSE_RUN_GRAPH` in base Nodus (`tools/native_host.h` line 359, with `HOUSE_RUN_ID` and
`HOUSE_RUN_LABEL`). The app has to set a variable with a product's name in it; renaming it is a Nodus change for the
main session to decide.

## Redial without a key on Modal (O3): what the code allows

- A second `link_udp` for an id that exists is refused: `register_rows` in `src/nodus_link_rows.cpp` line 192,
  "link <id> is already registered". So a fresh rendezvous cannot be given to the same link through the console today.
- `LinkEndpoint` has `renew(control, bulk)` for ticket dialers (`nodus_link_endpoint.h` line 72, console `link_renew`)
  and derives fresh rendezvous by itself only when it holds the key (lines 190 to 216). There is no way to hand a
  bare-rendezvous UDP dialer its next rendezvous.
- Proposal A (no key on Modal): the UDP equal of `renew`: one method on `LinkEndpoint` that replaces `udp_target_`'s
  link id, key and expiry and lets the closed link dial again, reached by the console (`link_renew` taking a
  rendezvous). The issuer is the `modal run` process on this PC, which already holds the key and already has to stay
  alive for the container to live; it hands each fresh rendezvous to the running function through a Modal queue.
  This is a change to base link code, small, testable in `link_udp_test`. It is not a new transport. Not written:
  it needs the owner's or main session's yes because it is link code.
- Proposal B (a key on Modal, but not this broker's): a second `link_broker.py` with its own `--state-dir`, key and
  forwarded UDP port, used only for Modal. The container holds that key and uses `link_keep` as Oracle does. That key
  opens nothing on 47710. Costs: a second broker process and a router port forward (owner).
- A is the narrower one and is what I recommend.

## What GPU work the T4 could take today (O11)

None of the project's. Evidence:

- Vulkan and GL in the container list only `llvmpipe` (`vulkaninfo --summary`, `eglinfo -B`); Modal prints
  `GPU capability "graphics" isn't supported on Starter or Team plans.` Every GPU row and shader here is GLSL/Vulkan.
- CUDA in Nodus exists only behind Torch: `src/mem_backend_torch.cpp`, `include/mem_backend.h`
  (`GP_MEM_BACKEND_CUDA`), `tools/frontend_shell.cpp`, `CMakeLists.txt`. The worker build is `-DNODUS_ENABLE_TORCH=OFF`.
  Nothing under `module_library/source` mentions CUDA.
- Turing: seven compiler or backend files mention CUDA or NVPTX (Torch device handling by their names; not read line
  by line); no CUDA or NVPTX emitter file exists beside the GLSL, SPIR-V, C, LLVM and wasm ones.
- `src/kernels/kernel_cpu.cpp` calls itself a "simple serial interpreter stub" for KernelIR: not a kernel to move.
- Only `nvidia-smi` ran on the T4. No CUDA program has computed anything there.

So on this plan Modal's value is processors. `cpu=` is 2 in `worker`; the same container type gave 18 to 20 visible
processors, and Modal bills by the `cpu=` asked for. The T4 is left unused, as the owner decided.

## The two older deployed apps (O15)

`modal app list --json`: `speaktome-modal-front` deployed 2026-11-21, 0 containers; `nodus-subordinate-test` deployed
2026-11-20, 0 containers.

- `speaktome-modal-front` (`turing/examples/meowdoku/deploy/modal/front_app.py`): the web front behind
  `modal.speaktome.dev`, `min_containers=0`, `scaledown_window=120`. It costs: $0.137 this month, on 24 different days
  (about half a cent a day; $0.0064 today). Something calls it most days.
- `nodus-subordinate-test` (`.../subordinate_modal.py`): a test of an earlier Nodus build, one function,
  `timeout=600`. It cost $0.00 this month. Nothing calls it.

Neither was touched. Stopping the front would take down that subdomain.

## Ran on Modal this afternoon

`modal run <branch folder>/tools/modal/nodus_worker.py::tests --kit-seconds 1000` on `d50c749`:
`link_udp_test: 0 failures` (exit 0, 27.6 s), `kit_test: 0 failures` (exit 0, 132.4 s). Log:
`tests-run4-d50c749.log` in scratch.

Spend today, `modal billing report --for today`: `nodus-worker` $0.50 over ten runs, covered by credits. Not stopped:
only the two older apps.

## Corrections to the earlier note

- "After the worker leaves, its last reading stays in `peers`" was wrong beyond 30 s. The throwaway home end's own
  report, written two minutes after its worker left, holds no peer. What I saw was a reading taken within seconds of
  the worker leaving.
- Evidence lines of every run of the morning are in `modal-worker-evidence-2026-12-24.txt` (no link id, no key).
