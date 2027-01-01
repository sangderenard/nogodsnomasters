# Portals

Two kinds, the Living Data Map's own. A **tube** goes from one place to another in the same map, and you travel through it.
A **door** goes to another place altogether, and you are there as soon as you are through. A door may lead to another level,
which is another Nodus instance.

| | Built | Not built |
|---|---|---|
| Looks | `portal_bodies.py`: tube and door, three skins each, on skeletons that do not depend on the skin | |
| Travellers | `portal_travel.py`: the poses of both kinds of travel | |
| Files | `portal_scenes.write(folder)`: every look and its traveller as `.glb`, with clips | |
| Seen in a level | `portal_gallery.py`: the six looks, frozen in use | |
| A tube you ride, a door you cross, in a level | | all of it |
| A crossing between instances | the door's switch, its law, and the cables over a link; tried between two small instances | in a level, below |
| The hub: a round room with a door for each running service | `hub_level.py`: the room, its ring of doors, its machine | a pool to come in by |
| Play on more than one instance | a window goes to another service on this PC by itself | several at once; a service on another PC |

## A crossing between instances (design)

What the owner asked for, 2026-12-31: a secret door in the house leads to the holodeck. The avatar, once off its charger's cord,
is piloted through it and walks through the house. "Something with a connection, with an edge, got on a portal, let me package
all it's connections."

Nodus has each part of this. Nothing here may be a second transport.

1. **The two instances have a link.** Meowdoku may bring them together, and need not: two levels can link to each other directly. The link has its hub
   (`link_hub.cpp`), where one instance offers a cable and the other opens it with a ticket that works once.
2. **What travels is told by its table.** A body in a level is a seat in the map's register, and the table that drives it. The
   avatar's is its chip on the Player machine, with its pack. A door asks one question of a seat that reaches it: which table is it?
3. **Its connections are packed as a kit's are.** A kit carried whole (`nodus_headless_plant_canvas_kit`) takes a table with its
   state and gives every cable at it a root: a link of its own, offered over the hub. Handed over, the table runs in the other
   instance, and its cables run back. So the pilot in the holodeck goes on driving the avatar, and sees through its eyes.
   **Two sorts of cable leave it, and a door must tell them apart.** Those to its *pilot* run back, as a kit's do. Those to its *place*
   must not: they would go on moving the body in the level it has left. For the avatar the place's are three, all to the walker: its
   orders, their receipts, and what it observes. At the door these leave the first walker's seat and are joined to the same three of
   the seat it is given in the other level. So a level that takes travellers offers those three of each free seat over its link.
4. **It has a seat there.** The other level's map gives it one of its free seats at the door's far end, as it gives one to a guest.
   Its body's meshes must be in that level's scene, so a level with a door has the travellers' bodies in it from when it is laid.
5. **It comes home.** Walking back through is the same with `hand = 0`. If the link is lost, the kit comes home by itself, and the
   body stands before the door again.

**The simplest door leaves the table where it is.** The pilot's cables then need no kit at all. Only the three to the place change,
and they are plain records, so they can cross a link as any cable does (`nodus_headless_hub_cable`, `nodus_headless_cross_cable`):

| Cable | Record |
|---|---|
| orders to the walker | `WalkOrder`, 48 bytes: a ticket, an operation, four numbers |
| receipts back | `WalkReceipt`, 16 bytes |
| what the body observes | `ActorWalkObservation`, 88 bytes |

A door is one table in the first level, between the avatar's machine and both walkers. It sends each order to the level the body is in
and passes on that level's receipts and observations. A crossing is two orders of the kind `place` (`WalkOperation`, 7): the seat in the other
level is put at its spawn point, and the body left behind is put out of sight. Nothing is planted or built while somebody walks.
If the link closes, the door puts the body back before itself.

| Part | Where |
|---|---|
| The switch: a seat's three cables, to the walker of the level its body is in | Nodus row `seat_door` (`house/seat_door.h`). It asks the far walker for a place first, and lets go here on its yes; a refusal or a dead link leaves the body where it is |
| Who has walked through | `portal_door.py`, a law compiled by Turing: through the opening, from the front, off the cord |
| A walker puts a seat's body down | the order `place`, which it used to refuse a seat |
| Records over a link | `nodus_headless_cross_records`, and the host's `--cross-records ID:BYTES:out\|in:PLACE` |
| In a level's scene | `map_portal_door`, with "door" as a board for `map_chip_cable`; in the other level `map_visitor_seat "OCCUPANT"` |

