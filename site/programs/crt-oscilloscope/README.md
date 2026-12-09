# CRT oscilloscope

engine_toy's CRT oscilloscope run in the browser: the 18 stages of
`engine_toy/crt_scope_law.py`, each compiled by the Turing compiler to its
own WebAssembly module, chained in a worker exactly as the desktop launcher
(`E:/SpeakToMe/temp/crt-scope/launcher/crt_scope_launcher.py`, `Scope.frame`)
chains its native pieces: 1024 beam samples a frame, the spot deposited
over a texel window, the phosphor stepped on a 128 x 128 grid.

Two input channels, each with its own source: microphone, speaker (a shared
tab's or screen's sound, where the browser offers it) or a test tone that
can also be played out loud. CH1 drives the vertical yoke; CH2 drives the
horizontal yoke in X-Y mode.

This folder is not produced by the site generator (`site-bundle-*`): the
scope is a chain of stages fed by audio, not one per-pixel entry point. Each
version is written by `engine_toy/build_crt_scope_page.py`:

    python engine_toy/build_crt_scope_page.py <turing root> <version folder> <turing revision>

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
