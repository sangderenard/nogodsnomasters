# The creature trainer

A window where the cave animals learn, in order, to **fall** without getting hurt, to **get up**, and to **walk**. Their own meshes,
Turing's compiled kernels and the school's network, with no Python running: SDL3 and OpenGL, set up as `studio_shell.cpp` does, drawn with
`window.py`'s shaders from the side and with no perspective. It is a program of its own, not a part of the studio shell.

## What it learns

| stage | begins | paid for | opens the next when |
|---|---|---|---|
| fall | thrown from one of eight sides at 1.6 or 2.6 × √height m/s | little pain | its falls hurt half as much as a limp body's |
| get up | lying where a limp fall left it | being on its feet, and how far up it is, over the last third | on its feet at the end half the time |
| walk | shoved off the line from behind, .4 to 1.2 | ground covered, less all it wants and lacks | |

Every animal opens its own stages and goes on practising the ones it has. Whether it passes is told by the network as it is (`EXAMS`), never by
a nudged version of it, over its last 12 exams. There is one network for every animal; a lesson puts its own skill's head in charge
(`school.SKILLS`).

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

## Running it

It needs `classroom.py` and `school.py` (branch `claude/cave-school` until that lands) and a Turing that compiles every creature kernel
(commit `e6813738d`, branch `claude/creature-loop-exits`, until that lands). `TURING` and `CREATURES` (the `engine_toy` to import
`creature` from) say where those are; `WORKSPACE` is the folder `nodus/` and `spectral-analyzer/` are in.

    python export.py all        # kernels, animals, meshes and weights into build/; hours with an empty CREATURE_NATIVE_CACHE
    sh build.sh                 # the window, train.exe and check.exe
    cd build && ./check.exe     # no thrown body ends below the floor
    python compare.py           # the native loop beside the same try in Python
    build/trainer_shell.exe     # 1-4 one animal, 0 all, Space run again, T training on or off, Esc quit

What is learned is kept in `build/brains/stages.bin`, every 5 rounds. The dark animal behind each is the network before any of this:
`solver-taught.npz`, which learned to copy the balance solver from 4000 steps of its work.

## Not done

- The judge does not tell the skills apart yet: it finds all four about as relevant. The lesson chooses the head, so nothing yet
  decides, outside a lesson, when to go from falling to getting up.
- The step law does not move the feet; the network drives every joint, and is only scored on the plan.
