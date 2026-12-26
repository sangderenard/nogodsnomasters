# GNN and network timing: crossover document

Lane: a tuner that makes a Nodus graph cheaper to run by trying settings on a copy first; the timing it reads; and, later, a
network that learns the whole graph. Written 2026-12-25, 20:50 local, final. Last commit `d85566d`, last result: the three
unseen networks, 9 of 9 runs right, and the stacked demixer tuned (section 5). Checked today unless it says "remembered".

Words used here:
- **Canvas, table, row, cable**: a canvas holds tables, a table holds rows, cables are queues of packets between tables.
- **Clone / petri dish**: a copy of a running graph's state, run in short bursts to try settings on. **Patient**: the live graph.
- **Tick**: one turn of a canvas. **Free**: a table that runs by its own clock and not with the tick. **Pooled**: every table
  once a tick, in order of its cables, shared among worker threads.
- **Fresh**: how late a graph's results come, against when they are due. 1 is in time.
- **Mock network**: a small made-up graph that keeps its own true counts and is made to mislead the tuner.
- **Demixer**: the sound graph: three voices in open space, three microphones, separated again by tensor rows.

**The job is vacant and is yours whole.** The Claude session that did it has given it up, keeps nothing and will not come back to it; its
branch and folders are to be deleted, and nothing below needs them. The code is one file beside this one:
`saved-scratch/gnn-timing/code/graph-tuner.bundle`. Section 3 says how to open it.

**Correction by the coordinator, 2026-12-25, 22:40: the quarantine is lifted and the code is on nodus's default branch** (`3f56e00`, `f259f52`).
The owner: "I do want the tuner material folded in now it's doing very well". So: no bundle to open and nothing to merge first; where this page
still says "quarantined", "not merged" or "open the bundle", this paragraph is the newer word. In `tensor_math.cpp` both sides were kept:
Eigen for F32 and F64, the branch's vector loops for the other types. On the merged core these passed: tensor engine compare (80, 0 failures),
library stress, row process, power latch, hotbar, rear rockers, graph solver, edge meter, canvas row, both page tests. One tuner run ("late join")
was cut off by my time limit at 25 tries, all sound. The 16 mock networks and the demixer have **not** been run again on it: that is step 1 of section 6.
**Still true: nothing of it runs on the live house until the owner has seen results on a copy and said yes.**

## 1. The task

### The brief, from the main session, 2026-12-25 12:29

The owner, word for word: "let's start a sub conversation where we can drill into gnn and network timing from first best
principles", and before that: "would we make the weights impacted by the delay observed and then the graph learns extra delay
factors to solve the graph for most efficient coordination in my mind".

Its rules: "read `F:\nogodsnomasters\AGENTS.md` first. Never step the graph from content. Do not restart, reconfigure or run
trials on the live house or the tuner ... Do not edit files in the shared checkout ... take a checkout through the SpeakToMe
checkout system, never a hand-made worktree, and keep scratch files under `F:\scratch\gnn-timing`, never on C:. No Turing
compiles, pushes or deletions without the owner's OK. Plain words, short messages, a rundown of decisions with your own pick for
each." Also: "Make no novelty claims."

It began as talk only ("Do not start building ... until they agree on a design"). **Replaced** by messages 6 to 9 below.

### The owner's messages, 2026-12-25, word for word, in order

Times are local. Messages without one came while work was running.

1. (relayed) "the tune can work on a clone or entirely different thing i asked for a specific conversation about it because it's
   all noise until we properly make the gnn intelligence ourselves"
2. 13:18 "i think we need a row that holds a gnn made from the system, first off, a nodus row that introspects the network and
   assembles parameters according to our computational metrics" (**set aside** by 4)
3. 13:30 "i want you to read best industry practices for working with industrial supply chain and manufacturing logistics focused
   in both cases on graph analysis"
4. 13:41 "we should test the industry wisdom in nodus first, gnn we'll find its place eventually, we could try to growa total
   network anticipator that attempts to fill gaps? we'll find a place and it will be powerful but let's figure out the machine and
   it's vital rows for one of those people that goes into a business for efficiency analysis i forget the occupation"
5. 13:42 "check out meta edges and the timing system that draws the network both might be relevant"
6. 13:54 "we do not want our timing system to be mandatory all the time or introduce changes to timing. if there is a real error in
   present accounting now we should fix it, we souls also consider making the timing system able to fully withdraw itself spacing
   out observations and removing any delays. the system we want to make now puts that on a new level and should work on a test clone"
7. 15:54 "yes both together, follow our research and then the tuner will work full time on state copied observation on a clone and
   then will off it has an attractive solution try it out and test the difference"
8. 16:07 "you should work continuously until you can prove out system in many intentionally tricky mock networks and then show it
   tuning a clone and using the results to tune a live version, running its own ticks on the clone only to do work from a network
   state to measure then stopping, the idea being we don't use the full force of the computer or but in we just do careful analysis"
