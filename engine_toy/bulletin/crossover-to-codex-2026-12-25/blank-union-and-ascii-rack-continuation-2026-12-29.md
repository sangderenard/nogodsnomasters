# Continuation Report: Unified Blank Template (Video + Text Adventure) & ASCII Inference Rack (2026-12-29)

Written at end-of-session on 2026-12-29 following the schema in `_what-each-document-must-hold.md` and `00-coordinator.md` in this directory. Read `00-coordinator.md` and `F:/nogodsnomasters/docs/MACHINE_SIM_TO_NODUS_FIELD_GUIDE.md` alongside this file before taking action.

---

## 1. The Task

### Owner brief and evolution (chronological, 2026-12-29)
1. **Fiber-cabled ASCII Neural Network Inference Rack (Machine Sim + Fabricator + Native Nodus Rows):**
   - Build a real neural network machine from the Fabricator (`learning_rack`) and install our compiled AbstractTensor CNN/transformer-style ASCII glyph inference chip inside it, upgraded with a front-panel weights channel scrub wheel + LCD number plate and hot-adjustable training toggle.
   - Build a training scheduler machine using the automation port to drive the NN machine (learning rate schedule, weight channel selection, clipping, accumulation, specificity logit loss punishing confident wrong predictions).
   - Build a 1U REST server machine carrying a native C++ HTTP upload row (`nodus.http.upload_page`, no bespoke Python web host) accepting image files into a configured inbox, decoding them as tensors over LC-simplex fiber into NN inference, sending decoded UTF-8 byte strings into a future-proof output switch (installed `effect_header` slot + open `regex_filter` bypass socket), into a text/image rasterizer (two front buttons `TEXT` / `IMAGE` + rotary `TEXT SHADER` selector), and into a 6U rack console (`server_parts.console`).
2. **Level placement & onboarding documentation:**
   - *"put it in a copy of blank ... make sure blank has everything that true blank does though, plus the video system"* (later refined to: *"use mount object ... that is blank and an object"* for non-destructive mounting onto a saved map copy, never overwriting canonical `blank-map` or `true-blank`).
   - *"start in parallel documenting an extensive and professional document on the challenges and methods of finding your footing in this repo ... aimed at new agents or refreshing ones self"* -> `F:/nogodsnomasters/docs/MACHINE_SIM_TO_NODUS_FIELD_GUIDE.md` (including major regressions, agent obstinance, commit-by-commit canonical level map, and `--mount-object`).
3. **New Unified Default Blank Template (Blank $\cup$ True Blank) — Active Priority:**
   - *"okay let's try to make the new default template and it's going to be the union (U) of blank and not blank with the cable system and controls verified as the solution that came from the diagnostic bench level, with auto merge and an automatic desire to dial in to meowdoku graph. once we have the new up to date template we can drop your new rack in"*
   - *"well unfortunately they must be the same system entirely because all instances are required to have text adventure mode regardless of if they have video, whatever they do different needs to be weighed against what all other levels do and we need to know why this contradiction is allowed to exist or of its two machines that both need state"*
   - *"you aren't allowed to run the program or any program until you certify it starts exactly the same way as the other levels"*
   - *"the correct file is play.ps1"* (launch strictly via `F:\nogodsnomasters\studio-game\Play.ps1 -Instance "<Title>"` + canonical receipt in `studio-game/instances/` using `OwnedGraphPlay.ps1`, zero custom Python launchers).
4. **Final handoff instruction (2026-12-29 18:16):**
   - *"i can't run it either i'm on ssh can you finish all your reporting and first experiences and make a continuation report and put it with the one you followed when we started"*

### What "done" looks like
1. The unified Blank $\cup$ True Blank template (full Blank video rack + first-person equipment parity + Diagnostic `Automator/Aim board` controls + True Blank `MapState`/`PATHER`/`Object Library`/`Safe`/`Inventory`/portable tools + seated Text Adventure `Narrator`/`Ordering terminal` + auto-fuse + automatic Meowdoku dynamic graph publishing via `Play.ps1 -Instance "Blank union template"`) is cleanly integrated onto proper SpeakToMe checkouts (`codex/...` branches) and verified running from a persistent session/host visible on `marble-studio/graph`.
2. The 6-machine ASCII Inference Rack is exported against the matched runtime (`nodus_headless.dll` + compiled `http_upload_page` DLL), mounted cleanly via `nodus_house_build.exe --mount-object` into a **copy** of the verified unified template (never overwriting the template), registered as its own `studio-game/instances/<Title>.json` receipt, and verified live via `Play.ps1` (all unified subsystems + `"ASCII Inference Rack"` canvas + HTTP 200 on the upload form + live graph on `marble-studio/graph`).

