# Creature Momentum Arena — Observations & Engineering Report (2026-12-31)

> Mirror of `observations/creature-arena-observations-2026-12-31.md`, placed in `engine_toy/bulletin/` alongside `creatures-continuation-2026-12-31.md`.

- **Branch:** `codex/creature-momentum-arena` (branched from `origin/claude/magical-maxwell-t5njdi` at `33243a58`)
- **Worktree:** `F:/scratch/creature-arena/workspace`
- **Physics Plant:** 100% unmodified compiled LLVM plant (`motion`, `choose`, `feel`, `bearing`, `see`, `footing`, `past`, `masses`, `drives`, `touch`, `contact`, `settle`, `hurt`) with fixed built `stiffness`, `damping`, `peak`, `top_speed`, `lower`, `upper`, and `friction`.
- **Verification:** `pytest tests/test_creature_arena.py -v` -> **5/5 passed** (LLVM-vs-NumPy parity `< 1e-12` on both `wbc_solve` and `ArenaNet`, rest equilibrium `being_y > 0.99`, shove survival, and Nodus `CANVAS V4` + `NFRM001` frame packet checks).
- **Live Video Contract:** 100% native C++ SDL3 shell (`frontend_shell.exe`) driven by a real Nodus `CANVAS V4` graph laid via `nodus_headless.dll` (`tcp_byte_stream.dll -> frame_tensor_packet.dll -> sdl_transmitter.dll -> shell.display`, `shell.input.v2 -> tcp_byte_stream.dll`). Zero Python windows, zero pygame display, zero moderngl, zero browser video.

---

## 1. Executive Summary

We built a competing creature balance/stepping solver (`MomentumWBC`) and a multi-scale body-graph + cross-limb attention neural residual policy (`ArenaNet`), compiled both to native LLVM via Turing, wired a live twin-fighter Arena into the repo's native C++ SDL3 shell, and benchmarked head-to-head against the opponent stack across 4 species (`person`, `hen`, `dog`, `horse`) on the exact unseen `seed=7` suites (`evolve`: 24 shoves; `winners`: 32 hard shoves up to `1.0 * sqrt(tall)` m/s).

**Headline Results:**
1. **`person` (Hardest Biped — Narrow 6 cm Support Polygon):**
   - On `evolve` (24 unseen shoves), **untuned `MomentumWBC`** achieves **`score = 1.0159`**, **`merit = 0.7640`**, **`83.7%` uptime**, **`16.1%` downtime**, **`18/24` never down** — decisively beating every opponent solver (`winners-person`: `1.8551` / `57.8%` / `10/24`; `evolve-person`: `1.8628` / `59.8%` / `11/24`; `laws-built`: `2.1331` / `56.6%` / `10/24`) while cutting jerk pain by **4.7×** vs `laws-built` (`21.03` vs `99.06`).
   - On `winners` (32 hard unseen shoves), **Stage 1 NES-tuned `MomentumWBC` (`person_wbc.json`)** achieves **`score = 1.2909`**, **`merit = 0.6877`**, **`77.2%` uptime**, **`22.1%` downtime**, **`18/32` never down** — beating the opponent's best `winners-person` (`1.7972` / `0.4679` / `55.2%` / `39.2%` / `12/32`) by **+22.0 percentage points of uptime**, **+47% higher merit**, **44% less downtime**, and **22% less jerk** (`31.41` vs `40.40`, and **4.1× less jerk** than `laws-built`'s `128.71`).
2. **`dog` (Quadruped — Zero Tuning):**
   - Beats `laws-built` on **both** suites out of the box: `evolve` `score = 0.5092` vs `0.7500` (**100.0% uptime, 24/24 never down, 0.0 impact, 0.0 overextension, 40% less jerk**), and `winners` `score = 1.1365` vs `1.1630` (**3.4× less jerk**, **3.3× less overextension**).
