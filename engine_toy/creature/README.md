# The creature

A posable, simulated humanoid for Machine Sim, saved as standard glTF 2.0 with a VRM 1.0 humanoid in the same
file. Blender, Unity, Unreal, Godot and three.js read it; none of them is needed to make, move or save one.

```python
from creature import Creature
c = Creature(seed=7, mode="everyday", locks={"hairstyle": "Messy bun"})
print(c.concept())
c.reroll(8, keep=("hairstyle", "garment"))      # lock some, draw the rest again
c.pose("Arms crossed").save("someone.glb")      # set down in a pose
c.request("Holding a coffee cup")               # or ask the drives for it
c.tick(1/60)                                    # and let them get there
Creature.load("edited_in_blender.glb")          # its own file back, or any humanoid rig
```

From a shell, in `engine_toy`: `python -m creature someone.glb --seed 7 --mode everyday --lock hairstyle="Messy bun"`.

| File | What it holds |
|---|---|
| `look_library.json`, `look.py` | 20 categories, 419 options, the rules between them, drawing with locks |
| `skeleton.py` | 54 bones on 84 pins from `joints.py`, each turned by a geared `ServoMotor`; `graph()` is the Machine Sim document |
| `law.py`, `native.py` | one tick of the motion: the reference in array form, and the same law compiled by Turing |
| `dynamics.py` | state, setpoints, contact points, balance |
| `righting.py`, `resonance.py`, `reflex.py` | the solved effort, the shake canceller, the learned reflex |
| `poses.py` | the 20 poses, hands placed by solving the arm's pins inside their stops |
| `body.py` | body, face, hair, clothes, make-up and materials |
| `fabric_profiles.json`, `fabric.py` | which parts are cloth, what cloth, and relaxing it into the pose |
| `hair_profiles.json`, `hair.py` | the optional strand solver |
| `gltf_io.py`, `creature.py` | files in and out, foreign rigs, the `Creature` itself |

## Any creature

`anybody.load("hound.glb")` takes a skinned file of any species. The skin's enclosed volume gives each bone its mass, middle
and inertia; the lowest skin gives the feet, however many; what two or more feet hang from is the trunk. `center_of_mass()`
and `stance()` read it, and `dynamics()` stands it up on the solved righting. Joints a file says nothing about get stops of
60 degrees each way and strength by the weight they carry. What is marked as cloth, or called hair, is not weighed.

`Composition` is what it is made of: bone thickness, fat, skin, air and each one's density, laid out by how deep a point is
and how surrounded; `remake(fat=.4)` changes it, and `field=` takes any density of your own.

## Creature maker

`python -m creature.maker` opens one page: a person, dog, horse, cat, elephant, hen, lizard, frog or theropod, smooth-skinned
over its bones. Drag joints, tap or drop a resting pose, change any part's length and thickness and what the flesh is made
of, look inside, and see the weight, the centre of mass and what it rests on as you go. It saves a glTF that holds the pose
and the composition; `anybody.load` reads both, weighing the body unfolded, as it was skinned.

`maker/plans.js` is the animals and their poses, `solve.js` the skin, tissues and stance, `page.html` the hands on it.

## Kinetics

A pose is requested, never assigned: each drive makes at most its motor's torque at its present speed. The state
is the pin angles and the free hips, so a joint cannot come apart. `Dynamics(tensors=...)` runs the compiled
kernels by default; `"numpy"` and `"abstract"` run the reference law, for checking and where Turing is absent.
The first compiled run on a machine takes some minutes and is then cached by source and compiler
(`CREATURE_NATIVE_CACHE` says where). Fingers and eyes follow their setpoints without load.

The body steers by two points: its centre of mass (`center_of_mass()`) and its own centre, the trunk's (`center()`).
Hips and waist answer the lever between them, beyond the one the asked pose has, so the weight bears on the ground as if
it were elsewhere (`illusory()`); at rest the two agree. Trunk and head each right themselves to the world, and what is
nearly right is left alone. `dynamics.balance = "ankles"` turns all of this off.

Two more controllers are there to be chosen; `"whole"` stays the default.

- `balance = "intent"` (`righting.py`) solves the lever: where the ground should push, and the torque every pin owes for
  it. `resonance.py` finds what each joint's location shakes at (windowed FFT, RMS) and holds a vector against it.
- `balance = "reflex"` (`reflex.py`) is a transformer over the pins, on AbstractTensor, taught what the solve will ask
  `nerve` samples from now. It feels its joints, an inner ear in the head, and what its own efforts led to. Two ears and
  a bank of complex oscillators are newer than the shipped weights, which do not hear them yet. A case is a
  low-rank correction laid on the general network (`corrected`). `reflex_weights.npz` is the general network, trained
  on random stances; after a shove, acting 100 ms late, it lets the head swing 2.5 degrees where the solve acting as
  late lets it swing 4.6, and acting at once 1.9 (medians of 40 unseen stances). It stands no more often: no step is taken.

`dynamics.nerve` is the delay between feeling and acting, in control samples. `dynamics.torque` is what the drives make
after the ground has pushed back.

