# Telemetry drone and Light Table handoff

This branch preserves the Light Table fold-joint bench prototype, its measurements, and the mechanical source-cowl concept. The reference spacecraft is the **raised-camera-ring telemetry drone** in `Survey-drone.png`. The full spacecraft is still an integration project. A studio photograph, a placed machine graph, a native optical measurement, and an operating vehicle are separate milestones.

## Identify the reference drone first

The central visual reference is the telemetry drone with the elevated black stay cage and camera drum. The forward survey head is the olive multi-aperture instrument. Its visible light panels are fixed around the adapter and the compact guide heads sit around the body. Use `F:/scratch/front-panel-servo/verification/drone-studio/dock-survey/spin/share/Survey-drone.png`, its adjacent JSON, and the mesh files under `share/geometry`. The original render was produced by `F:/scratch/front-panel-servo/verification/drone-studio/show-stage.py` using `drone_camera_drum.prepare()` and `poses()`. The pose adds the original carousel and its head offsets to the individual stored meshes. The photo manifest has 21 mesh groups. A reconstruction should match that group inventory before producing comparison photographs.

The `spin/snub/spider-drone.json` save is a different assembly checkpoint. It contains the full five-line survey receiver and head hardware at the older seat. It was the source of the early installed source layout and the wrong side photograph. `telemetry-drone-installed.json` beside it is a derivative of that checkpoint. Do not substitute either graph for the published raised-ring assembly when showing the reference drone. The corrected shots use the original publication geometry and its pose recipe. The visible source block in the corrected overlay is registered to the raised front camera's collector, at `[0, 0.370, 0.286]` metres in the Studio take.

| Reference artifact | Location under `drone-studio/dock-survey/spin/share` | What it proves |
| --- | --- | --- |
| Reference drone and matching head | `Survey-drone.png`, `Forward-optics.png`, `geometry/forward.npz`, `geometry/forward.json` | Finished visual references, with the saved head and camera-drum packaging |
| Corrected side view and laser placement | `Telemetry-drone-original-side.png`, `Telemetry-drone-original-bank-overlay.png`, `Telemetry-five-laser-isolated-side.png` | Render of the original aircraft with the authored five-pen bank registered behind the head. The overlay reveals otherwise occluded geometry |
| Tilted cowl study | `Telemetry-drone-cowl-overlay.png`, `Telemetry-cowl-detail.png`, `Telemetry-cowl-v1.json` | Optional finned jacket geometry and candidate pose. Mechanical integration, coolant routing, and optical clearance are pending |
| Five auxiliary heads | `aux-camera-ir-inventory.json` and `geometry/{left,right,rear,high,low}.{json,npz}` | Published meshes for all five 850 nm range packages, their collimators, and separate IR floods |

The full local evidence root is `F:/scratch/front-panel-servo/verification/drone-studio`. The repository carries the small joint assets and reports. Full-resolution spacecraft geometry, historical photographs, optical archives, and cache files remain under the evidence root.

## Fold-joint packaging candidate on the raised ring

The stock fold outlet was modeled coaxial with the front head's rear collar. The actual five-pen bank and finned cowl were placed along the opposite leg. The unmodified head mount had poses with slight sphere clearance, but even the best direct-mount cases crossed the drum crown. The first tested placement to clear the modeled neighboring meshes uses a **15 mm front-head spacer**, a **120° bend**, and a **90° clocking** that raises the cowl above the front mount. Its nearest separations from the conservative 210 mm sphere are **15.3 mm for the fold joint** and **79.7 mm for the cowl and pen assembly**. The spacer is a hollow mating bracket in the preview.

At that fixed bend and clocking, a conservative radial-height envelope check found no contacts through a full yaw revolution against the stationary parts included in the check. The exact local intersection test covers the modeled neighboring meshes on the carousel. This is a geometric packaging result for the documented parts and pose. It excludes harnesses, coolant plumbing, flex, manufacturing variation, and changes to the head gimbal angle. The five-source optical path through the folded connection has not been qualified. The Dark Table optical results in this report refer to the single green bench emitter.

