# The labyrinth behind the nexus

What the owner asked for, 2026-12-31: four doors at the points of the compass that are hallways, not portals; behind them a labyrinth
as hard as research can make it, made by procedure. In its evil mode it takes away and regrows what nobody is in, with stones that close
slowly and open again, never while anybody is there to see. Whoever is caught in such a part is trapped: deep down they are flooded, higher
up something else has them, and they wake in the nexus. "It starts as an almost impossible puzzle granting nothing, and if solved, is just
deadly."

| | Where | State |
|---|---|---|
| The plan: 55 by 55 cells, 132 m a side, 6.8 m deep | `labyrinth.py` `plan` | made, measured |
| The stones: cells, ways, walls, cracks, gate stones | `labyrinth_stone.py` | made |
| What stands about a visitor | `labyrinth.py` `lay` | a Python chip |
| Evil mode: changes unseen, flood, cave-in | `labyrinth.py` `mind` | a Python chip |
| The bear, for whoever is caught higher up | `labyrinth.py` `bear`, `_hunt` | a Python chip |
| Hunting it: pistols, bullets, wounds | `wounds.py`, `creature/anatomy.py` | a Python chip |
| Water that one swims in, ladders, ropes | `hub_rows.py` `walker_hold`, `labyrinth.py` `hold` | compiled by Turing |
| Any sound | | not made |
| Other animals, and calm ones | | not made |
| More than one visitor at a time | | not made: the chips hear one occupant |

## Why it is made so

What was read is linked. "Snippet" means that only a search engine's extract of it was read.

