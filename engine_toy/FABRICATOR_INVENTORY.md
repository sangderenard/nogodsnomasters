# Fabricator rack and UPS: inventory and plan (2026-12-12)

The goal: the fabricator rack builds the boards we need. A board design goes in; the rack's machines etch it,
program its chips, pick its parts out of the hoppers, place and solder them, cut its harness wires; what
comes out is the board's mesh (copper, silkscreen, parts, labels), which goes into the machine it belongs
to. The UPS's boards are the first job.

## What exists

| Piece | State |
|---|---|
| Etcher (`fabricator.etcher`) | Mesh only. Door, tank, liquid level, gantry, reservoirs, controls are fixed numbers at build time. Joints exist (door, beam, carriage) through `part_motion`. |
| Assembler (`fabricator.assembler`) | Mesh only. Reels, board on a plate, a gantry head with three tools. |
| Winder (`fabricator.winder`) | Mesh only. Spools, rollers, cutter, tray of cut wires. |
| Chip programmer (`chip_programmer`) | Mesh, and `route()` / `Programmer.job()` that plan a job's stages. Nothing compiles. |
| Hopper bins (`fab_support.hopper_bins`) | Mesh; each bin declares what it holds, a count, who draws from it. Nothing draws. |
| Server, switch, patch panel, console | Meshes; `network.py` describes addresses, frames, the switch's forwarding, the server's disk image and tick policy. Nothing runs. |
| REST chips (`rest_chip`) | Each networked machine's manifest (a PUT per control, a GET per lamp, GET /state), the REST chip and network board in its mesh, a `Router` prototype that resolves requests to pins. Nothing acts on a routed value. |
| Switched PDU, fume extractor, ducting, lithium UPS | Meshes; the PDU's outlets are REST endpoints; nothing is plugged into the PDU. |
| Motion (`part_motion`) | URDF joints and glTF clips for drawers, hoppers, doors, gantries, knobs, buttons, every plug's mating. Nothing plays them. |
| Boards (`pcb.py`) | Chips, pins, traces, ribbons, connectors, `plan()` (classes, periods, edges). No layout: no placement, no copper. |

## The UPS: what needs work

1. Logic layer: relays, contacts, LEDs, buttons, comparators evaluate as components from the netlist; a relay's
   coil really opens or closes its contact in the circuit; the firmware chip shrinks to firmware.
