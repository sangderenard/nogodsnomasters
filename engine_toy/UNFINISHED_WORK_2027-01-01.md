# What never got done, 2027-01-01

For whoever takes this over. It covers Codex's drone and light table work, the NN carousel, the creature trainer, and the pages that show
them. Nothing here is claimed to work unless it says so.

## What the owner wants next

**Every page and every view can hold poses, and you can move through those poses online while the page casts rays or solves.**

Today each view does this its own way or not at all:

| View | Poses today |
| --- | --- |
| Diagram tuner, `#telemetry-poses` | Named poses in degrees with a timed schedule (`diagram_pose_schedule.py`, schema `dark-studio-pose-dictionary-v1`). Plays frames that were drawn beforehand |
| Diagram tuner, `#telemetry-animation` | Twenty images made beforehand, 0° to 274°. This is the window the owner did **not** want |
| Diagram tuner, main view | Solves live, but has no track of poses to move through |
| Light table desk (`light_table_desk.html`) | Joints can be set by hand. The page has no poses |
| Light table rays (`light_table_rays.html`) | Traces whatever the table is set to. The page has no poses |
| NN carousel | Its own baked poses for a map: lever, ring, door and where each card is (`nn_carousel_poses.py`, on `claude/nn-carousel`) |
| Marble studio | Has groups of camera poses for render jobs. Not looked at closely |

The pose dictionary in the tuner is the nearest thing to a shared form. It knows only three axes by name, so it would have to take any
named joint.

**The site is overwhelming to use, in the owner's words.** Part of that is plain duplication: on this evening seven local copies of
Codex's tools were running at once, six of them the same tuner on ports 8951, 8952, 8967, 8969, 8970 and 8972, and the light table desk on
8976. Codex's notes also name 8947. One address for each tool, and one list that says what each view is for, would help.

## First job: the turning laser bank

The owner asked Codex for a 1,024 position turn of the top system, given to the web tuner so the page itself could cast rays and solve the
turning assembly.

**Done, and right.** Codex baked the positions at 22:54:
`F:/scratch/front-panel-servo/verification/drone-studio/dock-survey/spin/share/source-bank-1024-mesh-positions-20270101-225331`.
They run from 0° to 359.65°. 33 of the 1,024, spread over the turn, were compared with an exact turn about the axis and agree to rounding.

**Not done.** Nothing on the page reads them. Codex made a separate window of finished images instead.

**What to know before starting**

- `positions.npy` is 10.6 GB: 431,775 points, 1,024 times over. Do not send it to a page. Since it is one rigid turn, `mesh-positions.json`
  already has all a page needs: one axis, one pivot and 1,024 angles. Only the moving triangles in `topology.npz` go with it, once.
- The tuner page does not trace. It asks its server (`/diagram`) and shows the picture it gets back. So the server has to take a pose
  number, turn the moving triangles **and the places the beams start from**, trace, and answer. The page then needs a slider and play.
- `examples/render_source_roll_animation.py` already turns the bank and its beams and traces at each pose. It writes files; the tuner has to
  do the same when asked.
- Only the laser bank turns in this bake. The head and the front element stand still.
- **The beams do not reach the card.** All twenty of Codex's traced frames had no card hits. Playing the turn will show that, not fix it.

## The drone

[DRONE_PROTOTYPES.md](DRONE_PROTOTYPES.md) says which drone is the drone. Still to do on it:

- The lasers have no drivers.
- The beams are stopped inside the folded optics. Find the stops at one still pose first, then check the whole turn.
- There is no single assembly with the raised ring, the new optics and the laser bank in it.
- Clearance over a whole turn, and over the travel of the head, is unchecked.
- The cooling jacket is a shape. No coolant runs and no heat was solved.
- The fold joint was checked for position and latching, not for load, friction or backlash.
- The five guide heads are not calibrated.
- Harnesses, motor loads, thrust and the autopilot are unproven. The autopilot and course import
  and no more; the slow nozzles and valves in `drone_flight.py` were half finished when saved.
- Of the saved diagrams of the new optics only one or two are accurate. The owner is picking them.
- Fitting the electronics carousel inside the hull is open, and so is the docking station.

## The NN carousel (`claude/nn-carousel`)

The machine, its boards and its poses are done and tested as geometry. Not done:

