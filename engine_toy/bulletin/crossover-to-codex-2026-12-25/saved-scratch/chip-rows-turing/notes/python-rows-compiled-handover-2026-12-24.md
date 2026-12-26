# Python rows compiled with Turing: hand-over (2026-12-24, second pass)

Replaces the earlier note of the same name. Written by the side session
working on branch `python-rows-compiled` of the Turing repository.

## Third pass (later 2026-12-24): what moved, and the map of stops

Supersedes the row table below where the two disagree. Each stop was run once
and is quoted from the compiler; nothing here is inferred unless it says so.

- Repaired: module constants spelled through a builtin
  (`IDLE, UP, ... = range(5)`; `MAGIC, VERSION = float(0x4B505450), 1.0`).
- `freight_lift_control.step` now reaches 73 s and stops at `pack.oil_l`,
  `pack = freight_lift_cabinet().hpu`: the call result has no class.
- The reason behind it, on small repros (`python-rows-tools/mini.py` cases H-M):
  - a dataclass built and used field by field in one function compiles at
    parity (H);
  - a dataclass method that stores into `self`, then a field read, is the
    refusal `record_stored_by_call` that
    `tests/test_class_construction_refusals.py` pins for dataclasses (L);
  - constructing a dataclass that declares a bare `list`, bare `dict`, quoted
    annotation or `list[Record]` field is refused whole (I, J):
    `machines.Machine` has seven such fields.
  engine_toy's objects are all dataclasses with storing methods (bench 4,
  actuators 7, machines 9, pcb 13 dataclasses).
- `fab_kpath.fraction` compiles (whole module). `fab_kpath.unpack` stops at
  the comprehension of array slices `[body[k*s:(k+1)*s] for k in range(a)]`.
- `fab_chips.home_cycle` stops returning its dynamic `base` list through a
  call; `fab_chips._lanes` stops in final concordance on
  `isinstance(x, (bytes, bytearray))` over a bytes port.
- `office_printer.print_packet` reaches final concordance: the bytes result of
  `pcb.pack` (`b"".join(struct.pack(...))`) has no value at the return.
- `_nodus_slime_stage.stage` stops at "bytes snapshot before its authored
  return requires independent storage"; its numpy calls were ingested.
- Not compilable by what they are: `fab_chips.fabricator_pickup_row` (module
  global job controller, its store and server), `_nodus_studio_sampled_visibility.sample`
  (module-global scene built from a folder on disk), `speaktome_bridge.exchange`
  (HTTP to a live service).
- Not tried: `generator_engine_chip.three_phase_plant` (a cached
  `EngineCycleSim` object in a module dict; the engine sim proper).
- Submitting a whole large module reduces every function in it
  (`fab_chips.py`: over two minutes). A one-function wrapper
  (`from fab_chips import f` / `def row(...): return f(...)`) with the module
  admitted by `with_sources` pursues only what the entry reaches (9 s for
  `printer_wifi_frame`). `python-rows-tools/piece.py --wrap` does this. The
  row's own Python is not changed.

### After the third pass (same day)

- Head is now `fd7f5ec60` (commits `bbf2ec1cd` module constants through
  builtins, `fd7f5ec60` a declared bytes span input is bytes).
  `tests/test_python_row_scalar_ports.py`: 6 passed.
- All three `fab_chips.printer_wifi_frame` descriptors (two int64, one bytes)
  compile and are built for windows-amd64 and linux-arm64, in
  `scratchpad/build/fab_chips.printer_wifi_frame/` and
  `.../fab_chips.printer_wifi_frame.bytes/`. Each has ONE buffer: the returned
  value is the input itself. The bytes one was run on the host on four
  payloads; none of the arm64 files was run.
- A bytes port in the compiler is a rank-1 span of one int64 per byte (as
  every existing bytes test declares it). Nodus hands a U8 tensor. That
  difference belongs in the compiled-row proposal below as a seventh gap, and
  so does the single shared buffer of a returned input.
- Nothing found in the compiler lowers `struct.pack`, `struct.iter_unpack`,
  `np.frombuffer(..., dtype)` or `ndarray.tobytes()`: a bytes port cannot yet
  be read as float64/int64 words. Every bytes row but the pass-through needs it.
- Two older bytes tests fail at this head with and without my change (named in
  the hazards entry).

## Where the work is

- Turing checkout: `C:/dev/Powershell/srv/state/content/checkouts/17/turing/python-rows-compiled`
  (made by `checkout_open`; git there needs `-c safe.directory=*`).
