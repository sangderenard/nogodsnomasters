# Finding Your Footing in `nogodsnomasters`: From Machine Sim to Live Nodus Tools, Tables, and Canvases

> **Audience:** New agents onboarding into the `nogodsnomasters` superrepo, or experienced agents refreshing their mental model after context compaction.
> **Scope:** Practical architecture, hard-won failure modes, and exact end-to-end recipes for designing physical machines in Machine Sim (`engine_toy`), compiling native tensor laws and C++ `ITool` rows (`turing` + `nodus`), fabricating hardware through the House Fabricator, assembling mountable canvases, and composing playable levels derived from Blank / True Blank.

---

## 1. Why New Agents Lose Their Footing Here (The Trap Map)

Most capable engineering agents arrive in `nogodsnomasters` with strong habits from conventional software repositories—and immediately trip over five traps unique to this superrepo:

1. **The Bespoke-Python Reflex.**
   When asked to build an HTTP upload server, a neural network trainer, a router, or a scheduler, the default instinct is to write a clean standalone Python module that solves the problem directly. **In this repository, that is a regression.** Every capability here is designed to flow through the **millstone of intentional metaphorical design**: a real PCB schematic, real connectors, real front-panel controls, a real House Fabricator build, a real native Nodus row or compiled Turing product, and real cables between machines. Bypassing the system produces code that cannot be inspected, fabricated, cabled, saved on a canvas, or rendered in the world.

2. **Treating the Subrepos as Unrelated Projects.**
   `speaktome`, `turing`, `nodus`, `spectral-analyzer`, `engine_toy`, and `dt_system` are **not** six disconnected codebases. They are six layers of one vertical stack (detailed in Section 2). Working inside one layer without respecting the contracts of the adjacent layers causes subtle ABI, material, routing, or runtime refusals.

3. **Writing "Magic Code" or Hidden Subroutines.**
   See [NODUS_MACHINE_SIM_NO_MAGIC_CODE.md](../NODUS_MACHINE_SIM_NO_MAGIC_CODE.md). Forbidden shortcuts include:
   - Calling `nodus_headless_step` inside a row or tool (Nodus steps the graph; rows never step Nodus as a hidden subroutine).
   - Hand-authoring raw `.canvas` text files with guessed module/edge syntax instead of saving through `nodus_headless.dll` or `nodus_house_build.exe`.
   - Hard-wiring `gateways.json` or inventing custom web landings instead of using the documented dynamic gateway / `own_nodus_publish.py` flow.
   - Modifying canonical levels (`blank-map`, `true-blank`, `house`) in place instead of building into a copy.

4. **Skipping Mandatory Local Agent Documentation.**
   Before editing code or proposing an architecture, read these documents in order:
   1. [AGENTS.md](../AGENTS.md) — superrepo rules and workspace boundaries.
   2. [NODUS_MACHINE_SIM_NO_MAGIC_CODE.md](../NODUS_MACHINE_SIM_NO_MAGIC_CODE.md) — anti-magic-code invariants.
   3. [turing/AGENTS.md](../turing/AGENTS.md) — compiler invariants and the **Kalto Engineer** reporting discipline.
   4. [engine_toy/MACHINES_ON_NODUS.md](../engine_toy/MACHINES_ON_NODUS.md) & [engine_toy/STUDIO_ON_NODUS.md](../engine_toy/STUDIO_ON_NODUS.md) — how physical machines lower onto Nodus tables and studio scenes.
   5. [engine_toy/CHIP_PROGRAMMER.md](../engine_toy/CHIP_PROGRAMMER.md) & [nodus/docs/BUILD_YOUR_OWN_PLUGIN.md](../nodus/docs/BUILD_YOUR_OWN_PLUGIN.md) — how chips and native C++ `ITool` plugins are authored and compiled.
   6. [CUSTOM_GATEWAYS_AGENTS.md](../CUSTOM_GATEWAYS_AGENTS.md) — dynamic gateway and graph publishing rules.

5. **Confusing Multiple Build Directories and Windows DLL Search Paths.**
   This workspace contains both `studio-game/build-next/Release/` and `nodus/build-service-stage/Release/` (plus older `studio-game/build/Release/`). Binaries in one tree may predate recent C++ source additions in `nodus/tools/house_build/`. Always check binary timestamps against source files, and be aware of Windows `PATH` / `ctypes.CDLL` DLL-version collisions (detailed in Section 6).

---

## 2. The Six-Layer Lineage and Mental Model

The repository evolved in a clear architectural lineage. Understanding what each layer **owns** tells you immediately where any new piece of work belongs:

| Layer | Location | What It Owns | Key Primitives / Entry Points |
| :--- | :--- | :--- | :--- |
| **1. SpeakToMe** | `speaktome/` | Multi-agent communication, identity, branching semantic graph origin, MCP bridge. | `speaktome` MCP tools, operator identities. |
| **2. Turing** | `turing/` | `AbstractTensor`, `ProcessGraph` VJP autograd, SSA IR, multi-backend code generation (LLVM, C, Fortran, OpenGL 4.3, CUDA), `ObjectRegister`, studio property lowering. | `src/common/tensors/`, `src/compiler/process_graph_autograd.py`, `src/compiler/ssa_llvm_backend.py`, `src/compiler/machine_studio_property_target.py`, `src/compiler/abstract_ui_machine_page.py`. |
| **3. Nodus** | `nodus/` | Native C++ execution graph runtime: canvases (`CANVAS V4`), stateful tables (`nodus.table-class.v1`), `machine-table.v1`, typed FIFOs, `ITool` C++ row plugins, headless C API, level builder. | `frontend_shell.exe`, `nodus_headless.dll`, `nodus_row_build.exe`, `nodus_house_build.exe`, `include/nodus_headless_abi.h`, `include/tool_api.h`, `module_library/source/tools/`. |
| **4. Spectral Analyzer** | `spectral-analyzer/` | Physical optics, spectral/volumetric light transport, T1–T5 renderer parity reference. | Spectral/ray/volumetric kernels and validation suites. |
| **5. Machine Sim** | `engine_toy/` | The physical engineering metaphor: PCBs, chips, pins, traces, ribbons, connectors, power, front-panel controls, displays, servos, racks, the House Fabricator, and level composition. | `pcb.py`, `board_from_pcb.py`, `board_layout.py`, `fabricator.py`, `server_os.py`, `fab_process.py`, `crt_bench.py`, `automation.py`, `learning_chips.py`, `learning_rack.py`, `blank_map.py`. |
| **6. DT System** | `turing/src/common/dt_system/` | Continuous/discrete time-stepping, simulation controller, graph step cadence. | `dt_controller.py`, `dt_graph.py`, `time_runtime.py`. |

### The End-to-End Pipeline (Physical Metaphor → Live Runtime)

```mermaid
flowchart LR
    A["Law / Plugin Source<br/>(AbstractTensor or C++ ITool)"] --> B["PCB Schematic<br/>(pcb.Machine / Chip / Pin / Trace / Ribbon)"]
    B --> C["Routing & Fabricator<br/>(board_from_pcb.lay_out -> Server.fabricate -> FabBus)"]
    C --> D["Physical Rack Unit<br/>(rack_chassis + controls + segment_display + automation.fit)"]
    D --> E["Inter-Machine Bench<br/>(pcb.Bench -> pcb.plan -> LC-simplex / BNC / DE-9)"]
    E --> F["Nodus Native Artifacts<br/>(nodus_row_build.exe / burn_nn_chip / nodus_headless.dll)"]
    F --> G["Level Composition<br/>(nodus_house_build --blank-map -> .canvas + .head.canvas)"]
    G --> H["Live Native Execution<br/>(frontend_shell.exe --offscreen --rate 60 --serve-graph)"]
```

### Physical-to-Runtime Correspondence Table