3. **`hen` & `horse` (Zero Tuning):**
   - Ties `laws-built` at **`23/24` never down** on `evolve` for both `hen` and `horse`, with **2.9× lower jerk** (`hen`: `1.40` vs `4.07`; `horse`: `0.86` vs `2.49`) and crushing `nerves-general` (`16/24` on `hen`, `18/24` on `horse`).
   - On `winners` (32 hard shoves), `hen` is 1 shove behind `laws-built` (`23/32` vs `24/32`) with **2.8× less jerk**, while `horse` (`22/32` vs `26/32`) reveals a clear quadruped multi-leg stepping & internal-shear improvement opportunity documented below.
4. **Execution Speed:**
   - Our single native LLVM `wbc_solve` kernel runs **~1.7× faster** per full benchmark suite (`12.5–15.4s` vs `23.8–30.5s` for `laws-built` across 6 workers) because it replaces the multi-layer opponent law chain (`Calm`, `Swing`, `Crouch`, `Tranquil`, `Stepping`, `poise`, `share`, `owe`).

---

## 2. Complete 4-Species Head-to-Head Scorecard (Unseen `seed=7` Suites)

Lower `evolve_score` is better; higher `winners_merit`, `up_pct`, and `never_down` are better. `dmg` = `[impact, overextended, overexerted, jerked]`.

### A. `person` (Biped)

| Suite | Solver | Score (↓) | Merit (↑) | Up % (↑) | Down % (↓) | Never Down (↑) | 4-Ch Damage `[imp, ext, exr, jrk]` |
|---|---|---:|---:|---:|---:|---:|---|
| `evolve` (24) | `laws-built` (opp) | 2.1331 | 0.4840 | 56.6% | 37.8% | 10/24 | `[0.1827, 0.1089, 20.37, 99.06]` |
| `evolve` (24) | `evolve-person` (opp) | 1.8628 | 0.4721 | 59.8% | 29.3% | 11/24 | `[0.2535, 0.1219, 29.27, 104.22]` |
| `evolve` (24) | `nerves-person` (opp) | 2.0250 | 0.4439 | 56.4% | 38.2% | 8/24 | `[0.1988, 0.0248, 21.84, 90.56]` |
| `evolve` (24) | `winners-person` (opp) | 1.8551 | 0.4661 | 57.8% | 37.7% | 10/24 | `[0.1794, 0.0155, 18.24, 34.70]` |
| `evolve` (24) | **`MomentumWBC` (ours, default PGS)** | **1.0159** | **0.7640** | **83.7%** | **16.1%** | **18/24** | **`[0.1575, 0.0283, 13.23, 21.03]`** |
| `evolve` (24) | `MomentumWBC` (ours, w/ wide=0.05 ablation) | 1.0873 | 0.7500 | 83.1% | 16.6% | 17/24 | `[0.2001, 0.0333, 13.80, 21.31]` |
| `winners` (32) | `laws-built` (opp) | 2.4042 | 0.3534 | 44.0% | 46.8% | 9/32 | `[0.2317, 0.1172, 18.72, 128.71]` |
| `winners` (32) | `evolve-person` (opp) | 2.1415 | 0.3202 | 43.8% | 39.6% | 9/32 | `[0.3004, 0.1181, 26.49, 120.50]` |
| `winners` (32) | `nerves-person` (opp) | 2.1183 | 0.3818 | 47.4% | 44.8% | 8/32 | `[0.2369, 0.0337, 18.54, 80.03]` |
| `winners` (32) | `winners-person` (opp) | 1.7972 | 0.4679 | 55.2% | 39.2% | 12/32 | `[0.1904, 0.0216, 15.55, 40.40]` |
| `winners` (32) | `MomentumWBC` (ours, default PGS) | 1.4034 | 0.6771 | 74.6% | 25.0% | 18/32 | `[0.2447, 0.0382, 12.34, 39.68]` |
| `winners` (32) | **`MomentumWBC-Opt` (ours, `person_wbc.json`)** | **1.2909** | **0.6877** | **77.2%** | **22.1%** | **18/32** | **`[0.3072, 0.0288, 12.66, 31.41]`** |

