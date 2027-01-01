# Twelve bodies, one network, one set of chips

Dog, horse, hen, person, theropod, frog, lizard, elephant, bear, hare, and the cartoon fox and hare. `gradient/` bakes chips for each animal; here the body is
data. Its joints are laid in 66 slots, its parts in 27, its points of touch in 40 (`kin.py`, `shared.py`), which is no more than the largest of them needs by itself.
Which joint hangs on which is a matrix the chip is given, so the tree of any of them goes through the same `ahead`, `back`, `loss` and `pose`. The physics is
`creature/law.py`'s own text. `card.py` holds each chip to every body in its own order and size, and every gradient to differences.
A round is a few animals drawn at random, side by side on threads, all teaching the same weights.

**Tokens and switchable layers.** Every motion in the pose library has a token of its own, learned (`IDENTITIES` in `cards.py`). A discriminator reads the token of the
motion asked for, with what the body senses and remembers, and opens or shuts six small layers that lie on top of the recurrent network. An open layer costs a
little in the loss, so one is only worth opening when it is needed. A shut layer adds nothing, but is still worked out: the chip has no branches.

**The pose library** (`library.py`) is drawn by hand for a kind of body and worked onto each body of that kind: falling, lying down, getting up, and a hop for the
frog; the walks (ahead, slowly, backwards, and the person's with its hands full) are `creature/motions.py`'s. Only the walk ahead is
used outside mirror neuron training, where a body is paid to get ahead. That file's swimming, ladder, rope and portal motions are left out: the chip's world is a level floor. Where each shape comes from is at the top of the file. `forces.py` works them back into efforts, every part of a body that is near the
ground able to be pushed on. `sheet.py` draws them.
No good evidence was found for how a horse, dog, hen, theropod, elephant, bear, lizard or hare should fall, so those have no falling example and find their own way.
The cartoons stand like people and get the person's motions, but no forward roll: their heads are too big.

**Goals**, a round each in turn: mirror neurons (any example, with its forces), falling, lying down, getting up, walking.

**How a try is learned from.** Every tick of it is kept, then walked back from its last to its first through the network, its memory and the body. A mirror neuron try is the
whole example from beginning to end, or a walk once round; lying down, getting up and a fall with an example last as long as their examples do. What one tick hands the one
before it is capped at 30 in the speeds' measure, and one try at 10, so where the cap is met the gradient is not the exact one. The window and `train.exe` say on how much of a round that was.

Not in the loss: the two counterweight wants and the step that goes as planned. Not in the network: the balance solver, or the steering layer that `steer.py` lays over it.

`prove.exe exam <brain>` sets a brain and the untrained one the same tries; `prove.exe race` sets these gradients against random nudging for the same time.

A saved brain outlives added tokens: `carry.py <old board.txt> <old brain> <new brain>` keeps every row it had.

    sh herd/bake.sh; sh herd/build.sh; build/herd/herd_shell.exe