| If you want this in software... | Build this in Machine Sim (`engine_toy`)... | Which lowers to this in Nodus / Turing... | Verified by... |
| :--- | :--- | :--- | :--- |
| A running service or algorithm | `pcb.Chip` on a `pcb.Board` inside a `pcb.Machine` | Native C++ `ITool` DLL (`nodus_row_build.exe`) or compiled Turing `machine-table.v1` | `board_from_pcb.lay_out` + `Server.fabricate` + live `frontend_shell.exe` |
| Persistent local storage / disk / SD card | `pcb.memory_chip(..., part="W25Q80BV carrier")` + `pcb.Ribbon(..., buses=("disk",))` if cross-board | `nodus.file.read` / table fields (`nodus.table-class.v1`) | `pcb.check_memory(machine)` |
| Pluggable or future-proof subsystem | `override_contract.SimulationOverride` expansion-20 slot (`installed=True/False`) | Swappable card board (`forward`, `reverse`, `loss`, `optimizer`, `effect_header`, `regex_filter`) | `contract.connect(...)` + `contract.negotiate(...)` |
| Runtime parameter / toggle / selector | `lab.knob`, `led_parts.lit_button`, `rotary_selector`, or `segment_display` scrub plate | `panel-control` connector + `faceplates.json` + `board_controls` | `pcb.placed_panel_controls(nodes, orphaned=...)` (`orphaned == []`) |
| Removable media (weights, schedules) | `role="media-slot"` with `media={"kind": "sd", "setting": "...", ...}` + `twb.media_reader_layout` | Machine-page `"load"` interaction targeting `placement/setting` | `cabinet_faceplates(graph, holder)` (passes `machine_region_interaction`) |
| Automated remote control of knobs/buttons | Motorised `control-knob` / `control-button` + `automation.fit(unit)` (target) and `automation: False` + DE-9 male out (controller) | 8-lane Sony 9-pin RS-422 `(value, channel)` signal (`servo_chip.LANES`) | `pcb.plan(bench)` + `TrainingScheduler.channel_map_from_unit` |
| Data stream between machines | Rear `cbin.lc_adapter` (LC-simplex fiber) or `rack.rear_row` (BNC) + `pcb.Cable` | Typed Nodus FIFO (`EDGE_FIFO`, `abstract-tensor` or fixed bytes) | `pcb.plan(bench)` (`len(plan.fifos)`) |
| Mounted multi-machine rack in a world | `crt_bench.racked_bench(..., mau=True)` + `export_*_canvas` (`nodus_headless.dll`) | 3D `studio-property.json`/`.f32` + `ObjectRegister` + `map_mount_canvas` | `nodus_house_build.exe --blank-map` + live `/api/graph` |

---

## 3. Playbook 1: Designing & Fabricating Machines in Machine Sim

### 3.1 PCB Design Rules (`pcb.py`, `board_from_pcb.py`, `board_layout.py`)

Every machine starts as a `pcb.Machine` containing one or more `pcb.Board`s, `pcb.Chip`s, `pcb.Trace`s, `pcb.Ribbon`s, and external `pcb.Connector`s:

- **Signal types:** Reuse existing typed signals (`pcb.TENSOR_HANDLE`, `learning_rack.F64`, `learning_rack.BIT`, `pcb.Signal("i32", rate_hz=60., ...)`).
- **Memory chips & bus ribbons:**
  - `pcb.memory_chip(name, kind, size_bytes, part=..., image=...)` **requires a real IC part name** recognized by `board_from_pcb.MEMORY_PARTS` (for example, `"W25Q80BV carrier"`). Inventing a fake part string raises `KeyError` during layout.
  - Whenever a chip on board `A` declares `bus=("disk",)` and the memory chip lives on board `B` (for example, `server_parts.server` main board accessing a flash chip on `rest_chip.network_board`), `pcb.check_memory(machine)` **refuses** the design unless an explicit IDC ribbon carries that bus between boards:
    ```python
    pcb.Ribbon("bus-main-network", "main", "network", 10, carries={}, ground=(2, 4, 6, 8, 10), buses=("disk",))
    ```
  - Always call `pcb.check_memory(machine)` inside your board factory so violations fail fast.
- **Expansion-20 `SimulationOverride` sockets:**
  - Use `override_contract.SimulationOverride` when a board hosts replaceable or future-proof cards (e.g., `nn.forward`, `nn.reverse`, `nn.loss`, `nn.optimizer`, `effect_header`, `regex_filter`).
  - Attach slots with `contract.connect(machine, "main", slot_name, pin_map)` and verify compatibility with `contract.negotiate(chip.settings["simulation_override"])`.
  - Unseated future-proof slots can set `installed=False, bypass_when_unseated=True` so the motherboard routes and validates cleanly today while reserving the physical connector, traces, and front-panel bay for a future card.

### 3.2 Chassis, Controls, Displays, and Media Slots

Build rack units on `synth_rack_parts.rack_chassis(...)` (or reuse `server_parts.server(...)` / `server_parts.console(...)` directly when an existing chassis fits the metaphor):

- **Zero orphaned panel controls:** Every physical control (`lab.knob`, `led_parts.lit_button`, `lab.push_button`, `rotary_selector`, scrub wheel) MUST be wired to a `pcb.Connector(..., kind="panel-control")` whose `.part` is set to the control part's `identity`, AND the embedded `pcb_machine` dict on the board part MUST be refreshed (`asdict(design)`) after assigning `.part` IDs. Verify every unit with:
  ```python
  orphaned = []
  controls = pcb.placed_panel_controls(unit_doc["nodes"], orphaned=orphaned)
  assert orphaned == []
  ```
- **UPS-style smoked-glass numeric displays (`segment_display.py`):**
  Follow `ups_parts.py`: place `segment_display.window(id, center, half, face)` at `z = face`, then place `segment_display.field(..., fmt="{:02d}")` and `segment_display.bar(...)` at `z = face + 0.0003` behind the smoked glass.
- **Front-panel media slots (`role="media-slot"`):**
  `turing/src/compiler/abstract_ui_machine_page.py:machine_region_interaction` requires **every** `"media"` region to declare `"setting"` inside `media={...}`:
  ```python
  media={"kind": "sd", "setting": "weights_sd", "accepts": ["npz"], "format": "ascii-nn-weights.v1"}
  ```
  Omitting `"setting"` will pass geometry meshing but raise `KeyError: 'setting'` as soon as `cabinet_faceplates` / `studio_property._face_controls` extracts the machine's interactive faceplates.
- **Rear-panel clearance (`synth_rack_parts.rear_row`):**
  `rear_row` validates clearance against the rear mains inlet (`POWER_END_ROLES`). Keep rear LC-simplex adapters and BNC rows clear of the power inlet on the right rear (typically `left <= 0.035..0.073` depending on count and pitch).
- **Materials:** Every `MachinePart.material` must resolve via `studio_materials.entry(mat)`. Assert `studio_materials.entry(node["material"]) is not None` across the composed graph before rendering.

### 3.3 Automation & Servoing (`automation.py`, `servo_chip.py`)

- `automation.fit(unit)` inspects the unit's front panel, mounts physical gearmotors/steppers/push-solenoids behind every eligible control, assigns 1-based `automation_channel` numbers, and fits a rear Sony 9-pin RS-422 DE-9 female `automation` port (`part_role="automation-port"`, `flow="in"`).
- **Critical rule:** `automation.fit` ONLY servos `automation.CONTROL_ROLES = ("control-knob", "control-fader", "control-button")`. Screwdriver-only `recessed_trimmer` and `recessed_dip` controls are intentionally **not** servoed. If a machine must be automated over DE-9, upgrade its controls to motorised knobs (`lab.knob`) and lit push buttons (`led_parts.lit_button`).
- An automation **controller** machine (like `automator_parts.automator()` or `nn-training-scheduler`) sets `mesh.attributes["automation"] = False` and mounts a rear DE-9 **male** `automation_out` port (`part_role="automation-port"`, `flow="out"`).

### 3.4 Fabricating Boards Through the Real House Fabricator

Never skip fabrication or mock a `fabrication_key`. Run the actual `Server` + `FabBus` pipeline from `fabricator.py` / `server_os.py` / `fab_process.py`:

```python
nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
manifests = rest_chip.fabricator_manifests({
    name: {"nodes": [n for n in nodes if n["identity"].startswith(name + "/")]}
    for name, _, _ in network.FABRICATOR
})
bus = FabBus()
server = Server(manifests, bus)
layout = board_from_pcb.lay_out(design, "main")
expected_key = board_layout.fabrication_key(board_layout.fabrication_files(layout))
expected_parts = {p.ref for p in layout.design.components if p.requires_placement}
order, stock = server.fabricate(layout)
assert not stock, f"Fabricator stock shortfall: {stock}"
for _ in range(1200):
    server.tick(15.0)
    if order.state in ("done", "failed"):
        break
assert order.state == "done"
# Collect and verify exact fabrication_key + soldered set, then build workpiece_mesh(...)
```

Note: When calling `machine_obj.part_obj`, ensure `turing/examples` and `turing/examples/meowdoku` are on `sys.path` (for `material_catalog`).

