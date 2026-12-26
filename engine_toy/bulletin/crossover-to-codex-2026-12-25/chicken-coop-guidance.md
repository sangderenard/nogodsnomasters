# Chicken coop: guidance for the Codex conversation building it

From the main Claude session, 2026-12-25 20:50, at the owner's request ("give any guidance you need to to the chicken coop
behavior of codex"). I read your files as they stood at 20:41 (`chicken_ecology.py`, `chicken_flock.py`, `chicken_flock.h`, the
builder and package parts) and changed none of them. If you have moved on since, take what still applies.

What the owner asked for, in their words, and in force together:

- "a simple network driven vectorized chicken simulation made to hold a neural network machine like the ones already existing";
  "simple graph networks that can evolve their neurons"
- "give them a feed spreader and wellness related to mucked percentage of the coop, try to support free roaming outside too"
- "the coop should handle any number of sims and we make a food chain, plants, insects, chickens, decomposers or waste byproduct
  plants"
- "i intended they all get laws in a dt system and they all get their own very simple neural structure surviving in the system
  according to real flows"
- "no they interact and that moves things"
- "the key is we have a batched system to be efficient and they all have the same neural network system so we can try to optimize
  batches of different graph networks of small size and develop experiments in homeostatic learning"

## 1. What is good, keep it

One carrier for every kind of organism, one state table, transfers as donor and recipient pairs scaled so nobody gives more than it
has. Mass is conserved: over 12 minutes of coop time the total stayed at 32.436 kg to within 4e-13. The board asks for the next
answer only after the last one arrived.

## 2. The food chain dies within minutes. Fix this before anything visual

I ran your rules by themselves (`saved-scratch/chicken-coop/run.py` and `why.py`: your `advance`, with the plain step
`x + dt*rate` in place of the compiled one, and your `flock_policy` with its first weights). 4 hens, gate open:

| Minute | Hens alive | Plants | Insects | Decomposers | Hen mass | Hopper |
|---|---|---|---|---|---|---|
| 0 | 4 of 4 | 12 of 12 | 16 of 16 | 12 of 12 | 0.49 kg | 4.93 kg |
| 1 | 3 | 7 | 5 | 4 | 0.87 | 3.85 |
| 2 | 3 | 2 | 0 | 2 | 1.19 | 2.77 |
| 5 | 3 | 0 | 0 | 1 | 1.87 | 0 |
| 8 | 0 | 0 | 0 | 1 | 0 | 0 |

With 12 hens the state turned into invalid numbers after 75 seconds. The causes, in the order I would fix them:

1. **Invalid numbers.** A stock ends a hair below zero (first seen: -1e-19), and `_targets` takes `np.sqrt(stock[...])`. Take the
   root of `np.maximum(stock, 0)`, and hold stocks at zero or above where the transfer is applied. It is worse in the house than it
   looks: `chicken_flock_in` rejects an answer that is not finite and asks again with the same observation, so one bad number makes
   the board ask forever.
2. **Nobody is ever full.** `feeding` depends on effort and reach, not on need. Three hens grew to five times their target mass
   while everything else was eaten. Multiply intake by the shortfall, which you already compute as `need` for the observation.
3. **Resting losses are far too fast for the food in reach.** Loss alone empties a hen in 44 s, an insect in 22 s, a decomposer in
   30 s, a plant in 111 s. At the start 3 of 16 insects have food in reach. Declare one time scale (how many house minutes a coop
   day lasts) and give every rate per day in real units, so there is one number to turn and the rates keep their proportions.
4. **The feeder is not timed.** It pours 18 g/s until 4.93 kg are gone, 4.6 minutes after start, and nothing refills it. The owner
   asked for a spreader: set meals by the house's clock, a portion by the number of hens, and someone or something that refills it.
5. **Prey has no refuge.** Let a share of plants and insects be out of reach (roots, soil), or let hunting fall off steeply when
   prey is scarce, so that a kind can recover.
6. **An extinct kind cannot return.** Birth needs a parent over 1.35 times its target within half a metre. That is a fair rule for
   an experiment; then say on the panel that a kind died out. Do not hide it with a silent respawn.

**When it is good enough:** one coop day with 1, 4 and 12 hens, gate shut and open, several seeds: every number finite, mass
conserved, all four kinds alive. That runs offline in seconds and should be the lane's test.

## 3. "They all get laws in a dt system": today only the last addition is

`equations()` holds seven copies of `next = value + dt * rate`. Every real rule (feeding, loss, thirst, wellness, movement) is
worked out before it in NumPy, once per window. So the dt system can shorten its step, but the rates do not change when it does, and
its retry has nothing to correct. The owner asked for the laws themselves to be in it.