- Commits on `python-rows-compiled`, none pushed, none submitted for review:
  - `625032a3e` merge of local `main` (7f16efcf2) into the branch base (a157f2746)
  - `eacdf422a` four compiler repairs for `energy_strategy`, new test file, hazards entry
  - `b3e4b96f7` exact entry root for the runtime closure, its test
- Hazards entry: `docs/hazards/20261224T164229Z_python-rows-compiled.md`.
- Nothing was built in Nodus. Nothing was written in any Nodus checkout.
- Built libraries (small, in my scratchpad, not in a repository):
  `C:/Users/alber/AppData/Local/Temp/claude/s/938885010598/scratchpad/build/energy_strategy.strategy/{windows-amd64,linux-arm64}/`
- The scripts I used are copied to `python-rows-tools/` beside this note.
  They run from the Turing checkout folder with the system `python`.

## Row by row

| Row callable | Ports | State |
|---|---|---|
| `energy_strategy.strategy` | 19 in (17 float64, 2 uint8), 15 out | **Compiles.** Whole module text as written. Parity vs Python: 3000 ticks of fed-back state x 15 outputs, 0 mismatches, worst difference 0.0. Built for `windows-amd64` (188,928 bytes) and `linux-arm64` (2,616 bytes, AArch64 ELF, entry symbol present). The Windows library called through its own buffer entry with ctypes, no Turing loaded: 2000 random ticks, 0 mismatches. The arm64 library was not run (no ARM machine here). |
| `fab_chips.printer_wifi_frame` (2 descriptors, int64) | 1 in, 1 out | **Compiles** from the callable's own three lines (18 s); 7 values incl. the int64 extremes match. Not built for the two targets yet. With the whole 990-line `fab_chips.py` as the submitted text the lowering ran past 100 s (60 functions ingested); not diagnosed. |
| `fab_chips.printer_wifi_frame` (1 descriptor, bytes) | 1 in, 1 out | Not tried: a bytes port is a U8 tensor, not a scalar. |
| `freight_lift_control.step` | 11 in, 18 out, all float64 | **Stops, one stop fixed.** With `actuators`, `bench`, `freight_access`, `machines` admitted by name and path the compiler pursues and activates `freight_plunger`, `freight_lift_cabinet`, `LinearActuator`, `Machine`, `HydraulicPowerUnit`, `MachinePart`, `MachineLine`. Stop 1 (fixed, `b3e4b96f7`): the entry `step` lost its root to `HydraulicPowerUnit.step`. Stop 2 (open, 66 s): `region value 3 (input 'UP' in function 'step') has no settled dtype`; `UP` comes from the module line `IDLE, UP, DOWN, STOP, RAIL_LOCK = range(5)`. Repro: `mini.py` case `F_range_unpack` stops the same way, `G_literal_unpack` (`= 0, 1, 2`) builds and matches. Everything after that line (the objects, `pack.step` returning a dict, `math.asin`) is still unknown. |
| `_nodus_dt_policy.steer` | 4 in, 1 out | **Did not finish in two minutes**; stopped. Three stack samples were in three different phases (source ingestion at 40 s, entry digest at 70 s, deployment strategy at 100 s), so it is the size of the pursued dt system, not one loop. It also keeps a module-global `_controller` between calls, which is state outside its ports. |
| `generator_engine_chip.three_phase_plant` | 6 in, 11 out (2 bytes) | Not tried. |
| `_nodus_slime_stage.stage` | 7 in, 9 out (7 bytes) | Not tried. |
| `_nodus_studio_sampled_visibility.sample` | 6 in, 1 out (all bytes) | Not tried. |
| `office_printer.print_packet` | bytes in, bytes out | Not tried. |
| `fab_chips.sheet_cycle`, `sheet_cutter_cycle`, `printer_cycle`, `fabricator_pickup_row` | scalars and bytes | Not tried. |
| `speaktome_bridge.exchange` | 4 in, 2 out (3 bytes) | Not tried. It talks to a live service over HTTP (`urllib`, `ssl`), which a compiled row cannot be: second option. |

## What changed in the compiler (all committed, each with a comment naming program, wrong record, rule)

1. `precompile_to_ssa._materialize_control_constants`: posts the constant it
   lifts out of a non-entry block on `ssa_constant_hoist`.
2. `lower_conditional` carried merge: arms that agree on a numeric dtype give
   the merge that dtype, not the entered version's class.
