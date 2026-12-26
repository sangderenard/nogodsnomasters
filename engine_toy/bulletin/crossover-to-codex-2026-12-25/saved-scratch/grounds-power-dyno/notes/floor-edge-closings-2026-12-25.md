# Floor edges still open: one proposed closing each (2026-12-25)

**Built 2026-12-25, all rows.** Workspace `027af14c0`, Nodus `66bc26e91`, Turing `d9cbb020e`. The audit counts 58 open edges before and 1 after
(the roof ladder's gap, left on purpose). `house_use_test` has new lift-door walks and has not been built or run. The rest is the proposal as it was approved.

Only row 4 is built (workspace f6b054d8: slat covers, plates round the rollers and gratings). The owner said "I don't know" about these, so each line is a proposal with its reason.

**How it was checked.** I built the house from the design once and tried every closing below on its walk map, then ran the
floor-edge audit again. 58 open edges before; 1 after, and that one is the gap left on purpose for the roof ladder.
Not checked: the laid house. Nobody has walked these.

| # | Where | Open edges | What is wrong | Proposed closing | Why this one |
|---|---|---|---|---|---|
| 1 | Service court, over the generator room | 7 | The turf is there (`yard/rear-yard.turf_*`, 12 pieces) but the walk map does not list it as floor, so the walker falls through it into the room below | List those pieces as floor of the front path (`garden_zone="front_path"` in `building_parts.rear_yard`) | It is a missing listing, not a missing wall. My earlier idea of a brick wall was wrong |
| 1a | Three pipe holes in that turf | 3 (show up once 1 is done) | 108 mm square holes around the vent pipes at x -1.58, -1.24, -0.47, z 0.02 | A floor collar around each pipe | The pipe fills the hole; nobody should fall through it |
| 2 | Generator room floor drain | 1 | 88 mm square hole at x -1.36, z 0.65, nothing under it | A strainer that is floor, flush with the slab | A real floor drain has one |
| 3 | Dark studio, under the patch stand | 4 | 220 x 205 mm riser hole at x 10.23, z 0.14, straight down to the basement | A felt-covered plate that is floor, with the cables through it | The stand's foot already covers it to the eye |
| 4 | Garage dyno pit | 12 | Two roller wells and the trench between them, 3.0 m down to the service bay | Steel gratings at floor level over all three, cut round the rollers | The roller tops are flush with the floor, so the car still sits on them, and the bay below has its own door |
| 5 | Basement stair | 13 | Treads 1 to 13 are open on the z 2.51 side, up to 2.47 m | Square balusters 0.93 m high, two per tread, under a rail | The bedroom stair and this stair's own landing already have them (`straight-flight.guard_*`, `entry_guard_*`) |
| 6 | Freight lift at the garden | 11 (3 at the threshold, 4 of the turf round it, those 4 listed twice) | With the car down, the walker falls 7.4 m through the shut sidewalk doors: the leaves have no floor on them | Make both leaves and the frame floor, moving with the leaves | The doors are diamond plate rated for a load. When they open, they stand up as the side guards |
| 7 | Pond | 6 | The pond's own floor is a 2.33 m square in a 4.36 m opening, so the ring between is open. The new ground does not close it: a cell shows no face until the turf over it is cut | Take the pond's floor out to the opening's edge, one step below the turf | You can then wade in and step out |
| 8 | Roof weather station landing | 4 | The guards are tubes, and the walker ignores tubes | Box guards 0.93 m high on all sides, leaving 0.8 m open at the ladder | The guards are already drawn; they only need to stop somebody |

Not covered by 6: while the car is on its way up the leaves are open and the shaft is empty at the front and back edges.
That needs a gate at each end, or the doors held shut until the car arrives.

## Jumping
The walker's jump rises 0.66 m at most, so no 0.9 m guard can be cleared from the floor it guards. The audit now also looks
for boxes to jump from. It found 15 possible jumps: 4 at the basement stair, 9 at the bedroom stair and 2 at the master bedroom. It ignores walls in between, so some may be impossible.
**The plant stairwell has none.**

## Added: the photo sleeve in the bright studio
| # | Where | What was wrong | Closing |
|---|---|---|---|
| 9 | Bright studio floor, and the equipment room's ceiling below | 0.42 x 0.33 m hole for the photo cabinet's cords, with no cabinet placed | Both slabs stay whole unless the cabinet is placed. Workspace `22b9182dc`. The audit does not see this hole; a test checks it |