---

## 2. State

Every part checked today (2026-12-29) unless explicitly marked otherwise:

| Part | Status | How far it got | Repo / Branch / Commit / Artifact |
| :--- | :--- | :--- | :--- |
| **ASCII Inference Rack hardware, NN chip, scheduler, tests** | Done (local, uncommitted) | All 6 machines (`ascii-rest-server`, `nn-training-carrier`, `ascii-training-scheduler`, `ascii-output-switch`, `ascii-rasterizer`, `ascii-console`), `specificity_logit_loss`, rotary weights selector, hot-adjustable training, native `http_upload_page.cpp` row compiled. Unit tests passed earlier in session. | `F:/nogodsnomasters` (`nogodsnomasters` `0fa24bb`, untracked `engine_toy/ascii_inference_rack.py`, `ascii_text_nn.py`, `ascii_text_machine.py`, `nn_training_scheduler.py`, `tests/test_ascii_inference_rack.py`, `tests/test_nn_training_scheduler.py`); `http_upload_page.cpp` in `F:/scratch/blank-union-template/nodus/module_library/source/tools/http_upload_page.cpp` |
| **Fast `--mount-object` proof-of-concept on legacy Blank copy** | Done & verified earlier today | Mounted `"ASCII Inference Rack"` onto a copy of `blank-regions/service-case/blank-map.canvas`; booted live (15 canvases, 98 ticks, `HTTP 200` on upload page). | `F:/nogodsnomasters/studio-game/artifacts/ascii-inference-blank/blank-map.canvas` |
| **Onboarding Field Guide (`MACHINE_SIM_TO_NODUS_FIELD_GUIDE.md`)** | Done & updated (2026-12-29) | Complete guide including commit-by-commit canonical level map (Sec 7), `--mount-object` (Sec 6.1), major regressions (Sec 8), agent obstinance protocol (Sec 9), unified video+text architecture & `OwnedGraphPlay.ps1` metering race (Sec 6.4–6.6). | `F:/nogodsnomasters/docs/MACHINE_SIM_TO_NODUS_FIELD_GUIDE.md` |
| **Unified Blank $\cup$ True Blank + Seated Text Adventure C++ & Python authoring** | Done in isolated scratch worktrees (uncommitted) | Reconciled `codex/diagnostic-reconcile` + `codex/first-person-equipment-parity` + Nodus `484eb9aa`. Fixed `save_blank_map` stage ordering (`build_blank_power` before `build_player_state`), `Object Library` region placement, `lay_control_desk` / `board_controls` (`boards == 0` with native controls), `inventory:belongings` `port_split` for `head && player_journeys`, `path_sides.h` composite hinged cabinet sides, and `text_adventure_lay --true-blank` video+text coexistence via House's `port_split` pattern. Built matched `nodus_house_build.exe`, `nodus_text_adventure_lay.exe`, `nodus_row_build.exe`, `frontend_shell.exe`, `nodus_headless.dll`. | `F:/scratch/blank-union-template/workspace` (`codex/blank-union-template` at `b98a1ef` + 4 modified `.py`), `F:/scratch/blank-union-template/nodus` (`codex/blank-union-template` at `bb650477` + 5 modified C++ files) |
| **Unified Blank Template canvas lay & live audit** | Done & verified live (2026-12-29) | `blank-union-map.canvas` + `blank-union-map.head.canvas` (`nodus_house_build --blank-map`, exit 0) and `blank-union-seated.canvas` (`nodus_text_adventure_lay --true-blank`, exit 0). Live audit: **98 ticks, 16 canvases, 238 tables, 102 wires, 54 row tools, 0 missing tools** (`Blank/map_state`, `PATHER`, `Object directory`, `Inventory` + `split inventory belongings`, `Inventory poses` + `split inventory_poses poses`, `Automator/Aim board`, `UPS/Output switch`, full video rack, `Narrator`, `Ordering terminal`, `Player control`, `Player map state`, `Safe connection`, `nodus.fuse.keeper`). All 4 tested ports (`19100`, `19540`, `19541`, `19542`) open simultaneously. | Built in `F:/scratch/blank-union-template/template-v2/`; staged into `F:/nogodsnomasters/studio-game/artifacts/blank-union-template/` |
| **Canonical `Play.ps1` / `OwnedGraphPlay.ps1` integration & Meowdoku dial-in** | Verified end-to-end; **NOT currently left running** | `pwsh -File F:\nogodsnomasters\studio-game\Play.ps1 -Instance "Blank union template"` exited `0` in 13 s, published `Blank union template` to Meowdoku (`Assert-OwnedPlayGraph` passed; verified `Read-OwnedPlayGraph` returned `LABEL=Blank union template CANVASES=16 WIRES=102`), and attached Marble Studio. However, because `Play.ps1` ran inside a non-daemon agent shell, Windows Job Object cleanup killed `host_pid` (`28928`) and `publisher_pid` (`24228`) when `Play.ps1` exited. Also added a 5-line metered-snapshot retry wait in `OwnedGraphPlay.ps1:112-120`. | `F:/nogodsnomasters/studio-game/instances/Blank union template.json`, `F:/nogodsnomasters/studio-game/tools-2026-12-22/OwnedGraphPlay.ps1` |
| **Mount ASCII Inference Rack into a COPY of the Unified Template** | **Not started** | Waiting until the unified template is approved/kept running; must export `ascii-inference-rack.canvas` against the matched `blank-union-template/runtime/nodus_headless.dll` + isolated `http_upload_page` DLL, mount via `nodus_house_build --mount-object` into a new folder under `studio-game/artifacts/`, create its own `studio-game/instances/*.json`, and launch via `Play.ps1`. | Target: new copy under `F:/nogodsnomasters/studio-game/artifacts/ascii-inference-union/` |
| **Promote scratch C++ / Python union changes to proper SpeakToMe `codex/...` checkouts** | **Not started** | All union C++/Python edits currently live in `F:/scratch/blank-union-template/` (created with `git worktree`, NOT `checkout_open` — see Section 3 warning). Next agent should transfer them cleanly into `checkout_open` checkouts per `00-coordinator.md` Section 3. | Source diffs in `F:/scratch/blank-union-template/{workspace,nodus}` |

