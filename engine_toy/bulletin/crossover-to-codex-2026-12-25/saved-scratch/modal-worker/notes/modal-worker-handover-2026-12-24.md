# Modal as a third Nodus instance: hand-over, 2026-12-24

From the session "Modal as a third Nodus instance". Each item says whether it is **committed**, **ran on Modal**, or
**only read**.

## Where things are

- Nodus branch `claude/modal-worker` (SpeakToMe checkout, not pushed, not submitted for review), two commits on top of
  local `nogodsnomasters` `75da3e4`:
  - `14a7b5f` adds `tools/modal/nodus_worker.py` and one line in `include/canvas_abi.h` (`#include <stddef.h>`).
  - `13e53e0` makes the image hold the commit as a Git checkout and shows a test's output as it runs.
- Working folder: `C:/dev/Powershell/srv/state/content/checkouts/17/nodus/claude__modal-worker`.
- Modal client: a scratch venv, `C:\Users\alber\AppData\Local\Temp\claude\s\193172788856\scratchpad\modal-venv`
  (modal 1.7.1, Python 3.11). There is no Modal client installed anywhere else on this PC. The login is
  `~/.modal.toml`, profile `albert-stichka`.
- Nothing is deployed and nothing of this work is running on Modal. Two older deployed apps were already there and were
  not touched: `speaktome-modal-front` and `nodus-subordinate-test` (both idle, 0 containers).

## What the app does (committed)

`modal run tools/modal/nodus_worker.py::<entry>`; each run builds the image if it is new, runs one function, stops.

- Image: `ubuntu:24.04`, then `tools/build_service/provision_linux.sh` as committed, the vcpkg packages of `vcpkg.json`
  built once into a binary cache layer, then the checkout's HEAD cloned from a one-commit Git copy, then Oracle's
  configure and build lines (vcpkg toolchain, `-DNODUS_ENABLE_TORCH=OFF`) for `frontend_shell`, `nodus_row_build`,
  `nodus_row_host`, `kit_test`, `link_udp_test`. A new commit repeats only the clone and the build (about 4 minutes on
  8 CPUs); the first image took about 25 minutes for the 76 vcpkg packages.
- `::tests` runs `link_udp_test` and `kit_test` in the container.
- `::join --broker HOST:PORT --prefix NAME --key-file FILE [--rows-cable NAME] [--seconds N] [--gpu] [--turing-root DIR]`
  starts `frontend_shell --offscreen` in the container and joins it to the other instance.
- `::gpu` reports `nvidia-smi`, `vulkaninfo --summary`, `eglinfo -B`.

The broker's key file is read on this PC only. `join` issues one rendezvous with it here
(`meowdoku.link_broker.rendezvous`, 5 minute life) and sends only that to the container, which opens its link through
its own console (`ACTION link_udp`), then `graph_share`, `hub_cable` and `rows_offer`. Nothing of this PC is stored on
Modal. The price of that: the link is one-shot. If it drops, the worker stops and a new `join` is needed. A worker that
redials by itself (as Oracle's `--keep-link` does) needs the key file in the container, which is the owner's decision.

## What ran on Modal

1. **Build** (ran on Modal): commit `13e53e0`, x86-64, `Linux-4.19.0-gvisor`, glibc 2.39, g++ 13.3.0; 141 build steps,
   all five targets linked.
2. **Tests** (ran on Modal), `modal run .../nodus_worker.py::tests --kit-seconds 1000`:
   `link_udp_test: 0 failures` (exit 0, 26.9 s), `kit_test: 0 failures` (exit 0, 102.2 s).
3. **Transport** (ran on Modal): UDP hole punch through the broker at `stichka.duckdns.org:47710` works from Modal. No
   WSS and no Modal tunnel is needed. Tested against a throwaway home end (a copy of `frontend_shell.exe` in scratch on
   its own prefix `nodus-modal-proof`, not the house): CPU worker linked in 3.1 s, GPU worker in 2.4 s; hub link and
   the rows cable both `linked`; bulk tensors and control messages flowed both ways; worker exit 0.
4. **Observation** (ran on Modal, against the throwaway home end): the home end's graph report listed
   `"peers":[{"name":"Modal", ...}]` with the worker's canvas, 14 tables, its tick count and link counters.
5. **GPU** (ran on Modal, T4): `nvidia-smi` shows Tesla T4, 15360 MiB, driver 620.70.10, CUDA 13.5. Vulkan and GL do
   **not** see it: `vulkaninfo` lists only `llvmpipe` (CPU), `eglinfo` gives Mesa llvmpipe, and Modal prints
   `GPU capability "graphics" isn't supported on Starter or Team plans.` Modal's GPU guide says graphics is an
   Enterprise feature enabled through support. So a Modal GPU worker can do CUDA work today and no Vulkan/GL work.

6. **Joined to the house** (ran on Modal, 12:17 to 12:23): the house was restarted at 12:17:01 with the Modal options
   below. CPU worker: linked in 2.1 s, 150 s, exit 0. T4 worker: linked in 2.1 s, 110 s, exit 0. Both
   `http://127.0.0.1:8767/api/graph` and `https://stichka.duckdns.org:8766/marble-studio/api/graph` listed a peer
   `Modal` (1 canvas, 14 tables, 12 edges, live ticks and link counters) beside `Oracle`. No work was moved onto it.
   After the worker leaves, its last reading stays in `peers`.

Not explained: Oracle's `run` counter in `peers` started again at about 12:17:30 and 12:20:24 (its worker or its
report restarted). The second was about 12 s after the Modal CPU worker left. Not looked into (Oracle is not mine to
touch); the house log shows kit planter CMake errors for Python rows at the same time.

