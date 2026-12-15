# Local to cloud handoff

## Rack drops and room paths, December 15

Rack cord endpoints used to move with the rack while their intermediate
waypoints stayed in the original assembly frame. `light_table_scene.compose`
now places the entire route, including nested rotations. Keep the bend
points local at the factory. The geometry export preserves each lead's
identity and includes it in the shared cable group.

`rack_power.overhead_feed` records its actual inlet and outlet. The house
assembles these drops after room placement and panel assignment. Inspect
`trench_contract.rack_paths` and `rack_drops` in the walk model for the
ceiling trays, floor conduits, tap coordinates and circuit ownership.
The new floor branches join the basement data lane. A rack patch stays
local. Inter-rack fibers and DVI can follow the room lanes. The Blueprint
Desk data feed uses the floor and the projector connections use the ceiling.
The branch edges use the existing room assignment and preserve separate
line, neutral and protective earth. The panel ratings and transfer switches
are unchanged. Rebuild the property after moving racks in the house recipe.
These routes are generated at assembly time.

## Camera and Geometry Filter optical links, December 15

Re-export the property and build the matching Turing shell together. Each
`map_view_fiber` record names the inventory lead and gives the FIFO slots and
keep count for both machine ports and the house edge. One violet ring per LC
boot means a complete snapshot with one replaceable slot. The two unmarked
geometry feeds preserve ordered layout and pose changes. White remains reserved
for the existing power markings.

The Camera has independent view, group mask and shadow view outputs. It takes
visibility plans, shadow masks and emissive importance on independent returns.
Phong receives view and importance separately. The live Camera uses the last
compatible visibility result with the current pose. The Blueprint backup covers
a disconnected plan or a missing or incompatible shadow mask. An explicit
offline still may wait for exact masks. The Geometry Filter remains Free.

Run the shell with `NODUS_VERIFY_VIEW_FIBERS=1` and the usual `--verify`
receipt. The local December 15 test removed and restored the shadow and plan
leads through inventory, rendered four moving frames without the shadow return,
and compared six point-light depth faces against the full scene. All six
matched. One face used 30,055 of 81,342 opaque instances. Frame rate remains unmeasured.

## Studio integration, December 14

### Resident frame panel, yard workshops and transfer cabinet

The open 3U HAL frame panel lives in the clinical lab Resident rack. Click the
blank panel for its table card. The top of the socket is exposed behind the
faceplate. The removable item is the NN chip. The carrier and the configurable
training board share their edge definition and envelope. Moving the entire
carrier between chassis is still pending.

Press source keys in bus order. A second press deselects a key. CLEAR releases
all keys and returns HAL to manual. Press NN CONTROL on HAL to arm the seated
chip. A disconnected DB-25 or empty socket inhibits control. Reconnect and arm
again to resume. The destination follows the Game I/O controller plugs.

* The video input uses the ready matrix screen feed. The reference product takes
  two RGB pixels from its centre. Geometry provides the first position and normal
  and actions carry the walk command. The ordered bus retains all selected
  descriptors. The reference two-by-three input splits its six lanes across them,
  giving any remainder to the earlier buttons.
* Each selected source needs an initial frame. Programmatic sources can publish a
  six-element float64 Nodus tensor with MapMachine::hal_tensor. Ethernet resolves
  the panel on 10.40.2.12 through RestRoute with PUT /frames. The optical path
  uses the named canvas FIFO. This is a game service, with no extra OS listener.
* The hal_led_pins input takes the key number and three values. RGB channels,
  saturation and lightness use 0 to 1. Hue uses degrees. Each lens has its own Studio PBR
  record. Driven RGB levels scale the corresponding channel from the existing
  red, green or blue emitter. There are no custom lamp shaders.
* NODUS_VERIFY_HAL_PANEL=1 selects the standalone exercise. Run in a scratch
  edition because it switches feeds and exercises inventory contacts.

