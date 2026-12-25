# Child sessions: parked, and what each has not done (2026-12-24, 15:30 local)

The six sessions the main session started are all stopped. Each can be resumed by sending it a message; none has
uncommitted work in its checkout (checked with `git status` in every checkout at 15:15), and none left anything
running, here or on Modal. The PC was restarted at 13:34, which ended their processes; that loses nothing, because a
session is resumed from its transcript.

A seventh session, for the compiler gap that blocks the engine objects, was never started: the app refused it on a
turn the owner did not begin. Its brief is in the main session's transcript (2026-12-24, "Compiler: dataclass state
and bytes words for rows").

## Where each stands

| Session | State | Its work is on | Merged into the main checkouts? | Built? |
|---|---|---|---|---|
| chip-rows-turing | stopped by the usage limit, mid-task | turing `python-rows-compiled` `618cfe89a` | no | 4 of 15 rows compile; ARM files never run |
| python-callout-link | idle, waiting for a lane to be chosen | notes only | nothing to merge | measurements only |
| tensor-levels | idle, waiting for two answers | Nodus `claude/tensor-library-levels` `cb4df9a` | no (9 commits behind) | no; syntax check only |
| fast-base-shader | idle, round 4 done | Nodus `ea41317`, spectral-analyzer `cbac23c`, turing `7f16efcf2`, workspace `10f006c`, all on `claude/phong-shader-selector` | yes, all four | yes; drawn; not on the running house |
| modal-worker | idle, joined and left cleanly | Nodus `claude/modal-worker` `13e53e0` | yes (`d50c749`) | built and tested on Modal |
| grounds-power-dyno | idle | Nodus `claude/house-next-lay` `a17e380`, workspace `c9a9035` | no | no; the Nodus C++ has never been compiled |

Things that can be lost and are worth knowing before a clean-up:
- The four compiled rows' ARM libraries and the Modal client live only in those sessions' scratch folders
  (`C:\Users\alber\AppData\Local\Temp\claude\s\...`). Both can be made again: a compile of seconds each, and
  `pip install modal`.