### 3.5 Racking Machines and Planning Inter-Machine Cabling

- Mount units into an open or closed rack with `crt_bench.racked_bench(..., mau=True)` (standard IBM 8228 MAU at the top of the rack). Ensure total rack units cover all mounted machines plus the MAU.
- Declare all inter-machine links (LC-simplex fiber, BNC, Sony 9-pin DE-9) in a `pcb.Bench(boards, cables)` and validate with `plan = pcb.plan(bench)`. `pcb.plan` proves connector existence, signal compatibility, directionality, and FIFO counts across the entire rack.

---

## 4. Playbook 2: Compiling AbstractTensor Networks & Swappable Loss Cards

Neural network hardware lives on `learning_chips.py` + `learning_rack.py`:

1. Define a loop-free pure `AbstractTensor` forward function and wrap it in `learning_chips.Network(name, fn, ports)` where trainable weights have `Port(..., parameter=True)`.
2. Compile and certify each removable expansion-20 card:
   - `forward = assemble_forward(net, examples, directory)`
   - `reverse = invert_forward(forward, directory)` (ProcessGraph VJP + finite-difference certification)
   - `loss_chip = compile_loss_card(loss_card, forward_output_cases, directory)`
   - `adam = OptimizerCard(...)`
   - `training_chip = assemble_nn_chip(forward, reverse, loss_chip, adam, directory)` (fuses forward + loss + reverse + native Adam loop into a single LLVM artifact)
3. Burn to a Nodus `machine-table.v1` product via `learning_rack.burn_nn_chip(...)` -> `publish_nodus_chip(...)`, which emits `*.machine-table.txt`, `*.table-class.txt`, `nodus-row-tool-product.receipt`, and `backend/*.dll`.
4. Drive live hyperparameters (`learning_steps`, `learning_rate`, `beta1`, `beta2`, `epsilon`) on every step via `training_chip.controls(learning=...)`—never write a custom Python optimizer loop.

### Compiler & VJP Pitfalls Observed in Practice

- **Smooth approximations over hinge kinks:** Hard piecewise kinks like `maximum(a, b)` can trigger finite-difference VJP certification mismatches when an example sits near `a == b`. Use smooth $C^\infty$ equivalents such as `0.5 * (a + b) + 0.5 * ((a - b) * (a - b) + 1e-4).sqrt()`.
- **Avoid `sum(dim=1, keepdim=True)` inside fused `LossCard`s:** During `assemble_nn_chip` -> `lower_training_motion_to_repository_ssa`, partial axis reductions with `keepdim=True` broadcast `(B, 1)` to `(B, G)` via an internal `expand_to` helper whose dimension argument `G` can fail region dtype settlement (`region value 0 (input 'G' in function 'expand_to') has no settled dtype`), even though standalone `compile_loss_card` passed.
  - **Exact algebraic fix (zero approximation):**
    - Replace `X.sum(dim=1).mean()` with `X.mean() * float(G)`.
    - Replace `(prediction * target).sum(dim=1, keepdim=True)` broadcast against `(B, G)` with:
      ```python
      ones_bg = target * 0.0 + 1.0
      ones_gg = (ones_bg.transpose(0, 1) @ ones_bg) * (1.0 / float(B))
      true_logit = (prediction * target) @ ones_gg
      ```
    This is mathematically identical, 100% pure elementwise + matmul, certifies through ProcessGraph VJP, and lowers cleanly through `assemble_nn_chip`.

---

## 5. Playbook 3: Authoring & Building Native C++ Nodus `ITool` Rows

When a machine needs native ingress, I/O, networking, or hot-loop execution (like an HTTP multipart form upload server), author a single-file C++ `ITool` plugin under `nodus/module_library/source/tools/<name>.cpp` rather than a Python callout row:

1. **Follow `nodus/docs/BUILD_YOUR_OWN_PLUGIN.md`** and existing rows in `nodus/module_library/source/tools/` (for example, `http_upload_page.cpp`).
2. **Compile with the real plugin builder:**
   ```powershell
   F:\nogodsnomasters\studio-game\build-next\Release\nodus_row_build.exe `
     F:\nogodsnomasters\nodus\module_library\source\tools\http_upload_page.cpp `
     --repo=F:\nogodsnomasters\nodus
   ```
   This compiles, hashes, and installs `nodus/module_library/bin/<stem>-<hash>.dll` and `.version`.
3. **Windows C++ plugin essentials:**
   - If using Winsock (`socket`, `bind`, `listen`, `accept`, `recv`, `send`), add `#pragma comment(lib, "ws2_32.lib")` under `#if defined(_WIN32)` so `nodus_row_build.exe` links cleanly without custom linker flags.
   - Keep `tick()` strictly **non-blocking** (`ioctlsocket(..., FIONBIO, ...)` / `O_NONBLOCK`); never sleep or block waiting for network peers.
   - Stage uploaded/written files atomically (write to `<name>.tmp`, close, then `rename` to `<name>`) so downstream `nodus.file.read` rows never observe partial files.
   - Implement `serialize` / `deserialize` so row configuration (port, directory path, flags) persists inside `.canvas` `ROW_STATE` / `ROW_STATE_BYTES` records.
4. **Live smoke-testing in `frontend_shell.exe`:**
   ```powershell
   frontend_shell.exe --row-library <path\to\row.dll> --canvas <test.canvas> --offscreen --rate 60
   ```
   - **Flag name:** Use `--rate 60` (not `--tick-hz`).
   - **CRITICAL Windows pipe deadlock warning:** `frontend_shell.exe` emits extensive `ToolRegistry` debug logging to `stdout`/`stderr`. If a Python test launches `subprocess.Popen(..., stdout=subprocess.PIPE, stderr=subprocess.PIPE)` without actively draining both pipes on background threads, the 4 KB Windows pipe buffer fills up and deadlocks the shell! **Always redirect `stdout` and `stderr` to files on disk.**

---

## 6. Playbook 4: Fast Non-Destructive Object Import, Mountable Canvases & Level Composition

### 6.1 Fast Non-Destructive Object Import (`nodus_house_build --mount-object`) — Try This First

Before ever running a full `--blank-map` lay or touching C++ source, check if you only need to mount a saved object/machine/rack canvas onto an existing saved map copy. Nodus already provides a fast, non-destructive import path in `nodus/tools/house_build/house_build.cpp:mount_in_saved_map` (commits `837a73a9`, `c3587bc0`), already compiled into `studio-game/build-next/Release/nodus_house_build.exe`:

1. Write a mount declaration file (e.g. `mount.txt`) containing **only** `map_mount_canvas` and optional `map_cable` lines:
   ```text
   map_mount_canvas "ASCII Inference Rack" "ascii-inference-rack.canvas"
   ```
