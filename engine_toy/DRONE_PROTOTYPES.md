# Which drone is the drone

There are several prototypes in this folder. All are kept, for their ideas. One of them is the drone. The owner picked it from these
pictures on 2027-01-01.

| Picture | What it is |
| --- | --- |
| [raised-ring-drone](examples/drone-prototypes/raised-ring-drone.png), [its side](examples/drone-prototypes/raised-ring-drone-side.png) | **The drone, nearly.** White dome, raised black cage ring, olive forward optics. What it lacks: the drivers for its laser |
| [mining-laser-prototype](examples/drone-prototypes/mining-laser-prototype.png) | A prototype of a mining laser that was not built right. Kept for ideas (`drone_mining_*.py`) |
| [early-concept](examples/drone-prototypes/early-concept.png) | The first concept. Kept for ideas |

**The optics it is to get** have the laser's canister standing upright, over a fold that turns the five beams forward. The owner confirmed
them from two pictures: [on the drone](examples/telemetry-side-return-upright/front-close.png) and
[on the light table](examples/telemetry-side-return-upright/tuner-front.jpg). **Of the light table diagrams of these optics saved in
`examples/telemetry-*`, only one or two are accurate**, by the owner's word. The owner is picking the good ones; until they are named
here, do not build from a diagram. Their parts are
`drone_telemetry_sources.py`, `drone_telemetry_rack.py` and `light_table_fold_joint.py`.

In the last scans the beams did not get through the folded optics to the card, and the canister is not wired to a driver.
[TELEMETRY_DRONE_HANDOFF.md](TELEMETRY_DRONE_HANDOFF.md) has the measurements and [TELEMETRY_REVIEW_RECORD.md](TELEMETRY_REVIEW_RECORD.md)
says what each group of files is.

The ring of cards in `drone_carousel.py` is also the source of the NN carousel, a rack machine on its own branch (`claude/nn-carousel`).