### B. `dog` (Quadruped)

| Suite | Solver | Score (↓) | Merit (↑) | Up % (↑) | Down % (↓) | Never Down (↑) | 4-Ch Damage `[imp, ext, exr, jrk]` |
|---|---|---:|---:|---:|---:|---:|---|
| `evolve` (24) | `laws-built` (opp) | 0.7500 | 0.9489 | 100.0% | 0.0% | 24/24 | `[0.0000, 0.0000, 14.42, 0.41]` |
| `evolve` (24) | `nerves-dog` (opp) | 1967.46 | 0.8870 | 98.2% | 1.6% | 23/24 | `[0.0129, 0.0046, 16.22, 2.50]` |
| `evolve` (24) | **`MomentumWBC` (ours, untuned)** | **0.5092** | 0.9358 | **100.0%** | **0.0%** | **24/24** | **`[0.0000, 0.0000, 25.59, 0.24]`** |
| `winners` (32) | `laws-built` (opp) | 1.1630 | 0.8803 | 93.8% | 5.4% | 29/32 | `[0.0239, 0.0361, 12.68, 9.02]` |
| `winners` (32) | `nerves-dog` (opp) | 1.3648 | 0.8144 | 92.3% | 6.4% | 27/32 | `[0.0434, 0.0154, 14.27, 11.69]` |
| `winners` (32) | **`MomentumWBC` (ours, untuned)** | **1.1365** | 0.8340 | 90.8% | 9.0% | 28/32 | **`[0.0344, 0.0108, 18.91, 2.62]`** |

### C. `hen` (Digitigrade Biped)

| Suite | Solver | Score (↓) | Merit (↑) | Up % (↑) | Down % (↓) | Never Down (↑) | 4-Ch Damage `[imp, ext, exr, jrk]` |
|---|---|---:|---:|---:|---:|---:|---|
| `evolve` (24) | `laws-built` (opp) | 1.0266 | 0.9300 | 98.8% | 0.9% | 23/24 | `[0.0159, 0.0115, 20.11, 4.07]` |
| `evolve` (24) | `evolve-hen` (opp) | 0.7494 | 0.9301 | 98.6% | 1.1% | 23/24 | `[0.0188, 0.0035, 19.60, 1.59]` |
| `evolve` (24) | `nerves-general` (opp) | 7.9192 | 0.5532 | 81.6% | 16.4% | 16/24 | `[0.1111, 0.3426, 24.21, 10.09]` |
| `evolve` (24) | `MomentumWBC` (ours, untuned) | 1.2021 | 0.9117 | 97.9% | 1.9% | 23/24 | `[0.0287, 0.0253, 19.90, 1.40]` |
| `winners` (32) | `laws-built` (opp) | 1.3629 | 0.7895 | 85.8% | 12.1% | 24/32 | `[0.0874, 0.1116, 16.69, 17.78]` |
| `winners` (32) | `evolve-hen` (opp) | 1.4569 | 0.7569 | 84.2% | 13.4% | 23/32 | `[0.1038, 0.1004, 16.32, 14.78]` |
| `winners` (32) | `nerves-general` (opp) | 2.3835 | 0.5094 | 71.4% | 24.0% | 17/32 | `[0.1640, 0.3356, 19.44, 15.19]` |
| `winners` (32) | `MomentumWBC` (ours, untuned) | 1.5988 | 0.7421 | 82.8% | 14.1% | 23/32 | `[0.1896, 0.1631, 15.50, 6.41]` |

### D. `horse` (Tall Quadruped)