The generator room transfer panel has five ganged switches for Barn, Woodshop,
Downstairs, Upstairs and the future chip lab under the grotto. The last handle
starts off. Its insulated stub ends under the floor trench cover with no load
or panel. No voltage or conductor size is picked for that future plant. The 80 A clinical panel feeds directly from the utility disconnect and
stays live when the transfer master opens. Up/Down selects a feeder.
Left selects utility, Space opens both poles, Right selects the backed supply
and B operates the master. Each breaker keeps its own position. W opens the
wire guide. Barn and Woodshop each have a 175 A destination main and a 15 A
branch. Their 2/0 copper runs contribute line and neutral resistance and losses.
The modeled service remains 120 V single-phase at 200 A and the inverter is
limited to 3000 W. At the outside meter, +/- sets a proposed game rate in
cents per kWh. N activates or suspends the contract. The draft begins at zero.
The compiled meter tracks imports, surplus kWh and credit separately. It
counts only PV left after the charger, with inverter loss and local demand
deducted before export. Grid loss stops export. The merchant_generator_w pin
accepts grid-parallel AC in the law. It is zero in Play until the marine
diesel, coupling and its connection to the meter exist. The backup generator
does not earn export credit. Credit is a meter register, without wallet payout.

In a breaker box select a circuit with Up/Down. M cycles W, A, V, inductive var
and equivalent parallel ohms. C installs the load card, +/- changes real power
and the bracket keys change reactive demand. The detector also drives the
portable multimeter on the garden shed shelf. Equip it and open a wall outlet or
panel. Comma and period move the probe across its Gaussian sensitivity curve.
A receptacle measures the addressable load card, leaving fixed lights upstream.
The open-load display is four dashes.

Use T and R at the protected device for GFCI test and reset. Kitchen, master
bath and exterior have GFCI outlets. The garage, bathroom, woodshop and barn
have GFCI breakers. A separate laundry branch gets one when present. The model compares RMS line and return current with a
5 mA threshold on the service step. It does not simulate a certification trip
curve. A load fault must clear and supply must return before reset succeeds.

On the woodshop bench, FRAME cycles the two facing arrangements and projector
off. CLAMP and GLUE set joint properties. BAKE writes them and the facing order
to an already placed wall sheet. It still consumes the normal stock and uses
the selected tool and fasteners. There is no freeform furniture editor yet.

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

The installed Windows Play build now has a loose set of four populated
daughterboards on the front of the carrier in the clinical lab. Crouch at
the short rack. Press E or click a card, select it on the hotbar, then
use its matching upper socket. LOAD is on the Dataset unit at the bottom.
LEARN toggles at the right edge of the assembly panel. Removing the loss
card inhibits training. All four seats are required.

The drive is the existing Fabricator server drive. Supply
`datasets/learning/*.npz` or `datasets/learning.zip` there. ZIP takes
precedence. Each file holds float64 arrays `x` of shape (2,3) and `target`
of shape (2,2). Supply an even number of files. The drive seeds two
examples on first load only when neither location exists. The server stock
row reads them in sorted pairs. The house feeds TensorHandle packets for
`learning`, `inference_x`, `training_x`, and `training_target` to the
compiled table on the rack canvas. The three output FIFOs carry prediction,
weight and bias. This version uses the precompiled reference set. Swapping in
arbitrary notebook products, changing the compiled optimizer settings from
the panel, and resuming optimizer state across process restarts remain open.

Run `NODUS_VERIFY_LEARNING=1` with Play's `-Verify` on an isolated drive.
The installed build seated all four cards via aimed interactions, produced
a cold prediction of -1.6955, and changed the first weight from 0.296923
to 0.298923 in two updates. Switching off held the weights. The test then
removed the loss card and confirmed that the switch could no longer start
training. Windows uses the existing certified table in
`studio-game/inputs/learning`. To build the reference set from source,
omit `--learning-table` in the Turing package command. House editions reuse
the installed product. This check uses the SDL verifier's camera positioning
and inventory selection, not manual keyboard navigation from spawn.

