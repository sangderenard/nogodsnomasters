# CRT oscilloscope

engine_toy's CRT lab scope run in the browser. The scope is a modular
machine (`engine_toy/oscilloscope_parts.py`, `modular_assembly.py`): an
electrostatic tube, an HV supply and a scope amplifier board seated in a
chassis, their contacts wired. The stages its modules' laws install, in the
order `modular_assembly.law_chain` derives, are each compiled by the Turing
compiler to WebAssembly and chained in a worker as `engine_toy/crt_scope_dt.py`
runs them under the dt system: 1024 beam samples a frame, the spot deposited
over a texel window, the phosphor stepped on a 128 x 128 grid.

Two input channels, each with its own source: microphone, speaker (a shared
tab's or screen's sound, where the browser offers it) or a test tone that
can also be played out loud. CH1 drives the Y plates through the vertical
amplifier; CH2 drives the X plates when the X-Y switch is on (v1-v5 put
audio on a magnetic yoke from JavaScript, the desktop launcher's stand-in).

This folder is not produced by the site generator (`site-bundle-*`): the
scope is a chain of stages fed by audio, not one per-pixel entry point. Each
version is written by `engine_toy/build_crt_scope_page.py`:

    python engine_toy/build_crt_scope_page.py <turing root> <version folder> <turing revision> [product]

`versions/<id>/stages.json` records the compiler revision and the sha256 of
every module; `<id>` is `v1-` plus the first 16 hex digits of the sha256 of
that file.

The microphone and screen sound need a secure page (HTTPS or localhost).

## Versions

- `v1-65a5434ad7c78a0f` (2026-12-09): turing main `0fc2a1be5` (one-limb
  exp/log signal cores under `continuous`) plus `claude/wasm-share-value-locals`
  `18b224089` (shared Wasm locals; review 422aee42, not yet landed when built).
  1.53 MB of stages. Measured in Node 22 on the build machine: 62-71 ms a
  frame, no NaN; in the desktop browser pane 14 frames/s.
- `v2-d8d754867f3816f2` (2026-12-09): turing main `79cdbb1be` plus
  `claude/half-integer-pow-identity` `b6066b10a` (review b75eb927). The laws
  are compiled under the deploy contract, so their square roots and
  half-integer powers are no longer pow cores. The yoke's half-turn is its
  own column, and the asin series is in Horner form. 19 stages, 258 KB, and a
  one-thread frame of 42 ms instead of 72.
  The page runs two workers. The sim runs timebase-to-landing on the audio
  clock (98% of real time in the desktop pane). The draw deposits the newest
  landings that fit 40 ms and paints (24 updates a second); the frames it
  skips are counted.
- `v3-6bdd6556d45555ef` (2026-12-09): the same laws, plus the texel and
  phosphor laws as `turing.wasm-law-batch.v1` kernels
  (`src/compiler/wasm_law_batch.py`, turing review of
  claude/half-integer-pow-identity), driven by `turing-wasm-law-batch.js`.
  The draw writes rows straight into Wasm columns and makes one call per
  pass for each law. It steps only texels the beam hit or that still glow,
  and repaints only the changed rectangle. Draw pass 10-13 ms (27 before),
  identical values; on :8766, 46 draws a second with none dropped.
- `v4-07eeb049f222bab6` (2026-12-09): every stage that is independent per
  row runs as a batch core: the 14 beam stages over a frame's 1,024 samples,
  the texel law over 16,384-row chunks, the phosphor over 4,096-texel
  chunks. Each is the law's AbstractTensor program
  (`symbolic_abstract_tensor_source`), lowered whole by
  `lower_ast_source_to_ssa` under `batch_contract` and emitted by
  `emit_ssa_module_to_wasm_core` with the fused elementwise lanes. The page
  binds them through turing's `turing-wasm-shell.js` (`turing.wasm-core-abi.v1`).
  Only the timebase, amplifier and supply recurrence still steps sample by
  sample. In Node, against v3: sim 12 -> 5.5 ms a frame, draw 10.6 -> 7 ms a
  pass, luminance equal to 9e-15 of its peak. Landings equal to 1e-13, except
  the yoke field's 1.3e-9: v3's scalar continuous cosine gives
  cos(0) = 1.0000000013, while the cores call `Math.cos`. On :8766: sim 4 ms,
  draw 9 ms, 99% of real time, nothing dropped. v3's law-batch host is
  retired: it duplicated `turing.wasm-core-abi.v1`.
- `v5-3745473012602b08` (2026-12-09): v4 with the scalar modules' sine and
  cosine moved onto turing's circular signal core under `continuous`
  (they were an odd series truncated near 7e-10: cos(0) = 1.0000000013).
  Within one ulp of the true value from 0 to 1e300. Landings and luminance
  are identical to v4, and the scalar and batch modules now agree to below
  1e-13 everywhere, the yoke field included. `crt_amplifiers` steps its
  sine and cosine once per sample in the recurrence, so the sim costs
  about 2 ms more a frame (6.5 ms in Node; real time is 21 ms a frame).
  Its page also splits a stereo source. Each channel has a left / right /
  mix picker for the microphone or speaker: CH1 defaults to left and CH2 to
  right, so the same shared speaker on both channels draws stereo X-Y. A mono
  source is upmixed as speakers first, so either side carries it; mix is
  (L + R) / 2, which is what every channel did before. Only `index.html`
  changed, so the version id (the hash of `stages.json`) is the same.
- `v6-909d77dccf877e8d` (2026-12-09): the lab scope as a modular machine.
  The tube, HV supply and scope amplifier board are modules seated in a
  chassis; the 13 stages are the ones their laws install, in the order
  `modular_assembly.law_chain` derives (the yoke is gone: a lab scope has
  plates). CH1 drives the Y plates and, with the X-Y switch on, CH2 the X
  plates, as a real scope does; JavaScript computes no deflection. The page
  takes its recurrences, batch stages and state columns from `stages.json`.
  turing `claude/half-integer-pow-identity` with `core_contract`'s
  `aliased_outputs` (a pass-through output kept its input a column). In Node
  against `crt_scope_dt.py xy` (440 Hz, 0.5 V on both channels): ellipse
  centre (-1.86, -0.93) mm and semi-axes 27.15 / 35.8 mm, the dt system's
  (-1.864, -0.932) and 27.154 / 35.725; sim 9 ms a frame.
