# GNN and network timing: crossover document

Lane: a tuner that makes a Nodus graph cheaper to run by trying settings on a copy first; the timing it reads; and, later, a
network that learns the whole graph. Written 2026-12-25, 20:50 local. Checked today unless it says "remembered".

Words used here:
- **Canvas, table, row, cable**: a canvas holds tables, a table holds rows, cables are queues of packets between tables.
- **Clone / petri dish**: a copy of a running graph's state, run in short bursts to try settings on. **Patient**: the live graph.
- **Tick**: one turn of a canvas. **Free**: a table that runs by its own clock and not with the tick. **Pooled**: every table
  once a tick, in order of its cables, shared among worker threads.
- **Fresh**: how late a graph's results come, against when they are due. 1 is in time.
- **Mock network**: a small made-up graph that keeps its own true counts and is made to mislead the tuner.
- **Demixer**: the sound graph: three voices in open space, three microphones, separated again by tensor rows.

**QUARANTINED. Do not merge, push or run any of this on the live house.** Section 3 says what has to be shown first.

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
- **The tuner as an instance (25).** Answered with a report; `docs/GRAPH_TUNER.md` on the branch is the long form. The parts exist,
  but the petri dish is in test programs, not in the instance.
- **The anticipator (16).** Not a tuner's helper and nothing to do with timing. It learns the whole network, best on large fused
  rows. Nothing is built, and nothing should be until a concrete model has been brought to the owner.

**Done** means: (a) mock networks proven, (b) the tuner tunes a clone and then a live graph, (c) a report on the tuner: these three
are done. (d) the tuner is one deployable instance that does this by itself; (e) a clone of the house; (f) the house, on the
owner's word: these three are not.

## 2. State

Everything is in nodus on `claude/timing-withdraws`, head `94d0f47` or later, base `0bcee92`. Not pushed, not merged, never near the house.

| Part | State | How far | Commit |
|---|---|---|---|
| Industry practice read and tried | done | note in `saved-scratch/gnn-timing` | - |
| Cable counts corrected | done | tests pass | `34db5ca`, `1e6d79e` |
| Timing withdraws when nobody looks | done | tests pass; `docs/TIMING_ON_LOAN.md` | `34db5ca` |
| 13 mock networks with true counts | done | 13 of 13 right on the final code; one run each, crowd three | `1e6d79e` to `e219420` |
| Clone, bursts, refusal, self-undoing live turns | done, in test programs only | `tests/clone_tuner.h` | `b53e5e2` |
| Two freshness contracts, temperature, decay | done | tests pass | `04171a6`, `b53e5e2` |
| Threads to a canvas's tick as a setting | done | tests pass; saved with the canvas | `b53e5e2` |
| Demixer of tensor rows | done | runs live, voices separated | `a9d30a2` |
| Demixer tuned on its clone, then live | done | once; section 5 | `b53e5e2` |
| Slowing tables down to find the bottleneck | half | right on the line and the late join; cannot tell on the demixer | `e219420` |
| Rainbow by the graph Laplacian | done | seen on the trials page | `b53e5e2` |
| Report on the tuner | done | `docs/GRAPH_TUNER.md` | `43247cd` |
| Tensor calls side by side, vector loops | done | the Eigen lane replaces the loops, wants the store part | `e2b307c`, `b53e5e2` |
| Deep calls in the demixer | done | stacked over outputs and microphones, not over time; section 5 | `94d0f47` |
| Stacking as something the tuner does by itself | not started | the demixer was stacked by hand | - |
| The clone inside the deployable tuner (`tools/graph_solve`) | not started | the owner was asked, has not answered | - |
| Copies of rows; junction discriminators; forking only the roots | not started | later moves | - |
| Hidden signals from metrics | not started | waits for the owner's yes | - |
| Anticipator; the row that holds a GNN | not started | no concrete model yet | - |
| A clone of the house; the live house | not started | needs the steps in section 3 | - |

## 3. Where things are

- Our folder: `F:\nogodsnomasters\srv\state\content\checkouts\17\nodus\claude__timing-withdraws`. Clean at 20:50. Look, do not work
  in it. **Open your own**: `checkout_open` nodus `codex/gnn-timing`, then `checkout_merge` from `claude/timing-withdraws`.
