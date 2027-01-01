# The creature trainer

A window where the cave animals learn, in turn, to **fall** without getting hurt, to **get up**, and to **walk**. Their own meshes,
Turing's compiled kernels and the school's network, with no Python running: SDL3 and OpenGL, set up as `studio_shell.cpp` does, drawn with
`window.py`'s shaders from the side and with no perspective. It is a program of its own, not a part of the studio shell.

## What it learns

| goal | begins | paid for | aims at |
|---|---|---|---|
| fall | thrown from one of eight sides at 1.6 or 2.6 × √height m/s | little pain | half the pain of a limp body's falls |
| get up | lying where a limp fall left it | being on its feet, and how far up it is, over the last third | on its feet at the end half the time |
| walk | shoved off the line from behind, .4 to 1.2 | ground covered, less all it wants and lacks | |

The goals go round: a round of each, for every animal, whatever it can do yet (until 2027-01-01 each had to be passed before the next opened,
and nobody passed the first). How it does is told by the network as it is (`EXAMS`), never by a nudged version of it, over its last 12 exams at that
goal. There is one network for every animal; a lesson puts its own skill's head in charge (`school.SKILLS`).

What a body wants is read off what its step measures anyway (`Desires` in `arena.h`), from 0, has it, to 1, has none of it:

| want | read from |
|---|---|
| self over weight | the centre of being and the centre of weight, as far apart as when it stood, and the one upright |
| quiet ears | `adrift` 2 |
| horizon | brightness of the rays above the horizon beside those below it (`seen`), against how it was standing |
| no tipping | `tip` 0 |
| no pain | `hurt_now`, over the mark at which `window.py` calls each kind sharp |
| counterweight ready | how far the free limbs were, about a tenth of a second ago, from where `counterweight.swinging` needs them now |
| counterweight useful | whether the free limbs' torque went the way that law asks |
| step as planned | how far a foot in the air is from the path `aware.leg` planned for it |

`COUNTS` says how much each counts. Falling itself costs nothing. The falling lesson is scored on pain and, a fifth as much, the ears, horizon,
counterweight and steps.

Learning is `classroom.py`'s: mirrored pairs of nudged networks, the better pulling the network its way; here 24 pairs a round, moving all
of the network but the judge (`V`, `R`) and what a branch of the family tree adds (`C`).

## Who drives

Two ways, chosen when it starts:

- **Steering the solver** (`trainer_shell --steer`, `train ... steer`; `steer.py`). The balance solver (`whole.py`) drives, and two small layers
  with bias and tanh, over the school's own brain as taught, say at every joint how strong each law is there (balance, settle, slack,
  brace, yields, crouch, and how readily the resting pose is let go), a little effort of its own (`Body::PUSH` of the joint's peak), and, once for the body,
  how much the solver cares for its weight, height, chest, head and pose. Every skill has layers of its own, 1005 numbers. They start at
  nothing, which is the solver exactly as it is written (`compare.py` holds it to that). Laws that are off as a creature stands stay off until
  a joint asks for them.
- **The network alone.** It says every joint's effort itself, in place of the solver, which it began by copying.

The README of `creature` says of the strengths that no network puts them out. Here one does, by the owner's decision of 2027-01-01.

A tick costs about two and a half times as much when the solver drives: the settling chip has to run.

Pain of a fall beside a body that just drops (1), 2027-01-01, `versus.exe`: over the lesson's throws / over 8 throws no lesson has.

| | Dog | Hen | Horse | Cat |
|---|---|---|---|---|
| solver as written | 4.90 / 5.18 | 6.02 / 4.88 | 4.78 / 5.86 | 5.20 / 5.43 |
| network as taught | 1.10 / 1.24 | 1.10 / 1.06 | 1.05 / 1.02 | 1.19 / 1.16 |
| network, 335 rounds | .91 / 1.03 | 1.11 / .90 | .76 / 1.02 | .87 / .95 |
| steering, 35 rounds (the last 10 at step .08) | .80 / .76 | .93 / .81 | .63 / .79 | .64 / .68 |

How many pairs a round: 8, 12, 24, 48 and 96 were each given the same 1800 tries from the 35 rounds above, the goals going round, one run each
(means of the four animals):

| pairs | 8 | 12 | 24 | 48 | 96 |
|---|---|---|---|---|---|
| pain of a fall, the lesson's throws / new ones | .77 / .82 | .76 / .80 | **.72 / .69** | .73 / .73 | .74 / .76 |
| walk, body heights | .90 | .78 | **.99** | .89 | .95 |

24 stays. None of them learned to get up: trying as the solver does hurts, and lying still is worth more (a limp body -.10 to -.21, the
solver -.72 to -.97, the learned layer -.14 to -.23), so lying still is what it learns.

What steering learned for falling is to turn the balance law off altogether (to 0), yield and brace, and use most of its own effort. So in a
fall the solver's cares say nothing; they matter only to a skill that keeps some balance. Nobody has reached the pass mark of .5, and steering
has not been tried long at getting up or walking.

## On a graphics card

`cuda/` links the same compiled laws into one program for an NVIDIA card, a body to each of its threads, and races it against the processor. The
physics is the same (joints within 3e-3 after 64 ticks with the solver, within 1e-11 in the short runs). The speed is not worth having. Body ticks a second, RTX 3060 beside 12 threads of a
Ryzen 9 7900X, without the school's brain:

| | processor | card |
|---|---|---|
| solver, 64 bodies, 64 ticks | 4326 | 98 |
| solver, 512 bodies, 4 ticks (settling chip hardly called) | 9825 | 696 |
| no solver, 2048 bodies, 4 ticks | 9696 | 1243 |

Not profiled. The likely reasons are that the laws are in double precision, which this card does at a sixty-fourth of its single rate, and that they are
written for one body at a time. Laws emitted for many bodies at once, in single precision, have not been tried.

## Running it

It needs `classroom.py` and `school.py` (branch `claude/cave-school` until that lands) and a Turing that compiles every creature kernel
(commit `e6813738d`, branch `claude/creature-loop-exits`, until that lands). `TURING` and `CREATURES` (the `engine_toy` to import
`creature` from) say where those are; `WORKSPACE` is the folder `nodus/` and `spectral-analyzer/` are in.

    python export.py all        # kernels, animals, meshes and weights into build/; hours with an empty CREATURE_NATIVE_CACHE
    sh build.sh                 # the window, train.exe, check.exe and versus.exe
    cd build && ./check.exe     # no thrown body ends below the floor
    python compare.py           # the native loop beside the same try in Python, for the network and for the solver
    cd build && ./versus.exe brains/steering.bin brains/stages.bin     # who falls best, every brain thrown the same ways
    build/trainer_shell.exe     # --steer for the steering layer. 1-4 one animal, 0 all, Space run again, T training on or off, Esc quit

What is learned is kept in `build/brains/` every 5 rounds, in `steering.bin` or `stages.bin`. The dark animal behind each is the solver as it
is written, or the network before any of this: `solver-taught.npz`, which learned to copy the balance solver from 4000 steps of its work.

## Not done

- The judge does not tell the skills apart yet: it finds all four about as relevant. The lesson chooses the head, so nothing yet
  decides, outside a lesson, when to go from falling to getting up.
- The step law does not move the feet; the network drives every joint, and is only scored on the plan.
