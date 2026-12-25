# fast-base-shader: continuation report (2026-12-24)

Read `00-read-first.md` in this folder first. This report does not repeat it.

## 0. In one paragraph

Your task is a fast "base case" shader for live play, as good-looking as that speed allows, which the house switches to
when processing gets too difficult for a live player, tuned with the owner. What exists: a base shader, a cartoon shader,
screen programs, lamp shadows and three faceplate switches, merged into the default branches of four repositories,
compiled, and drawn as single stills by a test program. None of it is running in a house or has been played. **The central
claim of the task, that the base shader is fast, is unproven.** Your note holds no measurement, from the game's renderer in
a running house, showing that the base shader gives a live player more frames per second than Marble Studio Phong (the
existing photographic shader, called "Studio" below). The only timings of the merged code are single stills in a test
program: with lamp shadows on, base was slower than Studio (3653 ms against 3043 ms); with them off it was 2267 ms
against Studio's 3043 ms with shadows on, which is about 25 percent and not a like-for-like pair. **The other half of the
task is missing altogether: nothing switches shaders under load.** There is only a manual SHADER switch. Of the 24 asked
items below, a handful are done and checked in a bench or a test still; most are committed and unchecked, partly done, or
not done. The most important thing owed is the automatic switch (O1) together with the proof that what it switches to is
faster (O2).

## 1. What you were asked

The owner's words that created the task:

> "can you start a sub conversation where we'll try to tune a fast base case shader designed to be as fast as possible
> while being as visually good as we can get, where our existing shader is for photographic effect and science, we'd be
> making one to shunt to when things get too difficult to process for a live player"

That is four asks: a base shader as fast as possible; as good-looking as it can be at that speed; a thing the house
**shunts to** when processing gets too difficult for a live player (a rule or control that makes the switch, not only a
manual switch); and tuning done together with the owner ("we'll try to tune").

Key sentences of the brief: "The new one is what the live view shunts to when a frame gets too expensive for a live
player. It is a second shader beside the existing one, never a replacement or an edit that slows or changes the existing
one." "Then bring the owner a short design for the fast shader with the cost of each feature you keep or drop [...] and
what decides the shunt (a frame-time threshold over a rolling window, and how it shunts back). Ask the owner to pick
before building." "The owner's rule is that the web and native views look the same, so say plainly how the native head
would get the same shader."

Later owner words that touch it:

- "\"Shader for the game\" = the native one" (the game's shader is the native house renderer, not the web page's). Your
  note records the correction as "this was never ever to be about the web, this was about making a shader for the game".
- "Web and native identical, compiled".
- "explore briefly while working the notion of a GL replacement or being able to run it on CPU on a remote system if we
  can get prerequisizes?"
- Quoted in your own note: "let's do both [smooth lamp light, screens] ... I need to know what nodus changes you need. I
  think this is a good stable of shaders, I want you to add a cartoonish cell shader ... put screens in the game on the
  cheapest possible shader, some of them might be able to be hand made an even faster one"; then a selector knob on the
  Phong machine "wired into a circuit correctly and made into a fully fabricated machine"; "find a way to wire up the
  layers of the marble studio shader, so we can easily flip through it's options or even use them on these other shaders,
  like DoF which I'm not sure we've enabled at all yet properly or if we just use a fixed f22"; "how much AA ... before
  it's not faster anymore"; "I want you to not start with a tuning of the original [...] make a skeleton [...] performant
  eye candy"; "Start in checkouts"; and, as ideas, one source compiled through Turing into web and regular shaders and a
  mode of fill and sun only with emissive surfaces showing their colour.

The distinct things asked:

- A1. Read the workspace rules, the live-mode handoff and both existing shader paths before changing anything.
- A2. Measure where the existing shader's time goes per frame.
- A3. Bring the owner a short design with the cost of each feature kept or dropped, the shunt rule and the files to change,
  and have the owner pick.
