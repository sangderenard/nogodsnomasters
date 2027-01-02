# Motion examples

Every motion written by hand in `creature/motions.py`, the labyrinth's bear and the portal poses, worked out on the stock bodies, for a network
to be trained to copy. Made by `creature/motion_examples.py`. `examples.json` lists every example, its checks and its faults.

One file a body. `body/pins` is the order of every angle, the same as `anybody.load(file).skeleton.pins`, so the same as the trainer's.
Each example is `<motion>/<column>`:

| column | shape | what |
|---|---|---|
| angles | moments, pins | radians; 24 even moments of a cycle, or one for a pose |
| rates | moments, pins | radians a second at the usual pace |
| root, turn | moments, 3 / 3x3 | the pelvis about the spot the body is at, and the whole body's turn |
| places, turns | moments, bones | where every joint is, and each bone's turn, with `root` and `turn` in |
| ends | moments, 4, 3 | hand L, hand R, foot L, foot R: the middle of what touches |
| holds | moments, 4 | which of the four hold still in the world |
| weight | moments, 3 | the centre of weight |
| goes, seconds | 3 / one | how far the body gets in a cycle, and how long that takes |
| pins | some | the pins that are this motion's. A hold on a tool or pistol is the arms' alone: lay it over a walk |

Between two moments, mix their angles straight. +z is ahead, +y up, the left is +x, metres.

**What they are not.** They are shapes in time. No force, weight or balance went into them, so a body that only follows the angles will fall:
`weight` and `holds` are there to see how far off balance a moment is. Nothing here gets up from the ground, turns a corner, starts or stops.
Examples with `faults` are included and marked; for a bear, use `walk` and not `cave bear prowls`, whose feet slide. Where a motion is faster
than the joints' drives, `seconds its drives can follow` says how long its cycle has to be. What a body cannot reach is under `cannot`.