- The cards do not run their networks. They are circuit boards only.
- Nothing in a map moves the lever, ring, door or cards, though the table takes all four as inputs. The map was saved, never started.
- Seven networks exist (see the creature trainer). The ring has room for 48, and a wider set of general networks was wanted.
- Except for the herd network, the forward and backward chips are not packaged as Nodus rows.
- The high and low voltage, redundancy and scheduling that the drone needs from the same plates are not built.
- A card fits only odd holders or only even ones.
- Strength of the lever and posts is unchecked. The case has vents, so it is not airtight. The cables from the front controls and back
  sockets are not drawn.

## The creature trainer and Day Care (`claude/creature-trainer`, workspace and Nodus)

The level ran, with F9. Not done:

- **The networks do not run on cards in an NN machine**, which is what was asked for. A hand-written library, `creature_try.dll`, runs every
  try. The carousel and its cards are meant to replace it. How the body and balance solver connect between the network and the loss is not
  settled.
- Files are opened inside rows, by that library and others, where Nodus file rows should open them. A progress wire was wanted.
- The window redraws all the time and used about 1.7 processor cores. 60 pictures a second was never measured.
- The news row keeps only the newest 12 films, and a mouse record can be lost when its cable is full.
- The seven networks were never compared fairly, and no run shows the animals getting better.
- A card cannot be added while the level runs. The evolved card's screen still says "real gradients". The README's Day Care part is old.
- New tries were switched off when it was last seen (L turns them on).
- Ideas not started: a creature seeing itself in a mirror, and the kernels on CUDA.

## Two other strands, not in these branches

**The house retrofit is finished as source, pushed and up for review, and stuck.** Branch `codex/house-shared-merge` in workspace, Nodus and
Turing, worked on in `F:/scratch/house-level-retrofit/shared`. The three land together or not at all, and the Nodus one (review `1710e2f3`)
has an objection: it takes away the Lab VCR's working power switch, which the owner wants on every machine. Put back the `map_video_lab_vcr`
circuit and `lay_recorder_mains` as on the default branch, then submit again. If the recorder's queues were stalling the player's
picture, that needs its own fix. After that, still open by its own record: the back of the dyno's power switch cannot be reached, 235
controls are untested, and the SHOOT switch and the other cameras were not tried. Its record is `studio-game/live-house-copy/RECORD.md`, and
its test report is `engine_toy/bulletin/crossover-to-codex-2026-12-25/house-v-retrofit-2027-01-01.md` on that branch.

**The compiler work is mostly landed.** It is the effort to compile the whole YoungMan algorithm. Its one record is
`docs/YOUNGMAN_COMPILE.md` in Turing; the newest piece landed tonight at 21:00 (`codex/youngman-resource-proof`). YoungMan does not compile
whole yet, and the record lists the open stops. Two checkouts still have unsaved edits from this afternoon,
`codex/youngman-entropy-shell` and `codex/youngman-hashlib-digest`, under `srv/state/content/checkouts/18/turing`. The files they add are
on the main branch now, so they look finished by later work; compare before closing them. `claude/youngman-compile-loop` has one edit and
three tests unsaved as well.

## Tests that fail or did not run

- `tests/test_fabrication.py` cannot start: `fabrication.py` wants `BOLT_CLASS` from `fasteners.py`, which does not have it. The same is so
  on the default branch.
- `test_light_table_scene.py` fails one case, `sodium-arc-envelope`: that material's entry names a Studio material the catalogue does not
  have. The entry is the same on the default branch.
- `tests/test_studio_parts.py` was still on its first test after a minute and more, here and on the default branch alike. It was not seen to
  finish, so this work is not checked by it.
- After this evening's merge of the default branch the creature trainer's six Nodus tests and the compiler's four test files were run again
  and passed. Its chips, its Python and the level itself were not run again.
- Turing has 14 old failures, followed and not pursued, by the owner's word.
- Two network tests for the Nodus level could not be built here.

## Where Codex's work is

Codex's own folders were not changed. The branches below hold what was in them, tested as far as said above.

| Branch | What |
| --- | --- |
| workspace `claude/recover-codex-drone-work` | The drone, its prototypes, the tuner and light table: 28 commits, edits to 44 files, and 94 files that were never in Git. Also the autopilot, course and thruster pack, and the NN carousel, joined here because they change the same files. It moves the drone avatar's socket from the back to the belly, as Codex had it |
| spectral-analyzer `claude/recover-codex-light-diagrams` | The ray diagrams those use. Needed by the branch above |
| nodus `claude/recover-drone-agility-course` | Chip tables in capsules. Checked for syntax only, never built or laid |

Everything Codex saved after 23:02 is not in them. Its renders, scans and the 1,024 positions are on disk only, under
`F:/scratch/front-panel-servo/verification`: do not clear that folder.
