# Light table in Studio: continuation report (2026-12-05)

Studio is the presentation engine for every finished image, in Phong, in ray
tracing, or both (owner, 2026-12-05). The light table enters Studio as an
*optics station*: missing pieces added to Studio's existing objects, not a new
engine or a separate job writer. This file says what exists, where it is,
what was checked, and what comes next.

## Where the work is

| Repository | Branch | Commit | State |
|---|---|---|---|
| turing (SpeakToMe checkout 17) | `claude/studio-light-table` | `be0fc375c166587b1f0dc32bf828faab9a371482` | Review `b86b6b26cf5e4802a58eea0e5bdf138e` open against `main`; branch deleted when it lands |
| nogodsnomasters (this repo) | `nogodsnomasters` | `0aa0dc2` (engine_toy) | Pushed with this report |

Checkout folder:
`C:/dev/Powershell/srv/state/content/checkouts/17/turing/claude__studio-light-table`.
Edit it only through the SpeakToMe checkout tools (`checkout_edit`,
`checkout_commit`); plain git there fails with "dubious ownership".

## The owner's direction (verbatim where it binds)

- "studio ... is the engine that's going to be used for any and all finished
  presentation of image in phong or in ray tracing or in some combination ...
  do it the way it is already done we are just adding missing pieces, an optics
  station ... the little laser glows in phong and it glows in ray traced photos
  of the scene"
- "there is already a trigger sequencer next to the product stage table you
  can use for supply of signal to the bench and the house lights and the
  flashes" (the stage programmer desk and its camera trigger grid)
- "in doing this you are implicitly responsible for making the union between
  machine sim object definitions and the marble studio objects"
- Earlier, still binding: optics in Studio are T2 parametric (no invented lens
  or prism tessellation); no REST for this, code goes into Studio; lasers fire
  on the camera software's trigger timing, Studio lights on the flash; no
  native builds without approval.

## The union: one part definition, two consumers

engine_toy `light_table_parts.LIGHT_TABLE_PARTS` is the only definition of a
light-table part. Studio holds no dimension, material or declaration of its
own.

- `engine_toy/studio_parts.py` exports every part as a Studio object
  (`SCHEMA = engine_toy.light-table-studio-parts.v1`, metres, Y up, origin on
  the contact face):
  - `triangles`: engine_mesh's own mesh of the machine graph, with the body
    each triangle belongs to. Vertices rounded to 1e-9 m (keeps the 12.7 um
    foil exact), normals to 1e-5. The catalogue is about 1.6 MB.
  - `bodies`: every graph node and every drawn member edge: identity, role,
    machine material, the Studio catalogue material the bridge declares, and
    the node declarations (`emitter`, `optic`, `apertures`,
    `context_spheres`, `screen`, `sensor`, `optical_axis`, `drawn_by`).
  - `ports`: every declared port (ground anchor, `fixture-mount`, `deck`,
    apertures, contacts).
  - `VARIANTS`: parameter values the Studio chooses from, one entry per value:
    the three laser profiles (`laser_633nm_HeNe`, `laser_532nm_green`,
    `laser_405nm_violet`) and `optical-housing/plano-convex-f100`.
  - A meshed body whose material has no Studio record is refused. Add the
    record to `studio_materials.BRIDGE` first.
- `engine_toy/studio_materials.py`: `black_anodize`, `aluminum_mirror` and
  `blackened_steel` now name their Studio records (previously `None`).
- turing `examples/meowdoku/material_catalog.py`: those three rows appended
  as `BENCH_HARDWARE`, each the bridge's `transport_row` of the optical record.
  `web_export.register_material_catalog` registers them after every older row
  through the declared tuple, so saved material IDs do not move.
- turing `examples/meowdoku/web_export.py` writes
  `assets["lightTableParts"] = studio_part_catalog()`. engine_toy is found
  beside the turing repository (`parents[3]`, the scroller.py rule).

