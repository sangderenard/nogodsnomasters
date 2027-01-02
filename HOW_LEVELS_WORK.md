# How levels work, and how the holodeck was made into one

A level is a saved Nodus canvas that runs by itself when somebody presses Play. Everything in it that is said to work has a
table with rows that run. If a thing cannot be found running on the graph page, it is a picture of a thing, and it is not done.

The holodeck was first handed over as finished and was not. This page says what a level needs, what was wrong, what was
done about it, and how to check your own. Joining Meowdoku has its own page: [CONNECT_TO_MEOWDOKU.md](CONNECT_TO_MEOWDOKU.md).

## What a level is made of

| Part | What it is | Where it comes from |
|---|---|---|
| Template | **Blank Union Template**: ground, sun, walker, renderer, sound, and the sealed service cabinet with its Player, Map Server, Automator, UPS and stores | `engine_toy/blank_map.py --union-template`, the same for every level |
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
6. **A machine that takes a millisecond or more goes on its own clock** (`own_thread`, or its name in `BESIDE`), so that it does
   not hold the others' tick. It runs beside the main tick, once a tick at most, and is heard a tick later. Its `mode` on the
   graph page is then 3. Fusing keeps that: only tables with the same clock are made into one row.
7. **Machines pass inspection.** `studio_property.machine_health` must return no findings: a power board, a BIOS chip, a timing
   card, a contact behind every control, a servo on it, a source for every chip.
8. **The program is the board's.** What a table runs must be the chips on the board that stands in the level, no fewer and no
   others. `holodeck_machines.unrun` compares the two, and the export stops when a chip has nothing running it. Many copies of
   one machine may share a table and a law that takes them all at once, but each keeps its own inputs and its own state.
9. **Power is real.** A machine hangs on the level's mains through a breaker, draws the amps its parts draw, and answers to the
   volts that arrive. Nothing gets a number that says "on". Its plug must be in a socket, and the running level must feed it by
   that same way: a rack's machines hang on the rack's strip (`map_rack_strip`), and the strip on a floor outlet.
10. **Boards are made, not only drawn.** `holodeck_machines.fabricate` sends each board through the house fabricator. Its key
   must equal the `fab_revision` of the board in the level.
11. **A part has a material from the database**, with its physics in `material_physics.py`. The exporter refuses one without.
12. **A trap is a decision.** If a level can hold a player, its author says so and says what the way out is. Then play that way
    out from beginning to end. A player stuck for any other reason is a fault.
13. **Show the running level.** Say "committed", "laid", "running" or "played", whichever is true.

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

Eleven rack units, each a board the fabricator made, each a table that runs:

| Unit | Does | Chips |
|---|---|---|
| Supervisor | Shuts the wall, then brings the interior on in order, and back | Law |
| Hydraulic Wall Lift | Oil, pressure and heat; swings the wall away like a car's trunk | Law, Python chip |
| Treadmill | Turns your walking into belt speed, and moves the place instead of you | Law |
| Holodeck OS | Holds the menu, and says which place is served | Python chip with the menu as ROM |
| Map Machine | Makes the map around you as you go and keeps what it made. It serves the place the OS chose, and the second body walking in it. It owns no level | Python chips with the finished places as ROM, and two laws |
| Game Card | What lives in The Deep: up to six creatures, the shots at them, your health and the score | Python chips, two laws with a trained network in each |
| Geometry Filter | Finds the ground and what is solid near you, on its own clock | Law |
| Bezier Floor | 361 cubic patches follow the ground, and find where your foot rests on them. It says what amps that takes | Two laws |
| Room Projector | Draws ten screens as one picture, off-axis from your eye, on its own clock | Nodus row |
| Panel Driver | Says how bright each panel's screens, lamps and glass should be | Law |
| Room Mains | Eight breakers on two legs. The sum of what the panels and the floor draw makes the volts sag | Law |

The panels are a table of their own. All seven, the reference copy too, run in it together, on the chips of their own boards. So do
the remote (below) and the avatar's pack.

A rack's power strip has ten outlets. The eleventh machine brought a second strip, with its own cord and its own receptacle in the
mains box: `STRIPS` says what is plugged into which, for the drawing and for the level alike.

- **The floor is real.** You stand on the bent surface through a contact solver. It is not an image and not a grid of boxes.
- **Walls you meet are real.** A solid thing comes into the room as a kerb 0.45 m high. The floor keeps lifting it at its own
  slew for as long as it is there, to the end of the stroke: 1.35 m, some 0.9 m above your feet, as steep as the surface
  can bend. The rest of it is projected.