- The sessions' notes are in
  `C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41\`
  (5 MB). They are not in any repository. This report copies their open items; the notes themselves hold the detail.
- The checkouts under `srv/state/content/checkouts/17` hold the unmerged branches' working folders. The branches
  themselves are in each repository, so a checkout folder can be removed and opened again without losing commits.

The numbers of open items below: chip-rows-turing 45, python-callout-link 9, tensor-levels 14, fast-base-shader 34,
modal-worker 18, grounds-power-dyno 32. They were taken from the notes by a reader and not checked against the code.

## What each has not done

### chip-rows-turing: compiling Nodus's Python rows with the Turing compiler

**Where its work is:**
- Turing repository, branch `python-rows-compiled`, checkout `C:/dev/Powershell/srv/state/content/checkouts/17/turing/python-rows-compiled`.
- Commits: `625032a3e`, `eacdf422a`, `b3e4b96f7`, `bbf2ec1cd`, head `fd7f5ec60`. Not pushed, not submitted for review.
- A later repair in `src/compiler/frame_identity_book.py` is on the branch; the note gives no commit hash for it.
- Nothing was built or written in Nodus.

**Done and checked:**
- `energy_strategy.strategy` compiles. Checked against Python over 3000 ticks with 0 mismatches; the Windows library was called directly over 2000 random ticks with 0 mismatches.
- `fab_chips.printer_wifi_frame` (all three descriptors) compiles and is built for windows-amd64 and linux-arm64. The bytes one was run on this PC on four payloads.
- `fab_kpath.fraction` compiles.
- Module constants written through a builtin and declared bytes span inputs were repaired; `tests/test_python_row_scalar_ports.py` passed (6 tests).
- `tests/test_forwarded_local_bytes.py::test_direct_bytes_forwarding_executes_owned_native_result` was repaired (2 passed, run natively).

**Not done:**
- The later passes replace parts of the note's first row table (for example, the bytes, `office_printer` and `_nodus_slime_stage` rows have since been tried); the items below follow the latest pass.
- The linux-arm64 build of `energy_strategy.strategy` has not been run.
- The arm64 builds of `fab_chips.printer_wifi_frame` have not been run.
- `freight_lift_control.step` stops at `pack.oil_l`, because the result of `freight_lift_cabinet().hpu` has no class.
- Everything in `freight_lift_control.step` after that stop is still unknown.
- A dataclass method that stores into `self`, followed by a field read, is refused (`record_stored_by_call`).
- Building a dataclass that declares a bare `list`, bare `dict`, quoted annotation or `list[Record]` field is refused whole; `machines.Machine` has seven such fields.
- `fab_kpath.unpack` stops at the comprehension of array slices.
- `fab_chips.home_cycle` stops at returning its dynamic `base` list through a call.
- `fab_chips._lanes` stops in final concordance on `isinstance(x, (bytes, bytearray))` over a bytes port.
- `office_printer.print_packet` still does not compile: the bytes result of `pcb.pack` has no value at the return.
- `_nodus_slime_stage.stage` stops at "bytes snapshot before its authored return requires independent storage".
- `_nodus_dt_policy.steer` did not finish in two minutes and was stopped.
- `_nodus_dt_policy.steer` keeps a module-global `_controller` between calls, which is state outside its ports.
- `fab_chips.fabricator_pickup_row` cannot be compiled as it is (module-global job controller, its store and server).
- `_nodus_studio_sampled_visibility.sample` cannot be compiled as it is (module-global scene built from a folder on disk).
- `speaktome_bridge.exchange` cannot be compiled (it talks to a live service over HTTP).
- `generator_engine_chip.three_phase_plant` has not been tried.
- `fab_chips.sheet_cycle` has not been tried.
- `fab_chips.sheet_cutter_cycle` has not been tried.
- `fab_chips.printer_cycle` has not been tried.
- Lowering with the whole `fab_chips.py` submitted takes over two minutes; this was not diagnosed. A one-function wrapper (`python-rows-tools/piece.py --wrap`) gets around it.
- Open compiler stop `A_branch_const_then_int`: a typed port rebound to module integer constants in every branch of the entry function.
- Open compiler stop `B_compare_and_assign`: same message ("native union Phi has an incoming value without exact type evidence").
- `tests/test_dynamic_byte_tensor_view.py::test_public_octets_same_dtype_uses_proved_dynamic_sequence_view` is not repaired; the note says the test is out of date in two places and was left as is.
- Nothing else was re-run after the `frame_identity_book.py` edit.
- No corpus, fuzz or gate table run was made.
- Nothing lowers `struct.pack`, so it cannot be compiled.
- Nothing lowers `struct.iter_unpack` ("region value 11 has no settled dtype").
- Nothing lowers `np.frombuffer(..., dtype)`.
- Nothing lowers `ndarray.tobytes()`.
- `return len(request)` at the entry does not compile (the same for a NumPy span and a list span).
- A comprehension over `data = bytes(request)` does not compile.
- `b"".join(<generator of bytes>)` does not compile.
- `bytes([a & 255, ...])` does not compile.
- No row yet reaches the calling pattern for returning newly built bytes.
- Making compiled Python rows into Nodus rows is a proposal only; nothing is built.
- Gap for that: port classes are not synthesized into `program_abi.values` from the row's column list.
- Gap: compiled result types differ from port types (4 of `energy_strategy`'s 15 results), and the conversion has not been tried.
- Gap: the adapter's LLVM build (`tools/turing_row_tool_compiler.py`) has no `build_target`.
- Gap: a row that keeps state in a module global cannot be a stateless compiled entry.
- Gap: bytes ports in the adapter have not been tried.
- Gap: whole-module submitted text does not finish for large modules such as `fab_chips.py`.
- Gap: Nodus hands bytes as U8 and the compiled entry wants one int64 per byte, so the wrapper has to widen and narrow.
- Gap: a returned input shares one buffer with its output, and the wrapper has to map or copy it.

**Questions waiting on the owner:**
- `struct.pack`, `struct.iter_unpack`, `np.frombuffer` and `ndarray.tobytes` need a compiler meaning that depends on a literal format or dtype argument, which no existing entry does: how should that be designed? (No recommendation given.)
- Do Oracle's 182 row libraries already include these Python rows? (The note says this has not been asked of anyone yet; no recommendation.)

**To resume:**
- The note names no single first step.
- It says the built libraries are only in a scratch folder that a reboot can clear, so copy them out before relying on them: `C:\Users\alber\AppData\Local\Temp\claude\s\938885010598\scratchpad\build\`.
- The small bytes test programs are also scratch (`scratchpad/bytes_cases.py`). The other scripts were copied to `python-rows-tools/` beside the note.

### python-callout-link: measuring whether Python call-outs could be statically linked

**Where its work is:**
- Measurement only. No repository, branch or commit; nothing in `nodus/`, `turing/` or any running service was changed.
- All scratch files are in `C:\Users\alber\AppData\Local\Temp\claude\s\665465805327\scratchpad`.

**Done and checked:**
- Timed the Python row as it is, with a trivial row and the dt policy row, in a scratch harness on this PC.
- Built and timed dynamic and static forms of the emitted adapter on this PC; linking the interpreter in grew each node from 69 KB to 3.37 MB and was no faster per call.
- Measured that an extension module crashes under the static interpreter (`math.sqrt` exits 139).
- Listed what the dt policy row loads at start (1,399 modules, torch 1.97 s of 2.3 s).
- Read versions and file sizes of the Python libraries on Oracle (read-only listing).

**Not done:**
- No static build on the Oracle ARM host.
- No Turing lowering or compiler build; the adapter text came from calling the emitter directly.
- No frozen-module build.
- No static NumPy or torch build (no tool here; it would be a long compile).
- The row was not timed inside a running graph.
- The staging step (`discover_cpython_runtime`) has no static form today.
- Nodus's support library has no static form.
- Left alone: `_nodus_dt_policy.py` imports torch on start (2 s and 3.7 GB of DLLs for scalar arithmetic), and Oracle's system Python has neither torch nor numpy.
- Left alone: `stage_cpython_runtime` took 63 s for one `time` thunk.

**Questions waiting on the owner:**
- None asked in the note.

**To resume:**
- The note names no next step.
- Its scratch files exist only in the scratch folder above, which a restart can clear.

### tensor-levels: quality levels that a worker can strip from a job under load

**Where its work is:**
- Nodus repository, branch `claude/tensor-library-levels`, checkout `C:/dev/Powershell/srv/state/content/checkouts/17/nodus/claude__tensor-library-levels`.
- Two commits on `6b8ae75`: `e25becf` and `cb4df9a`. Not pushed, not merged, not submitted for review, not built, not run.

**Done and checked:**
- Level contract written into the library, the law worker and the records; checked only by a `g++ -fsyntax-only` pass.
- A per-program time budget that strips levels (request op 14 `Budget`), added after the owner said yes; same syntax-only check.
- New scoring rule for law workers, so an unmeasured worker no longer takes a whole burst; not run.
- Test `tests/library_levels_test.cpp` written; same syntax-only check.
- The stray branch `tensor-library-levels` was deleted (this replaces the older follow-up in the same note that says it is still registered).

**Not done:**
- The work has not been built.
- The work has not been run, including the new `library_levels_test`.
- MSVC and Linux ARM64 have not compiled it.
- The existing `law_orders` test was checked against the new rule by reading only.
- The new batch slot form (10 to 12 words, so batch workers can be told a level) is not designed in full or built.
- A batch receipt has no flag for the level that was run.
- A `level` setting on `graph_policy` Path/Table is not built (it raises `graph_policy::kVersion` and touches files the main session is editing).
- Levels that change a buffer's size or precision are not built; they need their own addresses.
- GPU, CPU and remote batch targets are scored exactly as before.
- The house build configures no law targets, so nothing on the live house uses any of this until one is cabled.
- The library's law path has never been cabled to a worker on the live house.
- An older worker build (Oracle) would have to be updated before it could share batches in the new slot form.
- Left alone: `tensor_state_library.cpp` includes `house/video_profile.h`, a house name in base Nodus code.
- Left alone: `serialize()` reads the cycle's state under `mutex_` only.

**Questions waiting on the owner:**
- Should the batch slot be widened from 10 to 12 words, so a work slot is the library's work packet as it is, plus the adapter's two words and one spare? (The session put this forward as its proposal.)
- Should `level` be added to the graph policy? (The note records that the owner thinks yes, after an explanation; not built.)

**To resume:**
- The note names no single first step. Nothing is built or run, and the batch slot form is waiting on the owner.

### fast-base-shader: a fast live shader and a cartoon shader for the game

**Where its work is:**
- Branch `claude/phong-shader-selector` in several repositories, checkouts under `C:/dev/Powershell/srv/state/content/checkouts/17/<repo>/claude__phong-shader-selector`.
- Latest hashes the note gives: spectral-analyzer `78f6cab` and `cbac23c`; nodus `c7022e0` and `ea41317`; workspace `10f006c`; turing `7f16efc`.
- The latest section says these were all merged and built by the parent session. Earlier it says nothing was pushed and no review was submitted.
- Earlier prototype files and pictures are in `live_base/` beside the note.

**Done and checked:**
- Base and cartoon live shaders, checked with `glslangValidator`, translated by Turing and drawn and timed in a browser bench.
- SHADER, LAYERS and MARKS switches on the Phong machine; the machine and rack build in Python, and the latest section says the branches were built.
- Lamp shadows under the SHADOWS switch (FULL), measured with a built test on the real package.
- Fixes to the cartoon (false far-floor lines, rim light, lamp tone, dot spacing) committed and built.
- The note contradicts itself on building: the hand-over section says nodus was not compiled or run, and the latest section says all was merged and built. The latest is used here.

**Not done:**
- Lamp shadow cost has not been measured in a running house.
- The base ceiling stays much brighter than in Studio (0.32 against 0.01).
- Weak LEDs have no shadow pictures and tint surfaces near them.
- The cheaper route for lamp shadows (per-face caster masks) was not taken.
- With a live shader drawing and FULL on, Studio's own point-light shadow pictures are still drawn and never read.
- The lamp block refills whenever the lamp mix changes, so a mix that changes every frame would refill every frame.
- The note's last "not done" list (key-lamp glow, map console monitor and roster, projector picture as lamp light, screens under a lens) is marked "now written"; it is read here as done, and no run in the house is reported for it.
- Exposure against the game's EV is untuned.
- `uShadowBias` is untuned.
- The lamp strength scale is untuned.
- Screen orientation is untuned or unchecked.
- The cartoon's sky and haze keep fixed colours at night.
- Animal marks show a seam on curved parts.
- The projector's cone edge is the picture's rectangle, without Studio's soft edge.
- The cause of the grey wall in the base shader is not proven, although three differences were changed.
- The `texstack` colour layers were not traced.
- The old Turing shell (`studio_map_machine.cpp`), which reads `PhongPanelState`, was not looked at.
- The RENDERER (SDL/LIB) switch was left as it was.
- The faceplate has not been photographed with the new switches.
- A house saved before this has the old column sizes and needs a fresh lay; the note does not say one was done.
- The note reports no package re-lay, house refresh or push for this work.
- The live shaders have not been timed in the game.
- The lamp hull wobble is not covered by the live shaders.
- Slime is not covered by the live shaders.
- The lens (depth of field) has not been applied to the cartoon shader, and whether ink goes before or after blur is not chosen.
- Depth of field as it stands was read from source and not checked in the running game; no autofocus was found.
- The cartoon path drew without multisampling and glass got no ink lines; anti-aliasing was measured in the bench, and no later section says the glass lines were added.
- No phone or weak graphics card was measured.
- How often geometry packets arrive while players walk was not measured.
- Left alone: the web live page redraws the sun shadow map from all instances after every geometry packet.
- Left alone: the web page's culling loop costs about 17 to 18 ms a frame (inferred, not profiled).
- Left alone: `http://127.0.0.1:8767/` cannot show Studio Phong in live mode (a shader file answers 404).
- Left alone: the web page's shader and the native house's shader already differ.
- Waiting: a question sent to the parent session about using the LLVM CPU build instead of GL where there is no graphics card; the note records no answer.