9. "don't worry about the machine being free just do your work"
10. "can you give me a status link so I can watch the timing trials"; "you're writing a nodus program so there's a status page give
    it to me"; "a graph status page, not stats you make from your trials"; "the nodus timing page"; "no. stop finding excuses and
    ways to weasel out of what I'm saying or I'm going to become furious"; "I asked for _THE_ nodus timing page not _A_ timing
    page"; "ALL WORK YOU DO WILL HAVE ONE OF THOSE PAGES BECAUSE IT'S ON NODUS AND THAT'S WHAT YOU'RE TOLD TO DO"
11. "why is the timing data in squares"
12. "just throwing this out there, let's make a couple of mics and sources and have the nodus instance solve for the original
    sources, maybe? this example looks a little simple. you should be working on more and more complex material, or you shoulr just
    run the trial again cause I missed it?"; "I don't think we have one I was thinking you'd make one using matrix source demixing
    and open space"; "hey if you do it in abstract tensor itool rows even better"; "uh, pretty sure no, there's compile itools for
    nodus abstract tensor are there not?"
13. "while you work, pitch 5 big ideas to fold in and 5 mistakes we made trying to follow our industrial guidance"
    The answer the owner read (17:51), which 14 and 15 reply to number by number:
    - **Ideas.** (1) *Quality gate*: score the product as well as the speed, so a setting that runs faster but separates the voices
      worse is rejected. (2) *Due dates*: give each output a deadline, and let the tuner spend only the slack before it. (3) *Pull
      instead of push*: a station runs when the next one needs something, with a cap on packets in progress. (4) *Slow-down test*: on
      the clone, slow one station at a time; the one that hurts the output most is the real bottleneck. (5) *The anticipator*: train
      the GNN on every clone trial so it suggests what to try next.
    - **Mistakes.** (1) *Late charges added up*: lateness was charged on every cable instead of once along the longest route, which
      punished crowd's side-by-side lines. (2) *Searching before looking*: mostly random moves when the stopwatch already pointed at
      the heaviest station. (3) *Trusting the gauge too early*: the old meter counted 545 packets taken where the truth was 182. (4)
      *Assuming the copy matched the line*: a saved copy loses the packets on its cables, so a loop can stand still in it and look
      cheap. (5) *Chasing tick time alone*: ticks got shorter but packets came up to 39 ms later, and no one had agreed how late is
      acceptable.
14. On the ideas: "1. okay but won't come up unless we really give this optimizer some topological teeth, or maybe this means we
    start using NN predictors if they can run faster than the operator? 2. yes, due dates are a good idea, especially with the way
    we're able to track flow transcending ordinary provinance, I think we're well suited to use freshness metrics 3. that's trying
    to invert a kpn and say viola but it's not different, I don't think, than a kpn 4. yes 5. what do you mean what to try? we
    can't make networks because neural is cool we need real methods with real results"
15. On the mistakes: "1. shouldn't be making that up, we need to switch to freshness scores, could help everything, help identify
    what doesn't matter. we might end up noticing we need deployable junction discriminators... that might be key to giving the
    industrial engineer teeth 2. yeah lets have some temperature but not waste our time 3. again, keep some temperature, keep some
    flexibility, some decay where apropriate to stay nimble 4. yeah the clone is not the real thing we're just using it to try
    things based on snapshots or examples before doing spaced out trials in real space, starting possibly by just forking the roots
    5. yeah let's have intelligent industrially informed metrics"
16. "you aren't interpreting the anticipator correctly it has nothing to do with the timing"; "yeah as of now you have not
    presented a real model for how a gnn helps us in any way, so I shifted that focus to trying to learn the entire network"; "and
    that kind of thing is ideal for fused pieces, especially large ones, because they can learn the correlations across many axes"
17. "do your trials on nodus-trials where I can see them please"
18. "what is the bin press etc thing here this is an interesting looking network"; "this is the god damn future of careful
    analytical direct-to-efficient programming and it is so fucking aesthetically beautiful"
19. "so I wanted to ask what pooled mode is, and I wanted to because I was wondering if it was related to an idea I had, anything
    that is non causal can be broadcast across instances of the rows, so like fortran does where if a loop is not needing to be a
    loop you can broadcast it, we'd broadcast the rows as a tuneable parameter that can be responsive to load conditions"; "I think
    we have a parallel table deployer somewhere that does this essentially"
20. "lets not lose focus I keep moving the goal you keep doing good work but, fuck man, this is biology, what we're seeing is how
    math and biology intersect"; "nono, the way we just have the plain facts of algorithms. that's it. we put them on a geometry, we
    ask they be efficient and smooth in appearance and show what's happening, it is UNMISTAKEABLY biological"
21. "what do you mean walks the whole graph to set a display value"; "well are you doing scalar math with your vector operators";
    "we might not have nodus blass yet"; "what are you fixing, like, was the fix not compiling the turing blass into native?"