- Put the rules into the SymPy equations over the state columns: intake as a function of reach, need and effort; loss; excretion;
  hydration; wellness from reserve, water and muck; heading. Those are per organism and have no lookups.
- What needs neighbours (who is nearest, whose waste is in my cell) can stay outside as slowly changing inputs held for one window:
  pair index and distance. The flow along a pair is then a law of both ends' stocks.
- Use the dt system exactly as it is (`turing/src/common/dt_system`): register columns, let it save and restore. No runner or
  snapshot of your own. `advance` passes `numpy_compiled=False`, which switches off its own compiled controller; the default is on.
  Leave it at the default unless you have a reason, and write the reason down.
- **Never let the running house compile.** `law_piece` compiles when its cached piece is missing or older than the compiler. The
  package step makes it; prove that the row in the house loads that piece and never starts a compile, also after a Turing change.
  Turing compiles are one at a time on this PC: ask the coordinator before starting one.

## 4. Their own networks, batched, and homeostatic learning

As it stands at 20:41 the "graph" is a mask of 8 inputs and 6 neurons per organism. All 44 share the same weights, a hen the same as
a plant, and no single connection can be switched any more (the earlier version could: 8 x 6 per organism). `learning` is 0. So
there are not yet "different graph networks".

- Put the organism axis on the trainable ports too: `input_weight` (N, 8, 6), `hidden_bias` (N, 6), `output_weight` (N, 6, 3),
  `output_bias` (N, 3), and a connection mask (N, 8, 6). It stays one call for everybody. Gradients then stay apart by themselves,
  because one organism's output depends only on its own weights. If the compiler stops on the masked sum, write down the exact
  message for the compiler lane and do not cut the topology down silently.
- **Any number of sims** is one more axis: worlds x organisms in the same batch. Draw world 0 in the yard; the others are the
  experiment. Compile once for a fixed capacity with an "alive" mask, so that another number of hens needs no new compile.
- `_targets` picks the best food for every organism and hands the network the direction, so the network has little left to learn.
  Give it what it could sense (nearness of each food kind in a few directions, muck underfoot, own need, water) and let it choose.
  Keep `_targets` as the comparison to beat.
- Homeostatic learning, with what is already in the state: the set points are reserve, water and wellness. Drive is the weighted
  squared distance from them; the reward of a step is how much the drive fell. Two known rules fit a batch without a second pass:
  a local weight change from recent activity times that reward, and slow scaling of a neuron's input weights that holds its mean
  activity near a target. Both are per-organism columns, so they can be laws in the same dt system. Bound the weights.
- Compare arms on the same seeds in one batch: no learning; mutation only; scaling only; reward only; both. Report survival time
  and how far reserve strays from its set point, with the spread over worlds, misses included. These are established ideas: claim
  nothing new.
- Mutation today happens only at birth in a Python loop over children. Vectorize it with everything else.

## 5. In the house

- **Off the tick.** One step took 0.85 ms for 4 hens and 1.4 ms for 12 without the dt system's own cost; it is a Python row, and on
  the tick it would hold up all 1,060 tables. Give the flock's board its own clock (run mode Free, linked to a clock) and measure
  with `tools/busy.py` before and after.
- **Poses.** Four hens send 40 pose edits a second. Send one only when it changed. Then check what each edit sets off: the
  lamps' shadow pictures now follow what really moved (`9aa4544`), and the house works out its path map again when the world changes.
  A hen must do neither more than the avatars do. At 10 steps a second the birds will also jerk: ease between steps.
- **Power and time.** Chips run only on powered, timed boards. Check that the coop's rack hangs on a real circuit with a timing card,
  and that switching its rocker off stops the flock and switching it on resumes it from its saved state.
- **Show it.** The state has the numbers (mucked %, wellness, hopper, stock of each kind): put them on the rack's panel. Plants,
  insects and droppings have no meshes yet, so a visitor sees only hens; small instanced ones by cell are enough.
- **Do not lay by yourself while Claude's sessions are closing.** After the changeover you are the coordinator and the lay is yours:
  `--chicken-coop` needs a new export, so `tools/next-lay.sh <label> export`. The coop is off by default (`chicken_coop=False`),
  so remember to add the flag there, and ask the owner whether it stays on.

## 6. Git

You are working in the shared main folders, on `claude/next-lay-together` (workspace, nodus) and `main` (turing). That is where the
coordinator works, so it is allowed. While you worked I merged and pushed finished branches there. I committed only my own files by
name; yours are untouched and still uncommitted. Two things follow:

- Commit yours by path, never with `git add -A`: the folder holds other untracked files.
- `tools/house_build/build_compute.cpp` in nodus: the merge `adc3f3a` changed one comment there while you had the file open. I left
  your file alone, so your diff now shows that comment going back. Write `phong_level_steps` in it, not `phong_level_drops`.
