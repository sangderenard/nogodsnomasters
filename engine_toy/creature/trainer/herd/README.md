# Twelve bodies, one network, one set of chips

Dog, horse, hen, person, theropod, frog, lizard, elephant, bear, hare, and the cartoon fox and hare. `gradient/` bakes chips for each animal; here the body is
data. Its joints are laid in 66 slots, its parts in 27, its points of touch in 40 (`kin.py`, `shared.py`), which is no more than the largest of them needs by itself.
Which joint hangs on which is a matrix the chips are given, so the tree of any of them goes through the same ones. The physics is
`creature/law.py`'s own text. `card.py` holds each chip to every body in its own order and size, and every gradient to differences.
Many tries run at once, one to a thread, each of the next goal and the next animal, and the weights are stepped by each try's own gradient the moment it has been walked
back. A try is walked back with the weights it was run with; the step is made on the weights as they are by then, which other tries have moved a little meanwhile.

**A tick is three chips in a row**, each with a reverse of its own, all AbstractTensor text baked by Turing (`card.py`):

| chip | when | what it is |
|---|---|---|
| `mind` | every tick | the network with its memory, its sight, the tokens and the discriminator (`cards.py`) |
| `will` | the first of every pair of ticks | the creatures' own control step: balance solver, stepping, leaping, shake settler, easing (`control.py`) |
| `move` | every tick | the body, `creature/law.py`, driven by the mixture below |

`loss` judges every tick and `swing` every eighth, with their gradients inside. `adam` moves the weights.

**The network modulates; it does not replace.** It starts out saying nothing, and then the solver has the body as it was written. Of every joint it says: where the joint should be
and how firm, a push of its own, how much of the solver is let through, how strong each of its laws is there, and how much of the example's forces and of its pose is let through. Of the whole body it says
what the solver is to care for most, where the weight is to be and how high. What it takes from the solver it has to hold up with a spring of its own.

**The example is a signal.** A pose's solved forces and its joints go into the network, and into the body beside the solver's, as much as the network lets through at each joint and as much as the
discriminator finds the example relevant (its seventh gate). What the gate turns down teaches less by the same measure. A try without an example has none of it.

**Sight.** Two eyes of 32 x 32 rays, `aware.py`'s own law of what a ray says, go raw into a linear layer, and the gradient goes back through the rays to how the head was held. In three tries of ten a mirror
stands before the animal and the rays that hit it end on its own body, its parts as soft balls each of its own shade. The horizon it wants is read off the same rays, without the mirror.

**`control.py` is the solver's law once more, as one text a chip can be made of**, because the compiled kernels have no reverse. `hold.py` holds it to recordings of those kernels: 150 pairs of ticks each of a dog, a hen and
a person stepping and leaping, no further off than 1.3e-8. Its one change is how its matrix is factored (by blocks), which the owner allowed.

**Precision.** The solver's two inverses and the body's, and what goes back through them, are mended with Turing's `Precision` (`wide.py`): a rough inverse in doubles, then two steps whose leftovers are worked out in
more digits than a double has. Nothing else is in more than doubles.

**Tokens and switchable layers.** Every motion in the pose library has a token of its own, learned (`IDENTITIES` in `cards.py`). A discriminator reads the token of the
motion asked for, with what the body senses and remembers, and opens or shuts six small layers that lie on top of the recurrent network. An open layer costs a
little in the loss, so one is only worth opening when it is needed. A shut layer adds nothing, but is still worked out: the chip has no branches.

