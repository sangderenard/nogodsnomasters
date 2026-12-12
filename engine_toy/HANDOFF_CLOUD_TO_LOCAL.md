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

**Unfinished in the cloud container (2026-12-12, end of session):**
- Song recording (above): lowered, but the host refused the master clock's feed rows.
- Board bake of the whole catalogue (`front_panel.fit` + `back_panel.fit` on every machine): the first run hit its
  time limit with its output buffered; a rerun writing one line per machine was started but won't finish here.
  Not checked: which machines fail to fit or leave nets unrouted.
- Power room renders with the start wiring: both came out blank (empty background) with the four racks in the room; the room without racks rendered before. Likely the page gives up on the ~21k-node assembly; not investigated.
- Power room: engine-sim crank ↔ `gen_rpm` / `gen_shaft_nm` binding, and the room's `load_w` from the racks'
  budgets.
- Older: max-quality re-renders of every configuration; monolight and hot-light meshes as Studio's lights; the
  photo set's machines as Nodus tables in Studio.

## New since the last handoff (cloud, landed on the branch)

- **Synth rack machines:** master clock, step sequencer, beat machine, arpeggiator (scale ROM chip), MIDI DIN set
  and MIDI interface, CV override DB-25s with snake, breakout and front patch plate.
- **Recording:** the A/V sampler takes composite video on REC IN (a sync detector marks video frames) and has an
  RJ45; the cassette four-track (2U: four tracks, per-track and ALL REC/PLAY, RCA and BNC in parallel on the
  back, a LINK DA-15); the tape-sync mixer (2U: four LINK sockets, COUNTER, deck strips, ALL PLAY/STOP, LOCATE)
  and its LINK cable (`cable_factory` "da15-plug"); a tape bench (mixer + two decks).
- **`bench_laws`:** a cable whose two ends are multi-way connectors (both parts carrying `law_ports`) joins every
  wire both name; an in end's `delay_frames` carries over. The LINK's status wires are a frame late.
- **Edge laws on `PREVIOUS`:** sequencer, arpeggiator, beat machine and flash pack read their inputs' previous
  sample through the module's `PREVIOUS` (the table's own longer field) instead of a copied state column, which
  the row builder refused ("columns [...] are not in the law's ABI").
- **Boards for every machine:** `back_panel.fit` (every back jack on one board inside the back, a ribbon to the
  main board; a D-sub's grounds shared, spares unconnected; a board with a jack or two runs on until its header
  fits) and `front_panel.fit` (every knob, fader, button and LED on boards behind the panel, split round displays
  and media holes). The catalogue fits both on every machine. `board_layout.route` keeps routed boards in
  `baked_boards/` by their design.
- **Strip-chart recorder (3U):** `plotter_parts`, `plotter_law` (arc compensation, voice coil with slew limit,
  each pen's delay to the common time line) and `plotter_rows.pen_delay_row` (a Nodus row, not compiled here).
- **Plan:** `PLAN_VST_HOST.md`, a generic VST3 host row and the plugin-host machine around it. Not started.
- **Modular synth:** `modular_parts`, four Eurorack-format modules (3U, 5.08 mm HP, 10-pin power header) whose
  boards carry `voice_law`, `lfo_law`, `quantizer_law` (its scales from the scale ROM) and `panner_law`
  (`modular_laws` holds the three new laws); a 19-inch 3U case (rails, cheeks, a 16-pin bus board) as a
  configuration, and 3.5 mm patch cables (`modular_parts.patch_cable`) whose runs bind through `bench_laws` like
  BNC cables. The default row comes patched: 7 cables, nothing unmodelled.
- **Envelope unit (2U):** the first colour touch-screen machine. `envelope_law` (ADSR with CURVE, END, stage lamps,
  and the touch stage: a press grabs the nearest handle, the drag drives the knobs' servos through TARGET_k and
  DRIVE_k, the automation port's SET/RELEASE frames), `envelope_rows.envelope_screen_row` (a Nodus row drawing
  the 480 x 272 RGB frame from the knobs, 30 a second; not compiled here), and `lcd_display.lcd_module`'s new
  rectangular screens, `frame` declaration and touch layer.
- **UPS harnesses:** `ups_harness.fit`, Molex Mini-Fit Jr pairs on the boards and the mains and DC wiring between
  cord, breaker, boards and outlets, in all three UPS models.
- **Battery cells as a row:** `battery_cells.CELL_ROW_SOURCE` / `row_request` (matches `cell_step` exactly on the
  numpy backend; not compiled here).
- **EMT conduit:** `conduit_parts`: trade sizes with their bender radii, sticks with couplings, bends, set-screw
  connectors, straps by the code's spacing, 4" square boxes with blank or duplex covers and knockouts;
  `conduit_run` lays an orthogonal run from points; `emt-demo` in the catalogue. New material `galvanized-steel`
  (Turing catalogue `metal_galvanized`).
- **Power chain:** `power_chain_law` (`CANVAS = "power"`; stage `transfer` picks utility, the generator once it has
  run good for its dwell, or the inverter; stage `supply` gives the panel voltage, the load and bank currents and
  the lamps). Machines in `power_room_parts`: the transfer switch (carries the law), the inverter/charger, the
  generator, and `power-room`, which composes them on a wall with EMT, the 48 V car-battery bank and the outlet
  the rack's strip plugs into. The generator's ON/OFF (`gen_run`) is on the generator but read by the switch's
  law: it needs a control cable or a cross-machine binding, which the bench does not have yet.
- **Power room** (`power_room_parts.py`, catalogue `power-room`): utility meter (`utility_kwh` from the law's
  `meter` stage), transfer switch, inverter/charger, battery bank, a generator whose engine is the engine-sim
  catalogue's `genset-420cc-ohv-single` (flyweight governor with droop, added to `engines.py` and
  `engine_cycle_sim.py`; drawn from engine sim via `engine_bay.py`), and the synth, scope, fabricator and photo
  racks on duplex boxes. EMT runs are fill-checked (`conduit_parts.fill`, 53/31/40 %).
