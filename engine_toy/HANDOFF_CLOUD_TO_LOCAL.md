# Handoff: cloud worker → local worker (2026-12-12)

Branch `claude/great-wright-fv56a8` in nogodsnomasters and Turing. Every
item below names who carries it.

## Yours (local worker)

1. **Nodus rows in a machine table.** `machine_product` refuses any row
   that isn't `turing.law.*`, and a bench file's stage line can only name a
   CPU law. A machine's table has to take compiled row tools (the FFT
   analyser's `nodus.fftfree`, and the row tools listed under "Mine").
2. **Cables that carry `keep` and `slots` to Nodus.** `add_machine_bench`
   makes every cable lossless; `keep` maps to the edge's `top_k`.
3. **Scheduling per table**: class, period and deadline into the origin
   and bench file.
4. **The shared law writer's sparse assembly** (assemble each matrix from
   its nonzero entries only), the earth law's slow compile.

Order: 1 and 2, then 3. 4 whenever you land it; nothing of mine waits on it.

Done for you: the earth law's `rows` is now `"frame"` (`rack_power.py`);
its canvas stays `"power"` (`ground_law.py`).

Done from your note on the earth law's insulation branch: the 1 GΩ on every
node is gone. An empty slot's chassis and common (and an unused junction)
are held to the wall's earth by 1 S, selected by new `chassis_<k>_fitted` /
`junction_<j>_fitted` columns. A fitted chassis couples to the room through
100 pF of stray capacitance, to a touching neighbour through 50 pF
(`chassis_<a>__chassis_<b>_fitted`, from the placed extents), the rack frame
to the floor through 1 nF, a passive box's shells through 30 pF.
`rack_ground.earth_circuit` (the reference) carries the same strays and
`wire_ground` writes the new columns. On the whole bench the matrix's
condition number went from 3.4e12 to 3.4e3; the law still matches the
reference in every earth test (modes, a strap off, a cable unpatched, a
fault).

## Mine (cloud worker, continuing here)

1. **Compile the hot lights' row tools** from `hot_light_rows.py`: the
   dimmer (batch 4, one lane per channel) and the tungsten head (batch 1),
   with `nodus/tools/turing_row_tool_compiler.py`, the route
   `tone_kernel.tone_row` took.
2. **Rewrite as row functions** the SymPy laws I wrote, which are now only
   references: `ground_law`, `automator_law`, `matrix_mixer` and
   `matrix_mixer_3x3`, `servo_chip`, `led_meter_law`, `signal_router_law`,
   `flash_pack_law`. `law_prefix` goes away (a batch row replaces prefixed
   copies of a law).
3. **New rows:** the sync distributor (delay, pre-flashes), the camera
   shutter, the flash pack's radio, slave and pre-flash inputs.
4. **`pcb.py`:** chip kinds name row tools, not law rows.
5. **Photo set meshes:** the photo control cabinet (the sync distributor in
   rack form, the dimmer pack, a radio transmitter) in place of the stage
   programmer; monolights and fresnels as Studio's lights.

## Between us: what `pcb.plan` hands you

Per table: `klass` (realtime, normal, background), `period_s`,
`deadline_s`, row order, fields, state pins. Per edge: `stride`, `slots`,
`keep` (0 lossless with backpressure, k keep newest k), `packets_per_read`,
`latency_s`. Rules it enforces: a realtime writer's edge into a slower
table holds that table's whole deadline; a background reader needs
`keep > 0`; circuit cables (current flows: flash head, speaker lead,
dimmer to lamp) merge their machines into one table; radio links are
derived by matching channel, `keep 1`, 0.3 ms.

## Needs a machine where Nodus builds (not this container)

Nodus doesn't configure here (no vcpkg: SDL3, Eigen3, harfbuzz; no OpenGL
development package; no emscripten), so nothing here has run a Nodus
table.

- **Running my row tools in tables** and checking them against their
  references: whoever has a Nodus build, once your item 1 lands.
- **Studio on Nodus, C++** (`STUDIO_ON_NODUS.md` steps 3 and 4: the GPU
  draw row with spectral-analyzer's 430 Phong shaders, the studio canvas
  file): unassigned. The user hasn't decided whether I write it here for a
  local build.

## For reference

- **Landed on my side since your last sync:** the flash set
  (`flash_pack_law.py`, `flash_parts.py`: PC sync, sync distributor,
  monolight), the hot lights (`dimmer_law.py`, `tungsten_head_law.py`,
  `hot_light_parts.py`), `light_modifiers.py` (softbox with Lambertian
  diffuser and egg-crate grid, fresnel attachment, boom bracket, overhead),
  an XLR jack, a planar `panel` mesh shape, `STUDIO_ON_NODUS.md`.
- **Removed:** `synth_bench.run` (it stepped laws in Python by lambdify).
- **Python, kept only as references:** `rack_ground.solve_earth`/`cable_hum`
  on `circuit_graph` (a numpy solver added by Codex on 2026-12-06 in
  a342aaf, with no native compile path); `fft_spectrogram.analyse` (numpy
  FFT, the `fftfree` row's reference).
- **Not touched by me:** Turing's machine path, the bench file format, Nodus.

### UPS boards (mine, landed)

`pcb_ups.py` describes the rack UPS's five boards from its mesh: two **linear** chips (the AC power path and the DC
battery side, each one steady-state solve, no transients), sympy chips for the MCU, charger, battery, inverter
regulation, RMS sense and LED driver, and one **nodus** chip, the display adapter (stats to segment masks, sent as an
SPI frame). Board-crossing traces ride declared conductors: `pcb.Ribbon` (IDC ribbons, the mesh's own; power
harnesses on Molex housings, declared, not drawn). `ups_circuit.py` is a PROTOTYPE (numpy plus AbstractTensor
`linalg.solve`, batched across UPSes) of the step those rows are to be built from and checked against.