---

## 3. Where Things Are

### Main working copies (do NOT break live services running from here)
- `F:/nogodsnomasters` (`C:/dev/Powershell`, branch `nogodsnomasters` at `0fa24bb`):
  - **Untracked files we added (safe to keep/review, do NOT delete):**
    - `F:/nogodsnomasters/docs/MACHINE_SIM_TO_NODUS_FIELD_GUIDE.md`
    - `F:/nogodsnomasters/engine_toy/bulletin/crossover-to-codex-2026-12-25/blank-union-and-ascii-rack-continuation-2026-12-29.md` (this file)
    - `F:/nogodsnomasters/engine_toy/ascii_inference_rack.py`, `ascii_text_nn.py`, `ascii_text_machine.py`, `nn_training_scheduler.py`, `tests/test_ascii_inference_rack.py`, `tests/test_ascii_text_machine.py`, `tests/test_nn_training_scheduler.py`
  - **Modified file in `studio-game/` (not in Git):**
    - `F:/nogodsnomasters/studio-game/tools-2026-12-22/OwnedGraphPlay.ps1` (lines 112–120: 15 s retry loop waiting for the first metered `/api/graph` snapshot with `edge.Count >= 4` so `$localGraph.id` (`.../live page`) matches `$reading.id` in `Assert-OwnedPlayGraph`).
  - **Staged unified template & receipt (in `studio-game/`, not in Git):**
    - `F:/nogodsnomasters/studio-game/artifacts/blank-union-template/` (`blank-union-seated.canvas`, `blank-union-seated.canvas.modules/`, `blank-union-map.head.canvas`, `blank-union-map.head.canvas.modules/`, `blank-union-map.render/`, `blank-union-map.sdl.txt`, `data-ports.json`, `faceplates.json`, `object_details.tsv`, `service-cabinet.machine.json`, `runtime/frontend_shell.exe`, `runtime/nodus_headless.dll`, `runtime/nodus_tensor_core.dll`, `runtime/nodus_runtime.dll`, `runtime/nodus_python_row.dll`, `runtime/nodus_row_build.exe`, and supporting DLLs).
    - `F:/nogodsnomasters/studio-game/instances/Blank union template.json` (canonical dynamic instance receipt matching `Card diagnostics.json`).
  - **Note on other dirty files in `F:/nogodsnomasters` / `turing`:** There are many unrelated modified/untracked files belonging to other lanes (dark studio, volumetric light, grand tensor press, etc.). **Never** run blanket `git checkout`, `git reset`, or `git clean` in the shared repos.
