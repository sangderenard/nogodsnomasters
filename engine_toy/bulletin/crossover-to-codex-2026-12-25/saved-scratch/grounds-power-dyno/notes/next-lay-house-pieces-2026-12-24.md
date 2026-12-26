# What the next lay needs from claude/house-next-lay (2026-12-24, night)

| Repository | Commit | State |
|---|---|---|
| workspace | `f6b054d8` (after `634168aa`) | committed; merges into `claude/next-lay-together` (`a6b17e4`) with no conflict |
| nodus | `c053967a` | committed; has `claude/next-lay-together` `7a03530` merged in. Syntax-checked with clang-cl, not built |
| turing | `6e3958347` | committed; merges into `main` and `claude/phong-shader-selector` with no conflict |

**Turing `6e3958347` must be merged into the writer before the package is written.** Without it the package has no `map_dyno_cell` and no
`ground_stratum` line, the dyno desk is laid with no card, and the ground is one material. The package command is the usual one.
No new Turing compile: the dyno's chip is a Python chip on its card, like the generator's.

## Build and test
Targets: `nodus_house_build`, `power_latch_test`, `pond_ground_dig_test`, and the rows `power_switch` (new), `dyno_readout` (new),
`power_latch`, `pond_ground`, `board_controls`. The new row files are found when CMake configures again.

| Command | Covers | Run? |
|---|---|---|
| `power_latch_test <work folder>` | the rocker in series with the latch, starting open and closed | not run |
| `pond_ground_dig_test` | soil dug and filled by order and by hand, past the survey, saved and loaded, wet cell | not run |
| `python -m pytest tests/test_garage_pit.py tests/test_cooling_parts.py tests/test_power_switch.py tests/test_dyno_desk.py tests/test_ground_strata.py` | pit sizes and travel, floor steel, the switch's three wires, desk, strata | 52 passed |
| `python -m pytest tests/test_dyno_cell_chip.py` | the desk's chip on Engine Sim | 6 passed |
| `python -m pytest tests/test_house_floor_edges.py` | open floor edges | 1 passed, 74 s |

`pond_ground_dig_test` does not run the water and slump laws.

## Look for in the package
- `grep -a -c '^map_dyno_cell'` : 1. `grep -a -c '^ground_stratum'` : more than 0.

## Look at in the house
- Garage: concrete floor, no gap at the wheel bed's covers or gratings; you can walk over them and not fall.
- Service bay: the deck, beams and posts overhead; the posts and dyno stands stop you.
- Dyno desk: its controls press; START runs the engine and PULL makes a pull. **Its screen stays dark** (the renderer has no port for it).
- HAL starts off; its rear rocker turns it on, and off again. The same for the Resident, the server and the printer, which start on.
- **The rocker does not move when pressed**, and neither do the wheel bed, gratings or drums. No control has a pose output yet.

