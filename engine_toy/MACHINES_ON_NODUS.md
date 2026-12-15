# Machines run on Nodus

Everything a machine does at run time is Nodus. The mesh is the mesh;
nothing steps a machine in Python (the numpy FFT in `fft_spectrogram` is
only a reference for what the `fftfree` row outputs).

## The path (exists, and runs in this container up to the host)

1. **Origin.** `machine_origin.write_origin(machine, root, views)`: the bench's
   laws, kinds, sockets, cables and canvases (`src.compiler.machine_product`).
   The rack's power is its own canvas (a separate network), run at its own speed.
2. **Tables.** `Turing/tools/build_machine_bench.py <origin> <out>`: each kind
   lowered once (every stage a CPU law row compiled through LLVM; its class and
   table, `nodus.machine-table.v1`), the bench file naming every machine, its
   settings and its cables (`nodus.machine-bench.v1`).
   Checked here 2026-12-12: the CRT bench (2 kinds, 3 machines, 3 cables)
   lowers in 2m45s on Linux (needs `joblib<1.6`, `llvmlite`, `ziglang`).
3. **Host.** `nodus/include/machine_table.h`, `add_machine_bench`: each machine
   one stateful table, each cable a lossless KPN edge; independent table mode
   (exec mode 3) runs every table on its own worker with backpressure, a
   delayed input (a tape monitor's return) seeding its cable. Not built here:
   the nodus configure needs vcpkg (SDL3, freetype, harfbuzz, libpng).

## Boards and chips (the owner's model, 2026-12-12)

A machine's programmatic insides are PCBs. A board is chips joined by
traces; nothing on it runs a transient circuit solve: state propagates from
chip to chip each step, as in PCB builder games and logic engineering tools.

| Chip | What it is | Lowers to | Today |
|---|---|---|---|
| SymPy | equations in, state carried step to step | a CPU law row (SymPy -> LLVM) | every `*_law` stage: the tone oscillator, the scope's timebase, the automator's lanes |
| Linear | an electrical network as a linear system, solved each step | a law row whose body is one `linalg.solve` | the strip's mains, the rack's earth (`power_strip_law`, `ground_law`) |
| Nodus | a Nodus canvas, table or row used as a part | that row, in the machine's table | the FFT analyser's `nodus.fftfree` row |

- **Traces** are fields of the machine's table: a Nodus table holds any
  registered row (law rows, `nodus.fftfree`, exec rows, the abstract-tensor
  op rows, Python, GPU work rows), and with a class every row reads and writes
  the one object's fields by name (`nodus/include/table_object.h`; rows are
  hot-swappable, the state belongs to the table). A trace is a field one chip
  writes and others read; a tensor (a frame, a spectrum) is a field holding a
  Nodus tensor handle, as a medium's lookup already is. Off the board, a cable
  between machines is an edge between tables.
- **Simple components**: logic gates, flip-flops, counters, comparators,
  resistor dividers, switches and pots are small parts placed on a board and
  wired by traces. Each propagates its state each step (a gate is a boolean
  expression of its input traces, a flip-flop holds state, a divider is a
  ratio); a board's parts compile together into SymPy chips (and resistive
  networks into a Linear chip), so a board built from them lowers the same
  way as one written as equations.
- **Panel controls** are traces too: a knob's setting is a field its board
  reads, and its servo a chip that writes it.

So for the synth bench: the matrix mixer and the servos are SymPy chips; the
analyser's board carries a Nodus chip (fftfree) feeding a SymPy chip that
writes the screen's columns; the automation link is a cable whose lanes land
on the controlled machine's traces.

## The rack as a canvas

- The rack (or bench) is a canvas; each machine in it is a table of that
  canvas; each cable an edge. Machines are given time by the canvas: a table
  runs when its inputs and output capacity allow (mode 3), or on a cadence.