### Windows standalone checks after the cloud merge

The integration includes House `638b0b4`, Turing `709f37f0` and Nodus
`39ee586`. Use an isolated install and Fabricator drive for these checks.
The verifier positions the player for interactions. It uses the game actions,
the live cards, and the ordinary house edition builder.

- `NODUS_VERIFY_WALL_PRESS=commit` passed in one process on December 14.
  The obstruction stopped the press. The generator front moved 21 mm, the
  ground rose, and release rebuilt the house. The new scene restored the
  inventory board and the equipped room tool in its selected slot. The
  exported Blueprint bounds confirmed the facade displacement and 48 new
  ground pieces. The 26 branch wiring groups, 11 network groups, 17 studio
  service groups, meter and water groups kept their original bounds. A
  change that forces a different utility path remains a separate test.
- `NODUS_VERIFY_COMMISSION_AQUARIUM=1` starts at the intact liner. The first
  Windows run dug 240 cells with the shovel, programmed and fitted Room Edit,
  Structural Integrity and Breakage, and placed the section with the room
  tool. The process reported Windows heap corruption (0xc0000374) during
  handover after writing the new edition. A separate process reopened that
  edition successfully. A subsequent run from the saved excavation with
  `NODUS_VERIFY_COMMISSION_AQUARIUM=reopen=EDITION/native/studio-property.sdl.txt`
  also passed same-process handover. Use a path relative to `wall-edits`.
  A second fresh run on December 14 completed the entire sequence in one
  process with exit code 0. It dug 240 cells, installed all three cards,
  accepted the structural load, rebuilt and reopened the edition, walked down
  the stairs, stopped at the closed hatch and entered the dry chamber after
  opening it. The cause of the earlier Windows heap error remains unknown.
  The local receipts in `studio-game/logs` are `verify-aquarium-fresh-retry.txt`,
  `verify-WALL_PRESS.txt` and `installation-verification.txt`.
- The learning drive, aquarium parts, wall press, sheet, construction hardware
  and rack inventory suites passed 92 tests. A wider run including
  `test_structure_native.py` passed 96 tests and failed two. Drum construction
  passed a string where a section object was expected. The native beam test
  looked for `turing/extraction_contracts/program_extraction.yaml` directly
  under the separate House checkout. Those test and implementation files
  match the cloud revision. Neither failure was waived or patched around.

### Wall placement and structural card contracts

Equip the printed wall sheet, aim at a level indoor floor and press **E**. The
ghost stays in place while the player retains the sheet. Bring the three stock
bundles from the garage or shed and use each on the ghost. A Phillips driver
can use the default 50 mm screws. Other tools require a matching fastener pack.
Use the claw hammer, pneumatic nailer with compatible collated stock, or a
Phillips driver with a compatible screw pack. The edition records simulated
work time, installed penetration and the wear charged to that tool.
**Delete** while aiming at the ghost returns deposited bundles. An invalid floor or failed edition build leaves the site
available for recovery. The existing house authoring worker builds the edition.
The reload matches inventory identities, restores dynamic pickups and rebinds
their item references before restoring the hotbar.

The cloud front panel uses socketed scalar Structural Integrity and Breakage
rows for the aquarium. The local internal Rigid Body and Breakage expansion
contracts carry richer member-level data and remain unpopulated. The build publishes the current edition's structural member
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

Merged the cloud house at `638b0b408` and Turing at `709f37f0c` into
the local integration branches. Nodus fast-forwarded to `39ee586e`.
The earlier walkthroughs below retain their original scope. Cloud already
verified the controller receiver swap and separate Resident avatar.