- **Walls you see through are panels.** Every wall is `engine_toy/display_panel.py` at 4 m by 3 m, and the ceiling is the
  same at 4 m by 4 m. The outside faces show the view of a wide lens in the middle of each wall. That view is meant to be
  imperfect.

### The OS and its menu

When the interior comes on, the room shows the menu, and a menu is a place. Its entries are gates standing round you. The belt holds
you in the middle, so choosing is walking: go through a gate and it opens. Nothing is pointed at and nothing is pressed.

- **The menu is a file tree**, `engine_toy/holodeck.menu`: a path, what is there, and the name over its gate. A `menu` is a page of its
  own, with a gate back. Every other line is an endpoint. To add a game or a page, add a line.
- **Connect to an avatar** has a gate for each memory card bay of the Player machine, with the name on its card. The gate is there
  while that machine says somebody is in the bay, and goes when the machine goes quiet. Today there is one card, and one gate. More
  than one avatar at a time still needs a seat for each on the Player machine: the gates and the bay's number are ready for it.
- **Play a game** has the hall. `game N` is the Map Machine's own place number N. The hall is 0. The Deep is -1: below 0 a place is
  made up as somebody walks through it.
- A page faces the way you look as it opens. It ends just past its gates, and it takes no choice before you have been back in its middle.
- **MENU**, on the OS's own panel in the rack, brings the menu back from anywhere. So does turning the interior off and on.

The place served is the whole room: the hall, or the avatar's own map all round you. There is no picture of the one hung in the other.
`holodeck_os.py` is the chip; `holodeck_menu.py` makes its ROM, and the pages the Map Machine draws, from the file.

A page can be a picture too. The OS has a port, `sheet`, that sends a picture of any size to the Room Projector, which lays it over the
menu's ground; the menu's words come that way, as writing and not as solids.

### The Map Machine

A place that is made up has no size and is never whole. The machine makes it in cells of eight tiles, the nearest first, one a turn, from
the cell's own number: come back and it is the same place. It keeps an 8 by 8 cache of them round you, three cells every way at the least,
so there is ground before you get there. The Geometry Filter does not know about any of this: it asks for the ground near you, as it does
in the hall, and waits when a cell under it is not made yet.

The machine also tells which cells it holds and the ground in them (`lots`), and draws what it is sent to be drawn in them (`creature`). So a
game is a machine of its own beside it, and needs to know nothing about how a map is made.

What a cell holds is a law of its own, compiled like the rest. For The Deep it is `engine_toy/dungeon.py`: rooms and passages, doorways,
daises, pillars and lamps, in a stone that changes from region to region. Another generator with the same two answers, what is drawn and
how high the ground is, makes another world on the same machine.

### The Deep and its Game Card

The default game is a dungeon. Its creatures live only on the part of the map that is kept: one whose cell is let go is gone, and another
comes up somewhere else you could be reached from. `engine_toy/dungeon_foes.py` has both laws.

- **How they find you.** Your scent runs through the open tiles, each .96 of its best neighbour's. It leads round corners by the shortest
  way, and it fades behind you.
- **How they move.** A network of 96 cells takes the scent, three feelers and the creature's own state, and says how it turns and how fast it
  goes. It was taught by example and its numbers are in the card's ROM.
- **How they look.** A second network paints each creature dot by dot, 16 by 15, from its kind and the moment. It was taught four kinds in two
  poses, and what it paints between those is its own, so they are never quite still.
- **The laser pistol** hangs inside, beside the remote, and is an item: take it by the grip with E, choose it with the number keys, fire with the left
  mouse button. A shot stops at the first wall or creature. Three fell one. Take it before the interior comes on: the belt holds you away from the
  wall after that. With the remote in somebody's pocket it never runs out.
- **Being bitten** takes 14 of your 100 a second. At 0 the score starts again, after five seconds of peace. The card's face shows both, and
  has a knob for how many there are.

**Without the remote it is no game.** Whoever starts The Deep with the remote in nobody's pocket is shut in with it, and then it is evil
(`dungeon_foes.trapped`):

- Two creatures come at once and another every nine seconds until all six are there, a third faster, and they are red. A bite takes 1.6 times as much, and nothing gives it back.
- The pistol shoots what is in the two cells in its grip, 12 shots each, and then no more. A spare cell lies about now and then, 4 to 10 m
  off and in sight if there is a place for it, three at most. Walk over one and it goes in, if there is room for it.
