# Phong draw: where every input comes from (audit, 2026-12-17)

Question: does the Phong renderer receive what it draws as tokens on its own
inputs, as a process in the house's Kahn network, or does it reach into the
shell's state?

Answer: it reaches into the shell's state. The Phong board was authored as a
machine with a data path, and the shell implements the board's ports but not
that path. The draw is the shell's `Renderer`, reading `Scene` and
`MapMachine` directly, on the GPU worker's thread, while the main thread
keeps changing that state. The lock around the draw (`graphics_.access`)
only keeps out the offline capture's wait loop.

Sources: `engine_toy/house_compute.py` (authored board, around line 144),
`turing/.../studio_map_machine.cpp` (`PhongChip`, around line 1042),
`turing/.../studio_property_view.cpp` (`Renderer`, lines 644-2120; the
worker's `run` and `run_video`, around line 3255).

## The board as authored, and as built

| Authored chip | Authored pins | Built in the shell |
|---|---|---|
| scene (`nodus.studio.phong.scene`) | in: view, importance, slime_scene; out: context | in: view, importance. No context out. No slime_scene. |
| shade (`nodus.studio.phong.raster`) | in: context, ev/coverage/softness/aa/renderer/redraw; out: linear, sample | No ports at all. |
| resolve (`nodus.studio.phong.exposure`) | in: linear, image_2, image_3; out: gpu_work, slime_video, vcr_video | in: images, frame (added in repair step 2), slime (step 5); out: gpu_work. No linear in. Videos are handled in C++ by the video matrix. |
| panel (`nodus.studio.phong.panel`) | in: sample; state: the six settings | No ports; settings are board columns turned by the shell. |

Authored traces: scene.context → shade.context; shade.linear →
resolve.linear; shade.sample → panel.sample. None of these exists as an
edge. So the authored pipeline (camera view in, a scene context, shading,
resolve, GPU order out) was never built; what runs is a frame request from
the shell ordered straight to the GPU worker, and the worker draws whatever
the shell's objects hold at that moment.

Correction to repair step 5: the authored board declares `slime_scene` on
the scene chip. Step 5 put the slime input on the exposure (resolve) chip.

## What reaches the board on an edge, and whether the draw uses it

| Input | Edge | Used by the draw? |
|---|---|---|
| Camera view (9 values + revision), fiber `phong_view` | camera → scene chip pin 0 | No. Written into board columns `view` and `camera_revision`; nothing reads them. The draw takes the camera from `scene.view_pose()` / the view rack's C++ object. |
| Emissive importance, fiber `phong_importance` | camera → scene chip pin 1 | Yes, indirectly: the draw calls `MapMachine::phong_emissive_order()`, which reads the board's copy under a mutex. Not a token the job consumes. |
| Frame request (repair step 2) | shell canvas port → render timing card → exposure chip | Yes: size, redraw, exposure. |
| Slime revision (repair step 5) | slime board → exposure chip | Yes, as the order. The slime's shape itself is read from shared memory. |
| Image orders | ports → exposure chip | Yes. |

## Everything else the draw reads, with no edge

Owner is the machine (or shell object) that holds the state today.

| What the draw reads | Read through | Owner today | Changes while playing? |
|---|---|---|---|
| Player camera eye, heading, field of view | `scene.view_pose()`, `scene.fov` | Walk / Collide's world, via the shell's `Scene` | Every frame |
| Video feed cameras, filter plan, geometry groups, sampled visibility | `map_machine->views()` (the view rack's C++ object) | Player Camera and Geometry Filter boards' C++ objects | Every frame |
| Walk poses (people, moving parts), geometry override | `scene.walking()` | Walk / Collide's world | Every frame |
| Seek turn, resolved poses | `map_machine->seek_turn()`, `resolved_poses(scene, …)` | Map machine | Every frame |
| Lights, light mix, light surfaces, mix display | `scene.lights`, `map_machine->light_mix(…)`, `light_surface()`, `light_mix_display()` | Light machines on the compute rack | Yes |
| Sun direction | `scene.sun_direction` | The shell's weather step (`Scene::step_weather`); not a machine | Yes |
| Live sheet, PCB and curtain meshes | `scene.sheet_meshes`, `scene.pcb_meshes`, `scene.curtain_meshes` | Sheet motion and curtain cards, copied into `Scene` by the shell | Yes |
| Panel settings, panel digits, profile write-back | `phong_panel()`, `phong_digits()`, `phong_profile()` | The Phong board's own columns, read and written by C++ calls | On a turn |
| Wall projector and lab TV video | `video_matrix()->output(…)` (GL textures) | Video matrix C++ object | Yes |
| HDR monitors | `map_machine->hdr_monitor(i)` (pixel buffers) | HDR case C++ object | Yes |
| Blueprint projection | `map_machine->blueprint()` | Blueprint Desk C++ object | Yes |
| Map console: occupants, display settings | `occupants()`, `display_settings()`, `scene.monitor` | Map machine; the shell's monitor object | Yes |
| Slime geometry | `slime_geometry()` (shared memory) | Slime board | Yes |
| Tone glyphs: frequency, powered, panel connected | `tone_frequency()`, `inventory_machine()->tone_powered()` … | Tone machines | Yes |
| HAL indicator LEDs | `hal_active()`, `hal_rgb()` | HAL machine | Yes |
| Knob pointer positions | `phong_position`, `light_position`, `hdr_position`, `slime_position`, `camera_position`, `joystick_position` | Each machine's board columns | On a turn |
| House power state | `scene.house_power` | The shell's power step; not a machine | Yes |
| Edit tool, placement tool, safety mode, face controls | `scene.equipped_edit_tool()`, `scene.placement_tool`, `scene.safety_mode()` | The shell's UI state | Yes |
| Geometry, instances, materials, placements, inventory parts, folder, shaders | `scene.vertices`, `scene.placements`, `scene.materials`, `scene.inventory_parts`, `scene.folder` | Loaded once from the export | No (placements edited in edit mode) |
| Fixed fixtures: projection, wall projection, fiber slide and geometry, transfer throws, Phong LED, HAL indicators, tone segments, HDR and lab TV materials, light profile screen and material, light panel poses | `scene.*` | Loaded once from the export | No |

The geometry, instance and pose buffers are library buffers
(`PhongInputs`), but the renderer fills them during the draw by reading the
scene, so they are outputs of the shell's reads, not inputs from an edge.

## Other findings

- The offline capture (`capture_still`) calls `map_machine->idle(0.)` from
  the render path between attempts: the renderer runs the house. That is the
  rule at the top of AGENTS.md, broken from the draw side (repair step 10).
- `MapMachine::submit_phong(…, wait=true)` steps the house with `frame(0.)`
  while holding the draw's lock (repair step 10).
- Two states the draw reads have no machine at all: the sun (the shell's
  weather step) and house power (the shell's power step).

## What wiring it as a machine means

Each row above that changes while playing becomes a token from its owning
machine on an edge into the Phong board, and the draw reads only its input
tokens; load-time data arrives once, when the board is set up. The
authored scene → shade → resolve path is the shape to build: the scene chip
gathers the view, poses, lights, meshes and screens into the context; the
shade chip draws; the resolve chip orders the GPU work and puts out the
videos. The sun and house power need machines (or must move onto existing
ones) before they can arrive on an edge.

## Found while starting the repair: the draw drives the view chain

`Renderer::update_view` calls `ViewRack::update(scene.view_pose(), …)` on
the Player Camera's C++ object during every draw. That call is what builds:

- the walker's pose that the "Walk / Collide pose output" row publishes to
  the Geometry Filter (`pose_source`); the walker's own world never feeds
  that row;
- the camera's field of view, aspect and exposure, and its request to the
  filter (`view_source`);
- the `phong_view` token the Phong board then ignores.

Feed cameras do the same through `ViewRack::video_camera(scene.view_pose(), …)`.
So walker → filter → camera → Phong runs only because the draw pushes it.

## Repair order

1. The view chain runs on its own ticks. The pose row reads the walker's
   world (its own machine) and publishes the pose; the camera takes the
   display's size and exposure on an input and builds its request and plan
   in its own tick; the draw stops calling `update` and `video_camera`.
2. The Phong scene chip builds the context from its inputs (the camera's
   view and plan, the slime scene moved here from the resolve chip) and
   writes it into the library; shade and resolve carry it to the GPU order;
   the draw reads the camera and visibility from that context only.
3. Walk poses, then lights and sun, then live meshes, then the in-scene
   screens and indicators, each as a token from its owner into the scene
   chip; each slice removes the matching reads from the draw.
4. The lock and the waiting paths go (former repair steps 8 and 10).

## Progress 2026-12-17

- **Repair 1 done** (Turing `e48a4d2c7`): the Player Camera has a display input (size, exposure,
  buffered, field of view, lamps). In its own tick it reads the walker's world and builds the direct
  view or the two feed views, one Geometry Filter request a tick. The draw no longer calls
  `ViewRack::update` or `video_camera` for live views.
- **Repair 2, camera part done** (Turing `7716c5f38`, `8d2764002`): the `phong_view` token carries
  the whole planned view (feed, eye, direction, fov, aspect, exposure, detail, filter state, optics,
  render revision, visibility mask, light passes). The Phong scene chip decodes it and keeps one
  context per view; the draw and the feed cameras read only that context.
- Still open in repair 2: shade and resolve chips carrying the context as edges; the slime input
  moving to the scene chip.
- Offline stills (`capture_still`, verification) still call the camera directly; they go with repair 4.

## Progress 2026-12-17, later

- **Walker wire** (Turing `a19b9536f`): Walk / Collide pin 7 "walker" (eye, heading, part poses) →
  Player Camera pin 11 "walker", across the house. The camera no longer reads the walker's world.
- **Load-time lens** (same commit): field of view and lamp count come from the export at load; whether the
  video matrix carries the feeds is set when the map machine boots the camera. The shell's display pin
  carries only window size and the exposure keys.
- **Edge On-Change** (Nodus `87e5887`, Turing `eed4682fb`): delta mode now compares tensor edges by
  content and other edges by bytes, and headless can set it (`nodus_headless_set_edge_on_change`).
  The walker wire and the display pin use it.
- **Phong board traces** (Turing `2c43ce5e1`, `99e40956f`): scene "context" → shade "context",
  shade "linear" → resolve "linear", both On-Change. The resolve chip writes each view into the render
  job's library input (card 8, addresses 1060–1062); the render job reads only those.
- Still reading another machine's memory: the "Walk / Collide pose output" board writes the Geometry
  Filter's override straight into the walker's world; the view rack's rows share one circuit object.
- Offline stills still call the camera directly; they go with the lock removal.

## The machine barrier (2026-12-17)

Machines build in their own target, `studio_machines` (Turing `3fd867a09`, `15dbbb4d3`), compiled with
`STUDIO_MACHINE_ROW`; every shell header refuses to open under it. A machine there reads only its pins, its own
table and the system calls it drives. The Joystick Reader and the Game I/O controller chip are the first two in.
`machines/check_rows.cmake` fails the configure when a row (a class deriving ITool, directly or through a row base)
is outside `machines/` and not on `machines/ROWS_OUTSIDE.txt`, and when a listed row has left: the list only
shrinks. Before that, Turing `5f295ad73` put the camera's geometry poses and the filter's override on wires
(camera → pose output board → Walk / Collide), so the view rack no longer holds the walker.