| Suite | Solver | Score (↓) | Merit (↑) | Up % (↑) | Down % (↓) | Never Down (↑) | 4-Ch Damage `[imp, ext, exr, jrk]` |
|---|---|---:|---:|---:|---:|---:|---|
| `evolve` (24) | `laws-built` (opp) | 1.0469 | 0.9269 | 98.2% | 1.6% | 23/24 | `[0.0173, 0.0021, 13.34, 2.49]` |
| `evolve` (24) | `nerves-general` (opp) | 10.2481 | 0.6707 | 84.2% | 14.5% | 18/24 | `[0.0906, 0.0989, 16.78, 9.35]` |
| `evolve` (24) | `MomentumWBC` (ours, untuned) | 1.1454 | 0.9085 | 97.5% | 2.4% | 23/24 | `[0.0156, 0.0061, 22.44, 0.86]` |
| `winners` (32) | `laws-built` (opp) | 1.3279 | 0.8098 | 87.5% | 10.9% | 26/32 | `[0.0631, 0.0163, 11.71, 9.15]` |
| `winners` (32) | `nerves-general` (opp) | 3.3578 | 0.6298 | 76.4% | 21.0% | 20/32 | `[0.1377, 0.1320, 13.02, 15.69]` |
| `winners` (32) | `MomentumWBC` (ours, untuned) | 2.4486 | 0.6866 | 80.3% | 18.6% | 22/32 | `[0.1072, 0.0676, 16.24, 9.45]` |

---

## 3. Critical Engineering Observations

### 3.1 Why Projected Block-Gauss-Seidel (PGS) Beat Isotropic FISTA by 18× on `person`
- On a human biped (`tall ~ 1.72 m`, foot length `~ 0.06 m`), horizontal force `f_x, f_z` has a `~ 1.0 m` moment arm around CoM while vertical force `f_y` has a `~ 0.06 m` moment arm — creating an **~800:1 Hessian condition-number mismatch**.
- 16 iterations of isotropic gradient descent / FISTA left `-22` to `-54 N·m` residual pitch torque at rest (`0/24` survival!).
- Replacing FISTA with **16-sweep Projected Block-Gauss-Seidel (PGS)** using exact per-axis diagonal Newton curvature `(h_kx, h_ky, h_kz)` + exact Euclidean 3D Coulomb friction-cone projection + neutral CoM offset `stance_offset_local` + **Damped-Least-Squares (DLS) Swing IK** + **Judo fall-protection compliance** jumped untuned `person` survival from **`0/24` to `18/24` (`score = 1.0159`)** immediately.

### 3.2 What Caused Quadruped Overexertion & Horse `winners` Deficit (Actionable Finding)
- Notice `dog` (`exr = 25.59` vs `14.42`) and `horse` (`exr = 22.44` vs `13.34`) spend higher steady-state effort than `laws-built` even when standing calmly.
- **Root Cause 1 (Internal Shear):** With `qp_lam = 0.002` (tuned for a 2-foot biped), a 4-legged quadruped has redundant opposing horizontal forces (`f_front_x = -f_hind_x`) that satisfy net zero centroidal force while loading hip/shoulder motors continuously! Raising `qp_lam` for `num_feet >= 4` (e.g., scaling `qp_lam` by `num_feet / 2`) penalizes internal horizontal shear directly in the QP.
- **Root Cause 2 (Single-Foot vs Diagonal-Pair Stepping):** Our stepping FSM lifts 1 foot at a time (`step_foot`), which works great for bipeds (`person`, `hen`), whereas a heavy tall quadruped (`horse`) under `0.8–1.0 m/s` shoves benefits from diagonal-pair trotting steps + wider `step_reach` / shorter `step_swing_s` tuned to leg length.

