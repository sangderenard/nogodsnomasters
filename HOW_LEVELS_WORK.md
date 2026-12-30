# How levels work, and how the holodeck was made into one

A level is a saved Nodus canvas that runs by itself when somebody presses Play. Everything in it that is said to work has a
table with rows that run. If a thing cannot be found running on the graph page, it is a picture of a thing, and it is not done.

The holodeck was first handed over as finished and was not. This page says what a level needs, what was wrong, what was
done about it, and how to check your own. Joining Meowdoku has its own page: [CONNECT_TO_MEOWDOKU.md](CONNECT_TO_MEOWDOKU.md).

## What a level is made of

| Part | What it is | Where it comes from |
|---|---|---|
| Template | Ground, sun, walker, renderer, sound, the service cabinet | `engine_toy/blank_map.py`, the same for every level |
| Room | The parts you see, what is solid, what moves | A module with a `level` class, given with `--room` |
| Machines | Rack units with boards, chips, controls and cables | Declared in Python, laid by `nodus/tools/house_build/build_chips.cpp` |
| Laws | The arithmetic a chip runs | AbstractTensor source compiled by Turing, one product a law |
| Render folder | Meshes, materials, shaders, the chips' programs and ROMs | Written beside the canvas by the exporter |
| Host | The Nodus program that runs it. It must be new enough for the canvas and the page's orders | A `runtime` folder beside the canvas, named in the Play entry |
| Play entry | How the level is started | `studio-game/instances/<Title>.json`, started by `Play.ps1` |

What the game cannot do without belongs to the template and stands in the sealed service cabinet. What only this level needs
stands in this level, as a machine somebody can walk up to.

## Rules

1. **It starts like the others.** `Play.ps1 -Instance <Title>` and nothing else. No demo program beside it, no script that
   feeds it.
2. **Every machine runs.** Each board becomes a table, each chip a row. A chip may be a compiled law, a Python chip or a
   Nodus catalogue row. All three are chips.
3. **Compile first.** A new chip is written as a law and given to Turing. Python is used where that fails or where the
   chip is mostly reading and packing. Native code is for what has to touch the graphics card or the walker, and it should
   be general: the next level will want it too.
4. **Machines meet through cables.** A table never steps another and never waits for one. It takes the newest message, or
   every message where each counts, and shows its last good state until the next.
5. **Do not add delay.** The buffers between machines are the delay.
6. **A slow machine goes on its own clock** (`own_thread`), so that it does not hold the others' tick.
7. **Machines pass inspection.** `studio_property.machine_health` must return no findings: a power board, a BIOS chip, a timing
   card, a contact behind every control, a servo on it, a source for every chip.
8. **Boards are made, not only drawn.** `holodeck_machines.fabricate` sends each board through the house fabricator. Its key
   must equal the `fab_revision` of the board in the level.
9. **A part has a material from the database**, with its physics in `material_physics.py`. The exporter refuses one without.
10. **Whoever goes in can get out.** Try it with everything switched on.
11. **Show the running level.** Say "committed", "laid", "running" or "played", whichever is true.

## Who is in charge of contact and picture

A level's walker decides what you stand on, and its renderer decides what you see. A machine may take both over inside its
own walls. It sends a claim: a box, and whether contact and picture are its own there. While it holds the claim the walker
takes its footing from the machine, and the renderer shows the machine's pictures and its moving mesh. When it lets go the
level has them back. The holodeck claims on an event, when the interior is turned on behind a shut wall, not when its power
comes on.

## What was wrong with the first holodeck

- The canvas was 2.9 KB. It had five tables, and none of them had a row. Nothing could run.
- The pictures that came with it were drawn by a separate demo program, not by the level.
- The floor was 36 separate boxes. A trained floor solver existed and was not connected.
- The hydraulic law and the board designs existed as source. Nothing laid them.
- It did not start through Play and it shared no graph.