- `F:/nogodsnomasters/nodus` (branch `nogodsnomasters` at `c3587bc0`): **Untouched** by the union build; shared `F:/nogodsnomasters/nodus/module_library` was **NOT** touched by our isolated builds.
- `F:/nogodsnomasters/turing` (branch `main` at `8966239f3`): **Untouched** by the union work.
- Meowdoku owned-graph session credential location (never print its contents): `C:\Users\alber\.codex\go-to-isolated-play.session`.

### Isolated scratch worktrees (read/port diffs into `checkout_open` branches; do not treat as permanent checkouts)
> **Important (`00-coordinator.md` Section 3):** These folders were created in `F:/scratch/blank-union-template/` for isolated building/testing without touching live services. Do not work permanently inside them — inspect their diffs and port the clean changes into proper SpeakToMe `checkout_open` checkouts.

- `F:/scratch/blank-union-template/workspace` (branch `codex/blank-union-template`, commit `b98a1ef` = merge of `codex/diagnostic-reconcile` `5e5bcf7` + `codex/first-person-equipment-parity` `2365f97`):
  - Modified (uncommitted):
    - `engine_toy/blank_map.py` (added `--union-template` flag, `UNION_RACK_UNITS`, `--map-product` support with `--union-template`)
    - `engine_toy/blank_map_render.py` (union True Blank packaging: `_package_map_machine`, real `_inventory_parts` portable items + `map_player_permission`, `faceplates.json` from `data["faceplates"]` filtering non-`source` actions, `object_details.tsv`, `service-cabinet.machine.json` written beside both package and scene)
    - `engine_toy/map_service_cabinet.py` (`UNION_RACK_UNITS = 34`, dual zero-U PDUs `rack-pdu` + `aux_strip_1`, 7-output Automator, `safe_parts.patch(server=MAP_SERVER, safe=SAFE)`, `_object_links` prefix fix)
    - `engine_toy/safe_parts.py` (optional `safe="Safe"` parameter on `patch()`)
