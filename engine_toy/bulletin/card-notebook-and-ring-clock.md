# Card design notebook, and the clock on the IBM ring (owner, 2026-12-18)

## The card design notebook
- A chip design notebook page for CARDS: it offers every electrical component the house has, and bakes a card whose
  traces themselves contain components that get a solve.
- What is already here to build it on (engine_toy):
  - traces.py: real conductors; a trace's resistance, inductance and current limit derived from its copper and layout.
  - circuit_graph.py: modified nodal analysis as the weighted graph Laplacian; part circuits reduced once designed.
  - circuit_law.py: a circuit as a SymPy law (Y phi = i, solved by symbolic_linalg.linear_solve, lowered by Turing to
    AbstractTensor's LU), every conductance and source a column.
  - pcb.py: boards, chips (kinds sympy, linear, nodus, python, rest, memory), traces, connectors, ribbons.
  - electrical_hardware.py and hardware_catalogue.py: the component and connector catalogue.
- A baked card is one circuit law: its traces and components become branches; its pins are the law's columns. Because
  it is a SymPy law, the benchtop chip maker can make it (benchtop-chip-maker.md).

## The clock on the IBM ring
- The master clock (clock_law.py) joins the IBM ring network: it is a station on the ring like any machine.
- It distributes ticks on the ring to timing cards, addressed by row address (nodus 6ff9898), sent only on change.
- Tick contracts: each timing card holds the contracts it is allowed to dispense (rate, divisor, enable, resync:
  timing_card.py's inputs); the clock may only send what a card's contract allows.
- Hardware:
  - the timing card is a mezzanine over the machine's IBM ring card;
  - it has extra headers for ribbon cables to any number of other timing cards elsewhere in the machine;
  - so one ring connection reaches every timing card in a machine.
- A machine without its IBM ring card hears no ticks: its clocks are quiet and its boards give their turns back.
- The same path carries policy settings from the clock to parts deep inside machines: Nodus edge and port settings
  (port_empty: table, zero, wait, hold, skip; delta/advance-on-change) and loopback options (order, wait until empty,
  expiry by count and time), with one connection.

## Open
- Nodus has no way yet for a row to ask its own canvas to change an edge's or table's settings. That has to be a
  request the canvas applies on its own turn (a row never reaches into other rows), the same as cable contracts.
- Which tick contracts each timing card may dispense, and who writes them (the card's own design, at bake time).
