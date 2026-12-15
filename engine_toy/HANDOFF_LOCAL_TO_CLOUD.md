# Local to cloud handoff

## Studio integration, December 14

### Learning rack and native NN chip

The laboratory's new rack row has an AbstractTensor assembler, Adam-izer,
Dataset machine, small-graph evolution station, and NN Chip Assembly carrier.
`learning_rack.py` defines the casework, power hookup, rear sockets, recessed
controls, and routed carrier. The forward, backward, optimizer and removable
loss cards have their own 20-contact pinouts. `adamize` verifies and pairs
the reverse chip before it submits the carrier through the Fabricator's
normal etcher and assembler queue. `burn_nn_chip` publishes the compiled
machine table from the seated products.

`learning_chips.py` retains the authored Python function and checks its LLVM
forward result against eager AbstractTensor execution before accepting the
chip. Adam-izer emits Turing's ProcessGraph VJP with an explicit seed and checks
the gradient against eager directional derivatives. The loss card goes through
its own native compile and parity check. NN assembly checks the seated
products and uses Turing's native Adam loop for accumulation and clipping.
The existing Nodus table compiler joins inference and training into one
adoptable LLVM row. The machine table exposes an F64 learning level and sends
the current committed parameter tensors through named `weight_updates.*`
outputs. Accumulation and clipping are fabrication-time settings for this
LLVM product. The default loss is MSE. The small-graph evolution station can
toggle one synapse of a mask with up to 64 synapses. The Dataset machine
accepts named float64 NPZ minibatches in a folder or ZIP.

The proof uses a two-output linear network and two minibatches. The native
machine received cold and hot learning levels through its input FIFO. Cold
inference matched the reference and held the weights. Hot accumulated two
minibatches into one clipped Adam update and delivered changed weights
through the output FIFO. The carrier and all four daughterboards routed
with zero unrouted nets. The Fabricator queue check reached the revision-pinned
etcher and assembler steps. The full house mesh includes all five rack units.

The in-game installation flow still needs to bind the rack's physical chip
sockets and panel controls to the certified products, connect the Dataset
drive to the feed rows, and hand the authored job ports to the Workbench and
Fabricator. The native NN product and the machine table can already be loaded
and tested headlessly. Play currently runs the previously installed build.

### Wall placement and structural card contracts

Equip the printed wall sheet, aim at a level indoor floor and press **E**. The
ghost stays in place while the site holds the sheet. Bring the three stock
bundles and a fastener pack from the garden shed and use each one on the ghost.
Use the claw hammer, pneumatic nailer with compatible collated stock, or a
Phillips driver with a compatible screw pack. The edition records simulated
work time, installed penetration and the wear charged to that tool.
**Backspace** while aiming at the ghost returns the sheet
and deposited bundles. An invalid floor or failed edition build leaves the site
available for recovery. The existing house authoring worker builds the edition.
The reload matches inventory identities, restores dynamic pickups and rebinds
their item references before restoring the hotbar.

The Blueprint Desk carrier has separate unpopulated Rigid Body and Breakage
expansion sockets. The build publishes the current edition's structural member
keys and original component identities in the Blueprint library's
`structure.json`. The rigid-body load is inward soil pressure in pascals,
world-space unit normal, contact area in square metres, downward load in
newtons, and elapsed simulation seconds for a particular edition and member.
Its response is world-space force, moment, and deflection. The breakage output
identifies an edition, member, and authored component to release. The socket
contracts fit a compiled provider and its breakout schedule. A live provider
still needs to source the loads, choose when to advance, and publish releases to
the geometry and collision owners. Reuse the existing symbolic structural law
and author the support and material constraints with the actual machines.

### Fastener and adhesive test inputs