- A ring round your feet shows what you have: yellow for each shot, red for what is left of you.
- The room's own lamps go down with you, and under 40 of 100 they beat. At 0 it goes dark. You come to before the menu, still shut in.

The Game Card hears from the inventory who carries what, and tells the Panel Driver how far down the lamps are and the OS when you are out.

### The remote

The button for the interior is a remote that hangs on the wall inside by hook and loop, over two contacts.

- **On the wall**, press it and the press goes down the wire. That wire is dead while the interior is on, and out of your reach.
- **Take it** by the grip with E. It is an item like any other. With it in your hand, the left mouse button turns the interior on or off from
  anywhere inside: its light goes round a closed room by the walls.
- **Put it back** with E on the bare end of the pad, under where it hangs. It goes back from whoever has it.

So whoever starts the interior and leaves the remote on its wall is trapped, and the sign under the pad asks them to do just that.

### What the floor draws

The floor is taken to be a very large number of small actuators under a skin. Each one carries its share of the skin and of
whoever stands on it, and moves as fast as the ground there rises or runs past. From the force and that speed
`holodeck_floor` gets the power, and divides it by an efficiency that is best (72 %) when they are well loaded and slow, and falls
off when they carry almost nothing and as they near their top speed of 3 m/s (slew). Holding still costs a little, sinking gives almost nothing back.
The supply passes 60 A at the most. By the law: about 0.6 A standing, 4 A at a slow walk over rolling ground, 8 A at a normal
one, 14 A at a run, 22 A on steep ground. The current goes through the main breaker with everything else. When the volts
sag the floor lifts more slowly, and without them it does not lift. The belt under your feet is on the same bill (`FLOOR AMPS`):
friction times your weight times its speed. A run beside walls that are climbing takes the whole 60 A.
The floor therefore has a 70 A breaker of its own on heavier copper, and the main is 125 A a leg. It first hung on a panel's 20 A:
on a busy computer that opened after eleven seconds of running at a wall, the floor and the belt went dead, and whoever was inside
walked out. Size a breaker by the most its machine can ask for, not by what it usually takes.

### Why nobody walks out of it

- The contact a machine solves is a pass or two old when the walker uses it. The walker sends how far it has gone over the machine's
  ground, the contact brings the number back, and the difference is taken off the distance to the wall. A runner stops at the wall
  whatever the level's rate.
- Ground that comes up higher than a step under somebody does not let them through: they stay where they are until it is in reach.
- However long a step is, nobody inside a space whose contact a machine holds leaves it through a wall.
- The belt follows the ground they stand on, not a wall that has come up under them.
- The wall's button and the remote's contacts are dead from the first moment of the sequence. Only the rack ends it, or the remote in a hand.

`walk_confine_test` (Nodus) checks the first three.

### You see yourself

The place the holodeck shows has the holodeck in it: a plain copy of the box and its rack stands at the end of the hall. The
second body walks there as it walks in the level, because the Map Machine draws it from the pose the Player machine gives
it (`engine_toy/holodeck_double.py`). It turns when you turn. When the wall is shut the glass gets no light from the level, so
the room is only dim grey glass until the interior comes on.

### The trap, and player two

Inside, the treadmill keeps you in the middle of the room, out of reach of the wall's buttons. That is on purpose. When the
interior comes on, the supervisor swaps the receivers, and your walking, turning and using are also sent to a second body
that stands outside among the machines. You get out by noticing that you are in both places, and by working the machines, or
their buttons, with that body.

- The body has a seat in the map's register, like any other player. It walks on the level's ground and its hands press the
  level's real buttons. Nothing about it is special to the holodeck.
- What it looks like is on a **memory card** in the slot of the cabinet's Player machine (`engine_toy/avatar_card.py`): body,
  eye height, build. Another card is another body.
- **You cannot get yourself out.** At full power the belt goes to 8 m/s and a run is 4.2, so you stay within a hand of the middle.
  It takes its volts from the floor bay's breaker: below about 80 V a run gains on it, and at 60 V it stands still. What is on the
  wall is dead from the moment the interior starts to come on; only the rack ends it, or the remote if you took it. In the air the belt still counts, so a
  jump does not get you over a wall.
