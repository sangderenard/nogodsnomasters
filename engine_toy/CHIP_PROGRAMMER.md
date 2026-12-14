# Chip programmer

The chip programmer is a nodus piece. Its controller chip is nodus's Turing compile host
(`nodus/include/turing_compile_host_tool.h`), attached to the machine's `chipprog` contract pair. Its job memory
is that host's job store, and its LINK is the canvas's contract port (47711).

The board design is `chip_programmer.programmer_machine()`.

How to run it, what it produced, and the rules for this work: **`CONTINUATION_CHIP_PROGRAMMER_2026-12-13.md`**.

In short:

1. Make the canvas with `nodus/tools/add_contract_port.py --prefix chipprog --port 47711 --loan 36000`.
2. Power it on with `nodus/tools/run_canvas.py --acquire chipprog:4:36000 --compile-host chipprog:1:<jobs> --compile-adopt`.
3. Place `<jobs>/<id>.request.json`.
4. Submit contract `<id>` on LINK. The host compiles it, adopts it and loads it, and records the result in
   `<jobs>/<id>/compile-host.result.json`.

Nothing in engine_toy runs the compile. There is no Python controller row, and no hand-written descriptor or graph.