## Added 2026-12-25: floor edges, lift doors, soil law
**Merge** `claude/house-next-lay` in Turing (`d9cbb020e`, before the package is written), workspace (`22b9182dc`) and Nodus (`66bc26e91`, already on top of `37d0080`).
The checkout service refused to merge `claude/next-lay-together` into the workspace checkout: that branch is not registered for the workspace. My workspace
branch therefore stands on `f6b054d8` and lacks `ee345ca` (the network players' rockers) and the static-linking docs.

**Build and run:** `house_use_test` (new `lift_doors()`; only a syntax check so far). `house_floor_edges.py` over the new package should give 1 open edge.

**Look at in the laid house**
- Service court: walk from the turf onto the pipe collars and the drain; nothing drops you.
- Dark studio riser plate, and the basement stair's balusters, two to a tread.
- Lift garden doors: walk over them shut. Call the car: from when they part until it arrives, all four sides are barred. No gate is drawn.
- Wade into the pond and out again on every side.
- Roof: steel mesh all round, open only at the ladder.

**Soil packing:** now built; see the last section.

**Photo sleeve (workspace `22b9182dc`).** The hole in the bright studio's floor and its counterpart in the equipment room's ceiling are cut only when the
photo cabinet is placed, the condition `install_services` already used. The stripped house has no cabinet, so both slabs are whole.
Look at: the studio floor beside the stage's rear right corner, and the equipment room's ceiling under it.
`fa7c032` is not in the branch: the checkout service refuses it (404, `claude/next-lay-together` is not registered for the workspace).
`git merge-tree` finds no conflict. On a scratch copy of the merged result the floor audit gives 1 open edge and 18 tests passed.
The audit never flagged this hole, so its count says nothing about holes that small (0.42 x 0.33 m).

## Added 2026-12-25, evening: soil packing in the ground machine
| Repository | Commit | State |
|---|---|---|
| workspace | `a0d595a9d` | merges into `claude/next-lay-together` (`604bcbf`) with no conflict |
| nodus | `b8ce7efe8` | merges into `claude/next-lay-together` (`aa0210b`) with no conflict |
| turing | `7f540ce79` | merges into `main` (`6a0c8eadf`) with no conflict; needed before the package is written |

**Exporting the property (`studio_property.py`, `compile_excavation_water`) now starts one Turing compile: `excavation_water_press`.** It needs the owner's OK first.
20 inputs, 7 outputs, 64 cells a call, 14 shared subexpressions. The three laws beside it were written within about a minute of each other. It has not been tried.
Without its line in the package the ground is laid without it: dug, filled, fallen and backfilled soil is still loose, and press orders do nothing.

**Tested:** `pond_ground_dig_test`, built alone in `F:/scratch/house-next-lay/dig` with cl against `build-next`'s `nodus_tensor_core`: 0 failures.
Its law rows are answered by `tests/soil_laws_reference.h` (plain C++ from the same symbols), not by the compiled rows.
`tests/test_soil_packing.py`: 19 passed. `build_outdoors.cpp`, `build_objects.cpp`, `build_walk.cpp`, `pond_ground.cpp`, `walk_collide.cpp`: syntax check only.
**Not tested:** the compiled press law, the builder's new lines on a real package, the row in the laid house, how it looks.

**Look for in the package:** `ground_soil` 3 lines, `ground_backfill` 1, `ground_press_law` 1.
**Who presses:** nothing in the house yet. Orders go in on the ground table's `ground_order` input (`GroundOrder`, house/pond_ground.h):
- `press`: value = x, y, z of the contact in metres, pressure in Pa, radius of the patch in metres.
- `press_wall`: which = 0 +x, 1 -x, 2 +z, 3 -z (the way the face looks); value = old face, new face, low and high end along the wall, the wall's foot height.
Limits: soil a wall pushes out goes to the spoil, not into a heap (no cells above the grade); mixed soil takes the material of the cell it ends in.

## Who could press the soil (read from the code, 2026-12-25, night)
**No row in the house knows a moved wall, and none knows a wheel's load.** `WalkEdit` has no wall: it carries poses, doors and actors, and its senders are the photo desk,
the avatars, the inventory's parts and the ground itself.
- **Walls.** Laid and unused: the Room edit card (`edit-clearance`: distance, frontier, heave, allowed) and its asker, the `edit_ask` / `edit_answer` ports, the Room editor in
  the shed (an inventory part), and `wall_press_target / _soil / _member / _tile` for 82 walls in the package. `nodus_house_build` reads none of the `wall_press_*` lines.
  The part between them, which wall is aimed at, asking the card, moving the wall's parts, keeping the distance, was the old shell's (`step_wall_press`,
  `aimed_wall_press`, `pose_wall_press` in `turing/src/compiler/machine_desktop_runtime/house/studio_property_scene.cpp`). It went with the shell in turing `01f1b5fa0`;
  Nodus `docs/HOUSE_PORTS_THE_OLD_SHELL_SERVED_2026-12-19.md` lists `edit_ask` and `ground_order` as fed by nothing.
- Twelve walls have a foot at 0 or -4.4 and may move out: generator, equipment, rumpus and service bay front, rumpus rear, lab east and front, cellar east, plant room all four.
- **Wheels.** The house has no vehicle. The wheelbarrow is fixed. The dyno cell's wheels stand on drums over concrete.

**Later the same night:** the packing law's loose-fill line was corrected. Merge `claude/house-next-lay` again (workspace, then Nodus) **before** the one compile of
`excavation_water_press`, or the compiled law has the old line. Turing is unchanged. `test_soil_packing.py` and `test_ground_strata.py`: 23 passed; `pond_ground_dig_test`: 0 failures.

## The wall press row (2026-12-25)

Nodus `claude/house-next-lay`: `module_library/source/tools/house/wall_press.{h,cpp}`, `tools/wall_press.cpp`, laid by
`lay_wall_press` in `tools/house_build/build_objects.cpp` (table "Wall press"). It needs a new lay; no Turing compile and no
new package (it reads the wall_press_* lines that are already exported).

- Hold the Room editor. Trigger at a wall within 2.4 m: it starts outward. Use: it starts back in. Either one stops it, and so
  does putting the tool away. The old shell had hold-to-move; the house's wires carry presses, not held buttons.
- Wires: inventory "selected item" (split when the ground is there), "unclaimed use", "unclaimed fire" -> wall_press -> the
  ground, or the walker's doors; walker "control aim" (split) in; asker pins 0 and 1; walker "edits"; ground "orders".
- The asker's canvas ports `edit_ask` / `edit_answer` are not declared when the row is laid (nothing used them).
- Time is the tick's own seconds, as in Walk / Collide. Its table has a power board and no timing card, because the package
  fits no crystal on the Room edit card.
- Parts shared by two walls (109 of 205) follow both. The old shell let the last wall moved overwrite the other.
- Tested: `pond_ground_dig_test`, 0 failures, with the row and the ground wired by the test, the card and the packing law
  answered in plain C++. The builder is only syntax-checked. Not laid, not played.
- Seen on the way: the builder cables nothing to the ground's room clock (pin 0; build_timing.cpp says the House Clock is not
  laid). Digging, filling and pressing need no clock; water movement and collapse in the ground do. Read in the source, not
  checked in the running house.