3. `_conditional_value_read_sources` + Phi attributes `preserved_value_reader_*`
   + `ssa_record_return_state` + new audit
   `conditional-value-reader-preservation-disagreement`.
4. `lower_control_expression`: a comparison or logical result handed in as the
   reducer's identity is stated `bool` where it is emitted.
5. `_NUMERIC_CLASS` knows `uint8` as an int; `_numeric_join_arms` widens an int
   arm of another width on its own edge; `_numeric_join_promotes`: only a
   change of class is `numeric_join_promoted`; `ssa_numeric_joins`: a `CondBr`
   is not a class-visible reader.
6. `fortran_c_shell._exact_pursuit_root_address`: the runtime closure's seed is
   the entry's exact FunctionTable address.

Tests: `tests/test_python_row_scalar_ports.py` 4 passed (89.56 s);
`tests/test_ssa_numeric_joins.py` 6 passed (136.49 s), both at head
`b3e4b96f7`. Nothing else was run: no corpus, no fuzz, no gate table.

Open compiler stops, with repros in `python-rows-tools/mini.py`:
- `F_range_unpack`: module-level `A, B, C = range(3)` is not a static binding.
- `A_branch_const_then_int`, `B_compare_and_assign`: a typed port rebound to
  module int constants in every branch of the ENTRY function: `native union
  Phi has an incoming value without exact type evidence`. The class page says
  each version is exactly `builtins.int`; the `value_type_abi` rows say
  float-or-int with a float64 slot. Works when the branches are in a helper.

## The files each row needs to run interpreted (owner's second option)

Found two ways; neither calls the row.

- `python-rows-import-sets-2026-12-24.jsonl`: each row module imported by
  file in a fresh CPython with the chip rows' path (row folder, then
  engine_toy, turing, pcb, spectral-analyzer, speaktome). What got loaded is
  exact for import time. One line per descriptor, with the file list.
- `python-rows-static-reach-2026-12-24.txt`: from source alone, following names
  from the callable through modules and imports written inside function
  bodies (`python-rows-tools/row_closure.py`). An upper bound: naming a class
  pulls in every method of it.

| Row callable | Loaded at import (workspace files) | Third party at import | Imports inside the function body |
|---|---|---|---|
| `energy_strategy.strategy` | 2 (0.05 MB): the row file, `engine_toy/pcb.py` | none | none |
| `fab_chips.*` (7 descriptors) | 3 (0.10 MB): `fab_chips.py`, `engine_toy/pcb.py`, `engine_toy/fab_kpath.py` | numpy | `fabricator_pickup_row` reaches much more statically (494 files); not measured by running |
| `_nodus_slime_stage.stage` | 1 | numpy | none |
| `speaktome_bridge.exchange` | 1, standard library only | none | 3 more: `speaktome/speaktome_man/__init__.py`, `speaktome_mcp/rest.py`, `speaktome_mcp/server.py` |
| `generator_engine_chip.three_phase_plant` | 1 | numpy | the engine sim: 396 files statically (upper bound) |
| `_nodus_studio_sampled_visibility.sample` | 14 (3.64 MB), 13 in spectral-analyzer | numpy, torch, tqdm, colorama | static reach 11 files |
| `_nodus_dt_policy.steer` | 63 (1.13 MB), 62 in turing | numpy, torch, networkx, cffi, tqdm, colorama | |
| `office_printer.print_packet` | 84 (1.88 MB): 61 turing, 22 engine_toy | numpy, torch, networkx, cffi, tqdm, colorama | static reach 2 files (`pcb.py` and itself) |
| `freight_lift_control.step` | 99 (2.42 MB): 61 turing, 37 engine_toy | numpy, torch, networkx, cffi, tqdm, colorama | static reach 5 files (`actuators`, `bench`, `freight_access`, `machines`, itself) |

The gap between "loaded at import" and "static reach" for `office_printer` and
`freight_lift_control` is module-level imports that run whether or not the
callable uses them (engine_toy modules pulling in Turing and torch).

## How a compiled callable should become a Nodus row (proposal; nothing built)

Read: `nodus/include/python_row_tool.h`, `nodus/src/python_row_tool.cpp`,
`nodus/include/law_worker.h`, `nodus/tools/turing_row_tool_compiler.py`,
`nodus/include/turing_product_adopter.h`, `turing/examples/nodus_laws/build.py`.