22. "look at eigan edges, maybe, or like, eigan backend for nodus abstract tensor. it's not complete it hasn't been kept up, but it
    shows the ground work for us to swap everything, all our base math, for eigan"; "or onnx"; "it's in the backends, there's
    translator work in nodus, very old, it relates to the very first movement of turing backend independence into nodus"
23. "what would happen if we ran this network on the assumption that we could pick from metrics imaginary signals that deconstruct
    the consequent behaviors inside another different network"
24. "well let me ask you this, you may be doing the work vectorized, but are you doing the work greedily, from ample fifo length, to
    amoritize deeper batching"
25. 18:27 "okay, carry on, it sounds like you have a good handle, triage the things I've stacked up and you have some real avenues,
    then when you're done give me a report on the tuner, not just what we tuned or learned about tuning, but the tuner, a thing we
    will deploy as an instance to do in a petri dish and then on a patient, automated optimizing"
26. "ticks are ticks and time are time and they can both have freshness contracts"
27. "as you keep working, can you give us a ~ (Byte*Packet / Second*RootTicks) pressure gradient, where all the dots and edges are a
    rainbow showing the work gradient from inputs to outputs, does that make sense can you massage that into what would be of peak
    scientific worth"; "maybe I just want to see the graph lagrangian of work?"; **replaced by** "oh, I meant laplacian"

28. 21:03, after this lane had called itself closed: "if you did not give codex all the material and all the instructions to finish
    your work, you aren't finished, just pointing that out there"
29. About 21:15, asked "Should the tensor store lock fix be added to Nodus?": "Add it". (Done, section 3.)
30. 21:20: "you don't have a branch anymore, nobody has a branch, and you can tell the coordinator to tell everyone this. YOU ARE
    RELINQUISHING ALL YOUR WORK. YOUR BRANCH NO LONGER EXISTS IT WILL BE DELETED. YOUR WORK AND ALL YOUR DOCUMENTATION IS TO BE
    PRESENTED TO THE COORDINATING CONVERSATION TO PRESENT WITH PROMPT TO CODEX. YOU WILL NOT CONTINUE ANYTHING LATER, YOU WILL NOT HAVE A
    COPY SO "ITS SAFE" YOUR TIME ON THIS PROJECT IS DONE AND YOU ARE TO LEAVE A JOB THAT IS READY TO OCCUPY"

What became of 14 and 15:

| Owner's answer | Now |
|---|---|
| Ideas 1, quality gate: only matters once the tuner can change the graph's shape | built for the demixer only (its listening check); section 6, steps 2 and 4 |
| Ideas 2, due dates by freshness: yes | built, two contracts; no end of the house has a due date yet |
| Ideas 3, pull: the same as a KPN | dropped; do not bring it again |
| Ideas 4, slow-down test: yes | built (`pulls`); unsure on large graphs, and not used by the search yet |
| Ideas 5, a network needs real methods and results | dropped as I had put it. The anticipator is something else (16) and has nothing to do with timing |
| Mistakes 1, freshness scores for the made-up charge | done |
| Mistakes 1, junction discriminators | not started; step 6 |
| Mistakes 2 and 3, some temperature, flexibility, decay | done |
| Mistakes 4, the clone is for trying; forking only the roots | the clone is built; forking only the roots is not started, step 7 |
| Mistakes 5, industrially informed metrics | in part: freshness, slow-down. Not done: per run first and last input, start, finish; why a table is idle |

Relayed by the main session, and still binding: "graph timing is a mess i want it quarantined until it proves something".

### What the owner was answered on the open ideas

- **Imaginary signals (23).** It should work in part; not tested. Each metric of the other network (waits, queue fill, work) is a
  microphone, and the demixer looks for a few hidden signals that, mixed and delayed, explain them all. It finds at most as many
  signals as there are metrics, without names; they have to vary independently; full queues break the mixing it assumes. A signal
  is a suspect until the same thing is caused on a clone and the same behaviour seen. Fair test: hide three known disturbances in
  a mock network and score the recovery; it has to beat picking the best single metric. **Offered, and the owner has not answered.**
- **Broadcasting rows (19).** Pooled runs each table once a tick, several tables side by side; it makes no copies of one table.
  Broadcasting is the copies. Nodus has half: action `GP_CANVAS_ACTION_MODULE_CLONE` (2073) copies a table with its rows' settings
  and state. Missing: cabling the copies, dealing packets out among them, putting results back in order, and a way for a row to
  declare that it keeps nothing from one packet to the next. Then the number of copies is one more thing the tuner turns.
- **Greedy batching (24).** As answered at 18:26 (what was then done is in section 5, "Stacked"): work is vector work inside one packet, but each table takes one packet a tick. The rule
  proposed: take everything that waits and never wait for more, so there is no batch while the graph keeps up and a deep one when
  it falls behind or works from a recording. While the demixer keeps up live it gains little by it. The learning loop cannot be
  batched without changing the method, because each frame uses the matrix the last one left.