- **Generator two-wire start:** the transfer switch's dry contact (`ats_start`, closes `ats_start_delay_s` after
  the utility drops) runs in its own 1/2" EMT (18 AWG, Class 2 apart from power) to the inverter/charger's
  AGS IN, paralleled there with its own AGS relay (latches at `ags_start_v` 48 V, releases at `ags_stop_v` 54.4 V);
  its START OUT (`gen_start`) goes by an 18/2 cable to the generator's 2-WIRE START strip. The generator switch is
  OFF / RUN / AUTO (`gen_mode`). Law stage `start`. Rack UPSes are not linked: they have no generator-start relay.
- **Open binding for whoever runs the power canvas:** the engine-sim crank and the law's `gen_rpm` /
  `gen_shaft_nm` (engine rpm into the law, shaft torque back as crank load) are not wired between the two yet;
  the room's `load_w` is still a flat 300 W rather than the racks' budgets.
- **Cable factory inlines:** `cable_factory` now makes a BNC barrel, an inline 20 dB pad (its element carries the
  50-ohm T arms) and a ferrite (common-mode impedance, does not cut the run) besides the fuse; each adds a node.
  Inlines sit by length along the run. `cable-tray` shows them. Status of the whole plan:
  `PLAN_CABLES_CONDUIT_POWER.md`, last section.
- **Conduit fill:** `conduit_parts.fill` (NEC chapter 9); `conduit_run(conductors=[AWG, ...])` refuses an overfull run.

### Row requests waiting for a compile (none compiled here)

| Row | Request | Batch |
|---|---|---|
| `plotter_rows.pen_delay_row` | `plotter_rows.row_request(dir)` | 4 pens |
| `envelope_rows.envelope_screen_row` | `envelope_rows.row_request(dir)` | one frame, [272, 480] per colour |
| `battery_cells.cell_row` | `battery_cells.row_request(dir, batch=n)` | every cell on a canvas |
| `hot_light_rows` dimmer, tungsten | `hot_light_rows.row_request(...)` | 4, 1 |

### For you (found here)

- **Nodus on Linux:** `machine_table.cpp` fails to compile with a `uint64` type mismatch (an `unsigned long` vs
  `unsigned long long` overload on Linux). Here it was compiled with `-fpermissive -w` to get a build; it wants a
  real fix in Nodus.


## Audio rack: every machine, in detail (cloud, 2026-12-12)

All are in the `studio_parts` catalogue and the synth rack (`synth_rack_parts.synth_rack()`). Every law is SymPy
source for the compiler; none is stepped in Python. Panels are on `front_panel.fit` boards and backs on
`back_panel.fit` boards unless said otherwise.

