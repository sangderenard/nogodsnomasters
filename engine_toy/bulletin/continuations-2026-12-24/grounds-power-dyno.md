# grounds-power-dyno: continuation report (2026-12-24)

Read `00-read-first.md` in this folder first. This report assumes it.

## 0. In one paragraph

Your task is the house content that waits for the next full lay: soil that can be dug and filled over the whole lot, the
machines' rear power switches (HAL's starting off), the dyno control room on Engine Sim's dyno, and the owner's lab,
stairwell and floor-edge complaints. Three Nodus commits and five outer commits exist, unmerged and unpushed. **None of
it is running on the public site, none of it has been played, and the Nodus part, about 1,000 added lines of C++, has
never been through a compiler.** By this report's count most asked items are partly written and none is checked in the
house. The dyno control room controls and reads nothing (no chip, no board, no cable, no display). The rear switch is a
message from the control desk to a latch, not a circuit with ground and common on the power board, and on several
machines it still does nothing. At least eight places still let a walker step off a floor into open air. The single most
important thing owed is a build of your Nodus changes and your repair of whatever fails (O1).

**The stairwell the owner named:** the plant stairwell (down to the big generator's plant room) is closed in the Python
design by the earlier commit `fa96309`, and your audit finds no open step-off edge there. It is not closed in the running
house, nobody has tried it in a Play window, and your audit does not model jumping (O15). The separate small "generator"
room still has a gap at `generator-floor.deck_front` with a 5.3 m fall onto nothing, and the yard edges in front of it
drop 8.3 m onto nothing (O14).

## 1. What you were asked

The owner's words, exactly, as given across several messages.

Soil:

> also, check continuation reports or plans if your run into them, outside the map is supposed to be minecraft style soil regions

From the recorded decisions (`C:\Users\alber\.claude\projects\C--dev-Powershell\memory\project-house-soil-power-dyno-decisions.md`):

> the soil system is universal to the ground volume of the map. Everything outside the house is diggable and every wall meets the soil outside it. Voxels must be removable and fillable, or it is "not finished". The wall dig banks (`house_excavation.py`) are only a prototype for the consequences of moving walls. If only the garden demo region exists, make that one extra nice. Later: minerals, exotic materials or oil, and the land volume growing downward as a real digging game.

Power:

> llama server we need off by default, just have the hal machine start with the power switch in the back off

> they should be connected as a circuit on the power board, they should be an integrated part of it with the ground and common

> the fabricator can make the new card for you

> if the fabricator doesn't work, look into commits that altered it in the move from a shell centric design to full nodus

The later decision replaces the last two: "the power card already exists". It is the power board (`cooling_parts.fit_power`,
Nodus `power_board` / `power_latch`). Only the rear rocker is added. Do not design a new card. The fabricator
investigation was asked for the sake of a new card, so it is not owed by this task unless the owner asks again.

Rooms:

> there's an inexplicable room in the lab, maybe it has a purpose? but it's blocking rumpus room -> lab and it's wall makes a little dead space noone can fit in, if you can tell what it's supposed to be clean it up, if it's totally meaningless it's just a room with a table for no reason, remove it

> there's some bad design in the stairwell to the big generator, you can jump out the map, stuff just dead space for no reason. the little office in the lab, we can just put another door in farther toward the lab from the rumpus room and share the wall where the door opens into the wall of the office. I don't know why it's there but we can keep it and use it for focused work of some kind where a user might sit down at a notebook or terminal

Dyno:

> let's have maybe a desk with some complexity so we can do multiple things there and let it be the dyno control and readout room

> we still want the service pit but I want it back to a 4wd dyno

> engine sim already has a dyno, just, fyi

Decision: Engine Sim gets a second drum for the garage; if the drums are geared together, add that too.

Care:

> yeah be careful and try to work elegantly and carefully, look over the room system

A standing owner rule bears on the desk: chips only on powered, timed boards. A control surface with no board, power and
clock is not a working machine.

Key sentences of your brief: "You design and write; you do not lay, build or restart anything." "Find the earlier plans
first." Run a floor-edge audit in which "every floor edge of the house must end at a wall, a rail or soil, never open
air." "Done looks like: for each piece, what you found, what you wrote (branch and commit), what waits on the owner's
answer, the test or audit you ran and its result, and the list the next lay needs."

The distinct things asked:

- **A1** Soil for the whole ground volume outside the house; everything outside is diggable.
- **A2** Voxels can be removed and filled.
- **A3** Every wall meets the soil outside it.
- **A4** Find the earlier plans and continuation reports and build on them.
- **A5** HAL starts with its rear power switch off, which keeps the llama model server off by default.
- **A6** The rear switches are part of the power board's circuit, with ground and common, on every machine that has one.
- **A7** No new power card; only the switch is added.
- **A8** The unexplained room in the lab and its dead space are resolved.
- **A9** A second door from the rumpus room, farther toward the lab, sharing the office's wall.
- **A10** The office stays, as a place for focused work at a notebook or terminal.
- **A11** The generator stairwell is safe: no jumping out of the map, no dead space.
- **A12** Every floor edge of the house ends at a wall, a rail or soil.
- **A13** A dyno control and readout room, with a desk of some complexity that does several things, driving and reading
  Engine Sim's existing dyno.
- **A14** The garage is back to a four-wheel-drive dyno and keeps the service pit.
- **A15** Engine Sim has a second drum for the garage.
- **A16** Gearing between the drums.
- **A17** Work carefully and look over the room system.
- **A18** Check the earlier lab commit `fa96309` with the existing room tests.
- **A19** Record what the next full lay needs, in order, and report piece by piece.

## 2. Where your work is

Nothing is merged into a default branch. `git branch -r --contains` shows no remote branch holding either tip, so nothing
is pushed.

**Outer repository** `C:\dev\Powershell`, branch `claude/house-next-lay`, tip `c9a9035`, five commits over
`nogodsnomasters`:

| Commit | What it does |
|---|---|
| `c5fbbec` | Floor-edge audit, HAL's rear rocker starts OFF, the list of what the next lay needs |
| `c283c81` | Freight landing sill, a power card design (removed by the next commit), dyno desk on Engine Sim's names |
| `5c7e0c6` | The rear rocker is the existing power board's switch; no separate power card |
| `8e27b80` | Engine Sim second dyno drum, and the desk description that names both |
| `c9a9035` | Ground strata declared in `house_terrain.py`; handoff text for the soil system |

17 files, +661/-37: `engine_toy/bulletin/handoff-2026-12-22-evening.md`, `cooling_parts.py`, `dyno_desk.py`,
`engine_abi.py`, `engine_cycle_sim.py`, `freight_access.py`, `hal_panel.py`, `house_floor_edges.py`, `house_terrain.py`,
`house_walk.py`, `studio_property.py`, and `tests/` `test_cooling_parts.py`, `test_dyno_desk.py`,
`test_dyno_two_drums.py`, `test_ground_strata.py`, `test_house_floor_edges.py`, `test_power_switch.py` (all under
`engine_toy/`). The handoff document conflicts with the default branch (the main session's report; I did not run a merge).

**Nodus** `C:\dev\Powershell\nodus`, branch `claude/house-next-lay`, tip `a17e380`, three commits over `nogodsnomasters`
(`d50c749`):

| Commit | What it does |
|---|---|
| `ca24239` | Places the dig banks' soil cells and hides their spoil tiles. Message says "Not compiled". |
| `f975ed0` | A machine's rear rocker switches its power board's latch. Message says "Not compiled". |
| `a17e380` | One soil lattice for the lot, dug and filled by the shovel. Message says "Never compiled, built or laid". |

10 files, +1045/-57: `module_library/source/tools/house/inventory.cpp`, `inventory.h`, `pond_ground.cpp`, `pond_ground.h`,
and `tools/house_build/build_objects.cpp`, `build_offices.cpp`, `build_outdoors.cpp`, `build_walk.cpp`,
`house_build.cpp`, `house_build.h`. A trial merge was reported clean.

**Notes.** Your one note is
`C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41\house-floor-edges-2026-12-24.md`.
It is outside the project folder, so the drive copy does not include it, and it can be lost. The longer account is the
section "What the next full lay needs from the four prepared pieces" in the handoff document on your outer branch.

**Working folders.** Your checkouts are under `C:\dev\Powershell\srv\state\content\checkouts\17\workspace\claude__house-next-lay`
and `...\17\nodus\claude__house-next-lay`. Continue through the checkout system as section 3 of the read-first page says.
Never run Git inside a copy of these folders on `F:`.

## 3. What exists, and how far each piece was actually checked

Your handoff text calls some tests passing but gives no command, machine or failure count. By the rules of the read-first
page those are "committed; not checked".

| Piece | Files | State |
|---|---|---|
| Dig-bank cells placed, spoil tiles hidden (nine banks) | `build_walk.cpp` (`excavation_cell`, `excavation_spoil`) | committed; not checked (never compiled) |
| Rocker switches the latch of mains-fed boards | `house_build.cpp` (`rear_rocker`, `rocker_board`, `latch_settings` `was_on`), `build_offices.cpp` (`mains_latch`), `build_objects.cpp` (route to `power_latch:switch`) | committed; not checked (never compiled) |
| Rocker recorded as a `power` face control; latch `restore` mode and `switch` name | `studio_property.py`, `cooling_parts.py`, `tests/test_power_switch.py`, `tests/test_cooling_parts.py` | committed; not checked (no command or count) |
| HAL's rocker starts OFF | `hal_panel.py` `panel()` | committed; not checked |
| Universal soil lattice, dig, `fill` order, strata, kept volumes | `pond_ground.h/.cpp`, `build_outdoors.cpp` `read_ground` | committed; not checked (never compiled) |
| Hand pins for the shovel | `inventory.cpp/.h` (pins 15 `selected item`, 16 `unclaimed fire`), `build_objects.cpp` | committed; not checked (never compiled) |
| Ground strata table (topsoil over stone) | `house_terrain.py` `GROUND_STRATA`, `tests/test_ground_strata.py` | committed; not checked (note says "tested") |
| Floor-edge audit | `house_floor_edges.py`, `tests/test_house_floor_edges.py` | committed; the audit was run (your note tabulates its output); the test is not checked |
| Freight hall landing sill | `freight_access.py`, `house_walk.py` | committed; closed according to the audit; not played |
| Engine Sim two drums and `axle_sync` | `engine_cycle_sim.py`, `engine_abi.py`, `tests/test_dyno_two_drums.py` | committed; not checked (no command or count) |
| Dyno desk description (nine controls, readings list) | `dyno_desk.py`, `tests/test_dyno_desk.py` | committed; not checked; geometry and names only |
| Control room, desk, 4WD rollers, lab door, closed plant stairwell | `fa96309`, already on the default branch; made before your session, not by you | committed; not checked in the house (never laid) |

## 4. What you were asked and have not done

### O1. Nothing on the Nodus branch has been compiled (A1, A2, A5, A6)

- **Asked:** the four pieces "ready for the owner's next full lay".
- **What exists:** three commits, about 1,000 added lines, written without a build.
- **Why not done:** your brief forbids you to build; the main session owns `studio-game/build-next`.
- **Is that a reason?** Blocked on the main session for running the compiler. It does not end your part. You owe the
  list below, the after-lay checks, and the repair of every failure.
- **Targets and order** (row tools are CMake targets named by their file id, `CMakeLists.txt` near line 663; I did not
  build or list them in a configured tree):
  1. row `pond_ground`;
  2. row `inventory`;
  3. rows that include a changed header: `walk_collide`, `board_controls`, and whatever builds
     `fabricator_output.h`;
  4. tests `inventory_pickup_test` and `sheet_motion_controls_test` (both include a changed header), and the existing
     `hal_model_service_test`;
  5. `nodus_house_build`.
- **What to look at after a lay, per new pin or behaviour:**
  - `pond_ground:use ray` / `unclaimed use`: with the shovel not held, a use still opens doors as before.
  - `pond_ground:hand item`: digging starts and stops as the shovel is selected and put away.
  - `pond_ground:trigger` (from `inventory:unclaimed fire`): the trigger fills with the shovel; the pistol still fires.
  - `pond_ground:walker edits`: boxes appear where soil shows; the wire has 512 slots and `empty skip`, and the pool is
    3,072 cell pairs plus 384 turf pairs, so watch for edits that arrive late or never.
  - the pool boxes: none at the world's origin, none visible before a dig.
  - `power_latch:switch`: a press of HAL's rocker turns the board on, a second press turns it off.
- **Done means:** every target above builds with zero errors, the three tests run with a stated failure count, and
  `nodus_house_build` lays a house without a throw. Note that `read_ground` throws on several package conditions.
- **First step:** send the main session the target list above and ask for the compiler output verbatim.

### O2. Soil does not reach the walls (A3)

- **Asked:** "every wall meets the soil outside it".
- **What exists:** `GroundModel::kept_out`. A cell that only partly overlaps a room is kept out whole, so soil begins up
  to 0.6 m (one cell) outside a wall.
- **Why not done:** your handoff lists it under "Not covered".
- **Is that a reason?** No blocker: it was not done. The owner has not removed it, and the heading does not remove it.
- **Done means:** dig beside any below-grade wall in a Play window and reach the wall's outer face with no empty slot
  between soil and wall.
- **First step:** in `pond_ground.cpp` and `pond_ground.h`, decide from the existing geometry code how a cell cut by a
  kept volume is represented (a cell already carries a `height`; nothing I read gives it a width). State the method to
  the owner in one sentence only if it needs a new cell shape.

### O3. Ground over a deep room is not soil (A1)

- **Asked:** "Everything outside the house is diggable".
- **What exists:** `read_ground` keeps the air over each world floor up to the ground's top. "Soil over a deep room's
  ceiling (freight hall, vault) is not ground, and the turf over it cannot be cut."
- **Why not done:** "the package gives floors, not ceilings".
- **Is that a reason?** No. The design has ceilings: for example
  `plant_room/shell/plant-room-shell.ceiling` is a node the room tests assert, and `plant_stairwell` has a `roof` part.
  The package writer or `read_ground` can be given the ceiling height.
- **Done means:** the turf above the freight hall and the vault can be cut and the soil down to their roofs dug.
- **First step:** find what the package writer emits per room and add the ceiling or roof height to the kept volume
  (`GroundModel::Keep::high[1]`, today always the ground's top).

### O4. The wall banks and the new ground occupy the same space (A1)

- **Asked:** the universal soil; "the wall dig banks are only a prototype".
- **What exists:** `ca24239` places the nine banks' cells; `a17e380` lays the lattice outside the same walls. Banks are
  "placed but not dug" and overlap.
- **Why not done:** the handoff says "one of the two has to give way there".
- **Is that a reason?** No owner decision is missing: the decision already says the banks are only a prototype, so the
  universal ground is the soil and the prototype yields. Do not delete the prototype; make it not occupy the ground.
- **Done means:** beside every wall with a bank there is one soil, and every visible box of it can be dug and filled.
- **First step:** in `build_walk.cpp`, the `excavation_cell` branch of `read_scene`, and in `read_ground`, decide which
  cells are emitted; bury or omit the bank cells that lie inside the lot lattice.

### O5. The strata line is not in the package (A1, later minerals)

- **Asked:** materials by depth are needed by your own design; the owner wants minerals later.
- **What exists:** `house_terrain.ground_strata()` in Python and the reader of `ground_stratum` in `read_ground`. The
  writer line is missing, so every cell is one soil.
- **Why not done:** it belongs in Turing `src/compiler/machine_studio_property_target.py`, "which this branch does not
  touch".
- **Is that a reason?** No. Nothing in your brief forbids a Turing checkout; its limit on directories concerns Nodus. It
  is one call beside the existing `add("garden_soil", ...)` (line 2544 on Turing `main`). It is a Python writer line and
  needs no compile. Open a Turing branch through the checkout system.
- **Done means:** the laid package holds `ground_stratum` lines
  (`grep -a '^ground_stratum' <package>/studio-property.sdl.txt`), and the ground's per-material count shows topsoil and
  stone separately after digging below 0.60 m.
- **First step:** `add("ground_stratum", depth, material, vein, share)` for each row of `house_terrain.ground_strata()`,
  and check how that writer reaches `engine_toy` modules.

### O6. Removing and filling a voxel has never happened (A2)

- **Asked:** "Voxels must be removable and fillable, or it is 'not finished'." By that test it is not finished.
- **What exists:** `dig`, the new `GroundOrder::fill` (refused on a sealed cell, on standing water, where the walker
  stands, or with no spoil), `use()` and `fill()` for the hand. No C++ test names `pond_ground` or `GroundModel`.
- **Why not done:** no build.
- **Is that a reason?** Blocked on the main session for the build. Writing a test was not blocked.
- **Done means:** a test drives the model through dig, fill, save, reload and compares cell mass and spoil; then, in a
  Play window: cut turf, dig down at least three cells, stand in the hole, fill it, see the turf return.
- **First step:** write the test against `survey_model`, `GroundOrder` and `pack_ground_model` / `unpack_ground_model`
  and register it in `CMakeLists.txt`.

### O7. Behaviour the old shell had that the canvas does not (A1)

- **Asked:** the soil system working; "Nothing outside the canvas".
- **What exists:** nothing for these three: installing the aquarium with the shovel (`read_ground` throws on a package
  with the aquarium already installed), setting shoring timbers (`build_walk.cpp` buries the `tunnel_lumber` poses), the
  wheelbarrow's soil cards.
- **Why not done:** listed as "not ported".
- **Is that a reason?** No. Losing behaviour in a move is a regression. Each is owed:
  - **O7a** aquarium installation, and laying a package where it is already installed;
  - **O7b** shoring frames (`GroundOrder::shore` exists in the model; nothing issues it from the hand);
  - **O7c** the wheelbarrow's soil cards.
- **Done means:** each done in a Play window with rows and cables only.
- **First step:** read the old shell's handlers in Turing
  `src/compiler/machine_desktop_runtime/house/studio_property_scene.cpp` and list the orders each sends.

### O8. Holes far from the walker lose their boxes (A1, A2)

- **Asked:** soil universal over the lot.
- **What exists:** a fixed pool of 3,072 boxes; "when more cells show, the nearest to the walker have them".
- **Why not done:** noted as a limit.
- **Is that a reason?** No. A dug hole that stops being solid or visible away from one walker affects the Resident, other
  actors and the view. State the measured count of shown cells for a realistic dig and what happens past it.
- **Done means:** dig past the pool's size and look back at the first hole; it is still there for every actor.
- **First step:** in `pond_ground.cpp` near line 874 to 935, report how many shown cells one column of digging uses.

### O9. Rockers on always-on machines do nothing (A6)

- **Asked:** the rear switches are part of the power board's circuit, on the machines that have them.
- **What exists:** only the sheet machines, the panel-order server, HAL's panel and the freight lift use `mains_latch`.
  The compute rack, synth rack, avatars and others are laid with `always_on()` latches. Your note says their rockers
  "still reach nothing". The fabricators in `build_fabricators.cpp` are also laid always-on; whether they have rockers I
  did not check, although your after-lay list says the fabricator rack's machines "go off at their rockers".
- **Why not done:** "those boards have no supply to switch".
- **Is that a reason?** No blocker: it was not done. The house has a power machine and `wire_mains`; a board with a
  rocker can be given the supply and a switched latch. A rocker that switches nothing is a decoration.
- **Owner's rule, 2026-12-26 (UTC):** "items should not be made to not have power switches just because it would interrupt, part of the entire game is to have the ability to break it". So all of them, the machines that make the picture and carry the players too.
- **Done means:** a list of every machine with a `power_switch` part, each pressed in the laid house, each going off and
  coming back.
- **First step:** enumerate the placements that have a `face_control` of machine `power` in the package, and match each to
  the `h.power_board(...)` call that lays its board.

### O10. The Resident's rack rocker does nothing (A6)

- **Asked:** as O9.
- **What exists:** `lay_hal` lays `resident + ".nn_input"` with `on_mains()`; `rocker_board` only knows boards laid under
  their own identity.
- **Why not done:** "its supply feeds a table of another name".
- **Is that a reason?** No. You know the table name. Route the press to it.
- **Done means:** the Resident's rocker turns that board off and on; HAL's supply record shows the change.
- **First step:** extend `rocker_board` in `house_build.cpp` for the `resident` board and use `mains_latch` at the
  `power_board` call for `target` in `build_offices.cpp`.

### O11. The switch is not a circuit with ground and common (A6, A7)

- **Asked:** "connected as a circuit on the power board ... an integrated part of it with the ground and common".
- **What exists:** `cooling_parts.power_latch` records the rocker's identity as `switch`; Nodus sends a face-control press
  as an `int32` to `power_latch:switch`. I found no trace, net, conductor, ground or common added between the rocker part
  and `fit_power`'s `power_board`.
- **Why not done:** the note does not say; it treats the latch setting as the whole answer.
- **Is that a reason?** No blocker. "Only the switch is added" forbids other materials on the card, not the switch's own
  wiring.
- **Done means:** the design graph shows the switch's conductors from the rocker to the power board including ground and
  common, visible in the laid house, and the latch's switch pin is fed through that board's circuit.
- **First step:** read how this code declares a circuit (`pcb.Trace` and `pcb.Ribbon(..., ground=...)` in
  `hal_panel.py`) and add the switch's connector and conductors in `cooling_parts.fit_power`.

### O12. HAL off by default is established only by reading (A5)

- **Asked:** "have the hal machine start with the power switch in the back off".
- **What exists:** the chain reads correctly: `hal_panel.panel()` sets the rocker to `OFF`; `mains_latch` gives HAL's
  board mode 2 with `was_on` false, so it stays off until pressed; `hal_supply` takes the board's `power_good`;
  `hal_model_service::load` fails with code -1 when `supply_.powered` is false, and it starts a server only on an explicit
  load order.
- **Not established:**
  - **O12a** that `rear_rocker` finds HAL's face control. If the placement name does not match the board's owner it
    returns nothing and HAL is laid with `on_mains()`, silently on.
  - **O12b** what happens after a player presses ON and the house is saved and restarted. The latch saves `latched`, so
    HAL may come back on. Say whether that meets "off by default".
  - **O12c** whether the rocker's paddle visibly moves when pressed. I saw no pose change in the route you added.
- **Is that a reason?** Blocked on the main session's build and lay, except that O12a can be made to fail loudly now.
- **Done means:** after the lay, HAL's panel is dark, a model load order returns failed, a press lights it, a load then
  starts the server, and no `llama-server.exe` exists before that.
- **First step:** make `lay_hal` throw if HAL's board has no rocker.

### O13. The earlier plans are not reported (A4)

- **Asked:** "check continuation reports or plans"; your brief said to find the earlier plans first.
- **What exists:** the handoff says what the `pond_ground` row and the old shell did. It names no plan or report.
- **Is that a reason?** No blocker: it was not reported.
- **Done means:** your next report lists the files searched (`engine_toy/bulletin`, `engine_toy/*.md`, `nodus/docs`,
  `speaktome/AGENTS/experience_reports`) and what each says about soil, or that none does.
- **First step:** that search.

### O14. Floor edges are still open in at least eight places (A11, A12)

- **Asked:** "every floor edge of the house must end at a wall, a rail or soil, never open air".
- **What exists:** the audit, the freight landing sill, and a test that allows eight whole places to stay open
  (`STILL_OPEN` in `tests/test_house_floor_edges.py`). Because whole places are allowed, a new open edge in `terrain`,
  `private_garden`, `garage` and the others passes the test.
- **Why not done:** "the owner has not said how each is to be closed".
- **Is that a reason?** No longer. The owner answered "I don't know". So you propose, using what the house already does,
  and ask for one yes or no. A kerb lower than 0.90 m does not close an edge in this audit. Swept tubes (the existing
  rails) are ignored by the walker.
- **The proposals to put to the owner** (verify each at the place before building it):
  - **O14a** Freight shaft top in the yard (7.4 m; also the landing threshold's end edges and the rear-plot turf edges,
    8.3 m): box guards at least 0.90 m on the sides not used for loading, like `_brick_wall` in `house_garden.py`; make
    the shut sidewalk doors a floor surface, the way the sill was added to `FREIGHT_FLOORS`.
  - **O14b** Garage service pit, 12 edges, 3.0 m: grating floor surfaces over the open trench with one way down, so the
    car still drives over and the pit stays.
  - **O14c** Basement stair's open side, `straight-flight.tread_1` to `tread_13`: box balusters like
    `stair-and-landing.entry_guard_{i}` in `studio_room_parts.py`, or a floor-to-ceiling divider as in the plant stair.
  - **O14d** Dark studio's floor sleeve under `patch_stand`: a cover plate that is a floor surface.
  - **O14e** `generator-floor.deck_front` gap (5.3 m onto nothing): extend the deck or box in the gap.
  - **O14f** Service court edges in front of the generator (up to 8.3 m onto nothing): a brick wall with coping like
    `service_court_front` and `service_court_return`.
  - **O14g** Pond rim and the `house-site.east_pond_*` turf edges (8.3 m onto nothing): first see whether the new soil
    boxes close them in the running house; otherwise extend the floor to the pond's soil.
  - **O14h** Roof weather station landing: replace the tube `platform-guard` with box guards, leaving the ladder side.
- **Done means:** `python house_floor_edges.py` prints no place; `STILL_OPEN` is empty or lists exact edges the owner
  accepted.
- **First step:** send the list above (corrected by looking) as one message, and meanwhile narrow `STILL_OPEN` from
  places to edges.

### O15. The generator stairwell is not proven safe (A11)

- **Asked:** "you can jump out the map, stuff just dead space for no reason".
- **What exists:** `fa96309` closed the plant stairwell; the audit lists no plant-stair place.
- **Gaps:** the owner said **jump**. The audit moves a walker that steps; it does not model a jump. The package line
  `controls 2.1 2.0 3.6 0.0025` gives a jump speed of 3.6 m/s, about 0.66 m of rise if gravity is 9.81 m/s² (the
  walker's gravity is a law I did not read). With the 0.202 m step that is close to the audit's 0.90 m rail height. No
  dead-space check was made at all.
- **Is that a reason?** Blocked on the lay for playing it; the jump audit was not blocked.
- **Done means:** the audit takes the jump height into account and passes on the plant stairwell; after the lay, someone
  jumps along every edge of the stair and the top landing and stays inside.
- **First step:** read the jump law used by `walk_world.cpp`, then raise `house_floor_edges.RAIL` to what a jump cannot
  clear, and report every edge that newly opens.

### O16. The lab room and its dead space are unchecked by you (A8, A9, A18)

- **Asked:** the room's purpose established and cleaned up or removed; a second door; no dead space.
- **What exists:** this was done by `fa96309` before your session, not by you: `glazed_bay` now runs wall to wall (its
  two glass side walls removed), a `lab_entry` door was added from the rumpus room at `LAB_ENTRY_WALL` = 1.30, and the
  bench and dyno desk moved into the office. Your handoff only mentions "the lab's rumpus door".
- **Missing:** no statement of what the room is for, whether any pocket nobody can enter remains, or how the new door
  sits against the office wall.
- **Done means:** a floor plan or Play-window walk showing rumpus room to lab directly, rumpus room to office, and no
  enclosed pocket the walker cannot reach.
- **First step:** from `house_walk`'s map, list the regions of the `clinical_lab` and office footprint that no connection
  or walk reaches.

### O17. The office is not yet a place to work at a notebook or terminal (A10, A13)

- **Asked:** "where a user might sit down at a notebook or terminal"; "do multiple things there".
- **What exists:** a box called notebook, a dark monitor on the return, a keyboard box, a stool.
- **Is that a reason?** Your notes give none. No blocker.
- **Done means:** a player sits, and the terminal shows and accepts text, and the notebook holds what is written.
- **First step:** find which existing rows give a readable and writable panel in the house and use them; do not invent a
  second terminal.

### O18 to O23. The dyno control room controls and reads nothing (A13)

Your handoff: "the desk is geometry after a lay". The owner asked for a control and readout room. The reason given for
each part below is only that it is "still not written". No blocker is named for any of them. Each is owed separately.

- **O18, chip and powered, timed board for the test cell.** Pattern: `generator_engine_chip.py`, laid by
  `build_power.cpp` `lay_generator_card`. Done means: a board with a power board and a timing card steps Engine Sim in the
  laid house. First step: write the cell's chip on the generator chip's pattern. A Turing compile needs the owner's OK.
- **O19, a `pcb_machine` with `panel-control` connectors on the console.** Done means: each of the nine controls in
  `dyno_console()` has a connector and pin. First step: follow `hal_panel.panel_board`.
- **O20, the `house_build` branch that cables the controls.** Done means: turning a knob in a Play window changes the
  cell's setting. First step: add the branch beside the `machine=="power"` route in `lay_control_desk`.
- **O21, a display for the readout.** Done means: the readout monitor shows the values in `dyno_desk.READINGS` from the
  running cell. First step: use an existing display row, as other house monitors do.
- **O22, absorber temperatures.** `dyno_desk.PER_AXLE` names two readings Engine Sim does not have, and
  `dyno_brakes.EddyCurrentBrake` "is run by no simulation yet". Done means: Engine Sim runs the two absorbers' laws and
  reports both temperatures. First step: read `dyno_brakes.EddyCurrentBrake` and connect it as each drum's brake.
- **O23, the cell and the garage rollers are not connected.** `dyno_desk.CELL` (`dyno_drums: 2`) is a dictionary that
  only a test reads, and I found nothing that turns the garage's roller parts from the simulation. Done means: with a pull
  running, the rollers under both axles spin at the reported drum speeds. First step: publish drum rpm from the chip to
  the roller joints.

### O24. The two-drum cell has control gaps (A15, A16)

- **Asked:** a second drum, and gearing.
- **What exists:** `_advance_two_drums` with a centre differential and `axle_sync`.
- **Found by reading `engine_cycle_sim.py`, not run:**
  - **O24a** HOLD RPM (`_update_dyno_controllers`) drives only `brake_load_nm`, the rear brake. Ungeared, the front drum
    is not held.
  - **O24b** `start_wot_dyno_pull` zeroes and restores only the rear brake, so a set FRONT LOAD stays on during a pull and
    changes the result.
  - **O24c** the engine-change path sets `brake_load_nm` to 0 and leaves `front_brake_load_nm` and `axle_sync` as they
    were.
  - **O24d** other uses of `brake_load_nm` alone (the stall test near line 4159) ignore the front brake.
- **Is that a reason?** Not mentioned in your notes.
- **Done means:** tests in `test_dyno_two_drums.py` for hold, pull, stop and engine change with two drums.
- **First step:** write the failing tests for O24a and O24b.
- Also tell the owner plainly: the four new settings and two drum speeds make a saved generator or plant state from before
  this change start fresh.

### O25. Three failing tests were dismissed by reading (A18)

- **Asked:** check `fa96309` "by the tests that already exist for rooms".
- **What exists:** the handoff says three other tests of `tests/test_room_parts.py` fail, "judged by reading the commits"
  to be unrelated.
- **Is that a reason?** No. A failure dismissed by reading is not checked.
- **The three**, identified by me from the line holding each assertion (not run; confirm them):
  - **O25a** `test_house_makes_every_room_it_has_and_mates_every_service`: no `sync` raceway edges against
    `len(FLASH_CONTROLS)`.
  - **O25b** `test_house_recipe_builds_a_matching_walk_map_and_site`: `freight_lift` counted among connections into
    `private_garden`, where only the two garden gates are expected. A lead to check: `3ff723b` added the freight access.
  - **O25c** `test_home_utilities_keep_water_networks_separate_and_feed_solar_into_the_bank`: the plant fuel stub to the
    day tank. Leads to check: `a6cdabd5`, `838bfa7f`.
- **Done means:** for each, the commit that broke it, and either a fix or the same failure shown on the default branch
  with command and output.
- **First step:** run those three by name on your branch and on `nogodsnomasters`.

### O26. Test results have no record (A19)

- **Asked:** "the test or audit you ran and its result".
- **What exists:** lists of new and "still passing" tests with no command or count.
- **Done means:** a table of command, machine and failure count, run after the merge (the default branch has changed
  since, for example `engine_toy/house_compute.py`, which you must leave alone).
- **First step:** run only these by name: the five new test files, `test_cooling_parts.py`,
  `test_engine_state_span.py`, `test_cycle_engine_snapshot.py`, `test_wot_dyno_pull.py`, `test_room_parts.py`.

## 5. Claims in your notes that are not proven

| Claim | Rests on | What would prove it |
|---|---|---|
| HAL's board has no power and its model cannot load until pressed | reading | the lay check in O12 |
| After the lay the sheet machines and server "come on as before and go off at their rockers" | reading; never compiled | each one pressed in the laid house |
| The pool boxes "sit at the world's origin today" (3,072 soil and water pairs, 384 turf pieces, 24 timbers) | reading the package and builder; "not seen" | look at the origin in the running house, or read their poses from the saved canvas |
| 88 kept volumes in the package as laid | no command given | print the count from `read_ground` |
| The row "has never had a ground" in the Nodus house | reading | read the row's saved state |
| The nine soil banks will stand behind their walls | reading; never compiled | lay and look |
| The plant stairwell and freight hall have no open edge | your audit on the design (stepping only) | O15, and play |
| Some audit drops depend on door and car pose | the note says the audit used "sidewalk doors shut flat"; the handoff says the 7.4 m shaft top is open "with the sidewalk doors open". These contradict | run the audit in both poses and state each result |
| Listed tests "still passing" | no command or count | O26 |
| Three failures are unrelated | reading | O25 |
| "tested" ground strata | no command or count | O26 |

## 6. What the main session has taken over

- Merging both branches, including resolving the handoff document's conflict.
- The first build of `house_build` (`nodus_house_build`) and the `pond_ground` row.
- The full lay, after the owner's OK.
- The after-lay checks you listed.

Do not do these. Compile errors and wrong behaviour come back to you. Do not treat the hand-over as a check: until you
see the output, your pieces are "committed; not checked". If you add commits, say so before the main session merges, or
say that they come after the merge.

## 7. Order of work from here

1. Send the main session the target list and order (O1), then fix what the compiler reports.
2. Make HAL's missing rocker a lay-time error (O12a) and settle the saved-state question (O12b).
3. Run the named tests on your branch and on the default, and settle the three failures (O26, O25).
4. Send the owner the floor-edge proposals as one list (O14); add the jump check (O15) and narrow `STILL_OPEN`.
5. Add the `ground_stratum` line in a Turing checkout (O5).
6. Write the `GroundModel` dig and fill test (O6), then make the banks yield (O4), bring soil to the walls (O2) and over
   deep rooms (O3).
7. Wire the remaining rockers (O10, O9) and the switch circuit with ground and common (O11).
8. Fix the two-drum control gaps (O24).
9. Build the dyno control room as a working machine: O18, O19, O20, O21, O23, O22.
10. Lab check (O16), office notebook and terminal (O17), earlier-plans report (O13).
11. Shovel duties (O7a, O7b, O7c) and the box pool (O8).

## 8. Needs the owner

- **Floor edges:** "Yes or no to each proposed closing in O14a to O14h?" The owner earlier said "I don't know", so you
  supply the proposal. Meanwhile do every other item.
- **Fill control:** "Is the shovel's trigger the right control for putting soil back?" Your reason for it: the use button
  is the dig. Keep the trigger meanwhile.
- **Wall banks against the new ground:** already answered. The banks are only a prototype, so the universal ground wins.
  Do not ask again (O4). Ask only if you want to delete the prototype.
- **Full lay:** "OK to do the full lay that brings these pieces in?" The main session asks this. Keep working meanwhile.
- **Turing compile for the dyno chip:** ask before starting any compile (O18). Write the chip meanwhile.

## 9. Rules that apply to this task in particular

- **Nothing outside the canvas; chips only on powered, timed boards.** You could break this by having Python or a shell
  drive the dyno cell or fill the readout. The cell must be a chip on a powered, timed board.
- **Never drive the graph as a subroutine.** A `GroundModel` or desk test must not step the house from inside a row. A
  test that is the host may step.
- **Use what is here.** Extend `pond_ground`; do not start a second soil system. Use Engine Sim's dyno; do not write a
  second brake or cell. Use the power board and `power_latch`; no new card.
- **Told it exists, it exists.** The fabricator, the timing card, the generator chip and the display rows are there; find
  them.
- **No Python in Nodus; Python in `engine_toy` is design source.**
- **No adopted jargon.** Say "game GUI" or "Nodus GUI" exactly. Say "tensor law" or "tensor row".
- **Branch work goes through the checkout system.** If it does not answer, tell the main session and stop.
- **You do not build, lay, restart, push or delete.** `studio-game/build-next` is the main session's.
- **Turing:** one compile entry, no interpreter lane, no compile without the owner's OK.
- **Leave `engine_toy/house_compute.py` alone** (shader session's change).

## 10. What your next report must contain

1. Branch names and new commit hashes per repository, and whether merged.
2. For each target in O1: built or not, with the first error verbatim if not (from the main session's output).
3. HAL: the result of each of O12a, O12b, O12c, with what was observed.
4. A table of every machine with a rear rocker: switched or not, and how checked.
5. The switch circuit: the file and lines declaring ground and common, or that it is still absent.
6. Soil: dig, fill, save and reload results with command and failure count; the distance from soil to wall face; the state
   over deep rooms; whether the banks still overlap.
7. The `ground_stratum` commit and the `grep` output from a written package.
8. The floor-edge audit's printed output after your changes, stepping and jumping, and the owner's answer per proposal.
9. The three test names, the breaking commit of each, and the output on both branches.
10. Every test you ran: command, machine, failure count.
11. O18 to O23 each separately: committed, test passed, played, or not started.
12. O24a to O24d: fixed with test name, or shown not to be a fault.
13. The lab: what the room is for, and whether any unreachable pocket remains.
14. The list of earlier plans read.
15. Every item of section 4 not named above, with its state. No item is dropped unless the owner removes it.
16. A plain statement of what has not been compiled, laid or played.

## 11. The owner's answers, 2026-12-24 evening (these override section 8 where they differ)

The owner answered the gathered questions with "all your picks" (the main session's recommendations), with one
exception about the soil banks. For this task that means:

- Shovel: use digs, trigger fills: **yes**.
- A Turing compile for the dyno desk's chip, seconds long: **yes**.
- Full lay: **yes, once the merged build is clean**.
- **The wall dig banks are NOT to be removed yet.** The owner's words: "when banks are removed i think we need to talk about giving the soil at large a notion of compaction/displacement as a continuous material in addition to the simplifying nature of using voxel regions for it". The banks were the prototype for what moving a wall does to the soil behind it. So: where a bank and the new ground overlap, do not delete the bank and do not carve the ground through it. Leave both in place, report exactly which cells overlap, and wait for the outcome of that discussion. Do not design the continuous material yourself; gather what already exists for it (`engine_toy/house_terrain.py` has displaced material spread over lawn with a crown and an angle-of-repose exchange law; `pond_ground` has pore-water exchange laws; neither has a compaction state) and write that inventory into your next report.

Do not ask any of these again. A question that is still listed as unanswered stays open.
