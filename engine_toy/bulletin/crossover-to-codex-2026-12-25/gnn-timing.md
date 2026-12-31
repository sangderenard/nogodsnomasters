# GNN and network timing: crossover document

**DEPRECATED, 2026-12-29, on the owner's word. Do not run the tuner, and do not follow section 6 or the first message in section 9.** The owner: "the
tuner passes trivial stupid networks but has never once shown to be worth it on anything complex, it should be depreciated and not on
by default". What its trials showed holds for small mock networks only. No launcher, saved instance or recent canvas started it when this was written;
`--tune-first` and `--offer-tuning` of the native host do only when somebody gives them. The rest of this document is kept as a record.

Lane: a tuner that makes a Nodus graph cheaper to run; the timing it reads; and, later, a network that learns the whole graph.
Written 2026-12-25, last changed that night. **The work is finished and on nodus's default branch** (`110fa2d2` and what it stands on).
Nothing here needs a claude branch, a bundle or a folder of the old session.

Words used here:
- **Canvas, table, row, cable**: a canvas holds tables, a table holds rows, cables are queues of packets between tables.
- **Clone / petri dish**: a copy of a running graph's state, run in short bursts to try settings on. **Patient**: the live graph.
- **Tick**: one turn of a canvas. **Free**: a table that runs by its own clock and not with the tick. **Pooled**: every table
  once a tick, in order of its cables, shared among worker threads.
- **Fresh**: how late a graph's results come, against when they are due. 1 is in time.
- **Mock network**: a small made-up graph that keeps its own true counts and is made to mislead the tuner.
- **Demixer**: the sound graph: three voices in open space, three microphones, separated again by tensor rows.

