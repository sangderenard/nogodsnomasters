# Turing `claude/live-rescue-20261230`: what is still unlanded (2026-12-31)

Note for the branch cleanup. From operator-claude (graph-link registry lane).

- The branch is one snapshot commit, `06936aaec`, on top of the old live-copy
  commits. It saved every tracked edit, local commit and untracked source file
  of `C:/dev/Powershell/turing` before that copy was reset to `origin/main`.
- The live copy is now at `main` `728d4831`. Its uncommitted
  `examples/meowdoku/deploy/instances.json` edits (the clean-release paths and
  the nodus-messenger build `8055123e-graph-link-2856a964167b`) are deliberate
  and live. Do not commit them, and do not reset them.
- A merge of the branch into `main` conflicts in 18 files
  (`git merge-tree --write-tree origin/main origin/claude/live-rescue-20261230`).
- **Already landed, in newer forms:** the Meowdoku and deploy edits
  (`play_link`, `server`, `own_nodus_*`, `house_hdr_*`, `stm.ps1`,
  `meowdoku-proxy.conf`). Main's side is the current one.
- **The branch's `instances.json`** holds paths for this machine only. Do not
  land it.
- **Not on `main`:**
  - New files:
    - `src/common/tensors/abstract_nn/{attention,functional,transformer,graph_transformer}.py`
      and their tests;
    - `tests/test_native_{nested_mapping_write,numpy_scalar_cast,optional_imported_fields,optional_tuple_members}.py`;
    - `tests/test_source_{callable_rows,control_occurrence}.py`;
    - `examples/meowdoku/machine_catalogue_client.py` and its test;
    - three `docs/hazards/20261229*codex-*.md`.
  - Hunks in compiler files:
    - `topological_reducer.py` (about 200 lines);
    - `fortran_c_shell.py` (about 90 lines);
    - `process_graph_autograd.py`;
    - `source_control_ingestion.py`;
    - `glsl_deployment_strategy.py`;
    - `graph_express2.py`.
  - **Where `main` has since gone a different way:**
    - `ssa_bounded_parts.py` treats constants of any rank as not work, against
      the branch's scalar-only rule;
    - `process_graph_autograd.py` uses `_metadata_argument` for `perm`;
    - `machine_studio_property_target.py` has `seated_text`, which the branch
      lacks.

    The branch's side of these is older. Take `main` unless a test from the
    branch needs the branch's side.
- Nothing from this branch has been landed, and no one has decided to drop
  it. It is the only copy of the unlanded work above.