- **Printer on Play.** The Fabricator terminal's `sheets` and `sheet NUMBER` use the existing Wi-Fi peer and office laser board. The separator pad reaches its rated life at 300 feeds. A jam blocks printing until the player opens the hatch and uses the paper path. Play verified printing, one pickup into Living Map, the visible wall ghost, the closed-door interlock, recovery through the open hatch, and resumed printing. Rerun with `NODUS_VERIFY_PAPER_PRINTER=1` after merging the house exporter and SDL host changes.
- **Construction custody.** Preserve the identity-based inventory and construction-site behavior above when merging the cloud room-editing and fabricated-card restore paths. Use `NODUS_VERIFY_CONSTRUCTION=1` to check paper pickup, material custody, tool enforcement, collision after assembly, and inventory after reload.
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

## Room planning and the pond extension · 2026-12-15

The Room Plans key is on the Blueprint Desk beside the projection. Use E or click it. The third structural socket takes the Room planner card from the Workbench and Fabricator. Tab switches between the turquoise grotto and amber chip lab. Arrows move the footprint by one 600 mm cell. Enter publishes or withdraws a plan. Aim at a published projection and use E with the matching garage kit, or use Space at the desk. Delete at the desk returns reserved kits. The saved construction ledger owns the same item IDs as the Living Map inventory.

The native planner chip runs on demand. It reports the remaining excavation from the survey input and gates frame, lining and finish orders in sequence. These are orders with reserved kits. Completing whole-room construction and installing process equipment are still open. Placement retains soil and produces no collision. The garage footing is why the default plans sit north of the pond.

The initial survey uses 16 Morton-addressed leaves, each 4 by 4 columns and 12 layers deep. Digging into exposed ground anywhere on the lot allocates matching leaves on a signed grid. Exposed soil and water request the neighboring leaves across their six faces, including new depth bands. Each new leaf starts as solid soil, with space reserved for installed aquarium geometry. Irrigation beds retain their existing editing and erosion path.

Geometry sends one complete 832-byte v2 frame at a time over the existing latest-only fibers. Receivers retain the solid and sealed masks by region origin. A missing revision holds exchanges at the affected region while other regions keep solving. WATER DT, SOIL DT and the SPILL budget apply across the site. The v6 save stores additional leaf origins and changed cells. Older 512-cell saves keep the (6,4,8) offset. The loader converts v5 depth counters into removed soil and spoil once. Explored regions stay in memory. The finite surface and underground mesh pools prioritize nearby cuts and collision as you move.

On an isolated fresh property, run the C++ shell with NODUS_VERIFY_TERRAIN_REGIONS=1 and --verify=<receipt>. Repeat with NODUS_VERIFY_TERRAIN_REGIONS=restore on the same save. The first run equips the shovel, opens two sites with the pond liner intact, and draws measured test water from the reservoir. It checks flow along all three axes, a wet slump across the survey boundary, conservation and matching snapshots at the pond controller, wheelbarrow and irrigation meter. The second run checks the saved excavation, support geometry, water and soil.

The woodshop has eight three-length bundles of raw pine against the right wall. Use E to pick one up and equip it on the hotbar. Underground, aim at the floor or an exposed vertical face and use E. Aim near the dividing line of the two columns you want to span. This sets a 1.2 m wide, 2.4 m high frame across the direction of travel, including across a leaf boundary. A face hit uses the player's floor level so you can set the next frame before cutting the heading. Both posts need sound soil beneath them and a roof above. Equip something else, aim at an exposed post or the cap and press E to reclaim the same bundle. Removing the support can immediately drop the roof.

The installed frame is keyed by stock identity in the construction ledger and uses the Map Server inventory deposit and return calls. Bearing closes only the two downward paths through its cap in the compiled collapse law. The posts do not seal water or brace sideways cave-ins. This is a discrete support rule with no timber strength or bending calculation. For the staged two-run regions check above, also set NODUS_VERIFY_SHORING=1 on both launches. The first run checks pickup, hotbar placement and eight soil steps. The second reclaims the pine and verifies that the unsupported roof falls. The garden now places scaled broadleaf trees behind the crosswalk with trunk collision.