## Studio side (turing `examples/meowdoku/web`)

- `marble_optics_station.js` (new):
  - `validateOpticsStation`: `{version:1, bench, parts:[{id, part, enabled,
    support: bench|table|part, mount, x, z, yaw, level}]}`, at most 32 parts,
    no mount loops; x and z are 0 on a mount.
  - `opticsCatalogue`: checks the exported catalogue; throws "re-export them
    from engine_toy (web_export.py)" when it is missing.
  - `opticsBenchLayout` / `opticsBenchFaces`: the bench is the stage
    programmer desk's twin at the front-left (steel frame, black felt top).
  - `opticsPlacements`: a part on the table stands at `TABLE_TOP_Y`; on the
    bench at the bench top; on a part, its ground anchor lands on that part's
    single `fixture-mount` or `deck` port (the `light_table_scene.port_landing`
    precedent). Yaw only.
  - `opticsStationGeometry`: faces from the machine meshes in their bridged
    Studio materials; the laser's emitting body uses its own emitter row;
    placed `elements` (optic, apertures, context spheres, emitter, screen) with
    their frames.
  - `writeOpticsEmitterRows`, `opticsEmissionRecords`, `opticsReceivers`
    (`laser:<id>`), `opticsTablePartAt` (pick for dragging).
  - `createOpticsStationControls`: bench switch, parts pile picker, "Take from
    the parts pile", per part Shown / Stands on / X / Z / Yaw / Level /
    "Return to the pile", and `placeOnTable(id,x,z)` for the setup view.
- `marble_materials.js`: `STUDIO_OPTICS_MATERIAL_BASE = 284`, 32 rows;
  `STUDIO_SCENE_MATERIAL_BASE` moves to 316. Saved layouts ending at the old
  bases (284, 316) still pass the layout check; only authored rows restore.
- `marble_studio_lighting.js` / `marble_lighting_profiles.js`: the station is
  part of the lighting profile (`opticsStation`), a Room B override root, and
  its controls sit in a new "Optics station" section of `marble_studio.html`.
- `studio_scene_builder.js`: `createStudioSceneGeometry` builds the station
  (stage group); `buildStudioPhotoFixtures` collects its faces; 
  `packStudioPhotoParts` writes the laser emitter rows, keeps them out of the
  glow scaling, adds their named emitter records, and emits
  `optics_receiver_candidates` (`laser:<id>`, `frame_gain: true`) and
  `optical_elements` (frame origin in metres).
- `marble_studio.js`:
  - loads the catalogue at boot and passes it everywhere the builder runs;
  - draws the station with the table mesh and rebuilds it on station change;
  - writes the laser rows each frame; a laser patched in the trigger grid
    follows its routed signal in the manual-flash replay, an unpatched one
    stays on;
  - texstack emit_gain init covers the optics rows;
  - adds `laser:<id>` receivers to the trigger grid;
  - table setup view: press on a part standing on the table and drag it; it
    snaps to the breadboard grid (`snapToGrid`, the grid-pitch control).
- `marble_photo.js`: routed `laser:` receivers become `trigger_emitters`.
- `marble_studio_agent.js`: the agent path uses the same catalogue.
- `marble_studio_scene_asset.js`: `optics/` is an accepted draw owner.

## Server fix (pre-existing refusal)

`examples/meowdoku/marble_photo.py` accepted only
`{material, receiver: shop:<digits>, gain}` with a Shop material. That refused
two things the page already sent: Studio-light triggers (`studio:<n>`,
`frame_gain: true`) and Shop fixtures, whose IDs are `[a-zA-Z0-9-]` strings.
It now accepts the grid's receivers: `studio:<n>`, `shop:<id>`, `laser:<id>`,
each with either a numeric `gain` or `frame_gain: true`. A `shop:` receiver
must be a Shop-cutoff material, and no other receiver may be. The worker
(`spectral-analyzer/camera_designer/marble_preview_worker.py`
`_timed_exposure_program`) already honoured `frame_gain`; it was not changed.