- **The tuner as an instance (25).** Answered with a report; `docs/GRAPH_TUNER.md` in the code is the long form. The parts exist,
  but the petri dish is in test programs, not in the instance.
- **The anticipator (16).** Not a tuner's helper and nothing to do with timing. It learns the whole network, best on large fused
  rows. Nothing is built, and nothing should be until a concrete model has been brought to the owner.

**Done** means: (a) mock networks proven, (b) the tuner tunes a clone and then a live graph, (c) a report on the tuner: these three
are done. (d) the tuner is one deployable instance that does this by itself; (e) a clone of the house; (f) the house, on the
owner's word: these three are not.

## 2. State

The code is nodus code, last commit `d85566d`, all of it in `graph-tuner.bundle` (section 3). Not merged, never near the house. The commits
named below are inside that file.

| Part | State | How far | Commit |
|---|---|---|---|
| Industry practice read and tried | done | note in `saved-scratch/gnn-timing` | - |
| Cable counts corrected | done | tests pass | `34db5ca`, `1e6d79e` |
| Timing withdraws when nobody looks | done | tests pass; `docs/TIMING_ON_LOAN.md` | `34db5ca` |
| 13 mock networks with true counts | done | 13 of 13 right on the final code; one run each, crowd three | `1e6d79e` to `e219420` |
| 3 networks the tuner had not met | done | 9 of 9 runs right | `8d9f269` |
| Clone, bursts, refusal, self-undoing live turns | done, in test programs only | `tests/clone_tuner.h` | `b53e5e2` |
| Two freshness contracts, temperature, decay | done | tests pass | `04171a6`, `b53e5e2` |
| Threads to a canvas's tick as a setting | done | tests pass; saved with the canvas | `b53e5e2` |
| Demixer of tensor rows | done | runs live, voices separated | `a9d30a2` |
| Demixer tuned on its clone, then live | done | once; section 5 | `b53e5e2` |
| Slowing tables down to find the bottleneck | half | right on the line and the late join; cannot tell on the demixer | `e219420` |
| Rainbow by the graph Laplacian | done | seen on the trials page | `b53e5e2` |
| Report on the tuner | done, given to the owner 20:26 | short form below, long form `docs/GRAPH_TUNER.md` | `d85566d` |
| Tensor calls side by side, vector loops | done | the Eigen lane replaces the loops, wants the store part | `e2b307c`, `b53e5e2` |
| Deep calls in the demixer | done | stacked over outputs and microphones, not over time; section 5 | `94d0f47` |
| Stacking as something the tuner does by itself | not started | the demixer was stacked by hand | - |
| The clone inside the deployable tuner (`tools/graph_solve`) | not started | message 25 asks for it; section 6, step 2 | - |
| Copies of rows; junction discriminators; forking only the roots | not started | later moves | - |
| Hidden signals from metrics | not started | waits for the owner's yes | - |
| Anticipator; the row that holds a GNN | not started | no concrete model yet | - |
| A clone of the house; the live house | not started | needs the steps in section 3 | - |

### What is not proved

- Anything on the house, or on a copy of it. Nothing of this has been near it.
- That the tuner works as an instance by itself: the copy, the bursts and the live turns are run by test programs.
- That it works on a graph somebody else made. All networks here are mine: 16 of mock stations, one of sound in two layouts.
- That a found setting lasts when the load changes. Each was held for four live turns of seconds, not for hours.
- That a graph's answers stay good, except for the demixer, which has a listening check. Of the others only number and lateness.
- Anything about a GNN or the anticipator: neither has been shown to help, and none is built here.

### The report on the tuner, as a thing to deploy (the owner's message 25)

**In the dish.** It saves the running graph's state to a file between two ticks and wakes it as a copy. If the untouched copy does not
carry the packets the graph does, it stops there. Else it tries one setting at a time, each a short run in a process of its own at
the lowest priority: 8 ticks to settle, 36 measured, then nothing for twice as long as that took. Each try stands between two
readings of the best so far. At the end it takes back what does not help, and measures the rest 8 to 16 times against the graph as it
was. Under 5 %, or under three times its own doubt, it leaves the graph alone.

**On the patient.** Four turns off and on, on the running graph. A trial undoes itself after so many ticks even if the tuner is gone.
It has to be better in all four, with results as good and as fresh.

**What it goes by.** (ms a tick + a tenth of the ms of table work) / freshness. Freshness has a contract in ticks and one in time; the
worse counts. A setting that loses packets is out.

**What it can turn.** A table's run mode, its clock, skipped ticks, packets in one run, threads to a canvas's tick. Not yet: copies of
rows, stacking alike tables, the way at a junction, fusing.

**What is missing before it can be deployed.** The dish has to move from the test programs into the standing instance
(`tools/graph_solve`), and that instance's saved states have to name batch and threads. Then a graph somebody else made, then a copy
of the house, then the owner's word, then the house.

## 3. Where things are