- Scratch: `F:\scratch\gnn-timing`, 979 MB (`build` about 410). Logs in `work\m` (mock networks) and `work\snd` (demixer).
- Beside this file: `saved-scratch/gnn-timing/`: the build script, `trials.sh`, small speed probes, the notes, and `proof-logs`.
- The trials page: https://stichka.duckdns.org:8766/nodus-trials/ is one file,
  `F:\nogodsnomasters\turing\build\meowdoku\web\nodus-trials\index.html`. Nodus's own report writer writes it from inside the test
  program, to the path in the variable `MOCK_PAGE`. Meowdoku's web folder is served by Apache on port 8766; no server of its own
  runs. Every program adds its entries to the same page. Reload it by hand.

### What may be merged, and what has to be shown first

**None of the branch until the owner says so.** The order set by the main session: (1) mock networks: done. (2) A clone of the
house: "Tell me first, because it needs memory beside the house". (3) The live house: bring the owner the clone's results, get
their yes at that point, then the coordinator and this lane apply it together, so that it can be taken back.

**Nothing of this runs on the live house until the owner has seen results and said yes.** Not the tuner, not the clone tool, and
not the new settings by hand.

When a merge is allowed: `include/graph_policy.h` becomes version 6, 44 bytes a table. The house core and its gateway
(`tools/house_graph.py`) must go up together, or edits from the page are refused.

Three fixes on the branch are not tuning and may be worth having earlier. That is the coordinator's and the owner's choice:
- `src/common/tensors/abstraction/in_memory_backend.cpp`: tensor lookups no longer wait for each other (`e2b307c`), and a free no
  longer wakes the cleaner (`b53e5e2`). Take the file from `b53e5e2`.
- A cable call no longer goes through every cable of the graph (`a9d30a2`, `ensure_edge_fifos`).
- The corrected counts of overwritten and unread packets (`34db5ca`, with fixes in `1e6d79e`).
The house was not measured with any of them.

### How this hangs together with the Eigen lane

I started that lane at 18:23. Its first branch, `claude/eigen-base-math`, grew out of this one: it holds this branch up to `04171a6`,
so it is under the quarantine too and must not be merged. Its clean branch is **`claude/eigen-engine`**, made on the merged line,
with nothing of this lane in it. Take that one. Two places meet:
- `tensor_math.cpp`: `e2b307c` here made the built-in loops vector loops; Eigen replaces them. In a conflict, the Eigen lane's file
  is the right one.
- `in_memory_backend.cpp`: the Eigen lane needs this lane's version for many threads making small calls. Its document names
  `e2b307c`; `b53e5e2` has one more fix. I have not tried that newer file on its branch.
A trial merge of the two old branches gave no conflicts (20:35, no files written).

## 4. How to work here

Git Bash. Change the checkout's and scratch folder's names in the scripts to your own. At most 4 parallel compiles; stop under 8 GB
of free memory. Do not build or browse while trials measure: a stall that spoiled one of mine came just as I did.

```
powershell -NoProfile -File build.ps1         # configures and builds the older tests; 10 to 20 min from nothing (remembered)
export TMP='F:\scratch\tmp' TEMP='F:\scratch\tmp'
cmake --build F:/scratch/gnn-timing/build --config Release --target mock_network_test sound_network_test graph_solver_test \
  canvas_row_test hook_settings_test nodus_headless_runtime_test edge_meter_test graph_run_report_test \
  canvas_timing_snapshot_packet_test fuse_test test_vocab_tool_dll -- -m:4 -p:CL_MPCount=1 -v:m
```

**Tests** (in `build\Release`): `graph_solver_test` (20 s, "0 failures"); `canvas_row_test <work folder>`; `graph_run_report_test
<file.html>`; the others with a work folder or nothing; `python -I tests/test_house_graph.py` ("OK"). Exit code 0 is good.

**The 13 mock networks**: `bash trials.sh` in `F:\scratch\gnn-timing\work`: twelve side by side for about 8 minutes, then crowd alone
for about 6. One line per network: `proof | line | ok | clone 76.0 % ... | live 89.6 % ..., better in 4 of 4`. `MISS` is a miss.
One by hand:
```
export MOCK_PAGE='F:/nogodsnomasters/turing/build/meowdoku/web/nodus-trials/index.html'
../build/Release/mock_network_test.exe new tune:40 "late join"     # tune:0 only slows its tables down; counts, hurry: timing checks
```
**The demixer**: `../build/Release/sound_network_test.exe F:/scratch/gnn-timing/work/snd tune 60` (about 9 min; `tune 0` slows tables
down; `SOUND_WORKERS=4` sets the threads by hand). It writes what it separated as `.wav` files into `snd/sound`.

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

