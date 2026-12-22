# Execution plan for a careful, non-specialist agent — December 22, 2026

> **Newer:** [handoff-2026-12-22-evening.md](handoff-2026-12-22-evening.md) has the current state and the open decisions.

Written 2026-12-22 by Claude after the previous Codex agent ran out of credits at **11:11 local (17:11 UTC)**. It was in the middle of a turn. This document is:

1. an audit of the owner's requests from roughly Dec 21 10:00 to Dec 22 11:11 local, checked against what landed, and
2. a list of small, well-bounded tasks a careful agent can do without compiler or scheduler surgery.

The long technical history is in [continuation-full-2026-12-21.md](continuation-full-2026-12-21.md) (from here on, **"the full report"**). Read sections 1–2 of it before starting. You do not need to understand all of it.

---

## 0. Rules you must follow (short version)

These are not optional. Every one of them was learned from a real mistake.

1. **Never drive the graph from your own code.** Do not call `nodus_headless_step`, run-to-quiescence, or any "advance the graph and wait for the reply" loop. Put a request on a port, return, and read the reply later. See `C:/dev/Powershell/AGENTS.md`.
2. **No Python in the game shell.** The owner rejected the Python device head. Do not add Python to Nodus gameplay, rows, or the shell. `nodus/tools/house_remote.py` is an existing HTTP transport. Leave it as transport only and do not grow game logic in it.
3. **No new mechanisms beside existing ones.** No new scheduler, no mutexes, no "stale" or "invalid cache" markers, no separate ACK protocols, and no snapshot system of your own. If the existing system seems unable to do the task, **stop and ask one precise question**.
4. **Do not touch** the compiler (`turing/src/compiler/**`), the Turing dt system (`turing/src/common/dt_system/**`), or FluxSpring. These are "brain surgery" and are listed in §5 so you know they exist.
5. **Never delete VCR takes** (`studio-game/*/vcr/take-*`), certified products (`studio-game/artifacts/*certified*`, `projectile-laws`, `avatar-reward-*`), or the live canvas. Deletion of anything needs the owner's explicit OK in chat. The automatic command reviewer has refused deletions before. Do not try to work around it.
6. **No builds or full lays without approval.** `studio-game/Play.ps1 -Build -NewHouse -Verify` takes about 30 minutes and uses a lot of RAM and disk. Ask first. Focused single tests are fine if they are cheap.
7. **Do not print, commit or paste access tokens.**
8. **Do not stop Gemma.** The owner allowed the llama-server to be stopped *temporarily* once (Dec 22 09:39). Treat that as used up and ask again if you need it.
9. **Commit in the right repo.** `nodus/` (branch `nogodsnomasters`) and `turing/` (branch `main`) are separate Git repos from the outer repo (`nogodsnomasters`). The previous agent committed straight to those branches. Do the same, one small commit per change. Do not push unless asked.
10. **Treat each stage as a separate receipt.** "Source committed", "test passed", "laid in a house", "running publicly" and "the owner played it" are different claims. Write down exactly which one you reached.

---

## 1. Live state at hand-off (checked 2026-12-22 ~11:30 local)

| Thing | Value |
|---|---|
| Public page | `https://stichka.duckdns.org:8766/marble-studio/` (Apache → `127.0.0.1:8767`). Public play needs no token. HAL and admin endpoints still need one. |
| Native host | `frontend_shell.exe` PID **3976**, started 11:02, headless, canvas `studio-game/actor-house/studio-house-direct-live-native.canvas` (94 MB, saved 11:01), binary `studio-game/build-next/Release/` |
| Gateway | `house_remote.py` PID **45236**, started 11:02. Logs: `studio-game/logs/direct-live-gateway-err.log`, `direct-live-headless-err.log` |
| llama-server | PID 37600 is **running** (it was allowed to be stopped temporarily at 09:39; it is up now) |
| Free disk on C: | **≈3.6 GB — critically low** |
| Free RAM | ≈2.9 GB |
| Last commits | Nodus `4426900` (11:04), Turing `c875c546a` (11:05), outer `046bdd5` (08:33) |
| Side branches | `codex/browser-live` (nodus) and `codex/browser-live-shader` (turing) are **fully cherry-picked into main**. `git cherry` shows nothing extra. Ignore them. |
| Uncommitted compiler work | `C:/Users/alber/.codex/worktrees/native-ray-cross-diagnostic/turing` (detached at `d5e9753d2`) has **~790 uncommitted lines** in 6 compiler files (projectile ray/aggregate-return work). **Do not delete, reset or commit it.** Leave it for a compiler specialist. |
| Not documented anywhere | Everything Nodus/Turing did after 08:33. That is summarized in §2 below. |

