# GNN and network timing: first findings (2026-12-25, about 12:30, read-only)

Nothing was changed, restarted or put on trial. The tuner's log ends at 12:31 with a normal shutdown; this session did not stop it.

- The brief is out of date on one point. After the 35 lost lines the network heard the 1,040-table graph and learned: last line 128 states,
  23 held-out states ordered 0.73, plain fit 0.61. That is ranking the tuner's own score, not a proven gain. No "result" or "kept" line exists.
- The standing tuner cannot hear players: `graph_solve.cpp` lays the `player_waits` port only when `--save` is absent. Its score is table
  time, CPU and added waiting, not input to camera. It also holds trials while players are on.
- 18.1 s of /api/graph, no players seen: 57.97 ticks/s; the house is started with `--rate 60`, so the pace is close to its cap.
  Own time per run: 804-table fused row 5.70 ms, clinical_lab canvas 4.82 ms (holds others), walk_board 1.42 ms.
- 32 of 1,652 paths moved a packet, 8 moved 20 or more. None of the 436 paths inside the fused row showed movement: fusing hides them.
  Of the 8, five waited about one tick and three about none (reads are taken once a tick; page rounding makes this coarse).
- `waits` and `refused` are in every window record and unused by graph_model.py.
- A cable's `delay` is a count of seed packets in a loop (thread_manager.cpp:2653), not time, and is not in graph_policy.h. Changing it changes results.
- No setting for a start offset exists. A Free period starts from when it was set and slips when late. `follow_path` can start a table on a packet, live.

## The player-scored records of 2026-12-22 (studio-game/logs/solve-felt2..5, solve-repro; 933 tables, not fused)

- solve-felt4, 635 windows: response (halfway from the median to the slowest tenth) 47.8 ms untouched, 20.5 ms the middle tried state; time between frames 17.1 and 16.7 ms.
  So most of that gain was waiting removed, not work. Old house: it says nothing yet about the present one.
- Summed `waits` over active paths ranks response the WRONG way in all five records (-0.08 to -0.47; the 8 to 10 paths on the solver's route: -0.15 to -0.47).
  Total observed delay is therefore no usable score or weight by itself. Correlation only; waits are in ticks, read once a tick.
- These records hold waits, response and settings together: an offline test of the network with and without waits needs no live house.
- Script: F:/scratch/gnn-timing/felt.py