**Questions waiting on the owner:**
- Which further options should become controls (ink weight, colour push, lamp bounce)? (No recommendation; the marks mix has since been given the MARKS switch.)
- Is the changed faceplate a new version of the `compute-rack` product? (No recommendation.)

**To resume:**
- The latest section names no first step. The earlier hand-over says a Nodus build, package re-lay, house refresh and push each need the owner's word; the build is since reported done.
- The package needs the ten live shader files written again after the second round (five changed).

### modal-worker: running a third Nodus instance on Modal

**Where its work is:**
- Nodus repository, branch `claude/modal-worker`, checkout `C:/dev/Powershell/srv/state/content/checkouts/17/nodus/claude__modal-worker`.
- Two commits on `75da3e4`: `14a7b5f` and `13e53e0`. Not pushed, not submitted for review.
- Nothing is deployed and nothing of this work is running on Modal.

**Done and checked:**
- Commit `13e53e0` was built on Modal (all five targets linked).
- `link_udp_test` and `kit_test` passed on Modal with 0 failures.
- A CPU worker and a T4 graphics-card worker joined the running house and showed as a peer named `Modal` on both graph pages.
- A GCC build failure in `include/canvas_abi.h` was fixed in `14a7b5f`.
- Spend was checked in Modal's billing report: $0.46, all covered by credits.