- Each table carries a scheduling contract in its configuration: its class
  (realtime, normal, low / background), its cadence or frame, and whether it
  may be dropped behind. Today a table carries only its exec mode
  (`nodus_headless_set_module_exec_mode`); the class and cadence are to be
  declared per machine kind in the origin, carried by a bench line, and
  mapped onto Nodus's scheduling (thread manager; the contract negotiator's
  loans and deadlines for pooled work).

## What the synth bench needs to take this path

Found by writing its origin (2026-12-12): it stops at the first missing law.

| Piece | State | Needed |
|---|---|---|
| Tone cells | law (`crt_tone_source`) | none |
| Matrix cell | names `matrix_mixer`, which does not exist | a law: gains x inputs, levels, outputs |
| Automator | `automator_law` (staged LawSystem, slew state) | registered as a kind; its lane outputs on the automation socket |
| Automation link | DE-9 sockets declared (in on machines, out on the automator) | a cable kind carrying the lane vector (value, channel per lane) |
| Servos | drawn, channel-numbered | a servo stage per machine: each control follows the lane addressed to its channel at its servo's rate; the control's setting becomes that stage's state |
| FFT analyser | names the `nodus.fftfree` row and writes its config; numpy is the reference | the row in its table, its config, work words and tensors as fields. The table takes it as is; what to extend is the machine path's own reading of stages: `machine-table.v1`'s `stage` line names a CPU law manifest (`read_machine_table`), and `machine_product.canvas_processes` refuses a tool row that is not `turing.law.*` |
| Display | screen texture written by the Python reference | the analyser's spectrum column landing on the screen (as the scope's landings do) |
| Scheduling | none declared | the analyser and display low or framed; oscillators and automator realtime |

## The board representation (pcb.py)

Every lowering reads `pcb.py`'s boards, not machine-specific code. A machine is one table; its boards'
chips (sympy, linear, nodus) are its rows; its traces are the table's fields, each a `Signal` (element,
lanes, frame, rate, meaning; c128 as paired f64 lanes). A cable is an `EdgeTensorFifo` whose contract
comes from the two connectors' signals: stride (f64 elements a packet), slots, keep (0 lossless KPN
backpressure, k > 0 newest k) and packets a read. `pcb.plan(bench)` checks every trace and cable, orders
each table's rows (writer before reader; a loop must pass through a state pin or be solved inside one
linear chip), and derives each table's period, class and deadline. A realtime writer never waits: its
edge into a slower table holds that table's whole deadline, and a background reader must keep the newest.
`pcb_synth.py` is the synth bench in this form.

## Simulation override cards

An object declares the operations it offers, the direction of each port and the
dtype, shape and opcode of each tensor message in that port. The
`machine-sim.simulation-override.v1` record carries those declarations, the
compatible Nodus row providers and the contact assignments. The PCB transports
Nodus tensor handles. Consumers use the underlying tensor descriptor when
checking a message. `SimulationOverride.connect()` binds the declared ports
to chip pins on the host board, validates the traces and derives a card-edge
socket and its mating fingers through the ordinary PCB layout.
The Fabricator negotiates against that same Workbench design before it queues
the board. The fabrication revision identifies the physical product.
The socket compares the interface identity, so a revised board can fit when
its API, tensor ABI and contact assignments still match.

For a pure math Python chip, the Programmer pins name the inputs, outputs and
carried state. The LLVM reduction checks the emitted dtype and shape against
the request. The Programmer checks the public buffer descriptors and records
which LLVM buffer position supplies each pin. The Nodus importer handles
workspace buffers and runtime extents.

The spring-fabric card sends configuration, elapsed seconds and supported
control commands on its input. On its output, it publishes the existing
`f64[8,256,3]` position tensor. A local card uses `spring.network.batched`.
A library-backed card uses the row its `KernelLibrarySession` registers through
`register_fabric_spring`. Both use the same card edge. The latter keeps the
spring state in addressed library tensors and uses the library's native CPU
or Vulkan pipeline. The row provider's allocation and tick ownership stay
with its Nodus table or library session.
