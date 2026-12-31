# Creatures: continuation, 2026-12-31

Paused at the owner's request so a collaborator can work on this. Everything is pushed, unfinished parts included, on
`claude/magical-maxwell-t5njdi` in nogodsnomasters (`engine_toy/creature`) and Turing. No background work is running, and nothing
more will be pushed until there is feedback.

## Where it stands
| Part | State |
|---|---|
| One force sum for the whole body (`whole.py`) | Built and compiled. Person, hen, dog and theropod stand still until shoved. |
| Shift, loaded-foot hop, third hop (`aware.py`) | All three fire after a shove on person, hen and theropod. The dog fell before its third hop in the latest run (0.6). |
| Staying up after those shoves | Not achieved. Person down at tick 460, dog 251, theropod 323 (shove at 120, 240 ticks a second). The hen was still up at tick 432, the last line kept from its run. |
| Fight stance, crouch (`crouch.py`) | Built. Elephant and praying mantis feet do not stay level: they need a smaller `wide`. |
| Yoke and buckets (`yoke.py`) | Built; the moment matches direct maths on the horse. Window controls not tried. |
| Creature physics out of the page's JavaScript (`instinct.py`) | Done; the page runs the same compiled kernels. |
| Vibration law inside the sum | Just fixed. Dog, 9 Hz: 0.50 mm without it, 0.23 mm with it. Person and hen not rerun since. |
| Shove page | **Not updated.** The live page still has the older laws. See below. |
| Learning compiled into a kernel | Not started. Design below. |

## The last changes
- **Bodies sank unshoved.** On the first ticks, feet a hair off the ground dropped out of the footing, and the height was then
  measured from the wrong floor. `wants` now chooses the footing by height on the first tick. A body also starts calm.
- **The vibration law worked against itself in the sum.** Its answer went in as a weak wish about the pose, and it allowed for joint
  springs the sum does not have. Its answer (`said`) is now a force the solve plans its motors against (`bounds`, `solves`), and
  `recall` hands it zero stiffness and damping while the sum is on (`calm_stiff`, `calm_damp`).
- **The built page would not start.** The browser module lacked `__multi3` and `turing_validation_error`. `live.py` now supplies
  the first (checked on a million products) and the page the second, and the build stops if anything else is missing. The page has
  not been rebuilt or opened since.
- **Turing** (pushed earlier): a value read both inside a loop and after it could be scheduled in the wrong order. Fix in
  `glsl_deployment_strategy.py`, test `tests/test_loop_result_region_order.py`.

## Tests
- `test_creature_settling.py`: the tremor test last failed before the final vibration fix and has not been rerun. The whole-person
  test failed too (0.885, wants above 0.99). The rest of the file has not been run with the new laws.
- `test_creature_taxonomy.py` and `test_creature_maker.py`: 9 pass, 1 fails. `test_the_compiled_step_is_dynamics` compares the
  compiled step with `dynamics.py`, which has no force sum. Turning the sum off in that test (`one.summed = False`) is the likely
  fix; not tried.
- Not run since the new laws: `test_creature.py`, the window tests, `evolve.py`, `record.py`, `practise.py`, `row.py`.

## Weights
`weights/balancing/person`, `falling/person` and `falling/hen` are included as they were, from an evolution run under the old laws.
All strengths and networks predate the force sum and need training again. When a network drives, it still bypasses the sum.

## Next, in order
1. Rerun the tremor tests on all three bodies, then the rest of the tests.
2. Rebuild the page, open it in a browser, shove, and see the shift, hop and third hop there. Then update the artifact and
   `examples/meowdoku/web/shove-the-creatures.html` in Turing.
3. Compile the learning (owner's request, so it can be watched live). Design: one kernel in the tick; each creature takes the same
   shove with its strengths nudged up, then down, scores its pain, takes an Adam step, and lays the result onto `foot_k`, `shift_k`,
   the leap knobs and `scale_*`. What it has learned must survive standing up again. The page gets a Learn button and shows each
   round's pain. `evolve.py` then drives the same kernel.
4. Train again under the new laws, then walking, falls to rest with cumulative damage, and frailty.

## What the owner has asked for
- Everything compiled from Python through Turing. No physics in JavaScript.
- One sum: every want at once, none replacing another. The launch is added to the sum, not made the body's only goal.
- Shift at once, hop right after, then a third hop straight up off all feet, then a wide fight stance. Each hop has its own learnable
  trigger and strength, and urgency grows exponentially with the tip.
- Strengths are learnable parameters, not network outputs, and are not chosen by hand per creature.
- On the page every physics option starts on, tremor starts at normal, and all the buttons stay.
- Under strong shoves nothing is expected to stand yet; networks will refine it.
- A compiler fault is fixed before moving on.

## Tools (`creature/tools`, run from `engine_toy`)
Set `CREATURE_NATIVE_CACHE` to a folder to keep compiled kernels. Changing anything in Turing's `src` makes them all stale: about 14
minutes for the kernels and 10 for the chips on four cores. Build before running several things at once, or each builds the same ones.

| Tool | What it does |
|---|---|
| `build.py` | Builds every kernel in the tick, four at a time |
| `bk.py wants` | Builds one kernel |
| `nat.py person .5` | Shoves a compiled body and prints its steps and hops |
| `sink.py person o cbstl` | Stands unshoved, `o` with options off, then with the ones named |
| `tre.py dog` | 9 Hz tremor with the vibration law off, then on, joint by joint |
| `page.py` | Builds the page into `CREATURE_OUT` |
| `watch.js` | Shoves everything in a browser and counts the hops. It needs a `live.html` beside it with `const herd = creatures.map` changed to `const herd = window.HERDED = creatures.map` |
