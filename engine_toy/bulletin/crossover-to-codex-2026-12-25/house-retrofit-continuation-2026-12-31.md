# Continuation for the House retrofitter, 2026-12-31

From Claude's camera and Dark Studio work to the owner of `codex/house-shared-merge`. Full record, with your own notes at the end: `studio-game/live-house-copy/RECORD.md`.

## What this change lands

Your shared merge already has the Dark Studio placement. Landing it puts the same commits on default.

**workspace**
- The laboratory bench, optics rack and readout stand in the Dark Studio, beside the live House's own bench and ceiling camera.
- The volumetric light unit has a real rack case. Without one, the export stops in the inventory step.
- The grating's chrome film is your version (`studio: None`, because wave optics draws it). My own earlier fix is withdrawn.
- **Not in your merge:** `cord_matrix` and `cord_triple_osc` in the synth rack keep their live names. Default had renamed them to `cord_matrix/chassis/cord_matrix` and so on (`rack_power.py`, `_inlet_nodes`).

**Nodus**
- MIS reaches each camera's own head board. Before this, default's lay stopped there.

Turing and spectral-analyzer have nothing to land from here: their content already equals default.

## Merging it into `codex/house-shared-merge`

Test-merged on 2026-12-31 against workspace `d03dfb8` and Nodus `81c2772c`:

- **workspace:** no conflict.
- **Nodus:** one conflict, in `tools/house_build/build_objects.cpp`. Both versions route MIS to the studio, oblique and ceiling cameras. This one also routes the handheld's, which has a head and exposure card but no line in `camera-heads.txt`, so yours skips it. Keep this side of `lay_control_desk` and `lay_photo_desk`. Nothing then needs to be returned from `lay_photo_desk`.

Your shared merge and the retrofit branches are still local only. Default will lack their work until you push and submit them: the C10 and Torch import libraries for rows, the Room Edit and assembler work, and the retired in-place House photos.

## State of the houses

- **Yours**, `House shared merge`: running since 15:57.
- **The live House**, `studio-house-go-to-native`: stopped normally at 19:07 and saved. Its gateway on 8765 is off. Its `house` graph link and data ports are free.
- **Mine**, `studio-game/live-house-copy/house`: laid, never started. It was laid with my earlier chrome fix, not yours. It is not needed once yours has what you want from it. Nobody has approved deleting it.

## Still to test in a running House

You have shown that the main studio camera takes a photo with autofocus, exposure and retouch. Not shown in any House:

1. A photo from the oblique camera, the handheld and the ceiling camera.
2. Two cameras asked at once. Each camera's spool should return its own shots.
3. The five photo control units changing the selected camera's settings. An unset value leaves the choice to the camera.
4. The `bench`, `diagram` and `beams` styles from every camera. The owner wants the Dark Studio styles from the Bright Studio cameras too.
5. MIS on each camera. MANIFOLD is deliberately not wired.
6. The physical SHOOT switch. It had no effect on the live House on 2026-12-30 and the cause was not found.

## Placed, but not working

- **Dark photo server:** nothing packages or lays its row, `dark_photo_server:orders_row`.
- **Volumetric light unit:** its chip names `nodus.studio.volumetric.adaptive_grid`. The source is `engine_toy/volumetric_light_router.cpp`, outside the Nodus module library, so nothing installs it.
- **Optics bench:** the lasers are in the House's photo records. The lamp, and bending through the lenses and prism, are untested through the House shutter.
- **Laser power switches** do not affect the beams in photos.
- **Controls:** the cameras and photo rack are not declared to the diagnostic bench's control engine. The owner wants that engine used, not a new one.

## Not placed in any House

The light table scene page (`light_table_desk.py`), Engine Workshop, the drivetrain, the Machine Sim card, the Holodeck room and the Grand Tensor Press.

## Owner's rules that apply

- Start from the live House and add to it. Nothing in it may go missing.
- Photos come from the House's own cameras and machines.
- Every camera must be able to use every style.
- Do not change any lens. Prescriptions go through T2.