The [front detail](examples/telemetry-fold-packaging-fit/front-close.png) and [whole-drone render](examples/telemetry-fold-packaging-fit/installed-candidate.png) use the raised-ring reference meshes. The [pose](examples/telemetry-fold-packaging-fit/position.json), [shortlist comparison](examples/telemetry-fold-packaging-fit/candidate-comparison.json), and [rotational envelope](examples/telemetry-fold-packaging-fit/rotation-envelope.json) are beside the separate fold, cowl, spacer, and pen-bank triangle files.

## Upright cowl and side return

The later solid-fit check included the raised upper illuminator and its brackets. It supersedes the earlier clearance result for those parts. The new preview uses a 90° fold, 90° clocking, and the original 15 mm test spacer. The cowl sits upright. A compact hood encloses the beam and mirror while leaving the linkage exposed. The stock fold hardware still intersects adjacent structure in this pose.

The [Studio Phong detail](examples/telemetry-side-return-upright/front-close.png) shows the brass return facing directly across the craft. The static mesh check found no return-fitting intersections at this pose, with bounding-box gaps of 55.58 mm to the upper illuminator and 57.03 mm to the front optics. See the [pose and known intersections](examples/telemetry-side-return-upright/position.json). The newer cowl mesh is available [as triangles](examples/telemetry-side-return-upright/coolant-cowl.npz).

The center supply passes through the removable screw cap in a separate sleeve. The dry volume below the cap reserves space for future power, logic, or passive fiber inserts. Coolant passages, pressure, flow, and insert interfaces remain to be implemented. The local tuner at http://127.0.0.1:8947/tuner#telemetry-fold uses this pose as a packaging preview and exposes 56 lens prescriptions. See the [live tuner frame](examples/telemetry-side-return-upright/tuner-front.jpg). The full optical path and rotating fit remain to be verified.

## Drop-in sampler, focus rail and head coupling

The revised packaging preview puts the stock pen driver holder and screw-cap jacket above the fold. A bored coupling below the jacket receives the existing five phase-reference cartridges, relays and collector as a removable group. The original mirror box and its forward assemblies stay at the saved head seat. The existing focus glass moves to the straight rail behind the mirror box. Its material and surface prescriptions are carried over from the archived assembly.

The Light Table graph for the new mounts lives in `drone_telemetry_rack.py`. The focus carriage has a prismatic joint and a structural deck, and the mirror-box collar has its own roll joint. The tuner shows a [posed cutaway](examples/telemetry-fold-removable-rack/tuner-front-cutaway.jpg). The movable carriage and collar are separate mechanical parts, and complete installed articulation remains to be wired and checked.

Run `examples/build_telemetry_fold_rack.py` with the Studio evidence root above to build the local tuner fixture. Pass `--empty-neck` to publish the same layout with the sampler and collector removed. Both builds preserve the saved drone and previous bakes. All existing prescription shapes are reused. Verify ray delivery, cassette clearance, and loaded motion before considering the assembly fit for the drone.

## Three roll drives and the deeper diagram fixture

The roll packaging preview adds a dry motor and two bearing seats beside the canister neck, an open-bore upper spindle bearing around the coolant feed, a driven collar behind the mirror box, and a separate peripheral front-element drive. The coolant jacket and side return are on the fixed side of the top bearing. The three electrical terminal pairs are distinct. These parts use the stock Machine Sim rotary actuator model with direct drive selected for the annular prototype. Rotor balance, coolant sealing, the supported assembly loads and full-travel mesh clearance are open.

`examples/check_telemetry_roll_windings.py` ran the PCB winding circuit and stock rotary joint integration with 50 mA, 35 mA and −15 mA for 20 ms. The modeled unloaded shafts moved +0.0285°, +0.0200° and −0.0086°. This is a component test. The folded tuner still traces a baked pose and has no clocked moving-fixture connection to these motor states. The head-mode dropdown and sensor card use the existing powered optics bench, accessible from the folded tuner panel. Those modes act on that bench fixture.

