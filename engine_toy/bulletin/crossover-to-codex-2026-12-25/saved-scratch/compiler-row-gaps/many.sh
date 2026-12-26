#!/bin/bash
# many.sh CASE... : run probe programs one after another from a Turing checkout; one line each.
# LIMIT=60 (seconds each, default 118). O1_HEAD=1 O1_REV=<commit> runs that commit's compiler instead of the files on disk.
N="F:/nogodsnomasters/engine_toy/bulletin/crossover-to-codex-2026-12-25/saved-scratch/compiler-row-gaps"; OUT="${OUT:-$(mktemp -d)}"
for c in "$@"; do timeout ${LIMIT:-118} python -u "$N/o1_probe.py" $c --build > "$OUT/last_case.txt" 2>&1; r=$?
o=$(grep -E "^$c: (STOP|BUILT)|^WATCHDOG" "$OUT/last_case.txt" | head -1 | cut -c1-330); m=$(grep MISMATCH "$OUT/last_case.txt" | head -1); echo "${o:-$c: no verdict, exit $r}"; [ -n "$m" ] && echo "   $m"; done; exit 0
