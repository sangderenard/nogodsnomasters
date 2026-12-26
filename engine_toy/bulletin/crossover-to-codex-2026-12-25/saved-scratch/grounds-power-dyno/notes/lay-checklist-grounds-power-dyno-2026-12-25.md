# Lay checklist: soil, rear switches, dyno, floor edges (grounds-power-dyno, 2026-12-25)

For the main session, before and after the full lay. Nothing here has been laid or played. The Nodus code was
compiled once by the main session (`claude/next-lay-together` `7a70eb3`); none of it has been run.

## 1. Tests to run before the lay

Nodus (build tree `studio-game/build-next`; all exist on the merged branch):

| Command | What it covers for this work | Passing |
|---|---|---|
| `house_rows_test <scratch folder> pond_ground inventory walk_collide power_latch control_desk` | each row builds from its catalogue file, saves its settings, loads them into a second row unchanged, takes three empty ticks. For `pond_ground` this is the new settings format (version 2) with no survey. | last line `0 failures` |
| `ctest -R inventory_pickup_test` | `inventory.cpp` with its two new pins (15 `selected item`, 16 `unclaimed fire`) still picks up and returns unclaimed rays | passes |
| `ctest -R house_use_test` | the walker's use ray, doors and edits (`walk_world.cpp`), which the ground's boxes ride on | passes |
| `ctest -R sheet_motion_controls_test` | the control desk's face controls (a changed header) | passes |
| `ctest -R house_power_delivery_test` | the house's mains to a board's latch, which the rear rockers now switch | passes |

There is no test of the ground's dig, fill, save and reload yet. I am writing `pond_ground_dig_test`; it is not
on the branch at the time of this note. Until it is, dig and fill are checked only in the laid house (section 4).

`engine_toy` (run from `engine_toy`, `PYTHONPATH` = the Turing folder), each by name, zero failures expected:
`tests/test_power_switch.py`, `tests/test_dyno_desk.py`, `tests/test_dyno_two_drums.py`,
`tests/test_ground_strata.py`, `tests/test_house_floor_edges.py`, `tests/test_cooling_parts.py -k "latch or rocker"`,
`tests/test_engine_state_span.py`, `tests/test_cycle_engine_snapshot.py`, `tests/test_wot_dyno_pull.py`.
My last results (2026-12-24, this PC, from the branch checkout): 3, 1, 5, 3 passed; the floor-edge test passed inside
a 4-test run of 779 s; 18 passed; the last three together 17 passed. `tests/test_room_parts.py` has three failing
tests whose cause is not established (runs were stopped for the drive switch; being run again).

## 2. The lay itself: where it can stop, by design

`nodus_house_build` throws with these messages if the package is not what the new code expects:

- `HAL's machine ... has no rear rocker in the package` : the package was written before `studio_property.py`
  gave rear rockers machine `power` (the package on disk today has them with an empty machine). The lay needs a
  package written from the merged `engine_toy`.
- `The ground cannot be laid with the aquarium already installed` : `pond_aquarium` line starts with 1.
- `The garden shovel is not among the inventory's parts` : `garden_soil` names a part no `inventory_part` has.
- `Invalid pond terrain region`, `Invalid ground stratum`, `Invalid world bounds`, `Invalid walk surface`,
  `Invalid ground pool poses`, `Invalid tunnel lumber` : a malformed line of that kind.

A lay that stops on one of these is a finding to send back, not something to work around.

## 3. Read from the laid house before starting it

- `grep -a -c '^face_control .* "power" "o' <package>/studio-property.sdl.txt` : more than 0 (rear rockers carry
  machine `power`, action `on` or `off`). HAL's line (`.../hal_frames/hal-frames.power_switch`) ends its quoted
  fields with `"power" "off"`.
- `grep -a -c '^ground_stratum' <package>/studio-property.sdl.txt` : 0 is expected today (the writer line is not
  written); every soil cell is then one material. Not a failure.
- The table `Pond ground` has a row `pond_ground` whose pins include `use ray`, `unclaimed use`, `hand item`,
  `walker edits`, `trigger`; cables exist from the inventory's `unclaimed use`, `selected item` and
  `unclaimed fire` to it, and from it to the walker's `unclaimed use` and `edits`.

## 4. Look at in the running house (a Play window), and what counts as passing

Soil:

1. Stand at the world's origin (inside the house, x 0, z 0, lower storey). **Pass:** no box of soil or water
   there. (Before this lay the pool's 6,912 boxes are on identity poses there, by reading.)
2. Walk the lawn and the pond's edge without the shovel. **Pass:** the lawn looks as before; the pond's floor and
   the soil round it show; use still opens doors and picks things up.
3. Take the garden shovel from the shed and select it. Use on the lawn, outside the house. **Pass:** a 0.6 m
   square of turf goes and a box of soil shows about 0.25 m below the lawn.
4. Use on that soil. **Pass:** the box goes; you can step into the hole and stand on the soil below. Repeat three
   cells down. **Pass:** you keep descending; the walls of the hole are soil boxes; you do not fall through the
   world.
5. Aim at a soil face from inside the hole and pull the trigger. **Pass:** the empty cell in front of that face
   fills. Fill the top cell. **Pass:** the turf comes back.
6. Select the pistol and pull the trigger. **Pass:** it fires as before and nothing fills.
7. Put the shovel away; use on soil. **Pass:** nothing is dug.
8. Dig beside a below-grade wall (the lower storey's outer wall). **Pass for this lay:** soil stops within 0.6 m
   of the wall and no soil box is ever inside a room. **Known shortfall:** an empty slot up to 0.6 m wide between
   soil and wall; the turf over the freight hall and the vault cannot be cut.
9. Save, stop, start. **Pass:** the hole is as it was left.
10. The nine wall banks stand behind their walls. They overlap the lattice's ground (both are kept by the owner's
    order). **Pass:** banks visible when their wall is opened as before; no flicker where a dug hole meets one is
    promised.

Watch for: soil boxes that appear late or never after a dig (the edit wire has 512 slots; the first pass sends
about 7,000 pose edits, so the first seconds after the start may show boxes arriving).

Power:

11. HAL's panel after the lay. **Pass:** dark; a model load order answers failed; no `llama-server.exe` process.
12. Press HAL's rear rocker. **Pass:** the panel lights; a load order then starts the server. Press again.
    **Pass:** dark again. The paddle itself does not move (no face control in the house moves on a press).
13. Sheet machines (`bench_printer`, `sheet_cutter`, `sheet_brake`), the fabricator rack's `server`, the freight
    lift controller. **Pass:** on after the lay as before; each goes off and comes back at its own rocker.
14. Every other rocker (compute rack, synth rack, avatars, the rest of both racks). **Expected, not a pass:**
    pressing does nothing; those boards are laid always on. This is owed work.

Dyno and rooms:

15. The control room, desk and four rollers are there; rumpus room to lab by the new door. **Pass:** walkable,
    nothing blocks the door. **Expected, not a pass:** the desk's knobs, buttons and readout do nothing.
16. Plant stairwell: walk and jump along every tread and the top landing. **Pass:** you stay inside.
17. Freight hall bottom landing: step toward the car. **Pass:** the sill carries you; no 0.4 m gap.
18. Still open, by the audit (proposals in the next report): freight shaft top in the yard, garage service pit,
    basement stair's open side, dark studio floor sleeve, generator `deck_front`, service court edges, pond rim,
    roof weather landing.