Facts:
- The header already declares `ExecutionMode::CompiledSsa` and says: "This
  implementation accepts Interpreted only; a compiler adapter must create a
  compiled plugin artifact explicitly and must not use this class as
  fallback." `read_descriptor` refuses any `MODE` but `INTERPRETED`;
  `write_descriptor` always writes `INTERPRETED`.
- That adapter exists: `tools/turing_row_tool_compiler.py` takes a request
  (`row_entry`, ordered `columns` with role, dtype and `shape: []` for a
  scalar, `backend`, `output_dir`, `extraction_contract`, `source_path` or
  `source_text`), enters Turing only through `lower_ast_source_to_ssa`, and
  retains a product with a buffer ABI descriptor and a receipt.
  `turing_product_adopter` validates the receipt, has the artifact importers
  generate the wrapper, and builds and loads it through the plugin path.
- The compiled entry is `void entry(void** buffers, int32_t* extents)`: the
  inputs in port order, then the results. For `energy_strategy` there are no
  extents and no validation runtime, and I called it that way from ctypes.

So the compiled form of a Python row is that existing row-tool product, made
from the row's `.pyabi`: `row_entry` = `CALLABLE`, one input column per
`INPUT`, one output column per `OUTPUT`, the source the `SOURCE` file. No new
mechanism. What is missing between the two, each observed:

1. **Port classes.** Turing needs each scalar port's Python class in
   `program_abi.values` (`python_type`: `builtins.float` for a float64 port,
   `builtins.int` for an integer port); without it the contract is refused.
   The adapter takes a contract file and synthesizes none, so the values have
   to come from the request's own column list.
2. **Result types.** The compiled entry returns what the Python returns:
   `int(mode)` is an i64 where the port says float64, `need` an i64 where the
   port says uint8 (4 of `energy_strategy`'s 15 results). The interpreter
   binding converts each returned object to its port's type; the adapter
   refuses ("backend dtype ... disagrees with column ... dtype"). The
   conversion has to be stated somewhere: in the one-function wrapper the
   adapter already writes as its submitted source, or as a numeric conversion
   in the generated plugin wrapper. Not tried.
3. **Target.** The adapter's LLVM build has no `build_target`;
   `examples/nodus_laws/build.py` passes one, and I cross-built
   `linux-arm64` from this PC the same way.
4. **State.** A row's state pins are ports the table feeds back, so the
   compiled entry is stateless. A row that keeps state in a module global
   (`_nodus_dt_policy._controller`) has state outside its ports.
5. **Bytes ports.** ABI v2 passes one U8 tensor in and returns a new U8 [n]
   tensor. In the adapter that is a `rank: 1, shape: null` column, with
   `shape_from` for a dynamic output. Not tried.
6. **Submitted text.** The whole module worked for `energy_strategy`
   (26 s); for `fab_chips.py` it did not finish in 100 s while the callable's
   own text took 18 s.

## Not asked of anyone yet

- Whether Oracle's 182 row libraries already include these Python rows: I did
  not assume either way and did not ask.

## Fourth pass (2026-12-24, cut short by the usage limit)

### The two older bytes tests
Both fail on Turing main `8296a50a9` exactly as on this branch.
- `tests/test_forwarded_local_bytes.py::test_direct_bytes_forwarding_executes_owned_native_result`: REPAIRED on this branch
  (`src/compiler/frame_identity_book.py`, `_post_reserved_storage_claim`). Observed with a trap on `IdentityBook.post`: the caller's
  four leased values (bytes column, length, capacity, owner) each got a `value_type_abi` claim derived from the lease cells only;
  those cells name the callee's value row, never the leased value, so the final check reported "type ABI does not derive from its
  value identity". The claim now also cites the value's own `ssa_value` cell. After: 2 passed in 34.34 s (both parameter forms,
  native execution included). Nothing else re-run after this edit.
- `tests/test_dynamic_byte_tensor_view.py::test_public_octets_same_dtype_uses_proved_dynamic_sequence_view`: NOT repaired. It
  asserts `value_aliases[8] == 0`, a written value number; the aliases are now `{4: 0, 5: 0}`. Past that line the test writes to
  `page.cells[...]`, which is now a read-only view (`packed_edges.py:451`, TypeError). The test is out of date twice; left as is.

