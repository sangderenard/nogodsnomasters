# Local to cloud handoff

## Studio integration, December 14

The local branches are `codex/power-room-scene-followup` in `nogodsnomasters`, `codex/studio-property-walk` in Turing, and `codex/studio-fabric-card-support` in Nodus. Integrate them with the cloud changes. The last cloud revisions reviewed here were `2013f39` and `9da6d34b0`. The main overlap is the Resident rack and Walk / Collide ports, plus the house exporter and the SDL view, inventory and input handling. Keep the cloud Game Events camera and popup path, the local Resident's separate occupant and Avatar Projector, and the Map Console DVI feed.

- **Controller routing.** Send the AI feed through the controller board in the Game I/O rack unit. The authored receiver plugs should select which controller action reaches the Resident slot and which reaches the player slot. Default the AI receiver to the Resident. Swapping the physical wireless receiver plugs should swap the targets. The cloud prototype currently applies its AI frame to the player. Verify the default leaves the player's position and heading unchanged, the Resident's receipt and avatar update, and the swapped configuration changes the receiver's target. Keep save-card storage on the memory board in the same unit.
- **Printer on Play.** The Fabricator terminal's `sheets` and `sheet NUMBER` use the existing Wi-Fi peer and office laser board. The separator pad reaches its rated life at 300 feeds. A jam blocks printing until the player opens the hatch and uses the paper path. Play verified printing, one pickup into Living Map, the visible wall ghost, the closed-door interlock, recovery through the open hatch, and resumed printing. Rerun with `NODUS_VERIFY_PAPER_PRINTER=1` after merging the house exporter and SDL host changes.
- **Resume construction custody.** The wall sheet already carries its parts and the site model takes the construction materials and checks the screwdriver. Connect material deposit and assembly in the live game through the cloud room-editing path. Preserve dynamically collected sheets and Fabricator parts across an edition rebuild. The cloud fabricated-card restore is relevant here. Check paper pickup, material escrow, tool enforcement, collision after assembly, and inventory after reload.
- **Protect the verified rendering and fabrication paths.** Phong input 2 completed ahead of Ethernet input 3 on the Tensor State Library graphics worker. House item previews reuse resident geometry, and manufactured parts use their revision meshes. Play verified the fabricated spring override card and Pure Math LLVM pin mapping. The waveform variant remains available for player installation. See the open items below for the remaining rendering, rack and Fabricator checks.

## Cloud continuation, December 14

- Game I/O delivered AI commands to the Resident and Avatar Projector while the Player's pose stayed fixed. Swapping both receiver plugs reversed the actor assignments. The camera and popup checks passed through Game Events.
- The office laser printed over Wi-Fi, released one copy to Living Map inventory, drew the equipped wall preview, and resumed printing after the player cleared the jam through the open service hatch.
- A memory-card reload retained the construction sheet, distinct filament prints, and a PCB produced by the Turing-compiled Fabricator circuit. The reopened edition resolved the original paper and preview assets.
- The printed-wall check deposited real framing and finish bundles and required the Phillips driver to start assembly. The reopened property kept the carried sheet and Fabricator parts. Walk / Collide stopped at the panel and let the player pass through its doorway.
- The OpenGL worker rendered local Phong input 2 before Ethernet input 3 through the Tensor State Library. The physical Screen and Projector dials independently routed the live 1920 × 1080 Map Console DVI feed. The cloud verification used Mesa llvmpipe.
- The rack check tracked the scope cords at the utility meter, cut both feeds and their 12 V analog supply at the equipment breaker, and restored them on reconnection.
- The irrigation check ran twenty cards against the meter's pressure limit. It also fabricated a wheelbarrow card, applied soil coefficients only to its assigned bed, and restored the saved profiles.
- The pond's direct city branch, fill coil and float FIFO, fabricated valve card, and saved Clock In patch passed in standalone. The fountain continued to run when high water closed the fill valve.
- The placement tool picked up an object into Living Map inventory, tested clearances, and saved a rotated pose. The outdoor case returned to its shelf on its feet and mounted on its rear bracket.
- The basement check removed an authored wall, dug three soil columns, and walked through the excavation. It observed falling and compacting soil and saved the spoil mound.
- The held wall press stopped at an obstruction and raised walkable ground during a below-grade move.
- The garage shop ran both Engine Sim recipes with separate work orders, rejected assembly with missing parts, and displayed the selected engine. The installed generator's baked worker survived startup, drove the crank pose under alternator load, and handed power back to the inverter after shutdown.
- Four Fabricator cards mounted at the rooftop controls drove rain, sunlight, season, and moonlight in the live property.

The earlier house work includes general room editing, supported floor and wall placement with a gimbal, basement excavation through authored terrain, the pond controls, and the garden simulation cards. Remaining work includes multiple independent openings on one face, broader underground terrain and material editing, placement coverage for more machines, and connecting the remaining analog and backup power models. The older work lists below retain the individual machine and rendering tasks.

## Pond terrain and aquarium

- Geometry sends complete region snapshots over separate optical links to the pond water controller, irrigation meter, and soil wheelbarrow. Each one-slot FIFO evicts its oldest packet when full and each native receiver takes the newest delivery. The standalone check exercised all three paths.
- The pond liner opens to the equipped shovel. Water travels to neighboring cells as space opens, wets the soil, and can bring material down into the excavation. The test observed 27 wet cells and one cell of slumped soil while conserving water and dry soil plus dug spoil. A cold reopen retained the liner opening, spoil, and moisture. The pond's SPILL selector offers Hold, Limited, and Open settings.
- WATER DT on the pond controller and SOIL DT on the wheelbarrow cycle independent clock presets. Each policy specifies the time between updates and the simulated seconds advanced per update. The standalone check operated both selectors, set different cadence and step values, and reopened the property with both policies and the limited spill setting intact.
- The Blueprint Desk has physical Structural Integrity and Breakage sockets. Both cards compiled through Turing and ran in the Nodus scheduler. The aquarium installation checks excavated clearances and measured load through the installed cards. The first section is a cylindrical viewing chamber with a movable porthole hatch, dry stairs to the courtyard, and an attachment plane for a later section. The standalone walk-through used a pre-excavated save with the section already installed. It descended the stairs, opened the hatch, and entered a chamber that stayed dry.
- The Fountain 3D parametric SDF ran as a callable native product and in a small Vulkan dispatch. A separate particle-to-volume probe conserved the deposited volume on a 64-cell grid. The planned wheelbarrow dust card can use a paced clock for temporary motion along surfaces once the live Fountain state feeds the particle projection.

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
