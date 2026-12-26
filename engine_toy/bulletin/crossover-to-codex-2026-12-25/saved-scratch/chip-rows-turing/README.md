# Saved scratch of chip-rows-turing

What `../../chip-rows-turing.md` refers to. Nothing here is needed by a build of Nodus or Turing.

| File | What it is |
|---|---|
| `rb.sh` | Runs `nodus_row_build` with the paths it needs |
| `rows.sh` | The exact arguments of `row_order.py` for each row. Set `OUT` |
| `bytes/` | Small rows with bytes ports; `run.sh kept sixth` compiles and compares them |
| `control/` | The control rows for call-outs: `ctl_clock` leaves `time.perf_counter` to Python |
| `dyno/try-log.txt`, `dyno/identity-log.xz` | The dyno cell's try of 2026-12-25 and the compiler's record of it |
| `dyno/views.py` | Shows which statements each class view cites on the real engine. Run from a Turing checkout; no compile, about 30 s |
| `run1-log.txt`, `results/` | The run of the 15 rows on 2026-12-25: log, and one record for each try |
| `notes/` | The lane's notes and `instructions-received.txt`, every instruction as it came in. The notes name branches and folders that are gone |
| `tools-2026-12-24/` | Earlier versions and small probes. The current tools are in `turing/tools/python_rows` |
| `build*.ps1`, `defs*.h`, `testdefs.h` | Records only: how the tools were once built outside `build-next`. They name folders that are gone; build with CMake |