---

## 2. What happened 08:33 → 11:11 (not in the full report)

The owner asked (08:29) for **a button on the page that switches to "live" mode**. In live mode the browser renders with its own shader and only control and geometry are relayed, with no server baking for that player. The CPU panorama mode stays as the default.

Commits, in order:
- `04d9454`, `ac88a19`, `f8cbc51` (09:33–09:48): first live browser mode, bound to native actor controls and geometry.
- Turing `8c7ae5d05`: the albedo shader specialized for WebGL adapters with 16 texture units.
- `9cffb3d` (10:18): touch controls for live mode.
- 10:46: the owner reported that live mode never really turned on and showed no progress. `c5f4ec3` and Turing `fb20349ee` (10:51) added frame and transfer progress reporting.
- 10:55: the owner asked why there was a geometry budget and why live mode was anything but a shader plus a control relay. The agent admitted it had wrongly routed live mode through the tensor-library **volunteer render-loan** path. `d051c90`, `abb90d9`, `c2a6834`, `9e4d81b`, `5ebf055`, `ecaa0d4`, `4426900` (11:00–11:04) give live mode its own native player enrollment and camera, relay movement directly, keep volunteer qualification only for the optional recorded preview, and release the actor on page exit.
- Turing `c875c546a` (11:05): render live Studio views from native assets and SGD1.
- The agent then restarted the house (11:02). It reported that a direct test enrolled a native player and moved it 34 cm through the normal control FIFO.
- **11:09, the owner's last message:** *"why is it albedo only, we already have the phong shader, get the full shader working and actually verify that live mode is playable in the browser … the phong shader the game tries to emulate already exists with more features, and is plenty fast enough."*
- The agent started reading `turing/examples/meowdoku/web/studio_phong_gl.js`, `studio_phong_frame.js`, `marble_studio_shadow.js`, `nodus/module_library/source/tools/house/phong_raster.cpp` and the packaged `browser-shaders/studio.frag.glsl`. **Then it ran out of credits. No code was written for the full Phong shader.**

---

## 3. Audit: the owner's requests and their status

Status values:
- **DONE-V**: verified running.
- **DONE-S**: source committed, not confirmed live or played.
- **PARTIAL**: some of it landed, the rest is open.
- **OPEN**: nothing usable landed.
- **ASK**: the owner's instruction is ambiguous; ask before acting.

Evidence is a commit hash (N = nodus, T = turing, O = outer) or a section of the full report.

### Web client (CPU panorama mode)
| Request | Status | Evidence / what is missing |
|---|---|---|
| Swap left/right drag direction | DONE-V | full report §3 |
| Clickable doorway targets for travel | DONE-V | §3, projected doorway buttons |
| Hide direction signs behind a key | DONE-V | the N key or the button |
| Anti-aliasing on panoramas | DONE-V | bilinear and four-sample minification, `house_panorama.js` |
| Mouse wheel controls focal length (web panorama) | DONE-S | N `8b5a691` |
| Respawn button | DONE-S | N `e60f396` (respawn recovery for incompatible arrivals). Check that a *general* respawn exists, not only the incompatible-archive case. |
| Human route names (room + 16-point cardinal + left-to-right door ordinal) | DONE-S | `nodus/tools/portal_catalog.py`. Check that the page shows these names and not port numbers. |
| **Clear-cache button and delete per cached traversal** | **OPEN / ASK** | Not in `house_remote.html`. On Dec 21 the owner said "clear all traversals" and also "keep VCR files". Ask whether delete means *hide from the catalogue* or *remove files*. |
| Gentle camera pull toward the travel direction; faster forward turn | DONE-S | §9 "gentle magnet", N `4d3a1a8` |
| Before a traversal, look animates back to the traversal's start view | OPEN? | Required in §3 item 4. No commit found that clearly does it. Verify in the page. |
| Play/pause on a traversal pauses the *avatar's* time, not a global clock | OPEN? | Pause UI exists (15 hits in `house_remote.html`). Check what it actually controls. |
| Progress indication while baking or rendering | DONE-S | N `c5f4ec3`, T `fb20349ee` |
| Click map on playback issues trigger pulls (Use vs Fire mode) | DONE-S | N `ebb12ee`. Firing does nothing yet because projectiles are not enabled (see Combat). |
| Pick an object → pather bakes a path to face it, or go to its back side | DONE-V | §9 02:48, takes `1797929035104122` and `1797929185117123` |
| Public page with no token or sign-in | DONE-V | N `3354fe5` |
| CPU-only web mode must not need a GPU shader | DONE-V | Canvas2D CPU projection |