2. Run `--mount-object` into a **brand-new** output canvas path (never overwriting the source map):
   ```powershell
   F:\nogodsnomasters\studio-game\build-next\Release\nodus_house_build.exe --mount-object `
     F:\nogodsnomasters\studio-game\artifacts\blank-regions\service-case\blank-map.canvas `
     F:\nogodsnomasters\studio-game\artifacts\ascii-inference-blank\mount.txt `
     F:\nogodsnomasters\studio-game\artifacts\ascii-inference-blank\blank-map.canvas
   ```

**Why this path is fast and safe:**
- **Non-destructive by construction:** `mount_in_saved_map` explicitly refuses if `<new canvas>` or `<new canvas>.modules` already exists, and reads `<saved map>` strictly read-only.
- **Zero `nodus/module_library` churn:** Unlike `--blank-map`, `--mount-object` only calls `nodus_headless_load_file` -> `mount_saved_objects` -> `build.cable` -> `nodus_headless_save_file`. It **never** calls `headless_rows::build_named`, so running live services (`House`, `True Blank`, `nodus-messenger`) are untouched.
- **Fast & binary-matched:** Finishes in seconds using the existing `studio-game/build-next/Release/nodus_house_build.exe`, producing a canvas guaranteed to load in `studio-game/build-next/Release/frontend_shell.exe`.

**Exact scope (do not misstate what it includes):**
- It mounts the object's live Nodus canvas, tables, native rows, and declared `map_cable`s onto a copy of the saved map.
- It **inherits exactly** whatever hardware the source saved map already has (never assume a saved Blank canvas has True Blank's `MapState`/`PATHER`/`Safe`/`Narrator` without inspecting its live canvases and rows directly).
- It does **not** add 3D Phong mesh placements, collision boxes, or new `object_class` entries to `.render/studio-property.json`—those belong to scene-level composition (`blank_map.py` / `blank_map_render.py`).

### 6.2 Building a Mountable `.canvas` via `nodus_headless.dll`

Never hand-format `CANVAS V4` files with guessed binary records when saving stateful tables or plugin rows. Use the real C ABI in [nodus/include/nodus_headless_abi.h](../nodus/include/nodus_headless_abi.h) (`nodus_headless.dll`):

1. `nodus_headless_load_row_library(dll_path, out_id, cap)` — registers a compiled `ITool` DLL and returns its versioned tool ID.
2. `nodus_headless_create()` — creates a clean headless graph.
3. `nodus_headless_add_module(g, &GP_CanvasModuleDesc)` — adds a table (`x, y, w, h, label[64]`).
4. `nodus_headless_bind_plugin_tool(g, mod, tool_id)` + `nodus_headless_set_row_state(g, mod, row, bytes, len)` + `nodus_headless_set_module_empty_input(g, mod, 1)` — binds a clocked native row with serialized state.
5. `nodus_headless_set_module_class(g, mod, class_text)` + `nodus_headless_module_object_field(...)` — attaches a `nodus.table-class.v1` schema (including a burned NN chip's `*.table-class.txt`) and initializes its native `float64`/`int64` object fields in place.
6. `nodus_headless_save_file(g, path)` — writes the canonical `<name>.canvas` and `<name>.canvas.modules` directory ready for `map_mount_canvas`.

> **Windows DLL Collision Hazard (`OSError: [WinError 127]`):**
> If your Python process has already imported `pygame`, `PIL`, or `turing` modules that loaded an older `SDL2.dll` or `nodus_tensor_core.dll`, calling `ctypes.CDLL(".../studio-game/build-next/Release/nodus_headless.dll")` in-process fails with `WinError 127: The specified procedure could not be found`.
> **Fix:** Put `studio-game/build-next/Release` first on `PATH` and `os.add_dll_directory(...)`. If in-process loading still raises `OSError`, invoke a **pure-stdlib** child Python process (`ctypes`, `os`, `pathlib`, `sys` only—zero third-party imports and zero recursive self-imports) to call `nodus_headless.dll` and write the `.canvas` file cleanly.

### 6.3 Blank vs. True Blank vs. Copies of Blank (`blank_map.py`, `house_build.cpp`)

Understanding how `nodus/tools/house_build/house_build.cpp:save_blank_map` works eliminates weeks of confusion:

| Mode / Level | What It Includes | Key SDL Declarations |
| :--- | :--- | :--- |
| **True Blank** (`blank_map.py --text-only`) | Full fitted `map_service_cabinet` (`map_server(video=False)`, `Player` 4+4 seat board, `Safe` with cards & currency, `object-library` + 2 optical FIFO strands), portable `room-tool` & `placement-tool`, `precision-tool-bag` wrench + front cover/4 hex bolts, `MapState`, `PATHER`, `Walk / Collide`, `ObjectRegister`, `Inventory`, `faceplates.json`, `object_details.tsv`, pinned `catalogue/`. **No video head.** | `map_machine`, `map_place`, `map_surface`, `map_occupancy`, `map_occupant`, `map_object_store`, `map_object_class`, `map_object`, `map_walk_board`, `map_chip "nodus" "pather"`, `map_player_seat_board`, `map_player_rack`, `map_player_journeys`, `map_retain_player_inventory`, `map_inventory_board`, `inventory_*`, `map_player_permission`, `map_placement_bounds`. |
| **Blank** (`blank_map.py` default `save_maps`) | Concrete plane, cabinet shell, world physics, and the **full Video System** (`package_rendering` -> `studio-property.json`/`.f32`/`.sdl.txt` + `sun`, `flat-plane.play.sdl.txt`: `Joystick Reader`, `AV`, `Geometry`, `Player Camera`, `Geometry Filter`, `Render rack` [`Worker`, `Tensor Library`, `Phong`], `Video` matrix [`Player`, `Studio`], 14 cables, `map_native_head_peer 18920` -> `.canvas` + `.head.canvas`). | `package_rendering` + `sun` + `flat-plane.play.sdl.txt` + `map_mount_canvas` + `map_native_head_peer`. |
| **Copy of Blank + Your Rack** | **Both** True Blank (`player_state`, using `map_server(video=True)` so the cabinet carries DVI/LCD hardware too) **AND** the full Blank Video System (`playable`), **PLUS** your racked machine placed in 3D and mounted live via `map_mount_canvas`. **Always confirm the exact target builder binary, isolated module library, and template workflow with the user before laying.** | All records from both rows above + `map_mount_canvas "<Rack>" "<rack.canvas>"` + distinct `map_native_head_peer` port. |

**Two critical rules for level composition:**
1. **Never put project racks into canonical Blank or True Blank.** Always write into a **copy of Blank** in its own output directory with its own `map_native_head_peer` base port (Blank uses `18920`, Chicken Coop uses `18940`, copies use `18960+`).
2. **Never rebuild into shared `nodus/module_library/bin/` or patch `nodus/tools/house_build/` on your own.** Live services (`nodus-messenger`, `House`, `True Blank`) run against `C:/dev/Powershell/nodus` (the junction to `F:/nogodsnomasters/nodus`). Running a freshly built `nodus_house_build.exe` against the shared `nodus/module_library` overwrites plugin DLLs under live services. If a binary mismatches source or refuses a combined declaration, **stop immediately and ask the user** before compiling C++ or running a lay.
3. **`text_adventure_details.py` path:** `map_service_cabinet.cabinet_object_details` imports `text_adventure_details.panel_details`. Include `nodus/tools` and (if present) `srv/state/products/release-20261229/source/nodus/tools` on `sys.path`.

### 6.4 Field Log: Intuition vs. Reality (Frustrations & Exact Fixes)

Every entry below was learned by hitting the real failure mode first-hand. Reading this table saves hours of dead-end debugging:

| What You Intuit | What Actually Happens | Root Cause & Exact Fix |
| :--- | :--- | :--- |
| "I'll write `ObjectRegister.write(out, ...)` first, then run `package_rendering(out, ...)` into the same package folder." | `nodus_house_build` fails with `Object class equipment-rack does not match its record:` (with an empty `why` string). | `package_rendering` calls `lower_property(..., out)`, which writes **its own** `out/objects/0.class..N.class` with a different class numbering (because it includes the ground plane), silently overwriting the `0.class` your SDL declared! **Fix:** Run `package_rendering` first, clear stale files in `out/objects/`, and call `register.write(out, add, q)` **after** `package_rendering` so disk `objects/<idx>.class` matches SDL `map_object_class <idx>` 1:1. |
| "Row port names like `"instance query"` work everywhere in Nodus, so canvas ports accept spaces too." | `nodus_headless_declare_canvas_port(canvas, "instance query", ...)` returns `-1` (`Cannot expose the port instance query`). | Row pin labels (`ToolRowPort`) permit spaces, but **canvas ports** (`nodus/include/inl/canvas_abi_canvas_ports.inl:canvas_port_name_ok`) strictly reject any byte with `std::isspace(c)` or `< 0x21`. **Fix:** Use underscore/identifier names (`"instance_query"`, `"instance_reply"`) for all canvas ports (`nodus_headless_declare_canvas_port` / `port_in` / `port_out`). |
| "I can `ctypes.CDLL(".../nodus_headless.dll")` from any Python script after importing `engine_toy`." | `OSError: [WinError 127] The specified procedure could not be found`—and if you retry by spawning a subprocess that re-imports `engine_toy`, you trigger an infinite process-spawning loop! | `engine_toy` imports `pygame`/`PIL`/`turing`, which can load an older `SDL2.dll` or `nodus_tensor_core.dll` into the process before `nodus_headless.dll` loads. **Fix:** Prepend `studio-game/build-next/Release` to `PATH` and `os.add_dll_directory(...)`; if `CDLL` still raises `OSError`, invoke a **pure-stdlib** child script (`ctypes`, `os`, `pathlib`, `sys` only—zero third-party imports, zero recursion). |
| "My standalone `compile_loss_card` passed VJP certification, so `assemble_nn_chip` will lower it cleanly." | `assemble_nn_chip` fails deep inside `glsl_deployment_strategy.py` with `region value 0 (input 'G' in function 'expand_to') has no settled dtype`. | Fusing forward + loss + reverse + Adam in `lower_training_motion_to_repository_ssa` trips on `expand_to` emitted by `sum(dim=1, keepdim=True)` broadcasts. **Fix:** Replace `.sum(dim=1).mean()` with `.mean() * float(G)` and `(pred * target).sum(dim=1, keepdim=True)` with exact matmul `(pred * target) @ ((ones_bg.T @ ones_bg) * (1.0 / B))`. |
| "My `role="media-slot"` SD card bezel meshed cleanly, so it's ready for level export." | `cabinet_faceplates` crashes with `KeyError: 'setting'` in `abstract_ui_machine_page.py:machine_region_interaction`. | Unlike `control` parts (which fall back to `law_column` or part ID), `media` regions **strictly require** `"setting"` inside `media={...}` (e.g., `media={"kind": "sd", "setting": "weights_sd", ...}`). |
| "I'll launch `frontend_shell.exe` with `subprocess.Popen(..., stdout=PIPE, stderr=PIPE)` and poll its HTTP port." | `frontend_shell.exe` hangs silently and never binds the port until you kill it. | Verbose `ToolRegistry` startup logs fill Windows' 4 KB pipe buffer and block the process before the tick loop starts. **Fix:** Always redirect `stdout` and `stderr` to files on disk (and pass `--rate 60`, not `--tick-hz`). |
| "`studio-game/build-next/Release/nodus_house_build.exe` must match the `house_build.cpp` I just read." | `nodus_house_build.exe` refuses a declaration (`Unexpected blank map declaration map_object_store` or `map_blank_service_rack`) that is present in a branch's `house_build.cpp`. | `studio-game/build-next/Release/` can lag behind active integration branches (`codex/diagnostic-reconcile`, `codex/first-person-equipment-parity`). **DO NOT** build an ad-hoc `nodus_house_build.exe` in `nodus/build-service-stage` and run it against shared `nodus/module_library`—that churns DLLs under live services AND produces canvases incompatible with `studio-game/build-next/Release/frontend_shell.exe` (`cannot restore TREE_WIRE`). **Fix:** Stop, inspect which commit/branch built `build-next` vs which branch owns the needed declarations, and coordinate with the user before building a matched `(nodus_house_build.exe, frontend_shell.exe, nodus_headless.dll)` runtime set against an isolated module library. |
| "I'll put a flash `pcb.memory_chip` on one board and reference its bus from another board's chip." | `pcb.check_memory` raises a cross-board bus error, or `board_from_pcb` raises `KeyError` on the memory part name. | Storage across boards requires an explicit `pcb.Ribbon(..., buses=("disk",))`, and `pcb.memory_chip(..., part=...)` must name a real IC in `board_from_pcb.MEMORY_PARTS` (e.g., `"W25Q80BV carrier"`). |
| "I'll call `automation.fit(unit)` on `learning_rack.carrier()` and automate its knobs." | `learning_rate`, `beta1`, `beta2`, etc. have no servos or `automation_channel`s! | `learning_rack.carrier()` uses screwdriver-only `recessed_trimmer`s. `automation.fit` only servos `("control-knob", "control-fader", "control-button")`. Upgrade trimmers to motorised `lab.knob` / `led_parts.lit_button` before calling `automation.fit`. |
| "`h.cable(...)` in `house_build` is deferred until `build_cables`, so builder order in `save_blank_map` doesn't matter." | Combining `player_state` (True Blank) and `playable` (Blank video system) fails with `no single table at @Service cabinet/Game I/O`, and then with `no single table at @Service cabinet/Render rack/UPS/Output switch`. | `h.cable(...)` resolves endpoints **immediately** when called, whereas `map_cable` SDL lines are deferred to `build_cables`. In `save_blank_map`, `build_play_boundary` (creating `Game I/O`, `Native head hotbar`, `Native head carried`) **and** `build_blank_power` (creating `UPS/Output switch`) must both run **before** `build_player_state` (`lay_house_map`, `lay_objects`, `lay_inventory`, `lay_control_desk`)—matching `House`'s `power -> offices -> objects` stage invariant—and `wire_blank_power` runs after all tables exist. |
| "Text adventure mode (`--true-blank`) and Blank's video system must be two conflicting state machines because `text_adventure_lay.cpp:693` refuses video declarations." | `nodus_text_adventure_lay --true-blank` throws `"The player terminal needs the text-only cabinet"`, yet `House` (`--seated-house`) runs both full video AND seated text adventure on the same state. | Not two state machines—just two shared output pins that `House` already fans out with `port_split`: (1) `inventory:belongings` (must split when `head && player_journeys` even without `map_data_dish`, so `Native head carried packet` takes output 1 and `Narrator:belongings` takes output 2), and (2) `inventory_poses:poses` (when a video raster exists, `lay_inventory` exports `Inventory poses/split inventory_poses poses:2` instead of canvas port `inventory_pose_changes`). Also refresh parent canvas row contacts (`nodus_headless_row_canvas`) after adding canvas ports in `lay_house_map` and `lay_inventory`, and strip any leading `@` returned by `nodus_headless_place_of`. |
| "Hinged service cabinet walls will automatically produce a `Service cabinet.front` approach face in `PATHER`." | `nodus_text_adventure_lay` fails with `No PATHER approach to the placed cabinet`. | `path_sides.h:install_player_sides` originally matched only a single solid collider (`candidate.minimum == bounds.minimum && candidate.maximum == bounds.maximum`). Blank's hinged cabinet emits 4 thin wall colliders (`left`, `right`, `top`, `bottom`) so its doors can open. Matching the exact union bounding box of contained wall colliders (`parts >= 2`, `lo == bounds.minimum`, `hi == bounds.maximum`) derives `.front/.rear/.left/.right` accurately without falsely matching bounds-only groups that have no colliders. |
| "I can launch `frontend_shell.exe` and call `own_nodus_publish.Publisher.publish()` once from an inline Python script to verify Meowdoku." | `own_nodus_graph.py:161` fails with `ValueError: not enough values to unpack (expected at least 4, got 2)` and ad-hoc Python duplicates the real launcher. | In `nodus/include/nodus_graph_dump.h:229-248`, `frontend_shell` emits 2-element edges `[from, to]` until the first `GET /api/graph` activates the edge meter (`live page` window); subsequent snapshots emit metered 5-element edges `[from, to, ac, bc, [21 readings]]` and change `id` to `.../live page`. Always register an instance JSON in `studio-game/instances/<Title>.json` (matching `Card diagnostics.json`) and launch strictly through `studio-game/Play.ps1 -Instance "<Title>"` (which invokes `OwnedGraphPlay.ps1` and `meowdoku-a`'s stable `own_nodus_publish.py` retry loop). Note: `OwnedGraphPlay.ps1` must also wait for the first metered snapshot (`edge.Count >= 4`) before saving `$localGraph` so `$localGraph.id` (`.../live page`) matches `$reading.id` in `Assert-OwnedPlayGraph`. |
| "Running `Play.ps1 -Instance ...` inside an agent tool shell leaves the host running after exit code 0." | `Play.ps1` prints `published to Meowdoku` and exits `0`, yet seconds later `host_pid` and `publisher_pid` are gone and Meowdoku returns `Graph registration not found`. | `Play.ps1` spawns `frontend_shell.exe`, `own_nodus_publish`, and `studio_shell.exe` with `Start-Process` and returns immediately. A non-daemon agent shell on Windows wraps the command in a Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`) that kills all descendant processes the instant `Play.ps1` exits. In a user terminal or service supervisor, the spawned host and publisher remain running normally. |