- `F:/scratch/blank-union-template/nodus` (branch `codex/blank-union-template`, commit `bb650477` = merge of `codex/diagnostic-reconcile` `9ccc7938` + `codex/first-person-equipment-parity` `264b76ab` + `484eb9aa`):
  - Modified (uncommitted):
    - `tools/house_build/house_build.cpp` (`save_blank_map`: `build_play_boundary` -> `build_blank_graph_board` -> `build_blank_power` -> `build_player_state` -> `build_creature_view` -> `wire_blank_power` -> `build_cables`)
    - `tools/house_build/build_objects.cpp` (`lay_objects` uses `h.place_parent(owner)` when bounded in a region; `lay_inventory` splits `inventory:belongings` when `(page && (head || player_journeys)) || (head && player_journeys)`; `lay_house_map` and `lay_inventory` refresh parent canvas row via `nodus_headless_row_canvas`; `lay_control_desk` removed stale `if (targets.empty()) return;`; `build_creature_view` doesn't skip `lay_panel_screens`/`lay_control_desk` when `map_creature_view` is absent)
    - `tools/text_adventure_lay.cpp` (`fit_players` accepts `map_native_head_peer`/`map_video_matrix`/`map_compute_rack`, matches `Service cabinet` placement, allows hinged cabinets with empty `result.service`, sets `developer_*` items to `item_instance = -1`; `wire_players` uses `port_split` on `Inventory poses/split inventory_poses poses:2` and `<inventory>/split inventory belongings:2` when present, stripping leading `@` from `nodus_headless_place_of`)
    - `module_library/source/tools/house/board_controls.cpp` (line 171: relaxed `boards < 1` to `boards < 0 || (boards == 0 && version < 2)` for native-control-only desks)
    - `module_library/source/tools/house/path_sides.h` (`install_player_sides`: fallback to exact union bounding box of contained wall colliders (`parts >= 2`) for multi-panel hinged cabinets)
  - Untracked:
    - `module_library/source/tools/http_upload_page.cpp` (native C++ HTTP form upload row; compiled DLL cached in `F:/scratch/blank-union-template/nodus/module_library/bin/http_upload_page-*.dll`)
  - Matched Release build tree: `F:/scratch/blank-union-template/nodus/build-release/Release/`
  - Isolated module library: `F:/scratch/blank-union-template/nodus/module_library/`
  - Intermediate lay output: `F:/scratch/blank-union-template/template-v2/`

### Safe vs. NOT safe to merge directly
- **Safe to port & review for merge (via `checkout_open`):** the 5 surgical C++ edits in `F:/scratch/blank-union-template/nodus`, the 4 Python edits in `F:/scratch/blank-union-template/workspace/engine_toy`, `OwnedGraphPlay.ps1`'s metered-snapshot wait, `http_upload_page.cpp`, and the ASCII Inference Rack modules/tests.
- **NOT safe to merge or overwrite blindly:** never overwrite canonical `studio-game/artifacts/blank-map`, `studio-game/artifacts/true-blank`, `F:/scratch/true-blank/perception/gateways.json`, `turing/examples/meowdoku/deploy/instances.json`, or shared `F:/nogodsnomasters/nodus/module_library/bin/`.

---

## 4. How to Work Here

### Environment & binaries
- **OS:** Windows (`pwsh`). Project junction: `C:\dev\Powershell` -> `F:\nogodsnomasters`.
- **Canonical Python for Meowdoku publishing:** `F:\nogodsnomasters\srv\python\python.exe` (automatically chosen by `OwnedGraphPlay.ps1` along with `meowdoku-a`'s stable `code_root` `C:/dev/Powershell/srv/state/products/release-20261229-093439-57c57afc/source/turing` from `instances.json`).
- **Python for Machine Sim / `blank_map.py`:** system `python` (`3.11.7`) with `PYTHONPATH="F:/nogodsnomasters/turing;F:/scratch/blank-union-template/nodus/tools;F:/scratch/blank-union-template/workspace/engine_toy"`.
- **Matched runtime tuple:** Always keep `nodus_house_build.exe`, `nodus_text_adventure_lay.exe`, `nodus_row_build.exe`, `frontend_shell.exe`, and `nodus_headless.dll` from the **same** build tree.

### Exact verified commands
1. **Rebuild isolated Nodus tools (~10–26 s incremental):**
   ```powershell
   cmake --build F:/scratch/blank-union-template/nodus/build-release --config Release --target nodus_house_build nodus_text_adventure_lay frontend_shell
   ```
2. **Lay unified Blank $\cup$ True Blank base canvas (~65 s):**
   ```powershell
   $env:PYTHONPATH = "F:/nogodsnomasters/turing;F:/scratch/blank-union-template/nodus/tools;F:/scratch/blank-union-template/workspace/engine_toy"
   python F:/scratch/blank-union-template/workspace/engine_toy/blank_map.py `
     F:/scratch/blank-union-template/template-v2 --union-template --head-port 19100 `
     --map-product F:/scratch/blank-union-template/template/blank-union-map.render/map-machine/product `
     --ups-chip-products F:/nogodsnomasters/studio-game/artifacts/blank-regions/service-case/blank-map.render/ups-board.txt `
     --assets F:/nogodsnomasters/turing/build/meowdoku/web `
     --ledger F:/nogodsnomasters/studio-game/artifacts/true-blank/purchases.json `
     --builder F:/scratch/blank-union-template/nodus/build-release/Release/nodus_house_build.exe `
     --library F:/scratch/blank-union-template/nodus/module_library `
     --object-catalogue F:/nogodsnomasters/studio-game/actor-house/assembler-development/placeable-machines
   ```
   Good output: `exit 0`, creates `blank-union-map.canvas`, `blank-union-map.head.canvas`, `blank-union-map.sdl.txt`, `faceplates.json`, `object_details.tsv`, `service-cabinet.machine.json`.
3. **Attach seated Text Adventure onto the unified canvas (~5 s):**
   ```powershell
   F:/scratch/blank-union-template/nodus/build-release/Release/nodus_text_adventure_lay.exe --true-blank `
     F:/scratch/blank-union-template/template-v2/blank-union-seated.canvas 19540 `
     F:/scratch/blank-union-template/nodus/module_library/bin/text_adventure_io-e635611c194e1dd0.dll `
     F:/scratch/blank-union-template/nodus/module_library/bin/tcp_byte_stream-0d63dc2d5274c048.dll `
     F:/scratch/blank-union-template/nodus/module_library/bin/canvas_row-62184403f41b4bd1.dll `
     --players F:/scratch/blank-union-template/template-v2/blank-union-map.canvas `
     F:/scratch/blank-union-template/template-v2/blank-union-map.sdl.txt `
     19541 19542 19543 `
     F:/scratch/blank-union-template/nodus/module_library/bin/frame_tensor_packet-ac63a40213ec79ed.dll `
     F:/scratch/blank-union-template/nodus/module_library/bin/port_split-668a07ac8a385bf6.dll
   ```
   Good output: `exit 0`, prints `Player machine: 4 reserved, 4 public, 32 saved pages, 7 items`, `MapRegion Plane, 18716 library instances, 2 named objects, 7 inventory poses, 11 PATHER approaches`, `True Blank terminal on 127.0.0.1:19540`, writes `blank-union-seated.canvas` + `.modules` + `data-ports.json`.
4. **Launch identically to all other dynamic levels (~13 s, run in a persistent terminal/supervisor — NOT a non-daemon Job Object shell):**
   ```powershell
   pwsh -File F:\nogodsnomasters\studio-game\Play.ps1 -Instance "Blank union template"
   ```
   Good output:
   ```text
   Blank union template published to Meowdoku on loopback port <port>.
   Attaching Marble Studio to Blank union template.
   ```
   (Note: over SSH without a desktop session, `studio_shell.exe` cannot open an interactive window, or you can call `Start-OwnedPlayHost` inside a persistent daemon/scheduled task if only headless hosting + Meowdoku graph sharing is desired; see Section 7.)
5. **Non-destructive rack mount onto a copy of the unified template (~2 s):**
   ```powershell
   F:/scratch/blank-union-template/nodus/build-release/Release/nodus_house_build.exe --mount-object `
     F:/nogodsnomasters/studio-game/artifacts/blank-union-template/blank-union-seated.canvas `
     <mount.txt> `
     F:/nogodsnomasters/studio-game/artifacts/ascii-inference-union/blank-union-seated.canvas
   ```

---

## 5. What Was Learned

1. **Video + Text Adventure are ONE shared state machine, not two.** `House` (`text_adventure_lay.cpp:lay_seated_house`) already runs video + `native_head` + seated text adventure simultaneously by using `port_split` on `inventory:belongings` and `inventory_poses:poses`. `text_adventure_lay.cpp:693` only refused video because `--true-blank` assumed unsplit pins and `build_objects.cpp:1132` only created `split inventory belongings` when `map_data_dish` was present.
2. **`h.cable(...)` resolves endpoints immediately.** Unlike deferred `map_cable` SDL lines, `h.cable` calls `nodus_headless_lay_cable` on the spot. `save_blank_map` must therefore match `House`'s `power -> offices -> objects` ordering (`build_play_boundary` + `build_blank_power` before `build_player_state`).
3. **Unmetered initial graph snapshot race (`nodus_graph_dump.h:229-248`).** Before the first `GET /api/graph` activates the edge meter (`live page`), `frontend_shell` emits 2-element edges `[from, to]` and an `id` without `/live page`. Calling `own_nodus_publish` once on that first snapshot fails `own_nodus_graph.py:161` (`expected at least 4, got 2`), and reading `$localGraph` in `OwnedGraphPlay.ps1` before the first metered snapshot causes `$reading.id -ne $localGraph.id` in `Assert-OwnedPlayGraph`. Fixed in `OwnedGraphPlay.ps1:112-120`.
4. **Never launch levels from ad-hoc Python scripts.** Always use `studio-game/Play.ps1 -Instance "<Title>"` + a canonical receipt in `studio-game/instances/` matching `Card diagnostics.json`.
5. **Windows Job Object reaping.** Running `Play.ps1` inside a non-daemon agent tool call kills `Start-Process` children (`frontend_shell.exe`, `own_nodus_publish`, `studio_shell.exe`) the moment `Play.ps1` returns `0`. That is why `host_pid` and `publisher_pid` disappeared immediately after `Play.ps1` succeeded.
6. **Never touch shared `F:/nogodsnomasters/nodus/module_library` or run `nodus_house_build` against it** while live services (`House`, `True Blank`, `nodus-messenger`) are running, and never delete non-redundant work or erase Git history.
7. **Observed measurements (2026-12-29):**
   - Unified template hardware audit: `39` placements, `18,414`–`18,716` nodes, `7` automation cables (`AUTO_FINDINGS: []`), `42` panels, `319` faceplate actions (`0` bad), `11` PATHER approaches, `5` Safe cards, `3` GPU fibers, `2` Object Library optical links.
   - Unified live runtime audit: `98` ticks in ~1.6 s, `16` canvases, `238` tables, `102` wires, `54` row tools (`0` missing), TCP ports `19100`, `19101`, `19102`, `19540`, `19541`, `19542` all listening.
   - `Play.ps1 -Instance "Blank union template"`: `exit 0` in `13 s`; Meowdoku `Read-OwnedPlayGraph` confirmed `LABEL=Blank union template CANVASES=16 WIRES=102` (up to `TICKS=2506` in the earlier run).

---

## 6. Next Steps, in Order

1. **Confirm persistent launch mechanism for SSH / headless host:**
   - Because the owner is on SSH (cannot run interactive `studio_shell.exe` GUI locally) and non-daemon tool shells reap `Start-Process` children, check with the owner whether to:
     - (a) register a headless/daemon start option or scheduled task that runs `Start-OwnedPlayHost` (from `OwnedGraphPlay.ps1`) without exiting under a Job Object, or
     - (b) let the owner run `Play.ps1 -Instance "Blank union template"` from a desktop session when back at the console.
2. **Test a live text-adventure turn + video peer against `Blank union template`:**
   - Verify a real command over port `19540` (`Ordering terminal`) returns the `Plane` room description, `Service cabinet`, and portable tools while the video head (`19100..19102`) and `Automator/Aim board` are live, and verify `nodus.fuse.keeper` runs cleanly without breaking `own_nodus_publish`.
3. **Export and mount the 6-machine ASCII Inference Rack into a COPY of `blank-union-seated.canvas`:**
   - Export `ascii-inference-rack.canvas` + `.modules` using `F:/nogodsnomasters/studio-game/artifacts/blank-union-template/runtime/nodus_headless.dll` and the matched `http_upload_page` DLL (`F:/scratch/blank-union-template/nodus/module_library/bin/http_upload_page-*.dll`).
   - Run `nodus_house_build.exe --mount-object` from `F:/scratch/blank-union-template/nodus/build-release/Release/` against `F:/nogodsnomasters/studio-game/artifacts/blank-union-template/blank-union-seated.canvas` into a **new copy** `F:/nogodsnomasters/studio-game/artifacts/ascii-inference-union/blank-union-seated.canvas` (shifting `head_port` / `text_port` or running with `NODUS_PORT_SHIFT` if both hosts will run simultaneously!).
   - Write `F:/nogodsnomasters/studio-game/instances/ASCII Inference Rack.json` (matching `Card diagnostics.json` / `Blank union template.json`) and verify via `Play.ps1` (`HTTP 200` on upload form + live graph on `marble-studio/graph` + all unified Blank subsystems intact).
4. **Port clean diffs into official SpeakToMe `checkout_open` branches:**
   - Open `codex/blank-union-template` checkouts for `nogodsnomasters` and `nodus` via `checkout_open` (per `00-coordinator.md` Section 3), port only the minimal audited diffs from `F:/scratch/blank-union-template/{workspace,nodus}` + the ASCII Inference Rack files + `http_upload_page.cpp`, run unit tests, and commit cleanly via `checkout_commit` (never `reviews_submit` unless asked).
   - Also check whether `text_head_canvas` (`nodus_text_adventure_lay --text-head`) should be generated beside `blank-union-map.head.canvas` and whether `Play.ps1` should support a `-TextOnly` switch on unified instances that carry both `peer_canvas` and `text_head_canvas`.

---

## 7. Waiting on the Owner

1. **How to keep `Blank union template` (and the ASCII Inference Rack copy) running while you are on SSH:**
   - **Recommendation:** Launch through `OwnedGraphPlay.ps1`'s `Start-OwnedPlayHost` inside a detached Windows scheduled task / supervisor entry (or a dedicated daemon session) so `frontend_shell.exe` + `own_nodus_publish` survive shell exit and stay visible on `marble-studio/graph` while you are on SSH, without trying to pop open an SDL window.
2. **Port allocation if running both `Blank union template` and `ASCII Inference Rack` at the same time:**
   - Currently `Blank union template` uses video head `19100..19102` and text ports `19540..19543`. For the mounted ASCII Inference Rack copy, recommend setting `NODUS_PORT_SHIFT` (e.g. `+20` -> `19120..19122` / `19560..19563`) or stopping `Blank union template` before starting the rack copy.
3. **Approval to promote the scratch diffs (`F:/scratch/blank-union-template/`) into official `checkout_open` branches** (`nodus` + `nogodsnomasters`) and to keep the 5-line metered-snapshot retry in `studio-game/tools-2026-12-22/OwnedGraphPlay.ps1`.

### Already approved by owner (quoted)
- Making the unified default Blank template (`Blank U True Blank` + Diagnostic controls + auto-fuse + Meowdoku dial-in + text adventure mode on the same system): *"okay let's try to make the new default template and it's going to be the union (U) of blank and not blank with the cable system and controls verified as the solution that came from the diagnostic bench level, with auto merge and an automatic desire to dial in to meowdoku graph. once we have the new up to date template we can drop your new rack in"* and *"they must be the same system entirely because all instances are required to have text adventure mode regardless of if they have video"*.
- Mounting the ASCII Inference Rack non-destructively via `--mount-object` into a copy of the unified template (never overwriting canonical Blank or True Blank).
- Launching strictly through `studio-game/Play.ps1` (no custom Python launchers).

---

## 8. Still Running

- **Nothing started by this session is currently running.** Verified live at 2026-12-29 18:10:52: `host_pid 28928` (`HOST_ALIVE=False`) and `publisher_pid 24228` (`PUB_ALIVE=False`) were both terminated when the non-daemon tool shell exited, and Meowdoku's owned-graph instance list is empty.
- Pre-existing machine services (`House`, `True Blank`, `nodus-messenger`, `meowdoku-a`) were not touched during the union work.

---

## 9. First Message (for the Next Agent Taking Over This Lane)

> Read `C:\dev\Powershell\AGENTS.md`, `C:\dev\Powershell\engine_toy\AGENTS.md`, `C:\dev\Powershell\engine_toy\bulletin\crossover-to-codex-2026-12-25\00-coordinator.md`, `C:\dev\Powershell\docs\MACHINE_SIM_TO_NODUS_FIELD_GUIDE.md`, and `C:\dev\Powershell\engine_toy\bulletin\crossover-to-codex-2026-12-25\blank-union-and-ascii-rack-continuation-2026-12-29.md` in full before taking any action or running any command.
>
> You are continuing the **Unified Blank Template (Blank $\cup$ True Blank + Video + Seated Text Adventure) & ASCII Inference Rack** lane. The unified template (`blank-union-seated.canvas` + `blank-union-map.head.canvas` + matched runtime) is already staged in `F:\nogodsnomasters\studio-game\artifacts\blank-union-template\` with its canonical receipt at `F:\nogodsnomasters\studio-game\instances\Blank union template.json`, and `Play.ps1 -Instance "Blank union template"` has already been proven end-to-end (`exit 0`, published to Meowdoku via `OwnedGraphPlay.ps1`), though no host is currently running because the prior agent's non-daemon shell reaped its child processes on exit.
>
> **Strict rules:**
> 1. Never write custom Python launchers or touch shared `nodus/module_library`, `gateways.json`, `instances.json`, canonical `blank-map`, or `true-blank`. Always launch via `Play.ps1` / `OwnedGraphPlay.ps1`.
> 2. Never erase Git history or run blanket `git checkout`/`reset`/`clean` in shared repos.
> 3. Before porting any code changes from `F:\scratch\blank-union-template\{workspace,nodus}` (read-only reference only — do not work inside `F:\scratch\blank-union-template`), open your own SpeakToMe checkouts via `checkout_open` (`codex/blank-union-template`) as required by `00-coordinator.md` Section 3.
>
> First, confirm with the owner how they want `Blank union template` kept running persistently while on SSH, then verify a live text-adventure turn on port `19540`, mount the 6-machine ASCII Inference Rack (`engine_toy/ascii_inference_rack.py` + `http_upload_page.cpp`) into a **copy** of `blank-union-seated.canvas` via `nodus_house_build --mount-object`, register its `studio-game/instances/` receipt, and port the verified diffs cleanly into your `checkout_open` branches.