### Browser live mode (the active thread)
| Request | Status | Evidence / what is missing |
|---|---|---|
| Button that switches to live mode (browser shader + direct controls + geometry, no server bake) | PARTIAL | §2 above. Running since 11:02. The owner has **not** confirmed it is playable. |
| **Full Phong shader in live mode (not albedo only)** | **OPEN** | The owner's last request. This is the most important open item. See task A1. |
| Live mode shows real progress and visibly turns on | DONE-S | `c5f4ec3`. The owner has not checked it since. |
| No geometry budget and no render loans in live mode | DONE-S | `ecaa0d4`, `abb90d9` |
| Touch controls | DONE-S | `9cffb3d` |
| Browser as an optional tensor-library **volunteer** worker for the server queue | PARTIAL | Chromium fixture accepted frames (§9 07:48). Only ever run on SwiftShader, so real GPU throughput is unproven. |
| Browser refines its own view progressively | OPEN | §9 "Optional browser rendering" |
| Focal length on the scroll wheel in live mode and in the SDL game | OPEN | Not present in live mode. `liveFocal` does not exist. |
| Live player uses the same lens and distortion mode as the panoramas | OPEN | §9 20:59, "next native camera task" |
| Flip between view modes in the shell and on the web | OPEN | §9 20:07 |

### Navigation and pather
| Request | Status | Evidence |
|---|---|---|
| Stuck at the brick wall on the rear path; rear gates open like interior doors | DONE-V | §9 19:09 and 23:14 |
| Stuck after arriving at East Courtyard | DONE-V | N `e60f396`, takes in §9 07:48 |
| "Path is blocked" at doors; pather must know the door's swing arc; retry when blocked | DONE-V | N `46fe7e0`, `d705d4d`, `514bbc5`, take `1797949825988041` |
| Moved furniture and pose-dependent obstacles | DONE-S | `d705d4d` "live sparse geometry backup". Not verified live. |
| Plant stair door has no room to swing → remove the leaf; misrouted riser pipe; floor gaps | DONE-S | O `b5c218b`, `e06f81e`. Check visually in the current house. |
| Glass service-bay front doorway as a real room and portal | DONE-S | O `d9dde2d` (room 40, portal 48). Check that the current canvas includes it. |
| Keyed freight lift, riders move with the car, pather knows elevator waiting | OPEN | §7. Never played end to end. |
| Ladder sunk into wall; lab table blocks the rear | OPEN? | §7. Only verify. |
| Cache of pather routes baked for that weather and time, updated only on push | PARTIAL | `a5a361a` keeps Heavens state. The "only update when pushed" policy is not done. |

### House physical and lighting
| Request | Status | Evidence |
|---|---|---|
| Ceiling light at the back of the lab so labels are readable | DONE-S | O `b332b76`, laid in the lit packages. **Readability never confirmed**; the preview resolution was too low. |
| Sodium lamps on power poles (real spectral and electrical model, not RGB) | DONE-V | §7 |
| Flood lamps and decorative lights | OPEN | §7 |
| Lamps decide from average illumination at their *own position*, on a slow cycle | OPEN | Currently approximated from sky and cloud |
| Light machine holds the catalogue of emissive profiles and feeds all lights by invisible edges, so house power shows in every filament | OPEN | §7. Large design job, not for this plan. |
| Generator room too dim | OPEN | §7 |
| Panoramas use full HDR, stacked light exposures, all Phong layers, and the front-panel auto-eye balancing | OPEN | §3 item 5, §4 |
| Capture lights: practically no filtering, never consolidate emissive groups | OPEN / unverified | §4 |
| Three antennas (radio, TV satellite, data satellite) | DONE-S | §6 |