- **The code**: `saved-scratch/gnn-timing/code/graph-tuner.bundle`, 105 KB, a Git file with two states in it:
  - `refs/graph-tuner/joined` (`93bfec7`): **take this one.** Joined to the shared nodus code as it was at 21:20 (`2ae06be`, with Eigen and
    the lock fix). The one conflict is solved. Not built or run in this form.
  - `refs/graph-tuner/as-tested` (`d85566d`): what every number here was measured with, on `0bcee92`.
- **Your folder**: `checkout_open`, repository nodus, branch `codex/gnn-timing`. Then, in the folder it gives you:
  ```
  B=F:/nogodsnomasters/engine_toy/bulletin/crossover-to-codex-2026-12-25/saved-scratch/gnn-timing/code/graph-tuner.bundle
  git -c safe.directory='*' fetch $B refs/graph-tuner/joined
  git -c safe.directory='*' merge FETCH_HEAD
  ```
  Fetching was tried in a repository that had only the shared line: it goes straight on top of it. The same inside a checkout of the
  system was not tried; if the merge is not allowed there, ask the coordinator to take it in for you.
- Your scratch: a folder of your own under `F:\scratch`. The build, the logs and the pictures are made again by section 4.
- Beside this file: `saved-scratch/gnn-timing/`: the build script, `trials.sh`, small speed probes, the notes, and `proof-logs`.
- The trials page: https://stichka.duckdns.org:8766/nodus-trials/ is one file,
  `F:\nogodsnomasters\turing\build\meowdoku\web\nodus-trials\index.html`. Nodus's own report writer writes it from inside the test
  program, to the path in the variable `MOCK_PAGE`. Meowdoku's web folder is served by Apache on port 8766; no server of its own
  runs. Every program adds its entries to the same page. Reload it by hand.

### What may be merged, and what has to be shown first

**None of it until the owner says so.** The order set by the main session: (1) mock networks: done. (2) A clone of the
house: "Tell me first, because it needs memory beside the house". (3) The live house: bring the owner the clone's results, get
their yes at that point, then the coordinator and you apply it together, so that it can be taken back.

**Nothing of this runs on the live house until the owner has seen results and said yes.** Not the tuner, not the clone tool, and
not the new settings by hand.

When a merge is allowed: `include/graph_policy.h` becomes version 6, 44 bytes a table. The house core and its gateway
(`tools/house_graph.py`) must go up together, or edits from the page are refused.

Three fixes in it are not tuning and may be worth having earlier. That is the coordinator's and the owner's choice:
- `src/common/tensors/abstraction/in_memory_backend.cpp`: that tensor lookups no longer wait for each other (`e2b307c`) **is merged**, on the
  owner's "Add it" (21:15, `bdb02dd` in `2ae06be`). Only in this code still: a free no longer wakes the cleaner (`b53e5e2`).
- A cable call no longer goes through every cable of the graph (`a9d30a2`, `ensure_edge_fifos`).
- The corrected counts of overwritten and unread packets (`34db5ca`, with fixes in `1e6d79e`).
The house was not measured with any of them.

### How it was joined to the merged line

The shared line has the Eigen work (`5321a62`) since the code here was tested. Joining the two gave one conflict,
`src/common/tensors/abstraction/tensor_math.cpp`; the shared line's file was taken whole. The code here had only turned the old built-in loops
there into vector loops (`e2b307c`), and Eigen replaces those. **The joined form has never been built or run**: step 1 of section 6. If the
shared line has moved on by then, merge it as usual.

The old branch `claude/eigen-base-math` holds a part of this quarantined code: it must not be merged. The Eigen work itself is finished.

**The tensor store lock fix is in the merged line and on GitHub** (`2ae06be`, seen 21:20). The Eigen lane measured one small add with 12
threads calling at once: 66 us before, 12 with it, answers the same to the bit; its 14 tensor tests pass. It has not run in the house or
on ARM. The code here has the same file with one more change (`b53e5e2`: a free no longer wakes the cleaner), which merges by itself. That
change has not been tried with Eigen: step 1 of section 6 is where it first is.

## 4. How to work here

Git Bash. The scripts lie in `saved-scratch/gnn-timing/` beside this file and take your folders as arguments (both tried again at 21:10, the
trials script with a stand-in program). At most 4 parallel compiles; stop under 8 GB of free memory. Do not build or browse while
trials measure: a stall that spoiled one of mine came just as I did.

```
SRC=F:/nogodsnomasters/srv/state/content/checkouts/<your checkout>      # the folder checkout_open gives you
OUT=F:/scratch/codex-gnn-timing/build ; WORK=F:/scratch/codex-gnn-timing/work
powershell -NoProfile -File build.ps1 -src $SRC -out $OUT               # everything below; 10 to 20 min from nothing (remembered)
export TMP='F:\scratch\tmp' TEMP='F:\scratch\tmp'                       # never on C:
cmake --build $OUT --config Release --target mock_network_test -- -m:4 -p:CL_MPCount=1 -v:m      # one thing again
```
The script also builds what the tests below need, except `hook_settings_test`, `graph_run_report_test` and `test_vocab_tool_dll`: name
those as targets. The rows (`*.cpp` in `module_library/source/tools`) are compiled by the test programs themselves at their first run.