## What the house needs (only read, from the code; no rebuild)

One link holds one peer (`LinkEndpoint` has a single link) and the broker keeps one host and one dialer per prefix, so
Modal cannot share `nodus-work` with Oracle. It needs its own link on its own prefix, and the house has no console, so
this is a start-line change and a restart. In `studio-game/tools-2026-12-22/start-house.ps1`, beside `$oracle`:

```powershell
$modal=@('--keep-link',"modal:udp-host:${broker}:nodus-modal:$key",
         '--keep-link',"modalrows:udp-host:${broker}:nodus-modal.rows:$key",
         '--hub-offer',"modal:modalrows:udp:$broker",
         '--view-graph','modal:2000:Modal')
```

and `+$modal` on the argument list. `--view-graph modal:2000:Modal` is what makes the house take the worker's graph and
label it "Modal"; the worker already shares on every join. The gateway needs nothing (`--public-peer all`). This is
one-way, as Oracle's is: the house sees Modal. For Modal to see the house as well, the house needs `--share-graph modal`
and the worker a `graph_view`; say so if that is wanted and the app gets one more console action.

Then, from the scratch folder:

```
modal-venv/Scripts/modal.exe run <checkout>/tools/modal/nodus_worker.py::join --broker stichka.duckdns.org:47710 --prefix nodus-modal --key-file C:/Users/alber/.nodus/links/work.key --rows-cable modalrows --seconds 120 --turing-root C:/dev/Powershell/turing
```

(add `--gpu` for the T4), and read `http://127.0.0.1:8767/api/graph` for a peer named `Modal`.

## Found on the way

- `75da3e4` does not build with GCC: `include/canvas_abi.h:422: 'size_t' has not been declared`. Fixed in `14a7b5f`.
  Oracle would hit the same on its next build.
- A row build needs the checkout to be a Git repository: it records each row's version there
  (`include/plugin_versions.h`). Without one the row is still built, but it has no version record and a kit cannot be
  planted with it (`kit_test` failed at its first step for this reason until the image held a real checkout).
- There is no x86-64 Linux law library, so the Modal worker offers the rows cable only (rows sent as source), not the
  jobs cable.
- A host started with `HOUSE_RUN_GRAPH` set has slow first steps: a console action sent in its first seconds is refused
  with "action outcome uncertain".
- The copy of `frontend_shell.exe` in `studio-game/build-next/Release` from 10:31 has the older UDP code: it reports
  "no introduction from the broker", pauses and tries again. It links anyway.

## What is missing before it takes work

- **Rows and kits:** the worker already offers rows on the cable `modalrows` (linked in both house joins), and
  `kit_test` passes in the container. Nothing was sent because nothing on the house was directed at that link. Python
  rows are not built on a worker: the house log shows the kit planter going without each `.py` row on Oracle
  ("was not built there: CMake Error: Cannot determine link language"); Modal would answer the same.
- **Laws (the jobs cable):** no law library for x86-64 Linux has been built. The compiler has the target
  (`linux-amd64`, `x86_64-linux-gnu`, `turing/src/compiler/native_code_retention.py`). It needs one Turing compile,
  not run here: `python examples/nodus_laws/build.py light_sum --id 1001 --target linux-amd64`. Then the `.so` and its
  `program.json` go into the image, the app gets two more console actions (`hub_cable` for jobs, `worker_offer`), and
  the house one more link and offer: `--keep-link modalwork:udp-host:<broker>:nodus-modal.work:<key>` and
  `--hub-offer modal:modalwork:udp:<broker>`.
- **Staying up:** the link is one-shot and a `modal run` function lives at most an hour (`timeout=3600`).

## Spend

`modal billing report --for today` at the end: the nine `nodus-worker` runs sum to $0.46, all covered by the
workspace's credits (billed cost $0.00). About $0.25 of it was the one-time vcpkg layer.