### Actors, combat, learning
| Request | Status | Evidence |
|---|---|---|
| 5 NN avatars on a rack that move and learn | DONE-V | §9 07:48, input-weight deltas logged |
| NN players run from each other and shoot at range | PARTIAL | candidate actions exist (N `a425c9c`), but shooting does nothing until projectiles work |
| Bake on its own walker; NN on their own walkers; player separate | DONE-V | §9 |
| Projectiles integrated in the live house (flight, holes, tumbling, material damage) | **OPEN (hard)** | Boards laid (N `f080f88`), but the preparation compiler is blocked. **No shot consumption is enabled.** |
| Pistols in hands, NN reward for hits and penalty for being hit, lethality map | PARTIAL | 12 hit groups authored. Depends on projectiles. |
| Reloader in the garage, single-shot pistols, parts bins | DONE-S | O `ac1f7dd`, N `2626225`. Pickup, equip and reload never played. |
| Blood pressure, circulatory lines, leak rates from holes, death on loss of consciousness | PARTIAL | law compiled O `1b27f8e`, board laid N `f3651bc`, roster health N `90a6491`/`4e97ed6`. Wounds depend on projectiles. |
| Avatars painted into the precompiled scene by re-rendering only the avatar | OPEN (hard) | §3 item 5 |

### Game time, HAL, infrastructure
| Request | Status | Evidence |
|---|---|---|
| Turn-based or shared editable dt window through the **Turing dt system**, wired to the PS2-style console and the office clock | OPEN (hard) | §5. Turing has partial ordered exposures. The console is **not laid**. |
| HAL machine with its own llama and Hermes; Meowdoku llama off by default | PARTIAL | text map travel by MCP verified (§9 23:14). **No model inference ever launched.** |
| Head and web on the *same* house, each seeing the other on the map | PARTIAL | the same house was verified (§9 21:12). Mutual avatar visibility needs authored body slots and the overlay. |
| Remove the old logs, renders and builds; keep the unfinished tasks | **OPEN / blocked** | Deletion is refused by the automatic reviewer. **Disk is at 3.6 GB.** See task C1. |
| Library-owned persistent per-GPU scratch, cloning to other GPUs, measured choice between 3060 and 1660 | PARTIAL | N `6872906` picks the WGL target. Multi-GPU tiling is not verified. |
| Progressive refinement at nodes, traversal slices at low priority | DONE-S | N `7f531b2`, `3e22ce9`. GPU variant not verified. |

---

## 4. The execution plan (tasks for you)

Do them in order within each group. Each task has a **Done when** line. If a task's "Done when" cannot be reached with existing code, stop and write down why. Do not invent a substitute.

### Group A — finish the browser live mode (owner's top priority)

**A1. Use the existing full Phong shader in live mode instead of albedo only.**
- Read first:
  - `turing/examples/meowdoku/web/studio_phong_gl.js` (`createStudioPhongGl`)
  - `studio_phong_frame.js`
  - `marble_studio_shadow.js`
  - how `marble_studio.js` loads its shaders
  - the live renderer added in T `c875c546a` (`git -C turing show --stat c875c546a`)
  - `nodus/tools/house_remote.html`, the live section around lines 120–215
- The owner's words: the Phong shader "already exists with more features, and is plenty fast enough." **Reuse it. Do not write a new shader**, and do not edit the generated `browser-shaders/*.glsl` package files (they are compiler output).
- Find where live mode picks the albedo pass (search `createAlbedoPass`, `uStudioAlbedoOn`, `albedo`) and switch it to the full Studio Phong path, with lights from the same SGD1/asset data.
- Keep the 16-texture-unit fallback from T `8c7ae5d05` for small adapters.
- **Done when:** a headless Chromium check (the previous agent used one; find it with `git -C turing log --stat -5 -- examples/meowdoku/web`) shows a lit, non-albedo image in live mode, and you have committed in Turing and/or Nodus.

