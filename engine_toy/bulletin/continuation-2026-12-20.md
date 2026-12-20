# Continuation report, 2026-12-20: the house as a Nodus canvas, and the video chain

For the next agent picking up the Studio game work (Marble Studio, the house, its machines). Written by the
session that converted the house into one saved Nodus canvas. Read all of it before touching anything; the owner
has been explicit and repeatedly frustrated about the points in "Rules" below.

## 1. Where things stand in one paragraph

The house is no longer built by the game shell. `nodus_house_build` lays it once with Nodus's own building calls
and saves it as one canvas (`studio-game/house/studio-house.canvas`); the shell loads that canvas, calls
`nodus_headless_run_start` once, and from then on only bridges ports (input, window size, clock, GPU name in;
frames out). The canvas runs itself. **No frame has yet reached the window** (`shell.display`): the window is black.
Four breaks in the video chain were found and fixed in the order the data travels (section 4); the last two fixes
are committed and pushed but **not yet verified**, because the house was still being re-laid with them when this
report was written.

## 2. Rules the owner holds (not optional)

- **The shell is only a system-access proxy.** It puts input on ports, takes frames off ports, presents them. It
  never steps the graph, never waits on a reply, never builds or configures house machines. All game logic is in
  Nodus rows/tables/canvases. See `C:\dev\Powershell\AGENTS.md` (top section) and `bulletin/shell-off-the-clock.md`.
- **Never drive the graph as a subroutine** (`nodus_headless_step` / run-to-quiescence inside your own function).
  The headless check below uses `nodus_headless_run_start` and only reads/writes ports.
- **Nodus GUI ≠ game GUI.** Name which one every time.
- **No programming without representation:** every programmed row is a chip on a board that has a power board and a
  timing card; a chip directly in a machine must make the machine do nothing. Rows never go ahead of a board's
  power board. (`nodus_house_build` reports unrepresented rows; it only reports.)
- **Use the existing system as spelled.** Do not invent vocabulary ("token", "desk", "system ports" were all
  rejected). A canvas port is a canvas port. "Tick" is Nodus's clock only.
- **The owner does all restarts and launches the game.** Do not launch `studio_shell`. The headless check
  (`nodus_house_load --run=N`) is allowed.
- No Turing compiles/lowering outside the efficiency thread; the Play.ps1 export/package/lay pipeline is allowed.
  Never run `python_row_workflow_test`. Builds needed for repair are approved.
- Reply to the owner's mid-work messages first; be terse; finish work instead of listing what is left and asking.

## 3. Repositories, paths, pipeline

| What | Where | Branch |
|---|---|---|
| Nodus (runtime, rows, builder, check tool) | `C:\dev\Powershell\nodus` | `nogodsnomasters`, pushed `e554227` |
| House design (Python export: engine_toy) | `C:\dev\Powershell` (outer repo) | `nogodsnomasters`, pushed `f79fa89` |
| Turing (packaging: `src/compiler/machine_studio_property_target.py`; shell source `src/compiler/machine_desktop_runtime/studio_shell.cpp`) | `C:\dev\Powershell\turing` | `main`, pushed `811dc1864` |
| Build worktrees the game reads | `repo-cache/power-room-scene-followup` (engine_toy), `repo-cache/turing-studio-property` (Turing) | both fast-forwarded to the default branches and pushed |

Pipeline: `C:\dev\Powershell\studio-game\Play.ps1 -Build -NewHouse -Verify` (about 15-20 min):
host build (studio_shell, nodus_headless, nodus_house_build, nodus_house_load, nodus_still_save; 1-2 min) →
export (engine_toy `studio_property.py`, ~4 min) → package (~3 min; reused while its sources are unchanged) →
lay (`nodus_house_build`, compiles row plugins, ~10 min; resumable from its checkpoint) → verify (load, ~15 s).
A change only to code compiled into `nodus_headless` (scheduler, tensor library) needs only the host build.
Logs: `studio-game/logs/` (`house-build.log`, `play-*.std*.log`). The house canvas lives in `studio-game/house/`
with `exec-rows.txt` and `stills/`, not under `current/game`.

### The headless check (use this, do not launch the game)

`nodus_house_load <canvas> --run=<seconds>` runs the canvas on its own clock exactly as the shell does, publishes a
1280x720 window, clock, GPU name and input (W held, mouse captured in the second half), counts frames on
`shell.display`, and reports: Phong work counters, fault ports, edges still holding packets (`backlog`), and for
tables whose name contains a `HOUSE_RUN_WATCH` substring their run count, time, settings, rows and
`HOUSE_RUN_FIELDS` values. Exit code 1 when no frame arrived. PowerShell:

```powershell
cd C:\dev\Powershell\studio-game
$h='C:\dev\Powershell\studio-game\house'
$env:NODUS_EXEC_ROWS="$h\exec-rows.txt"; $env:NODUS_EXEC_CORE_ROOTS=$h; $env:NODUS_EXEC_WORK_ROOTS="$h\stills"
$env:PYTHONPATH='C:\dev\Powershell\repo-cache\power-room-scene-followup\engine_toy;C:\dev\Powershell\repo-cache\turing-studio-property;C:\dev\Powershell\pcb;C:\dev\Powershell\spectral-analyzer;C:\dev\Powershell\speaktome'
$env:PYTHONHOME=(& C:\Users\alber\AppData\Local\Programs\Python\Python311\python.exe -c "import sys;print(sys.base_prefix)")
$env:HOUSE_RUN_WATCH='tensor_library,gpu_worker_0'
.\build\Release\nodus_house_load.exe "$h\studio-house.canvas" --run=30 > run.log 2> run.err
```

Run at least 20-30 s: the first seconds are often nearly idle (one 8 s run had only 39 content steps).

## 4. The video chain, stage by stage (present state)

Data travels top to bottom. "Verified" means seen in a check run.

1. **Shell → canvas ports.** `studio_shell.cpp` publishes `NodusShellInput`, `NodusShellDisplayInfo`,
   `NodusShellClock`, `NodusShellGpu` (adapter = `glGetString(GL_RENDERER)`, once) on the shell contract ports and
   consumes 8-byte tensor handles (U8 rank 3 RGBA) from `shell.display`. Working.
2. **Player Camera** (`resident_rack/camera`, `module_library/source/tools/house/camera_rack.cpp`). Plans views only
   when display is live, the walker is present and the lens field of view > 0. The lens used to arrive as a boot
   order from the old shell, which no longer exists, so it never planned. **Fixed (2299310): the lens is in the
   camera's saved setup** (62°, 289 lamps, plans the video matrix's feeds), filled by the builder from the scene.
   Verified: camera table shows fov 62, aspect 1.778. Sends views (pin 3) and the frame order (pin 18) to the Phong
   board; its filtered answers go to the raster (camera 20-22 → raster 30-32). Note: its plan step returns early
   until the Geometry Filter answers; that gates light passes and visibility, not view sending.
3. **Phong board** (`compute_rack/phong-renderer`, `phong_board.cpp`). Resolves the device from `shell.gpu` by name;
   the builder lays every GPU worker unnamed, so nothing matched and the row threw silently. **Fixed (2299310): the
   adapter binds the first unnamed worker.** Verified: it issues draws (counter `phong issued 2`). It sends library
   request packets (U8, 12-word header) and draw tickets (U64[7]: card, address, 1, generation, 0, target = device+1,
   program = phong_program + job) toward the tensor library, and mirrors packets to the raster's port 5. Its work
   counters are published on `phong_work_state` (issued, generation, finished, failures, last status).
4. **Tensor library** (`compute_rack/tensor_library`, `module_library/source/tools/tensor_state_library.cpp`,
   compiled into `nodus_headless`). Was wired on its Input row, contact 0. An Input row takes one packet per contact
   per pass; the Phong board sends several per pass, so the edge stayed full (measured: unread 4 every pass, one
   taken per pass) and the two draw tickets never got through. **Fixed (e554227, unverified): the builder names the
   library's order ports (`order_0`..) and wires Phong → `order_0`, Light → `order_2`**; order ports are drained
   completely every pass (that design is commit 366a9fe, 2026-12-18; the builder had never used it). The library's
   Input contacts 0 and 2 are now unwired. The library fills slots of a U64[8,10] batch borrowed from the Tensor
   mint (row port 0, "blank") and publishes it on `gpu_0_work`.
