# Work that is not on the default branches

Written by the coordinator on 2026-12-25, 22:25. Everything Claude's sessions did is merged. This page lists what is left outside, so that nothing is
lost and nobody merges by accident what was left out on purpose.

## 1. Left out on purpose

| Repository, branch | Why |
|---|---|
| turing `claude/agent-box` | the owner put its sandbox step on hold, 2026-11-14 |
| turing `claude/undo-emissive-split` | later work on `main` went the other way |
| turing `snapshot/numerals-2026-09-25` | an old dump of 268 files, replaced by later work |
| turing `claude/fact-interning` | an experiment; its own measurement says about 1 % gained. Merges cleanly if wanted |
| turing `c375-unowned-store-0500` | already on `main` in another form; merging would put the block in twice |
| speaktome `codex/disk-commit-probe-1213-0320` | a one-line test file |

## 2. Older branches that conflict, but whose content is in

91 local branches were compared with the defaults, by text and not by tests. Those that lacked something were merged tonight (Turing: about twenty,
`git log --first-parent 672a0eb2e..f86389819`). The others landed earlier in another form or were replaced. They can be deleted when
the owner says so; nobody needs to merge them.

## 3. Uncommitted edits in other accounts' folders

These are Codex's own older checkouts and those of account 5. I only read them. "Missing" means the added line is not in the same file on the default
branch, compared by text; a changed form of it may well be there. Paths are under `C:\dev\Powershell` unless they start with `C:/`.