- **Mostly work moved, not saved.** The mock gains come from taking tables off the tick; total work hardly falls. The demixer's does.
- **A stall of the computer decided a search.** The time contract makes one stalled reading cost a hundredfold. Crowd was missed for
  it (23 %, 3 of 4). Fixed in `e219420`, on crowd and tested on crowd: **a network neither has seen is the fair test.**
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

1. **Let the tuner find what can be stacked.** Look for tables with the same rows and shapes and no way from one to another within a
   tick; offer them as one deep table, and prove it on the clone with the graph's own quality check. By hand it was worth more than
   every other setting together. Start from the difference between the two layouts in `tests/sound_network.h`. Talk the design over
   with the owner first: it changes the graph, where all the tuner's settings so far only change how it runs.
2. **Put the petri dish into the instance** (after the owner's yes). Move `Clone`, `pulls` and the turns from `tests/clone_tuner.h` to
   `tools/graph_solve`, beside the solver row. The tuned graph gives its state through the save it already has; the burst is this
   program again. Add batch and workers to `best.txt` and the record in `graph_solver.cpp`, then turn `batches` on. Check: the mock
   networks give the same table through the instance.
3. **A network it has not seen**: write two or three new traps in `tests/mock_networks.h`, run them once, report whatever comes.
4. **A quality check each graph can bring**, as a port the tuner reads. The demixer's listening check is the example.
5. **Copies of rows** (answer 19 above), then junction discriminators.
6. **A clone of the house**, after telling the coordinator. Report whether the copy is like it before tuning anything.
7. **The live house**, only on the owner's yes.

## 7. Waiting on the owner

| Question | My pick |
|---|---|
| "Build the test-copy part into the deployable tuner next?" (asked 20:26, no answer) | yes: without it the tuner needs me to run it |
| Try the demixer on another network's metrics? (asked 18:22, no answer) | yes, after the instance; small and has a fair test |
| Take the three fixes in section 3 before the tuner is proven on the house? | yes, on a clean branch; they are not tuning |
| What is each end of the house due by, in ticks and in ms? | the owner's to say; until then an end is due when its next packet comes |

**Approved for this work**, all for the Claude session: messages 7 to 9 (build and test on this branch, mock networks, a clone and a
live version *of these test graphs*). **Still to be asked**: merging, pushing, deleting, a Turing compile, anything on the house.

## 8. Still running

Nothing of mine at 20:50: no process, server or remote job. If a trial is left over it is `mock_network_test.exe` or
`sound_network_test.exe` started from `F:\scratch\gnn-timing\build\Release`; end it by its process id.

## 9. First message

```text
You take over the lane "gnn-timing" of the SpeakToMe workspace: a tuner that makes a Nodus graph cheaper to run by trying settings
on a copy of it first. It is QUARANTINED by the owner until it proves something: do not merge or push it, and run nothing of it on
the live house.

Read, in this order: F:\nogodsnomasters\AGENTS.md (its first section, never drive the graph as a subroutine, is absolute);
F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\00-coordinator.md; gnn-timing.md beside it, all of it; then
docs/GRAPH_TUNER.md and docs/TIMING_ON_LOAN.md on the branch.

Do not work in the old checkout. Open your own: checkout_open, repository nodus, branch codex/gnn-timing; then checkout_merge from
claude/timing-withdraws. Scratch goes under F:\scratch, never on C:.

First build and rerun the 13 mock networks as section 4 says, to see that you get the table of section 5. Every run has Nodus's own
timing page on, at https://stichka.duckdns.org:8766/nodus-trials/, and the owner gets that link when it starts. Then go on with
section 6 from the first step that is not done. Ask the owner the questions of section 7 that have no answer yet. The lane
eigen-base-math is your child: its clean branch is claude/eigen-engine, not claude/eigen-base-math.

Report in plain words, misses included, and say exactly how far each thing got.
```