It looked finished because each piece had been shown working by itself somewhere else. Nobody had looked for the pieces in
the running level.

## What it is now

Eight rack units, each a board the fabricator made, each a table that runs:

| Unit | Does | Chips |
|---|---|---|
| Supervisor | Shuts the wall, then brings the interior on in order, and back | Law |
| Hydraulic Wall Lift | Oil, pressure and heat; swings the wall away like a car's trunk | Law, Python chip |
| Treadmill | Turns your walking into belt speed, and moves the place instead of you | Law |
| Place Server | Serves another place's geometry. It owns no level | Python chips, with the place as ROM |
| Geometry Filter | Finds the ground and what is solid near you, on its own clock | Law |
| Bezier Floor | 361 cubic patches follow the ground, and find where your foot rests on them | Two laws |
| Room Projector | Draws ten screens as one picture, off-axis from your eye, on its own clock | Nodus row |
| Panel Driver | Lamps, glass and screens of the six panels | Law |

- **The floor is real.** You stand on the bent surface through a contact solver. It is not an image and not a grid of boxes.
- **Walls you meet are kerbs.** A solid thing in the place lifts the floor 0.45 m at your feet. The rest of it is projected.
- **Walls you see through are panels.** Every wall is `engine_toy/display_panel.py` at 4 m by 3 m, and the ceiling is the
  same at 4 m by 4 m. The outside faces show the view of a wide lens in the middle of each wall. That view is meant to be
  imperfect.

### The display panel

The reference copy stands open beside the steps. A core of electroreactive glass is lit from its edges by bars of lamps, and
a screen lies over each face. Screens, lamps and glass each have their own mains, supply and drive.

| Dead | You see |
|---|---|
| Nothing | The picture |
| Screens | The bare white core |
| Lamps | A ghost of the picture in milky glass, by the light of the level |
| Glass | The picture, too bright at the rim |
| All | Milky glass |

The Panel Driver's three buttons do each of these by hand. `SCALES` in the module gives the lengths that may change and their
steps, `FIXED` what stays the same at any size, and `CASTS` the surfaces that may be cast in another shape, with the tightest
bend each will take. The walls are sealed copies: their boards are there, and the copper on them is only on the reference copy.

## Faults found by playing it

None of these showed in a test of one piece.

| Fault | Cause | Now |
|---|---|---|
| Black screens | The level's export left out the `panel_screen` record | `blank_map_render.room_records` writes it |
| Filter and projector never ran | A table on its own clock waited for inputs that had not come | Its inputs may be skipped |
| Pushed out through the closing wall | The buttons were too near it | Moved |
| INTERIOR did nothing | It was pressed before the wall was quite shut | The press is remembered |
| **No way out** | The treadmill holds you 2.2 m from the buttons, and an arm is 1.65 m | A pendant with both buttons hangs beside you |
| The rack's front did not answer | Its solid block stood 5 cm before its own buttons | The block ends at the panels |

## Making a level

```
python engine_toy/blank_map.py OUT --name NAME --head-port PORT --room MODULE X Y Z --products COMPILED_LAWS
```

`holodeck_room.level` is the example to copy. It gives the exporter its placements, moving bodies, meshes, solids, screens and
the records of its machines. Then write the Play entry and the link as the connection page says.

## Before you say it works

1. Start it with Play.
2. Find each of its machines on the graph page and see its runs count up. After a few minutes Nodus fuses the tables into one
   row, and the first ones then stand still. That is right: look for the row that took them.
3. Use every control from inside the game, as a player.
4. Go in, switch everything on, and come out again.
5. Run the inspection and the fabricator.
6. Take pictures from the running level, and say that is what they are.

## Not done yet

- The bare template has a sun and no sky, so faces turned from the sun are black. Dead panels there should look milky.
- The cable from the service cabinet to the holodeck's rack is not drawn.
- The outside faces are meant to show the visitor inside. Nobody has yet stood outside and watched somebody in there.