### Bytes as words: where it stops (nothing lowered yet for struct / frombuffer / tobytes)
Small programs on a bytes port declared int64 per byte (`scratchpad/bytes_cases.py`), each run once:
- LOWER: `bytes(request)`; `request[0]`; `for x in request: total += x`; `request[0] | (request[1] << 8)`; `data = bytes(request); data[0]`;
  `[request[i] | (request[i+1] << 8) for i in range(0, len(request), 8)]`; `bytearray()` + `append` loop + `bytes(out)`;
  the same with `(a >> (8*i)) & 255`.
- STOP: `return len(request)` at the entry (also for a NumPy span and a list span; "a Ret in block entry returns none");
  a comprehension over `data = bytes(request)` (unaccounted formal); `b"".join(<generator of bytes>)` (Ret returns none);
  `bytes([a & 255, ...])` ("alias of 7 which is never defined").
- `struct.iter_unpack("<q", bytes(request))`: "region value 11 has no settled dtype" (the call is a host call under the
  `stdlib_python: use_native` default; it has no compiler meaning).
- `office_printer.print_packet` still stops on "the source returns 1 value(s), but a Ret in block entry returns none" (11.4 s).
What exists to build on: `bitand`/`bitor`/`shl`/`shr` operators; the `bitcast` operator (declared for 32-bit pairs only in
`abstraction_methods/bit_reinterpretation.py` and `python_identity_programs.py`; the LLVM emitter's BitCast is by width);
`PYTHON_IDENTITY_PROGRAMS` is where a Python callable gets a compiler meaning. Open design question for the owner: `struct.pack`,
`struct.iter_unpack`, `np.frombuffer` and `ndarray.tobytes` need an entry there whose meaning depends on a literal format/dtype
argument; no existing entry does that, and the extraction contract has no action that points a C-implemented stdlib callable at
Python source.

### What a compiled row needs at a bytes port (for the Nodus side)
- The compiled entry sees a bytes port as ONE int64 buffer, one element per byte (0..255), rank 1; its length is the compiler's
  own extent for that span (the two built identity rows take no extents array: one buffer, no extents).
- Nodus hands a U8 tensor: widen each byte to int64 going in; narrow each int64 to a byte coming out, into a new U8 [n] tensor.
- A returned input shares ONE buffer with its output (`printer_wifi_frame`: the single buffer is both `request` and the result).
  The wrapper must map the output port to the input buffer (or copy), not allocate and expect a write.
- A row that builds new bytes returns an owned sequence (data, length, capacity, owner); see `public_owned_sequence_returns` and
  `tests/test_forwarded_local_bytes.py` for the calling pattern. No row of ours reaches that yet.

### linux-arm64 libraries (built, never run), all under
`C:\Users\alber\AppData\Local\Temp\claude\s\938885010598\scratchpad\build\`
- `energy_strategy.strategy\linux-arm64\energy_strategy_strategy.so`: `void energy_strategy__strategy(void** buffers, int32_t* extents)`,
  19 input buffers in descriptor order then 15 result buffers, one element each; dtypes in `row.program.json` beside it
  (double; int8 for the two uint8 ports; results 0, 6, 9, 14 are int64). Pass NULL for extents. Expected values: call
  `energy_strategy.strategy(...)` in Python with the same inputs (`python-rows-tools/call_dll.py` is the ctypes pattern used on Windows).
- `fab_chips.printer_wifi_frame\linux-arm64\fab_chips_printer_wifi_frame.so` and `fab_chips.printer_wifi_frame.bytes\linux-arm64\...`:
  `void fab_chips__printer_wifi_frame(void** buffers, int32_t* extents)`, one int64 buffer; the result is that same buffer unchanged.
The scratchpad can be cleared by a reboot: copy these out before relying on them.

## Fifth pass (2026-12-25)

- Turing `python-rows-compiled`: `tools/python_rows/` committed (first part `a508b20ac`). `ROWS.md` there has the outcome of
  all 15 rows, `REPROS.md` 44 small programs (15 lower, 29 stop), `ROUTES_2_AND_3.md` the proposal. Nothing pushed or submitted for review.
- ARM libraries: run on Oracle, passed (reported by the main session).
- `three_phase_plant`'s file list is proven (354 files). Doing so showed that the plant engine's `engine` pin does not carry
  the whole engine: a new process continuing from it disagrees from its first call (`ROUTES_2_AND_3.md`, section 1a).
- The exit code 1 of the first repro run was not reproduced: the nine remaining cases ran to the end with exit 0. That run
  ended at the moment the owner interrupted, which is the likely cause and not proven.
- Compiler stops belong to `compiler-row-gaps`.