- **You can stand in what it sees.** Connect to it in the menu, and its map is the place round you: the room stands where the body's
  eyes are. No camera is involved. The Player machine sends where they are, and the Map Machine holds the level itself as another
  place, its largest parts as plain solids in their materials' colours, and its ground underfoot. The body turns with you and takes
  the steps. (A Player Camera head was tried first: as the renderer's second feed it held the game's own picture to one every three
  seconds. Then a drawn picture of it hung on one wall, which is a screen in a room and not a place.)
- The place begins again at its beginning when the interior has gone off.
- The card and the seat's place go through a compiled law on the Player machine's memory board, and out comes the body's pose.

### The second trap: the cord in its head

The body outside has a cord in the back of its head. Once you walk it you are held again, this time by what it hangs on.

| Part | What it is | Runs |
|---|---|---|
| Avatar Charger | A rack unit on the room's first leg, behind the main breaker. `CHARGE A` sets how fast it fills the pack | `avatar_charger` |
| Umbilical | A post with a breakout box, a wiring harness and a military power plug; the charger's conduits come to it over the floor | |
| Cord | 7.5 m of trunk cable, 28 mm thick, from that plug to the skull | `avatar_cord`, `avatar_jacket` |
| Socket | A machined ring at the base of the skull with eight contacts and a locking collar, facing backward | |
| Frame | A carrying frame with a small box: the board that watches the battery and the cord. It is what the avatar's memory card says it `wears` | `avatar_battery` |
| Battery | The UPS's own expansion pack (`battery_pack`, pack-51-lfp: 48 LFP cells, 51.2 V, 18 Ah, 921 Wh). An item in the inventory | `avatar_gear` |
| Stand | Where the battery stands when nobody carries it, beside the umbilical | |

- **It holds.** The pack tells the Player machine's seat chip how taut the cord is and which way. From 6.9 m of the plug the
  body's steps that way grow shorter, and at 7.2 m there are none left. Whoever gets there at a walk or a run is jerked back by it, the
  harder the faster they came, and the cord has to go slack before it does that again. It can still walk round the post.
- **You see it.** It leaves the back of the head, so turn round: it lies behind you over the floor to its post, and comes off the floor as
  it goes taut. The pack's board sends the cord's points, by its aerial, to the Map Machine, whose law `holodeck_lead` makes the skin
  round them as the place's last slice (`holodeck_double.py`). In the hall, where you see the body from outside, the same slice
  has the battery on its back and the post.
- **It does not go through things.** The post, the rack and the whole room are solid to the cord. While the body is inside the
  room the cord comes in by the door, over the step.
- **It feeds.** The charger carries the body first and fills the battery with what `CHARGE A` allows: 5 A as it is set, 18 A at
  most. That is on the same breakers as the walls and the floor. Out goes the main, and the battery carries it.
- **The body pays for moving**, about what a robot of its size does: 100 W standing and 500 W at a brisk walk (1.4 m/s). Those two are
  what Tesla gave for Optimus's 2022 prototype. The curve between them is ours, since no maker has published one. A full battery is
  about 9 hours of standing or 1 h 40 min of brisk walking; the 15 % it starts with is about 14 minutes of that. Below 6 % the steps
  get shorter, and at 1 % it stands where it is until somebody plugs it in.
- **It cannot let go by itself.** The collar is behind the head, so neither its eyes nor its hands reach it. Walk the body to the
  rack, press WALL, and the interior goes off and the wall opens: now you are in your own body. Go behind the other one and press
  the collar. The plug falls out, and the next time you are inside you walk it as far as the pack lasts.
- Press the collar again to plug it back in. The end has to reach: within 7.2 m of the post.

**The battery is an item.** It starts in the avatar's inventory and hangs on its back.

- Its DC breaker is its power switch: the same breaker the UPS's packs have, pressed by hand. Off, it feeds nothing and takes no charge.
  More than 50 A throws it out by itself.
- The yellow latch faces whoever stands behind the avatar. It lets the battery go, and it stands on its stand again. Either body can pick it up from there. On the avatar's back it runs
  the avatar; in your own bag it is out of sight.
- Without it, or with its breaker off, the avatar runs on the cord alone, and pulling the cord leaves it standing.
- Its four green lamps are its charge, a quarter each.

What makes that work is general. `inventory_worn <item> <seat>` starts an item in somebody's inventory and leaves its pose to that
seat's machine. `map_item_release` makes a press let an item go. A chip's `window` takes some numbers out of a longer tensor, here who
has the battery out of the inventory's state. The law `avatar_gear` on the avatar's memory board places the battery, its breaker's
handle and its lamps from that.