- A4. The base shader is as fast as possible.
- A5. It looks as good as that speed allows.
- A6. The house shunts to it when processing gets too difficult for a live player, and shunts back.
- A7. Tune it together with the owner.
- A8. It is a second shader; the existing one is neither slowed nor changed.
- A9. It is the game's (native) shader.
- A10. Web and native look the same; say how each head gets the shader.
- A11. Start from a skeleton, not from a tuning of Studio; one source through Turing; a fill-and-sun mode as a step.
- A12. Smooth lamp light.
- A13. Screens on the cheapest possible shader, some perhaps hand-made and faster.
- A14. A cartoon cel shader. (Source: the owner's words as quoted in your note. It is an asked item, not your addition.)
- A15. Say what Nodus changes are needed.
- A16. A selector knob on the Phong machine, wired into its circuit, as a fully fabricated machine.
- A17. Flip through Studio's layers from the machine, and use them on the other shaders.
- A18. Depth of field: find out whether it is properly enabled.
- A19. Say how much anti-aliasing can be had before the path stops being faster.
- A20. Work in checkouts and hand over to the main session.
- A21. Explore the GL replacement, or CPU drawing on a remote system.
- A22. (Main session) Fix the grey wall, the oversized cartoon dots, and draw your own not-done list: map console monitor,
  wall projector picture, screens under a lens, key-lamp glow.
- A23. (Main session) Run `phong_renderer()` and `compute_rack()` with `PYTHONPATH=C:/dev/Powershell/turing`, expect 10
  knobs and 10 panel-control connectors, check that nothing on the faceplate overlaps the MARKS switch, send the result.
- A24. (Main session) Check a screen view, a view from behind a wall and the animal marks; fix the 320x180 cartoon floor
  and the floor arc; narrow the lit-ceiling difference from Studio.

Marks: the eight shade-mark patterns and the MARKS switch have no recorded request from the owner or the main session. As
far as the records show they are your addition. Their open items (O25) rank below everything owed on the base shader.

## 2. Where your work is

Branch `claude/phong-shader-selector` in four repositories. All four tips are contained in the local default branch.
None is pushed (no remote-tracking branch contains any of them), so no review has been submitted.

Nodus, `C:\dev\Powershell\nodus`, tip `ea41317` (merged as `b383bf0`; default `nogodsnomasters` is now `d50c749`):

- `0200f98` panel chip: SHADER and LAYERS per feed lane; `PhongStack` columns change.
- `79febf9` raster takes a lane's shader and layers; LAYERS turns a pass off.
- `d023bee` the live shader path in `phong_raster.cpp` (`LiveShaders`, `draw_live`).
- `513b7c7` (main session) merge; `6b8ae75` (main session) `PhongRasterView.shader` and the raster test draws both.
- `a05f5f5` back-face culling, Studio's sky light and lamp falloff, projector, screens, key lamps, shade marks.
- `c7022e0` MARKS switch.
- `35a784b` (main session) `phong_raster_test --view`.
- `ea41317` lamp shadows in the lamp block under SHADOWS on FULL.

spectral-analyzer, `C:\dev\Powershell\spectral-analyzer`, tip `cbac23c` (that is also the default branch's tip):

- `8a4ee8a` ten `csrc/shaders/live_*.glsl`.
- `50a4523` lamp falloff, wall projector, screens as emitted light, shade marks.
- `78f6cab` no false ink on far floors, no rim arc, lamp light as an even tone, base sun shadow lets 0.18 through.
- `cbac23c` `live_lamps.frag.glsl` weighs lamp light by shadow pictures.

Turing, `C:\dev\Powershell\turing`, tip `7f16efcf2` (contained in `main`, now `8296a50a9`):

- `7f16efcf2` `studio_phong_shaders.live_sources()`; `machine_studio_property_target` writes the ten files into the
  package and WebGL texts into `browser-shaders/`; `glsl_project_ir` emits a precision line for shadow samplers.

Outer repository, `C:\dev\Powershell`, tip `10f006c` (merged; default now `6b7c14a`):

- `eb82962` SHADER and LAYERS switches in `engine_toy/house_compute.py`.
- `10f006c` MARKS switch.

Research case `b798af859d8d4673bea4524245912e78`, ticket `c17cbd2635054fef88ec9ed9af7b7962`. Their current state: not
verified.

Notes and scratch, none of it inside the project folder, so none of it is in the copy to `F:`:

- `C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41\live-fast-shader-findings-2026-12-24.md`
- `live_base\` beside it: your GLSL drafts and their `.webgl` copies (superseded by the committed files), `bench\`
  (`bench.js`, `bench_aa.js`, `bench_layers.js`, patch scripts), patch scripts, `view.py`, `sheet.py`,
  `first-skeleton\`, and pictures: `base-indoor.jpg`, `cel-indoor.jpg`, `cel-outdoor.jpg`, `cel-indoor-8x-ss2.jpg`,
  `cel-outdoor-8x.jpg`, `screens-base.jpg`, `base-with-game-lens-85mm-f2.8.png`, `shade-marks-2026-12-24.png`,
  `round3-animal-marks.png`, `round3-cartoon-three-sizes.png`, `round3-studio-base-cartoon.png`,
  `round4-lamp-shadows.png`. The pictures were not opened for this report. The bench is the only source of your bench
  numbers; if it is lost they cannot be repeated.
- The main session's scratch under `C:\Users\alber\AppData\Local\Temp\claude\s\276566799266\scratchpad\` holds `livepkg\`
  (a package copy with your shader files), `f32png.py` and `views\`. A reboot or cleanup can remove it.

To get a working folder, follow section 3 of the read-first page: `checkout_open`, then inside the folder fast-forward to
the local default branch (all your tips are contained in it, so it is a fast-forward). Your old folders are under
`C:\dev\Powershell\srv\state\content\checkouts\17\`. Do not use copies of them on `F:`.

## 3. What exists, and how far each piece was actually checked

"Test still" below means one picture drawn by `phong_raster_test.exe` (in `studio-game\build-next\Release`) on the GTX
1660 SUPER. It is not the running house. Nothing here is running on the public site or actually played.

| Piece | Files | State |
|---|---|---|
| Base shader | `live_base.vert.glsl`, `live_base.frag.glsl` | committed `cbac23c`; drawn in test stills and compared by eye by the main session |
| Lamp block fill | `live_lamps.frag.glsl`, `live_fullscreen.vert.glsl`, `live_fill_lamps` | committed; drawn in test stills |
| Cartoon and ink | `live_cel.frag.glsl`, `live_cel_ink.frag.glsl` | committed; test stills at 320x180, 640x360, 1280x720 |
| Screen programs | `live_screen.vert.glsl`, `live_screen_linear.frag.glsl`, `live_screen_layers.frag.glsl`, `live_screens` | committed, compiled; no screen view recorded as checked |
| `live_screen_copy.frag.glsl` | packaged and translated | committed; the renderer on the default branch never loads it |
| Live path in the renderer | `phong_raster.cpp` `draw_live` | committed `ea41317`, compiled by the main session |
| Raster test's base and cartoon assertions | `tests/phong_raster_test.cpp` | main session reports base 57119 and cartoon 57600 of 57600 scene pixels at `6b8ae75`; no failure count recorded; a full run after `a05f5f5` is not recorded |
| Lamp shadows | `live_lamp_shadows`, `live_lamps.frag.glsl` `lampSees` | committed; test stills; never seen spread over frames |
| SHADER, LAYERS, MARKS on the panel chip | `phong_board.h/.cpp`, `tools/house_build/build_compute.cpp`, `build_objects.cpp` | committed, compiled (`nodus_house_build` builds); never laid, never clicked |
| Faceplate and board | `engine_toy/house_compute.py` `phong_renderer()` | `eb82962`: your commit reports 9 knobs, 9 connectors, `compute_rack()` plans. `10f006c`: committed; not checked |
| Package writer | Turing `live_sources()` and writer | committed; you report 10 files from a tree that has them, 0 from one that does not; no package was re-laid |
| Nodus change list, AA table, lens-on-base trial | note | done in a browser bench; not checked in the game |

Measurements that exist for the merged code (main session's runs, rack view, 640x360, each including load):

| Setting | Time |
|---|---|
| Base, lamp shadows off | 2267 ms |
| Base, lamp shadows on | 3653 ms |
| Studio, shadows on | 3043 ms |

These include loading the package, so they say nothing about frame rate. There is no Studio run with shadows off.

Your bench measurements (browser, private tab, graphics card timer, identity poses, every instance at full detail, on an
earlier form of the shaders: before the shadow-array change, the culling, the projector, the screens rewrite, the marks
and the lamp shadows):

- Each shader of the stable was "within the noise of flat colour or a few ms above it" (noise about 2 ms).
- Studio's shading alone cost 22 to 52 ms over geometry in the browser; the superseded skeleton cost 1 to 3 ms. The
  comparison with the later stable is across different runs, as your note says.

These suggest that the shading is cheap. They do not show what a live player in the game gets. For scale, your note's
reading of the game's own logs of 2026-12-23 gives Studio a frame median of 32 to 42 ms, of which the material draw is 28
to 38 ms.

Lamp shadows (yours plus the main session's): 39 of 296 lamps get shadow pictures, 234 pictures; a whole set adds 1.4 to
2.3 s to a single still; in live play three pictures a frame, so about 80 frames carry an extra 20 to 30 ms each after a
caster stops moving (estimated, not measured). The wall behind the racks reads 0.54 on FAST, 0.24 on FULL, 0.17 in Studio
(your own drawings). The base ceiling stays at 0.32 against Studio's 0.01 because the base shader gives every surface a
share of the room's lamp light.

## 4. What you were asked and have not done

### O1. Nothing shunts by itself (A6)

- **Asked:** "making one to shunt to when things get too difficult to process for a live player"; the brief: "what decides
  the shunt (a frame-time threshold over a rolling window, and how it shunts back)".
- **What exists:** a manual SHADER switch per feed lane (Studio, Base, Cartoon). `phong_board.cpp` sets `shader` only from
  a `phong_shader` panel click; `phong_raster.cpp` reads it from the lane (`lane_settings`). I found no code that changes
  it from load. Your note's one rule (Studio while the player is still; fast while moving or when the median of the last 30
  frames is over 33 ms; back after half a second without input, or a fast median under 12 ms for three seconds; a manual
  Auto/Full/Fast control) was written for the web page, under "Proposed (nothing built)".
- **Why the note says it was not done:** it gives no reason. The later sections drop the subject.
- **Is that a reason?** No blocker for the design and the committed row code. The owner's pick of thresholds is needed
  before the values are final, and the full lay before it can be tried.
- **Done means:** with a lane on an automatic position, a house under load draws that lane with the base shader and returns
  to Studio when the load goes, with both changes visible in a log or on the machine's display. The signal arrives on a
  cable from an existing port and the decision is made in a row. No code in the shell.
- **First step:** name the signal. What I checked: the Phong row's ports in `phong_raster.cpp` (`player video`, `studio
  video`, `map video`, `slime video`, `still preview`, `camera orders`, `geometry feed`, `camera sent` and others) include
  no frame time; its `[shader profile]` times go only to stderr. The tensor library's backlog figures (`out`, `wait_ns`,
  `budget_ns` in `WorkerState`, said on its "workers" port) are on the unmerged, unbuilt branch
  `claude/tensor-library-levels` (`cb4df9a`) and measure tensor-library orders, not drawing. I did not search the clock
  rows or the headless timing graph. Find the existing port that carries frame time or backlog and name it; if none does,
  say so to the owner in one sentence with what would have to publish it. Do not make one up in the shell. Then add the
  automatic position beside `PhongShader` in `phong_board.h` and the switching rule in the panel chip
  (`phong_board.cpp`), and bring the owner the thresholds.

### O2. The base shader is not shown to be faster for a live player (A4)

- **Asked:** "as fast as possible".
- **What exists:** the bench numbers and the three still timings above.
- **Why the note says it was not done:** "The live shaders have not been timed in the game."
- **Is that a reason?** In the running house, blocked by an owner decision (the full lay) and on the main session. Outside
  it, no blocker: the built test draws any view and accepts edited GLSL with no build, and nobody has used it to separate
  load time from draw time.
- **Done means:** in the running house, the same views with the player lane on Studio, Base (SHADOWS FAST), Base (FULL) and
  Cartoon, giving frame time median and 90th percentile from `[shader profile]` lines (needs `NODUS_VIDEO_PROFILE` set when
  the house starts; only feed 0, the player, is timed). Base passes only if its frame is materially shorter than Studio's
  at the same resolution and anti-aliasing. If it is not, find where the time goes and remove it.
- **First step:** write the measurement list the main session will run (O31).

### O3. Speed floor and weak hardware not measured (A4)

- **Asked:** "a live player" who is in difficulty.
- **What exists:** numbers from one GTX 1660 SUPER only. Your note: "No phone or weak graphics card was measured." It also
  says the frame is geometry, not shading (up to 4.4 million triangles, 3,000 to 6,000 draw calls in the bench).
- **Why the note says it was not done:** no reason given.
- **Is that a reason?** Partly a machine limit (no weak card in this PC; not verified). No blocker for stating the
  geometry floor: no shader change can get under it, and you have proposed nothing to reduce geometry.
- **Done means:** one weak or no-GPU measurement, or a written statement of which device is missing; and a measured share
  of the frame that is geometry, with what would reduce it (for example the existing mesh detail selection,
  `select_mesh_detail`), taken to the owner as a proposal.
- **First step:** with the built test, time one view with all layers against "Colour only" to get the shading share.
  `PhongRasterView` has no layers field, so say if that needs a test change for the main session to build.

### O4. Studio's point-light shadow pictures are still drawn while a live shader draws (A4)

- **Asked:** speed. The main session on 18:08: "if you take it, it is yours on the same branch."
- **What exists:** confirmed in the code: `update_live_shadows(shadows,first_view)` runs when the shadows pass is on, and
  only after it does the frame branch to `draw_live`. With FULL on, those pictures are drawn and never read.
- **Why the note says it was not done:** "Left alone"; earlier, "kept so Studio's cache is right when a lane switches back.
  A saving for later."
- **Is that a reason?** No blocker: it was not done. It is wasted time on the path that exists to be fast, and it was moved
  under "left alone" without the owner removing it.
- **Done means:** with a live lane on FULL, no Studio point-shadow passes are drawn (profile or draw count), and switching
  the lane back to Studio gives a correct picture.
- **First step:** in `draw_frame`, skip `update_live_shadows` when `live_ && panel_.shader != phong_shader_studio`, and
  make sure its cache is marked stale so Studio redraws it on return. C++, so the main session builds it.

### O5. The lamp block refills whenever the lamp mix changes (A4)

- **Asked:** speed.
- **What exists:** `live_fill_lamps` refills all 128 layers when the lamp rows, the sky depth picture or the shadow set
  differ. Your figures: 9 to 14 ms in one place, 9 to 30 ms for 296 lamps in another. A mix that changes every frame
  refills every frame.
- **Why the note says it was not done:** listed as a fact under "Not done, and guesses to check".
- **Is that a reason?** No blocker: it was not done.
- **Done means:** a measured cost of a frame during a continuous lamp dim, and either a bound on it (for example filling a
  few layers a frame, as the shadow pictures are spread) or a measurement showing it does not matter.
- **First step:** establish whether anything in the house changes the mix every frame (the Lighting board's mix, key
  lamps).

### O6. Lamp shadows make the fast shader slow (A4, A5)

- **Asked:** fast, and as good as that speed allows.
- **What exists:** 234 pictures, each a pass over all 9.08 million vertices. The base still with them was slower than
  Studio's.
- **Why the note says it was not done:** "The cheaper route not taken: per-face caster masks. The Camera board's shadow
  order has one slot (`shadow_masks`)".
- **Is that a reason?** A real limit of the current order's shape, stated by you; not an owner decision. It does not remove
  the cost.
- **Done means:** measured cost per frame while a set is being drawn, in the running house; and a statement of what the
  automatic shunt selects (base on FAST is the only setting that was not slower than Studio).
- **First step:** decide, with the owner, whether the shunt forces SHADOWS FAST. Look at how `append_point_shadow_views`
  orders and `shadow_masks` could carry masks per face.

### O7. No design with per-feature costs was brought for the owner to pick (A3)

- **Asked:** "bring the owner a short design [...] with the cost of each feature you keep or drop [...] Ask the owner to
  pick before building."
- **What exists:** a web-first proposal (withdrawn), a define-on-`base_material` plan (withdrawn), then direct building at
  the owner's direction. There is no per-feature cost table for the stable as built (sun shadow, sky, lamp block, lamp
  shadows, glow, haze, screens, glass, anti-aliasing, lens).
- **Why the note says it was not done:** no reason; the owner's later orders replaced the first plan.
- **Is that a reason?** The pick-before-building order was overtaken by the owner's build orders. The cost table was not
  removed.
- **Done means:** one short table, each feature with its measured frame cost in the game, readable on a phone.
- **First step:** use the LAYERS positions as the feature list and fill it from the measurements in O2.

### O8. No tuning with the owner (A7, A5)

- **Asked:** "we'll try to tune".
- **What exists:** the main session sent the owner comparison sheets. No setting has been changed in response to the owner
  on the merged shaders, as far as your note records. Exposure against the game's EV is listed as untuned.
- **Why the note says it was not done:** "Untuned".
- **Is that a reason?** Tuning on stills needs nothing: no blocker. Tuning in play needs the full lay (owner).
- **Done means:** a list of the adjustable values with their current settings, the owner's choice recorded for each, and
  exposure matching Studio's across the knob's range.
- **First step:** compare base and Studio at three settings of PREVIEW EV in the test (the `--view` arguments have no
  exposure, so ask for one if needed), then send the owner one sheet and at most three questions.

### O9. `uShadowBias` is a guess (A5)

- **Asked:** tuning. **What exists:** `uShadowBias` 0.0005 and `uShadowNormalOffset` 0.03 set in `draw_live`; Studio uses
  0.0015. **Why not done:** "Untuned". **Is that a reason?** No blocker: it was not done.
- **Done means:** stills of a grazing sun on a floor and of contact edges showing neither striping nor a gap at both SHADOW
  FILTER ends, for base and cartoon.
- **First step:** draw an outdoor view at a low sun with the built test and a package copy.

### O10. Lamp strength, the lit ceiling, the far-left band and the green cast (A5, A24)

- **Asked:** main session: "the unshadowed lamp sum [...] is the visible difference left"; then after lamp shadows, "Base
  still has a lit band on the ceiling at the far left and a faint green cast low on the right wall that Studio does not
  have."
- **What exists:** `uLampBounce` fixed at 0.2 and an all-round quarter in `live_base.frag.glsl` and `live_cel.frag.glsl`;
  weak LEDs have no shadow pictures.
- **Why not done:** explained by you as the consequence of those two choices; lamp strength listed as untuned.
- **Is that a reason?** No blocker. `uLampBounce` is a host value in a test you can run; whether it becomes a control is an
  owner question (section 8), but choosing a better value does not wait for it.
- **Done means:** the rack view's ceiling and right wall read close to Studio's (0.01 and 0.17 are your Studio readings),
  with other views not turned black, and the numbers stated.
- **First step:** try the bounce and the quarter in your package copy's GLSL; for the LEDs, examine the 2 percent rule
  (`live_lamp_shadow_rest`).

### O11. The cause of the grey wall is not proven (A22)

- **Asked:** "a wall that Studio Phong draws dark brown comes out light grey."
- **What exists:** three differences fixed in `a05f5f5`; the main session then reports the wall keeps its colour.
- **Why the note says it was not done:** "three differences [...] found by reading, none proven to be the cause".
- **Is that a reason?** No blocker: single fixes can be reverted in a package copy (two are GLSL or table terms) and the
  test run.
- **Done means:** the responsible difference named from a picture, or a statement that it cannot be isolated and why.
- **First step:** draw the eye (0,4,9) view with each fix undone in turn.

### O12. `texstack` colour layers were not traced (A5, A22)

- **Asked:** the main session's guess: "some surfaces take their colour from a table the live surfaces buffer does not read
  (enamel or texstack)".
- **What exists:** `live_surfaces` builds colour from the PBR table. Enamel is ruled out (0 of 167 materials). Studio binds
  `texstack` on unit 3.
- **Why not done:** "`texstack` colour layers were not traced."
- **Is that a reason?** No blocker: it was not done.
- **Done means:** a count of materials in the package whose visible colour comes from `texstack` (or other than the PBR
  albedo), and those surfaces matching Studio or listed as differing.
- **First step:** read how `base_material.frag.glsl` uses `texstack` and count the non-empty rows in `texstack.f32`.

### O13. Screen orientation and a screen view (A13, A24)

- **Asked:** "Please use it for the views you asked me for (a screen, behind a wall, the animal marks)".
- **What exists:** screens drawn by `live_screens`; "screen orientation" listed untuned. Your note records animal-mark
  pictures but no screen view.
- **Why not done:** not stated.
- **Is that a reason?** No blocker: the test draws any view. It may hold no live video for the screens (not verified); say
  so if that is the limit.
- **Done means:** each screen kind (lab TV, blueprint, light profile, two rack monitors, roster, map monitor) seen upright
  and unmirrored beside Studio.
- **First step:** place the eye in front of the rack monitors with `--view`.

### O14. No view from behind a wall (A24)

- **Asked:** the same message.
- **What exists:** back-face culling added to the live solid and glass draws; not recorded as checked from behind a wall.
- **Why not done:** not stated. **Is that a reason?** No blocker.
- **Done means:** a still from behind a wall showing the room as Studio shows it, for base and cartoon.
- **First step:** pick the wall that hid the room in the first round and draw it.

### O15. Map console monitor and roster never seen (A22)

- **Asked:** "map console monitor".
- **What exists:** `live_screen_layers.frag.glsl` with inset, crop and overlay; drawn code compiled.
- **Why not done:** the note lists it as drawn since the second round; no picture is recorded.
- **Is that a reason?** The work is committed; the check is missing. No blocker unless the test brings no map picture.
- **Done means:** the monitor seen beside Studio's, or in the running house.
- **First step:** a `--view` at the map console.

### O16. Wall projector picture never seen; no soft cone edge (A22)

- **Asked:** "wall projector picture".
- **What exists:** `wallLight` in the base and cartoon shaders; the cone edge is the picture's rectangle.
- **Why not done:** "the projector's cone edge is the picture's rectangle, without Studio's soft edge."
- **Is that a reason?** No blocker: it was not done.
- **Done means:** the thrown picture seen lit on the wall, the right way up, with an edge matching Studio's.
- **First step:** find Studio's edge term in the generated `studio.frag.glsl` (read it, do not edit it) or in the writer's
  source, and use the same one.

### O17. Screens under a lens never seen (A22)

- **Asked:** "screens under a lens".
- **What exists:** `live_screen_linear` passes light on unexposed when a lens pass follows.
- **Why not done:** implemented; never drawn with a lens as far as recorded.
- **Is that a reason?** Partly a tool limit: `PhongRasterView` has no lens fields, so the test cannot set one. It needs the
  running house or a test change built by the main session.
- **Done means:** finder on, a screen in frame, blurred and exposed as in Studio.
- **First step:** put it on the running-house list (O31).

### O18. Key lamps changing their glow never seen (A22)

- **Asked:** "key-lamp glow".
- **What exists:** `live_glow` writes the surfaces table from `apply_effects`.
- **Why not done:** implemented; never exercised. **Is that a reason?** Needs a running house with key presses.
- **Done means:** pressing keys changes the lit lamps on a live lane as on Studio.
- **First step:** put it on the running-house list.

### O19. Screens are not on the cheapest possible shader (A13)

- **Asked:** "put screens in the game on the cheapest possible shader, some of them might be able to be hand made an even
  faster one".
- **What exists:** your first set had a one-fetch copy program for display-ready pictures. `50a4523` changed to "one
  program for every screen" with exposure and curve, and the renderer no longer loads `live_screen_copy.frag.glsl`. No
  screen has a hand-made faster program.
- **Why the note says it was not done:** the change was made so screens show under a lens; hand-made ones are not
  mentioned.
- **Is that a reason?** No. The lens case does not require the general program when no lens pass follows, and the
  hand-made variants were not removed by the owner.
- **Done means:** per screen, the program it uses and why it is the cheapest that is correct; unused files removed from the
  package list or used.
- **First step:** in `live_screens`, identify which screens could use the copy program when not `linear`.

### O20. Cartoon sky and haze keep fixed colours at night (A14)

- **Asked:** a good cartoon shader. **What exists:** `uHazeColor` (.74,.86,.97), `uSkyLow`, `uSkyHigh` are constants in
  `draw_live`. **Why not done:** "keep fixed colours at night." **Is that a reason?** No blocker: the heavens' colours are
  already used for the base haze.
- **Done means:** a night still where the cartoon sky is dark. **First step:** derive the three colours from `sky_up`.

### O21. Glass gets no ink lines (A14)

- **Asked:** a cartoon shader. **What exists:** glass writes paint only. **Why not done:** "Glass gets no ink lines."
  **Is that a reason?** No blocker: it is a design consequence, not a limit anyone set.
- **Done means:** pane edges inked, or the owner saying it is not wanted. **First step:** show the owner one still with
  glass in it.

### O22. No lens on the cartoon (A14, A18)

- **Asked:** layers and depth of field usable on the other shaders.
- **What exists:** `optical` is false for cartoon in `draw_live`.
- **Why the note says it was not done:** "whether ink goes before or after the blur is a look to choose".
- **Is that a reason?** Blocked by an owner choice (ink before or after blur) that you have not asked as a question.
- **Done means:** finder on, cartoon lane, depth of field visible with the chosen order.
- **First step:** ask (section 8, Q3); the lens shader's display-value input mode is what you named for it.

### O23. The pen's redraw is never driven (A14)

- **Asked:** your own shader's design ("`uBoil` to redraw"). **What exists:** `live.ink.scalar("uBoil",0.f)`: always zero.
  **Why not done:** not mentioned. **Is that a reason?** No.
- **Done means:** either a value from an existing time source moves it a few times a second, or the uniform is removed.
  **First step:** find what time value the frame already carries.

### O24. The cartoon's look is checked at one or two views only (A14, A24)

- **Asked:** fix the 320x180 floor and the arc. **What exists:** fixed in `78f6cab`; the main session confirms at eye
  (0,4,9). Lamp shadows on the cartoon are not recorded as seen at all.
- **Why not done:** not stated. **Is that a reason?** No blocker.
- **Done means:** stills at three sizes of an indoor, an outdoor and a rack view, with SHADOWS FAST and FULL.
- **First step:** run `view.py` over those views.

### O25. Seam on curved animal marks (your addition; ranks last)

- **What exists:** marks choose a flat plane by the part's normal. **Why not done:** "a curved part shows a seam where the
  plane changes." **Is that a reason?** No blocker: it was not done.
- **Done means:** no seam on a cylinder or sphere. **First step:** blend the planes in `live_cel.frag.glsl`.

### O26. The LAYERS switch has never been exercised (A17)

- **Asked:** "easily flip through it's options".
- **What exists:** twelve positions, `PhongDiagnostics::off`. `PhongRasterView` has no layers field, so no test draws with
  it, and it is not laid. Your bench showed each uniform changes the picture on an earlier form.
- **Why not done:** not stated. **Is that a reason?** In the house, blocked on the full lay. A test path is blocked only on
  a small change the main session would build.
- **Done means:** each of the twelve positions seen to change the picture on Studio and base, and a list of which do
  nothing on cartoon (which does not draw the base backdrop or a lens).
- **First step:** add a layers field to the direct view as was done for `marks`, or list the twelve clicks for the lay.

### O27. The MARKS faceplate checks were asked and are not reported (A23)

- **Asked:** "Please do the two checks you could not finish [...] Send me the result; fix on your branch if either fails."
- **What exists:** `10f006c` says "Not checked". Neither your note nor the later messages record a result.
- **Why not done:** nothing is said.
- **Is that a reason?** No blocker: these are Python builders run with `PYTHONPATH=C:/dev/Powershell/turing`, no Nodus
  build and no lay.
- **Done means:** `phong_renderer()` gives 10 knobs and 10 panel-control connectors, `compute_rack()` builds and plans, and
  an overlap check of the MARKS knob and its two legends against the other faceplate parts, with the output quoted.
- **First step:** run both in your workspace checkout. Do this first.

### O28. The faceplate has not been seen; the machine is not shown to be fully fabricated (A16)

- **Asked:** "wired into a circuit correctly and made into a fully fabricated machine".
- **What exists:** knobs, pins, traces, connectors and servos from the existing loops. Your note also says the trace found
  no code lowering the per-key `panel.<key>` to `shade.<key>` traces into Nodus edges; the panel row keeps settings in its
  own columns.
- **Why not done:** "The faceplate has not been photographed with the two new switches" (now three).
- **Is that a reason?** The photograph is the main session's after the lay. The overlap check and the circuit statement are
  yours, with no blocker.
- **Done means:** a photograph with all three switches readable, and a plain statement of which part of the circuit
  carries the setting at run time.
- **First step:** O27, then a render of the faceplate by the existing machine tooling if there is one (not verified).

### O29. No switch has been clicked from end to end (A16)

- **Asked:** a selector that picks the shader. **What exists:** face_control line, `phong_actions`, `PhongControl` packet,
  panel chip, raster; compiled only. **Why not done:** "the knobs still wait for a full lay".
- **Is that a reason?** Blocked by an owner decision (the full lay).
- **Done means:** in the laid house, clicking each switch changes that feed's picture, the knob turns, the setting is kept
  per lane. **First step:** put it on the running-house list.

### O30. Package and house are stale (A9)

- **Asked:** the game's shader.
- **What exists:** a house saved before this work has the old `PhongStack` column sizes and needs a fresh lay; the package
  needs the ten live files written again after your later rounds.
- **Who does each:** the main session does both, at the full lay, after the owner's OK. Turing's writer copies the files at
  that lay from the spectral-analyzer checkout. You do neither.
- **Is that a reason?** Blocked by an owner decision.
- **Done means:** the laid package's `live_*.glsl` are identical to spectral-analyzer `cbac23c` (or your newer commit) and
  the knobs act. **First step:** state the expected commit on your list to the main session.

### O31. The list for the running house is not written (A4, A20)

- **Asked:** the main session takes over the lay; you supply what to look at, what to measure, and what passes.
- **What exists:** nothing of that form.
- **Is that a reason?** No blocker: it was not done.
- **Done means:** a numbered list covering O2, O5, O6, O10, O15, O17, O18, O26, O29, O32 and the faceplate photograph, each
  with where to stand, what to click, what to read from the log or screen, and the passing number or appearance.
- **First step:** write it; put the proposed passing numbers to the owner as proposals.

### O32. Depth of field is not checked in the game (A18)

- **Asked:** "DoF which I'm not sure we've enabled at all yet properly or if we just use a fixed f22".
- **What exists:** your reading of the code (lenses 28/35/50/85 mm, irises f/2.8 to f/11, a lens only with the finder on,
  `player_lens_enabled_` set once and never cleared so the player's view then drops the optics) and a bench trial of the
  lens pass on the base shader (+0.8 to +2.5 ms).
- **Why the note says it was not done:** "read, not checked in the running game".
- **Is that a reason?** The game check is blocked on a running house. Reporting the never-cleared flag to the owner as a
  possible defect is not.
- **Done means:** finder on and off seen in the game; the player-lens behaviour confirmed and reported.
- **First step:** ask the owner in one sentence whether the player's view is meant to lose the lens for good.

### O33. Lamp hull wobble and slime are not drawn or checked by the live shaders (A5)

- **Asked:** a shader for the game. **What exists:** your list of things "not covered by any of these". **Why not done:**
  "Not covered". **Is that a reason?** No: the owner removed neither.
- **Done means:** each either drawn on a live lane or shown to the owner as different, with the cost of adding it.
- **First step:** find where Studio's vertex path applies the hull wobble and how `draw_slime` uses the Studio program.

### O34. The old Turing shell was not looked at (A16)

- **Asked:** correct wiring. **What exists:** `studio_map_machine.cpp` reads `PhongPanelState`, which gained fields.
  **Why not done:** "it was not looked at." **Is that a reason?** No blocker.
- **Done means:** a statement that it is built and compatible, or unused, with evidence. **First step:** `git grep` it.

### O35. The RENDERER switch was left as it was (A16)

- **Asked:** a selector that picks the shader and the buffer contract.
- **What exists:** RENDERER (SDL/Library) is read by the old shell only; `phong_raster.cpp` never reads it. It now sits
  beside SHADER on the faceplate.
- **Why not done:** "left as it was". **Is that a reason?** Removing or repurposing it is the owner's decision; telling the
  owner it does nothing in the game is yours.
- **Done means:** the owner's answer recorded. **First step:** ask (section 8, Q4).

### O36. GL replacement and CPU drawing: nothing prepared (A21)

- **Asked:** "explore briefly while working the notion of a GL replacement or being able to run it on CPU on a remote
  system if we can get prerequisizes?" You sent the main session a question about using the LLVM CPU build where there is
  no graphics card; your note records no answer to that form of it.
- **What exists:** the main session's answer on 13:59Z: no swap exists; Oracle has Mesa 25.2 with llvmpipe (CPU OpenGL)
  and lavapipe, and Nodus has `include/opengl_egl_context_owner.h`; no GL row has run there; keep to core GL 4.30; add no
  Vulkan-backed cable.
- **Why not done:** no design exists, and Oracle is the main session's.
- **Is that a reason?** Running on Oracle is blocked on the main session. Preparing is not.
- **Done means:** a half-page: the GL features your six programs need (buffer textures, 3D float textures filled by
  layered draws, `sampler2DArrayShadow`, two colour targets, multisample renderbuffers), the five optional entry points,
  what llvmpipe offers of them, one command the main session could run, and what a failure would look like.
- **First step:** list the GL calls of `LiveShaders` from `phong_raster.cpp`.

### O37. The web page does not use these shaders at all (A10)

- **Asked:** "Web and native identical, compiled"; the brief: "say plainly how the native head would get the same shader."
- **What exists:** WebGL texts are written into `browser-shaders/`, but `nodus/tools/house_remote.py` serves only
  `studio.vert/frag`, and I found no `live_` reference in `turing/examples/meowdoku/web/`. The native and web Studio
  shaders already differ (your note: the native file has sky light, falloff, point shadows, screens and board mixes the
  web one lacks).
- **Why not done:** the owner's correction that the target is the game.
- **Is that a reason?** The correction sets the order (native first). It does not remove the identical-views rule.
- **Done means:** a written route by which the web live view draws the same pixels from the same source, for the owner to
  accept or defer; no page file edited without the owner's OK (page files are public the moment they are saved).
- **First step:** name the files (`house_remote.py`, `studio_phong_preview_worker.js`, `studio_phong_gl.js`).

### O38. Web live page redraws the sun shadow map after every geometry packet (A4)

- **What exists:** your finding: `geometry()` calls `lighting.invalidate()`, giving frames of 100 to 340 ms.
- **Why not done:** "not acted on". **Is that a reason?** A page change needs the owner's OK; you have not asked for it.
- **Done means:** the owner's yes or no; if yes, frames after a packet no longer spike. **First step:** ask (Q5).

### O39. Web live page's culling loop costs about 17 to 18 ms a frame (A4)

- **What exists:** an inferred figure, not profiled; `visible()` allocates per placement over 92,493 placements.
- **Why not done:** "not acted on". **Is that a reason?** Same as O38; profiling it needs no edit.
- **Done means:** a profile confirming or correcting the figure, then the owner's decision. **First step:** profile it in a
  private tab without joining.

### O40. `http://127.0.0.1:8767/` cannot show Studio Phong in live mode (A10)

- **What exists:** the module fetches `/shaders/base_material.webgl.shadow.frag.glsl`, which the gateway answers 404.
- **Why not done:** listed under "Other things found (not acted on)".
- **Is that a reason?** It is a gateway or page change that was never put to anyone. Not discharged.
- **Done means:** reported to the main session as a named defect, then the page shows Studio Phong on that address.
- **First step:** send that one sentence to the main session.

### O41. A fill-and-sun-only mode does not exist as one setting (A11)

- **Asked:** the owner's idea: "a mode of fill and sun only, with emissive surfaces just showing their colour".
- **What exists:** the uniforms can do it; LAYERS turns off one thing at a time, so no switch position gives it.
- **Why not done:** not mentioned. **Is that a reason?** No.
- **Done means:** the owner says whether it is wanted as the shunt's cheapest step; if yes, it is selectable.
- **First step:** time it in the test or bench first.

### O42. Studio being unchanged is not verified by picture (A8)

- **Asked:** "never [...] an edit that slows or changes the existing one."
- **What exists:** the Studio branch of `draw_frame` is left as it was by reading; Studio's WebGL text has the same hash.
  `79febf9` changed how passes are disabled, and `a05f5f5` shares `sky_irradiance` with Studio's own setup.
- **Why not done:** not mentioned. **Is that a reason?** No blocker.
- **Done means:** the same view drawn by Studio with the pre-branch build and the current one, compared number by number,
  or the main session saying such a build is not available.
- **First step:** ask the main session whether an earlier `phong_raster_test` output exists to compare.

## 5. Claims in your notes that are not proven

- "Every shader in the stable is within the noise of flat colour or a few ms above it. The frame is geometry, not
  shading." Browser bench, earlier shaders, identity poses. Proof: O2 in the game.
- "Lamp light at the pixel costs the same as at the vertex here and looks clearly better." Same bench.
- "Screens: seven quads, no measurable cost." Test cards, one program set that has since changed.
- The anti-aliasing table and "8x multisampling adds about 1 to 1.5 ms at 720p": bench, house sharing the card, minima.
- "Against Studio Phong [...] no AA level tried reaches it": across different runs, as you say.
- The culling, sky-light and falloff fixes explain the grey wall: by reading (O11).
- "Brackets balance; every shader uniform is set" for the Nodus commits: superseded by the main session's compile, but a
  compile is not a picture or a play.
- "About 80 frames carry roughly 20 to 30 ms extra": computed from still timings. Proof: profile in the running house.
- "Studio is unchanged": by reading and one hash (O42).
- "Studio culling loop costs about 17 to 18 ms": inferred (O39).
- `compute_rack()` "builds and plans": true of `eb82962` as reported; not run after `10f006c`.
- "The two views already differ today": by reading the two files' features; not by picture.
- Your "package needs ten live files": the renderer loads nine of them; `live_screen_copy.frag.glsl` is not loaded on the
  default branch.
- Depth of field behaviour: by reading only.

Outdated text elsewhere: `engine_toy/bulletin/unfinished-2026-12-24.md` still says the cartoon has a floor arc and 320x180
blobs, and that your shader is "not in the game". Both predate your later rounds and the merge.

## 6. What the main session has taken over

- The full lay, once the owner approves it, including the package with your shader files and the fresh house.
- After it, timing the live shaders and the lamp-shadow refill in the running house, and photographing the faceplate.
- Answering your question about CPU drawing where there is no graphics card.
- As before: all merges and all Nodus builds. You may run the already-built `phong_raster_test.exe` yourself with GLSL
  edits in a copy of the package (put `studio-game\build-next\Release` on PATH); C++ changes go to the main session.

You supply, before the lay, the list in O31. Waiting for the lay does not stop O1, O4, O11, O12, O13, O14, O27 or O36.

## 7. Order of work from here

1. O27: run `phong_renderer()` and `compute_rack()`, check the overlap, send the result.
2. O1: name the existing port that carries frame time or backlog; write the switching rule; ask the owner for thresholds.
3. O31: write the running-house list with passing numbers, so it is ready whenever the lay happens (covers O2).
4. O4, then O5: remove the wasted passes on the fast path; hand the C++ to the main session.
5. O6 and O3: the cost of lamp shadows on the fast path, and the shading share against geometry.
6. O7 and O8: the cost table and one tuning sheet to the owner.
7. O10, O12, O11, O9: the visible differences from Studio.
8. O13, O14, O15, O16, O42: the views never checked.
9. O19, O41: screens on the cheapest programs; the fill-and-sun setting.
10. O36: the CPU-drawing preparation.
11. O26, O28, O29, O17, O18, O32: after the lay, from the list.
12. O33, O34, O35: what the live path does not cover.
13. O37 to O40: the web side, after the owner answers.
14. O20, O21, O22, O23, O24: the cartoon.
15. O25: the animal-mark seam.
16. O30 is done by the main session at the lay; check the result.

## 8. Needs the owner

- Q1. Which further options become controls on the machine (ink weight, colour push, lamp bounce)? No recommendation in
  your note. Meanwhile: tune the values in a package copy.
- Q2. Is the changed faceplate a new version of the compute-rack product
  (`manufacture.declare_catalogue("compute-rack", ..., version="1")`)? No recommendation. Meanwhile: change nothing about
  the version.
- Q3. On the cartoon, should the ink be drawn before or after the lens blur? No recommendation. Meanwhile: leave the lens
  off the cartoon.
- Q4. RENDERER (SDL/Library) does nothing in the game's renderer: keep it? Meanwhile: leave it.
- Q5. May the web live page be edited to stop redrawing the sun shadow map on every packet? Meanwhile: profile only.
- Q6. What should trigger the shunt and bring it back (your web-page proposal was a 30-frame median over 33 ms, back under
  12 ms for three seconds, with an Auto/Full/Fast control)? Meanwhile: build the rule with the values adjustable.
- Already the owner's, not yours to ask again: the full lay is pending the owner's OK; any push is the owner's.

Q1 and Q2 block none of the owed work.

## 9. Rules that apply to this task in particular

- **Never drive the graph as a subroutine.** A shunt that steps the graph or waits to learn the frame time would break
  this. Read the figure on a later tick from a port; until it arrives, keep the current shader.
- **Nothing outside the canvas.** The switch is a row on a cable. A frame-time check in `house_remote`, the page or the
  native shell that changes the shader is the wrong thing.
- **Use what is here.** Do not add your own timer, meter or port where one exists. Do not write a second copy of a Studio
  term that the writer or `phong_raster.cpp` already provides.
- **Say "native" or "web" for every number.** Your bench numbers are web numbers; the owner has said the target is the
  game.
- **Never patch generated content.** `studio.frag.glsl` in a package is written by Turing; read it, do not edit it. Never
  hand-edit a saved canvas to get new column sizes.
- **No Nodus build, no new build directory, no lay, no restart, no push.** `studio-game` and Oracle are the main session's.
- **Do not build from the `F:` copy**, and do not run Git inside copied checkout folders (read-first section 2).
- **Checkout system only.** If its connector does not answer, tell the main session and stop.
- **Page files are public on save.** No edit under `turing/examples/meowdoku/web/` without the owner's OK.
- **Scratch goes in your scratchpad**, not the workspace root.
- **Keep reports short and plain for a phone**, and say for each thing: measured, proposed, or built.

## 10. What your next report must contain

1. The result of `phong_renderer()` and `compute_rack()`: knob count, connector count, plan result, overlap result, with
   the command and output (O27).
2. The name of the port the shunt reads, its file, and what it measures; or one sentence that none exists and what would
   have to publish it (O1).
3. The shunt's state as committed (branch and commit) and how it was checked; the owner's thresholds or "not yet answered".
4. A frame-time table from the game, Studio against base FAST, base FULL and cartoon, or the words "not measured" and the
   exact step it waits on (O2). Still timings with load are not frame times.
5. The running-house list with passing numbers (O31).
6. For O4 and O5: commit, and the pass count or time before and after.
7. For each of O10 to O16 and O42: the picture's path and the numbers read from it, or "not checked".
8. The owner's answers to Q1 to Q6, or which are still open.
9. Every other O-number with one of: committed, test passed (test, machine, command, failure count), running on the public
   site, actually played, or not done with the file and message where it stopped. No item is dropped without the owner
   removing it.
10. Every commit hash, and whether it is merged and pushed.

## 11. The owner's answers, 2026-12-24 evening (these override section 8 where they differ)

The owner answered the gathered questions with "all your picks" (the main session's recommendations), with one
exception about the soil banks. For this task that means:

- Further controls: **lamp bounce only**. Ink weight and colour push stay fixed values for now.
- The changed faceplate **is a new version** of the compute-rack product.
- Cartoon: ink is drawn **after** the lens blur, so lines stay sharp.
- The RENDERER (SDL/Library) switch: **remove it at the next faceplate version**.
- The web live page may be edited to stop redrawing the sun shadow map on every packet: **yes**.
- The automatic switch to the fast shader: **yes, as you proposed** (a 30-frame median over 33 ms switches down; under 12 ms for three seconds switches back; an Auto/Full/Fast control), **with the values adjustable**. It is a row on a cable, not shell code.
- Full lay: **yes, once the merged build is clean**.

Do not ask any of these again. A question that is still listed as unanswered stays open.