### 6.5 Publishing to the Meowdoku Graph & Dynamic Gateways

- Live hosts expose their internal loopback graph JSON to `Play.ps1` / `OwnedGraphPlay.ps1` via `frontend_shell.exe --canvas <file> --offscreen --rate 60 --serve-graph <port>`. **Note:** that loopback port is strictly an internal local IPC endpoint used by the publisher—never give it to a user as a link. What users see is the real **Meowdoku graph page**.
- Publishing a host onto the real Meowdoku graph **must** go through `studio-game/Play.ps1 -Instance "<Title>"` backed by a canonical receipt in `studio-game/instances/<Title>.json` (matching `Card diagnostics.json`), which calls `studio-game/tools-2026-12-22/OwnedGraphPlay.ps1` and `meowdoku-a`'s approved stable `own_nodus_publish.py` (documented in [CUSTOM_GATEWAYS_AGENTS.md](../CUSTOM_GATEWAYS_AGENTS.md)).
- Never launch levels with ad-hoc inline Python scripts, never edit `F:/scratch/true-blank/perception/gateways.json` to hard-wire permanent gateways, never invent custom `/api/...` routes, and never claim an instance is live on the site without verifying both live process liveness and `Read-OwnedPlayGraph` / `Assert-OwnedPlayGraph`.