**Tests** (in `build\Release`): `graph_solver_test` (20 s, "0 failures"); `canvas_row_test <work folder>`; `graph_run_report_test
<file.html>`; the others with a work folder or nothing; `python -I tests/test_house_graph.py` ("OK"). Exit code 0 is good.

**The mock networks**: `bash trials.sh $OUT/Release $WORK` (the 13; about 14 min: twelve side by side for 8, then crowd alone), or with
`UNSEEN=1` before it for the three later ones too (about 7 min more). One line per network at the end:
`proof | line | ok | clone 76.0 % ... | live 89.6 % ..., better in 4 of 4`. `MISS` is a miss. One by hand, in `$WORK`:
```
export MOCK_PAGE='F:/nogodsnomasters/turing/build/meowdoku/web/nodus-trials/index.html'
$OUT/Release/mock_network_test.exe new tune:40 "late join"     # tune:0 only slows its tables down; counts, hurry: timing checks
```
**The demixer**: `mkdir -p $WORK/snd; $OUT/Release/sound_network_test.exe $WORK/snd tune 60` (about 9 min; a number of seconds instead of
`tune 60` just runs it live; `tune 0` slows tables down; `SOUND_WORKERS=4` sets the threads by hand; `SOUND_STACKED=1` lays it stacked). It writes what it separated as `.wav` files into `snd/sound`.

### Starting a clone while the house is off

**Test graphs need nothing of the house.** Each program above lays its own live graph, saves its state and wakes its own copies. That is
the way to go on with steps 1 to 7 of section 6. Only the page needs Apache on 8766, which stays up.

**A clone of the house** (step 8) was never made by this lane. Nodus has a call for it, and that is where to begin:
`nodus_headless_copy_instance` (`src/headless/nodus_headless_copy.inl`; hook request `CopyInstance`, 23; `tools/house_kits.py` can send
it; `tests/instance_copy_test.cpp` tests it, not run by me). As its code says: the copy is a process of its own, built from the rows'
recorded source, with this instance's links, hub offers and contract ports left out and its fixed listening ports moved. It warns of
one thing: a row that keeps an absolute path in its own state takes that path along, so look for rows that write files.
1. Tell the coordinator and ask the owner: the house is off by the owner's order, and a copy needs memory beside it.
2. The house has to run for it. It is started as section 5 of `00-coordinator.md` says.
3. Make the copy into a folder of your own under `F:\scratch`. Compare the untouched copy with the house, cable by cable (`differs` in
   `tests/clone_tuner.h`), before tuning anything. Packets lying in cables are not saved, so some loops may stand still.
4. The bursts of `tests/clone_tuner.h` load a saved `.canvas` instead (`wake`), and expect the graph inside a table named "line"
   (`mock::inside`). For the house use the copy call, or change both.

**Every run has Nodus's own timing page on from its first tick, and the owner gets the link when it starts.** Never a page of your own.

## 5. What was learned

**Mock networks**, `e219420`, baseline `0bcee92` (the house ran `bb886a0`), Ryzen 9 7900X, 24 threads. Live is the tick alone; the
copy's number is the whole cost, so they are different measures. All were better in 4 of 4 live turns, 100 to 102 % delivered.

| Network | Its trap | Copy | Live | Later by |
|---|---|---|---|---|
| line | only the slowest station matters | 76.0 % | 89.6 % | 2.0 ms |
| decoy | the busiest station is on a branch nobody waits for | 79.6 | 90.2 | 8.9 |
| late join | the quick branch's full queue looks like the trouble | 81.2 | 90.1 | 1.9 |
| loop | a station that skips starves the loop | 78.2 | 81.3 | 0.3 |
| newest only | packets are overwritten on purpose | 71.5 | 78.2 | 15.4 |
| nobody reads | half of what is made goes nowhere | 64.7 | 84.2 | 7.8 |
| rare control | nearly always idle, matters when used | 61.4 | 70.1 | 3.6 |
| bursts | the queue only just holds a burst | 36.1 | 34.3 | 0.1 |
| two lines | two lines side by side, late together | 59.6 | 79.3 | 3.7 |
| long chain | lateness adds up along it | 48.0 | 82.0 | 36.1 |
| crowd, three runs | twenty equal stations share the cores | 34, 36, 30 | 63, 61, 49 | 4.9, 4.4, 8.7 |
| nothing to gain | any gain is chance | left alone | | |
| lost packets | the packets its loop lives on are not in the copy | copy refused | | |

