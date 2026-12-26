#!/bin/bash
# names.sh TAG TEST_NAME... : run tests/TEST_NAME.py here; print only failures the original (618cfe89a) did not have.
N="F:/nogodsnomasters/engine_toy/bulletin/crossover-to-codex-2026-12-25/saved-scratch/compiler-row-gaps"; OUT="${OUT:-$(mktemp -d)}"; TAG=$1; shift; echo "output in $OUT"
for f in "$@"; do
  timeout 3000 python -m pytest -p no:cacheprovider -q tests/$f.py --deselect "tests/test_loop_composer.py::test_declared_tuple_parameter_resolves_isinstance_schema_guard" > "$OUT/$TAG.$f.txt" 2>&1
  echo "$f: $(tail -1 "$OUT/$TAG.$f.txt")"
  grep -E "^(FAILED|ERROR)" "$OUT/$TAG.$f.txt" | sed 's/ - .*//' | tr -d '\r' | sort > "$OUT/$TAG.$f.names"
  B="$N/baseline-618cfe89a/$f.names"; [ -f "$B" ] || B=/dev/null
  comm -23 "$OUT/$TAG.$f.names" "$B" | sed 's/^/   NEW FAILURE /'; comm -13 "$OUT/$TAG.$f.names" "$B" | sed 's/^/   now passes /'
done; echo ALLDONE