The mid-stride walking poses are moments of a walk; held still, they fall over.

## Cloth

A primitive is cloth when its material's `extras.fabric` names a profile; `_FABRIC_HOLD` on its vertices says how
firmly each is held to the body (1 at a waistband, neckline or shoulder seam, 0 where it hangs). `c.fabrics()` lists them.

Saving relaxes the cloth with `spring_network_step`, the law under the House's curtains and Nodus's
`spring.network.batched`, over the posed body and the layers beneath. The result is a shape key, `Drape`, on in
the `Pose` action and off in the others, where the clothes follow the skeleton. `save(..., drape=0)` skips it.
`fabric.Wardrobe.step` carries the same cloth along with a moving body, but recorded clips do not include it yet.
Garments do not collide with themselves. Profiles are typical handbook values, not measurements.

## Hair, strand by strand

Optional, for stills. The file's own hair is a light shell; this grows and settles real strands instead.

```python
from creature.hair import Groom
c = Creature(seed=7, figure=Figure(hair_type="Curly", hair_product="Mousse"))
g = Groom(c, 1_000_000).settle()        # as many strands as you will wait for; g.at_rest says if it got there
g.save("hair.usda")                     # curves in the creature's own space, beside c.save("someone.glb")
```

`hair_profiles.json` has six hair types and seven products. A type's diameter gives its stiffness against its own
weight; a product multiplies that, adds weight and damping, and draws locks together. With no product named, a style
gets its usual one. The style is where the hair starts and what it tries to hold; the head, the clothes and
the crowd of other hair decide the rest. Import the `.usda` in Blender with File > Import > Universal Scene
Description and hide the `Hair` mesh. Strands do not collide one with another, only with how dense the hair is, and
curl is drawn onto the settled strand and not simulated.

## Blender

File > Import > glTF 2.0. When exporting again, tick **Custom Properties** to keep the look, and **Attributes** to
keep the hold; without them the rig, pose and clips still come back, cloth is recognised only if the look was
kept, and it is held by its highest parts.

## Tests

`python -m pytest tests/test_creature.py`. Set `CREATURE_BLENDER_PYTHON` to a python that has `bpy` to include
the round trip through Blender.

## All of them, live, in a window

    pip install pygame moderngl
    python -m creature.window            # all 26, or name some: python -m creature.window dog person member

Nothing in it is a browser. Turing compiles the motion the first time (a few minutes, and it needs `clang` or whatever Turing builds
with), and later starts reuse it. Drag from a creature to shove it. `T` steps through a normal, tired and severe tremor, `B` braces, `V` turns the settling law off
and on, `F` draws the force each node needs. Every creature on show runs on its own thread; the corner says how near real time that is.
All are drawn about as big as each other, and solved at their own size: real metres, kilograms and each limb's own moment. Every
length, time and force in the laws goes with the height of the body's weight, its mass and `sqrt(height)`, so a 35 mg ladybug
and an 80 t mech run on one compiled step, each at its own tick. What stands lower than a metre is shown slowed.

`stock/animals` came from the creature maker, `stock/house` are the House's own guests.

## Machines

`machines.py` builds walking machines from rows: what a part hangs from, its joint, its weight, its stops and its blocks. They are at
their real size (Heron 30 t and 7.4 m, Bastion 80 t and 11.9 m), and `extras["mass"]` in the file holds each part to its weight.
`machines.write("heron", "heron.glb")`; the built files are in `stock/machines`.

## Insects

`insects.py` has a ladybug (7 mm, 35 mg, six legs) and a praying mantis (3.4 g, four legs and two claws) in the same rows as the
machines. Their weights are typical adults', shared among the parts by eye.

## Tranquilizer

`tranquil.py`: tension fades while two low-passed ears are quiet, and is back in a moment when they feel motion. A muscle that keeps
pushing earns its tension back (`tolerance`, which leaks away). `one.ease.strength = .6` turns it on; it is off by default.
A tremor that comes from the muscle's own tension falls by 50 to 59% (person) and 14% (hen). One forced from outside does not: it
grows by 6 to 37%, because there is less spring against it. If the muscles let go of the load too (`keeps=False`) the hen rocks and a
shoved theropod falls; with the tolerance it stays up.

## What it knows of itself (`aware.py`)

All compiled with the step, so window and page run the same thing.

- **Two centres.** The weight's, wherever the parts put it, and the centre of being: the trunk's middle, from which it holds itself
  upright whatever the weight does. Hips and waist work on the lever between them. Window and page draw both.
- **Stepping** (`one.stepping.strength = 1`, `G`): when the weight is heading past the edge of its feet, a foot goes up, over and down
  to where the weight will be, never across to the other side, and its leg braces and damps for the landing. In twelve shoves each at
  .5 and .7 m/s it keeps the theropod and the person up longer and costs the dog and the hen some. `stepping.k` is one row a foot, for training to set.
- **Two urges to step, overlapping**: the off foot shifts early, low and quick, and the other makes the catch before it has finished.
  `stepping.k` and `stepping.shift` hold each one's numbers. Over six shoves the hen gains half a second by it; the theropod loses some.