**The demixer**, `b53e5e2`, 165 tables, 657 cables, 82 bursts in 416 s. Found: 4 threads to a tick, not all 24. Live tick 6.91 to
4.61 ms (33.2 % +- 1.2, 4 of 4), work on the copy 124 to 23 ms of thread time, voices 16 dB clean before and after, no gaps, no
later. By hand, ms a tick for 1, 2, 3, 4, 6, 8, 12 and 24 threads: 8.6, 5.3, 4.3, 4.1, 4.2, 4.8, 5.7, 6.5. The house was not measured.

**Networks the tuner had not met**, `8d9f269`: committed before any search ran on them, three runs each, tuner unchanged. 9 of 9, better
in 4 of 4 every time. Live ticks shorter by: wild 75, 91, 78 % (later by 2 to 6 ms); two speeds 81, 82, 82 % (5 to 12 ms); loop in a
loop 86, 87, 88 % (none). I made them from the same mock stations, so a graph somebody else made is still the harder test.

**The stacked demixer, tuned**: 84 bursts in 454 s, 4 threads again, live 2.01 to 1.77 ms (11.9 % +- 2.5, 4 of 4), voices as clean.

- **Mostly work moved, not saved.** The mock gains come from taking tables off the tick; total work hardly falls. The demixer's does.
- **A stall of the computer decided a search.** The time contract makes one stalled reading cost a hundredfold. Crowd was missed for
  it (23 %, 3 of 4). Fixed in `e219420`.
- **Before threads could be turned**, the demixer's search tried 34 states and rightly left the graph alone.
- **Slowing one table down** by 6 ms: right on the line (+-0.01) and the late join (+-0.06), rough on the decoy (+-0.45), useless on
  the demixer (+-0.63 with none standing out).
- **Stacked: deep calls without waiting.** Over *time* only the two transforms can be batched without changing the method, and that
  is worth some 8 us a frame. But nothing that runs over outputs or microphones waits for another within a frame, so those tables
  became rows of one tensor (`stacked` in `tests/sound_network.h`, run with `SOUND_STACKED=1`): 68 tables and 174 cables for 165 and
  657. Mean ms a tick of three runs in turns, as it was / stacked: every processor 7.16 / 2.10, 4 threads 4.91 / 1.80, 2 threads
  6.09 / 2.32, 1 thread 9.97 / 3.80. The voices are as clean: the scores differ no more than two runs of one layout do. This is the
  owner's idea of broadcasting (19) turned round: many alike tables with nothing causal between them become one deep one.
- **Deep batches over time**, outside a graph, 8 threads: a small multiply costs 26.3 us a frame alone and 2.7 us in sixteens; the transform
  38.3 and 30.2. So small calls gain and the large matrix products hardly do.
- **The copy costs the live graph** -2 to +2 % of its tick in most networks, +12 % in bursts, +6 % beside the demixer.
- The old graph network (`graph_model.py`) and the live tuner have shown no gain on the house. Do not say otherwise.

- **A saved canvas does not hold the packets lying in its cables.** A loop that lives on them can stand still in the copy. The
  tuner sees that and refuses the copy ("lost packets"); it cannot mend it. The house may well meet this first.

**Dead ends.** Pull instead of push as an idea of its own: the owner is right that a KPN (tables joined by queues) has it already. A
page of my own with trial statistics: the owner wants Nodus's page. A burst is a process of its own at the lowest priority; keep it.

**Not run**: `bench_rack_test` builds and wants a tone table as its first argument, which I did not find.
**Not fixed**: the standing tuner's saved states (`best.txt`: canvas, module, mode, skip, clock) do not name batch or threads, so
those two moves are off there (`Search(..., batches = false)`).

## 6. Next steps, in order

Steps 1 to 4 need nobody's yes: they stay on your own branch and on test graphs. Line numbers are those of `d85566d`.

1. **Build and prove the joined form** (`refs/graph-tuner/joined`). Run the tests of section 4, then the 16 mock networks and the demixer in
   both layouts. *Good:* all 16 right; the demixer 13 to 19 dB as before. Its times will be other than those here, because Eigen does the
   math now: write down the new ones as the baseline. If something fails, build `refs/graph-tuner/as-tested` too: that tells whether the
   joining broke it.
2. **Make the tuner one instance that does it all.** The owner asked for this in message 25; the parts exist.
   a. *Settings it cannot name yet.* A saved state is a line `canvas module mode skip clock name`. Add `batch` and `workers` in every place
      that reads or writes one: `module_library/source/tools/house/graph_solver.cpp` lines 136 to 143 (read), 224 to 230 and 247
      (suggestions), 479, 493 and 535 (records), and `tools/graph_solve/graph_solve.cpp` line 28 (`Start`) and lines 191 to 198 (`best.txt`). Lines without
      them must still load. Then pass `true` as the last argument of `Search` at `graph_solver.cpp:437`.
   b. *The petri dish.* Move `Graph`, `wake`, `burst`, `Clone`, `differs` and `pulls` from `tests/clone_tuner.h` to a header both the tests and
      `tools/graph_solve` include. The order of work is `tune()` in `tests/mock_network_test.cpp:145`: save, five plain bursts, compare,
      search, check, four live turns. Give `graph_solve` a way to run it (`--dish=<folder>`, say). `graph_solve` is a host, so stepping
      *its own copy* there is right; a row must never do it, nor step the live graph.
   c. *The live side* goes through the port the solver already uses (`house_build::solver_policy`), as trials that undo themselves.
   *Good:* the 16 mock networks through the instance, with no tuner in the test program, give the same verdicts; ending the tuner in the
   middle of a live turn leaves the graph with its own settings after at most 600 ticks.
