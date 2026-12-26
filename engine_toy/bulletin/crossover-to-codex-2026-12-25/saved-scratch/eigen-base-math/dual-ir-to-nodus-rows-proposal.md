# Turing's dual IR straight to a Nodus table: proposal

2026-12-25. For the owner. Nothing here is built, and no compile was run for it. Compile times come from logs of builds
already made. Turing paths are from `main`; Nodus paths from its default branch, which holds the Eigen work.

## In short

- **Most of it exists.** Since 2026-12-11 Nodus has rows for loop, if, switch, break and continue, and tables whose rows
  share named fields. `tools/compile_row_table.py` already defines the file that describes such a table. The missing piece
  is what writes that file from the dual IR.
- **The operator list** is Turing's C kernel table: 54 kernels, 97 operation names. Nodus has a row for 41 of the names,
  a limited row for 17, and none for 39. Of those 39, 18 are other names or casts, so **21 operations are missing**.
- **One gap blocks everything:** the basic operator rows only work on the stack. They must be able to name table fields.
- **It saves less compile time than hoped.** `energy_strategy` took 36 s. About 16 s was spent before SSA and would still
  be paid. About 10 s was SSA and the checks after it, and about 9 s fell outside the logged phases, the native build
  included. At most about 20 of the 36 s goes away.
- **Round is settled** (nodus `630d813`, not merged): the Nodus rows now round ties to even, as Python does.
- **First program:** `energy_strategy`. It is a real house row, uses only numbers and branches, already has its table
  class, and already has an SSA-built version to compare with bit for bit.

## 1. The operator list

`turing/src/common/tensors/accelerator_backends/c_backend_llvm_ssa.py:3878`, `TRANSLATIONS`. Every operation there has a
C kernel and its SSA, and `c_backend_repository_ssa_reference()` (line 5161) hands them to a compile. Nodus's own row
compiler uses it (`tools/turing_row_tool_compiler.py:1017`). You confirmed the list; where answers differ, Python's
AbstractTensor decides.

| In Nodus today | Operations |
|---|---|
| **Works (41)**: tensor core, built-in or Eigen | add sub mul truediv floordiv mod pow; neg abs sqrt exp log; round trunc floor ceil; isfinite isnan isinf logical_not; less less_equal greater greater_equal equal not_equal; maximum minimum; the 12 sin/cos/tan family; matmul |
| **Compiled row only (17)** | sign invert bitand bitor bitxor shl shr logical_and logical_or where full; and in one fixed form only: sum, mean (last axis), cat, stack, gather (axis 0), pad (one each side) |
| **Another name for one above, or a cast (18)** | concat concatenate; zeros zeros_like ones ones_like full_like empty; expand; transpose swapaxes; to_dtype int long long_cast float double bool |
| **Missing (21)** | slice broadcast_to permute; max min prod any all (along an axis); arange cumsum topk; scatter scatter_reduce index_set IndexedStore increment_at_indices boolean_mask_select; unfold2d fold2d; atan2 copysign |

`expand`, `transpose` and `swapaxes` come with `broadcast_to` and `permute`, so they are missing until those exist. Of
the casts, only some directions have a row.

**Same name, different answer** (rows as of nodus `630d813`)

| Operation | Turing's kernel | Nodus row |
|---|---|---|
| round | ties to even (`ctensor_ops.c:251`) | the same |
| maximum, minimum | `a > b ? a : b` (`ctensor_ops.c:148`): the second operand when either is NaN, or for +0 and -0 | AbstractTensor's answer: a NaN on either side passes on, and +0 and -0 give the second operand. Python's own `max(a, b)` on numbers gives the first operand in both cases |
| mod, floordiv | `a - floor(a / b) * b` | AbstractTensor's (NumPy's) exact answer: `1.0 % 0.1` is 0.09999999999999995 |
| comparisons | a truth value | 1 or 0 in the operand's own type |

The Eigen work helps here. `eigen_math::elementwise_run` (`tensor_math_eigen.h:16`) works on plain memory, not handles,
so a row can run it directly on a table's fields. It covers F32 and F64; integers stay with the built-in loop.

## 2. What carries each part of the dual IR

**Where to read it.** `_lower_resolved_process_graph_deployment` in `src/compiler/fortran_c_shell.py`, between "graph
planning" (line 68463) and "ssa-lowering" (line 68476). There, each planned function has its `shell_control_program` and
its carved regions, and `_structural_region_program_from_subgraph` (`glsl_deployment_strategy.py:13677`) turns a region
into ordered operator steps. An existing route already returns those steps from there without SSA (line 68457). Using the
same point keeps the rule that a process graph is lowered in one place.

**Values and operators** (`src/common/tensors/fused_ir.py`)

| Dual IR | Nodus | State |
|---|---|---|
| Value id | A field of the table's class (`include/table_object.h`) | exists |
| `Meta` dtype and shape (:29) | Field storage and count; the shape goes in the operator row's settings | exists; settings to add |
| `Meta` offset and stride (a view) | None: a field is one flat block | slice copies instead |
| `OpStep` (:66) | One operator row bound to its fields | **blocking gap** |
| Region order | Row order in the table | exists |
| Constants | `field_init`, any storage, written on the first turn | exists |
| State between ticks | Fields keep their values | exists |
| Size known only at run time | None: field counts are fixed | SSA |

**Control** (`src/compiler/control_source.py`; the rows are in `module_library/source/tools/flow_row.h`)

