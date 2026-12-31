# Rigid-Body & Creature Simulation Arena — Blank Union Composite Level Report (2026-12-31)

## Status Summary (Exact `HOW_LEVELS_WORK.md` Lifecycle Words)

| Deliverable | Branch / Worktree | Verified Status |
|---|---|---|
| 6 compiled Turing LLVM laws (`rig_supervisor`, `rig_local_geometry`, `rig_nn_policy`, `rig_linkage`, `rig_mains`, `rig_displays`) | `codex/creature-sim-level` (`F:/scratch/creature-arena/level`, off `claude/holodeck-level` `6644616`) | **Compiled** (`nodus-row-tool-product.receipt` in `level-out/products/`) |
| 7 Fabricator-built boards (`timing-card` + 6 rack units) | `codex/creature-sim-level` | **Fabricated** (all 7 passed House Fabricator with exact `fab_revision` match; `unrun() == []`) |
| `rigid-body-arena.canvas` & `rigid-body-arena.head.canvas` (Blank Union Template + `--room rigid_body_room 0 0 -4`) | `codex/creature-sim-level` + `codex/creature-sim-nodus` | **Laid** (`21.1 MB` / `36.2 KB`, `0 DOUBLED` in `build.log`, `[]` in `automation-inspection.json`) |
| Live execution under `frontend_shell.exe --offscreen --rate 60 --serve-graph 19165` | `F:/scratch/creature-arena/level-out/arena-union/` | **Running** (all 7/7 `Rig *` tables live-ticking at `0` faults; live poses & mesh updates verified over fibers) |
| HAVP v4 `avatar_projector` (physics poses + live `MeshUpdate` + closed-loop feedback) & `build_chips.cpp` directive | `codex/creature-sim-nodus` (`F:/scratch/creature-arena/nodus-level`, off `claude/holodeck-machines` `7cfb0641`) | **Built & tested** (`avatar_projector_physics_test` passed, `field_tensors_test` passed, `nodus_house_build.exe` built) |
| Spherical hostile-environment drone (`hostile-drone`, `avatar_drone.py` + `avatar_card.py` `BODIES["drone"]`) | `codex/creature-sim-level` + `tools/phong_still.cpp` on `codex/creature-sim-nodus` | **Verified & rendered** (60 parts, 10 6-DOF thrusters, 9 revolute grasper joints, rear 8-contact avatar port; rendered via native OpenGL 4.3 `phong_raster_draw_one`) |
| Meowdoku registration (`instances.json` / `Play.ps1`) | Deferred | **Not yet connected** (intentionally left untouched until house/holodeck merge to default and user approval) |

## Architecture & Python Boundary Compliance

Per the strict architecture rule ("only Python allowed is the DT system LLVM handler"):

- **Compiled Turing LLVM rows (6 native DLL products):**
  - `rig_mains`: real 5-breaker mains distribution plugged into floor outlet (`branch_v`, `rig_a`, `leg_volts`, thermal trip).
  - `rig_linkage`: Machine Sim 5-body 4-bar + hydraulic shove linkage kinematics (`link_poses` -> `field_poses`, `pressure_bar`, `stroke_mm`, `link_a`).
  - `rig_nn_policy`: certified native NN Machine residual policy (`own_thread=True`, `mode=3` free worker thread, `policy_action`, `value_est`, `nn_a`).
  - `rig_local_geometry`: local 3x3 heightfield + obstacle clearance over LC-simplex fibers (`local_geom`, `clear_x`).
  - `rig_supervisor`: bout sequencer + rack & walk-up pedestal buttons (`shove_cmd`, `reset_cmd`, `nn_on`, `bout`, `shove_lamp`).
  - `rig_displays`: passive 7-segment & lamp driver (`field_poses`) powered by each unit's live rail voltage.
- **Only Python chip (`rigid_body_dt.py` — `chip.rig-dt-system.dt_step`):**
  - Implements Turing's `STController` (`step_with_dt_control_used`) launching the 11 pre-compiled cached native LLVM creature kernels (`live.Herd([])` -> `motion, choose, feel, bearing, share, owe, masses, drives, touch, contact, settle` in `F:\Temp\alber\creature_native`).
  - Emits `body_state` (16 `f64`), `body_poses` (12x16 `f64` across all 12 `avatar_body.REGIONS` -> `field_poses` -> `walk_collide`), `tether_mesh` (96x6 `f64` live deformable tendon/tether ribbon -> `field_mesh` -> `phong_raster` port 28), `dt_ms`, `upright_pct`, and `dt_a`.
  - Runs on the canvas clock (`own_thread=False`), matching `holodeck_machines.py`'s Python-row convention (`HYDRAULICS`, `PLACE`), since Nodus free-mode worker threads (`mode=3`) do not schedule `python: true` tables.