**Not done:**
- No work has been moved onto the Modal worker.
- Nothing has been sent over the rows cable.
- Python rows are not built on a worker.
- No law library for x86-64 Linux has been built, so the worker offers no jobs cable.
- The Turing compile for that law library (`light_sum`, `linux-amd64`) has not been run.
- The image does not yet hold the law library.
- The app does not yet have the two extra console actions (`hub_cable` for jobs, `worker_offer`).
- The house does not yet have the extra link and offer for jobs.
- The link is one-shot: if it drops, the worker stops and a new `join` is needed.
- A `modal run` function lives at most one hour.
- The house can see Modal but Modal cannot see the house (two-way view not set up).
- Vulkan and GL do not see the Modal graphics card, so it can do CUDA work only; Modal says graphics is an Enterprise feature.
- The fix to `include/canvas_abi.h` is only on this unpushed branch; the note says Oracle would hit the same failure on its next build.
- Oracle's `run` counter restarting twice during the test is unexplained and was not looked into.
- Kit planter CMake errors for Python rows appeared in the house log at the same time.
- The house's `frontend_shell.exe` copy from 10:31 has the older UDP code.
- Two older deployed apps (`speaktome-modal-front`, `nodus-subordinate-test`) were left alone.
- The section saying the house start line needs changing was only read from code; the run section shows the house was later restarted with those options.