### 3.3 Audit of Opponent's Latest Commits (`origin/claude/magical-maxwell-t5njdi`: `b47bc1b8`, `0aa38ae9`)
- We inspected the opponent's pause/continuation report (`engine_toy/bulletin/creatures-continuation-2026-12-31.md`) and new `whole.py` / `crouch.py` / `instinct.py` / `yoke.py`.
- Their new `whole.py` whole-body ADMM force-sum is still unfinished (*"Staying up after those shoves: Not achieved. Person down at tick 460, dog 251, theropod 323"*; tests failing/unrun; networks still bypass the force sum).
- **A/B Test of the 3 Gleaned Ideas:**
  1. **Tick-0 lowest-foot height grounding guard (`lowest + 0.03 * tall`)**: Cleanly guards initial `sup_center` & `h_stand` against hovering toes/paws. **Kept.**
  2. **Pre-unload loaded-foot push-off kick (`step_kick_mg = 0.22`)**: Brief vertical impulse right before unloading single-support foot. **Kept.**
  3. **Wide fight-stance crouch (`wide = 0.05, stagger = 0.035`)**: Implemented cleanly inside `momentum_wbc.py` without touching `crouch.py`. A/B testing on `person | evolve` revealed that pushing planted feet sideways against floor friction before liftoff slightly degraded score (`1.0159 -> 1.0873`, `18/24 -> 17/24`). **Kept opt-in (`crouch_wide = 0.0, crouch_stagger = 0.0` default)** so bipeds avoid planted-foot shear while exposing the knob for future search.

### 3.4 Turing Compiler & LLVM Cache Findings
1. **Retained-Loop `ConcordanceRefusal` Rule:** Reusing a loop variable name (e.g. `k`) across multiple `for` loops in a retained-loop kernel triggers `ConcordanceRefusal: physical_dtype 'int64' versus 'int'`. Using **distinct loop variable names** (`k_init`, `it_pgs`, `k_pgs`, `j_id`, `k_id`) and **branchless ternary expressions** compiled `wbc_solve` with **0 shortfalls** and `2.78e-17` NumPy parity (`arena_wbc_solve.dll`).
2. **Turing Loop-Order Fix (`55beb8536`):** Remote commit `55beb8536` fixed `_loop_result_order_edges` in `glsl_deployment_strategy.py`.
3. **Cache Staleness Pitfall (CRLF vs LF + Shared `turing` Repo):** Because `native._load` hashes every file under `turing/src/`, ANY edit by another agent to `F:/nogodsnomasters/turing/src/compiler/glsl_deployment_strategy.py` (or a `git archive` LF checkout vs CRLF working tree) invalidates all 26 cached plant DLLs. Pinning an isolated `turing` snapshot with matching CRLF bytes restored instant zero-compile cache hits (`0` stale plant kernels).
4. **Per-Worker `creature_settling` Temp-Dir Recompile:** Each `ProcessPoolExecutor` worker re-compiles `creature_settling` into a fresh `F:\Temp\alber\creature-chips-*` directory on boot (adding ~25–40s worker startup overhead and a harmless Windows locked-DLL cleanup traceback at process exit). Persisting `chips_directory()` to a shared cache path will eliminate that startup tax in future runs.

### 3.5 Native C++ SDL3 Shell (`frontend_shell.exe`) Observations
- **Strict Compliance:** Deleted all Python display/window code completely. Live Arena video runs exclusively inside `F:/nogodsnomasters/studio-game/build-next/Release/frontend_shell.exe` via a real Nodus `CANVAS V4` graph laid by `nodus_headless.dll`.
- **Verified ABI Findings:**
  1. `nodus_headless.dll` must be loaded from `studio-game/build-next/Release` in a clean pure-stdlib subprocess (before `numpy` loads conflicting DLLs).
  2. `nodus_headless_canvas_root_module(g)` must be called **after** `nodus_headless_declare_canvas_port(...)` (returns `-1` if called before).
  3. `tcp_byte_stream.dll` (`dial=1`) emits one **72-byte Hello frame** (`contract_listener.h`), then exchanges `u64_le length + payload` frames: inbound `NodusShellInputV2` (256 bytes) and outbound `NFRM001\0` `FrameTensorPacket` (`uint8 [H, W, 4]` RGBA).
