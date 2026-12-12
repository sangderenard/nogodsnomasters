# Machines run on Nodus

Everything a machine does at run time is Nodus. The mesh is the mesh; any
Python that steps a machine (`synth_bench.run`, the numpy FFT in
`fft_spectrogram`) is a prototype and a reference to check Nodus against,
never the product.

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
| FFT analyser | names the `nodus.fftfree` row and writes its config; numpy is the reference | a table stage that is a Nodus row (not a CPU law): the machine-table format has law stages only |
| Display | screen texture written by the Python reference | the analyser's spectrum column landing on the screen (as the scope's landings do) |
| Scheduling | none declared | the analyser and display low or framed; oscillators and automator realtime |