2. Board layout: the UPS's boards are hand-placed boxes. They should be *made by the fabricator*: placed and
   routed by a layout generator, etched, populated. (This is the fabricator's first job, below.)
3. Power harnesses (task #19): declared on the boards, not drawn. The winder should cut them.
4. Runtime readout ignores external packs: the MCU needs a fitted-packs setting (or reads the SB50 sense pin).
5. Pack lamps and the live readout: nothing carries the solver's state into the meshes' lamps and digits.
6. The power-path chips are a numpy prototype; they become AbstractTensor for the row compiler (compile side).
7. Small: lowercase in the print font; the 3000 VA's buck threshold quirk.

## The fabricator rack: what needs work, in the order that gets a board built

1. **The board job: one design, files every machine reads.** Use the standard fabrication outputs, not our own:
   - copper and silkscreen layers as **Gerber X2** (RS-274X), drills as **Excellon**,
   - a **pick-and-place (centroid) file** and a **BOM** for the assembler and the hoppers,
   - a harness/wire list for the winder (cable_factory's schema),
   - the chip contracts for the programmer.
   A layout generator makes them from a `pcb.Board` plus its schematic: place parts on a grid by group, route
   traces (Manhattan on two layers is enough), put reference designators and the title on the silkscreen.
2. **Each machine runs its step as a state machine over the job**, its state in columns its mesh shows:
   - etcher: EXPOSE (the UV head scans the board), DEVELOP, ETCH (the bath rises, the copper not under resist
     disappears), RINSE, DRAIN; out comes the bare board mesh: copper from the Gerber, silkscreen decals, drills.
   - programmer: each blank in a site gets its contract; out comes the chip with its marking.
   - assembler: for each centroid line, take one from the hopper that holds it (its count goes down), carry it
     on the gantry, place it at its x, y, rotation; SOLDER pass; out comes the populated board.
   - winder: cut and strip each wire of the harness list; out comes the harness.
   Each step's motion is the `part_motion` clips (scan, pick, tip, pull, open), so a photo at any moment shows
   where the job is.
3. **The server runs the jobs** (see below): holds the design files on its disk image, queues jobs, calls each
   machine's REST endpoints in order, watches their /state, moves the work piece from machine to machine.
4. **Requests act**: a routed PUT writes the machine's control column; a GET reads its lamp or state. That is
   the point where the REST manifests stop being descriptions.
5. **Power**: the PDU feeds the machines that should be switchable (etcher heater, assembler, extractor); the
   server switches the extractor on with any wet or solder step.
6. **Stock**: hoppers and drawers count down; an empty bin stops the job and lights the machine's FAULT.
7. **Playback**: the clips drive the meshes (through the existing `articulation.ArticulatedMesh`, which already
   moves vertex groups rigidly), so the preview and Studio can show a machine mid-step.
8. Polish: the console's screen readable from a distance (bigger text, a status page of the job queue); the
   keyboard riding its drawer; the PDU's cords drawn; the etcher heater on its outlet.

## How the server should work: simple, with the work where it belongs

A server can be anything from a spooler to a machine that runs whole canvases. Recommendation: **keep the server
simple and make the machines do their own work.**

- **Simple server** (recommended): a job spooler and a file store.
  - its disk image holds design files (Gerber, drill, centroid, BOM, harness list, contracts) and finished
    artifacts, compressed (zstd rows);
  - a job is a list of steps, each a REST call to a machine and a condition on its /state to wait for;
  - its tick policy bounds the requests it makes and the ms it spends a turn; it yields to the machines.
  - It computes nothing heavy. Layout generation runs where the design is made (a design tool, or the
    programmer's compile side); etching, picking, soldering run in the machines.
- **Powerful server**: also runs the layout generator, the compile, a scheduler across racks, a database of
  parts. Possible later as more rows on the same server (more tick budget, a second disk image), but it couples
  everything to one machine and makes the rack's behaviour hard to see.

The simple server keeps every step visible as a machine's state and a REST call, which is what makes the rack
worth watching, and nothing stops a later server from taking more on.

## Proposed order

1. Layout generator and the board job files for one UPS board (the display board: few parts, a ribbon header).
2. Etcher state machine producing the bare board mesh from that job.
3. Assembler state machine with hopper draw-down, producing the populated board.
4. Server spooler driving those two over the REST manifests; requests act on control columns.
5. Programmer and winder steps; the remaining UPS boards and harnesses; PDU wiring; playback.
6. The UPS's logic layer and live readout, on boards the rack has made.


## Progress (2026-12-12)

- **Step 1 done:** `board_layout.py` (footprints, packer, two-layer router, Gerber X2 / Excellon / centroid / BOM,
  the board as a mesh) and `ups_display.py` (the UPS display board designed from the UPS's panel, fully routed,
  fitted behind the panel).
- **Server OS started:** `server_os.py`, the server board's Python chip: the disk image's files, a spooler running
  job files of REST steps checked against the machines' contracts within the tick budget, and a walk-up shell drawn
  on the console. `fab <board>` builds a board's job from its files. Backends: sim, WSL, Docker (the command line
  is built; it runs on the host only when told live and the tool is there).
- **Stand-in:** `server_os.SimBus` answers for the machines (a pressed button's lamp goes out after a few reads)
  until the etcher's and assembler's steps run (steps 2 and 3).
- **Steps 2-4 done (prototype chips):** `fab_process.py`. The etcher takes a presensitised blank and runs
  expose, develop, etch (time from TEMP), rinse (strips the resist) and drain; the assembler takes the finished
  board, drills the holes in the drill file and rivets the vias, then picks each part in the placement file from
  `stock.py`'s bins and solders it. Stages out of order are faults the spooler sees in /state and fails the job on;
  an empty bin holds the job until `refill`. `FabBus` replaces SimBus; `place_on` puts the board, at its stage,
  into a machine's mesh. The UPS display board's job: 131 steps, about 87 simulated minutes.
- **Not yet:** the legend (silkscreen) is not printed by any machine, so fabricated boards have none; the server's
  files are read for the placement order and hole counts, but the board's mesh still comes from the layout it
  was written from (the bus's `layouts`); no machine meshes move with the process (playback, step 6).

## Behaviour on chips (fab_chips.py, fab_kpath.py)

The etcher and assembler each have a controller board (`fab_chips.etcher_machine()`, `assembler_machine()`, pcb
boards) with three chips in sockets, run each 0.1 s tick by `pcb.tick`: two nodus chips (kpath's planner and
step-tape runner, run through the table's direct runner hook on the fields as they are) and one python chip (the
firmware, scalar pins). Files never travel on a wire: PUT /job stores them in the controller's job store and the
planner is handed the job's number. The chip programmer can replace any chip with another of the same pinout.

- `cam` (nodus: kpath toolpath planner, fires on request): reads the job's files from the controller's job store by job number (drill file, placement file, the
  copper layer's pad flashes by their Gerber X2 TO.P pin attributes, the board edge, the feeder setup file) and
  writes a kpath step tape (an f64 tensor): nodus kpath's StepTape layout under its core metric schema v0.1 (per-axis deltas;
  dt, feed_rate, interp_mode, tool_mode, tool_id, tool_power, sync_id, token_id), coordinated trapezoidal moves.
- `motion` (nodus: kpath step-tape runner): runs the tape (an f64 field) on the axes a tick at a time, exactly (EASE_IN, LINEAR, EASE_OUT steps), stopping on an
  event step until it is acknowledged. The same chip on both machines.
- `firmware`: buttons' rising edges start operations (latching the axes and knob settings for the planner);
  events are acknowledged when sensors agree (a pick waits 0.5 s for the vacuum switch, then lights HOLD).

`fab_process` is only the machines' physics: the UV dose each part of the board takes under the window, soak times
under each liquid, a hole where the bit plunged, a part taken from the place under the nozzle, landing where it is
let go, pads tinned where the iron dwells. The etcher's UV raster overscans the board by half its window.

UPS display board through both machines: 3925 server turns (~65 min); 297 hits, 95 rivets, 27 parts each on its
own footprint, 1212 mm of solder; a short display drawer held the job at DS5 until refilled.