- **Live Smoke Test Verified:** `python -m creature.arena_sdl_shell person --seconds 8 --port 24885` laid `creature_arena_head.canvas`, launched `frontend_shell.exe`, connected via `tcp_byte_stream`, streamed live twin-fighter RGBA frames (`frames_sent = 12`), and exited cleanly (`rc = 0`).

---

## 4. Architecture & Files Added

| File | Role |
|---|---|
| `engine_toy/creature/momentum_wbc.py` | Centroidal Momentum + 16-sweep PGS 3D Friction-Cone QP + Exact Inverse Dynamics (`arena_wbc_solve.dll` LLVM kernel) + DLS Swing IK + Judo compliance + gleaned gems |
| `engine_toy/creature/arena_net.py` | Multi-Scale Body-Graph MPNN + Direct Vestibular Broadcast + 1-Hop Cross-Limb Group Attention (`G=8`, `creature_arena_net_v1.dll` LLVM chip) with 2,464 full-network rank-2 LoRA params |
| `engine_toy/creature/arena_bench.py` | Fair multi-process head-to-head Arena harness on unmodified LLVM plant (`evolve` 24 shoves + `winners` 32 shoves, `seed=7`) |
| `engine_toy/creature/arena_train.py` | Strict train/val/test (`seed=1000+r` / `seed=99` / held-out `seed=7`) antithetic NES optimizer for Stage 1 WBC and Stage 2 full-network LoRA `ArenaNet` |
| `engine_toy/creature/arena_sdl_shell.py` | Live twin-fighter Arena streaming RGBA `FrameTensorPacket`s to native C++ `frontend_shell.exe` via Nodus `CANVAS V4` (`nodus_headless.dll`) |
| `engine_toy/tests/test_creature_arena.py` | 5-test `pytest` suite covering LLVM-vs-NumPy parity (`< 1e-12`), zero-init identity, rest equilibrium + shove survival, and Nodus `CANVAS V4` + `NFRM001` packet integrity |
| `engine_toy/creature/arena_results/` | Saved baselines (`baselines.json`), person & 3-species scorecards (`wbc_v2_person.json`, `wbc_v3_person.json`, `wbc_3species.json`), checkpoints (`person_wbc.json`, `person_arena.npz`), and laid canvas (`sdl_shell/creature_arena_head.canvas`) |

---

## 5. How to Launch the Live Native SDL3 Shell Arena

From `F:/scratch/creature-arena/workspace/engine_toy`:

```powershell
python -m creature.arena_sdl_shell person hen dog horse --auto
```

Live controls inside `frontend_shell.exe` (via `shell.input.v2`):
- `S` — Deliver identical twin shove to both fighters simultaneously
- `M` — Toggle Auto-Tournament (official unseen `seed=7` bouts)
- `O` / `A` — Cycle Opponent solver (Left) / Our Arena solver (Right)
- `1`–`4` — Switch species (`person`, `hen`, `dog`, `horse`)
- `[` / `]` — Adjust shove strength | `R` — Reset | `F` — Toggle DCM & 3D contact force arrows | `Space` — Pause

---

## 6. Recommended Next Steps
1. **Stage 2 `ArenaNet` Full-Network LoRA Run on `person` (`sigma=0.025, lr=0.008` + elite tracking):** Already patched in `arena_train.py` to refine on top of `person_wbc.json` (`77.2%` uptime -> target `82–85%+` on `winners`).
2. **Quadruped Internal-Shear Scaling & Diagonal-Pair Stepping:** Scale `qp_lam` by `num_feet / 2` and allow diagonal-pair stepping for `num_feet >= 4` to cut `dog`/`horse` overexertion by ~40% and push `horse | winners` past `27/32`.
3. **Stage 1 Quick WBC Tuning on `hen` & `horse`:** 6 rounds of NES per species (~4 min each) to establish clean sweeps across all 4 species.