- **Tipping** (`one.spans["tip"]`): how near the weight is to going over, from its place, its speed and its footing, and how urgent that
  feels, which rises steeply about the edge. It is the ring round the weight.
- **Pose indifference** (`one.spans["adrift"][0] = aware.LETS`, `I`): at trouble the resting pose stops pulling, and is only taken up
  again as the ears settle. As it is it buys no time by itself.
- **Pain** (`one.pain`, `P`): a row for the hips and each joint, a column for impact, overextension, overexertion and jerking: `now`, the `worst`, and
  `damage`, which adds up.
- **Eyes** (`one.spans["seen"]`, `E`): six fixed random rays an eye, one brightness each.
- **A power cord** (`one.cord = True`, `O`) at the base of the skull, for a robot. `python -m creature.aware dog.glb robot-dog.glb` puts one in a file.

A foot that carries weight stiffens its leg and kicks off before it lifts (`kick`, `kicks`).

## The stable (`stable.py`)

`python -m creature.stable` serves the shove page and the maker on this machine; the maker's "Send to the stable" weighs a creature and
keeps its `.glb` in `stock/stable/`. It is then on the shove page, in the window on key 6, and recorded with the others.
`python -m creature.stable pack mine.glb` writes `mine.creature`, which "Add a creature" takes on any copy of the page. The roster turns
each creature on and off; the fewer are out, the larger their windows.

`python -m creature.record out/` writes what every creature senses, suffers and does through standing, shoves, falls, tremor and
slackness, a file each, with the graph of its joints.

## Learnable strengths

`one.scale[law]` holds one number a joint for each of `live.LAWS` (balance, settle, swing, slack, brace, yields, crouch), all 1. It
multiplies what that law says there. These are parameters: training adjusts them, they are kept with the creature's weights, and
they stay as they are while it runs. No network puts them out. The strengths written in the laws are only where training starts.

## Bracing and the crouch

`tranquil.py` also goes the other way: muscles that pull against each other cancel and leave a stiffer, better damped joint.
`ease.core` radiates that from the trunk when the ears are alarmed, less with every joint; `ease.local` spreads it over the body's own
graph from a joint that is giving way. `crouch.py` lowers the weight a little and puts the arms out, by the least turning that
keeps the feet, trunk and head where they are. `B` in the window is half a crouch with the core braced.
It leaves less motion behind, but does not by itself put off a fall: when they do go down, bracing makes most go down sooner.

## Tremor

`tremor.py`: every muscle's push is unsteady by 1.8% of itself, between 1 and 12 Hz, and the limb's own weight and stiffness make the
rest: a tenth of a millimetre or so at a person's hand. `tired` is three times that, a factor of ours; `severe` adds a 5 Hz beat.
The settling law takes out most of a steady 9 Hz shake (person 73%, dog 78%, hen 32%). A muscle's own noise never repeats, so it can
barely be foreseen: about 10% of a severe tremor goes, none of a tired one.

## Settling vibration

`resonance.settling` is one AbstractTensor law, compiled by Turing into one chip that serves every body:

1. the FFT of where every node was over the last 32 samples (7.5 to 30 Hz), which says where each will be and how hard it is thrown;
2. that throw put on every joint's lever with the loaded feet staying put, and each joint's own spring and damper at the turn it
   feels, and so the torque that must be behind the shake;
3. less what the balance law and this law are already pushing, so neither is answered twice;
4. answered joint by joint, only as far as its shake is the same one it was 16 samples ago, so what a shove leaves is not taken for one;
   that is a rock, 2 to 6 Hz and slower and some thirty times larger, which within the window looks like a node going
   steadily somewhere: each node's momentum is found and stopped through the same levers;
5. put on every joint by its lever arm, each within a quarter of its strength, and what one is short of goes to the others.

## Counterweights

`counterweight.swinging` is a second chip, for when the ground alone cannot turn the weight back:

1. where the weight is heading is x = place + speed/w, with w = sqrt(g/h). It comes back as fast as it can without rocking
   past when the ground's push and the body's turning act together at 2x, so there is no strength to tune;
2. the ground pushes only inside the footprint; what of x hangs over its edge is owed by what is free to swing: head, trunk,
   arms, tail. Never a leg, which is there to catch, and nothing that bears weight;
3. of all swings that pay it, the one that takes least motion energy, with every part's own moment of inertia counted;
4. then the limbs come home.

They take up turning in the way of the fall, as a person's arms do, which leaves the body less. It buys time rather than saving
falls: shoved too hard to stand, a body takes this much longer to lean 30 degrees (median of 13 to 16 falls):

| | no swing | counter-rotate | push the weight back |
|---|---|---|---|
| person | 0.88 s | +221 ms | -4 ms |
| horse | 0.68 s | +123 ms | -154 ms |
| theropod | 0.84 s | +67 ms | +92 ms |
| hen | 0.86 s | +40 ms | +29 ms |

The trained reflex learned beside the older `Canceller` and keeps it.