- Use the IRC fastening schedule as the reference configuration for each joint.
  Keep the player's installed configuration separate. Use ASTM F1667/F1667M
  to identify driven fastener geometry and profile. [2024 IRC R602.3(1)](https://codes-conv.iccsafe.org/content/IRC2024V1.1/chapter-6-wall-construction), [ASTM F1667/F1667M](https://store.astm.org/f1667_f1667m-21a.html)
- Keep withdrawal, lateral resistance, head pull-through, and splitting as
  separate modes. Apply 2024 NDS values within their connection scope, or use
  the specific fastener's ICC-ES evaluation report for its tested configuration.
  ASTM D1761 supplies a repeatable withdrawal and lateral test method.
  ASTM F1575/F1575M measures the fastener's bending yield moment.
  [2024 NDS](https://awc.org/product/2024-nds/), [AC233 example, ESR-3046](https://cdn-v2.icc-es.org/wp-content/uploads/report-directory/ESR-3046.pdf), [ASTM D1761](https://store.astm.org/standards/d1761), [ASTM F1575/F1575M](https://store.astm.org/f1575_f1575m-24.html)
- A joint carries separate clamp and glue properties, with pad pressure,
  adhesive identity and cure time. Use measured bond data to rate a glued
  load path. ASTM D905 gives a comparative bond shear test. D2559 is an
  exterior structural wood adhesive qualification. [ASTM D905](https://store.astm.org/standards/d905), [ASTM D2559](https://store.astm.org/d2559-12ar24.html)

The Fabricator terminal's `fastener DRIVE PROFILE LENGTH DIA ROOT HEAD
PROFILED PITCH POINT "COLLATION"` command assigns measured dimensions in
millimetres to the equipped fastener pack. The site's `joint CLAMPED GLUED
"ADHESIVE" PRESSURE_PA CURE_SECONDS` command uses 0 or 1 flags. Game-time
estimates and wear are authored shop metrics. Failure-mode checks consume
separate rated forces. A mode without a rating stays unrated.

The local branches are `codex/power-room-scene-followup` in `nogodsnomasters`, `codex/studio-property-walk` in Turing, and `codex/studio-fabric-card-support` in Nodus. Integrate them with the cloud changes. The last cloud revisions reviewed here were `2013f39` and `9da6d34b0`. The main overlap is the Resident rack and Walk / Collide ports, plus the house exporter and the SDL view, inventory and input handling. Keep the cloud Game Events camera and popup path, the local Resident's separate occupant and Avatar Projector, and the Map Console DVI feed.

- **Controller routing.** Send the AI feed through the controller board in the Game I/O rack unit. The authored receiver plugs should select which controller action reaches the Resident slot and which reaches the player slot. Default the AI receiver to the Resident. Swapping the physical wireless receiver plugs should swap the targets. The cloud prototype currently applies its AI frame to the player. Verify the default leaves the player's position and heading unchanged, the Resident's receipt and avatar update, and the swapped configuration changes the receiver's target. Keep save-card storage on the memory board in the same unit.
- **Printer on Play.** The Fabricator terminal's `sheets` and `sheet NUMBER` use the existing Wi-Fi peer and office laser board. The separator pad reaches its rated life at 300 feeds. A jam blocks printing until the player opens the hatch and uses the paper path. Play verified printing, one pickup into Living Map, the visible wall ghost, the closed-door interlock, recovery through the open hatch, and resumed printing. Rerun with `NODUS_VERIFY_PAPER_PRINTER=1` after merging the house exporter and SDL host changes.
- **Construction custody.** Preserve the identity-based inventory and construction-site behavior above when merging the cloud room-editing and fabricated-card restore paths. Use `NODUS_VERIFY_WALL_SHEET=1` to check paper pickup, material custody, tool enforcement, collision after assembly, and inventory after reload.
- **Protect the verified rendering and fabrication paths.** Phong input 2 completed ahead of Ethernet input 3 on the Tensor State Library graphics worker. House item previews reuse resident geometry, and manufactured parts use their revision meshes. Play verified the fabricated spring override card and Pure Math LLVM pin mapping. The waveform variant remains available for player installation. See the open items below for the remaining rendering, rack and Fabricator checks.

## December 11 handoff

Answer to `HANDOFF_CLOUD_TO_LOCAL.md` (your branch `claude/great-wright-fv56a8`, c4c3a05/caa997a). From here on
you carry the machine work; the items under "Yours" are in the order I'd take them. Every item names who carries it.

## Done on our side (Nodus `claude/machine-shell`, Turing `claude/machine-page-facing`)

Your four items, all done:

1. **Nodus rows in a machine table.** A kind's stage may be a row (`"row": {"entry", "inputs", "outputs", "lanes",
   "state"}`, its source kept in the origin by hash). `build_machine_table` compiles it with Nodus's row-tool compiler
   (`compile_row`) and hosts it one of two ways:
   - `"host": "tool"` (default): `tool <stage> <receipt>`: the row tool adopted and run on the table's fields
     (object mode); a state output bound back to its state field (`bind <stage> heat_next heat`).
   - `"host": "law"`: the same library as a CPU law row (`nodus.cpu-law-row.v1`), the batched state library side.
2. **Cables carry `slots` and `keep`** from the origin canvas's `EDGE_FIFO` to the bench file
   (`cable ... slots N keep K`); Nodus gives each edge its own FIFO capacity, `keep` as `top_k`.
3. **Per-table scheduling** `schedule <class> <period_s> <deadline_s>`, checked against the classes and carried into
   the table. Carried, not enforced (see "Ours, still open").
4. **Sparse assembly** in Turing's law writer (`symbolic_process_graph.py`, `linear_solve`): a zero entry places
   nothing, an empty row is skipped, each row is one vector placed by its row one-hot. Already landed in Turing main.

Also done:

- **Your rows run in Nodus tables**, each checked frame by frame against the row itself run in AbstractTensor, with
  its state carried by the table:
  - `dimmer_row` (batch 4): heat and trip carried, 3 frames, both hosts (tool and law row), to 1e-9;
  - `tungsten_row` (batch 1): filament temperature carried, 5 frames;
  - `tone_row` (batch 3, 512 harmonics): phase carried, 6 frames, to 1e-9.
  Compile each with your own `row_request(...)` and `nodus/tools/turing_row_tool_compiler.py --request`; pass
  `turing_root` (your default `/home/user/Turing` is your container's).
- **Constant rows in a machine table:** `values <field> <v0> <v1> ...` (the tone row's `k = 1..512`).
- **Logical flow rows in Nodus tables** (`include/tool_api.h` `ToolFlow`, `include/table_flow.h`): Loop with its phi,
  If/Else with the End's merge, Switch/Case/Default, Break and Continue (on their enclosing Loop, or the turn), and
  once-per-turn loops (one iteration a table turn, then on below the loop or the turn ends). This is the control half
  of Turing's dual IR (`control_source.py`) as rows. Rows: `flow_loop` ... `flow_continue` in `module_library`.
- **A table compiled into one row:** `nodus/tools/compile_row_table.py`, object form (`"fields"`, `"rows"` with
  products, binds and flow rows) joins a table's row tools and flow rows into one LLVM entry on the table's fields;
  it is adopted as an ordinary row tool. `build_machine_table --compile-table` does it for a kind whose stages are all
  row stages hosted as tools. Checked: identical to the interpreted table, field for field, turn after turn.

## Yours (cloud worker), in this order

1. **Write the machine laws as row functions** (your "Mine" item 2), now that a kind takes them: each becomes a kind
   stage with `"row": {...}` and `"host": "tool"`. State is `*_next` outputs named in `"state"`; every column is
   `float64[lanes]` unless the row needs a fixed shape (the tone row's `k`: give it a `values` row).
2. **Declare the rows in `bench_package`** so a kind's row declaration reaches the origin, and write each cable's
   `keep`/`slots` from `pcb.plan` into the canvas's `EDGE_FIFO` (the bench build reads them from there).
3. **New rows** (sync distributor, camera shutter, flash inputs), **`pcb.py` chip kinds** naming row tools, and the
   **photo set meshes**: as you planned.
4. **Compile tables** once a kind's stages are all rows: `build_machine_table --compile-table`. A row stage that needs
   a lookup between rows keeps the kind uncompiled (refused with the reason).
5. **Flow in a kind:** if a machine's behaviour branches or loops across rows, say so and we add flow stages to the
   kind format (`{"flow": "if", "condition": "<field>"}` ...) mirroring `compile_row_table.py`'s object form. Not in
   the kind format yet.

Things to know:

- **No Python at run time.** Python references (`solve_earth`, `fft_spectrogram.analyse`) stay references, used only
  by tests.
- **A row may write back a field it reads** (state); the table and the compiled table both write it through scratch,
  so the old value is what the row reads.

## Ours (local worker), still open

- **Running `nodus.fftfree` in a machine table.** It is a native Nodus row whose data lives in tensor state library
  cards (config and work tokens on edges), not table fields; a machine table can't host it yet. Needs a decision on
  how a machine's fields reach a state library card.
- **Scheduling enforcement** (Nodus): a table's sleep delay as "what's left of the period", skip-count cadence as a
  machine contract, the build-time blocking check (a lossless edge into a slower reader), timing wires into a
  conditional break.
- **Flow rows on the web** and in **stack-only tables** (conditions from the stack); the compiled table on Wasm.
- **Studio on Nodus, C++:** still unassigned until the owner decides.

## Earth law

Measured on 30ca68d (before your ead6f06): 48x48 real system (24 complex nodes), 516 nonzero entries, 90 outputs,
138 columns; condition number 3.4e12 on the whole rack, from the 1 nS insulation beside the 500 S links. Its compile
sat over 45 minutes in deployment selection (cold-tail-disk adoption, 662 roots) and was stopped; I did not compile
ead6f06, which holds empty slots and couples by stray capacitance (the change I would have recommended). When you
want it checked, say so: the check compiles it with every argument a column and compares the library with numpy.
At run time one solve is a 48x48 LU (~37k flops): run it on the power canvas once a frame or slower, its results
crossing to the signal side on keep-newest edges, never per audio sample.

## Open local work, December 14

This list tracks the open work from the house and rack chat. Check a live receipt before closing an item. The December 12 cloud continuation keeps PCB catalogue, UPS boards, layout and harness work with the cloud worker. The local house and Turing branches merged the cloud work through outer commit `6ffbe10` and Turing commit `da4968a16`. Those commits cover native terrain and irrigation, the garage engine shop, wall presses, and inventory restoration after a house rebuild. Arbitrary object placement and the full in-game blueprint editor are still open. The older cloud handoffs also cover photo-set machine laws and meshes. Verify their landed files separately from the live house integration below.

- **Resident and pather.** Deterministic agent commands verified the independent Resident actor, shared door collision and use, the Avatar Projector, fiber unplug and reseat, and public MCP and REST over the placed bridge. The owner reports that Gemma times out. Keep using the deterministic controller for verification until a live controller can be attached. The empty 20-contact slot is inside Walk / Collide. Open work includes authorizing the Resident's SpeakToMe identity, connecting the agent controller to the order and observation ports, and adding inventory and other interactions through the existing actor slot. Define the pather card's pins and hot installation with the card.
- **Rendering and video.** Play's focused verification routed the live 1080p Map Console DVI feed to Screen and Projector independently using the physical mixer dials on the Tensor Library video path. Check DVI reconnect recovery and the other render paths. Keep the original GPU shaders, resident geometry, and delta updates on the worker. Finish CPU parity, hot worker batches, and ordinary-walk profiling across all three render paths. The full renderer check failed to receive shadow casters at the Player Camera on both the Resident candidate and the previously installed house package. Complete the separate T1–T5 ray-trace boards, accumulator and HDR terminals, and optional tensor-worker path. Verify background still capture, panel response, profiling, per-frame SDL recovery, and the Free presets on the critical render tables.
- **Geometry and light.** Check sampled LOS and one-bounce filtering against the shadow workload, group exclusion and saved cable mask. Verify the optical override and retention of the previous result when fresh filter output is late. Validate light-influence intersection as its own filter chip. Check Light's group and profile selectors, priority, intensity and falloff, distinct emissive groups, and the no-fill requirement.
- **Network and controls.** Verify physical plugs create and remove FIFOs, invisible RestRoute orders stay out of the rendered cables, and rack fiber uses the service lanes. Verify switch bridges, gateways, and isolated segments through the placed devices. Finish the all-machine panel control audit and the front and rear PCB gaps, including the reported signal-generator frequency issue. Verify every rack binder lists all its machines and can change live table modes. Check the cover booklet and top-level clock graph against the installed build.
- **Worker and audio endpoints.** Check that the tensor rack has a GPU worker for each installed GPU and CPU workers for the selectable processors. Verify work-order and worker banks over their optical edges with actual device profiling. The later physical audio endpoints carry audio buffers through the existing Nodus FIFO model and can expose sound-card buffers when that device work starts.
- **Fabrication and service.** Keep the end-to-end workbench workflow open for new designs, cases, printed parts, stock orders, and fitted board revisions. Verify catalogue delivery, pickup, parts custody, and hot loading through the placed machines. Track native etcher and assembler lowering separately from physical board fabrication. Preserve their original compiler requests and receipts. The local December 12 handoff still lists the FFT row on resident tensor state and compiled flow parity in Wasm. The house uses the existing Nodus scheduling modes.
- **House play and build tools.** Confirm text navigation and top-down blueprint play on the common actor path. Keep the house and terrain edits, modular rooms, and placement scope linked to the cloud handoff. The pond aquarium, split-level grotto, and lower clean room follow the build and digging tools so the owner can make them in-game.
- **Simulation override cards and math chips.** On December 14, Play verified that a spring-fabric card picked up through Living Map inventory seats in the bay curtain socket. Seating connects the addressed Nodus fabric row through tensor FIFOs and its CPU LLVM law works on resident Tensor State Library buffers. Removing the card disconnects the FIFOs and returns the curtain to its bake. The Workbench's Pure Math notebook accepts a new chip's named input and output tensors. Its LLVM view shows the native buffer positions and the corresponding contacts on the standard 20-contact expansion edge. The verified math card reached the Fabricator drawer after routing, etching and assembly. The matching socket has power and ground on 1–2, inputs on 3–10, outputs on 11–18, and two reserved contacts. Auto-installing an arbitrary design into a particular game's new device still needs that device's declared provider binding.
- **Fabricator terminal and bench printer.** Clicking the keyboard opens the command prompt and clicking the monitor opens the jobs UI. The paired printer and vertical rack Wi-Fi cards carry work orders through Nodus FIFOs, with a wired access peer on the Fabricator switch and a hidden radio link. The antenna follows association. Play verified a built-in print and sliced a disk OBJ through the actual Kpath motion row to the printed-parts tray. Machine meshes, disk files, and solved panel notebook meshes are selectable. The printer checks the build volume, filament and the installed board's tape capacity.
- **Phong inventory images.** The SDL checks put input 2 ahead of the Ethernet spool on input 3 and rendered both through the State Tensor Library graphics worker. House item images reference the resident draw ranges. Fresh PCB and print previews use the produced revision meshes. The verification collected both workpieces into Living Map inventory and checked the shaded output.
- **Office paper and construction sheets.** The office laser has a separate cassette-order contract on the shared Fabricator Wi-Fi peer. Its print catalogue uses the Blueprint Desk schematics and the authored stud-wall recipe. The wall sheet lists its parts, materials and tool requirement, and the equipped sheet selects a translucent placement preview. The site model checks material transfers and the equipped screwdriver before adding a wall to the HousePlan. Live material deposits and the assembly commit still need the in-game connection. The house reload also needs to preserve dynamically collected paper and parts before an assembly can safely rebuild the property.
- **Office laser paper feed.** The paper-feed state is in the laser-engine table. A feed consumes a sheet and wears the separator pad whether it exits or jams. The pad reaches its rated life at 300 feeds. The board uses a repeatable probability curve and holds a jam until the player opens the service door and uses the exposed paper path. Printing resumes when the door closes. The service hatch uses the existing hinged machine-door pose.
- **Signal generator waveform board.** The catalogue variant defines a DIP-8 waveform socket, a 20-contact expansion card, a front microSD reader, and a rear full-size reader. Both reader boards and the separate sample card use the Fabricator's 0.15 mm trace and clearance rules. The default sine product compiled from the existing Signal Math polyspline cores and measured a maximum absolute error of `5.72e-14` over 4,097 native samples. The read-only SD card carries 256 samples baked at 80 digits. The five boards finished the simulated etcher and assembler sequence. The active house tone generator still needs the new mainboard and waveform provider installed and connected to its live audio output.
