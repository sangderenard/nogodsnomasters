# Continuation for the House retrofitter, 2026-12-31

From Claude's camera and Dark Studio work to the owner of `codex/house-shared-merge`. Full record, with your own notes at the end: `studio-game/live-house-copy/RECORD.md`.

## What this change lands

Your shared merge already has the Dark Studio placement. Landing it puts the same commits on default.

**workspace**
- The laboratory bench, optics rack and readout stand in the Dark Studio, beside the live House's own bench and ceiling camera.
- The volumetric light unit has a real rack case. Without one, the export stops in the inventory step.
- The grating's chrome film is your version (`studio: None`, because wave optics draws it). My own earlier fix is withdrawn.
- **Not in your merge:** `cord_matrix` and `cord_triple_osc` in the synth rack keep their live names. Default had renamed them to `cord_matrix/chassis/cord_matrix` and so on (`rack_power.py`, `_inlet_nodes`).

- **Not in your merge:** each photo control unit declares its knobs to the diagnostic bench's control engine, with the engine's own `map_bench_scalar` record: what a detent does, and by how much.

**Turing**
- The packager writes those records. A `photo_setting` record now also carries the knob's two end stops.

**Nodus**
- MIS has a pressable button on the studio, oblique and handheld cameras, each cabled to its own head board. The ceiling camera has no MIS button.
- All 48 photo settings knobs are registered on the control desk. Before this none were, in your House or mine: they had a place but no route, and the lay skipped them without a word. A photo knob with no record now stops the lay.
- A knob turned past its end stop stays at it, so it cannot set a value the shutter would refuse.

You found the missing MIS registration in `5347c88e`. That review was withdrawn, and this replaces it. A lay made with these changes was read back: 3 of 3 MIS buttons and 48 of 48 knobs. Nothing has been pressed in a running House yet.

Spectral-analyzer has nothing to land from here.

## Merging it into `codex/house-shared-merge`

- **workspace and Turing:** no conflict.
- **Nodus:** conflicts in `tools/house_build/build_objects.cpp`. Keep this side of `lay_control_desk`, `lay_photo_desk` and `lay_photo_settings`. Your merge covers MIS on the studio and oblique cameras. This one adds the handheld, which has a head and exposure card but no line in `camera-heads.txt`.
- **Make the House package again** before the next lay. The lay refuses a package without the new records.

Your shared merge and the retrofit branches are still local only. Default will lack their work until you push and submit them: the C10 and Torch import libraries for rows, the Room Edit and assembler work, and the retired in-place House photos.

## State of the houses

- **Yours**, `House shared merge`: you reported it stopped on the evening of 2026-12-31.
- **The live House**, `studio-house-go-to-native`: stopped normally at 19:07 and saved. Its gateway on 8765 is off. Its `house` graph link and data ports are free.
- **Mine**, `studio-game/live-house-copy/house`: laid, never started. Its package has my earlier chrome fix and no knob records. It is not needed once yours has what you want from it. Nobody has approved deleting it.

## Still to test in a running House

You have shown that the main studio camera takes a photo with autofocus, exposure and retouch. Not shown in any House:

1. A photo from the oblique camera, the handheld and the ceiling camera.
2. Two cameras asked at once. Each camera's spool should return its own shots.
3. Turning the knobs of the five photo control units, and seeing them change the selected camera's settings. An unset value leaves the choice to the camera.
4. The `bench`, `diagram` and `beams` styles from every camera. The owner wants the Dark Studio styles from the Bright Studio cameras too.
5. MIS on each camera. MANIFOLD is deliberately not wired: the shutter refuses it.
6. The physical SHOOT switch. It is registered on the control desk, but had no effect on the live House on 2026-12-30. The cause was not found.

## Placed, but not working

- **Spectral's compiled module is out of date in both Houses.** `_spectral_kernels.cp311-win_amd64.pyd` in your shared checkout and in mine is from 2026-12-06 and has no volume march stage. The Dark Studio styles fail with it (`TRI_PARAM_SURFACE_VOLUME_MARCH`). The one in `srv/state/products/release-20261230-214025-4f5b4d20/source/spectral-analyzer` has it, and the styles' tests pass with it.
- **Dark photo server:** nothing packages or lays its row, `dark_photo_server:orders_row`.
- **Volumetric light unit:** its chip names `nodus.studio.volumetric.adaptive_grid`. The source is `engine_toy/volumetric_light_router.cpp`, outside the Nodus module library, so nothing installs it.
- **Optics bench:** the lasers are in the House's photo records. The lamp, and bending through the lenses and prism, are untested through the House shutter.
- **Laser power switches** do not affect the beams in photos.
- **Controls:** the photo control units now use the diagnostic bench's control engine. The camera bodies and the lamp dimmer still have their own routes, and none of them has the bench's V view. The owner wants that engine used, not a new one.

## Not placed in any House

The light table scene page (`light_table_desk.py`), Engine Workshop, the drivetrain, the Machine Sim card, the Holodeck room and the Grand Tensor Press.

## Owner's rules that apply

- Start from the live House and add to it. Nothing in it may go missing.
- Photos come from the House's own cameras and machines.
- Every camera must be able to use every style.
- Do not change any lens. Prescriptions go through T2.