| Repository | Branch | Folder | What | Files |
|---|---|---|---|---|
| workspace | `codex/crt-scope-native-probe` | `srv/state/content/checkouts/18/workspace/codex__crt-scope-native-probe` | 0 of 0 added lines missing in 0 files, 2 new files | engine_toy/crt_system.py engine_toy/yoke_driver_board.py |
| workspace | `codex/power-room-scene-followup` | `repo-cache/power-room-scene-followup` | 5 of 570 added lines missing in 3 files, 0 new files | engine_toy/building_parts.py engine_toy/house_program.py engine_toy/freight_access.py |
| workspace | `codex/vu-bake-machine` | `C:/Users/alber/.codex/worktrees/vu-bake-review/Powershell` | 15 of 53 added lines missing in 4 files, 1 new files | engine_toy/tests/test_bench_instruments.py engine_toy/studio_parts.py engine_toy/crt_bench.py engine_toy/artifacts/vu-meter-rack-review-smoke/animation.json |
| turing | `None` | `C:/Users/alber/.codex/worktrees/native-ray-cross-diagnostic/turing` | 296 of 746 added lines missing in 5 files, 0 new files | src/compiler/fortran_c_shell.py src/compiler/tensor_ssa_lowering.py src/compiler/frame_identity_book.py |
| turing | `b43c2c6d-c375-loop-store-unroll-0400` | `srv/state/content/checkouts/5/turing/b43c2c6d-c375-loop-store-unroll-0400` | 4 of 19 added lines missing in 1 files, 0 new files | src/compiler/loop_composer.py |
| turing | `claude/045e9a9d-field-names` | `srv/state/content/checkouts/5/turing/claude__045e9a9d-field-names` | 7 of 7 added lines missing in 4 files, 0 new files | examples/meowdoku/web/development.html examples/meowdoku/web/research.html examples/meowdoku/web/log.html |
| turing | `claude/1a6f0c9e-page-lifecycle` | `srv/state/content/checkouts/5/turing/claude__1a6f0c9e-page-lifecycle` | 98 of 128 added lines missing in 1 files, 0 new files | src/compiler/page_lifecycle.py |
| turing | `claude/61d6e3a2-catalogue-root-shell-2` | `srv/state/content/checkouts/5/turing/claude__61d6e3a2-catalogue-root-shell-2` | 5 of 17 added lines missing in 1 files, 0 new files | src/compiler/fortran_c_shell.py |
| turing | `claude/62dce1a3-shared-arm-value-column-dtype` | `srv/state/content/checkouts/5/turing/claude__62dce1a3-shared-arm-value-column-dtype` | 24 of 33 added lines missing in 1 files, 0 new files | src/compiler/precompile_to_ssa.py |
| turing | `claude/62dce1a3-tagged-lookup-shared-arm` | `srv/state/content/checkouts/5/turing/claude__62dce1a3-tagged-lookup-shared-arm` | 88 of 131 added lines missing in 2 files, 0 new files | src/compiler/precompile_to_ssa.py tests/test_ssa_optional_values.py |
| turing | `claude/browse-listing-path-0920` | `srv/state/content/checkouts/5/turing/claude__browse-listing-path-0920` | 5 of 5 added lines missing in 1 files, 0 new files | examples/meowdoku/web/browse.js |
| turing | `claude/bytes-snapshot-reads-0300-5` | `srv/state/content/checkouts/5/turing/claude__bytes-snapshot-reads-0300-5` | 2 of 3 added lines missing in 1 files, 0 new files | src/compiler/fortran_c_shell.py |
| turing | `claude/c375-loop-store-unroll-0300` | `srv/state/content/checkouts/5/turing/claude__c375-loop-store-unroll-0300` | 13 of 20 added lines missing in 1 files, 0 new files | src/compiler/loop_composer.py |
| turing | `claude/fe9ac0db-dotted-import-package` | `srv/state/content/checkouts/5/turing/claude__fe9ac0db-dotted-import-package` | 31 of 65 added lines missing in 4 files, 0 new files | src/transmogrifier/graph/graph_express2.py src/common/tensors/topological_reducer.py tests/test_fortran_c_shell.py |
| turing | `claude/field-slot-fallback-local-object-1207-0000` | `srv/state/content/checkouts/5/turing/claude__field-slot-fallback-local-object-1207-0000` | 12 of 13 added lines missing in 1 files, 1 new files | src/compiler/fortran_c_shell.py tests/native_semantics_corpus/c1000_guarded_field_write_hand_written_init.py |
| turing | `claude/nested-row-index` | `srv/state/content/checkouts/5/turing/claude__nested-row-index` | 9 of 92 added lines missing in 2 files, 0 new files | src/compiler/precompile_to_ssa.py src/compiler/glsl_deployment_strategy.py |
| turing | `claude/public-reports-signed-out-0000` | `srv/state/content/checkouts/5/turing/claude__public-reports-signed-out-0000` | 4 of 7 added lines missing in 2 files, 0 new files | examples/meowdoku/web/reports.js examples/meowdoku/web/site-nav.js |
| turing | `claude/record-view-written-fields-2000` | `srv/state/content/checkouts/5/turing/claude__record-view-written-fields-2000` | 1 of 47 added lines missing in 1 files, 0 new files | src/compiler/fortran_c_shell.py |
| turing | `claude/return-self-schedule-1205-1800` | `srv/state/content/checkouts/5/turing/claude__return-self-schedule-1205-1800` | 11 of 36 added lines missing in 1 files, 0 new files | src/compiler/fortran_c_shell.py |
| turing | `claude/union-mapping-lookup-1cfe8b57` | `srv/state/content/checkouts/5/turing/claude__union-mapping-lookup-1cfe8b57` | 10 of 328 added lines missing in 1 files, 0 new files | src/compiler/precompile_to_ssa.py |
| turing | `codex/exact-powers-scalar-bit-recurrence` | `srv/state/content/checkouts/18/turing/codex__exact-powers-scalar-bit-recurrence` | 174 of 220 added lines missing in 1 files, 0 new files | src/compiler/loop_composer.py |
| turing | `codex/lz-linked-input-span-1130` | `srv/state/content/checkouts/18/turing/codex__lz-linked-input-span-1130` | 1 of 1 added lines missing in 1 files, 0 new files | docs/hazards/20261130T050340Z_codex-lz-linked-input-span-1130.md |
| turing | `codex/runtime-sized-gather-scatter-continuation` | `C:/Users/alber/.codex/worktrees/runtime-sized-gather-scatter/turing` | 53 of 1717 added lines missing in 1 files, 4 new files | src/compiler/tensor_ssa_lowering.py docs/hazards/20261221T212037Z_codex-runtime-sized-gather-scatter-continuation.md docs/hazards/20261221T214642Z_codex-runtime-sized-gat |
| turing | `codex/studio-laser-hits-active-bounds` | `srv/state/content/checkouts/18/turing/codex__studio-laser-hits-active-bounds` | 23 of 155 added lines missing in 4 files, 0 new files | examples/meowdoku/server.py examples/meowdoku/web/marble_laser_ribbons.js examples/meowdoku/web/marble_studio.js |
| turing | `codex/studio-laser-identity-scan` | `srv/state/content/checkouts/18/turing/codex__studio-laser-identity-scan` | 94 of 99 added lines missing in 3 files, 0 new files | examples/meowdoku/web/marble_optics_station.js examples/meowdoku/studio_electrical.py examples/meowdoku/web/marble_studio.js |
| turing | `codex/studio-property-walk` | `repo-cache/turing-studio-property` | 1 of 132 added lines missing in 1 files, 0 new files | src/compiler/machine_studio_property_target.py |
| turing | `codex/vu-bake-studio` | `C:/Users/alber/.codex/worktrees/vu-bake-review/turing` | 43 of 101 added lines missing in 6 files, 0 new files | examples/meowdoku/studio_phong.py examples/meowdoku/web/studio_phong_lights.js examples/meowdoku/web/studio_phong_frame.js |
| turing | `codex/woodshop-broadcast` | `C:/Users/alber/.codex/worktrees/woodshop-broadcast/turing` | 1 of 114 added lines missing in 1 files, 0 new files | src/compiler/machine_studio_property_target.py |