## Live Verification Evidence (`rigid-body-arena.canvas`)

Verified via `frontend_shell.exe --canvas rigid-body-arena.canvas --offscreen --rate 60 --serve-graph 19165`:

- **Build checks:** `DOUBLED count: 0` in `build.log`; `automation-inspection.json` = `[]`; `unrun()` = `[]`.
- **Table execution (Canvas 16, 84 ticks, 0 Python/DT faults):**
  - `Rig mains` (`mode=-1`): `84 runs`, `0.0064 s`
  - `Rig linkage` (`mode=-1`): `84 runs`, `0.0035 s`
  - `Rig dt system` (`mode=-1`): `84 runs`, `0.6856 s` (~8.1 ms/tick)
  - `Rig nn policy` (`mode=3`): `84 runs`, `0.0051 s`
  - `Rig local geometry` (`mode=-1`): `84 runs`, `0.0032 s`
  - `Rig supervisor` (`mode=-1`): `84 runs`, `0.0032 s`
  - `Rig displays` (`mode=-1`): `84 runs`, `0.0174 s`
  - `Rig rack strip` (`mode=-1`): `84 runs`, `0.0002 s`
- **Observed live fiber traffic out of `Rig dt system`:**
  - `-> Rig mains` (`dt_a`): `69 msgs / 552 B`
  - `-> Rig local geometry` & `Rig nn policy` (`body_state`): `69 msgs / 8,832 B`
  - `-> Rig displays` (`dt_ms`, `upright_pct`): `69 msgs x 2 / 552 B` each
  - `-> walk_collide` (`poses_out`, 12 articulated body regions): `828 msgs / 119,232 B`
  - `-> phong_raster` port 28 (`tether_mesh_update`): `69 msgs / 160,080 B`

## Native C++ Changes (`codex/creature-sim-nodus`)

- `module_library/source/tools/house/avatar_projector.h` & `.cpp` (**HAVP v4**, backwards-compatible with v1–v3):
  - Pin 4 (`physics poses` in, `F64` tensor) -> Pin 6 (`physics edits` out, `WalkEdit` poses).
  - Pin 5 (`physics mesh` in, `U8` `MeshUpdate` or `F64` `[V, 6]` pos+normal) -> Pin 7 (`mesh out`, `U8` `MeshUpdate` -> `phong_raster` port 28).
  - Pin 8 (`physics feedback` out, `F64[8]` closed-loop walker receipt back to physics handler).
- `tools/house_build/build_chips.cpp`: added `avatar_projector <mesh_first> <mesh_vertices> <pose0> ...` program directive.
- `tests/avatar_projector_physics_test.cpp`: passes (`avatar projector physics loop: passed`).
- `tools/phong_still.cpp`: native OpenGL 4.3 headless still renderer calling `studio::machines::phong_raster_draw_one` + `exposed_bytes`.

## Spherical Hostile-Environment Drone (`avatar_drone.py`)

- Registered as `BODIES["drone"]` in `engine_toy/avatar_card.py` (`hostile-drone`, `R = 0.21 m`, `EYES = 1.45 m`).
- Features armored upper stainless / matte-black lower sphere, recessed forward wide-optic dome + twin red sensor LEDs, exact rear `-Z` 8-contact gold avatar umbilical port + blue locking collar (`button_socket_press`), rear thruster-board mounting bay, 10 6-DOF thruster nozzles (`thruster_axis`, `thruster_arm_m`), `FLIGHT_CONTROLS` (`W/S`, `A/D`, `E/Space`, `Q/C`, `Z/X`, `F`), and twin thin articulated metal graspers (9 revolute `part_motion` joints).
- Rendered cleanly via `phong_still.exe` against the live Marble Studio shaders (`studio.vert.glsl` / `studio.frag.glsl`) and house PBR tables.

## Next / Deferred Follow-Ups

1. Wire `Play.ps1 -Instance "Rigid Body Arena"` and Meowdoku link entry (`turing/examples/meowdoku/deploy/instances.json`) once house retrofit + holodeck merge to default and you approve the registration.
2. Integrate the thruster control board from the user's `Alpha` folder onto `avatar_drone`'s rear `thruster_board_bay` once the `Alpha` path is provided.
3. Optional: add an `avatar_projector` live-mesh/pose closed loop directly inside `rigid_body_room` once `avatar_card` is enabled on the arena's player body.
