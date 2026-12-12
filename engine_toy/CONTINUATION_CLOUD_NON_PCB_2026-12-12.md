# Continuation: the cloud worker's non-PCB work, handed to the local worker

Branch `claude/great-wright-fv56a8` in nogodsnomasters (at 6d150f5 when
this was written) and in Turing (40afc6c). Everything below is pushed.

The cloud worker keeps the **PCB board work** (`pcb.py`, the UPS's boards
and chips, the logic layer, board layout, the UPS's internal harnesses).
Everything else built on this branch is listed here for you to take on,
and to **review**. The rules it was built under (the user's) are at the
end; please hold it to them.

`HANDOFF_CLOUD_TO_LOCAL.md` still holds the contract between us (what
`pcb.plan` hands the machine path: classes, periods, deadlines, edge
slots and `keep`) and your three machine-path pieces. This report doesn't
repeat that.

## How to run things

    export PYTHONPATH=/home/user/nogodsnomasters/engine_toy:/home/user/Turing:\
    /home/user/Turing/examples:/home/user/Turing/examples/meowdoku
    # + :/home/user/spectral-analyzer for the earth and rack tests

* **Every catalogue machine:** `studio_parts.instrument_builders()`. All 63
  built clean at 6d150f5 (about 3.5 minutes).
* **A photo:** `cd engine_toy/preview_camera; python3 snap.py <catalogue key or
  file.pkl> out.png yaw= pitch= fit= tx= tz= detail=full lights=emit w= h=`.
  `detail=full` prints the pixel-font labels. A pickled machine works as
  the key.

## What is built, by area

### Rack synth and lab instruments
* `synth_rack_parts.py`:
  * the triple oscillator (three tone inserts and a 3x3 matrix with a
    master LEVEL/OUT column, in a real 2U);
  * matrix mixers, band split/combine;
  * `rack_chassis(..., full=True)`: a body that fills its units (UPSes and
    packs only; every other instrument keeps its 6 mm margin).
* `lcd_display.py`: the 64x64 LED screen (nearest-neighbour stripe
  texture) and the 2U FFT analyser that carries it.
  * `fft_spectrogram.fftfree_config` writes the `nodus.fftfree` row's
    40-word configuration.
  * `fft_spectrogram.analyse` is a numpy **reference** for that row's
    output, not a runtime.
* `led_parts.py`: square-LED VU meter, router activity arrays, dark
  lenses when off, mid-level states.
* `panel_controls.py`:
  * keyed rotary shafts, metal-tab faders, knob meshes with set screws;
  * `panel_adjusters.py`: recessed trimmers and DIP switches.
* `automation.py`, `automator_parts.py`, `automator_law.py`:
  * every control is servo'd;
  * every machine with controls has a DE-9 automation port (Sony 9-pin
    RS-422 pinout);
  * the 2U automator: 8 lanes, each with a CV in, a CHANNEL switch and a
    DEPTH knob; SLEW trimmers on its back.
* `synth_bench.py`: the bench (non-rack) stack of triple oscillator,
  analyser and automator. **Meshes and cables only:** its Python stepping
  (`run`, lambdify) was removed on the user's order.

### Rack infrastructure
* Backs, on `connector_grid.py` (like connectors grouped into rectangles,
  white lines, label spaces):
  * full, slim, lip and bezel backs;
  * flush countersunk side screws;
  * slide taps by depth; rear support angles and slides
    (`crt_bench._rack_support`).
* `rack_power.py`, `mains_detail.py`, `power_strip_law.py`:
  * moulded cord ends, the strip's breaker and its wall cord;
  * UPS-fed racks: the strip on a backed outlet; added strips via
    `aux_strips`.
* `rack_ground.py`, `ground_law.py`:
  * green CHASSIS screw blocks on every back, earth straps to the rack's
    bar;
  * the earth law: fitted flags hold empty slots; chassis couple by stray
    capacitance (condition number 3.4e12 down to 3.4e3).
  * `rack_ground.solve_earth`/`cable_hum` is a **Python reference** (on
    `circuit_graph.py`, Codex's numpy solver, 2026-12-06 a342aaf).
* `rack_parts.py`, `crt_bench.py`:
  * the 1U BNC patch panel takes front-to-back patches; a brush panel as
    an alternative;
  * enclosed or open racks;
  * `floor_rows` (heavy gear at the bottom);
  * **new `extras(doc)` hook** on `racked_bench`: placements made from
    where the composed rack's ports turned out to be (the battery bank,
    harnesses).
* `rack_cabinet.py`: the cabinet with a smoked glass door.
  `photo_cabinet.py` is a 12U cabinet:
  * the rack sync distributor and the 4-channel dimmer;
  * a UPS at the floor, its strip on a backed outlet, an added strip on
    the pass-through;
  * catalogue variants `/open`, `/48v-string`, `/two-packs`,
    `/packs-and-string`, `/lithium`.

### Connectors, cables, the cable solver
* `connector_bin.py`, the parts bin:
  * BNC (one shared front for panel, inline and board), RCA, phone
    1/4 and 1/8 (mono and stereo), banana;
  * RJ45/RJ11, Molex (any pinout), D-sub (any shell, either gender,
    inline or panel);
  * TOSLINK with a lit port, PC sync, ring and spade lugs, loop and hook
    wire ends, speaker spring terminals;
  * IEC C13/C19 outlets, fuse holders, push, magnetic and DC breakers;
  * Anderson SB50, IDC headers and ribbon;
  * battery SAE posts, post clamps, MIDI fuse holder;
  * BNC-RCA adapter, pad, ferrite clamp.
* `connectors.py`: the connector classes (gender, mating, metrics) over
  the bin.
* `bench_cables.py`, `cable_bake.py`:
  * patch cables with strain reliefs, colour bands dealt from a palette on
    both plugs, and masking-tape cord labels (one label, shown at both
    ends);
  * right-angle plugs where a straight one would kink;
  * `cable_bake`, the relaxer: AbstractTensor on the numpy backend,
    damped, annealed rest lengths, batched over cables; it bakes rest
    shapes into `cable_bakes/` (gitignored).
* `cable_factory.py`, **a start**:
  * `CableSpec` (conductor, two `End`s, route, `Inline`s) builds a `Cable`
    (parts plus a schema of lengths, copper, contacts and inline
    elements);
  * a `Harness` is several cables plus a shared connector; its schema
    rides its first part as `harness_schema`;
  * ends: post-clamp, ring-lug, sb50-contact; inline: midi-fuse.

### Studio, photography, lighting
* `flash_pack_law.py`: the capacitor-discharge flash pack law (SymPy,
  reference).
* `flash_parts.py`:
  * sync distributor, desk and rack forms: 3.5 mm outputs, per-output
    DELAY knobs, 1/2/3 FLASHES (pre-flashes), radio channel DIPs, an
    optional ANALYSIS BNC on the back;
  * monolight: rear panel controls, a ring tube around a modelling lamp,
    a thin spun reflector, a yoke;
  * PC-sync connector.
* `hot_light_parts.py`:
  * the 4-channel forward-phase dimmer pack (faders, MODE switches);
  * the tungsten fresnel.
  * Laws in `dimmer_law.py` and `tungsten_head_law.py` (SymPy references);
    row functions in `hot_light_rows.py` (AbstractTensor, **not
    compiled**).
* `light_modifiers.py`:
  * softbox and octa (Lambertian diffuser, egg-crate grid), fresnel
    attachment, boom bracket;
  * `hung_head`: a configuration placing existing machines whole.
* `STUDIO_ON_NODUS.md`: the plan for porting Studio into the nodus
  engine. Not started: nodus doesn't build in the cloud container.

### Power: UPS meshes, batteries, packs
* `ups_parts.py`: three UPSes:

  | Model | Size | Battery | Bus |
  |---|---|---|---|
  | 1000 LFP | 1U | 32700 cells | 51.2 V |
  | 1500 VRLA | 2U | AGM blocks | 48 V |
  | 3000 VRLA | 3U | AGM blocks | 96 V |

  * All three now have an EXT BATTERY SB50; the 1000 got one by going to
    3 backed outlets.
  * Big LED segment readouts in blue, red or green; front buttons; backed
    and pass-through outlets.
* `car_battery.py`: a group 31 battery (posts with ports, prints; it names
  its cells) and a steel tray bank.
* `battery_cells.py`:
  * the cell law in AbstractTensor (Peukert, piecewise OCV knots);
  * `CellBank`: every cell a row of one state tensor, a **prototype** of
    the batched cell row.
* `battery_pack.py`: rack expansion packs, each registering its battery
  with `battery_cells`:

  | Pack | Size | Contents | Rating |
  |---|---|---|---|
  | `pack-48-vrla` | 2U | 8 blocks, 2 strings | 48 V 18 Ah |
  | `pack-96-vrla` | 3U | 16 blocks | 96 V 18 Ah |
  | `pack-51-lfp` | 1U | 48 cells, 16S3P, with BMS | 51.2 V 18 Ah |

* `battery_harness.py`:
  * the car string beside the cabinet: post-clamp jumpers, + lead through
    a 60 A MIDI fuse, both leads in at the open back to an SB50;
  * `last_open_port` (the last chained pack's CHAIN, else the UPS);
  * `pack_cables` chains racked packs;
  * `ExternalBatteries`/`ExternalString`/`ExternalPacks`: groups in
    parallel, each batteries in series plus its copper, one `CellBank`.
  * The UPS's DC solve takes these on its EXT BATTERY port (that part is
    PCB-side: `ups_circuit.dc_path`, BT2).

### Drawing and print
* `print_labels.py`: a 5x7 pixel font as decals:
  * silkscreen, chip marks, panel legends, connector labels, cord flags;
  * legends drop below a knob's scale or a fader's slot.
* `schematic_sheets.py`: front and back panel sheets for **every**
  catalogue machine (empty faces and hull-less assemblies handled), plus
  pinouts and netlists where a machine has boards.

### Docs written on this branch
* `MACHINES_ON_NODUS.md`: chips, traces, cables, tables, canvases; the
  three chip kinds.
* `STUDIO_ON_NODUS.md`.
* `PLAN_CABLES_CONDUIT_POWER.md`: cable factory, EMT conduit, the
  battery/generator chain.
* `HANDOFF_CLOUD_TO_LOCAL.md`.

## Open work (yours now, unless the user says otherwise)

**Photo set**
1. The radio transmitter for the photo cabinet (promised, not built).
2. Laws: the camera shutter, and the sync distributor's delay and
   pre-flash logic. The flash pack's radio, slave and pre-flash inputs.
3. Studio light-gain calibration: the head's radiant watts to Studio's
   unitless emission needs one reference constant. **The user has to pick
   it**; it was asked and not yet answered.
4. Monolights and fresnels as Studio's lights; the photo cabinet in place
   of Studio's stage programmer (`STUDIO_ON_NODUS.md` steps).

**Meshes**

5. Detailed speaker spring clip.
6. Trimmer and DIP recesses are drawn **proud** of the panel; the real
   5 mm depth is recorded on the part. Panels have no holes yet.
7. The automator-to-instrument automation link isn't drawn as a DE-9
   cable.
8. Studio photos don't draw the spectrogram screen (only the preview
   camera overlays it).
9. The mono screen fallback washes out to beige.
10. The print font has no lowercase ("Hz" prints "HZ").

**Cables and power**

11. Move the patch, mains and earth cables onto `cable_factory` (they use
    their older builders). More ends (BNC, RCA, IEC, banana) and inlines
    (pad, choke, Y, union, inline chip adding a node).
12. EMT conduit, fittings, boxes; fit onto the desert outpost's runs and
    outlets (`station_powerplant.py`, `electrical_distribution.py`,
    `electrical_hardware.py`). Plan in `PLAN_CABLES_CONDUIT_POWER.md`.
13. Generator, transfer switch, charger, inverter as power-canvas content.
    The target: a rack on batteries that a generator recharges.
14. Battery approximations:
    * **Shared copper:** the string's current really shares the pack
      cables with the packs' own; `ExternalBatteries` gives each group its
      own series copper.
    * **Pack lamps:** they show their build-time charge.
    * **UPS runtime readout:** it ignores external batteries. That reading
      is firmware, PCB-side; the cloud worker takes it.

**Renders**

15. The max-quality re-render of every rack configuration (task #4,
    waiting on the user).

**Compile side** (deferred by the user while nodus gets general work)

16. Compile the hot-light rows (`hot_light_rows.py`) with
    `nodus/tools/turing_row_tool_compiler.py`, the route
    `tone_kernel.tone_row` took.
17. Rewrite as AbstractTensor row functions the SymPy laws listed in the
    handoff: `ground_law`, `automator_law`, `matrix_mixer(_3x3)`,
    `servo_chip`, `led_meter_law`, `signal_router_law`, `flash_pack_law`.
18. The earth law's slow native compile (sparse matrix assembly in the
    shared law writer): already yours.