| Finding | What the labyrinth does with it | Source |
|---|---|---|
| Junctions and choices at each count about equally for how hard a route is | The seed is the one of 160 with the most choices on its shortest way: 131 cells, 83 yes-or-no questions' worth | [Bock and Huang 2023](https://www.preprints.org/manuscript/202306.0471), snippet |
| Rings in the network are among what makes a building hard to find one's way in | A third of the neighbouring sectors have a gate nobody needs, and dead ends are opened into rings | [study of navigation in buildings](https://centaur.reading.ac.uk/96695/9/journal.pone.0247818.pdf), snippet |
| A hand on the wall finds the way only where all walls hang together | The heart is where no hand on any wall, from any hallway, ever comes | [Maze-solving algorithm](https://en.wikipedia.org/wiki/Maze-solving_algorithm), read |
| The maze at Chevening was probably the first made with islands so that this rule fails, and it has no dead ends | The same | [Mathematical Gazetteer](https://mathshistory.st-andrews.ac.uk/Gaz/Chevening/), snippet |
| Long stretches without a bend or a branch spoil a maze | Ways turn whenever they can | W. H. Matthews, [Mazes and Labyrinths](https://www.gutenberg.org/files/46238/46238-0.txt), 1922, read |
| People take the way that points most nearly at the goal, runs straight, and is wider or brighter | Torches hang only where the shortest way is not; the steep ways down to the heart are narrow and dark | [review of route choice](https://link.springer.com/10.1186/s41235-018-0098-3) and [a Sheffield thesis on buildings](https://etheses.whiterose.ac.uk/id/eprint/14963/1/521909.pdf), snippets |
| Without the sun people walk in circles and do not notice | No sun, no sky, no far view | [Souman and others 2009](https://pubmed.ncbi.nlm.nih.gov/19699093/), snippet |
| A room changed behind somebody's back is seldom noticed | Only what nobody sees is changed | [Suma and others 2012](https://illusioneering.github.io/publication/suma-impossible-2012/suma-impossible-2012.pdf), snippet |
| Floods make caves that are mazes: nets of cracks, and webs along the beds | Below 2.2 m the winding ways become webs of short forks, and they flood | Palmer, [Origin and morphology of limestone caves](https://digitalcommons.usf.edu/kip_articles/3863), snippet |

And what people have built. Each is credited with what its source says and no more.

- **The labyrinth at Hawara, Egypt.** Strabo saw it, and wrote of winding passages in which no stranger found the way without a guide
  ([The Past](https://the-past.com/?p=84585), snippet; Matthews, read, tells of his visit).
- **Chavín de Huántar, Peru.** Galleries under the temple in which sound seems to come from everywhere. The excavators think the effect was
  wanted, and say it is not proven ([Archaeology](https://archaeology.org/issues/online/digs-discoveries/listening-to-the-gods-of-ancient-peru/), snippet).
- **Gate Pā, Aotearoa.** Māori defenders let attackers come through the palisade into a maze of trenches, and had kept them from learning
  what was inside ([article](https://ojs.victoria.ac.nz/aha/article/download/6793/5944/9423), snippet).
- **Derinkuyu, Cappadocia.** Great stones that roll across the passage and close it from inside, and passages one person wide
  ([History](https://www.history.com/articles/derinkuyu-turkey-underground-city), snippet). Ours come down instead: a stone that rolls needs rock beside the way to roll into, and here is another way.
- **Himeji, Japan.** An approach that winds about the keep through gate after gate, with dead ends. It was never attacked, so nobody knows how well it
  would have worked ([World History Encyclopedia](https://www.worldhistory.org/Himeji_Castle/), snippet).
- **Stone labyrinths of the Baltic coasts.** One path and no choices. That fishermen caught bad winds or spirits in them is folklore, and there is little of it
  ([Westerdahl](https://urn.dsm.museum/DSA/DSA35_2012_261300_Westerdahl.pdf), snippet; Matthews was told they were children's games).

## How hard it is

`labyrinth.people` walks as the findings say people do: toward the goal, straight on, seldom back, remembering the last junctions. Of 20 such
walkers none came to the heart within 12,000 cells, which is 29 km. It is a model of people and not a trial with people.
There is always a way: a sector grown anew is joined to all its gates, and the gates between sectors never change.

## How it runs

Only what somebody can see exists. 276 pieces of stone are bodies with a pose each, and `lay` sets them down about the visitor: every cell in a
straight line of sight, and a few round each corner. A piece that stays in sight is never moved. So the labyrinth can be as large as its
numbers, and a part that is grown anew costs nothing.

Evil mode is off until somebody stands at the heart. Then, every few seconds, it takes a sector near the visitor that nobody sees: the stones
come down in its gates, it is grown anew, and they go up again. After 75 s in the labyrinth it may be the visitor's own sector. Its gates close one
way only, unseen; whoever leaves in time gets away. Somebody who stands where a gate can be seen keeps it from closing: after 25 s it gives up
and begins elsewhere. Three things happen to whoever is shut in, and each ends with the lantern going out and the nexus round them.

- **Below 2.2 m, the water.** It has been coming down the walls and rising since the first stone moved. They swim in it and come up with it,
  until there is no more room under the ceiling.
- **Higher up, the ceiling** comes down on them, stone after stone, or
- **the bear.** It was in the farthest corner all along: 1.35 times the size of any, furless, pale, with red eyes. It comes by the ways
  there are at a walk, and at a run once it sees them. Its shape is the black bear of `creature/stock`. Its walk is written by hand in
  `labyrinth.bear` and is to be replaced by the creatures' own networks (`creature.school`, `creature.classroom`), which train apart.

## Shafts

Some ends of a way have no ceiling. Their walls go on up 6.4 m to a grate with daylight over it, and an iron ladder or a rope goes up there. The
daylight is a lamp, and the grate does not open. But it is the last place the water comes to, and the bear does not reach who is up one: it comes in under them, stands up and looks at them, and has them when they come down.

Walk into a ladder and you climb it; look down and you go down; back off the lowest rung, or jump, and you are off. A rope is taken by looking up
it. In water you float with your eyes just above it, and go under by looking down and going on.

## Hunting

On a bench in the nexus lie three of the house's pistols, each loaded with one round. The bench and its trigger board are the house's too. To
reload, take a case and a slug of the pistol's kind, a primer and a filler, hold the empty pistol and press RELOAD. There is enough for one more
round each. What a bullet does is worked out on the way it goes, with no hit points anywhere.

- The bear carries its insides: hide, fat, muscle, bones, heart, lungs, vessels, liver, gut, brain and spine, laid out in the bodies it is drawn in
  and moving with them (`creature/anatomy.py`).
- A bullet goes straight on and is slowed by everything it goes through, each by its density and strength. It stops, or comes out again.
- What it cut bleeds at the rate that vessel carries. Blood lost, a stopped heart, a collapsed lung, or a hit to the brain or spine take the animal down, each in its own time.
  A broken limb drags, and it runs slower.
- Blood falls where it goes, and bullets leave their marks on the stones. When it lies still, the gate stones go up again.

What is simplified: the bullet's whole way is worked out at once, so it does not drop or take time to get there. The bullet and the wounds are a Python chip and not a compiled one.

A way down keeps the ceiling of its highest step, because whoever comes down has the head over the next steps while still on this one.

To try evil mode without finding the heart, start `mood` with its number `EVIL` at 1.