**Questions waiting on the owner:**
- Should the broker key file be put in the container so the worker can redial by itself? (The note says this is the owner's decision; no recommendation.)
- Is it wanted that Modal also sees the house's graph? (No recommendation.)

**To resume:**
- The note names no single first step; its list of what is missing before the worker takes work starts with directing rows at the `modalrows` link.
- The only Modal client on this PC is in a scratch folder, which a restart can clear: `C:\Users\alber\AppData\Local\Temp\claude\s\193172788856\scratchpad\modal-venv`.

### grounds-power-dyno: house floor edges, rocker power switches, a second dyno drum and diggable soil

**Where its work is:**
- Branch `claude/house-next-lay` in two checkouts: the workspace (`engine_toy`) and Nodus (`tools/house_build`).
- The handoff section gives no final hash (it mentions `fa96309`); the floor-edge note was run at `b9698e6` plus the landing sill. The workspace checkout's log shows head `c9a9035`. No Nodus hash is given.

**Done and checked:**
- Power switch, dyno desk, two-drum dyno, floor-edge audit and ground strata written in `engine_toy`; the new tests are reported as tested.
- `tests/test_engine_state_span.py`, `tests/test_cycle_engine_snapshot.py`, `tests/test_wot_dyno_pull.py` and the walk, plant stair and enclosed-house tests of `tests/test_room_parts.py` still pass.
- A landing sill at the bottom of the freight elevator closes the hall-to-car gap (floor-edge audit).

**Not done:**
- The branches are not merged.
- Nothing has been laid.
- Nodus `house_build` has not been built.
- The Nodus changes have never been through a compiler.
- The after-lay checks (HAL's panel, fabricator rack, soil banks, freight hall and stairwell, origin boxes, shovel digging and filling) have not been made.
- The package writer line `add("ground_stratum", ...)` in Turing `machine_studio_property_target.py` is not written, so every cell is one soil.
- A house saved before this does not carry the ground; the row takes its ground only at a lay.
- The Resident's rack board rocker still switches nothing.
- Rockers on `always_on` machines (compute rack, synth rack, avatars) still switch nothing.
- A saved generator or plant state from before this does not fit and starts fresh.
- The dyno cell has no chip and powered, timed board.
- The console has no `pcb_machine` with `panel-control` connectors.
- `house_build` has no branch that cables them, so the desk is geometry only after a lay.
- The dyno readout has no `display`.
- Engine Sim has no absorber temperature.
- Soil over a deep room's ceiling (freight hall, vault) is not ground, and the turf over it cannot be cut.
- Soil begins up to 0.6 m outside a wall, because a cell partly overlapping a room is kept out whole.
- The wall banks (`excavation_cell`) are placed but not dug, and they overlap the new ground.
- Installing the aquarium with the shovel is not covered.
- Setting the shoring timbers is not covered.
- The wheelbarrow's soil cards are not covered.
- Nothing shows the soil materials; every soil box is drawn the same.
- Floor edge open: the freight shaft's top in the yard (7.4 m, with the sidewalk doors open).
- Floor edge open: the garage service pit (12 edges).
- Floor edge open: the basement stair's open side.
- Floor edge open: the dark studio's floor sleeve under the patch stand.
- Floor edge open: one gap at the generator's `deck_front`.
- Floor edge open: the service court's edges at the generator's front.
- Floor edge open: the pond's rim.
- Floor edge open: the roof weather station's landing.
- The floor-edge table also lists open crossings on turf surfaces, including `front_west_west_room_2_0_turf`, `studio_recess_turf`, the east pond turfs and the rear plot turfs.
- Three other tests in `tests/test_room_parts.py` fail, judged by reading the commits to be on subjects this work does not touch.

**Questions waiting on the owner:**
- How should each of the open floor edges be closed? (No recommendation.)
- Is the shovel's trigger the right control for filling, or is another control wanted? (The session used the trigger because the use is already the dig.)
- Should the wall banks or the new ground give way where they overlap? (The note says one has to; no recommendation.)
- Does the owner give the OK for the full lay? (The note says a full lay needs it.)

**To resume:**
- First: merge both branches, then build Nodus `house_build` in `studio-game/build-next`; then lay the package from `engine_toy` with the owner's OK.
- The note mentions nothing kept only in scratch.
