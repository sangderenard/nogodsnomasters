# Real gradients

The same animals, learning by the gradient of the whole try and ordinary Adam instead of nudged copies. Everything that is differentiated is written once in
AbstractTensor and compiled by Turing; the C++ only plugs the chips together.

| chip | what it is |
|---|---|
| `ahead` | one tick: the network, its memory (`PerforatedRecurrentTransition`, 32 cells a joint), and the body's physics, `law.tick` |
| `back` | its reverse, by Turing's own backward rules: a gradient for the state it began in and for every weight |
| `loss` | the removable card: what a body lacks (`WANTS` in `cards.py`), and the gradient of that |
| `adam` | ordinary Adam, the gradient clipped to a length first |

A try is run forward with every tick kept, then walked back from its end to its first tick (`board.h`). One network drives all four animals.
A round practises one goal, in turn: mirror neuron training, falling, getting up, walking.

**Mirror neuron training** copies `creature/motion_examples.py`. Those are shapes in time and know no force, so `forces.py` works each one back through our own
body: the accelerations of the motion, the masses, and the pushes the ground can give inside the friction cone leave the torque every joint needs. What the ground
cannot pay for is printed: about 15% of the hen's weight throughout, and up to 40% of a four-legged animal's for a moment when feet change, 3% or less mostly. They are
walks; nothing in them gets up, turns, starts or stops.

`card.py` holds every chip to the NumPy reading of the same text, and every gradient to differences. `check.cpp` does that for a whole chained try.
Not in the loss yet: the two counterweight wants and the step that goes as planned. What one tick hands the one before it is capped (30), and so is what one try may say (10).

    sh gradient/bake.sh; sh gradient/build.sh; build/gradient/gradient_shell.exe
