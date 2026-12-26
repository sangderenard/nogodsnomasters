*As sent to the owner on 2026-12-25 at 20:26. The branch it names is gone; the code is `code/graph-tuner.bundle`.*

# The tuner

**It works on test networks, but it isn't ready to deploy.** It practises on a copy of a running graph and changes the real one only when the copy is clearly better. The part that makes and runs the copy is still only in my test programs.

## How it works
**Petri dish**
1. It saves the running graph's state to a file. If the untouched copy doesn't carry the same packets as the original, it refuses to go on.
2. It tries each setting in a short run at idle priority: 8 ticks to settle, 36 measured, then stop. It works at most a third of the time.
3. Each try is compared with the best so far. It then drops settings that don't help and does 8 to 16 final comparisons. Unclear gains are left alone.

**Patient**

4. It switches the change off and on four times on the live graph. Each trial undoes itself, even if the tuner dies.

**Scoring:** time per tick plus a small charge for total work, divided by freshness. Ticks and time each have their own contract, and the worse one counts. Losing packets rules a setting out.

**What it can change:** how and when a table runs, how many packets it takes at once, and how many threads share a tick. It can't yet copy rows, choose routes at junctions or fuse rows.

## What it did
**Sound demixer (657 cables):** it found one setting, 4 threads per tick instead of all 24. Live ticks went from 6.9 to 4.6 ms, 33% shorter. The voices were as clean, with no gaps and no added delay.

**13 mock networks, all right on the final code:**

| Network | Live tick shorter by | Results later by |
|---|---|---|
| Line, decoy, late join | 90% | 2–9 ms |
| Long chain | 82% | 36 ms |
| Nobody reads | 84% | 8 ms |
| Loop | 81% | 0.3 ms |
| Two lines, newest only | 78–79% | 4 and 15 ms |
| Rare control | 70% | 4 ms |
| Crowd (3 runs) | 49–63% | 4–9 ms |
| Bursts | 34% | 0.1 ms |
| Nothing to gain | left alone | – |
| Lost packets | copy refused | – |

## Misses and limits
- **Crowd failed first.** A brief stall of the computer outweighed all the good readings. I fixed that using crowd itself, so the fair test is a network it hasn't seen.
- **Mock gains are mostly work moved off the tick**, not work removed. The demixer's gain did cut work, by 82% on the copy.
- **It can't judge quality.** The demixer has a listening check; every other graph needs its own.
- **Finding the bottleneck** by slowing one table at a time works on simple networks. On the demixer the readings were too noisy to tell.
- **One test hasn't run:** `bench_rack_test` needs a tone table I couldn't find. The other tests I ran pass.

## Your rainbow
The [trials page](https://stichka.duckdns.org:8766/nodus-trials/) now opens on the Laplacian work gradient. Color shows how far each table is from the inputs in waiting plus work, and cables are weighted by bytes per second × packets per root tick.

## To deploy it
1. Build the copy part into the standing tuner, and teach its saved format the batch and thread settings.
2. Try it on a network it has never seen.
3. Try it on a copy of the house, after telling the main session.
4. Bring you those results, and touch the live house only if you say so.

Everything is committed on `claude/timing-withdraws`, not pushed or merged. The full write-up is [GRAPH_TUNER.md](srv/state/content/checkouts/17/nodus/claude__timing-withdraws/docs/GRAPH_TUNER.md).

You can answer "Build it in" or "Not now":

Build the test-copy part into the deployable tuner next?