| Dual IR | Nodus rows | State |
|---|---|---|
| `StatementBlock` :68, `SequenceBlock` :75 | Rows in order | exists |
| `ControlExpression` :80 | Operator rows writing a condition field | exists, once operator rows take fields |
| `ConditionalBlock` :104 | If, Else, End; End copies the chosen arm's values | exists |
| `LoopBlock` :226 | Loop, compare, Break, body, add, End; the loop's header copies carried values | exists |
| `WhileBlock` :289 | Loop, condition rows, Break, body, End | exists |
| `LoopControlBlock` :321, break and continue | Break, Continue; values changed just before leaving are copied by an If and its End | exists |
| The same, return | Break at top level; from inside loops, a flag field and a Break after each | exists |
| `StateMachineTick` :370 | Switch, Case, Default, End; merges need an If and End inside each case | exists |
| `ScalarFieldWriteBlock` :651 | An operator row, or a copy, into the field | exists |
| `CallBlock` :473 | The callee's rows laid in place | exists for calls that do not recurse |
| `ParallelDeployment` :405 | One after another; separate tables and cables later | exists, serial |
| `ValidationBlock` :582, `FailureExitBlock` :596 | A row can refuse a turn, but carries no error code | gap |
| `SequenceMutationBlock` :644, `SequenceQueryBlock` :677 | None: no growing lists or keyed tables in fields | SSA |
| `NativeTryBlock` :564, `ResourceScopeBlock` :483, `DispatchBlock` :503, `ExternalReferenceCallBlock` :530, `StreamPublishBlock` :728 | None | SSA |

One trap: the flow rows copy their pairs in order, while a loop's carried values change together. `a, b = b, a` would
come out wrong, so the writer must add a temporary field when one pair reads what an earlier pair wrote.

## 3. Which programs fit

| Program | Verdict | Why |
|---|---|---|
| `energy_strategy.strategy` | **Fits once operator rows take fields** | Numbers, branches, `min`, `max`; no loops, lists or missing operations |
| `freight_lift_control.step` | Worth trying next | Numbers in and out, but it goes through objects from other modules; the SSA route stops on it today |
| `examples/nodus_laws/light_sum.py` | After `slice` and `broadcast_to` | 24 slices, and points against lamps broadcast both ways. No control flow |
| `flux_spring_step.py` | Later | Also needs indexing by a list of positions, `scatter`, and sizes known at run time |
| The other Python rows that stay Python | SSA or Python | Of the 12 in `turing/tools/python_rows/ROWS.md`, those I could place use lists, records, bytes or objects |

As a wider measure, I sorted Turing's 684 small test programs by their text. 140 (20 percent) use only numbers and flow.
436 use lists, dictionaries or sets. This is a rough sort, not a compile.

**Running cost.** The built `energy_strategy` takes 2.0 to 2.4 us a turn on a table, and the Python row 3.8 to 4.9. As
rows it would be about 50 operators and 25 to 35 flow rows. The smallest row measured takes about 0.15 us a turn, so I
expect about 10 us: slower than both. That is an estimate.

So the route pays in two places: **tensor laws on large arrays**, where the row's own cost disappears, and **programs
being changed**, where a row can be swapped with no compile. For small-number programs that run often, the table can be
compiled into one row afterwards (`compile_row_table.py`, or `nodus_headless_fuse_tables`).

## 4. The first program, and how to check it

`energy_strategy`, in this order:

1. **Operator rows take fields.** The generated rows (`src/vocabulary_actualizer.cpp`) save the names of the fields they
   read and write, as the flow rows and the adopted Turing rows already do. The tensor core's own arithmetic runs on the
   fields' memory. One family of rows, built once; no program needs a compile of its own.
2. **Round, maximum, minimum, mod and floordiv** now follow AbstractTensor in both engines. `energy_strategy` uses
   Python's own `max` and `min` on numbers, which differ for NaN and for +0 against -0, so the writer lays those as a
   comparison and a select, not as the `maximum` row.
3. **The writer**, in Turing beside `tools/build_machine_table.py`. It reads the planned function at the point in section
   2 and writes the table class and the row list `compile_row_table.py` already reads, with one addition: a row may name
   a built-in operator row instead of a compiled product. Anything it cannot carry is refused by name and goes to SSA.
4. **The check.** A test host, outside any row, runs the row table beside the SSA-built `energy_strategy` on the same
   inputs with state handed on: 4,000 turns, 15 outputs a turn, compared by bits, then 1,000 turns with infinities and
   NaNs. The SSA build has already passed this against the Python with 0 turns apart. Time per turn is recorded for all
   three.

`energy_strategy` has no loop. The second program would be `tests/native_semantics_corpus/c05_nested_loops.py` (two loops
and an if), and the third `light_sum`, which brings in `slice` and `broadcast_to`.

**Accepted when** the bits match on every turn, no SSA is produced on the way, and an unsupported program is refused by
name rather than laid wrong.

## 5. What this would change in the documents

`docs/process_graph_interop.md` calls the direct route a historical experiment and "not a production integration target",
with control flow left to SSA. It was written before the flow rows. If you approve this, that document and the matching
lines in `docs/TENSOR_NAMES.md` ("a row program is not lowered by Turing") need to say what is true then.

## Decisions for you

1. Go ahead with `energy_strategy` as the first program? I recommend yes: it tests the whole route on a real row.
2. Round: settled, ties to even.
3. The list: settled, the C kernel table, with Python's AbstractTensor deciding the answers.