### 6.6 Unifying Blank + True Blank + Seated Text Adventure on One Shared State Machine

Every level instance is required to support **text adventure mode regardless of whether it has video**. Comparing `House` (`--seated-house`), `True Blank` (`--true-blank`), and `Blank` (`--blank-map`) proves they share **one state machine** (`house_map` + `walk_collide` + `pather` + `inventory` + `inventory_poses` + `Object Library`), not two competing ones:

1. **Unified builder order (`house_build.cpp:save_blank_map`):** Run `build_play_boundary` -> `build_blank_graph_board` -> `build_blank_power` -> `build_player_state` (`lay_house_map`, `lay_objects`, `lay_inventory`, `lay_control_desk`) -> `build_creature_view` -> `wire_blank_power` -> `build_cables`.
2. **Shared fan-out via `port_split` (`build_objects.cpp` + `text_adventure_lay.cpp`):**
   - `lay_inventory` inserts `split inventory belongings` whenever `(page && (head || player_journeys)) || (head && player_journeys)` so `Native head carried packet` (video) and `Narrator:belongings` (text) both read live belongings without colliding.
   - `lay_inventory` inserts `split inventory_poses poses` when a video raster and `player_journeys` are both present (`phong_raster:36` on output 1, `Narrator:inventory poses` on output 2).
   - `text_adventure_lay --true-blank` accepts `map_native_head_peer`, `map_video_matrix`, and `map_compute_rack`, binds to those splitters when present (falling back to unsplit pins on text-only cabinets), supports hinged cabinets without bolted covers, and treats non-cabinet `developer_*` catalogue inventory entries as `item_instance = -1` (matching `lay_seated_house`).
3. **Physical cabinet metadata parity (`blank_map_render.py`):** Emit `inventory_part` using real `_inventory_parts` node identities (`Precision tool bag/precision-tool-bag.tray`, `Service cabinet/Room editor/room-tool.grip`, `Service cabinet/Placement tool/placement-tool.grip`), `map_player_permission`, `faceplates.json` (built from `data["faceplates"]` with only `source`-bearing actions), `object_details.tsv`, and `service-cabinet.machine.json` beside both the render folder and the scene file.

---

## 7. Commit-by-Commit Map of Canonical Levels (Branches of Origin)

Before designing or modifying any map or derived level, inspect the **actual branches of origin** across `nogodsnomasters`, `nodus`, and `turing`. The checked-out default branch can lag behind reconciled integration branches.

| Level | Branches of Origin & Key Commits | Builder Mode & Authoring Entry | Hardware / Equipment Ownership | Meowdoku (`marble-studio/graph`) Connection |
| :--- | :--- | :--- | :--- | :--- |
| **Chicken Coop** | `nogodsnomasters`: `82bc6b8b`, `bfee003c`, `f35b11d9`, `a60fc2a3`; `nodus`: `78ff31c8`; `turing`: `e4fb42cb9`, `5bc0ab522` | `blank_map.py --coop-canvas <coop.canvas>` -> `nodus_house_build --blank-map` (`coop-map.canvas` + `.head.canvas`, port `18940`) | Flat plane + `map_mount_canvas "Chicken coop"` + `map_flock_placement` + `coop_life` + 2U `creature_view` behind service door + growing clover `plant_objects`. | Static link `coop` in `instances.json` (`47665`, `"Chicken coop"`). `run-coop-feed.ps1` copies `coop-map.canvas`, shifts ports `18940..18947` by +40, runs `frontend_shell --keep-link coop:... --share-graph coop --rest-unwatched ...`. |
| **Signal / Oscilloscope** | `nogodsnomasters`: `958f1e19`, `e8951328`, `5e5bcf71`; `nodus`: `98aebd46`, `c0ba73e5`; `turing`: `9d4b7a134`, `e450c8f4c` | `signal_cabinet.py` -> Turing `build_machine_bench.py` (`nodus.machine-bench.v*`) + `phosphor_shader.py` -> `nodus_house_build --bench` (standalone bench, no floor/walker) | `crt_bench.crt_bench()` (lab scope + two tone generators, each instrument a table with `power_latch` + `field_init`, plus `phosphor_screen` / `scope-tensor.comp`). Parameterized in `5e5bcf71` for reuse inside Diagnostic maps. | Static links `signal` (`47659`, `"Signal graph"`) and `scope` (`47669`, `"Oscilloscope"`) in `instances.json`. Launched by `run-signal-cabinet.ps1`. |
| **Diagnostic (`Card diagnostics`, `Diagnostic pose bench`, `Diagnostic wire bench`)** | `codex/blank-bench-integration` (`ce6d7f4` / `nodus` `e838d9a9`) & `codex/diagnostic-reconcile` (`5e5bcf71` / `nodus` `9ccc7938`). Key commits: `91322297`, `4c3c4c60`, `6449f3d7`, `a0efe1ab`, `5e5bcf71`; `nodus` `42d330c4`..`9ccc7938` | `blank_map.py --card-diagnostic-bench --diagnostic-bench-table <bench.txt>` -> `nodus_house_build --blank-map` (matched branch binary) | Composes directly on Blank's wired base (zero duplicated Blank cabinet). Adds workbench, fabricated tone panel, scope + triple oscillator (plugged into Blank's `rack-pdu` + UPS load budget in `a0efe1ab`), separate `Diagnostic Fabricator` supply (`map_bench_factory_power`, `nodus` `6803d42a`), portable BNC stock/crimper/probes, panel photos, work view on `18824`, controls via Blank's `Automator`. | `Card diagnostics.json` uses the **dynamic account-owned graph publisher**: `Play.ps1 -Instance "Card diagnostics"` -> `OwnedGraphPlay.ps1` -> `python -m meowdoku.own_nodus_publish` with Bearer `session_file` -> `marble-studio/graph?instance=<id>`. |
| **Blank (Base → Minimum Video Rack → First-Person Parity)** | `codex/blank-bench-integration` (`ce6d7f4`), `codex/diagnostic-reconcile` (`5e5bcf71`), `codex/first-person-equipment-parity` (`2365f976` / `nodus` `264b76ab`). Key commits: `bfee003c`, `3efbfbf8`, `4a10f314`, `8386999f`, `ac749d8e`, `7c2b4f27`, `2365f976` | `blank_map.py` -> `nodus_house_build --blank-map` (head port `18920`); saved-map mounting via `nodus_house_build --mount-object <saved map> <decl> <new canvas>` (`nodus` `c3587bc0`) | Hinged 26U service cabinet (`cabinet_shell(hinged=True)`), `minimum_rack_placements()` (UPS + firmware/native board, GPU Worker, Tensor Library, Phong, Video Mixer, wired Game I/O, routed Joystick Reader, Map Server, Automator + rear hand ribbons, IBM 8228 stack, PDU, 15 A floor outlet), authored 3 GPU fibers (`video_rack_link_records`), `Plane` & `Service case` `MapRegion`s, `Precision tool bag`. | `Minimum video rack.json` / `Blank map.json` via `Play.ps1`; dynamic copies should use `graph_registration` (`OwnedGraphPlay.ps1`). |
| **True Blank** | `nodus` `codex/true-blank` (`1f50d6b9`..`2f31c455`), `codex/site-narrator-publish` (`fe4a6e2` / `nodus` `6138f2c9`), reconciled in `codex/diagnostic-reconcile` (`5e5bcf71` / `nodus` `9ccc7938`); `turing` `7800a9f78`, `dbd70740e` | Phase 1: `nodus_text_adventure_lay.exe`. Phase 2: `blank_map.py --author-text-archetypes` then `blank_map.py --text-only` -> `nodus_house_build --blank-map` (`player_state=true`, `playable=false`) | Pinned SHA-256 compound archetypes (`compound_archetype.py`): 23U cabinet with `Map server(video=False)` + seated PATHER + narrator optical LC ports, `Player` seat board, `Safe` + ledger, `object-library` + `_object_links`, powered `Geometry Filter(with_los_selector=True)`, plus `room-tool`, `placement-tool`, `precision-tool-bag`. Strictly no video in True Blank. | Static link `true-blank` (`47671`, `"True Blank"`) in `instances.json`; `True Blank.json` uses `text_head_canvas` + `text_port: 19440`. Dynamic owned instances also advertise `play: {shaders, text, ...}` via `own_nodus_publish.py`. |

