# Completion, 2026-12-20: work shut down

The session's work is stopped at the owner's word. This closes `handoff-2026-12-20.md` (read it for the principles,
the video chain and the check); what follows is what changed after it and the exact state left.

## Landed (committed and pushed through the review gate, default branches)

- **Nodus `c109617`**: a Free table is ready by its ports' empty settings (every port that waits must hold, Input
  rows and the rows' own ports, edges and tree wires; zero, hold and skip never hold it back). The tensor library
  and the four GPU workers are Free in the house builder. The house check: `HOUSE_RUN_WALK=0`, the first frame saved
  beside the last, and `HOUSE_RUN_GRAPH` keeping every run as a labelled page (A, A beside B, B against A).
- **Nodus `db8aee9`**: the sixth empty setting, **any** (`include/port_empty.h`, value 5). An any port pushes
  nothing when empty, and its table waits until at least one of its any ports holds a packet, together with every
  wait port. Set from the cable contract (`empty any`), saved with the canvas, read by the scheduled tick and by
  Free tables. `stack_tap_test` covers it: 0 failures. The builder puts any on all the tensor library's inputs; a
  worker waits only on its work cable (contact 0), its other ports skip.
- **Outer `b6849c6`**: the handoff.
- **Turing `4938e4cf1`** and before: pushed.

## Not verified

The house has **not** been laid with `db8aee9`. The lay was stopped before it ran. The last laid house (run 20)
predates both the worker fix and any: there the library spun (956,501 runs, 31 s of CPU in 40 s) and the workers
never ran; no frames. So frames with the library and workers Free are unconfirmed.

**First step for whoever continues**: `studio-game/Play.ps1 -Build -NewHouse -Verify` (about 30 min), then the
check with `HOUSE_RUN_MODES=1`, `HOUSE_RUN_SAVE`, and `HOUSE_RUN_GRAPH=studio-game/artifacts/nodus-graph-pages.html`
with a `HOUSE_RUN_LABEL`. Expect the library's runs to fall to the work it does, the workers to run, and frames on
`shell.display`. If not, read the library's and workers' ports with the graph page before changing anything.

## The compiler work (on its own branch)

- **The compiler work**: Turing branch `compiler/runtime-sized-gather-scatter`, commit `7f8b6ff00`, pushed, not
  merged. It extends `src/compiler/tensor_ssa_lowering.py` (259 lines), `ssa_aggregate_abi.py` and
  `glsl_deployment_strategy.py` to lower runtime-sized gather and scatter-add, for `flux_spring_step`, whose compile
  stopped at "scatter-add needs a declared destination shape and index extent". The worker was stopped mid-edit
  ("Now apply the generalization edits"): the files compile as Python, but no test was run and nobody has reviewed
  it. Review it, finish it, and test it with the targeted tests (`tests/test_native_dynamic_scatter_count.py` and
  new ones for runtime-sized gather and scatter-add) before merging to `main`. Also open: the compiler defect
  "computed metadata fold disagrees with result accounting" (`ssa_aggregate_abi.py`,
  `project_metadata_passthrough`), when two regions pass one input through and one folds an unsqueeze view onto it.

## Left uncommitted, not this session's to commit

- **A brake-cracking set** from 14:24-14:33 by an unknown author: engine_toy `sheet_metal.py`,
  `sheet_metal_parts.py`, `material_physics.py`, `house_stock.py`, `studio_property.py`, `tests/test_sheet_metal.py`;
  Turing `machine_studio_property_target.py`; Nodus `brake_wear.*`, `fabricator_output.*`,
  `tools/house_build/build_fabricators.cpp`.

## Path forward (unchanged in order from the handoff)

1. Lay and check frames with the library on any and the workers on their work cable.
2. The geometry filter's visibility chip: Free, 0 runs in every check; read its ports' contracts and set them.
3. The picture: feed 2 has no view; the first frame at 14-20 s; 4-5 frames a second. Measure with the graph page.
4. The spring graph: settle the compiler's runtime-sized gather/scatter, compile `flux_spring_step` (CPU and GPU),
   then the in-game graph map on a powered, timed board.
5. The continuation's queue: smoke-detector fault wire, direct-geometry fallback, null-default survey, the dishes.