### Correction, same day: the Room edit card has no chip

The wall press asks the Room edit card, and the house lays that card's socket empty. Nothing in the Nodus house can fit a chip
(`inventory_chip_seat` is read into the inventory's settings; no code outside the tests and machine benches binds a socket).
An empty card answers zeros, `allowed` 0, and the row then moves nothing. So laying `8395083` alone changes nothing to see.

- Builder: `lay_cabled_socket` now lays a chip when its compiled product is beside the socket's table
  (`<table's folder>/product/nodus-row-tool-product.receipt`), and says so when the Room edit card has none. No socket of
  lit-full-house has a product today, so the others are laid as before.
- Needed (the owner's OK first): one Turing compile of `room_edit_row`. The packaged request has its source and paths taken
  out, so write a fresh one: `room_edit_rows.row_request(<folder>)` in engine_toy, then
  `nodus/tools/turing_row_tool_compiler.py --request <folder>/room_edit_row.request.json`, then copy `<folder>/product` beside
  `edit-clearance.machine-table.txt` in the package, then lay Nodus `703f7b095`. A new export writes a new
  folder without the product, so it has to be compiled again, or by the export as emissive_importance.compile_product is.
- Run on the real package in a scratch graph (F:/scratch/house-next-lay/lay/try.cpp: real builder code; walker, inventory and
  ground as bare rows): 82 walls, 37 with a foot below the lawn, 389 parts, 48 tiles, every cable accepted, 200 ticks, with the
  ground and without. It builds the whole of nodus_house_build's code; it does not lay the house, and no wall moved in it.
- Turing 01fdefabd is on local main only; checkout_merge takes origin/main (f4c5c038c), so my Turing branch lacks it. My
  Turing work is all in main already.
- Read in source, 17:45: the builder's keep-key covers the scene file, blueprint-geometry-rooms.txt and the builder's sources, NOT
  chip products. Put the product in the package before the first lay with be1845643 or later. If that builder has already laid
  this output name, a product added afterwards is not seen ("house unchanged", or an old checkpoint): lay to a new output name.
- The adopted chip goes under nodus/module_library/products/house/<same folders>/product (164 characters); its longest DLL path
  comes to about 246 of Windows' 260. Not tried.