**The pose library** (`library.py`) is drawn by hand for a kind of body and worked onto each body of that kind: falling, lying down, getting up, and a hop for the
frog; the walks (ahead, slowly, backwards, and the person's with its hands full) are `creature/motions.py`'s. Only the walk ahead is
used outside mirror neuron training, where a body is paid to get ahead. That file's swimming, ladder, rope and portal motions are left out: the chip's world is a level floor. Where each shape comes from is at the top of the file. `forces.py` works them back into efforts, every part of a body that is near the
ground able to be pushed on. `sheet.py` draws them.
No good evidence was found for how a horse, dog, hen, theropod, elephant, bear, lizard or hare should fall, so those have no falling example and find their own way.
The cartoons stand like people and get the person's motions, but no forward roll: their heads are too big.

**Goals**, a try each in turn: mirror neurons (any example, with its forces), falling, lying down, getting up, walking.

**How a try is learned from.** Every tick of it is kept, then walked back from its last to its first through the body, the solver with its half second of memories, and the network with its memory and sight. A mirror neuron try is the
whole example from beginning to end, or a walk once round; lying down, getting up and a fall with an example last as long as their examples do. What one tick hands the one
before it is capped at 30 in the speeds' measure, and one try at 10, so where the cap is met the gradient is not the exact one. The window and `train.exe` say on how much of the ticks that was.

**What it wants** (`WANTS` in `cards.py`): what `arena.h` has, the two counterweight wants and the step that goes as planned among them, with getting low, getting ahead, effort, the example and the open layers.

`prove.exe exam <brain>` sets a brain and the untrained one the same tries; `prove.exe race` sets these gradients against random nudging for the same time.

A saved brain outlives added tokens: `carry.py <old board.txt> <old brain> <new brain>` keeps every row it had.

    sh herd/bake.sh; sh herd/build.sh; build/herd/herd_shell.exe

**Room.** A chip gives every number it works out a place of its own, 472 MB for `move_back`. `board.py` reads off the chip's parts which numbers are still wanted when, and lets the others share: 20 MB.
`check.exe Dog 24 same` runs a try and its walk back both ways, with the shared room fouled before every chip, and holds them together bit for bit.

The window shows each try from its first moment, over again as far as it has come, and what it was worth when it is done.

**On Nodus.** `nodus_rows.py` writes each chip as a Nodus row tool product (`nodus-products/<chip>`: the library as it was baked, its buffer description and the receipt Nodus adopts it by),
and runs each through that description alone, held bit for bit to the chip. Nothing is compiled again. The network (`mind`), its reverse, the loss and Adam are the four sockets of the
NN machine (`engine_toy/learning_rack.py`, `SLOTS`). No machine is laid in a level yet.

`try_law.cpp` is one whole try as a law for Nodus's law worker (`nodus.law.worker`): the weights, an animal, a goal and a seed go in; the gradient, what it was worth, how it ended and a film of it
come out. It keeps nothing between calls, so several run at once. `try_check.exe <folder> [ticks]` holds it bit for bit to the window's own classes and writes its record for the worker's settings.

**Network cards.** The network is one chip, `mind`; the solver, the body, the loss and the counterweights are the same chips whatever it is. `nets.py` has the others: one linear layer,
two layers, gated memory, attention, rhythm (an oscillator at every joint) and the coop's small graph. Each is given the same senses and says the same things. All but the last learn by
their own gradient through an Adam of their own length, and start out saying nothing. The small graph has connections that are there or not, and learns by descent (Nodus's `creature_breeder`),
so it has no reverse. `card.py mind [back] net=linear` and `adam.py net=linear` bake one, `board.py cards` puts what is baked beside the board (`net_linear.txt`) and leaves the bodies as they
are, and `creature_try_linear` in the same library runs its tries. `try_check.exe <folder> [ticks] linear` holds it as it does the herd's.

The film is ready to be drawn: each frame holds the body's bones, the example's, and how open every switchable layer is (`try_law.h`). `bodies.exe <folder>` writes `creature_bodies.bin`, the meshes
and names that go with it. Nodus's rows `creature_boxes` and `creature_overlay` make this window's picture out of the two, with no window.

**The Creature Day Care** is the level this runs in: one machine on a bare canvas, whose only output is its picture. Nodus's `tools/creature_daycare_lay.cpp` lays it (branch `claude/creature-trainer`), and
`creature_daycare_lay check <canvas>` says what is in it; neither runs anything. Behind the picture stand a board for each network card, the carousel, the worker, the front panel and the supply.

- **Power:** P, or the Power key on the picture, presses the supply's switch. Every board but the panel and the picture goes dark, and goes on from where it was when it is switched on again.
- **Knobs:** L new tries on or off, up and down the tries at once, `[` and `]` the learning rate, left and right the network card, 1 to 5 one goal alone, 0 all of them. Click the picture to use the mouse on it; Esc lets go of it.
- **What is kept:** a saved canvas keeps no field, so each card's board writes what it has learned to `cards/<card>.fields` beside the canvas whenever it has changed, and starts from there the next time. The falls it gets up from are many numbers and go to `<card>.falls.fields`, every 24 tries. Laying the level again writes those files anew.
- **The herd network** begins with the weights the window had when the level was laid. The window goes on by itself and is not touched.

A board that is moved with its `chips` folder uses the chips beside it (`board.h`), so a level has its own copies and a later bake does not change them.
