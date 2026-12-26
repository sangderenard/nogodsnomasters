**HISTORY, written before anything was built; the branch and folder it names are gone. "Nothing below is to be started" no longer holds for steps on test graphs: those are
done. Steps on the house still wait for the owner. What holds now is `gnn-timing.md`, one folder up.**

# The tuner on a clone, then a trial: design, 2026-12-25
QUARANTINED (owner, 2026-12-25: "graph timing is a mess i want it quarantined until it proves something"). Nothing below is to be
started; only the proof on a small test graph comes first, inside the checkout, after the main session frees the machine.
Owner: "both together, follow our research and then the tuner will work full time on state copied observation on a clone and
then [if] it has an attractive solution try it out and test the difference". Nothing here has been run.

Code: Nodus checkout claude/timing-withdraws (folder srv/state/content/checkouts/17/nodus/claude__timing-withdraws), on
0bcee92, committed on its branch, not built. docs/TIMING_ON_LOAN.md there says what the timing now does.

## Parts, all already in Nodus
- The clone: CopyInstance (nodus_headless_copy.inl). Writes the canvas with its state, runs it offscreen as a process of its
  own, ports shifted by 1000 x copy number.
- The tuner: tools/graph_solve with --stand --policy-port <the clone's>. It writes best.txt.
- The trial on the house: the same tool with --from best.txt; a trial undoes itself unless confirmed.

## Order
0. Tests: edge_meter_test, graph_run_report_test, canvas_timing_snapshot_packet_test, graph_solver_test, graph_view_row_test,
   nodus_headless_runtime_test, canvas_row_test, bench_rack_test, fuse_test, kit_test, instance_copy_test.
1. The clone alone: timing off, on, off. The two off runs must agree; on less off is what watching costs.
2. How like the house the clone is: same readings of both over the same minutes, table by table. Offscreen and without a player
   it will differ; where it does, the tuner's answer there does not carry over. If it differs in what limits it, stop here.
3. What the clone costs the house: the house's frame time with the clone running and not. They share cores and one GPU. If it
   is more than the noise, the clone goes to other hours or another machine.
4. The tuner full time on the clone. The clone is made again from the house's state when the house's graph changes.
5. Attractive: better on the clone by at least 3 times its doubt AND at least 5 %, in 4 alternating pairs (present, new,
   present, new ...) all the same way, and no table starved, no cable dropping or refusing more than before.
6. The trial on the house, only on the owner's yes: the same alternating pairs, each self-undoing, the clone stopped meanwhile.
   Kept only if the gain is there too. Input to camera first, then frame time.

The numbers in 5 are proposals, not measured thresholds.