**What the body looks like** is the creature workshop's person (`avatar_body.py` reads `creature/stock/animals/person.glb`), as tall as
the eyes of the seat. It is one more body for a memory card. As `person` it is stiff. As `walker` its
knees and elbows are apart and it walks: the law `avatar_gait` on the Player machine's memory board mixes the workshop's own walk
(`creature/motions.py`, kept as `creature/stock/person-walk.npz`) and moves it on by as much as the body has gone over the ground, so
a foot that stands stays where it stands. Its chest carries the eyes, the pack and the socket, so those sway with it.
The body in the hall has the same poses.

**Whose cable it is.** The bench's cable simulator (`cable_bake`) finds the shape a lead rests in, and takes 40 seconds for this one. A
cord on a walking head needs its next shape sixty times a second. So `avatar_cord` takes the bench's own energy, floor friction and
link projection and moves the cable by them, 64 steps a turn, compiled by Turing: 1.3 ms with its skin and the pack. It starts
from the shape the bench found, and left alone it stays within 1 cm of it. The bench's simulator itself is not changed.

A button on something that moves needs two things. Its `face_control` names the pose it rides on, and whoever sends that pose is
cabled to the desk as well as to the walker (`"moved parts"`, `poses`). Without the second it is pressed where it was built. A cable to any
other port of the desk is refused when the level is laid.

A control faces the way its machine's panel does. One that is elsewhere on the machine says `own_face=True` and faces the way its own box
does; the latch is on the battery's cover and its breaker is on top. Leave it out and the button looks right and cannot be pressed.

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

The Panel Driver's three buttons do each of these by hand on every panel. A breaker on Room Mains does all of it to one panel.

Each panel's three supplies take their volts from its own breaker and store some, so a panel sags, hazes and fades instead of
switching off. Lamps and screens draw more in the first instant than they do afterwards. A breaker trips slowly on a small
overload and at once on a large one, and then stays open until it is pressed. The pictures reach the panels by their DVI
sockets: a face whose cable or board is dead shows none.

`SCALES` in the module gives the lengths that may change and their
steps, `FIXED` what stays the same at any size, and `CASTS` the surfaces that may be cast in another shape, with the tightest
bend each will take. The walls are sealed copies: their boards are there, and the copper on them is only on the reference copy.

## Controls and V

There is one engine for working machines by hand, and it is the one made on the **diagnostic bench**: the control desk, a
`board_controls` row on each board, the rack's face camera, its album, the photo shelf and the work view (V). A level does not
write its own. It declares its rack to that one, with these records:

| Record | Says |
|---|---|
| `map_face_photo "<unit>" "front" "<screen>"` | The rack that is photographed, by one of its units. The screen on its face, if it has a live one, or `""` |
| `map_rack_photo "<rack>" ["<unit>" ...]` | One photograph of the whole face. The units are named when they are not called `.../chassis` |
| `map_bench_scalar "<board>" "<knob>" "<field>" <step> add` | A knob turns a number of that board. `scale`, `switch` and `sign` are the other kinds |
| `map_chip_control "<button>" "<board>" "<field>" 3 1 0 0` | A button is pressed for one turn of its board |
| `map_photo_state "<board>" "<layer>" "<field>" <kind> <step> <keys> <key>` | A piece of the photograph that follows a field: a pointer, a digit or a lamp |
| `map_photo_key`, `map_photo_base` | How that piece looks for each value: which parts' poses are shown, hidden or turned |

`rack_photo_regions.py` writes the last two for knobs, LCDs, LED digits and lamps. `holodeck_room.rack_photograph` is the example.
A knob turns without end. The law it feeds keeps to what its machine can do.

### The renderer's mixer

One graphics worker schedules the live picture, player camera, Studio photographs and rack photographs.
A level sets the priority, time slice and required stillness for each job. Blank Union uses
`blank_map_render.RENDER_JOBS`. The job names and scheduler are defined in `render_mixer.h`.

| Record | Says |
|---|---|
| `map_render_job "<job>" <priority> <part_ms> <still_s>` | The job with the least priority goes first. It gets `part_ms` at a time, and only once the player's view has stood still for `still_s` |

A job with a lower priority number than the live picture runs before it. Rack photographs normally come last.

### Taking and checking the V photographs

The rack face camera sends orders to the Phong raster on the graph's own turns. The render mixer normally waits for five
seconds of stillness before doing rack work. Leave the view still until the photographs finish. A level may set a different
delay with `map_render_job`. The album writes a base PNG and a folder of keyed crops for each moving face under `photos`.
On a restart the face camera skips the prints already present for that revision. A base file alone does not mean the
pointers have finished. Close and reopen V to pick up crops that arrived while the view was open.

