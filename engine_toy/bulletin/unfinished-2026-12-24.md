# Unfinished work, gathered 2026-12-24

Everything asked for or started since 2026-12-20 that is not finished, in one place. Nothing here is dropped: an item
leaves this list only when it is done and checked, or when the owner says it is no longer wanted.

Two parts. Part 1 is this session's own open work (2026-12-23 and 24), written by the session that did it. Part 2 was
gathered by a reader from the continuation documents and experience reports; it has 246 items, 21 of them marked
"may be done". It has not been checked item by item against the code: before working one, read its source section.
Where the parts disagree, Part 1 is newer.

## Part 1. This session's open work

### Building now
- Twin duty (sharing work between an instance and the copy of it on another): design in `nodus/docs/TWIN_DUTY.md`.
  Built, tested and tried on the running pair (`1003231`, `1fea67f`): a copy stands stopped until given duty, and
  duty by isolation for tables with nothing across their boundary. Not built: the coordinator row (until it exists
  nothing brings a room home when someone walks in, so no room is left away), roots for a group whose boundary
  carries traffic (the twin kit), doubling up (split and join at a group's ports), key frames for copies that keep
  state, duty shown on the graph page. Not tested: duty coming home on a lost link.
- Python rows compiled with Turing, and the engine core they call (session `chip-rows-turing`). No report yet.

### Kits, copies, Oracle
- The whole House is laid on Oracle (964 tables, 387 of 387 wires) with duty none: it stands stopped there at about
  7% of one processor (it had run on its own at over two).
- Planting the whole House freezes the house about 70 s. Half fixed (`75da3e4`, a row's state is read once; not in the
  running house or on Oracle). The 36 s save itself is not measured: time `CanvasRow::snapshot()` per canvas first.
- Hand over with items waiting on the cables; measure the delay through Oracle. Not started.
- A paused table parking the workers under it: tested here, not shown on Oracle.
- A table with no cables left should run and do nothing rather than stop the instance. Asked, not looked at.
- 15 Python rows cannot be built on Oracle (they load this PC's Python tree). Being worked by `chip-rows-turing`.
- Rows that need a GPU are absent on Oracle by capacity. Software GL there was looked at, not tried.
- Oracle starts with a new empty canvas on every worker restart; what it held is gone and must be planted again.
- The service's own link broker (port 47702) still has the old pairing rule; only this session's broker is fixed.
- Link state and the reason a peer is missing are not on the graph page.
- Modal as a third instance, seen from both pages (session `modal-worker`). Started; nothing reported.

### Graph page and head
- Drawing, asked for and not built: roots grown from the centre of the link, a bud for every independent group,
  buds detaching and fading once delivered (kept while a kit is held), links drawn glowing with their state.
- How a wholly compiled canvas is drawn is not decided (a shell, a second gold layer of leaves, a "spore").
- Gold-banded replacements installed in parallel with the original kept editable. Not built.
- The head's F9 view can show kits; asking for them from the head was not checked.
- Nothing in this stretch was played in a Play window.

### Rendering
- Live shaders (base and cartoon) are merged and built; the running house does not have the knobs: needs a full lay.
- Base sums every lamp without shadows (lit ceiling over the racks). Screens, projector, key-lamp glow and sky light
  are not seen in direct views.
- GPU work moved to CPU kernels for workers without a GPU: not started. Tensor library levels that a worker can
  strip under load: session `tensor-levels` finished a turn; its report is asked for again.

### House
- Lab office as dyno control room, second door, 4WD dyno with pit, stairwell edges (`fa96309`): written, NOT laid.
- Soil regions outside the map, the rear switches as a power card on the power board, HAL's rear switch starting
  off, the dyno desk on Engine Sim's dyno: session `grounds-power-dyno` finished a turn; report asked for again.
- Play's head as its own nearly idle server that takes over rendering; the exhaustive path map. Not started.
- Home tick rate measured 30 a second at midday against 46 in the morning; cause not found.

### Tests left failing
- `video_routing_test` at its line 83 (fails with and without the shader merge).
- Five gateway tests in `tests/test_house_remote_transport.py` that expect tokens.

### Housekeeping
- C: has about 3 GB free. What grew since the morning is not found. Nothing is deleted without the owner's OK.
- Nothing is pushed in any repository.
- `studio-game/tools-2026-12-22/restart-all.ps1` is changed and not committed.

### Waiting on the owner
- A full lay (lab, shader knobs, power card). Pushing. What to delete for disk space.
- Which lane the Python call-out session takes next. What to do with Python rows that cannot compile.
- Departed players' places and bodies; the dark opening view; Free mode's port settings; the gateway token tests;
  old head canvases; public socket limits.

## Part 2. From the continuation documents

Source abbreviations:
- H = handoff-2026-12-22-evening.md
- CS = continuation-simple-2026-12-22.md
- CF = continuation-full-2026-12-21.md
- C20 = continuation-2026-12-20.md
- H20 = handoff-2026-12-20.md
- COMP20 = completion-2026-12-20.md
- AV = avatar-playback-and-broadcast-2026-12-21.md
- SURVEY = raw-stock-failure-survey-2026-12-20.md
- ER-xxxx = experience report (first digits of its number, in speaktome/AGENTS/experience_reports/):
  - ER-1797802261 = House_Free_Video_And_Forming_History
  - ER-1797800847 = Stock_Form_And_Certificate_Provenance
  - ER-1797800691 = Live_Inventory_Pickup
  - ER-1797798536 = Sheet_Brake_Cracking
  - ER-1797905648 = Studio_Deferred_Quality_And_Compiler_Continuation
  - ER-1797906673 = Studio_Shared_Occupants_And_Cache_Baseline
  - ER-1797970666 = Studio_Live_Socket_And_Graph_Policy

Where a later section says an item was done, I left it out. Items I could not confirm either way carry "may be done: see <section>".

## House and gateway
[House and gateway] Graceful stop does not work: `stop-house.ps1 -Event 1` sends Ctrl+Break, which kills the stopper itself. A second attempt cut the save off (canvas stayed at the 13:50 save). Fix the script, then confirm the canvas is rewritten on exit. May be done: see "2026-12-24 early" (the house now "saves on exit" and `restart-all.ps1` keeps a rollback) | source: H > 1. State right now / 4. Next work | kind: defect
[House and gateway] The house map has 32 places, 25 for visitors, and a departed player's place is never given back. When full, `house_map.cpp` silently drops a new join: the gateway answers 202 and no camera ever comes. After nine more new visitors live mode closes to newcomers. | source: H > Night: the graph solver, the network… | kind: defect
[House and gateway] Departed players leave their body where they left, and everyone spawns at one point (a test run stacked 14 bodies). Five older bodies persist in the 13:50 canvas. | source: H > 3. Decisions the owner has to make | kind: defect
[House and gateway] Live mode opens on a flat, near-black view. Something non-colliding within about 1 m of the spawn fills it (probably a curtain; not identified). | source: CS > F. Open problems found / H > 3. Decisions | kind: defect
[House and gateway] `latency.py` leaves a body at the spawn on every run. Its fix (always play as one fixed player) is in, but the already-filled places were not freed except by the reload from the 02:46 save. | source: H > Night: the graph solver… | kind: defect
[House and gateway] One unexplained hang: on the `stripes` house, the first journey after a five-minute solver run never finished. `Remote decision` (`remote_session.cpp`) never read two later requests, and the renderer never drew a first frame. Nothing there gives up, so one lost receipt blocks every later journey until a restart. Not reproduced. Rule until explained: restart the house after a solver run and do not run one while people travel. | source: H > Night: the graph solver… | kind: defect
[House and gateway] A journey takes 62 to over 70 s while two live players walk, against 22 to 31 s without. | source: H > Night: the graph solver… | kind: defect
[House and gateway] `/api/live/ws` has no connection limit, idle timeout or Origin check. | source: H > 3. Decisions the owner has to make | kind: owner decision
[House and gateway] No per-user credential binding exists beyond the old access token, which the owner removed. The browser-supplied identity stays provisional. HAL and admin endpoints are reachable on the public route. | source: CF > 6 (Actor state, networking) / CS > A. Changed since the plan | kind: not started
[House and gateway] The Apache `httpd -k restart` restarts meowdoku's backends for about two minutes. `nodus-ui-mirror` then fails after five restarts and has done so repeatedly since November. Not addressed. | source: H > 5. Traps found today | kind: defect
[House and gateway] The service's own broker on port 47702 was not restarted and still has the old introduction rule. It also needs a peer grant from a service account in the site's database (ask the owner). | source: H > 2026-12-24, midday / December 23, afternoon | kind: owner decision
[House and gateway] Public `/mcp/hal` was verified to return 401 on Dec 22 07:24, but token admission was later removed. Nothing records the final access state of the HAL endpoints. | source: CF > 2026-12-22 07:24 / CS > A | kind: not verified
[House and gateway] Nothing is pushed in any repository (Nodus, Turing, outer). The experience report `1797970666_DOC_Studio_Live_Socket_And_Graph_Policy.md` is untracked. | source: H > 1. State right now / 3. Decisions | kind: owner decision
[House and gateway] The restart script's `<canvas>.lastgood` and `.refused` rollback has never been exercised by a real failure. | source: H > 2026-12-24 early | kind: not verified
[House and gateway] The "planting the whole House stops the house for about 70 s" problem is only partly fixed. `75da3e4` reads the row state once and should halve the stop, but it is committed and tested beside the house only, not in the running house or on Oracle. The 36 s save of the tree is unexplained: time `CanvasRow::snapshot()` per canvas before changing anything. | source: H > 2026-12-24, midday | kind: started not finished
[House and gateway] A canvas file save that loses any single row's state should fail as a whole and leave the old file. The core part (`d45c566`, atomic write, canvas not written if a canvas-holding row gives no state) is done. May be done: see "2026-12-24 morning: Saving". | source: H > 2026-12-24 early | kind: started not finished
[House and gateway] Whether the planted kit caused the dead tensor behind the unloadable save (`cannot restore TREE_WIRE ... lab-tv.main screen input`) is not known. | source: H > 2026-12-24 early | kind: not verified
[House and gateway] The header exporter and canvas still carry old-shell leftovers: unread canvas ports (`#42` ports 12004/12006 with 256 unread, camera canvas ports 12000/12001). The note says remove or connect them. | source: C20 > 5. Other measured facts | kind: defect
[House and gateway] The Geometry Filter's old-shell boot settings (importance emitters, lamp positions and groups, filter order, Blueprint mesh attached to the filter) were still not saved canvas settings as of Dec 20. May be done: see CF > 2 / 4 (filter work later). | source: C20 > 6. Open work | kind: not verified
[House and gateway] A null-default survey (find every input that defaults to zero or null instead of waiting; waiting as default with an explicit opt-out), including silent faults. Not done. | source: C20 > 6 / CF > 7 | kind: not started
[House and gateway] Rooms should run less often depending on who is in them. Nothing records this as built. | source: ER-1797802261 > Prompt History | kind: not started
[House and gateway] Smoke-detector fault wire per room (red FPLR fire-alarm cable, a real detector machine holding the fault reason). Not built. | source: C20 > Owner's design / CF > 7 / H20 > path forward 6 | kind: not started
[House and gateway] Geometry filter's visibility chip: Free, 0 runs in every check. Read its port contracts and set them. May be done: see CF > Dec 21 filter work (filter ran). | source: COMP20 > Path forward 2 | kind: not verified
[House and gateway] Direct-geometry fallback: the filter is consulted only when it gives results, and a minor fault should be an electrical fault of that machine, not a crash. The fallback is still listed as pending. | source: CF > 7 (Old house work still pending) | kind: not started
[House and gateway] Geometry filter source prunes aggressively. Capture should keep all geometry and lighting needed for the spherical views, including offscreen light with line of sight. Never consolidate emissive groups for recorded light exposures. Unverified. | source: CF > 4 | kind: not verified

## Live mode in the browser and controls
[Live mode] "Controls work" must mean doors, dials and machines, not only walking. Use (E) from the spawn did nothing visible. No door or dial press has been tested in live mode. Needs door and dial positions from the walk row's settings, then steering there. | source: H > 4. Next work 3 / December 23, evening "Not tested" | kind: not verified
[Live mode] Dials take one fixed step per press: no drag, amount or direction. Articulated dials not built. | source: CS > B / F. Leave for the owner | kind: not started
[Live mode] 411 of 500 authored `face_control`s name no machine and are unrouted. Only about 57 of the other 89 are routed (by reading the build code). | source: CS > B. What was measured / F | kind: not started
[Live mode] Ladders and the freight lift refuse live players. Web keyed freight and ladder need their own physical walker. | source: CS > B / F; CF > Dec 21 20:37 | kind: not started
[Live mode] Touch controls and "Return to recorded" are unverified in a browser over the socket. | source: H > 4. Next work 6 | kind: not verified
[Live mode] Live mode lacks sky light, the lighting-board mix and in-house screens. Its Phong has house lights and a sun shadow only (Turing `655c08bdd`, Nodus `6b18e72`). | source: CS > A. Changed since the plan | kind: started not finished
[Live mode] Scroll-wheel focal length in live mode and in the SDL game: `liveFocal` does not exist. May be done: see CS > A (item A3 not mentioned as done). | source: CS > 3 Browser live mode | kind: not started
[Live mode] The live player should use the same lens and distortion mode as the panoramas (Group A4). Native camera task. | source: CS > 3 / A4; CF > 20:11 | kind: not started
[Live mode] View modes (shell and web) should flip between each other with the same interaction system. Not done. | source: CF > 10 / CS > 3 | kind: not started
[Live mode] The browser should refine its own current view progressively from delivered geometry and exposure inputs, yielding to accepted volunteer jobs. Not built. | source: CF > Dec 21 later direction | kind: not started
[Live mode] Verify the page shows human route names (room + 16-point cardinal + left-to-right ordinal) everywhere, not raw port numbers (B1). | source: CS > 3 / B1 | kind: not verified
[Live mode] Check that play/pause on a traversal pauses the avatar's playback time, not a global clock (B2). | source: CS > 3 / B2 | kind: not verified
[Live mode] Before a traversal starts, the look should animate back to the traversal's first camera direction (B3). No commit found. | source: CS > 3 / B3 | kind: not started
[Live mode] Check that a general respawn button exists and not just the incompatible-archive recovery (B4). | source: CS > 3 / B4 | kind: not verified
[Live mode] Clear-cache button and per-traversal delete (B5). The owner said "clear all traversals" and also "keep VCR files". Does delete mean hide from the catalogue, or remove files? | source: CS > 3 / 6 question 1 | kind: owner decision
[Live mode] CPU-only performance on modest phones and CPU-only browsers, particularly free look on animated panoramas, was never tested. | source: CF > 3 | kind: not verified
[Live mode] The full headless-browser fixture for the CPU viewer timed out. It needs a real UI test. | source: CF > 3 | kind: not verified
[Live mode] Direction signs on static panoramas need their own projection layer through the world-to-camera transform, so hiding or revealing them never needs a re-bake. | source: AV > Playback and time (last paragraph before Verified) | kind: not started
[Live mode] Web click actions: a click-target ray must go through the native posed-triangle ray owner and return coordinates, normal and identity. Floor and wall clicks were done (`46fe7e0`). Differentiating trigger pulls from interaction in animated traversals and dynamic/other-room picks needs matched archive geometry. Panoramas with no `panorama.geometry` cannot issue object travel. | source: CF > 3 item 3 / 20:37 | kind: started not finished
[Live mode] Recorded views made before 17:20 on Dec 22 can no longer answer object clicks or be re-rendered (the geometry-log streams were deleted with the owner's OK). | source: H > 2. What was done today (Geometry log) | kind: defect
[Live mode] Web hover needs the observation-only face selector and an identity-addressed result. Native hover exists. | source: ER-1797905648 > Shared web/native authored surface action audit | kind: not started
[Live mode] Mouse-wheel/drag detents, further machine actions and web click ray validation. | source: CF > 9 (control surfaces paragraph) | kind: not started
[Live mode] Playback `PlaybackPresented` is not an authoritative action-admission receipt. It records the frame, not the permission. | source: ER-1797905648 > audit | kind: not started

## Graph view and editor
[Graph view] The head's F9 graph view and the new page controls have never been tried in a real Play window. They were checked without a window only. | source: H > Dec 23 evening "Not tested" / Dec 23 live rows | kind: not verified
[Graph view] The head's F9 view still dials the house only. The any-Nodus-graph tooling was tried on a small test canvas, not on Meowdoku's, whose host was not running. | source: H > Night: the graph solver… | kind: not verified
[Graph view] The head's drawing of a copy (`timing_copies`) is not written. Only the page draws it. | source: H > Dec 23, late night | kind: not started
[Graph view] Every link's network connection should be drawn (pair `Link::id` across instances, draw a tie surface to surface). Not built; only the link an instance's graph is read over has an edge. | source: H > Dec 23, late night, later | kind: not started
[Graph view] The page's kit status counts (`"parts":[all,packed,built]`) and bud growth are "not yet looked at on the live page". No bud was seen growing for the live kit. | source: H > 2026-12-24 morning / Dec 23 late (real kit) | kind: not verified
[Graph view] Link state and reason on the graph page: owner's next order. | source: H > 2026-12-24, midday (Next) | kind: not started
[Graph view] The drawing pass for kits (encysted bodies, pores). Owner's drawing notes only. | source: H > 2026-12-23 late: a real kit… | kind: not started
[Graph view] Seen once: right after a house restart the page can show a joined instance's last reading from before it, for up to 30 s. | source: H > Dec 23, later: joined instances | kind: defect
[Graph view] Graph page on a phone (viewport, pinch, full screen) was checked with made-up touch events only, not on a phone. | source: H > 2026-12-23 late: a real kit… | kind: not verified
[Graph view] The in-game timing graph as a monitor machine on the compute rack drawn by a GPU shader job. The F9/page views exist; the in-game machine is not built. May be done: see the F9 head view. | source: C20 > Owner's request / CF > 7 | kind: not started
[Graph view] Why so few tables are flagged joinable (groups) was not traced. | source: H > Dec 23, evening | kind: not verified
[Graph view] Findings not acted on: `woodshop/av_dish/av-dish.board/receiver` spins at 10,000 to 31,000 runs a tick while a head is attached ("once a frame" makes it one). With all 929 House tables Free only one reading came in in about 18 s. | source: H > Later the same evening | kind: defect
[Graph view] Row editor (loopback page only, not the head). | source: H > Dec 23 live rows | kind: not verified

## Graph solver and tuning
[Solver] The solver is unsound in places: lost packets, tables that run less, players off their walking pace. It still refuses states where a table runs less (`graph_solver.h`) although the owner says that need not matter. | source: H > Night: the graph solver… | kind: owner decision
[Solver] Doors, dials and machines were not tried in the kept Free state of 3 tables. "Load default" takes it off. | source: H > Night | kind: not verified
[Solver] Held input fell to 14-18 a second in 3 of 13 earlier runs, not explained and not seen in the 10 measured. | source: H > Night | kind: not verified
[Solver] The learned network (`graph_solve_model.py`) made six live proposals, as quick as the found state but each made a table run less, so none was accepted. | source: H > Night: Network | kind: not finished
[Solver] Heavy, untouched: `Map console display -> gpu_worker_0` 29 to 58 MB/s, `walk_board` poses about 10 MB/s a reader. | source: H > Night | kind: not started
[Solver] Free mode for the rest of the house: a Free table waits on every input, so power, object, console and `map_state` tables stop. Is it worth choosing port settings per machine, and who decides? | source: CS > F E7 / H > 3 decision 4 | kind: owner decision
[Solver] Tables that advance game time (walker, game controller) need Free clock 1, or they take a full dt on every greedy pass. | source: CS > E step 7 | kind: not started
[Solver] No test exists for Free clock 1 or own-period clocks, the policy setter on cables between canvases and nested canvases, or saving and loading `MODULE_FREE_CLOCK` (add to `tests/thread_manager_free_test.cpp`, `hook_settings_test`). | source: H > 4. Next work 5 / CS > D | kind: not started
[Solver] No `dt_system` row is in the running house. The host passes a fixed 1/60 s per tick, so game time runs at about 80% speed at 48 ticks/s (about 55 ticks/s after the changes). | source: CS > B. What was measured | kind: not started
[Solver] Profile again with all relevant machines in Free mode (owner decision 6). | source: CS > C item 6 | kind: not started
[Solver] A Free table's per-table clock as an optional contract, as long as waiting costs no compute. Built (clock 1, own period); the "waiting costs no compute" check is untested. | source: CS > C item 4 / D | kind: not verified
[Solver] The owner's meta-edge idea (shut the GPU down on backpressure; a ready pin going back) has no recorded outcome. | source: ER-1797802261 > Prompt History | kind: owner decision
[Solver] Compression: no choice made. Inside the house paths carry 8-byte handles, so it only adds work. It pays only for a head on another machine. | source: H > Dec 23: live rows, guard, isolation, batching | kind: owner decision

## Rows (batching, guard, isolation, live-fixing)
[Rows] The guard cannot stop a row that never returns, or memory already spoiled. Limits stated. | source: H > Dec 23: live rows, guard | kind: not finished
[Rows] Own-process rows: refused kinds (rows that draw with the house's graphics, hold a canvas, steer their table, hand back tensors, or make rows from the catalogue); 16 of 182 live kinds cannot. Windows only. | source: H > Dec 23: live rows | kind: not finished
[Rows] Batching on the live house gave no clear gain (tensor library 11-101 s against 14-63 s, data dish 10-11 against 9-11 ms). Nothing kept. | source: H > Dec 23 | kind: not finished
[Rows] Cannot simply batch: archive replay/render (strict request then settled), latest-wins and ordered rows. Only `data_dish` was rewritten to take many itself. | source: H > Dec 23 | kind: not finished
[Rows] Radio rows: `fftfree/build/Release/fft_cffi.dll` is older than the row needs (no `fft_init_full_v3`), so a radio built today with it sends nothing. The site's radio is a separate older copy, unchanged. The 6e-6 difference between FFT libraries is not isolated. | source: H > Dec 23: live rows | kind: defect
[Rows] Seen once, not explained: `row_travel_test` failed once in a full run (in-process worker could not build `chain_odd`); it passed alone. | source: H > Dec 23, night: kits | kind: not verified
[Rows] A scheduled table with no loopback whose lossless output cable is full still runs and the scalar it could not write is dropped (`gp_edge_publish` after `pop_value`). Tables that must not lose writes need `stack_loopback`. | source: H > 2026-12-24, midday | kind: defect
[Rows] `video_routing_test` fails at line 83 (no PhongWorkState after the second request); same before the merge. Not fixed. | source: H > 2026-12-24, midday | kind: test failing
[Rows] The 11 rows Oracle could not build are interpreted Python rows (fabricator chips, freight lift controller, SpeakToMe bridge, sampled visibility). Their version record holds only the `.py`, the generated `*_cpython.cpp` binding embeds an absolute path, and `fab_chips.py` imports roughly 360 files. Decision not made: ship Python, compile those laws with Turing (`.pyabi` MODE field), or leave them dead there. Session `chip-rows-turing` is running. | source: H > 2026-12-24, later morning | kind: owner decision
[Rows] House rows read files of this PC at load. On Oracle expect a clone that is laid but hollow where rows need their files. Not yet seen. Generated rows (14 fused sources, 3 compiled laws) were not tried via the checkout path. | source: H > 2026-12-24 morning (Oracle facts) | kind: not verified
[Rows] Oracle has CPU OpenGL and Vulkan (Mesa llvmpipe/lavapipe, EGL), and Nodus has `opengl_egl_context_owner.h`, so GL rows may run there on the CPU. Not tried. | source: H > 2026-12-24 morning | kind: not started
[Rows] Hook-request tests: the gateway's kit requests are not covered by a test through `run_kit_hook`. The range check that refused code 9 was only found live. | source: H > 2026-12-24, later morning | kind: not started
[Rows] The "stdlib" of rows: no test of `nodus_headless_get_module_class` return semantics fix noted (test of its return never ran). | source: H > 2026-12-24 morning (Fusing boards) | kind: not verified
[Rows] A row's saved settings must include every port a cable names. Check this whenever a builder calls a configure method that creates ports (lesson only). | source: C20 > 2026-12-20 08:40 | kind: not verified
[Rows] The Dec 20 principle: "no capricious limits". `row_batch.h` "Takes in one run" is set as built everywhere. Per-table decisions not made. | source: H > Dec 23: live rows | kind: not decided

## Links, hub and workers
[Links] The site's broker 47702 needs the old-rule fix restart, plus a peer grant. | source: H > 2026-12-24, midday | kind: owner decision
[Links] Joining the real `nodus-messenger` (runs a host since Nov 23) needs a new `srv/state/products/nodus-native/<commit>` folder, an `instances.json` edit and a full service restart (Apache stops and starts). Ask the owner first. | source: H > Dec 23, later: joined instances | kind: owner decision
[Links] Oracle's worker was left on branch `clear-demo`. Put it back on `nogodsnomasters` (`cd /srv/nodus-worker/nodus && sudo -u nodus git checkout -q nogodsnomasters`, fetch bundle, build, restart). May be done: see "2026-12-24, midday" (worker runs `1a804a5`). | source: H > 2026-12-24, later morning | kind: not verified
[Links] The link fix on the other end: the service's broker runs the old file; the house's home code was the old link code at the moment of the proof. One fixed side is enough, but the home side still has to be restarted onto the fix. | source: H > 2026-12-24, midday | kind: not verified
[Links] Why Oracle left both pages after the first failed plant is not found. A failed plant can no longer leave a root open. May be done: see "2026-12-24, midday" (the keyed-UDP fix). | source: H > 2026-12-24 early | kind: not verified
[Links] The Modal worker (own session `modal-worker`): build a worker in a Modal container, find a transport that reaches home, join as a third sphere, CPU then GPU. It may not store this PC's keys on Modal or leave anything running without the owner's OK. Costs money: ask. | source: H > 2026-12-24, midday / Dec 23 afternoon | kind: started not finished
[Links] Rendering steps that suit CPU law workers (display tone curve, sRGB encoding, thermal emission, thin-film colour; the light sum was done unshadowed) are not timed. A shadowed light sum is next. | source: H > Dec 23, afternoon | kind: not started
[Links] Hub, UDP, and CPU law workers were tested on this PC only (before Oracle joined). The house's canvas had no cable to a worker yet then. May be done: see "December 23, evening". | source: H > Dec 23, afternoon | kind: not verified
[Links] Link Reader bounds should be hardened before untrusted browser result payloads are admitted. | source: ER-1797906673 > 2026-12-22 remote volunteer receipts | kind: not started
[Links] A Link endpoint accepts one peer. Per-peer authorized endpoints and native tensor fanout are not built. Browser WebSocket bridge and UDP pose announcements not complete. | source: CF > 6 (Networking) | kind: not started
[Links] The browser as a volunteer worker: remote targets remain unplaced. Archive region and terminal tickets cannot be distributed to remote devices until the library offers exact resident-region admission. Real GPU throughput proven only on SwiftShader. Public `browser_preview` was false on the deployed house; the next lay needs the `/ws/link/studio-preview/{control,bulk}` route and a native qualification check. `9ac3c5f` tests pending. | source: ER-1797906673 > 2026-12-22 remote volunteer receipts / actual browser roles; CF > 07:24 | kind: not verified
[Links] A worker's link answers to one asker at a time; a second asker (shift and kit planter) is refused. Several kits or a shift and a kit sharing one worker link are not built. | source: H > Dec 23, night: kits | kind: not started
[Links] Oracle: rows compile on ARM, but 71-74 ms a job there against 3.4 ms here (about 45 ms round trip). Worth it only for large or batched work. At 8 kB an item one root carried only 24 a second. Oracle's kit table takes one item per run on one thread. | source: H > Dec 23, evening; kits | kind: defect
[Links] Work should spill to the other instance by queue depth, with every routing rule a settable number published to a shadow GNN. The queue-depth `route` and `lean` rule is done (`ea185b6`), but the shadow GNN that drives it is not built. | source: H > Dec 23, night: kits / late night | kind: not started
[Links] Nodus has no operation that closes a link and removes its tables. `nodus_headless_close_link` and removal of the last table exist now. A table from the middle cannot be removed (indices are keys). A closed link's tables stay, stopped. | source: H > 2026-12-23 late: a real kit… / 2026-12-24 morning | kind: started not finished

## Kits, copies, fusing
[Kits] Fuse from the live graph (page or head): a hook request and the gateway's build step (`nodus_row_build`, outside the tick, with a check that the rows' source is the one they run) are not written. | source: H > Dec 23, evening | kind: not started
[Kits] A paused table that holds a canvas parked its Free workers (`a8653fe`), "not yet shown on Oracle with a lifted kit". | source: H > 2026-12-24, midday | kind: not verified
[Kits] Hand over with items waiting still waits or refuses (600 ticks). The FIFO snapshot calls (`gp_table_edge_transaction_snapshot_*`, `gp_meta_edge_snapshot_capture_to_edge`) are the owner's suggested way and are unused. Measure the delay the round trip adds to the board's output (not measured). | source: H > 2026-12-24 early / midday / Dec 23 real kit | kind: not started
[Kits] A kit changes hands only when moved cables are empty; the planned pinch, drain, switch is partly done (`hand_kit` returns 2). Taking back does not see what is still inside the other instance (far side confirmation not built). | source: H > Dec 23, night: kits | kind: started not finished
[Kits] Only one in and one out root has been run in a kit. Roots with unequal counts (one-way roots) are untested. | source: H > Dec 23, night: kits | kind: not verified
[Kits] "Capacity" contracts: a row declaring what it needs before it is sent (GPU, display, files of this machine), the "compensated" half (keeping those tables lit at home while the rest runs there), and cooperative masks. Not built. | source: H > 2026-12-24 morning (Capacity) | kind: not started
[Kits] The twin coordination: each instance has a node mask and a coordinator decides which nodes to shut off on which side. Hard work is doubled on both, quiet tables kept on one only, and cut links made through the kit's roots. The clone is on Oracle, so a group needs only its boundary wires moved to roots and the clone's own wires at that boundary unplugged (`NodusCableContract::plugged`). Not built. | source: H > Dec 23, late night / 2026-12-24, midday (Next) | kind: not started
[Kits] Quiet tables switched off here and left running on Oracle (the first of the owner's "Next" order). | source: H > 2026-12-24, midday (Next in the owner's order) | kind: not started
[Kits] The House as one kit laid on Oracle (101 canvases, 964 tables, 387/387 wires) is at stage 4 and not handed over. Never send a second `hand` for it (it hands over and pauses the House here). A hand-over has not been tried. | source: H > 2026-12-24, midday | kind: not verified
[Kits] The wire fix `1f954f8` (a wire whose contract needs Vulkan memory stays unlaid, tables at its ends stand stopped) was "built nowhere but this PC's test tree and not yet tried on Oracle". May be done: see "2026-12-24, midday" (387 of 387 wires laid). | source: H > 2026-12-24, later morning | kind: not verified
[Kits] Whole-instance copy: a copy of the house would fight the house for its ports and start a second renderer. Not tried on the house. The copy's canvas still holds the original's link tables with no rows. No hook request or page button for it. | source: H > Dec 23, late night | kind: not started
[Kits] A copy's canvas still carries the original's link tables: to remove. | source: H > Dec 23, late night, later | kind: not started
[Kits] The fused form of a whole board and a kit of a canvas, "carried whole" and "fused", to be timed against each other before either is a default. Carried whole is built (`9974b4f`). Fused boards (`6d79490`) show no time gain (23-31 us apart against 29-36 us fused). The comparison for canvases is not done. | source: H > Dec 23, late night, later / 2026-12-24 morning | kind: started not finished
[Kits] `row_cannot` wrongly marks room tables holding a fresh canvas row as joinable (should say "holds a canvas"). May be done: see "2026-12-23 late: a real kit" (tables holding a canvas are carried, not fused). | source: H > Dec 23, late night, later | kind: defect
[Kits] Owner's ideas not built: kits rooted back into the same sphere as parallel fused replacements with routing kept and the original optionally taken apart and regrown from the record. Kits for tables inside canvases that can be fused. Several kits sharing one link. | source: H > Dec 23, night: kits | kind: not started
[Kits] Fusing refuses fan-out, wires to other canvases (partly fixed), shared table objects, tables with other run settings, cables that delay or send only changes. Cross nested FIFO fusing: "make sure fusing handles cross nested fifo" (partly done via `move_wires`). | source: H > Dec 23, evening / late night, later | kind: started not finished
[Kits] Fusing a whole board needs flow rows and a per-table object (done `6d79490`). Verify against the owner's remark that the flow blocks are lowered to C in the Turing compiler ("use that or copy it"); not located. | source: H > 2026-12-23 late / 2026-12-24 early | kind: not verified
[Kits] Oracle's tests: `fuse_test` and `kit_test` passed at `9974b4f`, but the two later fixes (`e8a8b5e`, `ea62327`) were built there and tests were not rerun. | source: H > 2026-12-23 late: Tests at 1bdc04a | kind: not verified

## Oracle
[Oracle] Oracle's worker memory limit is now a setting (`WORKER_MEMORY`, 12G in use). Its worker ran at about 380% of 4 cores niced during the House run. Site responsiveness was fine. Not a defect, but cost is unmeasured over time. | source: H > 2026-12-24 morning / later morning | kind: not verified
[Oracle] Oracle's clone is at an older Nodus than the home house in places. Check the build pins before the next regrow. | source: H > December 23, evening | kind: not verified
[Oracle] `nodus-worker-proof` unit (prefix `nodus-proof`) can be stopped. It is a throwaway timing unit and is left running. | source: H > Dec 23, night: kits | kind: not started
[Oracle] A lifted kit's Free tables kept running on Oracle (about 290% until the clear). Parking was fixed (`a8653fe`) but not shown on Oracle. | source: H > 2026-12-24, later morning | kind: not verified

## Shaders and rendering
[Shaders] The running house has the old package and old PhongStack column sizes. The SHADER, LAYERS and MARKS knobs do nothing there until a package re-lay and a fresh house (a full lay; needs the owner's OK). | source: H > 2026-12-24, midday (Shader selector) | kind: owner decision
[Shaders] The cartoon shader is clean at 1280x720 apart from one hard arc across the floor, and at 320x180 its floor breaks into large curved blobs. The shader session iterates GLSL in `scratchpad/livepkg`. | source: H > 2026-12-24, midday | kind: defect
[Shaders] "Fast base-case shader" session: draws the real house at 10-22 ms against 50-83 ms in a test tab. Not in the game (needs a second program in `phong_raster`). It asks whether lamp light per vertex or screens come first. | source: H > 2026-12-24 morning (Sessions started) | kind: owner decision
[Shaders] Static-linked Python callouts session: 3.3 MB more per node and no faster. It asks which of seven other lanes to take. `python-callout-link` idle until the owner chooses. | source: H > 2026-12-24 morning / midday | kind: owner decision
[Shaders] Tensor-library quality levels (contract levels the library can strip under stress): session `tensor-levels` running; owner's next-order item. | source: H > 2026-12-24 midday / evening | kind: started not finished
[Shaders] Play's head drawing for itself with anticipators; exhaustive paths into a finite set of views (owner's order). | source: H > Dec 23, evening | kind: not started
[Shaders] Progressive rendering: the coarse backbone then view-dependent refinement within the spare time of the dt. Per-player view weighting, refinement of recorded travel segments and composition not implemented or measured. Deferred native order FIFO preserving the arrival path not installed. | source: CF > Dec 21 later direction / 20:37 | kind: started not finished
[Shaders] Production archive owner wiring and an assigned GPU variant render (3060) have not been verified on a laid house. A higher-tier receipt was not seen. The Phong Resolve gate was "under investigation". | source: CF > 07:24 / 2026-12-22 08:33; ER-1797906673 > production archive refinement | kind: not verified
[Shaders] The full HDR stacked-exposure panoramas, with the front-panel auto-eye balance and all Phong layers, are not the panoramas now baked (U8, low settings). Stacked linear exposures for pose/light branches are not retained as replayable linear records. | source: CF > 3 item 1, 4, 7 | kind: not started
[Shaders] Avatar-only inpainting into pre-baked panoramas with base depth and isolated avatar colour/coverage/depth/shadow layers. Archived panoramas have only colour, no stored depth or per-take geometry for composition; per-avatar lens preservation through mode switching; depth-correct dynamic overlay. | source: CF > 3 item 5; ER-1797906673 > Findings | kind: not started
[Shaders] Browser shader: WebGPU ray path has a compiler shortfall (the WASM candidate path is available). The albedo-only qualification only; full lighting/HDR/panorama parity not proven. | source: CF > Dec 21 later direction; ER-1797906673 > browser GPU qualification | kind: not verified
[Shaders] Heavens clock: the lay does not wire a running HouseClock into either Heavens clock input. The authored environment time control is not built. The explicit ClockSample REST path exists. Native cache generation baseline across fresh lays not integrated. | source: ER-1797906673 > Findings and next steps | kind: not started
[Shaders] Library-owned persistent GPU scratch, cloning to other GPUs, measured choice of 3060 vs 1660, tiling across GPUs and "three GPU workers" not verified. Direct library-resident GL geometry binding unfinished. | source: CF > 4; CS > 3 | kind: started not finished
[Shaders] Moving frames under full HDR record take many wall seconds per frame; live responsiveness during concurrent baking median gap 155 ms. | source: CF > 9 (19:27 receipt) | kind: defect
[Shaders] Direct web/native Phong archive: `phong-library-program-eligibility.patch` was applied (CF > 17:44). Older unreapplied item. | source: CF > 4 | kind: not verified
[Shaders] Capture framing for HDR stills (separate still raster has no direct-view mirror and falls back to its default eye) unresolved. | source: ER-1797802261 > Deferred still scene | kind: defect
[Shaders] Reticle: native blue hover state needs user play verification. | source: CF > 21:12–21:16 | kind: not verified
[Shaders] "Sustained walking/profile, allocator and leases after fresh integration." Not done. | source: CF > 4 | kind: not verified

## Lab, grounds, power, machines
[Lab] Freight lift: verify package cuts the ground slab, riders move with the car, both directions, keyed buttons, safe shaft clearance. Play the full machine-powered route. Teach the pather button-operated openings and elevator waiting (CS marks OPEN). Never played end to end (D5). | source: CS > 3 / D5; CF > 7 | kind: not verified
[Lab] Pump demand to the building service: feeding the measured lift motor load back is open. | source: ER-1797802261 > Freight lift | kind: not started
[Lab] Ladder sunk into wall; lab table blocks the rear. Only verify. | source: CS > 3 / CF > 7 | kind: not verified
[Lab] Clinical Lab task light: readability of rear machine labels was never confirmed (D1). | source: CS > 3 / D1; CF > 20:37 | kind: not verified
[Lab] Plant stair door leaf removed, riser out of the aisle, floor gaps (D2). Visual check not done. | source: CS > 3 / D2 | kind: not verified
[Lab] Service-bay front doorway as room 40 / portal 48 (D3). Check the current canvas includes it. | source: CS > 3 / D3 | kind: not verified
[Lab] Garage reloader visible, pistol pickup, equip and reload never played (D6). | source: CS > 3 / D6 | kind: not verified
[Lab] Generator room too dim; light inclusion stutter; shadow layer inspection; generator machine physically accessible. | source: CF > 7 | kind: not started
[Lab] Sodium and lamps: lamps deciding from the average illumination at their own position on a slow cycle (local sensor LOS instead of sky/cloud approximation); flood lamps and decorative lighting; machine-specific emitter profiles. | source: CF > 7 / CS > 3 | kind: not started
[Lab] Light machine owning the catalogue of emissive material/filament profiles and feeding all lights by invisible edges so house power shows in every filament. Large design job. | source: CF > 7 / CS > 3 | kind: not started
[Lab] Lab lay (outer `fa96309`) needs the owner's OK for a full lay. | source: H > Dec 23, evening (Owner's order) | kind: owner decision
[Lab] Solid soil outside the map. Not started. | source: H > Dec 23, evening | kind: not started
[Lab] Rear power switches as a fabricated power card with HAL's off. Not started. | source: H > Dec 23, evening | kind: not started
[Lab] Dyno desk on Engine Sim's dyno. Not started. Session `grounds-power-dyno` is running (soil, power card, HAL switch, dyno desk). | source: H > Dec 23, evening / 2026-12-24 midday | kind: started not finished
[Lab] Combat: projectile flight is not integrated. The preparation compiler is blocked (linked forwarded aggregate-return output mapping; `prepare_impact_geometry_columns`). The trigger marker `map_projectile_trigger` is intentionally absent. No shot consumption is enabled. No proven working weapon. | source: CF > 07:24 / 2026-12-22 08:33; CS > 3 / 5; ER-1797905648 > Exact posed ray | kind: started not finished
[Lab] Combat: wounds into the circulation (law compiled, board laid, roster health in); native volume/pressure/holes/actor-state integration "ongoing". No clinical anatomy calibration. Lethality/unconsciousness depends on projectiles. | source: CF > 07:48 / CS > 3 | kind: started not finished
[Lab] Combat: only five explicit ballistic material profiles exist (cast-iron, pressed-steel, steel-pipe, steel-plate, steel-shaft). Uncharacterized materials stay blocked. Engine Sim terminal toughness, ricochet angle and shell-wall values are not in the Material Library. | source: ER-1797905648 > Authored avatar impact / Exact posed ray | kind: not finished
[Lab] NN avatars (5 on a rack, moving and learning, live): learning avoidance and firing at range depends on projectiles. Observations for health, energy, lighting, cover, portal data are neutral features. Same-room positions used for targets, not a line-of-sight query. They do not autonomously seek items. Pending training transitions are runtime adapter state; save/resume semantics unverified. The user wants a CPU-capable learning chip, not a scripted actor. NN controls must enter the same physical console connections. | source: ER-1797905648 > Native avatar policy and reward / Optional native actor reward; CF > 6 | kind: started not finished
[Lab] The projector row, avatar body slots (31 `map_avatar_pose`), and avatars seen by each other (web and SDL on the map) need authored per-slot resources, self exclusion and dynamic view overlays. | source: CF > 20:11 / 20:59 / 21:12 | kind: started not finished
[Lab] HAL: model inference never launched. Actual model selection service not launched. The automatic reviewer rejected the credential-file launch environment (twice). HAL's model lifecycle through the system/exec boundary and native control wiring pending. | source: CF > 6 HAL / 23:16, 23:33; CS > 3 / 5; AV > HAL model service | kind: not started
[Lab] The `llama-server` (PID 37600): should it stay up given RAM was about 2.9 GB free? Question to the owner. May be moot (a separate Llama service remains running; the Gemma scheduled task is disabled by the owner). | source: CS > 6 question 3 / H > Dec 23, evening | kind: owner decision
[Lab] Shared editable dt window through the Turing dt system: concurrent editable actor drafts, switching between provisional exposures, resolving results as they lock, registering per-player controls and geometry as managed columns. Not done. | source: CF > 5 / CS > 5 | kind: not started
[Lab] Game I/O console (`game_io_parts.py`, `game_platformer.cpp`) is not laid, has no native dt exposure memory owner and randomizes its own order. Wire to office clock `HouseClockOrder` when the dt owner decides. `walk_collide` not registered as actor-selectable managed columns. | source: CF > 5; AV > Playback and time | kind: not started
[Lab] Multi-player playback state machine, learning-machine installation and training plumbing "outstanding until entries and FIFO contracts are installed and tested" (AV). Many later done. May be done: see CF > 07:48. | source: AV > Avatar playback (end) | kind: not verified
[Lab] Stock and failure: end-to-end manufactured fragments as actual inventory/geometry/pickup identity with condition surviving reload/save. Verify `inventory_poses` dynamic item count, `output_released` gate and geometry delta (no fake objects in the web shell). Live pickup after a lay never played. | source: CF > 7; ER-1797800691 > Live inventory pickup | kind: not verified
[Lab] Upstream cutter stock lane selection is static. Brake and output now take a selected heat, but the cutter still assumes one configured heat. A general transfer from purchased stock to the machine remains open. Stock withdrawal contract; unit conversion for spools consumed by length; identity-preserving remaining stock and offcuts; lot-aware custody in native fabricator counters. | source: ER-1797905648 > Verified source repairs / Selected heat; ER-1797800847 > Remaining work; ER-1797802261 > Installed house | kind: not started
[Lab] Known open stock problems from the survey: missing opening lots (`engine-castings-1`, `fibre-stock-1`, `mv-line-stock-1`, `pipe-and-wire-stock-1`, `site-stock-1`, `wire-spool-2`); M19 lamination sheet and class H magnet wire have no starting heats; the programmer's packaged blank IC filed against a wafer lot; the board blank 230 x 160 mm vs the FR-4 form 100 x 160 mm; woodshop 2x12 and 4x4 boards not sold; the eight property slots multiplexed; specification limits vs measured statistics. Some may be done: see ER-1797800847 (forms and heats done). | source: SURVEY > 1 and 2; ER-1797800847 > Remaining work | kind: not started
[Lab] Investment list from the survey (etcher/assembler wear, harness winder/crimper, printer, lathe/CNC/engine stations, cold saw/welder, coil winder, woodshop, hand tools, programmer/instruments, office printer, installed parts and coatings). Recommended initial verification: cutter, brake, inspection bench, then one PCB and harness job, with two certified lots producing different repeatable results. Not done. | source: SURVEY > 3 and 5; CF > 7 | kind: not started
[Lab] Stock purchases of exact grade/form/heat/batch with deterministic realized defects; real inspection and rework, scrap custody, lots, tolerances; do not re-roll defects per query or frame. Whole-house interaction not established. | source: CF > 7 | kind: not verified
[Lab] Cutter laser/spindle models (penetration, kerf, tool wear), etching, drills, solder, crimp, etc. Not built. Defective piece must still be usable, repairable or recyclable. | source: SURVEY > 3 | kind: not started
[Lab] Old house work pending: office terminal cabled to the tensor library's order connectors; Engine Sim part masses from the material library; per-triangle-group materials; part marks and stock identity; ring/power/BIOS cards as real boards; racks from stock; deposit/build of the planned CAT plant and generator; audio; CNC three-phase feed; old-shell port leftovers. | source: CF > 7; C20 > 6; H20 > path forward 6 | kind: not started
[Lab] Three antennas: radio mast, A/V dish and data dish are in source (`woodshop-broadcast-playback-nodus.patch`); the physical dishes' end-to-end operation is partly verified. May be done: see CF > 19:09. | source: AV > Communications in the woodshop / CS > 3 | kind: not verified
[Lab] The brake `sheet/cracked-blank` dynamic fragment mesh presentation connection. May be done: see ER-1797800691 and `fbf6594`. | source: ER-1797798536 | kind: not verified
[Lab] The old packaged front and rear cutter grips share a common tray centre. They need separate physical grips so both parts can be selected unambiguously. | source: ER-1797800691 > Sheet machine controls and timing | kind: not started
[Lab] The printer's unprepared custom slot is inhibited until a distinct loading service can supply a job. Not built. | source: ER-1797800691 > Sheet machine controls | kind: not started
[Lab] Live assembly and hotbar controls and walker collider movement for inventory "still need their own graph-side connections". | source: ER-1797800691 > Sheet machine controls | kind: not started
[Lab] Pather: continuous spline of control states with event knots for door interactions, button waits and level changes (owner asked; not built). Route follower still consumes waypoints. | source: ER-1797802261 > Stair, camera sequence… | kind: not started
[Lab] Moved furniture and pose-dependent obstacles: live backup FIFO (`d705d4d`) is source only, not verified live. | source: CS > 3 / CF > 2026-12-22 08:33 | kind: not verified
[Lab] Pather route cache baked for weather and time, updated only on push. The "only update when pushed" policy is not done. | source: CS > 3 | kind: not started
[Lab] Pather signs: top-k weighted by visit frequency, toggleable. Button-operated portals (keyed freight lift) in the same pather graph. | source: CF > 3 item 2 | kind: not started

## Tensor library and Turing/Python
[Tensor/Turing] Full FluxSpring step is not compiled to usable CPU/GPU products. Whole-row isolated local SSA reached zero shortfalls but "the later owned-consumer gate still refuses unresolved region54 output201". No production spring claim. Then test two graph sizes against a force-free reference, then the in-game graph map on a powered timed board. | source: CF > 07:24 / 2026-12-22 07:24; COMP20 > compiler; ER-1797803592 | kind: started not finished
[Tensor/Turing] Projectile preparation compiler: `impact_direction_after` aggregate return (three scalar Ret leaves) refused. The isolated candidate diff (v1-v9) reached final concordance but LLVM refuses private sequence capacities, so there is no native DLL or numerical parity. All candidates isolated and unmerged. The uncommitted ~790-line worktree `C:/Users/alber/.codex/worktrees/native-ray-cross-diagnostic/turing` (detached at `d5e9753d2`) must not be reset, deleted or committed. | source: CS > 1 / 5; ER-1797905648 > Exact posed ray and native projectile terminal continuation | kind: started not finished
[Tensor/Turing] Computed metadata fold disagrees with result accounting (`ssa_aggregate_abi.py`, `project_metadata_passthrough`) when two regions pass one input through. Open. | source: COMP20 > The compiler work | kind: defect
[Tensor/Turing] Unary deferral and unary-fix candidates in `C:/Users/alber/.codex/worktrees/runtime-sized-gather-scatter/turing` are preserved and unverified; apply-check passed only. The `artifacts/flux-spring-runtime-20261221/` logs are to be kept. | source: CF > 8; ER-1797905648 > Reduced activation diagnostic | kind: not verified
[Tensor/Turing] The older Turing branch `compiler/runtime-sized-gather-scatter` (`7f8b6ff00`) was resumed on `main` (`4938e4cf1`), and gather/scatter work landed. Do not claim a pass from isolated snippets. | source: COMP20 / ER-1797803592 > Next Steps | kind: not verified
[Tensor/Turing] Native scalar ray: exact posed ray product is certified, but the Engine Sim `prepare_impact_geometry_columns` product is not. The terminal fixtures used controlled tokens, so there is no integrated live shot. | source: ER-1797905648 > Exact posed ray (end) | kind: started not finished
[Tensor/Turing] Fixed-width `np.cross` / einsum are settled (`7ef239ddc`). `cross` `REGION_DTYPE_PRESERVING_OPS` candidate in the diagnostic worktree must not be merged. | source: ER-1797905648 > New canonical / Exact posed ray | kind: not verified
[Tensor/Turing] Reward product native parity ran. The live reward-to-carrier training on the laid house ran (07:48). The live NN training save/resume semantics are unverified. | source: ER-1797905648 > Optional native actor reward | kind: not verified
[Tensor/Turing] The Turing `src/common/dt_system`: "no replacement scheduling or snapshot facility in Nodus." Extend for concurrent actors. Turing's broad managed-runtime suite was stopped after a long wait on a pre-existing long test. Three existing LLVM lane schedule/nested tests refuse fixtures (their `Piece` lacked `instantiate`). | source: CF > 5 | kind: test failing
[Tensor/Turing] The Turing `.venv` lacked `yaml`; the service interpreter (`C:/dev/Powershell/srv/python/python.exe`) was used instead. Not fixed. | source: CF > 5 | kind: defect
[Tensor/Turing] The static-linked Python callouts and `chip-rows-turing` are the owner's Python-lane items. | source: H > 2026-12-24 morning | kind: owner decision
[Tensor/Turing] The `fft_cffi.dll` build in `fftfree` is older than the radio row needs. | source: H > Dec 23, live rows | kind: defect
[Tensor/Turing] Turing hazard receipt `turing/docs/hazards/20261220T215228Z_main.md` holds the owner command for the full FluxSpring lower and "remains owner-launched". | source: ER-1797803592 / ER-1797802261 | kind: not started

## Tests
[Tests] Six tests in `tests/test_house_remote_transport.py` fail since token admission was removed (`6b18e72`); they expect 401 or pass a token argument. Failing before this session too. Update them to match? | source: CS > F Open problems 3 / H > 3 decision 5 | kind: test failing
[Tests] `video_routing_test` fails at line 83 (no PhongWorkState after the second request). It fails the same with the board files from before the merge. | source: H > 2026-12-24, midday | kind: test failing
[Tests] Missing: Free clock 1 and own-period; policy setter across and within nested canvases; saving and loading `MODULE_FREE_CLOCK`. | source: H > 4. Next work 5 | kind: not started
[Tests] Tests through the canvas hook (`run_kit_hook`) for gateway kit requests. | source: H > 2026-12-24, later morning | kind: not started
[Tests] Oracle: `kit_test` and `fuse_test` not rerun after `e8a8b5e` and `ea62327`. | source: H > 2026-12-23 late | kind: not verified
[Tests] `row_travel_test` failed once in a full run (in-process worker could not build `chain_odd`; reason not kept). | source: H > Dec 23, night | kind: not verified
[Tests] Not run (RAM): `9ac3c5f` browser-order traversal tests; expanded real certified carrier test; `projectile_rows_test` and other updates. Several later "passed" lines exist. May be done. | source: ER-1797906673 > browser roles; ER-1797905648 | kind: not verified
[Tests] Tests named as unrun after the Dec 21 changes: `remote_session_test` ("still needs running"; later passed), `ebdfea9` pather fixture ("not compiled yet"; later passed `46fe7e0`). May be done. | source: CF > 2 / 20:00-22:00 | kind: not verified
[Tests] Native actor tests for the newest admission changes (`c85784d`, `ebb12ee`) "still need compilation". | source: CF > 20:59 subsequent source | kind: not verified
[Tests] The full broad managed-runtime/schedule suite for Turing dt was not completed. | source: CF > 5 | kind: test failing
[Tests] The `native parity` for `avatar_game_reward` and exact Engine Sim ray: later passed. Exact reward DLL parity done. | source: CF > 21:43 / ER-1797905648 | kind: not verified
[Tests] The compiler test `canonical-flux-activation` repro: failed in 49.11 s with seven final concordance findings (unary derived count). Candidate fix unverified. | source: ER-1797905648 > Reduced activation diagnostic | kind: test failing
[Tests] The lay-time `builder` path for the policy port compiled and "never run in a lay". | source: H > 2. What was done today | kind: not verified
[Tests] Real-world HTTP: external reachability of the public address from outside the network was unverified on Dec 21. | source: ER-1797802261 > Remote decision recording (end) | kind: not verified

## Disk and housekeeping
[Disk] Free disk on C: was 4.0 GB at 17:25 on Dec 22 (1.7 GB at 17:10; the pagefile is 34 GB). Watch free disk; restarting closes the geometry stream. | source: H > 1. State right now | kind: not finished
[Disk] Old canvases (`browser-live-session`, `direct-live`, `rolling`, `rolling2`, `studio-house`, `studio-house-rolling-native.canvas`, about 90 MB each plus `.modules`) wait for the owner's word to delete. Also `studio-house-memory-head-native` and older head canvases, `studio-house-buds-head-native` (rollback). | source: H > 3 decision 6 / Dec 23 kits | kind: owner decision
[Disk] `studio-game/artifacts/obsolete-dec21-cleanup.csv` (3,729 files, about 4.69 GiB) was partly handled by reversible NTFS compression. The deletion part: "C1 cleanup is done (owner approved)" per CS > A. The exact remaining set is not listed. | source: CF > 18:17, 18:27; CS > A | kind: not verified
[Disk] Superseded packages (`studio-game/lit-*-house`, six of 0.5-0.7 GB) and `sodium-house`, `lit-actor-house`: which can go is not listed as decided. | source: CS > C1 | kind: owner decision
[Disk] The `.modules` and `module_library/bin` row builds (hashed) can go only together with the canvases that used them. Not decided. | source: CS > C1 (implied by CF) | kind: owner decision
[Disk] Windows page file growth consumed disk; compressed logs saved about 1.9 GiB; NTFS compression reclaimed 2.48 GiB and 0.54 GiB. Compression is reversible and costs CPU on read. | source: CF > 18:17, 18:27, 20:19 | kind: not finished
[Disk] The experience report and handoff must be committed (nothing pushed). Standing rule: write an experience report at the end of each session (C3) and write the 08:33-11:11 summary into the full report (C2). May be done: the handoff contains it. | source: CS > 4 C2 / C3 | kind: not started
[Disk] Do not delete VCR takes, certified products, or the live canvas. Deletion needs the owner's OK in chat; the automatic reviewer rejected deletions. | source: CS > 0 | kind: owner decision
[Disk] Geometry log is off by default (geometry is held in memory by the data dish). Section 4 item 1 is done. But the readers (object clicks in recorded views, archive replay and refinement, volunteer browser preview, projectile poses) were not re-checked against the memory-only path. May be done: see "December 23, evening". | source: H > 3 decision 1 / 4 item 1 | kind: not verified
[Disk] The 2 GiB geometry-log cap never trimmed the open stream (rolled only on a new keyframe, once per house run), and VCR 1 GiB rolling (`8ec2435`). Both superseded by the off-by-default change. | source: H > 3 decision 1 | kind: not verified
[Disk] "Helper scripts" in `studio-game/tools-2026-12-22/` are ignored by Git; `restart-all.ps1` is the only restart path. Keep. | source: H > Later the same evening | kind: not finished
[Disk] The scratchpad copy of the clean canvas (a reboot clears it). | source: H > 2026-12-23 late | kind: not finished

## Owner decisions waiting
[Owner] Geometry-log lifetime direction (how long a recording's geometry must stay readable). May be done: see "December 23, evening" (log off by default). | source: H > 3 decision 1 | kind: owner decision
[Owner] Departed players: remove on leave, spread the spawn, or keep as is? Now pressing because the map holds 32 places. | source: H > 3 decision 2 / Night | kind: owner decision
[Owner] Live-mode opening view: change the spawn direction or position, or leave it? | source: H > 3 decision 3 | kind: owner decision
[Owner] Free mode: is it worth choosing port settings per machine, and who decides them? | source: H > 3 decision 4 | kind: owner decision
[Owner] Update the six gateway tests to match removed tokens? | source: H > 3 decision 5 | kind: owner decision
[Owner] Which old canvases may be deleted? | source: H > 3 decision 6 | kind: owner decision
[Owner] Push? Nothing is pushed in any repository. | source: H > 3 decision 7 | kind: owner decision
[Owner] Public socket limits for `/api/live/ws`: add them? | source: H > 3 decision 8 | kind: owner decision
[Owner] Clear cache / per-traversal delete: hide from the catalogue or remove files? | source: CS > 6 question 1 | kind: owner decision
[Owner] Compression for frames (head on another machine only). | source: H > Dec 23: live rows | kind: owner decision
[Owner] Interpreted Python rows on Oracle: ship Python, compile with Turing, or leave dead. | source: H > 2026-12-24, later morning | kind: owner decision
[Owner] Python-callout lane (which of seven). | source: H > 2026-12-24 morning | kind: owner decision
[Owner] Fast base-case shader order: lamp light per vertex first, or screens first. | source: H > 2026-12-24 morning | kind: owner decision
[Owner] A re-lay is needed for SHADER/LAYERS/MARKS knobs (full lay; owner's OK). | source: H > 2026-12-24, midday | kind: owner decision
[Owner] Full lay for the lab (`fa96309`) needs the OK. | source: H > Dec 23, evening | kind: owner decision
[Owner] Join the real `nodus-messenger` (new products folder, `instances.json`, full service restart). | source: H > Dec 23, later: joined instances | kind: owner decision
[Owner] Site broker peer grant (47702) and restart. | source: H > Dec 23, afternoon | kind: owner decision
[Owner] Modal (costs money; keys; anything left running). | source: H > Dec 23, afternoon / 2026-12-24, midday | kind: owner decision
[Owner] Option B / further "super-canvas" steps when the owner says so (B is built; the end goal of Oracle and Modal workers with GPU-to-CPU kernels continues). | source: H > Dec 23, later: joined instances | kind: owner decision
[Owner] Whether a table visited less often is acceptable in the solver (the owner says it need not matter, but the solver still refuses). | source: H > Night | kind: owner decision
[Owner] Whether to keep `llama-server` (PID 37600) up given RAM. May be moot. | source: CS > 6 question 3 | kind: owner decision
[Owner] Whether HAL model inference may be launched (credential-file launch was rejected by the automatic reviewer). | source: CF > 23:33; CS > 5 | kind: owner decision
[Owner] The owner's order for what is next: fuse from the live graph; tensor library quality levels; Play's head drawing for itself with anticipators; exhaustive paths into finite views; lab lay; solid soil; rear power switches/HAL off; dyno desk. | source: H > Dec 23, evening | kind: not started

## Could not tell
- Geometry-log lifetime: H > "3. Decisions" item 1 and "4. Next work" item 1 call it urgent and unbuilt, but H > "December 23, evening" says "Geometry log: off by default now; geometry is kept in memory by the data dish. Section 4 item 1 is done." Whether the readers (object clicks, archive refinement, browser preview, projectile poses) still work without the on-disk log is not stated.
- Token admission: CS > A says tokens were removed by owner order. CF (Dec 22 07:24 and 23:14) says the public `/mcp/hal` returns 401. H (Dec 22) says the public route is open. The final state of the HAL and admin endpoints is not recorded.
- Oracle's worker branch: H > "later morning" says it runs branch `clear-demo` and must be put back on `nogodsnomasters`. H > "midday" says it runs `1a804a5` (restarted 16:41 UTC) without naming the branch.
- Oracle leaving both pages after the first failed plant: H > "2026-12-24 early" lists the cause as not found. H > "midday" gives a link-restart cause (keyed UDP hello and broker pairing) that may be the same fault, but it does not say so.
- Whether kits can be made on the live house: H > "December 23, late night" says none can. H > "2026-12-23 late: a real kit" says the Avatar Projector kit is handed over. H > "2026-12-24 midday" says the whole House kit is laid on Oracle and not handed over.
- Fusing boards: H > "2026-12-24 early" calls "fusing a whole board" researched and not built. H > "2026-12-24 morning" says boards fuse (`6d79490`), with no time gain.
- `row_cannot` "holds a canvas" fault: listed as a fault to fix in H > "late night, later". It is not stated as fixed. H > "2026-12-23 late" says a table holding a canvas is carried, not fused.
- Free mode: CS > F (E7) and H (3 decision 4) call Free mode not usable. H > "Night" keeps three tables Free every 2184 us on the live house with measured gain.
- Geometry filter chip, HDR scheme and old-shell boot settings: C20 and COMP20 list them as open on Dec 20. No later section says they were done or still open.
- The `llama-server`: CS > 1 says it is running. CF says Gemma must not be stopped. H > "Dec 23, evening" says the `SpeakToMe gemma` scheduled task was disabled by the owner and the house fell to 2-7 ticks a second with it on. Whether the hosted Llama and Gemma are running now is not stated.
