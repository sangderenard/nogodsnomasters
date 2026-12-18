# Benchtop chip maker and the operator composer (owner, 2026-12-18)

## The line
- The benchtop chip maker is the default machine for MAKING chips, not ordering them.
- It makes two kinds only:
  - SymPy law chips (a law: its columns are its pins), through Turing native_package.
  - Compositions of Nodus's own AbstractTensor operator rows, wired in a composer.
- Refused, with its fault lamp lit, "needs the chip factory":
  - Python chips (a function and everything it reaches, Turing AST ingest);
  - custom AbstractTensor code (a new kernel, not a composition of existing operator rows).
- The chip factory is left for users to build.
- Real-world analogue: a gate array. The wafer carries a fixed cell library; the small shop only chooses the wiring.

## Stock and flow
- Wafer pieces are bought in the office store, paid from the safe. The maker scribes and dices one die per job.
- Its input is a notebook file (chip design notebooks; a text editor is to be made) on the Fabricator server's disk,
  reached from the office PC, an upload or the network.
- Its output is a chip in inventory, off Nodus, carrying its design, pins and the notebook revision it came from.
- A chip goes on Nodus only when it is plugged into a socket (bind_machine_socket).
- The chip programmer stays what burns and copies chips (row, table, canvas).

## The operator composer
- A friendlier proxy for a real Nodus canvas: the user lays operators and wires them; behind it is a real Nodus table
  of the operator rows, in the order the wiring needs.
- Tensors come from the canvas's own multisize mint (tensor_mint rows on canvas ports; nodus a9847e6, d5c267d), so the
  user never allocates.
- The composition's open inputs and outputs are the chip's pins. The chip is a table chip (chip_programmer TARGETS:
  "table: the table's external edges").
- Operators: the 71 operator rows in nodus module_library/source/tools/abstract_tensor_*.py (add, mul, matmul, sin,
  where, gather, sum, ...), each compiled to a row by Turing (tools/turing_row_tool_compiler.py) through the compiler
  machine (the chip programmer), never by hand.

## The game: learning to program by unlocking operators
- Operators are bought or unlocked; a locked operator is not in the composer's palette.
- Tiers (prices to tune):
  1. arithmetic: add sub mul truediv neg abs fill full
  2. comparison and logic: less greater equal where logical_* sign maximum minimum
  3. transcendental: exp log pow sqrt sin cos tan tanh sigmoid and the rest
  4. shape and reduction: sum mean cat stack pad gather matmul log_softmax
  5. bits and casts: bitand bitor shl shr sitofp fptosi zext sext
- Lessons are benches: a target stream the composition must match (as machine_table_test compares output to an
  expected stream). Passing a lesson unlocks or discounts the next tier.

## Open
- The composer is game GUI (never the Nodus GUI). Where it is opened: the benchtop maker's own screen.
- Which operator rows are already built on this machine: only test builds were found (module_library/test_build).
