# Creatures Corrective Handoff Report (2026-12-31)

- **Branch / Worktree:** `codex/creatures-corrective-handoff` (`F:/scratch/creature-arena/handoff`, off `0aa38ae`)
- **Scope:** Corrective solver edits, Creature Creator Turing-LLVM compute kernels, Nodus `creature.row` readiness, and exact compiler handoff notes.

## 1. Corrective Modifications Included

1. **`engine_toy/creature/crouch.py`:** Fixed adaptive crouch foot-levelness so standing soles are never pried off level on narrow/columnar legs (`test_crouch_keeps_standing_feet_level` PASSED across `person`, `dog`, `hen`, `horse`, `elephant`, `theropod`, `mantis`).
2. **`engine_toy/creature/whole.py`:**
   - Replaced unstable `fresh` world-frame yaw capture in `holds` with heading-aligned (`sense[42]`, `sense[43]`) stance reference frames and damped yaw authority (`0.25x`) to eliminate yaw lock / spin runaway.
   - Replaced clipped Coulomb projection in `solves` with exact second-order friction-cone projection (`zero_c`, `in_c`, orthogonal cone projection `ny`, `sc`).
   - Added bounded passive muscular impedance (`m_tight`, `m_damped`, `passive_m`) fed from `tension`, `firm`, `soak` and tuned ADMM regularization (`ROUNDS = 48`, `__STRICT__ = 40.0`, `__RHO__ = 0.5`, `__EASY__ = 0.02`).
3. **`engine_toy/creature/aware.py`, `live.py`, `native.py`, `row.py`:**
   - Updated span/ABI wiring for the new `holds` (`sense`) and `solves` (`target`, `tension`, `firm`, `soak`) signatures.
   - Kept `creature.row` (`nodus.creature.step`) aligned for native harness / Nodus translation.
4. **`engine_toy/creature/maker/kernels.py`:**
   - Adapted all three Creature Creator compute kernels (`maker_field`, `maker_skin_weights`, `maker_forward_skin`) for Turing LLVM compilation with matching NumPy references.
5. **`engine_toy/creature/dt_muscle_probe.py` & `engine_toy/tests/test_creature_handoff.py`:**
   - Added muscular DT-system error-metric probe and handoff verification test suite.

## 2. Verification Results

- **Passed:**
  - `test_crouch_keeps_standing_feet_level`: **PASSED** (all 7 archetypes).
  - `test_maker_kernels_llvm_parity`: **PASSED** — all three Creature Creator kernels (`maker_field`, `maker_skin_weights`, `maker_forward_skin`) compiled via Turing LLVM and matched NumPy to `< 1e-12` max error (exact `0.0` on joint indices).
  - `29 / 43` creature native kernels (`motion` through `masses`) compiled cleanly under Turing LLVM.
- **Blocked by Upstream Turing Compiler (Out of Scope for Creature Branch):**
  - The untouched upstream kernel `whole.WANTS` (`creature_wants`) failed Turing SSA final concordance on both `turing` `728d4831b` and `3c00ccdb7`:
    ```
    src.compiler.identity_concordance.ConcordanceRefusal: final concordance refused 3 finding(s):
    creature_wants__wants value 523: loop_exit.14#0 Call reads a value defined at [('loop_exit.15', 34)]
    creature_wants__wants value 531: loop_exit.14#1 Call reads a value defined at [('loop_exit.15', 36)]
    creature_wants__wants value 540: loop_exit.14#2 Call reads a value defined at [('loop_exit.15', 38)]
    ```
  - Identity log saved at `artifacts/identity_logs/creature_wants.20261231T152723.failed.log.xz`.
  - Because `creature_wants` could not finish compiling, the 5 compiled-kernel runtime tests in `test_creature_handoff.py` (`test_nodus_row_step_runs_in_native_harness` and `test_nat_half_shove_stays_standing[person|dog|hen|theropod]`) remain skipped until the compiler worker resolves the `loop_exit.14`/`loop_exit.15` concordance refusal.

## 3. Reconciling Pretty-People Mesh & Physics-People Mesh

- The physics creature (`creature.live`) solves in bone-local/world articulated rigid frames (`turns`, `places` per skeleton bone), whereas `avatar_body.person()` models 12 discrete Studio mesh regions (`BODY_REGIONS`).
- In `codex/creature-sim-level` (`rigid_body_dt.py`), we bridged this cleanly by computing per-region rigid deltas `R_delta = turns[bi] @ rest_turns[bi].T` and emitting column-major 4x4 `field_poses` for all 12 regions alongside live deformable `field_mesh` vertices (`tether_mesh`) to `phong_raster` port 28, paired with HAVP v4 `avatar_projector` (`codex/creature-sim-nodus`).
- Once `maker_forward_skin` (already verified `< 1e-12` under Turing LLVM above) is wired into the `avatar_projector` port 5 (`physics mesh`) -> port 7 (`mesh out` -> `phong_raster` port 28) pipeline, a single compiled LLVM pass can drive smooth skinned pretty-person meshes directly from physics bone frames inside native Nodus with zero Python rasterization.