The Holodeck rack has 566 photographs in its current layout. Keep the player out of the camera's view.
Inspect the base and keyed photographs before handing a level over.

The House uses its declared rack elevations and the same shelf, board fields and photographed pointers as the wired
Holodeck. The A/V head sends signed photo commands separately from normal keyboard and wheel input. The product set
lights a fitted rack when it fits in the Studio. The camera borrows the stands during exposure and preserves the original
working coordinates in the PNG. Faces without a suitable set are photographed in place. Independent pointers can share
an exposure when their crop boxes do not overlap and they do not move the same poses. Meter the full rack for each
group. Metering only the combined knob area changes automatic white and leaves a rectangle around each control.
The face camera cuts sensor pixels after metering. The album stores one crop per position and the view chooses the
crop from the board's returned key.

Set `NODUS_WORK_PHOTO_MIB` in the builder's environment before laying a level to budget the V album. The default is 256 MiB.
The builder estimates the unscaled PNG cost of the bases and every individual crop, then reduces both dimensions together
if needed. It rechecks the rounded crop boxes and reports the final estimate and shutter count in the lay log. It refuses
a budget that cannot hold the records. The budget covers one revision of the V PNGs. Product shots, earlier folders,
render memory and traversal recordings are separate.

For a check, open V in reach of the face, point at a knob and drag it up and then down. Six pixels give one detent.
The wheel zooms the photograph. With `NODUS_HOUSE_PHOTO_TRACE=1` on the host and native device, compare
`[V control]` with `[V board]` and `[V return]`. Confirm that the field, pointer key and displayed pixels return.
Check the embedded `control-map`, the matching `pose-revision` folder and the actual pictures before handover.
Closing the photo consumes V until key-up, so the camera finder must stay in its previous state.

With a saved device's work-view settings, run `sheet_motion_controls_test --album <scene> <saved-view> <photos>`.
The three arguments are the exported property text, the serialized HWKV row settings from that device and its
photo directory. This check drags both ways and replays the recorded positions through the shelf and view. It
compares adjacent images at the fitted display size. The live board and return-wire check remains separate.

## Using a monitor on a native device peer

Aim at the glass within reach and press **F**. The foreground window shows the same pixels the monitor receives.
The keyboard, mouse and wheel go to that terminal. **Escape** belongs to the application. **Ctrl+Q** leaves the
terminal and releases the pointer. Click to take the pointer again. Losing window focus or the terminal link
also releases it. **F11** toggles the full picture. **Tab** and **Enter** choose and activate a window control.

On the photo desk, use the arrow keys or wheel to change machines. Click a listed face to select it. The
command bar uses the installed desk buttons, including SHOOT. To operate the physical knobs and buttons on a
rack, leave the terminal and use **V**. The rack photographs still come from the face camera and its album.

The property compiler lowers each monitor's AbstractUI layout to `map_terminal` and `terminal_widget` records.
The lay matches a panel by its glass identity. A focused monitor without video shows “Waiting for video”.
The photo desk consumes its terminal input directly. Other displays expose the latest device sample on
`house.terminal_input/<glass>` for a program to consume. A monitor alone does not install that program.

## Faults found by playing it

None of these showed in a test of one piece.

