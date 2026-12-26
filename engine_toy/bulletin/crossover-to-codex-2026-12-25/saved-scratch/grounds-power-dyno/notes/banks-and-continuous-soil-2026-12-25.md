# Wall dig banks against the new ground, and what exists for a continuous soil state (2026-12-25)

The banks stay. Nothing here removes one or digs through one, and nothing here designs a soil material.

## Do the banks and the ground share space?
**No, not as committed.** Each bank has its own floor, and the ground keeps out of the whole column above any fixed floor. I ran a
Python copy of that rule over the laid package: 3,688 bank cells in 9 banks (916 m3), 0 of them overlapping ground.
This corrects what I wrote before, that they overlap. The C++ itself has not been run on it.

**What they would share if the banks' floors did not hold the ground back** is the list to have before the banks are discussed:
`bank-ground-shared-space-2026-12-25.csv`, one row per bank cell and ground cell, with the shared volume (29,584 rows).
A ground cell is 0.6 m, address (ix, iy, iz) from the origin (37.18, -4.457, -6.25).

| Bank | Bank cells | Would share space | Bank m3 | Shared m3 | Ground cells |
|---|---|---|---|---|---|
| `generator/front` | 280 | 280 | 68.2 | 67.4 | 495 |
| `equipment/front` | 400 | 400 | 99.1 | 98.0 | 605 |
| `rumpus_room/rear` | 560 | 560 | 141.9 | 135.6 | 825 |
| `clinical_lab/east` | 1080 | 1080 | 278.5 | 265.2 | 1650 |
| `clinical_lab/front` | 440 | 440 | 109.9 | 109.5 | 715 |
| `cellar/east` | 120 | 120 | 22.3 | 21.2 | 165 |
| `plant_room/west` | 320 | 320 | 78.2 | 75.5 | 550 |
| `plant_room/front` | 440 | 440 | 106.2 | 97.4 | 600 |
| `clinical_service_bay/west` | 48 | 0 | 12.0 | 0 | 0 |

**A consequence to know about:** keeping out the whole column also removes the earth above each bank, up to the lawn. Cutting turf over a
bank finds nothing to dig. Together the bank floors keep 5,955 ground cells (1,286 m3) out.

**Found on the way, and fixed in the Nodus checkout (not committed, not compiled):** the freight lift's shaft counted as solid earth,
216 cells, because its only floor is the car, which moves. With the fix, 0.

## What already exists that a continuous soil could use
"Laid" means its Nodus row is in the builder. "Old shell" means it worked in the earlier C++ shell and has no Nodus row.

| Piece | Where | What it holds or does | Runs today |
|---|---|---|---|
| Ground cell | Nodus `pond_ground` | **Mass and height separately**, pore water, standing water, material number. Mass over height is already a density in all but name | Compiled, not laid |
| Wet collapse | `excavation_water.wet_collapse` | Moves mass and its water between cells; lands at `moved x (1 - packing)` high, packing 0.18, up to 0.14 more when wet | Compiled, not laid |
| Water balance, permeable port | `excavation_water` | Pore, free, spilled and drained water; flow through a door or seal | Compiled, not laid |
| Bank fall and dig | `room_edit_rows` (Room Edit card) | Soil that falls packs lower; soil dug out swells by `1 + packing` and fills the cavity before it makes a mound | Old shell |
| Packing per soil | `house_excavation` | clay 0.24, loam 0.17, sand 0.09 | Old shell |
| Wall press | `house_wall_geometry.press_wall`, `house_terrain.excavate` | A moving wall displaces topsoil and stone by volume, minus the cavity it can fill; speed by soil: loam 0.035, sand 0.05, clay 0.018 m/s | Design, old shell |
| Heave | `house_terrain.surface_heave`, `raise_tiles` | Spreads the displaced volume over the lawn with a raised middle | Design, old shell |
| Repose | `house_terrain.thermal_erosion`, `compile_thermal_flux` | Exchange between neighbours steeper than 30 degrees; also **Shift+F, settle loose soil**, in the garden beds | Old shell |
| Cavities | `house_config` `subsurface_regions` | Soil profile and empty volume per underground region | Design |
| Soil pressure on structure | `blueprint_structure.LOAD` | Pressure, area, weight and time on a buried member | Cards |
| Soil contact | Turing `dt_system/solids` `MATERIAL_SOIL` | Friction and sinking damping for things landing on soil | Turing |

## What is missing
- **No compaction state anywhere.** Mass over height exists, but nothing presses on a cell and makes it denser: not the weight above it, not
  a wall, not feet. Packing is a fixed number applied once, when soil falls.
- **The pieces disagree about volume.** The Room Edit card swells dug soil by `1 + packing`. The ground machine does not: a cell dug is one cell of
  spoil, and a fill goes in at full density.
- **No sideways push.** The wall press adds up a volume and puts it on the lawn. It does not move the cells in front of the wall.
- **No load path between cells,** so nothing in the ground knows what stands on it. Only the timber frames count as support.

## The earlier plan, which I had not reported
`engine_toy/HANDOFF_LOCAL_TO_CLOUD.md` (December 11 to 15) describes this system working in the old shell: "dug three soil columns", "observed falling
and compacting soil", 27 wet cells and one slump with water and soil conserved, timber frames, and an aquarium dug down in 240 cells. It
lists "broader underground terrain and material editing" as still open. Its test switches are for the old shell.