5. **GPU worker 0 board** (`compute_rack/gpu_worker_0`). Before e554227 the board was Input | shader jobs | raster |
   Output with nothing that unpacks a batch: a shader job took the batch as a bad ticket. **Fixed (e554227,
   unverified):** laid as `volunteer_cycle_test` and the old shell laid it: each job (spring/ray shader jobs, the
   Phong raster) sits in a `gpu_work_row` (`module_library/source/tools/gpu_work_row.cpp`) for device 0 and its
   programs. The work row can now be saved in a canvas (keeps its job's catalogue id, library, settings, target,
   program range, capacity). A job with row ports (the raster, 41 ports) shows them as the work row's and runs in
   the table's own pass with them; other jobs run on the work row's thread. Builder cables that name
   `.phong_raster:` reach its work row through `HouseBuild::job_rows`. Receipts go back in the batch to the library's
   `completed` contact.
6. **Phong raster** (`module_library/source/tools/house/phong_raster.cpp`). Takes ticket [card, address, n, work id],
   opens its own WGL context, draws frame/slime/image, returns a 9-word receipt; frames leave on row ports 0-3
   (player, studio, map, slime video). **Never reached yet**: no ticket has arrived so far. Unknown whether its GL
   context opens cleanly on a scheduler thread; watch stderr for `[phong_raster]` and `[row fault]`.
7. **Video mixer / Video matrix board** → `window_video` → wire → **Antenna Driver transmitter**
   (`tools/house_build/build_offices.cpp` ~895-937) → `shell.display`. Laid; never carried a frame.
   The bulletin `woodshop-broadcast.md` says the window's video wire should end at the A/V satellite dish on the
   woodshed roof (and an internet dish beside it), with the antenna becoming in-game wireless A/V broadcast. **Not
   built**; the owner asked for it after frames work ("not tv but video signal").

**First thing to do:** when the re-lay with e554227 finishes (check `studio-game/logs/house-build.log` and that
`studio-game/house/studio-house.canvas` exists), run the check for 30 s with
`HOUSE_RUN_WATCH='tensor_library,gpu_worker_0,phong'`. Expect `phong finished` > 0 and frames on `shell.display`.
If not, follow the chain above from stage 4 downward: library backlog on `order_0`, mint → library blank port,
`gpu_0_work` edge, worker board work row, raster faults. Then tell the owner to run `Play.ps1` themselves.

Note: `studio-game/build/Release/nodus_headless.dll` was last built with temporary trace lines (gated on
`NODUS_INPUT_TRACE`, harmless when unset); the source no longer has them. The next `Play.ps1 -Build` rebuilds it.

## 5. Other measured facts

- Tables run about 30-35 Hz once warm; the first seconds are slow; stalls of 2-4 s were seen while W was held.
- The WASD crash (access violation) is fixed (2299310): the walker's vertical law runs in the packed-array law
  form (`CpuLawLayout::Kind::Arrays`). A 30 s run holding W did not crash.
- Rows that throw are now reported once per reason on stderr as `[row fault] <row>: <reason>` (2299310);
  before, the scheduler swallowed them, which is how the Phong board's refusal stayed invisible.
- Canvas ports the old shell read and nothing reads now fill up: e.g. the walk board's outputs to the server
  canvas (`#42` ports 12004/12006, 256 unread), camera canvas ports 12000/12001. They are harmless backlog but
  are old-shell leftovers to remove or connect.

## 6. Open work, in the owner's priority order

1. Frames in the window (above). The owner's top priority: "me getting into the world and seeing the performance
   of the pure bodies arrangement".
2. Old-shell boot settings still not in the canvas: the Geometry Filter's importance emitters (lamp positions and
   groups) and filter order, and attaching the Blueprint mesh to the filter. They should become saved settings.
3. The owner's survey: find every input that defaults to zero/null instead of waiting; waiting should be the
   default with an explicit per-pin opt-out (the per-port `empty` setting exists: table/zero/wait/hold/skip,
   `include/port_empty.h`). Include the silent-fault findings. Also the owner's direction: a filter (e.g. the
   Geometry Filter) is consulted only when it gives results; otherwise the direct geometry connection is used, and a
   minor fault should be an electrical failure of that machine, not a crash of everything.
4. A/V and internet satellite dishes on the woodshed roof; the window's video wire ends at the A/V dish
   (`bulletin/woodshop-broadcast.md`, `bulletin/the-heavens.md` for satellites in the sky).
5. Performance: slow start, stalls, 30-35 Hz.
6. Longer list (from earlier sessions, see the other bulletin files): office terminal cabled to the library's order
   connectors; Engine Sim part masses from the material library; per-triangle-group materials; stock lanes and
   forms, part marks, force-based tool wear; ring/power/BIOS cards as real boards; racks from stock; in-game deposit
   for planned machines (the CAT plant and generator are blue planned objects that take supplies); game audio;
   CNC three-phase feed; the freight lift ride.