| Fault | Cause | Now |
|---|---|---|
| Black screens | The level's export left out the `panel_screen` record | `blank_map_render.room_records` writes it |
| Filter and projector never ran | A table on its own clock waited for inputs that had not come | Its inputs may be skipped |
| Pushed out through the closing wall | The buttons were too near it | Moved |
| Out of reach of the buttons | The treadmill holds you 2.2 m from them, and an arm is 1.65 m | Meant: this is the trap. See player two |
| The rack's front did not answer | Its solid block stood 5 cm before its own buttons | The block ends at the panels |
| The picture froze after some frames | The photograph cable into the GPU Worker was set to "any". A table with an "any" input runs only when one of those holds something, so the Worker stopped when there were no more photographs to take | "skip": the order is read when it comes and holds nothing up |
| The wall stayed shut on the template | The template's catalogue and the room had been given the same pose numbers, so the wall's moves went to hidden objects | The catalogue is numbered first, and the exporter refuses a clash |
| Panels that nothing could break | One "panel driver" table gave numbers to all the screens. The boards inside the panels were drawn, and no row ran their chips | The panels run on their own chips, and `unrun` stops the export if a chip is idle |
| Filter and projector held the others back on the template | The step that gives a machine its own clock was skipped in levels without a video recorder | It is its own step, for every level (`give_own_clocks`) |
| The picture fell to half size and stayed there | AUTO took the first frame after each change of quality, which is slow, for the speed of that quality | The first run at a new quality is not counted (`tensor_state_library`) |
| Player two's commands never came | One output had two cables, and only the first carries anything. The builder says so: look for `DOUBLED` in `build.log` | The unused cable is not laid. An output with two readers needs `HouseBuild::split` |
| Every readout on the rack said 000 | The digits were drawn as a fixed text and nothing ever lit them | Each stroke and lamp is a part with a pose of its own. Each board with a display has a driver chip; they run in one table (`FACES`), which shows and hides them (`field_poses`) |
| Displays of a dead machine still glowed | The same | A display is lit by its own unit's volts and is dark without them |
| INTERIOR pressed with the wall open was lost in silence | The law dropped it | It stays asked for, with its lamp lit, until the wall is shut. Asking for the wall to open takes it back |
| Button lamps in each other's colours | Two lists of the same buttons were in a different order | Both come from the units' order |
| A loose plug beside the rack | The strip's floor socket stood inside the hydraulic tank, and then alone on the bare floor, where a plug in it still looks unplugged | The socket is in the side of the mains box behind the rack, where the line comes in |
| Blank labels in every blank-map level | The house's exporter cuts prints into letters, and the blank map's never did | `blank_map_render` uses the same step |
| V had no working picture of the rack | The level did not declare its rack to the control engine, and a second, weaker way of taking pictures had been written beside it | That is deleted. The rack is declared as the diagnostic bench's is (see Controls and V) |
| A minute after the start the machines stopped, some starts and not others | Fusing. The level's tables become one row, and when that row is the slower one they are taken apart again. A table on this level holds two canvases, and the row remembered only the table: on the way back every row after it went two places too far, three tables could not run, and the next fusing took them in and stopped everything | The row remembers which of the table's canvases it was. A table whose flow rows do not pair is not fused (`nodus_headless_fuse.inl`; `fuse_test nested`) |
| V showed three of the rack's 47 moving pieces | Each board says one piece's state a turn, and the outlet to the window kept only the last board's | They queue, up to 64 |
| Lamps never changed, readouts stuck at 000 or 888, the wall was heard to move and not seen, and the template's unplaced fabricator stood in the middle of the room | The level said it had 209 moving parts and its picture 225: the lighting desk's 16 knobs were counted in one and not in the other. The renderer takes no table shorter than its own, so it dropped every pose the walker sent. Blank Union Template had the same fault | The builder makes the walker's table as long as the picture's (`build_walk.cpp`). Every level gets it at its next lay |
| `map_hidden_pose` did nothing | Three exporters wrote it and nothing read it | The builder hides those parts from the start, and they are not solid |
| Player two could aim at a button and not press it | What a second body uses goes by the map to the controls, and that cable was laid only in levels with a video recorder or learning avatars | It is laid wherever a second body is declared |
| The room was black before the interior was on | The renderer hid the machine's own picture of its dead glass until it held the space | A face that looks into the machine's space always shows its glass |
| Cords came through the wall | The rack's links hang behind it in lanes, 0.95 m deep, and it stood 0.74 m from the wall | It stands 0.98 m off, and the export stops when one comes through |
| The oil gauge flickered between 0 and 1 | The wall was let down a little each turn it was already up, and pumped up again | It is let down only when it stands higher than it is wanted |
| Unsoldered boards when chips changed place | A board's pins came from a set, in a new order at each run | They are ordered |
| Pressing the plug's collar did nothing | A button is pressed against its face, and the collar's faced into the skull | It faces backward. A button that is not on a front panel needs `box_axes` whose third row points at whoever presses it |
| The avatar's view had a cyan wall across it | What it sees is drawn as plain solids, and a cable's solid was the box round all of its bends | A cable is a thin solid for each straight piece |
| The menu's chip stopped at its first turn | Two boards named one field with two sizes, and the smaller went into the larger's place | `SHAPES` gives each field one size, and the export stops when a cable's two ends differ |
| The menu answered with numbers that belonged to other fields | A Python chip's answers come as what it gives first and then what it keeps, and one listed them the other way | `holodeck_machines.wrong_answers` reads each chip and stops the export |
| The gates of one page stood in the next | Slices are kept by number, and a page with fewer of them left the old ones | The head of a slice says which place it is of. Another place clears them all |
| Two of a board's packages named like the board | The store found the wrong one | A part of a board has the board's name before its own |