**A2. Prove live mode is playable on the public page.**
- Open `https://stichka.duckdns.org:8766/marble-studio/` in the browser pane, press **Play live**, move with the keys, and take screenshots before and after a move.
- Read the gateway log tail to confirm control packets arrive.
- **Done when:** you have two screenshots with different views and the log lines that show it. If live mode does not turn on, record the exact console errors (browser console plus `studio-game/logs/direct-live-*-err.log`) and stop.
- The page HTML and JS are served from source on every request, so no restart is needed for page-only changes. Native changes need a lay, which needs approval.

**A3. Scroll wheel controls focal length in live mode.**
- Reuse the same lens controls as the CPU panorama (`house_panorama.js` has 16 `focal` hits; N `8b5a691` is the precedent).
- **Done when:** the wheel changes the live view's field of view in a screenshot and the commit is made.

**A4. Lens and distortion parity between live and panorama.**
- Live mode should offer the same lens choices (non-rectilinear lenses, auto-eye) as the panorama viewer, from `marble_projection.js` and `viewer_eye.js`.
- If that needs native changes, stop at a written note.

### Group B — small web-page finishing items (all in `nodus/tools/house_remote.html` / `house_panorama.js`)

**B1.** Check that the page shows the human route names from `portal_catalog.py` everywhere a route or traversal is listed. **Done when:** a screenshot shows no raw port numbers.

**B2.** Check play/pause on a traversal. It should pause the avatar's playback time. **Done when:** you have written down what it actually does. Fix it only if the fix is page-only.

**B3.** Before a traversal starts, animate the free-look view back to the traversal's first camera direction (from that take's `camera.jsonl`). **Done when:** it is visible in a short recording or two screenshots.

**B4.** Respawn: check that there is a general respawn button, not only the incompatible-archive recovery. If only the recovery exists, report it and do not add a new native route.

**B5.** Clear cache and delete per traversal: **ask the owner first** (see §6, question 1). Then implement it in the page plus the existing gateway catalogue, as hide or delete according to the answer.

### Group C — housekeeping (needs the owner's go-ahead for anything destructive)

**C1. Disk space (urgent: 3.6 GB free).**
- Biggest folders:
  - `studio-game/actor-house` 8.3 GB (22 canvases ≈ 1.7 GB, VCR 655 MB)
  - `logs` 2.8 GB
  - `artifacts` 1.4 GB
  - `sodium-house` 1.3 GB
  - `lit-actor-house` 1.1 GB
  - `build-next` 0.9 GB
  - six `lit-*-house` package folders of 0.5–0.7 GB each
- Build a CSV of candidates with path, size, last-modified time, and whether the **running** host (canvas `studio-house-direct-live-native.canvas`, binary `build-next`) or any `vcr` references it.
- Extend the existing `studio-game/artifacts/obsolete-dec21-cleanup.csv`; do not start a new one.
- Show the owner the list and the total, and **ask** before deleting.
- Old canvases are the obvious candidates. Keep the live one, the one before it, and anything a VCR take's metadata names.

**C2.** Write the 08:33→11:11 summary (§2) into the full report's tail as a dated entry, so the canonical document is current.