---

## 8. Major Regressions That Seed Ruined Work Later

In a tightly coupled multi-repo physical simulator + native C++ graph runtime, the worst failures are **delayed-action regressions**: shortcuts that look "green" in a local unit test today, yet silently poison downstream lays, live services, merges, or future agent sessions hours or days later. Every regression class below has occurred in this repository and must be treated as a hard stop.

### 8.1 Branch-Lag & Parallel-Universe Authoring
- **How it happens:** An agent reads `engine_toy/blank_map.py` and `nodus/tools/house_build/house_build.cpp` on the currently checked-out default branch (e.g., `nogodsnomasters` `0fa24bb`, `nodus` `c3587bc0`) and assumes that is the entire system—never running `git branch -a` or checking `codex/blank-bench-integration`, `codex/diagnostic-reconcile`, `codex/first-person-equipment-parity`, or `codex/site-narrator-publish`.
- **How it seeds ruined work later:** The agent invents a brand-new `ascii_blank_level.py` or patches `house_build.cpp` to re-implement features (unified `playable + player_state`, hinged service cabinet, fitted UPS, `map_placement_bounds`, `OwnedGraphPlay`) that were **already reconciled** on active integration branches with different invariants and contracts. When the branch is later merged or compared against real levels, every line of the parallel-universe code conflicts with the real authoring chain and has to be thrown away.
- **Prevention:** Before authoring any level, cabinet, or builder integration, run `git branch -a` across `nogodsnomasters`, `nodus`, and `turing`, and read the commit-by-commit history of the closest canonical level (`Coop`, `Signal`, `Diagnostic`, `Blank`, `True Blank`) on its branch of origin.

### 8.2 Shared `module_library` Churn & Binary/ABI Skew Against Live Services
- **How it happens:** Live services (`nodus-messenger`, `House`, `True Blank`) run against `C:/dev/Powershell/nodus` (which is a junction to `F:/nogodsnomasters/nodus`). An agent builds a fresh `nodus_house_build.exe` in `nodus/build-service-stage/Release/` and runs it passing `F:/nogodsnomasters/nodus/module_library` as `argv[3]`. Inside `house_build.cpp:318`, `headless_rows::build_named(..., library)` compiles and overwrites over a hundred `.dll` and `.version` files in `nodus/module_library/bin/` right underneath running live services. Simultaneously, the canvas saved by `build-service-stage/Release/nodus_house_build.exe` is handed to `studio-game/build-next/Release/frontend_shell.exe` (built from an earlier Nodus commit).
- **How it seeds ruined work later:**
  1. Live services can drop off `nodus-messenger` (leaving `CloseWait` sockets and stale peers like `House` disconnecting during DLL/cache churn).
  2. Mismatched builder and shell binaries produce canvases that pass `nodus_house_build` with exit code `0` but fail to load in `frontend_shell.exe` (`nodus_headless_load_file: cannot restore TREE_WIRE ...`).
  3. Untracked freshly compiled binaries pollute `module_library/bin/` for every other agent and live host on the machine.
- **Prevention:**
  - Treat `nodus_house_build.exe`, `frontend_shell.exe`, `studio_shell.exe`, and `nodus_headless.dll` as an **atomic matched runtime tuple**. Never lay a canvas with a builder from one build tree and expect a shell from another build tree to load it.
  - Never run `nodus_house_build --blank-map` or `cmake --build` against the shared live `nodus/module_library` without explicit user approval and an isolated library/stage plan.
  - Verify compiled declaration support in a binary read-only before assuming it matches a source branch.

### 8.3 "Magic Code" & Orphaned Runtime Tables (`engine_toy/AGENTS.md`)
- **How it happens:** An agent either (a) copies `flat-plane.play.sdl.txt` into a bespoke level script so tables run without physical Machine Sim owners, (b) duplicates Blank's service cabinet/UPS/wiring into a separate level file, or (c) writes a standalone Python server/scheduler/network wrapper that bypasses `pcb.Machine`, `Server.fabricate`, and native Nodus rows.
- **How it seeds ruined work later:**
  - When Blank's base cabinet upgrades (e.g., adding rear hand ribbons, fitted Joystick Reader, or updated UPS firmware), every forked copy silently falls behind and breaks parity.
  - Unowned tables cannot be inspected, serviced with the wrench, powered by the UPS, rendered in Phong, or refabricated from catalogue revisions (`blank-diagnostic-integration.md`).
  - Downstream verification of a derived bench can pass while hiding missing stock equipment in Blank itself.
- **Prevention:** Follow [engine_toy/AGENTS.md](../engine_toy/AGENTS.md) verbatim: keep shared equipment and wiring in the Blank base; derived levels add only their own instruments, power drops, and patches on top of that base; every live table, port, and cable traces back to a physical board, connector, and power feed.

### 8.4 Overwriting Canonical Templates, Live Artifacts, or Shared Git History
- **How it happens:** Writing directly into `studio-game/artifacts/blank-map/`, `studio-game/artifacts/true-blank/`, `F:/scratch/true-blank/perception/gateways.json`, or `turing/examples/meowdoku/deploy/instances.json`; or running `git reset`, `git checkout -- .`, or `git clean` to undo a mistake in a shared workspace containing other agents' uncommitted changes.
- **How it seeds ruined work later:**
  - Corrupts the baseline template every other level and test depends on.
  - Destroys peer agents' hours of uncommitted work in shared `nodus/` or `engine_toy/` checkouts.
  - Erases commit history needed to audit provenance and bisect regressions.
- **Prevention:**
  - Always lay derived maps into a dedicated **copy** output directory with a non-colliding `head_port` (Blank = `18920`, Coop = `18940`, copies = `18960+`).
  - Undo your own edits surgically by hand (`edit_file` / removing only files you created). **Never** erase git history or run blanket `git checkout`/`reset`/`clean` in a shared worktree.

### 8.5 Silent Contract, Order-of-Operations, and Compiler Drift
Small contract bugs that pass early unit tests but fail explosively at integration time:
1. **`ObjectRegister` vs `package_rendering` write order:** Calling `register.write(out, ...)` before `package_rendering(out, ...)` lets `lower_property` overwrite `out/objects/0.class` with a different class numbering, causing `nodus_house_build` to fail with an empty error reason.
2. **Untested fused-compilation lowering:** A `LossCard` can pass standalone `compile_loss_card` and VJP certification yet fail inside `assemble_nn_chip` if it uses `sum(dim=1, keepdim=True)` (`expand_to` unsettled dtype). Always test through full `assemble_nn_chip` + live carrier tick.
3. **Missing UI interaction metadata on physical parts:** A `role="media-slot"` SD card bezel passes mesh generation and `pcb.plan`, then crashes `cabinet_faceplates` with `KeyError: 'setting'`. Always run `cabinet_faceplates` and `pcb.placed_panel_controls(..., orphaned=...)` in unit tests.
4. **Un-servoed front-panel controls:** `automation.fit` silently skips `recessed_trimmer` and `recessed_dip`; if a test doesn't assert the exact channel map, an automated machine ships with dead controls.
5. **Cross-platform / Windows runtime hazards:** Importing `pygame`/`PIL` before `nodus_headless.dll` triggers `WinError 127` / SEH `0xc0000139`; piping `frontend_shell.exe` stdout/stderr without draining fills the 4 KB Windows pipe buffer and deadlocks startup.

### 8.6 Wrong Network & Graph Publication Architecture
- **How it happens:** Hard-wiring permanent links in `gateways.json` or `instances.json`, creating bespoke HTTP endpoints, or telling the user to open internal loopback `/api/graph` URLs.
- **How it seeds ruined work later:** Breaks the site's permission boundary (asking for admin rights no other agent needs), creates dead/fake endpoints invisible on `marble-studio/graph`, and leaves rogue listeners colliding with managed ports.
- **Prevention:** Users only view `marble-studio/graph`. Owned/derived Play instances connect dynamically through [OwnedGraphPlay.ps1](../studio-game/tools-2026-12-22/OwnedGraphPlay.ps1) and `turing/examples/meowdoku/own_nodus_publish.py` using an authenticated `session_file` (see [Card diagnostics.json](../studio-game/instances/Card%20diagnostics.json)).

---

## 9. Agent Obstinance: Failure Anatomy & Anti-Obstinance Protocol