## 7. Lessons from this session

- Trace the chain in data order and measure each hop with the check tool before changing anything; every break
  found today was a place where the old shell used to do something at boot.
- When something "never arrives", look for a newer mechanism the builder never adopted (order ports) and for the
  precedent in tests (`tests/volunteer_cycle_test.cpp`) before designing anything.
- Builder cables name rows by catalogue name; wrapping a row in another row breaks those names unless mapped.

## Addendum, 2026-12-20 08:40: the repairs checked on the laid house

Checked with `nodus_house_load --run=30` on the house laid with Nodus e554227 and 63001d7.

**Found and fixed: the tensor library lost its ports on load (Nodus 63001d7).** Its saved state held only its budgets.
The worker targets (`gpu_0_work`) and the order port names (`order_0`..) that the builder configures were not saved,
so a loaded house's library had no port for the Phong board's orders and none to send batches on. The e554227 wiring
was right, but loading dropped it. Saved state version 2 now carries both (version 1 still loads). Lesson: a row's
saved settings must include every port a cable names; check this whenever a builder calls a configure method that
creates ports.

**Verified working (stages 4 and 5 of section 4):**
- Phong orders are taken; the Phong→library backlog is gone.
- Batches reach GPU worker 0's work rows (IN, 3 work rows, OUT; the raster is the third).
- Draws complete: by 15 s, `phong issued 14 finished 3`.

**Still wrong:**
1. **14 library requests refused, status 1 (`Result::Invalid`).** Read from `handle()` in `tensor_state_library.cpp`,
   not traced: the likeliest cause is a Write whose size differs from the state already stored at that address
   (`desc.total_bytes != address_bytes_`). A state that changes size (poses, views, instance lists) needs Remove then
   Put, or a Write that may resize. Next step: log the refused request's op and address once, and find which Phong
   state it is.
2. **No frame on `shell.display` yet.** The video matrix board puts one frame on the mixer canvas's window port
   (backlog `Video matrix board.20267 > #2.12011`, 1 unread), and the Antenna transmitter runs, but nothing reaches
   the display. The house cable is `@<video mixer holder>.*:window_video > @<antenna>/transmitter.*:video`
   (`build_offices.cpp` ~930); the matrix's sinks leave its canvas by `port_out` (`build_compute.cpp` ~1056).
   Next step: check whether a cable laid on the holder's canvas-port contact carries what the inner table puts on that
   port (an edge in the parent from `matrix.holder`, as the TV and projector use at ~1150/1170, or a wire), and
   whether the frame is a real raster frame. Watch `video,antenna` with `HOUSE_RUN_WATCH`.
3. The Antenna receiver table runs in mode 3 at about 500,000 runs per second (14.7 M runs in 30 s, 19.5 s of
   time). That is a busy spin on a core: look at it when working on performance.

**Process note:** while a lay is running, never leave a shell's working directory inside `studio-game/house`. Play.ps1
moves that folder at the end, and a shell sitting in it makes the move fail ("in use").

## Owner's design, 2026-12-20: faults on a red wire to a smoke detector per room

A board that stops on an exception keeps its reason and goes silent (the board base in `camera_rack.cpp` catches it
and sends it only on its fault pin, which the house does not cable). The owner's design: every machine's ground and
common block carries a red fault wire, industry-standard fire-alarm cable (red jacket, solid conductor, FPLR), run
to one smoke detector per room. A faulted machine shows as that room's detector going off; the detector holds the
reason. Representation rules apply: the detector is a real machine on the room's power with its own board; the wire
is visible game wiring, not an invisible cable. To be built after frames reach the window.

## Owner's request, 2026-12-20: a time-shaded Nodus graph display, in game, as a shader

For now the house check writes it as a page (`HOUSE_RUN_GRAPH=<file.html>` on `nodus_house_load`,
`nodus/tools/house_load/graph_dump.h`): every canvas of the tree as nested boxes, a table's area the wall time spent in
it and what its rows hold, its colour its own share of one core (log scale), Free tables dashed, its edges and tree
wires drawn on hover. The owner wants it in game, drawn by a shader: a machine (a monitor on the compute rack) whose
board takes the tables' timings from Nodus and orders the map drawn as a shader job on a GPU worker, shown on a screen
in the house. Its board follows the house rules: power, timing card, chips on boards only.