**C3.** Write an experience report in `speaktome/AGENTS/experience_reports/` at the end of your session (the owner's standing rule).

### Group D — verification-only walks (no code changes; record what you see)

The owner said restarts are fine, but **do not restart or re-lay without asking** in this hand-off. Do these through the public page or the existing HAL MCP text navigation (`/mcp/hal`, §9 23:14), which needs the token from its file. Never print it.

- **D1.** Walk to the Clinical Lab rear rack. Can the machine labels be read under the new task light? Take a screenshot.
- **D2.** Plant stair: is the door leaf gone, and is the riser out of the aisle?
- **D3.** Is the service-bay front doorway present (room 40, portal 48)?
- **D4.** NN avatars: confirm they are still moving. Compare `/api/map/state` occupant feet over two reads a minute apart.
- **D5.** Freight lift: try a keyed ride down and back. Record exactly where it fails.
- **D6.** Garage reloader: is it visible, and can a pistol be picked up? Record only; firing is disabled on purpose.

For each, write one line: **result, ticket or take id, timestamp**.

---

## 5. NOT for you (do not start these; listed so nothing is forgotten)

- **Projectile preparation compiler** (aggregate-return output mapping) and the uncommitted 790-line worktree at `.codex/worktrees/native-ray-cross-diagnostic/turing`. After this, enable shot consumption, wounds into circulation, and NN hit rewards.
- **FluxSpring full compile** (region54 output201 consumer gate). Full report §8, §9 07:24.
- **Shared editable dt window** in the Turing dt system, the console (`game_platformer.cpp`) lay, and the office clock. Full report §5.
- **Avatar-only inpainting into panoramas**, the geometry-log base record, and pose/light delta branches.
- **Full HDR stacked-exposure panoramas** with front-panel auto-eye balance, and the light-machine emissive catalogue with invisible edges.
- **Multi-GPU persistent library scratch and tiling**, and real-GPU volunteer throughput.
- **HAL model inference** (llama/Hermes through the machine). The automatic reviewer rejected the credential-file launch twice; that needs the owner.
- **Per-peer Link endpoints and account-bound identity** for multiplayer.
- Old pending items from full report §7 (smoke alarm fault wiring, office terminal to tensor library, part marks, CNC feed, CAT plant, audio).

---

## 6. Questions to ask the owner before the related task

1. **Cache deletion (B5):** on Dec 21 you asked for a clear-cache button, a per-traversal delete and "clear all traversals". You also said to keep VCR files. Should delete *hide a traversal from the catalogue* (files kept) or *remove its files*?
2. **Disk cleanup (C1):** may I delete the listed obsolete canvases, packages and logs (total shown in the CSV)?
3. **llama-server (PID 37600)** is running again. Should it stay up, given RAM is about 2.9 GB free?
4. **Restarts and lays:** the owner said earlier that restarts are fine on updates. Is that still true for this agent, or ask each time?

---

# ADDENDUM, later on 2026-12-22: live mode, controls latency and the graph policy setter

Read this before sections 1-6. Where the two disagree, this part is newer.

## A. Changed since the plan above

- **A1 (Phong in live mode) is done.** Live mode uses the Marble Studio page's own Phong fragment with the house lights and a sun shadow. Turing `655c08bdd`, Nodus `6b18e72`. Not covered: sky light, lighting-board mix, in-house screens.
- **Token admission is removed**, by owner order. Do not add it back. HAL and admin endpoints are therefore reachable on the public route.
- **C1 cleanup is done** (owner approved). Geometry log and VCR now roll on their own: 2 GiB and 1 GiB, Nodus `8ec2435`. `studio-house-rolling-native.canvas` (about 90 MB) can also go, with the owner's OK. C: has about 3.9 GB free.
- **Nothing is pushed.**
- **Running, unchanged by the work below:** house PID 16228 on `actor-house/studio-house-rolling2-native.canvas`, gateway PID 19128, logs `studio-game/logs/phong-live-*`. A new gateway answers 202 until the house publishes at its own start, so restart the house first, then the gateway.
- **Helper scripts** are in `studio-game/tools-2026-12-22/` (ignored by Git): `stop-house.ps1 -Target <pid> -Event 1`, `start-house.ps1 -Canvas -Label`, `refresh.ps1 -Old -New -Log`, and `graph.py` / `rank.py`, which rank tables by ms per tick.

## B. What was measured

| Thing | Value |
|---|---|
| House rate | about 48 ticks/s, 21 ms per tick |
| Blueprint projector `main display` | 7.4 ms per tick |
| `walk_board` | 1.5-1.7 ms |
| Power boards, three | 1.7 ms together |
| Object directory | 0.8 ms |
| One look input until it showed in `/api/live/state` | **11.4 s** |

- **Why controls are late:** the page sends 60 controls a second. `tcp_byte_stream` moves one packet per tick each way, and Walk / Collide applies one control per tick for *all* live players. The queues fill and never empty.
- **No `dt_system` row is in the running house.** The host passes a fixed 1/60 s per tick, so game time runs at about 80% speed at 48 ticks/s.
- **Interaction map:** 500 `face_control`s, 411 name no machine. By reading the build code, about 57 of the other 89 are routed. A press sends one fixed step: no drag, amount or direction. Ladders and the freight lift refuse live players. **No door or dial press has been tested.**

## C. Owner decisions from this session

1. Rows must drain their queue and batch (sum the looks), not take one packet per tick.
2. The blueprint projector updates only when its data changes and only makes a texture. Its feed is delta-only by its cable setting.
3. Build a robust, fast way to deploy run modes and edge and port contracts to the running graph. It will later be driven by network weights, so it is numbers in and numbers out.
4. A Free table's dt must be delivered so it can do frame-based work. A per-table clock is wanted as an *optional* contract, as long as waiting costs no compute. Greedy stays the default; do not change what greedy tables receive.
5. "Controls work" means doors, dials and machines, not only walking.
6. Profile again with all relevant machines in Free mode.

## D. Code written this session (Nodus)

**Status:** committed as Nodus `9cb6642` (local); compiled; `hook_settings_test` passes (0 failures) and `test_thread_manager_free` still passes, so step E1 is done. On the test's small graph one change takes 0.5 us and an unchanged whole-graph apply 1.4 us; the house's 929 tables are not measured. Not covered by a test: clock 1 and own-period clocks, tree wires, nested canvases, saving and loading `MODULE_FREE_CLOCK`. The projector row and `build_offices.cpp` changes are **not compiled**. Nothing is in the running house. The batching in E2 and E3 is designed but **not written**.

- **`include/graph_policy.h`** (new): fixed-width records for tables (mode, skip, paused, clock) and paths (keep, on_change, empty, plugged). `-2` leaves a setting alone. `current` answers the whole graph in the same shape `apply` takes.
- **`SetGraphPolicy` = hook op 12** on the root canvas, and `nodus_headless_graph_policy` for a host between ticks. In `src/headless/nodus_headless_abi.cpp`: `PolicyTopology`, `run_graph_policy`, `revert_policy`, `expire_policy_trial`.
  - Checks every record first. Refuses stale numbering, out-of-range values and contradictions, and names the bad record.
  - Changes only what differs. Stops Free workers only on the canvases it reaches. Puts settings back if one fails.
  - `trial_ticks` undoes the change unless a `confirm` arrives in time.
- **Free table clock** (`gp_canvas_set_module_free_clock`, saved as `MODULE_FREE_CLOCK`): 0 greedy; 1 once per frame with the sum of the frames' dt since its last run; 100-10000000 its own period in microseconds with measured dt. Worker loops are in `src/thread_manager.cpp`.
- **Projector:** `house/blueprint_display.cpp` draws once per data change; `tools/house_build/build_offices.cpp` sets `on_change 1` on its status cable (new lays only).
- **Tests:** `graph_policy()` in `tests/hook_settings_test.cpp`. It prints the cost of one change and of an unchanged whole-graph apply. There is **no test for clocks 1 and period yet**; add one to `tests/thread_manager_free_test.cpp` (sum of delivered dt equals the frames' dt, and few runs while idle).

## E. Next steps, in order

The owner has approved building this work and restarting the public house for it.

1. Get `hook_settings_test` and `test_thread_manager_free` passing. Build in the existing tree: `cmake --build studio-game/build-next --config Release --target <name>`.
2. **Batch `module_library/source/tools/tcp_byte_stream.cpp`** `execute_stack`:
   - Send: loop while the outbound queue has room and `consume` gives a packet.
   - Receive: loop while `inbound` holds packets and `can_publish`.
   - `poll()` reads at most 8 steps per visit, and a packet takes two. Bound it by bytes instead (512 KiB is what 8 steps allow today).
3. **Batch the live controls in `house/walk_collide.h`.** Replace the single `keyed_pending_` (lines 366, 959-972, 1172, 1294-1322, 1404) with work kept per actor:
   - Drain the edit queue. Merge controls with the existing `merge_control`, as the local player already does at line 485, including its per-shot aim (`fire_looks`).
   - Apply each actor once per tick, then publish its latest move. A blocked publish must not stop other actors.
   - Keep the `vertical_pending()` rule: return, and carry on in the same tick's next pass.
   - Order: a control before a leave is applied first. A seat that arrives while that actor is still leaving must wait, not be dropped.
   - Extend `keyed_live_actor_controls` in `tests/house_use_test.cpp`: many controls in one tick give one move with the summed look.
4. **Give the running house a policy port.** Its canvas has no hook port. No new row is needed: one `tcp_byte_stream` row with `send_bytes=-1, receive_bytes=-1` carries U8 tensors both ways. Cable `receive` to a root hook port and the hook's result to `send`. Lay it in `lay_data_dish` (`build_offices.cpp`), which listens on loopback only. For the *saved* house, add an option to `nodus_house_load` that makes the same table. Never edit the canvas text by hand, and do not expose this port through the gateway.
5. Stop the house, build `nodus_headless`, `frontend_shell`, `nodus_house_load`, refresh the changed rows (extend the list in `refresh.ps1`: `tcp_byte_stream`, the walk row, the projector row), start the house, then the gateway.
6. Set the projector's status path to `on_change 1` through the policy port. Measure control latency again; about one tick is the aim.
7. **Free-mode profile:** `rank.py` before and after. Apply with `trial_ticks` so a bad set undoes itself. Tables that advance game time (walker, game controller) need clock 1, or they take a full dt on every greedy pass and run too fast.
8. Press one door and one routed dial from live mode and record the result.

## F. Done later on 2026-12-22 (Copilot session) — read this first

**Commits (local, not pushed):** Nodus `107e6be` (batching), `08901ce` (live WebSocket and policy port), `4599792` (port name fix); Turing `fc2375d3d` (Apache rule copy).

- **E2, E3 done.** `tcp_byte_stream` drains both directions each visit; Walk / Collide merges each live actor's controls once per tick. `house_use_test` and both TCP tests pass with new cases.
- **E4 done.** Graph policy port: loopback **18830**, one TCP row on the root canvas cabled to the `graph_policy` hook port (`tools/house_build/policy_port.h`; `nodus_house_load --policy-port` for saved houses). Canvas port names may not contain whitespace.
- **Web transport (owner: as fast as possible).** `/api/live/ws` (`tools/house_live_socket.py`) takes controls and pushes camera and SGD1 geometry. The page uses it and falls back to HTTP. The gateway relay wakes on house data and on publish instead of a 60 Hz timer. Apache 443 has a WebSocket rule for it in `C:\Apache24\conf\meowdoku-proxy.conf`, reloaded with `httpd -k restart` (works without admin; it restarts meowdoku's backends for about two minutes).
- **Measured over the public route:** one input to turned camera **46–50 ms median** (was 11.4 s). 60 Hz held input leaves no backlog (stops ~30 ms after release).
- **E5, E6 done.** Running: canvas `actor-house/studio-house-live-socket-native.canvas`, house PID 54340, gateway PID 35644 (both detached), logs `studio-game/logs/live-socket3-*` and `live-socket-gateway-*`. Rollback canvas: `studio-house-rolling2-native.canvas`. Projector status path set `on_change 1` through the port. About 55 ticks/s (was about 48), projector gone from the profile. The setting lives in the running house only; reapply it after a kill.
- **E7: Free mode is not usable yet.** Trials with 24 leaf tables, clock 1, reverted fully. A Free table waits on every input, so the power, object, console and `map_state` tables stop running (no camera is published). Setting their inputs to `skip` makes rows skip their work instead. Needs per-machine port settings.
- **E8 not done.** Use (E) was sent from the spawn with no visible effect. The player walks freely about 5 m ahead, so no door blocks there. No dial tried; reaching one needs door/dial positions and steering.
- **Helpers** (ignored folder `studio-game/tools-2026-12-22/`): `policy.py`, `latency.py`, `free_trial.py`; `refresh.ps1` now takes `-Rows` and `-PolicyPort`.

### Open problems found (for the owner)

1. **Departed players leave a body where they left,** and new players spawn at the same point. A test run stacked 14 bodies on the spawn. They persist through a graceful save. I cleared today's by killing the house and restarting from the saved canvas; five older ones remain in it.
2. **Live mode starts with a flat, near-black view.** The spawn faces something non-colliding within about 1 m (likely a curtain). One step forward or a look aside shows the lit house.
3. **Six tests in `tests/test_house_remote_transport.py` fail** since token admission was removed (`6b18e72`); they expect 401 or pass a token argument. Same failures before this session.
4. Free disk on C: is **6.9 GB** (14 GB at the start of the session; the pagefile is 34 GB).

**Leave for the owner or a stronger agent:** articulated dials (drag, amount, direction), the 411 unrouted controls, ladders and lift for live players, and putting the dt system into the house.