**In one paragraph.** The tuner is a small Nodus canvas of its own. It dials the graph it is to tune, or is dialled by it. The graph lets it
in with one row on one link, and that row hands on only what tuning needs. Linked, it looks at the graph for two seconds, asks for
the full kit (the graph's state and its row libraries), lays that in a child instance of its own, and searches there, while the graph
stands still if it lets itself be held. What is clearly better is put on the running graph in four turns that undo themselves, kept
only if both sides allow it, and told to the graph in words. Then the child is shut down. How to use it: `docs/GRAPH_TUNER.md`.

**What may run against the owner's house.** It has never been tuned.
- *May, with no further yes*: the look, the kit, and all searching in the child. The owner said tuning on a copy is part of the tuner's round.
- *As part of the house's start-up*: the whole round, live turns and keeping included. The owner, passed on word for word by the main session:
  "the tuner is finishing up and i want the tuner to run automatically, being summoned and connecting and tuning, before the compile work
  happens, all part of an initialization process". The main session builds that order; how the tuner is called and how its end is known is in
  `docs/GRAPH_TUNER.md`, "Tuning as a graph starts".
- *Not yet, at any other time*: the four live turns change settings of the running house for seconds at a time, also with `report` and
  without `--keep`. Those two only decide whether a change stays. Nor holding the house still while somebody may be playing: the game
  does not say yet when it may be (section 6, step 1).
- *Not at all*: `--direct` on the house. It tries every state on the running graph.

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

31. "I told the coordinator we're not separating them, your work is all going in, and to see it on a copy is fine because you were told that
    it operates on a copy as part of it's tuning cycle and we put that in"
32. "SUDDEN PIVOT! sorry but it's worth it. the tuner is a nodus canvas instance, and it can connect or be connected to, and when it
    connects it asks for the full kit, assembles the thing in a child instance of itself, and then optimizes that, and sends findings back
    to the optimizee and shuts down the test" (**done**)
33. "the tuning should also technically ask the tunee to pause for a while, which we should allow the game to let itself hold for
    optimization" (**done** on Nodus's side; the game does not give its word yet, section 6, step 1)

34. "nobody cares about your testing things that have almost no chance of having changed", "unless there's something to add, i don't have
    time for testing just to test" (**binding**: test what a change can have touched, and no more)

What became of 14 and 15:

| Owner's answer | Now |
|---|---|
| Ideas 1, quality gate: only matters once the tuner can change the graph's shape | built for the demixer only (its listening check); section 6, step 3 |
| Ideas 2, due dates by freshness: yes | built, two contracts; no end of the house has a due date yet |
| Ideas 3, pull: the same as a KPN | dropped; do not bring it again |
| Ideas 4, slow-down test: yes | built (`pulls`); unsure on large graphs, and not used by the search yet |
| Ideas 5, a network needs real methods and results | dropped as I had put it. The anticipator is something else (16) and has nothing to do with timing |
| Mistakes 1, freshness scores for the made-up charge | done |
| Mistakes 1, junction discriminators | not started; step 5 |
| Mistakes 2 and 3, some temperature, flexibility, decay | done |
| Mistakes 4, the clone is for trying; forking only the roots | the clone is built; forking only the roots is not started, step 6 |
| Mistakes 5, industrially informed metrics | in part: freshness, slow-down. Not done: per run first and last input, start, finish; why a table is idle |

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
- **The tuner as an instance (25).** Answered with a report, and since then built as messages 32 and 33 say.
- **The anticipator (16).** Not a tuner's helper and nothing to do with timing. It learns the whole network, best on large fused
  rows. Nothing is built, and nothing should be until a concrete model has been brought to the owner.

**Done** means: (a) mock networks proven, (b) a copy and then a live graph tuned, (c) a report on the tuner, (d) the tuner is one instance
that does it all by itself: these are done. (e) the house, first in the tuner's child and then itself: not done, the house is off.

## 2. State

All of it is on nodus's default branch.

| Part | State | How far | Commit |
|---|---|---|---|
| Industry practice read and tried | done | note in `saved-scratch/gnn-timing` | - |
| Cable counts corrected | done | tests pass | `34db5ca`, `1e6d79e` |
| Timing withdraws when nobody looks | done | tests pass; `docs/TIMING_ON_LOAN.md` | `34db5ca` |
| 13 mock networks with true counts | done | 13 of 13 right on the final code; one run each, crowd three | `1e6d79e` to `e219420` |
| 3 networks the tuner had not met | done | 9 of 9 runs right | `8d9f269` |
| Child, bursts, refusal, self-undoing live turns | done | in the tuner itself | `110fa2d2` |
| Dials or is dialled; full kit; findings back; child shut down | done | tried both ways, section 5 | `110fa2d2` |
| The graph holds still while the child works, by its own word | done | tried: never, when asked, by its word; `tests/graph_tuning_test.cpp` | `110fa2d2` |
| Two freshness contracts, temperature, decay | done | tests pass | `04171a6`, `b53e5e2` |
| Threads to a canvas's tick as a setting | done | tests pass; saved with the canvas | `b53e5e2` |
| Demixer of tensor rows | done | runs live, voices separated | `a9d30a2` |
| Demixer tuned on its clone, then live | done | once; section 5 | `b53e5e2` |
| Slowing tables down to find the bottleneck | half | right on the line and the late join; cannot tell on the demixer | `e219420` |
| Rainbow by the graph Laplacian | done | seen on the trials page | `b53e5e2` |
| Report on the tuner | done, given to the owner 20:26 | `docs/GRAPH_TUNER.md` | `d85566d` |
| Tensor calls side by side, vector loops | done | the Eigen lane replaces the loops, wants the store part | `e2b307c`, `b53e5e2` |
| Deep calls in the demixer | done | stacked over outputs and microphones, not over time; section 5 | `94d0f47` |
| Stacking as something the tuner does by itself | not started | the demixer was stacked by hand | - |
| Copies of rows; junction discriminators; forking only the roots | not started | later moves | - |
| Hidden signals from metrics | not started | waits for the owner's yes | - |
| Anticipator; the row that holds a GNN | not started | no concrete model yet | - |
| The house, tuned | not started | section 6, step 1 | - |

### What is not proved

- Anything on the house, or on a copy of it. Nothing of this has been near it.
- That it works between two computers. All trials had both on one, over a link of the kind that also crosses computers (ws).
- That a graph on ARM can be tuned: the kit carries built rows, so the tuner has to run on the same kind of machine.
- That it works on a graph somebody else made. All networks here are mine: 16 of mock stations, one of sound in two layouts.
- That a found setting lasts when the load changes. Each was held for four live turns of seconds, not for hours.
- That a graph's answers stay good, except for the demixer, which has a listening check. Of the others only number and lateness.
- Anything about a GNN or the anticipator: neither has been shown to help, and none is built here.

## 3. Where things are

- **The code**: nodus's default branch. `checkout_open`, repository nodus, branch `codex/gnn-timing` gives you a folder with all of it.
- Your scratch: a folder of your own under `F:\scratch`. The build, the logs and the pictures are made again by section 4.
- Beside this file: `saved-scratch/gnn-timing/`: the build script, `trials.sh`, small speed probes, the notes, and `proof-logs`.
- The trials page: https://stichka.duckdns.org:8766/nodus-trials/ is one file,
  `F:\nogodsnomasters\turing\build\meowdoku\web\nodus-trials\index.html`. Nodus's own report writer writes it from inside the test
  program, to the path in the variable `MOCK_PAGE`. Meowdoku's web folder is served by Apache on port 8766; no server of its own
  runs. Every program adds its entries to the same page. Reload it by hand.

### When it first goes up with the house

`include/graph_policy.h` is version 6, 44 bytes a table. The house core and its gateway (`tools/house_graph.py`) must go up together, or edits
from the page are refused. The old branch `claude/eigen-base-math` holds a part of an earlier state of this: never merge it.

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

**The tuner itself on the mock networks**: `$OUT/Release/mock_network_test.exe $WORK rows` once, then
`$OUT/Release/mock_network_test.exe $WORK "solve:$OUT/Release/nodus_graph_solve.exe:5" "late join"` with `MOCK_PAGE` set as below. It starts a live
graph, starts the real tuner beside it with 5 minutes to search, and judges before and after by the graph's own counts. Names of one
or more networks at the end; none means all 16. Four at a time side by side do not disturb one another much (`crowd` alone, 8 minutes).
One line each: `proof | line | ok | ...`. `MISS` is a miss. `direct:` for `solve:` is the older way without a child.
```
export MOCK_PAGE='F:/nogodsnomasters/turing/build/meowdoku/web/nodus-trials/index.html'
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0='*'    # or rows get no version record, and instance_copy_test fails
```
`trials.sh` runs the same round inside one test program, without the tuner's own process: older, still good to compare with.

**The demixer**: `mkdir -p $WORK/snd; $OUT/Release/sound_network_test.exe $WORK/snd tune 60` (about 9 min; a number of seconds instead of
`tune 60` just runs it live; `tune 0` slows tables down; `SOUND_WORKERS=4` sets the threads by hand; `SOUND_STACKED=1` lays it stacked). It writes what it separated as `.wav` files into `snd/sound`.

### Tuning the house

The tuner does the copying itself: nothing has to be cloned by hand. Start the house with the three lines of `docs/GRAPH_TUNER.md`, "Letting a graph
be tuned", then `nodus_graph_solve` on the same computer. Begin with `report` and without `--keep`: then nothing
stays changed, but the four live turns still change it for seconds at a time (see the top of this document). The key
file is 32 random bytes both sides read; it lets its holder take the house's state, so it stays out of documents and repositories.
Packets lying in cables are not in a saved canvas, so a loop that lives on them stands still in the child; the tuner then refuses the
child and says which cable. Rows that keep an absolute path in their state take it along: look for rows that write files first.

**Every run has Nodus's own timing page on from its first tick, and the owner gets the link when it starts.** Never a page of your own.

## 5. What was learned

**The tuner as it is now**, the real program beside a live graph, 2026-12-26. All sixteen right; the longer account is in
`docs/GRAPH_TUNER.md`. "Two speeds" and crowd only wanted to be told.

| network | child | tick shorter, live | results later by | delivered | what came of it |
|---|---|---|---|---|---|
| line | 82 % | 80.2 % | 7.71 ms | 100 % | kept |
| decoy | 84 % | 87.1 % | 5.19 ms | 100 % | kept |
| late join | 38 % | 69.0 % | 31.22 ms | 100 % | kept |
| loop | 81 % | 73.5 % | -9.48 ms | 100 % | kept |
| newest only | 67 % | 60.1 % | 15.81 ms | 102 % | kept |
| nobody reads | 78 % | 73.8 % | -0.01 ms | 100 % | kept |
| rare control | 71 % | 61.1 % | 6.19 ms | 100 % | kept |
| bursts | 57 % | 70.0 % | -0.73 ms | 99 % | kept |
| two lines | 72 % | 64.7 % | 5.67 ms | 100 % | kept |
| long chain | 65 % | 75.7 % | -0.07 ms | 100 % | kept |
| loop in a loop | 80 % | 88.3 % | -10.15 ms | 100 % | kept |
| wild | 83 % | 91.8 % | 10.33 ms | 100 % | kept |
| two speeds |  |  |  |  | only told, as asked |
| crowd |  |  |  |  | only told, as asked |
| nothing to gain |  |  |  |  | left alone |
| lost packets |  |  |  |  | child refused |

- Results can come up to about 3 ticks later by luck: a table that runs once a packet never catches up with what waited as it was
  switched (long chain 0 to 50 ms over several rounds of the same code). The tuner measures it and counts it.
- "Nothing to gain" was tuned in earlier rounds, about 0.1 ms of a 16.7 ms tick; the rule that it has to save a hundredth of the
  time was made after that was seen.
- Not run with the tuner as it is now: the demixer. Its numbers below are from the round inside the test programs.
- A meter that looked only at a tick's end missed most of the waiting; one's own link counted as an end that is always on time; and
  live turns judged by the tick alone. Each of the three made it keep something much too late. They are mended.

**What follows was measured before that**, with the round inside test programs.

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
## 6. Next steps, in order

1. **The house.** a. See how its first round at start-up went (the main session builds that order): what was kept, what it was worth, and
   above all whether the child was like the house. Nobody has measured either. b. Give each end of the house what it is due by (section 7).
   c. For tuning at any other time, let the game give its word: publish U8 1 on the house canvas's port `tuner.may_hold` when nobody is
   playing and 0 when somebody comes, on a wire like any other signal, and lay the offer with `program`.
2. **A graph somebody else made**, not of mock stations: a saved canvas of the owner's choosing that is not the house, on its own copy only.
   *Good:* a true gain, or left alone with the reason. Report either.
3. **A quality check each graph can bring.** The search knows only number and lateness of results. The demixer's listener is the
   example: a row with the score on a port, read before and after. Let the tuner read a port by an agreed name and refuse a state
   that lowers it by more than its own spread.
4. **Stacking found by the tuner**, its first move that changes the graph. **Show the owner the design first.** By hand it beat all
   settings together. The pattern is `stacked` in `tests/sound_network.h` beside the older layout in `lay`: alike tables (same rows, same
   shapes, same constants) with no way from one to another within a tick become one table with one more dimension; a constant matrix of
   ones and noughts picks or adds rows by `matmul`, as cables did before. Look at Nodus's fuser first
   (`src/headless/nodus_headless_fuse.inl`): it already swaps tables for one and back. Open: rows that hold state, packets in the
   cables while swapping, rows that cannot take a deeper tensor. *Good:* from the plain demixer it reaches about 68 tables, the same dB,
   and can go back.
5. **Copies of rows** (19), then **junction discriminators** (15). Copies: what is missing is listed in section 1. A discriminator is a row
   at a junction that decides, by freshness, which way a packet goes or whether it is still worth sending. That reading is mine; ask
   the owner before building. Also here: the missing measures (first and last input, start, finish; starved, blocked, waiting for its
   clock or for a core), from the note on industry practice.
6. **Forking only the roots** (15): instead of a whole copy, a second run of just the tables where data enters, beside the live graph.
   Not designed. Try it when a whole copy costs too much, which the house may show.

**The anticipator is apart from all this** (4, 16): a network that learns the whole graph and fills gaps, best tried on large fused pieces.
First bring the owner a concrete model on paper: what goes in, what it predicts, and a test it must win against repeating the last value
and against a plain linear fit. The one candidate so far is the hidden signals of message 23. Build nothing before the owner has agreed.

## 7. Waiting on the owner

| Question | My pick |
|---|---|
| Try the demixer on another network's metrics? (asked 18:22, no answer) | yes; small and has a fair test |
| What is each end of the house due by, in ticks and in ms? | the owner's to say; until then an end is due when its next packet comes |

**Approved by the owner**: the tuner merged and working on a copy as part of its round. **Still to be asked**: keeping a setting on the house,
deleting, a Turing compile.

## 8. Still running

Nothing: no process, server or remote job.

## 9. First message

```text
You take over the lane "gnn-timing" of the SpeakToMe workspace: a tuner, itself a small Nodus canvas, that links to another Nodus
graph, takes its full kit, tunes it in a child instance of its own and tells the graph what it found. It is finished and on nodus's
default branch. It has never been used on the house.

Read, in this order: F:\nogodsnomasters\AGENTS.md (its first section, never drive the graph as a subroutine, is absolute);
F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\00-coordinator.md; gnn-timing.md beside it, all of it; then
docs/GRAPH_TUNER.md and docs/TIMING_ON_LOAN.md, which come with the code.

Open your own checkout: checkout_open, repository nodus, branch codex/gnn-timing; it starts from the default branch and holds everything.
Scratch goes under F:\scratch, never on C:.

The scripts, small programs and measured results are in saved-scratch/gnn-timing beside that document. It is tested; do not
test it again just to test. Section 4 says how to build and run it when you change something. Start with section 6, step 1.
Every run has Nodus's own timing page on, at https://stichka.duckdns.org:8766/nodus-trials/, and the owner gets that link when it starts.
Ask the owner the questions of section 7. Nobody else is working on this and nobody is coming back to it.

Report in plain words, misses included, and say exactly how far each thing got.
```