19. Studio port's C++ GPU render row and canvas file. Unassigned; needs a
    machine where nodus builds.

## Please review

Things worth a second pair of eyes, roughly by risk:
* **Shared-code changes** others depend on:
  * `light_table_scene.compose`: now rotates panel corners, swept paths
    and keyed axes; this changes any composed scene with rotated panels.
  * `crt_bench.racked_bench`: the `extras` hook, floor rows, aux strips,
    the UPS supply.
  * `rack_power.py`, `connector_bin.py`, `led_parts.py`,
    `studio_materials.py`, Turing's `material_catalog.py`: new materials
    and inks.
* **`ground_law.py` and `rack_ground.py`:** the stray-capacitance model
  and the fitted columns. Check the law against `solve_earth` when you
  compile it.
* **`cable_bake.py`:** the solver was changed several times on the user's
  direction:
  * simple damping, a tiny damped stretch, rest lengths annealed at the
    end;
  * it should be batched over cables;
  * check no Python per-point loops remain in its hot path.
* **`battery_cells.cell_step`:**
  * is it a clean AbstractTensor function, ready for the row compiler?
  * the Peukert form (`I * (I/I_ref)^(k-1)` through exp/log);
  * the charge efficiency on negative current.
* **Python left in as runtime:** anything that steps a law or solves in
  Python and is used outside tests (it should only be reference or
  prototype). Known and labelled: `fft_spectrogram.analyse`,
  `rack_ground.solve_earth`, `battery_cells.CellBank`,
  `battery_harness.ExternalBatteries`, and the PCB side's
  `ups_circuit`/`ups_chips`.
* **Plausibility:** anything that isn't a plausible real technology.
* **Tests not run lately:** the whole catalogue builds, but the wide suites
  (rack support, bench instruments, light table scene) last ran several
  commits ago.

## The user's rules (hold the work to these)

* **Nodus:** everything programmatic is nodus content: rows, tables,
  canvases. Python and SymPy are compile sources, references or
  prototypes only. Behaviour goes into AbstractTensor row functions
  compiled to nodus row tools, not dt-system pieces in a generic law row.
* **Machines:** machines are Python objects (preferred), and a
  configuration composes existing machines whole.
* **The compiler:** it is a library and has no command line; the wrappers
  around it are agent-written. Don't judge its speed.
* **Testing:** don't spend hours testing the user's working system.
* **Plausibility:** only plausible hardware, with precedent.
* **Git:**
  * commit and push only to `claude/great-wright-fv56a8`; no PRs unless
    asked;
  * no model identifiers in commits;
  * commit messages end with the Co-Authored-By and Claude-Session
    lines.