The new fixture requests 96 bounces by default. The [native tuner frame](examples/telemetry-fold-roll-drive/tuner-front-cutaway-b96.jpg) was captured live with that limit. This uses the local change in Spectral Analyzer's `camera_designer/studio_t5_scene.py` that brings the preview validator up to the 200-bounce bound used by the native sensor path. The 12-bounce archive remains available. Use `--max-bounces` on the fixture builder for an explicit limit. Beam placement is still diagnostic and is independent of the unloaded motor test.

## Roll pose dictionary and playback

Open the [roll pose player](http://127.0.0.1:8947/tuner#telemetry-poses) on the local tuner. [The example program](examples/telemetry-roll-poses.json) defines named poses in degrees and a schedule of `{pose, dt_s}` events. Optional `signals` add the existing tone-generator waveform to a joint target using `wave`, `hz`, `amplitude_deg` and `phase_cycles`. The three joint names are `source-roll`, `head_coupling_roll` and `front-roll`. The first sample is at time zero. Each positive `dt_s` sets how long its sample owns the timeline, including the last sample before a loop.

The explicit-pose and signal examples resolve to the same two commands. Both have native 96-bounce frames. The second rotates the source, the head and the front element by +30°, +20° and −15° respectively. When a custom schedule has an unbaked sample, the page shows the target and marks its exposure pending. It does not invent an intermediate optical frame.

Bake a custom sample with `python examples/build_telemetry_fold_rack.py <studio-root> --pose-program <program.json> --pose-sample <zero-based-index> --capture-pose`. The builder transforms the archived meshes and optical records on their corresponding axes, then uses the same native exposure path. It writes the keyed frame without replacing the live fixture. These are commanded poses. An electrical trajectory and a synchronized sensor exposure still require the running motor and optical solver to share a scene clock.

## Continuous source-bank roll and integrating sensor card

The [live Dark Studio sensor view](http://127.0.0.1:8947/tuner#telemetry-scan) follows the source-roll motor circuit's shutter events. The head drive and front-element drive are held at zero. The rotating group is the five-source bank and its top sampler and collector hardware. The fixed fold, focus rack, mirror box and front element retain the same optical geometry. The PCB circuit and rotary plant advance at 2 kHz with estimated assembly inertia. The current program schedules 1,024 distinct positions per turn, 0.3515625° apart. Triggers are 125 circuit ticks apart and the unwrapped shaft angle continues into each new turn.

Each native 96-bounce exposure uses the shaft angle from its electrical trigger. A bounded, lossless queue slows wall-time playback when transport is behind. The card view accumulates each measured per-band received-to-launched ratio over one trigger interval in simulated seconds. A direct native witness ray registered on the card. That check is recorded separately from the rays through the assembled optics.

Run `python examples/scan_telemetry_roll_card.py <diagram-disk> <new-run-folder> --continuous --samples 1024 --period 64 --wall-rate 1` to reproduce the live sweep. The browser reads the rolling results and retains two turns of samples. The scanner archives the first complete set of radial positions separately. The earlier 25-exposure run exercised the head axis, and does not count toward the source sweep.

## Continuation checkpoint, 2027-01-01

The current result is a continuous electrical and optical scan with a live card readout. The full rig has no delivered animation, and the website's main geometry view does not show each measured shutter pose. The moving shaft dial and updating card are live readouts. The ray-stop picture is a native exposure of one frozen pose. The earlier player has two individually baked example poses. Neither constitutes a full-turn animation.

### Running scan

- [Open the Dark Studio scan](http://127.0.0.1:8947/tuner#telemetry-scan). At this checkpoint it had recorded 556 of 1,024 positions in the first turn, through 195.1172°. The first 556 exposures logged zero card hits. The direct witness check recorded one hit on the same card.
- The bus drives the top source bank. The emitters, all five phase-reference optical groups, and the five collector facets share one rigid transform. The fold, rear focus rack, mirror box, and front element stay fixed. Parts under archived paths containing `head/forward` include components moved into the upper cartridge. Their names do not determine the physical roll axis.
- A Windows file-sharing error stopped the publisher after the local scan receipt was saved. The resumed worker replayed the motor state and continued after the last recorded shutter tick. Subsequent status-file write failures retry and leave the local receipt running. The active scan directory is `F:/scratch/front-panel-servo/verification/drone-studio/dock-survey/spin/share/source-roll-card-1024-20270101-222520`. Use its `scan.json` as the receipt. The worker writes `first-turn.json` when the entire first turn has been captured.
- Shutter events are 125 circuit ticks apart, at 0.3515625° target spacing. Native rendering took about 1.25 wall seconds per sample during one settled interval. The main geometry view's lack of motion comes from the missing pose binding, regardless of render cadence.

### Ray-stop evidence

The first diagnostic used 160 launched roots at 105.8203°. One reached the fold mirror and hit `shield/wall-01` after reflection. The denser follow-up used 560 launched roots per pose. At 0°, 45°, 90° and 135°, respectively, 1, 2, 1 and 6 ray tags reached the fold mirror. The pictured 105.8203° pose had 4. None registered on the card in these diagnostics.

The upper hood lining, cover and bulkhead collected many of the strikes from rays that never reached the fold, including at 0°. In the forward leg, native strikes included the fold shield and its outlet neck, the raster-out connector at 135°, and the actuator flex at 105.8203°. These are identified mesh strikes. They do not establish how to correct alignment, and the assembled folded path has yet to pass a card-delivery test.

The annotated Dark Studio panel reads `F:/scratch/front-panel-servo/verification/drone-studio/micro/diagrams/telemetry-source-ray-stops/ray-stops.json` alongside `ray-stops.jpg`. The immutable diagnostic receipt and image are in `F:/scratch/front-panel-servo/verification/drone-studio/dock-survey/spin/share/source-multipose-stops-20270101-223843`. The scans and diagrams are simulated native exposures. The active motors use a fitted PCB winding model and estimated assembly inertia.

### Native source-roll animation delivered

The [Dark Studio animation player](http://127.0.0.1:8947/tuner#telemetry-animation) now plays and scrubs twenty genuine native exposures of the same measured source-bank run, from 0.000° to 274.219°. This supersedes the animation gap in the checkpoint above. Each frame uses its shutter tick and measured angle to transform the source group and launch faces before tracing. The head and front drives stay at zero. A side cutaway shows the full optical route and a close axial view makes the source-face and emitted-ray motion visible. The site repeats the captured segment at presentation speed. The ongoing motor/card scan has its own clock and remains independent of the clip.

The twenty individual photographs in diagram view, animated WebP and timing receipt are in `F:\scratch\front-panel-servo\verification\drone-studio\dock-survey\spin\share\source-roll-exposures-20270101-224432`. This captured segment does not cover a full revolution. All twenty exposures returned zero card hits. The frame set verifies source motion and ray sampling; it leaves the previously measured path obstructions open.

### Remaining work

1. Extend the delivered animation to a full measured revolution and export its poses as one ordered scene track. Each frame needs its shutter tick, recorded shaft transform, stationary part transforms, and corresponding optical result. Use the existing pose dictionary and authored part ownership.
2. Render the full-turn native Dark Studio sequence from that track. The rendered source bank and optical trace must come from the same shutter pose. Preserve the original timing and record any decimation used for a web-sized preview.
3. Connect the native animation frames to the main model viewport if that view is needed in addition to the current animation panel. Verify that play, loop and scrub move the actual bank geometry and keep the ray image and card exposure in sync. Retain the standalone diagnostic diagram and clearly label its frozen angle.
4. Diagnose the incompatible stops in a single fixed shutter pose first, then verify card delivery across the rotation. The original five-line bench alignment did not verify the changed folded installation.

The continuation checkout is `F:/scratch/front-panel-servo/workspace/engine_toy`. The scan and fixture sources through `3f7597e` were pushed to `codex/telemetry-light-table-handoff`; the native snapshot tracer is `ac2df8c` on Spectral Analyzer's `codex/telemetry-diagram-bounce-limit`. The subsequent resume handling, diagnostic script, and tuner page changes are local working files. They should be reviewed before staging because the tuner files also contain pre-existing local changes.

## Designs with evidence and prototypes that need work

| Work | Evidence and status | Next verification |
| --- | --- | --- |
| Raised-ring telemetry drone and five-line front optics | Existing published product and exploded renders verify the authored physical packaging at the saved pose. The five-channel head uses red, green, blue, IR, and UV optics. The saved head export contains its five reader paths and front optics, while the separate pen-source bank supplies the launchers | Rebuild the source-equipped rotating assembly through a single canonical fixture. Verify clearances over a full drum turn and throughout the head's travel |
| Auxiliary guide heads | Each of left, right, rear, top, and bottom contains a compact `ball.range850`, `ball.lens1`, `ball.stop1`, and separate `pilot.nir`. The modeled range-source package is 3 × 3 × 1.2 mm on all five. The saved calibration flag is false | Calibrate individual heads and verify each in the passive and illuminated tube test |
| Straight five-pen installation | Five stock pen cans and their carrier were exported in an aligned mechanical layout from the older save. Its carrier envelope was 86.8 × 35.1 × 34.0 mm, reaching 120.8 mm aft of the collector. The straight feed crosses solid structure in that installation | Establish the geometry and attachment in the raised-ring reference. Verify beam clearance and drive wiring in that same assembly |
| Cowl | `drone_telemetry_sources.py` authors an optional dry jacket with a liner, cavity, finned exterior, and capped service connections. The placement study lifts the bank by 8° | Measure the complete rotating envelope and optical delivery. Design any coolant routing after the dry fit. There is no running coolant or thermal validation receipt |
| Optical fold joint | The real part is selectable in the Light Table. Its rigid geometry, stock mirror, independent collars, and catches respond to the same part controls through the API. The native sweep exercised the powered green beam and measured received power at a fixed outlet distance | Verify loaded behavior, contact friction, and backlash in the physical linkage. Check clearance under articulation and across collar roll. The current half-angle relation is enforced kinematically |
| Later optics and sensing experiments | The current local checkout includes alternate optical heads, delivery experiments, temperature and material-card experiments, witness studies, mapping and optics scripts. Some have diagrams or benches. Those artifacts do not qualify the telemetry drone. The earlier tuner benchmark with external sources was a separate fixture experiment | Recover each project from its own receipt. Select an actual saved layout and a bounded verification goal before integrating |
| Flight, harnesses, and diagnostic service | The existing branch history contains Fabricator-built socket and power cards, a diagnostic disassembly bench, probe connectors, a vectoring pack, and metered fluid components. The current evidence does not qualify an integrated autopilot, every fitted actuator, or an end-to-end room scan | Verify cards, harnesses, actuator loads, propulsion, and scan timing through the real entry points before making flight claims |
| House retrofit | Separate work and ownership. Its reported handoff is `F:/nogodsnomasters/studio-game/live-house-copy/RECORD.md` | Use the house report and the currently authorized graph. The telemetry work does not supply a release or a replacement house |

## Use the fold-joint bench

The stock part key is `optical-fold-joint`. Copy [the saved example table](examples/optical-fold-joint.json) into `tables/` under the desk's data directory. The live example in this session is at `F:/scratch/front-panel-servo/verification/drone-studio/micro/diagrams/tables/optical-fold-joint.json`. On the desk on port 8947, use `/tuner?table=optical-fold-joint&part=fold&side=top`. The same scene can be opened from the Light Table and Rays pages. `set_joint` and `nudge` use the same table API as the existing parts. In the tuner, operate the bend and two roll sliders or the catch checkboxes. The live image comes from the native ray worker. The roll journals are represented as revolute joints, the catches as prismatic pins, and the bend as an articulated hinge. Engaging a catch captures the collar's current angle and prevents adjustment until release. Two equal links hinge from equal-radius points and meet at a shared sliding pin in the mirror yoke. The constraint geometry puts the rail on the bisector. The posed geometry and optical declaration move together.

The geometry admits a nominal 45°–120° bend in the bench interface. The corrected optical sweep passes light at all seven sampled bends from 45° to 120°. Collar mechanics were checked for pose and latching, and the full mechanical clearance envelope and gear dynamics remain open. The separate electrical smoke test used the established stock source and dt runner. The bench is a single low-power 532 nm test, separate from the five-channel spacecraft.

## Reproduce or inspect the sweep

From `engine_toy`, with the project's normal optical and circuit dependencies configured, run:

```powershell
python -B -m examples.measure_optical_fold_joint examples/optical-fold-joint.json F:/scratch/fold-joint-sweep
```

Use a fresh output directory for a changed geometry. The script uses the stock wired laser and bench programmer, the installed mirror declaration, the native ray worker, and the stock receptor card. At every test angle the card faces the outlet and sits **120 mm beyond the outlet port**. There were 3,232 native launches per angle. The result uses the native transport power summed at the card divided by power in launched segments. It is a bench estimate and depends on the source sampling, detector area, geometry and material declarations.

| Bend | Mirror motion relative to 90° | Card power / launched | RMS radius at card |
| ---: | ---: | ---: | ---: |
| 45° | -22.5° | 92.60% | 1.41 mm |
| 55° | -17.5° | 92.60% | 1.46 mm |
| 65° | -12.5° | 92.60% | 1.45 mm |
| 75° | -7.5° | 92.62% | 1.49 mm |
| 90° | +0° | 92.56% | 1.31 mm |
| 105° | +7.5° | 92.67% | 1.65 mm |
| 120° | +15° | 92.65% | 1.60 mm |

The original shallow-angle drop came from an obstruction in the test setup. The first reflection was aligned with the outlet, but a second hit landed on triangles 0 and 31 of the native scene. Their coincident disk sits 15.45 mm forward of the fold, ahead of the default recorder camera. The fixture triangles start at index 32. The first job hid the camera housing while leaving its disk in the beam. The corrected job explicitly places the recorder overhead, as the live table does. A separate first linkage revision put its seating pins into the beam and lost roughly half of the light at otherwise usable angles. The current pins seat against the outer journals. Keep the intermediate executions for diagnosis and use the corrected overhead runs to qualify this model.

The card files retain native per-arrival phase and complex samples. The bench has no reference arm to establish a physical absolute phase, and amplitudes from different wavelength lanes must stay separate.

| Repository file | Contents |
| --- | --- |
| [Sweep data](examples/optical-fold-joint-sweep.json) | Numerical angle, arrival, throughput, centroid and spot measurements |
| [Throughput and spot chart](examples/optical-fold-joint-assets/throughput.png) | Measured power and RMS radius versus bend |
| [Seven-angle native ray sheet](examples/optical-fold-joint-assets/ray-sweep.png) | Orthographic native ray accumulation registered to the modeled assembly |
| `examples/optical-fold-joint-assets/rays-{045,055,065,075,090,105,120}.png` | Individual full diagrams |
| `examples/optical-fold-joint-assets/card-{045,055,065,075,090,105,120}.npz` | `xy_m`, `power`, `phase_rad`, `phasor`, `lane`, and `lanes_um` arrays |
| [75° machine graph](examples/optical-fold-joint-assets/joint-075.machine.json) and [triangle mesh](examples/optical-fold-joint-assets/joint-075.mesh.npz) | Real composed parts and a binary snapshot with `vertices_m`, `normals`, and `part_id` |
| [75° Studio mesh render](examples/optical-fold-joint-assets/joint-075-phong.png) | Visual reference generated from that machine's triangles |

## Review and checkout boundaries

The handoff branch carries the bench prototype, its navigation and controls, its evidence, and the telemetry source-cowl source. It is based on `a55ab2e` and inherits the earlier drone, Fabricator, and studio commits in that line of development. The shared source worktree also has unpublished, overlapping edits across optics, delivery hardware, cameras, flight, mechanics, and the main diagram tuner. Its source is under `F:/scratch/front-panel-servo/workspace`. The corresponding local spectral worktree is `F:/scratch/front-panel-servo/spectral-analyzer`. The current `telemetry-head` tuner view and older benchmark bake in that local worktree have additional edits and archive dependencies. The bench link above can also run with the committed generic table-ray entry point.

The published objects establish a reproducible bench experiment, with files small enough to review. Integrating the other prototypes should begin by choosing one saved aircraft, retrieving its geometry and pose recipe, and verifying that every saved object appears in a single traceable build. The local conflict and status inventory is in the accompanying review record.
