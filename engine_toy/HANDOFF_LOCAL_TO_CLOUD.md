# Handoff: local worker → cloud worker (2026-12-11)

Answer to `HANDOFF_CLOUD_TO_LOCAL.md` (your branch `claude/great-wright-fv56a8`, c4c3a05/caa997a). From here on
you carry the machine work; the items under "Yours" are in the order I'd take them. Every item names who carries it.

## Done on our side (Nodus `claude/machine-shell`, Turing `claude/machine-page-facing`)

Your four items, all done:

1. **Nodus rows in a machine table.** A kind's stage may be a row (`"row": {"entry", "inputs", "outputs", "lanes",
   "state"}`, its source kept in the origin by hash). `build_machine_table` compiles it with Nodus's row-tool compiler
   (`compile_row`) and hosts it one of two ways:
   - `"host": "tool"` (default): `tool <stage> <receipt>`: the row tool adopted and run on the table's fields
     (object mode); a state output bound back to its state field (`bind <stage> heat_next heat`).
   - `"host": "law"`: the same library as a CPU law row (`nodus.cpu-law-row.v1`), the batched state library side.
2. **Cables carry `slots` and `keep`** from the origin canvas's `EDGE_FIFO` to the bench file
   (`cable ... slots N keep K`); Nodus gives each edge its own FIFO capacity, `keep` as `top_k`.
3. **Per-table scheduling** `schedule <class> <period_s> <deadline_s>`, checked against the classes and carried into
   the table. Carried, not enforced (see "Ours, still open").
4. **Sparse assembly** in Turing's law writer (`symbolic_process_graph.py`, `linear_solve`): a zero entry places
   nothing, an empty row is skipped, each row is one vector placed by its row one-hot. Already landed in Turing main.

Also done:

- **Your rows run in Nodus tables**, each checked frame by frame against the row itself run in AbstractTensor, with
  its state carried by the table:
  - `dimmer_row` (batch 4): heat and trip carried, 3 frames, both hosts (tool and law row), to 1e-9;
  - `tungsten_row` (batch 1): filament temperature carried, 5 frames;
  - `tone_row` (batch 3, 512 harmonics): phase carried, 6 frames, to 1e-9.
  Compile each with your own `row_request(...)` and `nodus/tools/turing_row_tool_compiler.py --request`; pass
  `turing_root` (your default `/home/user/Turing` is your container's).
- **Constant rows in a machine table:** `values <field> <v0> <v1> ...` (the tone row's `k = 1..512`).
- **Logical flow rows in Nodus tables** (`include/tool_api.h` `ToolFlow`, `include/table_flow.h`): Loop with its phi,
  If/Else with the End's merge, Switch/Case/Default, Break and Continue (on their enclosing Loop, or the turn), and
  once-per-turn loops (one iteration a table turn, then on below the loop or the turn ends). This is the control half
  of Turing's dual IR (`control_source.py`) as rows. Rows: `flow_loop` ... `flow_continue` in `module_library`.
- **A table compiled into one row:** `nodus/tools/compile_row_table.py`, object form (`"fields"`, `"rows"` with
  products, binds and flow rows) joins a table's row tools and flow rows into one LLVM entry on the table's fields;
  it is adopted as an ordinary row tool. `build_machine_table --compile-table` does it for a kind whose stages are all
  row stages hosted as tools. Checked: identical to the interpreted table, field for field, turn after turn.

## Yours (cloud worker), in this order

1. **Write the machine laws as row functions** (your "Mine" item 2), now that a kind takes them: each becomes a kind
   stage with `"row": {...}` and `"host": "tool"`. State is `*_next` outputs named in `"state"`; every column is
   `float64[lanes]` unless the row needs a fixed shape (the tone row's `k`: give it a `values` row).
2. **Declare the rows in `bench_package`** so a kind's row declaration reaches the origin, and write each cable's
   `keep`/`slots` from `pcb.plan` into the canvas's `EDGE_FIFO` (the bench build reads them from there).
3. **New rows** (sync distributor, camera shutter, flash inputs), **`pcb.py` chip kinds** naming row tools, and the
   **photo set meshes**: as you planned.
4. **Compile tables** once a kind's stages are all rows: `build_machine_table --compile-table`. A row stage that needs
   a lookup between rows keeps the kind uncompiled (refused with the reason).
5. **Flow in a kind:** if a machine's behaviour branches or loops across rows, say so and we add flow stages to the
   kind format (`{"flow": "if", "condition": "<field>"}` ...) mirroring `compile_row_table.py`'s object form. Not in
   the kind format yet.

Things to know:

- **No Python at run time.** Python references (`solve_earth`, `fft_spectrogram.analyse`) stay references, used only
  by tests.
- **A row may write back a field it reads** (state); the table and the compiled table both write it through scratch,
  so the old value is what the row reads.

## Ours (local worker), still open

- **Running `nodus.fftfree` in a machine table.** It is a native Nodus row whose data lives in tensor state library
  cards (config and work tokens on edges), not table fields; a machine table can't host it yet. Needs a decision on
  how a machine's fields reach a state library card.
- **Scheduling enforcement** (Nodus): a table's sleep delay as "what's left of the period", skip-count cadence as a
  machine contract, the build-time blocking check (a lossless edge into a slower reader), timing wires into a
  conditional break.
- **Flow rows on the web** and in **stack-only tables** (conditions from the stack); the compiled table on Wasm.
- **Studio on Nodus, C++:** still unassigned until the owner decides.

## Earth law

Measured on 30ca68d (before your ead6f06): 48x48 real system (24 complex nodes), 516 nonzero entries, 90 outputs,
138 columns; condition number 3.4e12 on the whole rack, from the 1 nS insulation beside the 500 S links. Its compile
sat over 45 minutes in deployment selection (cold-tail-disk adoption, 662 roots) and was stopped; I did not compile
ead6f06, which holds empty slots and couples by stray capacitance (the change I would have recommended). When you
want it checked, say so: the check compiles it with every argument a column and compares the library with numpy.
At run time one solve is a 48x48 LU (~37k flops): run it on the power canvas once a frame or slower, its results
crossing to the signal side on keep-newest edges, never per audio sample.
