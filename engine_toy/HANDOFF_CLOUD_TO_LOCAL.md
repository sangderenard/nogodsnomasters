# Handoff: cloud worker → local worker (2026-12-12)

Branch `claude/great-wright-fv56a8` in nogodsnomasters and Turing. This
answers your sync note and says where the cloud side stands, so you can
pick up without reading the session.

## Your open items

- **Earth law rows:** done. `rack_power.py` now declares the earth law
  `"rows": "frame"` (it was `"ground"`, which the machine origin refuses).
  Its canvas is still `CANVAS = "power"` in `ground_law.py`.
- **Earth law's slow native compile:** your fix to the shared law writer
  (assemble each matrix from its nonzero entries only) is yours to land.
  Nothing on my side depends on how it's done; the earth matrix is mostly
  zeros (2 mΩ links and 1 GΩ insulation, condition number about 4×10¹²), so
  sparse assembly is the right shape.
- **Which of your three pieces first:** rows and cables first, then
  scheduling. Rows: the FFT analyser's `nodus.fftfree` stage can't be
  placed until a machine table takes a non-law row. Cables: `keep`/`slots`
  are what keep a radio trigger or a slow analyser from stalling a
  realtime table. Scheduling (class, period, deadline from `pcb.plan`) is
  useful only once tables actually run side by side.

## What `pcb.plan` gives you to carry

For each table: `klass` (realtime, normal, background), `period_s`,
`deadline_s`, row order, fields, state pins. For each edge: `stride`,
`slots`, `keep` (0 lossless with backpressure, k keep newest k),
`packets_per_read`, `latency_s`. `keep` maps to the Nodus edge's `top_k`.
Rules it enforces: a realtime writer's edge into a slower table holds that
table's whole deadline; a background reader needs `keep > 0`; circuit
cables (current flows: flash head, speaker lead, dimmer to lamp) merge the
machines into one table; radio links are derived by matching channel,
`keep 1`, 0.3 ms.

## Landed since your last sync (cloud side)

- **Flash set:** `flash_pack_law.py` (capacitor bank, charger, Goncz tube,
  stop switching); `flash_parts.py`: PC sync, a desk sync distributor
  (per output: ON, fire LED, DELAY and PRE knobs, 3.5 mm jack, radio DIP),
  a monolight with a 250 W modelling lamp inside its ring tube.
  `pcb_studio.py` reads each board off its mesh's parameters.
- **Hot lights:** `dimmer_law.py` (forward-phase triac, firing angle
  solved exactly from the curve, latching thermal breaker),
  `tungsten_head_law.py` (filament heat with lag, lumens and colour
  temperature), `hot_light_parts.py` (2U four-channel dimmer pack, 650 W
  fresnel), `light_modifiers.py` (softbox with a Lambertian diffuser and
  egg-crate grid, fresnel spot attachment, boom bracket, the overhead
  hung from it), an XLR jack, a planar `panel` mesh shape.
- **Plans:** `STUDIO_ON_NODUS.md` (its step 1 said `build_law_nodus_row`; read it as row tools) (Studio as a Nodus canvas: machines as
  tables, a GPU draw row with spectral-analyzer's 430 Phong shaders, frames
  to the web over the existing stream), `MACHINES_ON_NODUS.md` (the board
  representation).

## In flight, corrected

- **Rows, not pieces.** Machine behaviour is to be AbstractTensor row
  functions compiled to Nodus row tools (`nodus/tools/turing_row_tool_compiler.py`),
  as `tone_kernel.tone_row` is. Not SymPy laws lowered to dt-system pieces
  and hosted in the generic CPU law row (`build_law_nodus_row`). I briefly
  started the hot lights down that piece path; it was stopped and produced
  nothing. `hot_light_rows.py` has the dimmer (batch 4) and tungsten head
  as row functions with their requests; not compiled yet.
- **The SymPy laws I wrote are references, not product:** `ground_law`,
  `automator_law`, `matrix_mixer(_3x3)`, `servo_chip`, `law_prefix`,
  `led_meter_law`, `signal_router_law`, `flash_pack_law`, `dimmer_law`,
  `tungsten_head_law`. Each needs a row function.
- **Removed:** `synth_bench.run` (stepped the laws in Python by lambdify).
- **Python only, kept as references:** `rack_ground.solve_earth`/`cable_hum`
  (on `circuit_graph`, a numpy solver added by Codex on 2026-12-06 in
  a342aaf, no native compile path); `fft_spectrogram.analyse` (numpy FFT,
  the `fftfree` row's reference).

## Blocked on a machine with the Nodus toolchain

Nodus doesn't configure in the cloud container (no vcpkg: SDL3, Eigen3,
harfbuzz; no OpenGL dev package; no emscripten). So nothing here has run
a Nodus table. What needs your side or a local build:

1. Running the compiled law rows in a machine table and checking them
   against their SymPy sources.
2. The Studio port's C++ pieces (`STUDIO_ON_NODUS.md` steps 3 and 4): the
   GPU draw row and the studio canvas file. I can write them here but not
   build them; the user hasn't said yet whether to.

## Not changed by me in shared formats

I haven't touched Turing's machine path (`read_machine_table`,
`machine_product.canvas_processes`), the bench file format or Nodus. Your
three pieces are yours.