## Checks run (2026-12-05)

- `node --experimental-default-type=module --check` on every edited web module:
  clean.
- Optics station against the real engine_toy catalogue (scratch node check,
  not committed): 5 parts placed; the laser lands on the post at
  `TABLE_TOP_Y + 0.0762 m / unitM`; 2532 faces, every part triangle drawn
  once; the 532 nm laser row is (0, 2, 0) at level 2; gain 0 darkens it;
  receivers `['laser:p2']`; picking finds the right table part; bench-off and
  mount loops are refused.
- `tests/meowdoku_studio_scene_builder_check.mjs`: fails at the "captured"
  scene hash **identically on the untouched branch head** (pre-existing). With
  that assertion turned into a print, all four cases give the same output
  before and after this work, and the rest of the check passes.
- `tests/test_meowdoku_marble_photo.py -k "timed_shop_trigger or
  every_trigger_grid"`: 2 passed (the old Shop path and the new
  all-receivers test). Run with `C:/dev/Powershell/srv/python/python.exe`,
  `SPEAKTOME_REPO=C:/dev/Powershell/speaktome`,
  `PYTHONPATH=C:/dev/Powershell/spectral-analyzer`,
  `SPECTRAL_TENSOR_BACKEND=abstract` (the checkout has no siblings beside it).
- engine_toy `tests/test_studio_parts.py`, `test_light_table_parts.py`,
  `test_light_table_scene.py`: 41 passed.

## Not done, and why

- **No picture yet.** The full asset export (`web_export.export_assets`) and
  the Studio page need `spectral-analyzer` and `engine_toy` beside the turing
  folder. The SpeakToMe checkout layout does not have them, so `assets.json`
  was not re-exported and the page was not run. First step after landing:
  re-export the assets in the served tree, open Studio, turn on the bench, put
  a laser on a post on the table, and photograph it in Phong and in a ray
  photo.
- **Lasers are not Phong lights.** They glow (emission rows) but are not
  registered in the Phong light list: the only shapes there are area lights
  with fixed cones, which would light the room in every direction. They
  become lights with the laser's angular law (plan step 3, emitters carry
  their `RayBundleContract` law into the light list).
- **The prism is invisible in Phong.** `equilateral-prism` is `drawn_by:
  studio-optic` with no triangles. By the earlier decision Studio does not
  tessellate optics; a Phong presentation of T2 optics is still open.
- **The worker ignores `optical_elements`.** The server validator does not
  copy them yet. Next: install the placed lens as a native T2 parametric
  context (the lens kind exists natively, but its frame is fixed on the X
  axis; plan step 1b). The prism needs a native planar-face kind: **ask before
  any native build.**
- **Beam heights differ between mounts.** Post heights are machine
  parameters; the station does not yet align optical axes across parts.
- **Re-export timing.** Studio refuses to boot without
  `assets.lightTableParts`, the same way it refuses a missing material. The
  served assets must be re-exported when this lands.

## Next steps, in order

1. When review `b86b6b26` lands, re-export assets in the served tree and take
   the Phong and ray pictures of one laser on a post.
2. Rung 1 of the three-laser plan: one laser -> lens (T2) -> aperture (T4) ->
   gobo screen, placed with the station, fired from the trigger grid.
3. Worker: accept and install `optical_elements` as T2 contexts (lens in any
   frame first).
4. Laser angular law into the Phong light list; beam footprints.
5. Prism T2 kind (native build needs approval), then rungs 2 and 3.
6. Optical-axis alignment helper in the table setup view (beam heights).

## Related

- Plan: `C:/Users/alber/.claude/plans/fluffy-dreaming-acorn-of-978131fe-e6e5-473a-a93b-9b07e4f721a6.md`
- Proposed card: metered flash quench (task_f3bb507a).
- Open decision: the native T1 spread-law fix.