Tried: `nodus/tests/seat_door_link_test.cpp`, two instances in one process with a web socket link. Every order is walked once and every receipt comes
back once. Not tried yet: in a level, with a body that is drawn.

Carrying the whole table as a kit is for a body whose pilot should go too.

What does not cross, and why the door must say so:

- **The charger's cord.** It is a thing in the first level, held at the back of the head. The door stays shut to a body on a cord.
- **Anything whose far end is in the first level's ground**, such as somebody standing on the holodeck's floor.
- **A body whose table is fused with others.** It is taken out of the fused row first, or the crossing is refused with the reason.

A crossing must not stop either level. Planting and building the kit takes seconds, so the door plants it when a body comes near
(or when the level starts, for the one body that may use it), and only the hand-over happens in the doorway.

To settle by trying it, smallest first:

1. Two small instances on this PC, a link, one table with three cables. Hand it over and back, and count that no token is lost.
   Nodus has this already: `nodus/tests/kit_test.cpp` does it, with a canvas carried whole on three roots, while tokens flow.
2. The same with the avatar's table between two copies of Blank Union Template.
3. The house and the holodeck.

## The hub (design)

What the owner asked for, 2026-12-31: a room on Blank Union Template with as many doors as there are services running, that can
"live swap the number of portal doors around a circle". It is secret and creepy: a round room of dark blue cobble, a low ceiling
that still lets you jump, sconce torches, wooden signs in runes that tell you nothing. Its service cabinet is hidden outside. It
runs on Meowdoku, whose place among the services is the hub's own.

- **The room** is a level's room like the holodeck's (`holodeck_room.level` is the pattern), with nothing in it a visitor could take for a machine.
- **The doors** are bodies with poses. The level is laid with as many as it may ever need, each in a pose of its own, and those not in
  use are out of sight and not solid. A chip gets the list of running services and gives each door its place on the circle, so that a
  door that comes or goes moves the others round, smoothly.
- **The list** is what an instance's own hook port gives (`canvas_hook::Op::PeerGraph`, `include/graph_peer.h`): the name of every instance
  whose graph is joined to it, and of those Meowdoku passes on. A service keeps its door while it is
  there. One that goes quiet closes its door before it takes it away, and nobody is left in a doorway that moves.
- **A door** is the crossing above. One to a service that takes no travellers is shut, and looks it.
- **It lets you out at the level's spawn point.** There is no door at the other end and no way back. In the hub you have every choice; where you
  land you have none. You may find portals there to other places, but none of them leads to the hub.
- **One way in, later:** a pool of silver, iridescent, that you jump into. You come down out of the hub's ceiling. Until the owner says
  where such a pool is, nothing leads there.

### How it is made

| Part | Where |
|---|---|
| The room, and what is solid in it | `hub_room.py`, `hub_level.py` |
| The NEXUS unit, in a rack outside the wall | `hub_level.NEXUS_UNIT`, a board and a table like every unit of the holodeck's rack |
| Which services run | the row `running_services` (nodus `house/running_services.cpp`), asked of the level's own graph: `map_running_services` |
| Who has which bay, and who has gone through a door | `hub_doorman.py` |
| Which service takes visitors, and the first port of its window's streams | `hub_doorman.DOORS`. One that is not there has a door too, and that door is shut |
| The window going there | below, *To switch* |

What a new service needs for a door that opens: a link with its graph shared, and its line in `DOORS`.

`hub_room.py` is the room: its stones, and a bay (door, torch, sign) for each of twelve places on the ring. `hub_rows.py` is the ring's law,
compiled by Turing: a door waits in the wall while the others make room, and sinks back into it before they close up.

## Three sorts of door

| | Leads to | Other end | Goes over |
|---|---|---|---|
| Hub door | a running service | its spawn point, no door | the hub's link to that service |
| Level portal, what somebody can make once they have the things for it | another place or another level | what its maker declares, a door or none | a link of the two instances' own, not the hub |
| The secret door in the house | the holodeck, both ways | a door | as a level portal |

## Play on more than one instance (design)

The game window is a small canvas of its own, the head, joined to its host by TCP streams (`tcp_byte_stream`): input, picture,
sound, menus. The window program knows nothing of the host. So:

- **To switch**, the head's streams dial another host's ports. Every service has the same streams, each at its own place after the
  service's first port (`--head-port`), so one number says where all of them go. A host says it on the stream "Native head service"
  (first port + 15; a chip program's cable to `window.service`). The head has it split to every stream it has, that one with them,
  and each leaves this host and dials the other (`tcp_byte_stream`, pin "service"). The host left behind has its keys let go.
- **To hold several**, there is a head for each host, each in a window or a part of one. Only the one in front takes the hands.
- **Play.ps1** chooses which levels to start and gives the head their ports. It must not have to stay, or be started again, for a switch.

When you go through a door yourself, your own seat's streams change host. When the avatar goes, only its table does, and your window
stays where it is.

## The station: a graph as a place

`portal_graph.py` builds a running graph as a station in space, from the graph page's own geometry. The owner's design, in the order it is built:

1. **Outside.** Every table is a room and every cable a tube of its own; cables that run together lie packed side by side. Clamps bind them. Where a
   bundle is long enough and nothing joins or leaves it, it opens into a wide room, a *sheath*, with a porthole in its end walls for every cable. The
   roots are inside one great sphere in the middle, the *habitat*, the largest room of all, which every tube meets straight.
2. **Light.** What goes over the cables, live, as light on the tubes; a camera out in space.
3. **Inside.** Only what is near is built, round a little drone, by a geometry filter from the same rooms and tubes; the whole never exists at once.
4. **The habitat's city.** "A good improbable tiered city where the lower levels are low and the upper levels are crusty": tiers stacked up inside the
   sphere, lowlifes at the bottom and the upper crust at the top. The root tables are places in it.

## The procedural map machine

The owner, 2026-12-31: "a procedural map machine, the geometry filter gets to be just normal, and that machine handles the process of generating the
map around with a cache"; "a good system for any procedurally generated map which the station is".

One machine generates the place about whoever is in it and holds it in a cache. What it hands on is what any map server hands on, so the geometry filter
behind it is the ordinary one and knows nothing of how the place came about.

- **In:** where somebody stands and which place is asked for.
- **A generator:** a law that makes one tile of a place from its number alone, the same tile every time. That is all a new kind of place has to bring.
- **The cache:** the tiles about that point, each made once and kept until it is far away; the next ones in the way it is going come first.
- **Out:** tiles and slices as `place_server.py` sends them now.

The holodeck's place server is the machine without a generator: its tiles, its block about a point, its sending again and its rounds of slices stay, and its
ROM becomes one generator among others, the one that copies. The station's is the second: the tubes and rooms near the drone, round and with an inside,
from the lines `portal_graph.packed` settled. The view from far away keeps its own light mesh.

**Built** for the holodeck: `map_machine.py`, with the dungeon (`dungeon.py`) as its first generator. The station's is still to do.

### The default game: a dungeon

The owner, 2026-12-31: "our little default game becomes a dungeon crawler with a laser pistol and some NN bad guy sprites to look like a kind of living retro
video game enemy to shoot at pathing through the dungeon with you, but only existing within your present filtered area and ceasing to exist outside of it."

- PLAY A GAME in the holodeck's menu. The dungeon is a generator of the map machine: a tile's number says what stands there.
- The enemies are flat sprites that face the player, drawn as an old video game drew them. Each is steered by a small network over what is near it: the
  walls of its tiles, the way to the player, the others. They are one batch in one chip, not a chip each.
- They live in the cache's block and nowhere else. A tile that is made brings its own; when a tile is let go, whoever is on it is gone, and is not remembered.
- The laser pistol is an item, held like any other; its trigger is the hand's own control, and the beam stops at the first wall or enemy.

## A level of its own on Blank Union

A level that says `veils = True` (its `level` class, in the module `--room` names) shows nothing of the template: Blank Union's floor, its
service cabinet and every rack of it stand on one pose, which starts hidden (`map_hidden_pose`). A part on a hidden pose is not drawn, is
not in anybody's way, holds nobody up and cannot be aimed at. Its machines run all the same. Whoever is to have them, by a key, a card or
a place, is given that pose back with a pose edit at Walk and Collide, and they stand there again. The cabinet's doors and the tools have
poses of their own and are hidden with it. The station is the first level that does this.