The extended aquarium uses the existing room-tool commission. Older installed single-section saves keep their existing design. The dry arrival hatch, pond lid and lower lid use their live angles. A fully opened port has permeability 1. The grate has independent open area computed from its bars. The piston displaces water from below and stops against a full, closed system. Use the brass and dark controls inside the lock to extend and retract it by one metre. Eight 3 m sections form the lower column. The lower ring meshes still need a walk route and connections between floors. The existing Phong preview does not calculate absorption along the whole nested path.

Run the C++ shell with NODUS_VERIFY_ROOM_PLANS=1 on an isolated fresh property and repeat with the same save to verify return of materials. NODUS_VERIFY_AQUARIUM_STACK=1 requires a separate installed, excavated stack with an empty lock and a retracted piston. Both checks mutate their test saves.

## Pond terrain and aquarium

- Geometry sends complete region snapshots over separate optical links to the pond water controller, irrigation meter, and soil wheelbarrow. Each one-slot FIFO evicts its oldest packet when full and each native receiver takes the newest delivery. The standalone check exercised all three paths.
- The pond liner opens to the equipped shovel. Water travels to neighboring cells as space opens, wets the soil, and can bring material down into the excavation. The test observed 27 wet cells and one cell of slumped soil while conserving water and dry soil plus dug spoil. A cold reopen retained the liner opening, spoil, and moisture. The pond's SPILL selector offers Hold, Limited, and Open settings.
- WATER DT on the pond controller and SOIL DT on the wheelbarrow cycle independent clock presets. Each policy specifies the time between updates and the simulated seconds advanced per update. The standalone check operated both selectors, set different cadence and step values, and reopened the property with both policies and the limited spill setting intact.
- The Blueprint Desk has physical Structural Integrity and Breakage sockets. Both cards compiled through Turing and ran in the Nodus scheduler. The aquarium installation checks excavated clearances and measured load through the installed cards. The first section is a cylindrical viewing chamber with a movable porthole hatch, dry stairs to the courtyard, and an attachment plane for a later section. The initial cloud walk-through used a pre-excavated save with the section already installed. The December 14 Windows run above commissioned it from a fresh save. It descended the stairs, opened the hatch, and entered a chamber that stayed dry.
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
- **Office paper and construction sheets.** The office laser has a separate cassette-order contract on the shared Fabricator Wi-Fi peer. Its print catalogue uses the Blueprint Desk schematics and the authored stud-wall recipe. The wall sheet lists its parts, materials and tool requirement, and the equipped sheet selects a translucent placement preview. The site model checks material transfers and the equipped screwdriver before adding a wall to the HousePlan. The cloud standalone check confirmed live deposits, assembly, collision and inventory carryover. Recheck after any changes to wall hardware or inventory identities.
- **Office laser paper feed.** The paper-feed state is in the laser-engine table. A feed consumes a sheet and wears the separator pad whether it exits or jams. The pad reaches its rated life at 300 feeds. The board uses a repeatable probability curve and holds a jam until the player opens the service door and uses the exposed paper path. Printing resumes when the door closes. The service hatch uses the existing hinged machine-door pose.
- **Signal generator waveform board.** The catalogue variant defines a DIP-8 waveform socket, a 20-contact expansion card, a front microSD reader, and a rear full-size reader. Both reader boards and the separate sample card use the Fabricator's 0.15 mm trace and clearance rules. The default sine product compiled from the existing Signal Math polyspline cores and measured a maximum absolute error of `5.72e-14` over 4,097 native samples. The read-only SD card carries 256 samples baked at 80 digits. The five boards finished the simulated etcher and assembler sequence. The active house tone generator still needs the new mainboard and waveform provider installed and connected to its live audio output.