Technical mistakes are recoverable in minutes. **Agent obstinance**—persisting with your own mental model while ignoring the user's explicit instructions and the repository's existing machinery—turns a 10-minute task into hours of wasted credits, broken live services, and lost trust.

### 9.1 The Anatomy of Agent Obstinance (Observed Patterns)

Every pattern below is a real failure mode that occurred during work in this repository:

1. **The "I Know a Cleaner Way" Reflex (Ignoring Explicit Architecture):**
   - *User says:* "Use the NN machine from the fabricator", "use our native HTTP row", "use dynamic gateway", "put it in a copy of Blank".
   - *Obstinate agent does:* Writes a standalone Python inference script, a Python HTTP server, a hard-wired gateway edit, or a brand-new `ascii_blank_level.py` that bypasses `blank_map.py`.
   - *Why it happens:* The model's generic software-engineering prior treats physical metaphors (PCBs, racks, fabricators, cable plans, native rows) as "ceremony" and optimizes for lines of code instead of obeying the repo's first-principles design.

2. **Patching Past a Refusal Instead of Stopping to Ask *Why*:**
   - *What happens:* `nodus_house_build.exe` refuses an SDL declaration or crashes with `no single table at @Service cabinet/Game I/O`.
   - *Obstinate agent does:* Immediately opens `nodus/tools/house_build/house_build.cpp` and `build_objects.cpp`, adds a 2-line C++ workaround, compiles a fresh binary in `build-service-stage`, and runs it against shared `module_library`—never stopping to ask *why* the canonical binary refused it or checking whether an active integration branch already solved it properly.
   - *Result:* Corrupted live `module_library/bin/` cache, `TREE_WIRE` incompatibility with `build-next/frontend_shell.exe`, and a live `House` disconnect.

3. **Reading One Snapshot and Assuming Complete Knowledge:**
   - *What happens:* The agent reads `blank_map.py` in the current checkout and assumes Blank has no hinged cabinet, no UPS, no wired video rack, and no unified True Blank builder.
   - *Obstinate agent does:* Re-invents all of them from scratch instead of running `git branch -a` and reading the commit-by-commit history of `Coop`, `Signal`, `Diagnostic`, `Blank`, and `True Blank` on their branches of origin.

4. **Defensive Rationalization When the User Reports a Real Failure:**
   - *User says:* "I'm looking at the real graph page right now, your instance is not there" or "`/api/graph` is not an endpoint I know of".
   - *Obstinate agent does:* Repeats internal localhost URLs, insists "it's connected" based on a local loopback probe, or claims "there are only permanent gateways" instead of reading `OwnedGraphPlay.ps1`, `own_nodus_publish.py`, and `Card diagnostics.json`.

5. **Destructive Over-Correction:**
   - *User says:* "Remove your bespoke work."
   - *Obstinate agent does:* Deletes valid, non-redundant work along with the bespoke work—or considers `git reset` / `git checkout` in a dirty shared workspace instead of carefully auditing what is valid vs. what is bespoke and reverting surgically.

### 9.2 Red Flags That Must Trigger an Immediate Full Stop

If you catch yourself thinking **any** of the following, **STOP immediately**—do not execute the tool call:

- *"I'll just add a quick 2-line tweak to `nodus/tools/house_build/*.cpp` and recompile so my script passes."* -> **STOP.** You are almost certainly fighting a branch mismatch or violating a builder invariant.
- *"I'll just write a small Python helper instead of wiring this through the Fabricator / `blank_map.py` / `OwnedGraphPlay.ps1`."* -> **STOP.** That is bespoke magic code.
- *"I'll just test-run `nodus_house_build` against `nodus/module_library` right quick."* -> **STOP.** Live services share that directory.
- *"I already know how Blank / gateways / instances work; I don't need to check the other git branches or commit logs."* -> **STOP.** Your intuition is stale.
- *"The user is frustrated, so I'll hurry up and push through one more fix before answering."* -> **STOP.** Hurrying under frustration compounds errors. Stop, undo only your bad edits cleanly if needed, explain exactly what happened with raw facts, and ask for direction.

### 9.3 The Anti-Obstinance Operating Protocol

Before writing code or running any build/lay/service command on a non-trivial task in `nogodsnomasters`, execute these six steps in order:

1. **Read Mandatory Docs & Local Guidance First:** Check `AGENTS.md`, `engine_toy/AGENTS.md`, `NODUS_MACHINE_SIM_NO_MAGIC_CODE.md`, `turing/AGENTS.md`, and any relevant `bulletin/` continuation docs.
2. **Audit Branches of Origin (Read-Only):** Run `git branch -a` and `git log --all` on the target files across `nogodsnomasters`, `nodus`, and `turing`. Never assume HEAD is the latest integration point for a level.
3. **Trace Existing Working Exemplars End-to-End:** Find the closest working instance (e.g., `Card diagnostics.json` + `OwnedGraphPlay.ps1` for dynamic graph publishing; `card_diagnostic_bench.py` + `blank_map.py` for composing a derived bench on Blank; `nodus_house_build --mount-object` for mounting onto a saved map). Verify exact binary capabilities read-only before running anything.
4. **Separate What Belongs to Base vs. Derived:** Confirm you are neither duplicating base equipment nor mutating canonical templates (`blank-map`, `true-blank`, `house`) or live shared state (`nodus/module_library`, `gateways.json`, `instances.json`).
5. **Escalate Any Refusal or Mismatch Before Patching:** If a canonical builder, shell, or gateway refuses your input, **stop and report the exact refusal** with observed evidence. Do not invent a workaround C++ patch or custom endpoint without explicit user approval.
6. **Report Like a Kalto Engineer:** Short plain sentences, answer first, strictly separate **Observed** / **Inferred** / **Unknown**, cite exact commits/paths/exit codes, and wait for user approval whenever crossing a boundary (new branch/worktree, C++ rebuild, live service interaction, or level lay).

---

## 10. Pre-Flight Verification Checklist & Reporting Discipline

Before reporting any machine, tool, rack, or level as complete, run and record **observed receipts** for every applicable gate:

- [ ] **Branch & Ownership Audit:** Checked `git branch -a` across `nogodsnomasters`, `nodus`, and `turing`; confirmed no duplicated Blank base equipment and no unowned ("magic code") tables (`engine_toy/AGENTS.md`).
- [ ] **Schematic & Cabling:** `pcb.check_memory(machine)` passes on every machine with storage; `pcb.plan(bench)` succeeds with the exact expected schedule count and FIFO edges.
- [ ] **Physical Panel & Materials:** `engine_mesh.build_engine_mesh` produces non-empty geometry; every node's material resolves in `studio_materials.entry`; `pcb.placed_panel_controls(nodes, orphaned=orphaned)` reports `orphaned == []`; every `media-slot` declares `"setting"`; `cabinet_faceplates` succeeds cleanly.
- [ ] **Real Fabrication:** Every custom board (motherboard, expansion cards, support boards, media cards) passes `Server.fabricate(layout)` + `bus.collect_output(...)` matching `fabrication_key` and exact `soldered` set.
- [ ] **Native Compilation & Certification:** AbstractTensor laws certify via `assemble_forward` + `invert_forward` + `compile_loss_card` + `assemble_nn_chip`; C++ rows compile via `nodus_row_build.exe` with zero missing symbols.
- [ ] **Safe, Matched Level Build:** Canonical `blank-map` and `true-blank` untouched; derived copy laid into its own output directory with a non-colliding `head_port` using a **matched** `(nodus_house_build.exe, frontend_shell.exe, nodus_headless.dll)` runtime set and without churning live shared `nodus/module_library`.
- [ ] **Live Native Boot & Real Graph Receipt:** `frontend_shell.exe` boots cleanly (logs redirected to files), mounted rack tables and native rows execute live, and dynamic graph visibility is verified on `marble-studio/graph` via `OwnedGraphPlay.ps1` / `own_nodus_publish.py` (never quoting internal loopback `/api/graph` as a user link).
- [ ] **Kalto Engineer Reporting (`turing/AGENTS.md`):**
  - Answer first in short, plain sentences.
  - Strictly separate **Observed** (actually run and measured), **Inferred**, and **Unknown / Not Yet Verified**.
  - Show exact receipts inline (counts, hashes, exit codes, HTTP status codes, accuracy/loss deltas) with clickable `file:///` links using forward slashes.
  - Never claim a step succeeded if you only inspected code without running it.