## Making a level

```
python engine_toy/blank_map.py OUT --union-template --map-product MAP_MACHINE_PRODUCT \
    --name NAME --head-port PORT --room MODULE X Y Z --products COMPILED_LAWS
```

`holodeck_room.level` is the example to copy. It gives the exporter its placements, moving bodies, meshes, solids, screens and
the records of its machines. Then write the Play entry and the link as the connection page says.

A level whose world is its own says `veils = True` in its `level` class. Blank Union's floor, cabinet and racks are then not seen and in
nobody's way, and all of them run. `engine_toy/PORTALS.md` says how somebody is given them back.

## Before you say it works

1. Start it with Play.
2. Read `build.log`. There must be no line with `DOUBLED`.
3. Find each of its machines on the graph page and see its runs count up. After a few minutes Nodus fuses the tables into one
   row, and the first ones then stand still. That is right: look for the row that took them.
4. Use every control from inside the game, as a player.
5. Play the level the way it is meant to be played, to the end. For the holodeck: go in, switch it on, be held, let
   yourself out with the second body, unplug it, go in again and walk it past the end of its cord.
6. Run the inspection and the fabricator.
7. Take pictures from the running level, and say that is what they are.

## Things a level can ask for

| What | How | Example |
|---|---|---|
| Lamps that move with a body | A glowing material (`shine`) on a body with a pose. A picture is lit by its strongest few | The lantern in the labyrinth |
| Nothing beyond the level, no sun | `bounds` and `sunless` in the `level` class | `hub_level.py` |
| Things for the inventory that the game's rules know: a pistol, a case, powder | `inventory_game_item` records, from a part's `game_item` | The gun bench in the nexus |
| A pistol that shoots | `map_projectile_trigger_board` and the trigger board's settings. Its `actor shot launch` goes to whatever works out what a bullet does | `hub_level.HUNT_UNIT` |
| Water, ladders and ropes | The law `walker_hold` (`hub_rows.py`). It claims the space somebody is in, as the holodeck does, and is the ground there | `labyrinth.hold` |

Three rules that cost a night each:

- A level's host program must be as new as the rows the level was laid with. An old host starts, and draws nothing.
- A Python chip is one file and runs alone from the level's package. It imports nothing of ours and has no `@dataclass`.
- Start a level with `--share-samples` and `--share-control`, or the graph page has nothing to show of it and no switch for it.

## A ray-traced photograph of a level

The house's ray camera takes a level too (`turing/examples/meowdoku/house_camera_exposure.py`):

1. Lay the level with `map_record_geometry "Service cabinet/Recorder"` in its scene. Its renderer then writes where every part stands, and
   every mesh that moves, to `geometry-log` beside the canvas. This is for a copy you photograph, not for a level people play: it writes all the time,
   and keeps 2 GB at most. The recorder is a table without a machine of its own yet.
2. `house_archive_exposure.recorded_moment(log, package, eye, direction, before=N)` is the level as it stood at packet N.
3. `capture_geometry(package, name, all_house=True, archived_frame=moment, screens=[...], seen_from=(eye, angle))` is that moment as a scene. `screens` are
   the pictures that are on: each cell shines with its own colour. `seen_from` leaves out what is smaller than a pixel: two
   thirds of a level's faces are chip legs and screws. A screen's picture comes from the level itself, brought back to light: the inside
   ones from the player's window (an equisolid fisheye: 20 mm, a gate 24 mm high), the outside ones from a `map_level_camera` still with
   the screens on less the same still with them off. 262,144 light roots are all there are, three for each shining face: spend the
   faces where the camera can tell.
4. `_studio_render` exposes it. Say `settings={"caustic_photons": False}` unless glass must throw patterns of light: the level is about ten times as
   fast without.

## Not done yet

- The bare template has a sun and no sky, so outside faces turned from the sun are black.
- The number keys and the inventory screen belong to the first player. The avatar picks its battery up with the use key, and the latch
  is how it gives it back.
- The avatar walks and has no run of its own: at a run its walk is drawn out by a quarter and goes faster. Turning on the spot, its feet slide.
- The outside faces are meant to show the visitor inside. Nobody has yet stood outside and watched somebody in there.
