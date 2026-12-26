# Python rows compiled ahead of the lay: hand-over, 2026-12-25

Merged by the main session as nodus `bb886a0` and turing `01fdefabd`; `1c20899` as nodus `be1845643`. `94522089b`
(bytes ports) as `abf4738f`. The newest state is in `engine_toy/bulletin/crossover-to-codex-2026-12-25/chip-rows-turing.md`. Branches:

- Nodus `claude/python-row-order` (`94f73c4`, `2ad59eb`, `1c20899`; on `claude/next-lay-together` `0bcee92`): `nodus_row_build <row>.pyabi`, and
  the lay's target "best".
- Turing `python-rows-compiled` `9b986b8bb`: call-outs take Python's lock (`19f2d2d2f`), `tools/python_rows/ROWS.md`.
- Workspace `claude/plant-engine-state` `a4e7ce7`: the dyno cell at rest.

After the merge and a build of `nodus_row_build` in the main checkout, once for each of the three rows, before the lay:

    $env:PYTHONPATH = 'C:/dev/Powershell/engine_toy'
    nodus_row_build <row>.pyabi --turing=<Turing checkout>

- `nodus/module_library/source/tools/energy_strategy.pyabi`
- `nodus/module_library/products/house/printer-wifi/module_library/chip.filament-printer.radio.pyrow/source/tools/fab_chips.pyabi`
- `nodus/module_library/products/house/printer-wifi/module_library/chip.printer-wifi.radio.pyrow/source/tools/fab_chips.pyabi`

The results are per Nodus checkout (`module_library/products/python_rows`); those made while testing are in the branch's
checkout, not in the main one. Since Nodus `1c20899` a result holds while the row's
.py, the modules it imports, and every compiler file its record names (about 356: the `src` modules the build loaded, the
contract, the driver) have the content they had. Other commits change nothing. A row that falls back says in one line which
module changed. Results made before `1c20899` do not hold: build the three once more after merging it (about 80 s). PYTHONPATH must name the folder of the modules the row
imports, or they are not admitted and the compile stops.

Not done: call-out rows on a table (the Fortran product's wrapper has no object mode; the comparison refuses them); call-outs
to our own plain modules; `python_row_workflow_test` was not finished.

## Bytes ports (nodus `94522089b`)

A row with a bytes port is compiled, compared and kept like any other. `include/row_payloads.h` has the rules both the Python
row and the compiled one follow; `include/compiled_payloads.h` is the compiled side. The driver changed, so after the merge the
three native rows are stale until they are built once more (about 90 s); here they came out native again, 0 values apart.

Built from small rows: reading bytes, `len`, bytes built in a `bytearray`, bytes given back unchanged beside a number.
Reading past the end refuses in both. Where the row takes one length only: `--bytes=<port>:<n>`.

What the compiler does not do yet (for compiler-row-gaps), each on a small row:
- a slice returned through a called function: "owned sequence has no validated public ownership escape contract"
  (the function submitted always calls the row's own, so no row can return a slice);
- a slice beside a number: a pointer is given out as complete, with no length, capacity or owner stated (the driver refuses it);
- an own `bytearray` result beside a second result: ConcordanceRefusal, heap owner;
- numpy `frombuffer` / `tobytes` on bytes: ValueError;
- a parameter annotated `int` given a uint8 port: "incompatible physical call inputs" (without the annotation it is fine).

Call-outs with bytes ports are refused at once: that try goes through Fortran, whose importer has no runtime-sized columns.

## Dyno cell, tried once (2026-12-25 19:09, the owner's word "Try it now")

It stays Python. The native try stopped after 44 s, before it reached the bytes and numpy stops above:

    ValueError: class_field_declaration disagreement for ('engine_cycle_sim', 'EngineCycleSim', '_node_conditions'):
    recorded annotation='dict', proposed annotation=''

`engine_toy/engine_cycle_sim.py` declares the field with its type at line 905 (`self._node_conditions: dict = {}`) and assigns
it without one at 1572 and 2578, which is ordinary Python. The rule that settles two views of one field is in Turing,
`src/transmogrifier/graph/graph_express2.py`, `_class_schema_from_ast` (about lines 2214-2243): a view without the type is
accepted only when its statements are a strict subset of the recorded view's. This view was refused, so it was not one.
Which statements each view held was not looked at. For compiler-row-gaps; no compiler file was changed.

Both call-out tries were refused at once (runtime-sized columns), as for every bytes row.
Log: F:/scratch/python-rows/dyno/try.log. How long a compile that gets through takes is still not known. The command:

    nodus_row_build dyno_cell_chip.pyabi --turing=<folder> --limit=1800 --bytes=engine:34040 --bytes=held:120