| Key | Size | Law (stages) | What it is |
|---|---|---|---|
| `master-clock` | 1U | `clock_law` | BPM, swing, meter; spectral-analyzer's `WarpCurve` as a piecewise-linear map; CLOCK OUT plus CLOCK 1/2, RESET, RUN; 24 PPQN to MIDI |
| `step-sequencer` | 2U | `sequencer_law` | 16 steps (pitch knob, gate switch, LED), LENGTH, DIRECTION, SCALE (scale ROM), the four probabilities; PITCH (1 V/oct), GATE, DE-9 automation out (SET frames) |
| `beat-pattern` | 3U | `beat_law` | 8 tracks x 16 lit step buttons (kick, snare red), LEVEL and probability per track, IMPROV; 8 TRIG outs |
| `arpeggiator` | 1U | `arp_law` | `ArpeggioRule` on the panel: ROOT, SCALE, PATTERN, OCTAVES, ACCENT, DIV, LEGATO, 8 step lamps; ROOT IN (1 V/oct); PITCH, GATE, VELOCITY |
| `midi-interface` | 1U | `midi_law` | DIN IN / OUT / THRU (6N138 opto, 5 mA loop, `midi_card`), CHANNEL (OMNI, 1-16), CC, BEND, GLIDE; running status, clock bytes inside messages, sysex skipped; note-on vel 0 = off, last-note priority; pitch, gate, velocity, CC and clock outs, CV on DB-25s |
| `cassette-fourtrack` | 2U | `fourtrack_law` (tracks, mix) | four tracks, per-track and ALL REC / PLAY, cassette in a proud well; RCA and BNC in parallel for TRACK IN, TRACK OUT, MIX OUT; DA-15 LINK |
| `tape-mixer` | - | `tape_mixer_law` (transport, mix) | one DA-15 LINK socket per deck (RS-422 each way: transport commands in, position/running/armed out, clock pair, presence line); `tape_mixer_parts.link_cable` |
| `stereo-sampler` | half width | `crt_sampler` (sampler, led) | the A/V sampler: REC IN L / R and composite video (yellow) with a sync detector marking frames; small stacked buttons; back on the connector grid with an RJ45 |
| `strip-chart` | 3U | `plotter_law` (pens) | four voice-coil pens behind glass, tube-fed ink, supply and take-up spools, incandescent lamps; arc compensation, slew limit, per-pen delay; `plotter_rows.pen_delay_row` |
| `envelope-unit` | 2U | `envelope_law` (envelope, touch) | ADSR with CURVE and END, 480x272 colour TFT touch editor whose drags drive the servos (`envelope_rows.envelope_screen_row`) |
| `cv-patch-plate` | 1U | - | the front patch plate for the CV OVERRIDE DB-25s |
| modular voices | - | `voice_law` (note, oscillator, envelope, voice), `lfo_law`, `quantizer_law`, `panner_law` | groundwork for the spectral-analyzer modular parts; not yet on a machine |

**Shared pieces:**
- **Scale ROM** (`scale_rom.py`): a `rom` memory medium in `pcb.py` (keeps its image unpowered, refuses writes
  once loaded); one 177-byte image on a 2 KiB chip holds the scales, arpeggio patterns and accent curves. The
  sequencer, arpeggiator and quantizer read their tables from it.
- **Servo card** (`servo_card.py`, `servo_chip.py`): RS-422 at 38,400 8-O-1; SET (12-bit targets, HOLD flag),
  RELEASE; AM26LS31/32, ATmega328P frame decoder (a Python chip in a socket), MCP4922 DACs, MCP3208 ADCs, L272
  servo amps, LM4040 4.096 V reference; the loop's dead zone, clutch slip and release come from the parts. A
  plugged CV OVERRIDE line sets its control directly and the knob turns to follow.
- **CV override** (`cv_override.py`): two DB-25s on the triple oscillator's back (24 front BNCs packed across the
  front as well), `cable_factory.db25_breakout` snake with BNC tails, and the patch plate.
- **Automation test:** clock -> sequencer / arpeggiator lanes -> SET frames on the RS-422 line, 24 frames each,
  none dropped; at 1/16 notes the knobs can't keep up (0.67 s full travel), so fast changes belong on CV.

**The song** (`song_bench.py`, host `hosts/record_bench.cpp`): master clock at 112 BPM into the sequencer,
arpeggiator and beat machine; sequencer bass to oscillator 1, arpeggio to oscillator 2, kick and backbeat to the
matrix gains, all through the CV OVERRIDE breakouts; matrix outputs 1 / 2 into the sampler's REC IN L / R; the
take is the sampler drive's TAKE L / R written out by the host.

**Song status:** never yet recorded.
- First lowering failed after 34 min: `step-sequencer: no stage reads input lane_1_channel`. Each automation
  sender (sequencer, arpeggiator, beat machine, MIDI interface, automator) had its outgoing lanes and its own
  servo IN lanes on the same `lane_k_*` columns. Fixed in 4e3238d: senders write `send_k_value` /
  `send_k_channel`; the OUT port's law ports keep the names `lane_k_*` (cables pair ports by name) and carry
  `send_k_*`.
- The second lowering (after the fix) completed: 6 machines, 5 cables (`song-bench.machine-bench.txt`). Recording
  it with a `record_bench` built at 14:20 (before today's nodus merge) failed at once:
  `FAIL master-clock: the feed rows`. Not investigated; first rebuild `record_bench` against current nodus. To redo
  the lowering:
  `machine_origin.write_origin(song_bench.bench(), <origin>, [])`, then Turing's
  `tools/build_machine_bench.py <origin> <out> --rate 48000 --nodus <nodus tree>`; then build `hosts/record_bench`
  against the nodus libraries, run 30 s with `--sampler`, and check TAKE L / R is not silent.
- Edge laws hold their input's last state (`PREVIOUS`); upstream may already handle pass-through columns, so check
  which the built tables use.
- This bench now includes the sampler's composite video REC IN.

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

Nodus now builds here for headless use (SDL3 from source, shims for the rest, Ninja; the targets
`nodus_headless`, `canvas_tables_static`, `nodus_runtime`, `nodus_python_row`, `nodus_tensor_core`), enough
for the recording host `hosts/record_bench.cpp`. The GPU, web and emscripten builds still don't.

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