3. **A graph somebody else made**, not of mock stations: a saved canvas of the owner's choosing that is not the house, on its own copy only.
   *Good:* a true gain, or left alone with the reason. Report either.
4. **A quality check each graph can bring.** The search knows only number and lateness of results. The demixer's listener is the
   example: a row with the score on a port, read before and after. Let the tuner read a port by an agreed name and refuse a state
   that lowers it by more than its own spread.
5. **Stacking found by the tuner**, its first move that changes the graph. **Show the owner the design first.** By hand it beat all
   settings together. The pattern is `stacked` in `tests/sound_network.h` beside the older layout in `lay`: alike tables (same rows, same
   shapes, same constants) with no way from one to another within a tick become one table with one more dimension; a constant matrix of
   ones and noughts picks or adds rows by `matmul`, as cables did before. Look at Nodus's fuser first
   (`src/headless/nodus_headless_fuse.inl`): it already swaps tables for one and back. Open: rows that hold state, packets in the
   cables while swapping, rows that cannot take a deeper tensor. *Good:* from the plain demixer it reaches about 68 tables, the same dB,
   and can go back.
6. **Copies of rows** (19), then **junction discriminators** (15). Copies: what is missing is listed in section 1. A discriminator is a row
   at a junction that decides, by freshness, which way a packet goes or whether it is still worth sending. That reading is mine; ask
   the owner before building. Also here: the missing measures (first and last input, start, finish; starved, blocked, waiting for its
   clock or for a core), from the note on industry practice.
7. **Forking only the roots** (15): instead of a whole copy, a second run of just the tables where data enters, beside the live graph.
   Not designed. Try it when a whole copy costs too much, which the house may show.
8. **A clone of the house**: section 4, after telling the coordinator. Report how like the house it is before tuning anything.
9. **The live house**, only on the owner's yes after seeing step 8's results.

**The anticipator is apart from all this** (4, 16): a network that learns the whole graph and fills gaps, best tried on large fused pieces.
First bring the owner a concrete model on paper: what goes in, what it predicts, and a test it must win against repeating the last value
and against a plain linear fit. The one candidate so far is the hidden signals of message 23. Build nothing before the owner has agreed.

## 7. Waiting on the owner

| Question | My pick |
|---|---|
| Try the demixer on another network's metrics? (asked 18:22, no answer) | yes, after the instance; small and has a fair test |
| Take the other fixes in section 3 before the tuner is proven on the house? | yes, on a clean branch; they are not tuning |
| What is each end of the house due by, in ticks and in ms? | the owner's to say; until then an end is due when its next packet comes |

"Build the test-copy part into the deployable tuner next?" was asked at 20:26. Do not ask it again: message 25 already says it.

**Approved by the owner for this job**: messages 7 to 9 (build and test it apart from the rest, mock networks, a clone and a live version
*of these test graphs*). **Still to be asked**: merging, pushing, deleting, a Turing compile, anything on the house.

## 8. Still running

Nothing: no process, server or remote job.

## 9. First message

```text
You take over the lane "gnn-timing" of the SpeakToMe workspace: a tuner that makes a Nodus graph cheaper to run by trying settings
on a copy of it first. Its code is on nodus's default branch since 2026-12-25; the owner lifted the quarantine. Run nothing of it on the
live house until the owner has seen results on a copy and said yes.

Read, in this order: F:\nogodsnomasters\AGENTS.md (its first section, never drive the graph as a subroutine, is absolute);
F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\00-coordinator.md; gnn-timing.md beside it, all of it; then
docs/GRAPH_TUNER.md and docs/TIMING_ON_LOAN.md, which come with the code.

Open your own checkout: checkout_open, repository nodus, branch codex/gnn-timing; it starts from the default branch and holds everything.
Scratch goes under F:\scratch, never on C:.

The scripts, small programs and measured results are in saved-scratch/gnn-timing beside that document. First build and rerun the mock
networks as section 4 says, to see that you get the tables of section 5. Then follow section 6 from step 1: it names the files, and what
good looks like for each. Steps 1 to 4 need nobody's yes. Every run has Nodus's own timing page on, at
https://stichka.duckdns.org:8766/nodus-trials/, and the owner gets that link when it starts. Ask the owner the questions of section 7.
Nobody else is working on this and nobody is coming back to it: it is yours, with its misses and its open questions.

Report in plain words, misses included, and say exactly how far each thing got.
```