The largest are `page_lifecycle.py` (account 5), `loop_composer.py` in `exact-powers-scalar-bit-recurrence`, the laser identity scan's web files, the
native ray cross diagnostic (296 lines, no branch at all) and `crt_system.py` with `yoke_driver_board.py`, which exist nowhere else.
Whoever takes one: commit it on its own branch first, then compare with `main`.

There are also Git stashes, oldest from 2025: 15 in turing, 4 in nodus, 2 in the workspace. Not read, except for their titles.

## 4. Branches that are only on GitHub

Not made by these sessions, most from 2025-06 to 2026-11, not judged one by one. CLEAN merges without a conflict, CONFLICT does not.

| Merge | Repository | Branch | Commits | Last | Last message |
|---|---|---|---|---|---|
| CLEAN | workspace | `origin/dot/root-probability-geometry-research` | 1 | 2026-10-02 | Add verified root probability geometry research on Turing |
| CLEAN | nodus | `origin/codex/fix-edge-fifo-peek-storage` | 2 | 2026-10-25 | Expand FIFO peek ring coverage |
| CLEAN | speaktome | `nogodsnomasters/codex/audit-recent-commits-for-zip-file-and-extract` | 1 | 2025-06-15 | Move auto fork git hook proposal to orphaned_diffs and document |
| CLEAN | speaktome | `nogodsnomasters/codex/modify-guestbook-validation-and-create-scripts` | 1 | 2025-06-15 | Doc: record PAT push attempt |
| CLEAN | speaktome | `nogodsnomasters/work` | 2 | 2025-06-15 | doc: record pull push and submodule attempt |
| CLEAN | speaktome | `origin/codex/audit-recent-commits-for-zip-file-and-extract` | 1 | 2025-06-15 | Move auto fork git hook proposal to orphaned_diffs and document |
| CLEAN | speaktome | `origin/codex/dot-residency-20261002-1555` | 2 | 2026-10-02 | docs: establish dot workshop with source-pinned probability lifecycle plan |
| CLEAN | speaktome | `origin/codex/modify-guestbook-validation-and-create-scripts` | 1 | 2025-06-15 | Doc: record PAT push attempt |
| CLEAN | speaktome | `origin/work` | 2 | 2025-06-15 | doc: record pull push and submodule attempt |
| CLEAN | spectral-analyzer | `origin/docs/reconcile-nodus-reception-qualification` | 1 | 2026-10-29 | docs: distinguish reception and branch FIFO qualification |
| CLEAN | spectral-analyzer | `origin/fix/coherent-reception-rejected-admission` | 1 | 2026-10-22 | fix rejected coherent reception admission |
| CLEAN | turing | `origin/claude/dreamy-brown-k7fj9l` | 1 | 2026-11-14 | Add Nov 13 Codex work inventory from hazard notes |
| CLEAN | turing | `origin/claude/project-thread-76xj9q-limbs` | 1 | 2026-10-28 | Precision int stage 3: integer limb kernels and Precision exactness on ints |
| CLEAN | turing | `origin/claude/project-thread-76xj9q-sc-b27-shape` | 1 | 2026-10-29 | WIP b27 |
| CLEAN | turing | `origin/claude/project-thread-76xj9q-sc-precision-int-element` | 1 | 2026-10-29 | WIP: integer limb element for Precision (eager arm + compiled twin, unwired) |
| CLEAN | turing | `origin/claude/project-thread-76xj9q-sc-precision-int-ops` | 1 | 2026-10-29 | Give Precision expansions exact integer floor division, modulus and int64 end |
| CLEAN | turing | `origin/claude/project-thread-76xj9q-sc-tail-member` | 1 | 2026-10-29 | WIP tail-call return member rule |
| CLEAN | turing | `origin/claude/project-thread-h4aybe` | 1 | 2026-10-29 | Read the dependency levels once per descriptor query |
| CLEAN | turing | `origin/codex/create-detailed-non-pytest-testing-script` | 1 | 2025-08-05 | Add manual test runner |
| CLEAN | turing | `origin/codex/find-optimal-place-for-seek-and-play-management` | 1 | 2025-08-05 | Add centralized index-based tape access |
| CLEAN | turing | `origin/codex/fortran-returned-tuple-crash` | 3 | 2026-10-24 | Clean hazard receipt formatting after main merge |
| CLEAN | turing | `origin/codex/lifted-tail-jumps` | 1 | 2026-10-24 | Record tail-jump split and unverified gates |
| CLEAN | turing | `origin/codex/mark-insufficient-tautological-tests` | 1 | 2025-09-14 | Document removed tautological tests |
| CLEAN | turing | `origin/codex/update-normalize_for_visualization-function` | 1 | 2025-09-01 | Handle empty arrays in visualization normalization |
| CONFLICT | workspace | `origin/docs/root-tracked-child-boundary` | 1 | 2026-11-08 | docs: correct tracked child-directory boundary |
| CONFLICT | workspace | `origin/dot/fix-catalogue-liquid-syntax` | 1 | 2026-10-11 | docs: avoid Liquid delimiter in deposited-energy notation |
| CONFLICT | amp | `origin/copilot/add-fft-division-diag-logging` | 5 | 2025-11-20 | Fix FFT division node to honor io_mode="spectral" parameter |
| CONFLICT | amp | `origin/copilot/diagnose-streaming-case-issue` | 2 | 2025-11-20 | Fix streaming zero-check during warmup period |
| CONFLICT | geometry | `origin/c9296v-codex/fix-type-redefinition-and-mismatched-#if/#endif` | 0 | 2025-06-23 | Add token guardian and implement locking |
| CONFLICT | geometry | `origin/codex/reconfigure-cmake-and-audit-core-code` | 1 | 2025-06-25 | Simplify CMake and fix differentiator includes |
| CONFLICT | geometry | `origin/l6iwya-codex/define-data-structure-expectations-for-graph/tree-utils` | 0 | 2025-06-23 | Add GraphOps interface and implement geneology sort/search |
| CONFLICT | nodus | `origin/codex/add-ledcell-objects-to-module-frame` | 2 | 2025-12-21 | Add module preview builder wiring |
| CONFLICT | nodus | `origin/codex/fix-lasso-loading-behavior-and-ropes-oakzmg` | 1 | 2025-12-26 | Avoid creating overlay ropes when restoring |
| CONFLICT | nodus | `origin/fix/python-row-refusal-status` | 1 | 2026-11-09 | Propagate interpreted Python row refusal to scheduler |
| CONFLICT | speaktome | `nogodsnomasters/b1xlnl-codex/investigate-environmental-validator-script-dependencies` | 0 | 2025-06-13 | Improve test auto-setup |
| CONFLICT | speaktome | `nogodsnomasters/codex/catalog-and-update-header-items-to-new-standard` | 1 | 2025-06-09 | Add header constants and test stubs |
| CONFLICT | speaktome | `nogodsnomasters/codex/ensure-lookahead-handles-tensor-and-backends` | 1 | 2025-06-08 | Add lookahead backend benchmark test |
| CONFLICT | speaktome | `nogodsnomasters/codex/fix-tensor-size-mismatch-error` | 1 | 2025-06-11 | Handle partial subunits via short circuit |
| CONFLICT | speaktome | `nogodsnomasters/codex/follow-environment-setup-instructions` | 1 | 2025-06-12 | Fix torch detection in setup scripts |
| CONFLICT | speaktome | `nogodsnomasters/codex/update-eigen-submodule-and-consolidate-comments` | 1 | 2025-06-21 | Stub asciioscilliscope |
| CONFLICT | speaktome | `nogodsnomasters/diahjh-codex/update-eigen-submodule-and-consolidate-comments` | 1 | 2025-06-21 | Stub asciioscilliscope sources |
| CONFLICT | speaktome | `nogodsnomasters/zu0uos-codex/catalog-and-update-header-items-to-new-standard` | 0 | 2025-06-09 | Clean headers and remove test stubs |
| CONFLICT | speaktome | `origin/archive/claude/catalog-scratch-kiosk-1119` | 1 | 2026-11-19 | Catalog tests: scratch_* are kiosk entries (ticket 03573edd) |
| CONFLICT | speaktome | `origin/archive/claude/invitations-catalog` | 1 | 2026-11-15 | Catalog: registration by invitation; shorter summaries for checkout_edit and  |
| CONFLICT | speaktome | `origin/archive/claude/man-review5-checkout-steps` | 1 | 2026-11-26 | man review(5): describe the central checkout steps and the real review time-o |
| CONFLICT | speaktome | `origin/archive/claude/mcp-tools-by-place` | 1 | 2026-11-20 | MCP: SPEAKTOME_TOOLS=by_place offers walking verbs plus the acts of the decis |
| CONFLICT | speaktome | `origin/archive/claude/round-table-catalog` | 1 | 2026-11-15 | Catalog: a room's round table (read, switch, report a turn) |
| CONFLICT | speaktome | `origin/b1xlnl-codex/investigate-environmental-validator-script-dependencies` | 0 | 2025-06-13 | Improve test auto-setup |
| CONFLICT | speaktome | `origin/codex/catalog-and-update-header-items-to-new-standard` | 1 | 2025-06-09 | Add header constants and test stubs |
| CONFLICT | speaktome | `origin/codex/ensure-lookahead-handles-tensor-and-backends` | 1 | 2025-06-08 | Add lookahead backend benchmark test |
| CONFLICT | speaktome | `origin/codex/fix-tensor-size-mismatch-error` | 1 | 2025-06-11 | Handle partial subunits via short circuit |
| CONFLICT | speaktome | `origin/codex/follow-environment-setup-instructions` | 1 | 2025-06-12 | Fix torch detection in setup scripts |
| CONFLICT | speaktome | `origin/codex/update-eigen-submodule-and-consolidate-comments` | 1 | 2025-06-21 | Stub asciioscilliscope |
| CONFLICT | speaktome | `origin/diahjh-codex/update-eigen-submodule-and-consolidate-comments` | 1 | 2025-06-21 | Stub asciioscilliscope sources |
| CONFLICT | speaktome | `origin/zu0uos-codex/catalog-and-update-header-items-to-new-standard` | 0 | 2025-06-09 | Clean headers and remove test stubs |
| CONFLICT | spectral-analyzer | `origin/codex/spectral-marble-trace-20261107` | 0 | 2026-11-07 | Add three-line RGB thin-lens marble exposure and linear HDR artifact |
| CONFLICT | spectral-analyzer | `origin/codex/studio-camera-backs-20261111` | 0 | 2026-11-10 | Support full-image coordinates in tiled sensor sampling |
| CONFLICT | spectral-analyzer | `origin/codex/studio-camera-pose-sequences-20261111` | 0 | 2026-11-11 | Render explicit camera sequences in the existing photo worker |
| CONFLICT | spectral-analyzer | `origin/codex/studio-tiled-20261111` | 0 | 2026-11-10 | Report tile progress without unused full-size readbacks |
| CONFLICT | turing | `origin/archive/claude/log-logins-activity` | 0 | 2026-11-15 | meowdoku log: login and activity sources plus time-window filter on log.html |
| CONFLICT | turing | `origin/archive/claude/people` | 0 | 2026-11-15 | Add the People page: accounts, their groups, and the tools those give them |
| CONFLICT | turing | `origin/archive/claude/tickets-page-current-guard` | 1 | 2026-11-19 | tickets page: mark the open ticket, label controls, explain read-only, drop s |
| CONFLICT | turing | `origin/archive/claude/tickets-page-labels` | 1 | 2026-11-18 | tickets page: show which ticket is open, label controls, explain read-only |
| CONFLICT | turing | `origin/archive/claude/workspace-save-drafts` | 1 | 2026-11-17 | Agent workspace: failed saves report themselves; edits typed during a save su |
| CONFLICT | turing | `origin/archive/claude/workspace-save-errors` | 1 | 2026-11-17 | Agent workspace: failed saves say why; typed document kept in a browser draft |
| CONFLICT | turing | `origin/archive/claude/workspace-save-refresh-inflight` | 1 | 2026-11-18 | agent-workspace: refresh the tree after a switched-session Save only when no  |
| CONFLICT | turing | `origin/archive/claude/workspace-save-refresh-set` | 1 | 2026-11-18 | agent-workspace: refetch a pending listing that predates a Save (Set of stale |
| CONFLICT | turing | `origin/archive/claude/workspace-save-refresh-stale` | 1 | 2026-11-18 | agent-workspace: refetch the tree once when a Save committed during a pending |
| CONFLICT | turing | `origin/archive/claude/workspace-save-session` | 1 | 2026-11-17 | agent workspace: keep drafts on failed saves; guard save answers by editor se |
| CONFLICT | turing | `origin/archive/claude/workspace-save-tree-refresh` | 1 | 2026-11-18 | agent-workspace: show a saved document in the tree after the editor switched |
| CONFLICT | turing | `origin/claude/class-held-list` | 1 | 2026-10-28 | Bind a class field list to the actual's own sequence; no length reset for a p |
| CONFLICT | turing | `origin/claude/llms-txt` | 1 | 2026-11-17 | llms.txt: direct agents to the MCP and REST commands |
| CONFLICT | turing | `origin/claude/log-logins-activity` | 0 | 2026-11-15 | meowdoku log: login and activity sources plus time-window filter on log.html |
| CONFLICT | turing | `origin/claude/palette-learned-design` | 1 | 2026-11-24 | Color game learns natively; graph-native functions through the source compile |
| CONFLICT | turing | `origin/claude/people` | 0 | 2026-11-15 | Add the People page: accounts, their groups, and the tools those give them |
| CONFLICT | turing | `origin/claude/project-thread-2nw77p` | 2 | 2026-10-27 | A folded module mapping's rows take the join of its literal values |
| CONFLICT | turing | `origin/claude/project-thread-76xj9q-precision-arm` | 2 | 2026-10-28 | WIP: int overflow union behind the numeric contract, fault-exit frames |
| CONFLICT | turing | `origin/claude/project-thread-76xj9q-sc-empty-concat-records` | 1 | 2026-10-29 | Read the element class of an empty [] from its declaration's record |
| CONFLICT | turing | `origin/claude/project-thread-76xj9q-sc-loop-concat-storage` | 1 | 2026-10-29 | WIP: carry a loop-rebound list concatenation through its records |
| CONFLICT | turing | `origin/claude/project-thread-76xj9q-sc-rebound-list-writers` | 0 | 2026-10-29 | A rebound list's shape and its arm expressions are settled at their writers |
| CONFLICT | turing | `origin/claude/project-thread-76xj9q-sc-structure` | 2 | 2026-10-29 | WIP structure fixes 2 (to split) |
| CONFLICT | turing | `origin/claude/project-thread-fk7c1b-tensor-transcendentals` | 0 | 2026-10-29 | Merge origin/main into claude/project-thread-fk7c1b-tensor-transcendentals |
| CONFLICT | turing | `origin/claude/project-thread-iwh3hw-tensor-codec` | 0 | 2026-10-29 | Merge remote-tracking branch 'origin/main' into claude/project-thread-iwh3hw- |
| CONFLICT | turing | `origin/claude/project-thread-kbkzp7` | 6 | 2026-10-24 | Lane E parked report: E26 patch and E28 Fortran rank-2 finding (docs only) |
| CONFLICT | turing | `origin/claude/project-thread-m6dfqi-abifold` | 0 | 2026-10-29 | Join a retained class's two spellings through its source_record_class row |
| CONFLICT | turing | `origin/claude/project-thread-m6dfqi-stack` | 0 | 2026-10-29 | Remove the Precision _stack and tensor-namespace receiver dtype rules |
| CONFLICT | turing | `origin/claude/project-thread-umsbgm-bootstrap` | 1 | 2026-10-24 | [WIP] A field read among its storing call's operands runs before the store |
| CONFLICT | turing | `origin/claude/recover-oauth-origin-aliases` | 1 | 2026-12-01 | Recover OAuth origin aliases from an uncommitted save in the turing core |
| CONFLICT | turing | `origin/codex/add-engine-api-code-for-compute-shaders-8l0s6o` | 0 | 2025-08-18 | feat(transmogrifier): add GLSL monolithic shader builder |
| CONFLICT | turing | `origin/codex/add-engine-api-code-for-compute-shaders` | 1 | 2025-08-18 | test(dt): cover compute shader spec hookup |
| CONFLICT | turing | `origin/codex/collated-photo-jobs-20261111` | 0 | 2026-11-11 | Group tile and camera sequence work under owned photo jobs |
| CONFLICT | turing | `origin/codex/compressor-result-integration` | 7 | 2026-11-03 | Preserve slice storage formals and initialize proved public byte descriptors |
| CONFLICT | turing | `origin/codex/configure-world-plane-solver-for-fluid-properties` | 1 | 2025-08-17 | Handle fluid-permeable world planes |
| CONFLICT | turing | `origin/codex/create-rounded-corner-vignette-mask` | 1 | 2025-08-31 | Apply per-pixel bubble mask and stub missing grads |
| CONFLICT | turing | `origin/codex/exception-admission` | 52 | 2026-10-31 | Make native execution the ordinary extraction policy |
| CONFLICT | turing | `origin/codex/fix-mcp-internal-https` | 1 | 2026-11-16 | Replace guest MCP per-IP hourly quota with active session capacity |
| CONFLICT | turing | `origin/codex/fix-rendering-cache-issue-and-update-ui-6aj09y` | 1 | 2025-09-01 | Add color map options and reset logic for visualizations |
| CONFLICT | turing | `origin/codex/fix-rendering-cache-issue-and-update-ui` | 1 | 2025-09-01 | Add color map options and resettable frame cache |
| CONFLICT | turing | `origin/codex/fix-riemann-demo-hanging-issue` | 1 | 2025-09-02 | Fix frame cache reset and export animations in Riemann demo |
| CONFLICT | turing | `origin/codex/fix-spinning-visualization-issue` | 1 | 2025-08-15 | Make OpenGL demo rotation optional |
| CONFLICT | turing | `origin/codex/implement-slot-calculation-and-updates` | 1 | 2025-09-12 | fix: track lineage slots |
| CONFLICT | turing | `origin/codex/implement-spectral_readout-module-and-tests` | 1 | 2025-09-09 | Add spectral readout utilities and tests |
| CONFLICT | turing | `origin/codex/investigate-out-of-bounds-error-in-visualizer` | 0 | 2025-08-10 | Remove manual PID domain shifting |
| CONFLICT | turing | `origin/codex/lazy-constructor-default-audit` | 2 | 2026-11-03 | Clean constructor audit hazard receipt |
| CONFLICT | turing | `origin/codex/local-physical-dtype-sync` | 0 | 2026-10-25 | It's like, am I bad at comments on purpose? Is it spiteful? |
| CONFLICT | turing | `origin/codex/marble-photo-server-20261107` | 0 | 2026-11-07 | Bridge saved marble photos to bounded Spectral GPU worker |
| CONFLICT | turing | `origin/codex/meowdoku-claude-integration-20261107` | 13 | 2026-11-07 | Merge live marble studio and loading fix into layout toy branch |
| CONFLICT | turing | `origin/codex/meowdoku-dice-polyhedra-20261107` | 2 | 2026-11-07 | Require positive clearance for die inclusions |
| CONFLICT | turing | `origin/codex/meowdoku-marble-game-20261107` | 5 | 2026-11-07 | Add Marble Madness camera pitch gesture toggle |
| CONFLICT | turing | `origin/codex/meowdoku-marble-game-final-20261107` | 0 | 2026-11-07 | Integrate compiled Marble Madness toy course and saved designs |
| CONFLICT | turing | `origin/codex/meowdoku-marble-integrated-20261107` | 15 | 2026-11-07 | Sculpt cat-eye dye as closed twisted ribbon volumes |
| CONFLICT | turing | `origin/codex/meowdoku-marble-perspective-20261107` | 0 | 2026-11-07 | Add marble-following camera to compiled Studio preview |
| CONFLICT | turing | `origin/codex/meowdoku-marble-play-integration-20261107` | 15 | 2026-11-07 | Prepare Marble Madness toy product before other fountain families |
| CONFLICT | turing | `origin/codex/meowdoku-marble-sim-preview-20261107` | 0 | 2026-11-07 | Add compiled one-particle case motion to Marble Studio preview |
| CONFLICT | turing | `origin/codex/meowdoku-material-catalog` | 0 | 2026-11-07 | Hold loading panel until first game frame is presented |
| CONFLICT | turing | `origin/codex/meowdoku-particle-objects-20261107` | 2 | 2026-11-07 | Add shared case trajectory motion to marble preview |
| CONFLICT | turing | `origin/codex/meowdoku-saved-design-20261107` | 0 | 2026-11-07 | Add shared case trajectory motion to marble preview |
| CONFLICT | turing | `origin/codex/meowdoku-site-integration-20261107` | 2 | 2026-11-07 | Avoid rebuilding exterior buffers for unchanged alpha classes |
| CONFLICT | turing | `origin/codex/meowdoku-wheel-jitter-20261107` | 0 | 2026-11-07 | Drain pending GPU readbacks before switching compute products |
| CONFLICT | turing | `origin/codex/refactor-fs_dec-and-spectral_readout-functions` | 1 | 2025-09-12 | refactor spectral ring windows |
| CONFLICT | turing | `origin/codex/replace-cell_sim.py-with-cellsim-module` | 1 | 2025-08-12 | Remove legacy cell_sim wrapper |
| CONFLICT | turing | `origin/codex/replace-metrics-calculation-logic` | 1 | 2025-09-10 | Use compute_metrics for spectral demo |
| CONFLICT | turing | `origin/codex/studio-camera-backs-20261111` | 1 | 2026-11-10 | Polish camera-back labels after browser verification |
| CONFLICT | turing | `origin/codex/studio-camera-pose-sequences-20261111` | 0 | 2026-11-11 | Admit explicit Studio camera pose sequences |
| CONFLICT | turing | `origin/codex/studio-tiled-20261111` | 2 | 2026-11-10 | Release database write lock after duplicate ownership claim |
| CONFLICT | turing | `origin/codex/token-orchard-target-link-abi` | 0 | 2026-10-24 | Run linked tensor target through native Fortran |
| CONFLICT | turing | `origin/fix/audit-findings-zero` | 4 | 2026-10-08 | A declared scalar parameter's Python type wins over the one its dtype implies |
| CONFLICT | turing | `origin/fix/concordance-native-exceptions` | 3 | 2026-10-29 | Document unusable exception branch and unmeasured progress |
| CONFLICT | turing | `origin/fix/field-write-leftovers` | 0 | 2026-10-08 | Decide "no alias for a slot-loaded field" from a book page, not function meta |
| CONFLICT | turing | `origin/id-identity-sweep` | 1 | 2026-08-17 | WIP: monotonic graph node identity (fixes determinism, breaks shell attributi |
| CONFLICT | turing | `origin/split/glsl-leaves-2` | 14 | 2026-10-08 | Relocate callsite tensor specialization out of glsl_deployment_strategy |
| CONFLICT | turing | `origin/split/shell-leaves-2-pre-rebase` | 15 | 2026-10-08 | Move call argument harmonization out of fortran_c_shell |
| CONFLICT | turing | `origin/split/shell-leaves-2` | 15 | 2026-10-08 | Move call argument harmonization out of fortran_c_shell |
| CONFLICT | turing | `origin/usgm5q-codex/fix-test-visualiser-imports-and-logic` | 1 | 2025-08-08 | Fix salinity solver wiring |
| CONFLICT | turing | `origin/worktree-agent-abce6c236a4a86060` | 0 | 2026-11-07 | Meowdoku: server log ring, /api/log (dev tier) and glyph-mesh log page |
| CONFLICT | turing | `origin/worktree-agent-acae7257c8e4ec853` | 4 | 2026-11-07 | Meowdoku layout audit: classification, violations, digests, tests, merge plan |
| CONFLICT | turing | `origin/work` | 0 | 2026-11-01 | Integrate concorded threading and exception control with native C lowering |
