# compiler-row-gaps: continuation report (2026-12-24)

**THIS SESSION HAS NOT BEEN STARTED. It needs the owner to say so.** The main session has the brief ready. It was
never delivered, because the desktop app refused to start a session on a turn the owner had not begun. No branch, no
checkout, no commit and no test of this worker exists. This is a starting report, not a progress report.

Read `00-read-first.md` in this folder first. Then this. The companion report for the session that found these gaps is
`chip-rows-turing.md`.

## 0. In one paragraph

You are to bring the Turing compiler (the Python compiler in `C:\dev\Powershell\turing`) far enough that Nodus's
Python rows, and the engine_toy objects they use, compile. Nothing you were asked has been done by you: 0 of 23 items.
The most important owed thing is item O1 to O3: `@dataclass` instances as mutable objects in compiled code. Every
engine_toy object the rows reach is a dataclass, and today a method that stores into one, followed by a field read, is
refused. After that come bytes read and written as 64-bit words, then a list of smaller stops. One of the older items
(a test about forwarded bytes) was repaired by the chip-rows worker after the brief was written; check it, do not
redo it.

## 1. What you were asked

The owner's words, exactly:

> if you run into compiler problems launch a subconvo to try to bring the compiler up where is needs to be, we need to
> be using more fable to get more done

> get the raw engine works and python compiling farther

> you could try using the turing compiler on the engine sim core pieces we use

Standing owner rules for the compiler: "Valid Python must compile". Never find "a better way" around an existing
system. The source compiler's only entry is `src.compiler.fortran_c_shell.lower_ast_source_to_ssa`. Never run the
interpreter lane. No broad test sweeps. One compile at a time, seconds long; stop and report anything over two
minutes. Uncommitted compiler work by another agent is at
`C:/Users/alber/.codex/worktrees/native-ray-cross-diagnostic/turing` and must not be touched.

Key sentences of the prepared brief:

- "Bring the Turing compiler up where it blocks Nodus's Python rows and the engine_toy objects they use."
- "Do not simply delete the refusal." Read how instance state is already carried, "Then put `@dataclass` instance
  fields on that existing, sanctioned route so the refusal no longer applies to them".
- "If no existing route can carry instance state and the only way forward is to reverse the design decision, stop and
  send me the exact question for the owner instead."

The brief is out of date in one place. It names the head of `python-rows-compiled` as `fd7f5ec60`. The head is now
`618cfe89a`. Branch from `618cfe89a`.

The distinct things asked:

| No. | Asked |
|---|---|
| A1 | A dataclass method that stores into `self`, followed by a field read, compiles |
| A2 | A dataclass declaring a bare `list`, bare `dict`, quoted annotation or `list[Record]` field can be constructed |
| A3 | The result of a factory call has a class (`freight_lift_cabinet().hpu`, then `pack.oil_l`) |
| A4 | The pinned refusal test is not edited or deleted without the owner's word; new tests go beside it |
| A5 | `struct.pack` compiles |
| A6 | `struct.iter_unpack` compiles |
| A7 | `np.frombuffer(..., dtype)` compiles |
| A8 | `ndarray.tobytes()` compiles |
| A9 | A comprehension of array slices (`fab_kpath.unpack`) |
| A10 | `isinstance(x, (bytes, bytearray))` over a bytes port (`fab_chips._lanes`) |
| A11 | A dynamic list returned through a call (`fab_chips.home_cycle`) |
| A12 | `mini.py` case `A_branch_const_then_int` |
| A13 | `mini.py` case `B_compare_and_assign` |
| A14 | `return len(request)` at the entry |
| A15 | A comprehension over `data = bytes(request)` |
| A16 | `b"".join(<generator>)` |
| A17 | `bytes([..])` |
| A18 | `office_printer.print_packet` ("a Ret in block entry returns none") |
| A19 | `_nodus_slime_stage.stage` (bytes snapshot needs independent storage) |
| A20 | `_nodus_dt_policy.steer` compile that did not finish: diagnose as a suspected loop |
| A21 | Whole-module `fab_chips.py` compile that did not finish: diagnose as a suspected loop |
| A22 | Find out why the two older bytes tests fail, before building on the bytes lane |
| A23 | Close out each gap: a test that fails before and passes after, a library with parity against Python, a report, and one message to the rows session |

## 2. Where your work is

Nowhere yet. What you start from:

- Repository: Turing, `C:\dev\Powershell\turing`, a Git repository of its own. Default branch `main` at `8296a50a9`.
- Start point: branch `python-rows-compiled`, head `618cfe89a` (2026-12-24 12:23 local). It is local only: no remote
  branch contains it, and it is not merged into `main`.
- Your branch: `claude/row-compiler-gaps`, cut from `python-rows-compiled` at `618cfe89a`. It does not exist yet.
- Merge base of `main` and the start point is `7f16efcf2`. `main` has one commit the branch lacks (`8296a50a9`, a link
  broker change). The branch is 23 commits ahead of `main`: the five compiler commits below, the merge, and the
  commits of the pushed default branch it was cut from (mostly "Issues" page changes).
- To get a working folder: use the SpeakToMe checkout system (`checkout_open` on Turing, branch
  `claude/row-compiler-gaps`). The folder starts from the pushed default branch, so fast-forward inside it to
  `618cfe89a` (read-first page, section 3). Never run `git worktree add`. The checkout connector was not answering when
  this report was written; if it does not answer, tell the main session and stop.
- The chip-rows worker's folder is `C:/dev/Powershell/srv/state/content/checkouts/17/turing/python-rows-compiled`.
  It is not yours. Do not work in it.

The five commits you inherit (`git log`):

| Commit | What it does |
|---|---|
| `eacdf422a` | Four compiler repairs so `energy_strategy.strategy` compiles; new `tests/test_python_row_scalar_ports.py` |
| `b3e4b96f7` | The runtime closure is seeded from the entry's exact function address, not its bare name |
| `bbf2ec1cd` | Module constants spelled through `range`, `float`, `int`, `bool` are static bindings |
| `fd7f5ec60` | A span input declared exactly `bytes` is bytes, not bytes-or-tensor |
| `618cfe89a` | A reserved result storage claim cites the value it is about (`frame_identity_book.py`) |

Notes and scratch, all outside the project folder, so not in the copy to the new drive:

- Hand-over note:
  `C:\Users\alber\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_afc28e71-cc47-45c3-a941-aa4be2605b41\python-rows-compiled-handover-2026-12-24.md`
  (read every pass; later passes supersede earlier ones).
- Repro tools in `python-rows-tools\` beside it: `mini.py` (cases A to M), `mini_parity.py` with `parity.py` (build,
  run and compare), `piece.py` (one engine_toy function), `row_freight.py`, `row_closure.py`. They import from the
  current folder, so run them from the Turing checkout with the system `python`. Several hold `C:/dev/Powershell/...`
  paths.
- The bytes repros `bytes_cases.py` are only in the old session's scratchpad,
  `C:\Users\alber\AppData\Local\Temp\claude\s\938885010598\scratchpad\bytes_cases.py`. A reboot or cleanup can delete
  it. Its programs are reproduced under O5 to O18 below; put them into your tests early.
- On the branch: `docs/hazards/20261224T164229Z_python-rows-compiled.md`.

## 3. What exists, and how far each piece was actually checked

All of this comes from other sessions. The report writer ran nothing; "test passed" means the note or hazards entry
names the test and a count.

| Piece | Files | State |
|---|---|---|
| `energy_strategy.strategy` compiles, parity over 3000 ticks, built for two targets | `precompile_to_ssa.py`, `identity_concordance.py`, `ssa_numeric_joins.py`, `ssa_record_return_state.py` | committed `eacdf422a`; test passed at that stage (3 tests, then 4 at `b3e4b96f7`), this PC; arm64 library never run |
| Entry sharing its name with a pursued function | `fortran_c_shell.py` (`_exact_pursuit_root_address`) | committed `b3e4b96f7`; test passed (`tests/test_python_row_scalar_ports.py`, 4 passed, 89.56 s) |
| Module constants through builtins | `graph_express2.py` | committed `bbf2ec1cd`; test passed (part of the 6 passed at `fd7f5ec60`) |
| Bytes port passed through (`printer_wifi_frame`) | `fortran_c_shell.py` | committed `fd7f5ec60`; test passed (6 passed); built bytes library run on 4 payloads on this PC |
| Forwarded local bytes | `frame_identity_book.py` | committed `618cfe89a`; the note says 2 passed in 34.34 s; no hazards entry; nothing else re-run after the edit |
| The six row tests at head `618cfe89a` | `tests/test_python_row_scalar_ports.py` | not checked at this head |
| `tests/test_ssa_numeric_joins.py` | unchanged by later commits | test passed at `b3e4b96f7` (6 passed, 136.49 s); not checked at head |
| Refusal of a dataclass field read after a storing call | `topological_reducer.py` (about line 13524) | on the branch; pinned by `tests/test_class_construction_refusals.py`; not run by the report writer |
| Repros H (compiles), I, J, L (stop) | `python-rows-tools/mini.py` | run once by the chip-rows worker; K and M exist in the file but the note gives no result for them |

The existing route for instance state, identified by reading the source at `618cfe89a` (not proven by a run):

- A class schema is made by `_class_schema_from_ast` (`src/transmogrifier/graph/graph_express2.py`, line 2034). An
  attribute assigned through `self` in a method gets storage `"instance"`. An annotated or assigned class-body name
  gets storage `"class"`, and `@dataclass` does not change that.
- `instance_attribute_slot` (same file, line 1531) numbers only `"instance"` attributes. It is the single slot
  computation.
- `build_class_navigation_table` (`src/compiler/shell_reference_tables.py`, line 278) carries the slot.
- `_resolve_instance_attribute_slot` (`src/common/tensors/topological_reducer.py`, line 10110) resolves
  `object.field` to it. At about line 13511 a field read after a storing call reloads through that slot
  (`call_reload_slot`), and raises `record_stored_by_call` when there is no slot. A class with an authored `__init__`
  has slots and reloads; the `method` case of the pinned test shows this. A dataclass has none.

So the route the evidence points to is: give `@dataclass` instance fields instance storage in that schema, so they get
navigation slots, and keep the dataclass constructor's physical record schema consistent with it. Whether that alone
is enough is **not verified**.

Other pieces that exist and are related, none of them confirmed as the route:

| Candidate | Where | Why it is or is not the route |
|---|---|---|
| Field arena: `_field_slot_ops`, `_inject_field_slot_access` | `fortran_c_shell.py` line 12382, `precompile_to_ssa.py` line 28805 | Object state as a slot array; memory says it fires only on the Fortran library path through `compile_class_to_dll`, which `TEST_BASELINE_AND_HAZARDS.md` calls deprecated and not green |
| WASM class-memory coordinator | `src/compiler/wasm_class_coordinator.py`, `docs/WASM_CLASS_COORDINATOR.md` | Resident field slots for whole classes on WASM; not the row lane |
| Marked state machines | `src/compiler/state_machine_ast.py` | Only for `AbstractTensorStateMachine` subclasses |
| `ClassSchema` | `src/compiler/oop_schema.py` | Describes classes for interchange with Nodus; its own text says nothing executes |

## 4. What you were asked and have not done

For every item below, the first reason is the same: the session was never started (blocked by an owner decision: the
owner saying to start it). Under "Is that a reason" each item judges what else stands in the way.

Test file names marked "new" do not exist; they are proposed names. A compile that "compiles" means: through
`lower_ast_source_to_ssa`, then LLVM emission, built, and run with results equal to CPython.

### O1 (A1): method stores into `self`, then a field read

- **Asked:** "Today building or mutating a `@dataclass` is refused"; carry the fields on the existing route.
- **Python** (`mini.py` case `L_method_dict_result`, reduced to what triggers it; `x`, `dt` are float64 ports):
  ```python
  from dataclasses import dataclass
  @dataclass
  class Pack:
      oil_l: float = 0.
      temp_k: float = 293.15
      heat_w: float = 0.
      def step(self, dt, flow):
          self.temp_k += dt * flow
          return {"delivered": flow * .5, "t": self.temp_k}
  def root(x, dt):
      pack = Pack(oil_l=360.)
      pack.temp_k = max(293.15, x)
      s = pack.step(dt, 2.)
      return (pack.oil_l * s["delivered"], pack.temp_k)
  ```
- **Message:** `local record field read after a call that may store into it has no reloaded value: <name>.<field> at line <n> (record_stored_by_call)`.
- **Where:** `src/common/tensors/topological_reducer.py`, about line 13524.
- **What exists:** the slot route of section 3; case `H_direct_object_fields` (no method call) compiles at parity.
- **Why not done:** the note reports it as the pinned design refusal.
- **Is that a reason:** partly. The pinned test is a deliberate decision, so changing the test needs the owner (O4).
  Writing the carry and the new test does not.
- **Done means:** case `L` lowers, builds and matches Python; new `tests/test_row_dataclass_state.py::test_method_store_then_field_read` passes, including `temp_k` after the call.
- **First step:** run `python <notes>\python-rows-tools\mini.py L_method_dict_result` in your folder to reproduce; then
  observe which storage the schema of `Pack` posts for `temp_k` (`CLASS_FIELD_DECLARATION` rows).

### O2 (A2): dataclass with field types the record schema cannot state

- **Asked:** "a dataclass declaring a bare `list`, bare `dict`, quoted annotation or `list[Record]` field is refused
  whole".
- **Python** (`mini.py` case `J_factory_plain_field`; `I` is the same with `hpu: Pack | None`):
  ```python
  from dataclasses import dataclass, field
  # Pack as in O1
  @dataclass
  class Machine:
      identity: str
      parts: list = field(default_factory=list)
      hpu: Pack = None
  def cabinet() -> Machine:
      m = Machine(identity="x", hpu=Pack(oil_l=360.))
      return m
  def root(x, dt):
      pack = cabinet().hpu
      pack.temp_k = max(293.15, x)
      pack.heat_w = dt * 3.
      return (pack.oil_l * 2., pack.temp_k + pack.heat_w)
  ```
- **Message:** `record constructor requires a complete physical schema, but only an exact projection view is available: record='Machine', fields=(...)`.
- **Where:** `src/compiler/fortran_c_shell.py`, `abi_record_for_call` (about line 37576). The per-field answer of
  `None` comes from `_authored_annotation_field_receipt` (line 6850).
- **What exists:** `machines.Machine` has the real fields: `parts`, `lines`, `linkages` (bare `list`), `weapon`
  (quoted), `work_edges`, `actions`, `interaction_poses` (`list[Record]`), and `production_graph: dict | None`.
- **Why not done:** the note reports the stop and repairs nothing.
- **Is that a reason:** no blocker: it was not done.
- **Done means:** cases `I`, `J` and `K` (which assigns `m.parts = [1, 2]`) build and match; new
  `tests/test_row_dataclass_state.py::test_factory_with_list_and_optional_fields` passes.
- **First step:** reproduce `J`; decide from the existing record ABI which of the unstated fields the program reads,
  then find the existing sanctioned way a field nobody reads is carried. Do not invent a physical layout for a bare
  `list`; if none exists, ask.

### O3 (A3): the result of a factory call has no class

- **Asked:** "`freight_lift_control.step` stops at `pack.oil_l` because the result of `freight_lift_cabinet().hpu` has
  no class."
- **Python:** `pack = freight_lift_cabinet().hpu` followed by `pack.oil_l`
  (`nodus/module_library/products/house/freight-lift/module_library/source/tools/freight_lift_control.py`). The
  reduced forms are cases `I`, `J` and `M`.
- **Message:** `value 67 (GetAttr in function 'step') was consumed as a host scalar but class resolution returned missing_source_value_class` (73 s; the number is not stable between runs).
- **Where:** `src/compiler/glsl_deployment_strategy.py`, `_refuse_unsettled_host_scalars` (line 5947, message near 6135).
- **What exists:** `row_freight.py` runs this row and prints the parent chain of the failing value.
- **Why not done:** the note: "the call result has no class". The reduced repros stop earlier, at O2, so the note's
  reduction does not prove the two stops have one cause.
- **Is that a reason:** no blocker: it was not done. The reduced cause is inferred until case `J` passes and the row is
  run again.
- **Done means:** `row_freight.py actuators,bench,freight_access,machines` passes `pack.oil_l`, and the next stop (the
  dict returned by `pack.step`, `ram.step`, `math.asin` are all untried) is either closed or reported; new
  `test_field_of_factory_result` passes.
- **First step:** after O1 and O2, rerun case `M_factory_method_dict`, then the row.

### O4 (A4): the pinned refusal tests

- **Asked:** do not edit or delete the pinned test without the owner's word; add tests beside it and report the
  conflict.
- **The conflict, visible in the source:** carrying dataclass fields will contradict
  `test_record_field_read_after_storing_call_uses_declared_slot[dataclass_free_function]`, which asserts
  `pytest.raises(ValueError, match='record_stored_by_call')`. Its comment: "Its conceptual handle is not a sanctioned
  mutable field arena." The three `test_alias_of_record_stored_by_call_is_refused` cases also use a dataclass and may
  change. `tests/test_record_field_rebinding.py::test_record_carried_into_a_storing_loop_is_refused_by_name` pins the
  same message and must be checked too.
- **Is that a reason:** blocked by an owner decision (question 8b). It blocks only the test edit.
- **Done means:** your final report names each of these tests with its result; any that fails is reported as the
  conflict, unedited, until the owner answers. The alias cases must never start answering silently with the
  construction's value: they either still refuse or return what CPython returns.
- **First step:** run these two files once before any change and record the counts.

### Bytes as words: O5 to O8

Common facts. A bytes port in the compiler is a rank-1 span of one int64 per byte; Nodus hands a U8 tensor. The note
says "Nothing found in the compiler lowers `struct.pack`, `struct.iter_unpack`, `np.frombuffer(..., dtype)` or
`ndarray.tobytes()`". The proposed route is new `PYTHON_IDENTITY_PROGRAMS` entries
(`src/transmogrifier/graph/python_identity_programs.py`, line 123) built on `shl`, `shr`, `bitand`, `bitor` and
`bitcast`, with `bitcast` widened from 32-bit pairs to 64-bit pairs (the pairs are listed in
`src/common/tensors/abstraction_methods/bit_reinterpretation.py` and in the identity programs near line 182). The
owner has not answered whether that is the route (question 8a). No existing entry depends on a literal format or
dtype argument. Note also that engine_toy does not pass the format literally: `pcb.pack` calls
`struct.pack(PACK[element], ...)`, where `element` is a parameter.

The chip-rows worker may have continued this; ask it, or read its branch, before starting.

### O5 (A5): `struct.pack`

- **Python:** `engine_toy/pcb.py`:
  `return b"".join(struct.pack(PACK[element], v if element == "f64" else int(v)) for v in values)`.
- **Message:** none recorded for `struct.pack` alone. The chip-rows worker owes the smallest program and its message.
- **Where:** not shown. It surfaces as O18.
- **Is that a reason:** blocked by an owner decision (question 8a) for the lowering; the repro is not blocked.
- **Done means:** new `tests/test_row_bytes_words.py::test_struct_pack_f64_and_i64` passes, byte for byte.
- **First step:** write `def root(a): return struct.pack("<q", a)`, run it once, record the message.

### O6 (A6): `struct.iter_unpack`

- **Python:** `struct.iter_unpack("<q", bytes(request))` (the engine form is
  `[v for (v,) in struct.iter_unpack(PACK[element], bytes(data))]`).
- **Message:** `region value 11 has no settled dtype`. The call is treated as a host call under the
  `stdlib_python: use_native` default of the extraction contract.
- **Where:** raised for unsettled dtypes in `glsl_deployment_strategy.py` (`_decide_value_shape`, about line 9515);
  the exact raise for this case is not recorded.
- **What is missing:** the exact program is not in `bytes_cases.py`; the chip-rows worker owes it.
- **Is that a reason:** as O5.
- **Done means:** `test_struct_iter_unpack_i64_and_f64` passes.
- **First step:** reproduce with a three-line program on an int64-per-byte span.

### O7 (A7): `np.frombuffer`

- **Python:** `_nodus_slime_stage.py`: `return np.frombuffer(buffer, np.float64, 5 * lanes).reshape(5, lanes)`;
  `fab_chips.sheet_cycle`: `kp.np.frombuffer(next_tape, dtype="<f8", count=1)[0]`.
- **Message:** none recorded. The note says the slime stage's numpy calls "were ingested", which is not a lowering.
  The chip-rows worker owes a minimal repro.
- **Is that a reason:** as O5.
- **Done means:** `test_frombuffer_float64` passes, including a `count` argument and a non-literal shape.
- **First step:** one-line repro, run once.

### O8 (A8): `ndarray.tobytes`

- **Python:** `out[:rows.nbytes] = np.ascontiguousarray(rows, np.float64).tobytes()` then `bytes(out)`.
- **Message:** none recorded. The chip-rows worker owes it. The line also needs `rows.nbytes`, a `bytearray(field)`
  copy and a slice assignment into it; none is reported tried.
- **Is that a reason:** as O5.
- **Done means:** `test_tobytes_into_bytearray_slice` passes.
- **First step:** repro `def root(a): return a.tobytes()` for a float64 span.

### O9 (A9): comprehension of array slices

- **Python:** `engine_toy/fab_kpath.py`, `unpack`: `deltas = [body[k * s:(k + 1) * s] for k in range(a)]`.
- **Message:** `List 61 lacks one exact element producer` (27 s; the number is not stable).
- **Where:** `src/compiler/resident_sequence_materialization.py`, about line 5200.
- **What is missing:** no minimal repro; the chip-rows worker owes it. `unpack` also returns `None` or a tuple holding
  a dict, which is untried beyond this stop.
- **Is that a reason:** no blocker: it was not done.
- **Done means:** `tests/test_row_shape_gaps.py::test_slice_comprehension_runtime_count` (new) passes for two counts,
  and `piece.py` on `fab_kpath.unpack` passes this line.
- **First step:** write `def root(body, a, s): d = [body[k*s:(k+1)*s] for k in range(a)]; return d[1][0]`.

### O10 (A10): `isinstance` over a bytes port

- **Python:** `engine_toy/fab_chips.py`, `_lanes`:
  `return list(pcb.unpack(x, "f64")) if isinstance(x, (bytes, bytearray)) else list(x)`.
- **Message:** final concordance, 5 findings of the form `accounting.native_type_tag_value_id=<n> names no value of this function` (12 s).
- **Where:** the finding is made in `src/compiler/identity_concordance.py`, about line 6042.
- **What is missing:** no minimal repro. `fd7f5ec60` fixed a related case for a declared `bytes` formal; whether this
  stop was measured before or after that commit is not verified, so rerun it first.
- **Is that a reason:** no blocker: it was not done. It also depends on O6 (`pcb.unpack`).
- **Done means:** `test_isinstance_bytes_span` passes for a `bytes` and a list input contract.
- **First step:** `def root(x): return len(x) if isinstance(x, (bytes, bytearray)) else 0` on a bytes span (note O14:
  `len` at the entry stops by itself, so use `x[0]` if needed).

### O11 (A11): dynamic list returned through a call

- **Python:** `engine_toy/fab_chips.py`, `home_cycle`: `base = list(base)`, mutated in a loop, returned as `pos`.
- **Message:** `returned sequence views disagree about dynamic capacity: caller ... sequence=12, callee ... sequence=64` (28 s, behind `piece.py --wrap`; the elided text is elided in the note).
- **Where:** `src/compiler/fortran_c_shell.py`, `allocate_result_storage` (line 52173, message near 52401).
- **What is missing:** the full message and a minimal repro; the chip-rows worker owes both.
- **Is that a reason:** no blocker: it was not done.
- **Done means:** `test_dynamic_list_returned_through_call` passes for two lengths.
- **First step:** a helper that does `b = list(a); b[0] += 1; return b`, called from the entry.

### O12 (A12): `A_branch_const_then_int`

- **Python** (ports `a`, `mode`, both float64):
  ```python
  GRID, PARALLEL, ISLAND = 0, 1, 2
  def root(a, mode):
      if not (a > 1.):
          mode = GRID
      elif a <= .9:
          mode = ISLAND
      else:
          mode = PARALLEL
      return (int(mode), a*2.)
  ```
- **Message:** `native union Phi has an incoming value without exact type evidence: result=<n>, incoming=..., binding='mode'`.
- **Where:** `src/compiler/precompile_to_ssa.py`, `merge_native_type_tags` (line 17722, message near 17765).
- **What exists:** observed by the chip-rows worker: each version's `source_value_class_concordance` row says exactly
  `builtins.int`, while its `value_type_abi` row says float-or-int with a float64 slot. Case
  `C_through_helper` (branches in a helper) works.
- **Why not done:** "Not traced further."
- **Is that a reason:** no blocker: it was not done.
- **Done means:** `python mini_parity.py A_branch_const_then_int` reports 0 mismatches; a named test passes.
- **First step:** find the writer of the `value_type_abi` row that contradicts the class row. Fix at that writer.

### O13 (A13): `B_compare_and_assign`

- **Python:** `mini.py` case `B`: as O12, but first `cheaper = a < 2.*(1.-.05 if mode == GRID else 1.+.05)`, branching
  on `cheaper`, then `out = a if mode == ISLAND else a*.8 if mode == PARALLEL else 0.` and `return (int(mode), out)`.
- **Message, where, first step:** as O12.
- **Is that a reason:** no blocker: it was not done. Whether it is the same fault as O12 is inferred, not shown.
- **Done means:** `mini_parity.py B_compare_and_assign` reports 0 mismatches, with its own test.

### O14 (A14): `return len(request)` at the entry

- **Python:** `def root(request): return len(request)` with `request` a bytes span (the same for a NumPy span and a
  list span).
- **Message:** `the source returns 1 value(s), but a Ret in block entry returns none`.
- **Where:** reported by `_unreturned_output_findings`, `identity_concordance.py` line 17797. That is the audit; the
  pass that lost the value is not identified.
- **Is that a reason:** no blocker: it was not done. This is the smallest stop on the list.
- **Done means:** `test_len_of_span_returned` passes for the three span classes.
- **First step:** trap where the entry's return value for `len` is dropped. Compare with `return request[0]`, which
  lowers.

### O15 (A15): comprehension over `data = bytes(request)`

- **Python:**
  ```python
  def root(request):
      data = bytes(request)
      packet = [data[i] | (data[i + 1] << 8) for i in range(0, len(data), 8)]
      return packet[0]
  ```
  The same comprehension written directly over `request` lowers.
- **Message:** the note says only "unaccounted formal". The exact text is not recorded; the chip-rows worker owes it.
- **Where:** not shown.
- **Is that a reason:** no blocker: it was not done.
- **Done means:** `test_comprehension_over_bytes_copy` passes with a 16-byte input.
- **First step:** run it once with `CorrelationTable._function_findings` hooked, as `bytes_cases.py --formals` does.

### O16 (A16): `b"".join(<generator>)`

- **Python:** `def root(a, b): return b''.join(bytes([v & 255, (v >> 8) & 255]) for v in (a, b))` (int64 ports).
- **Message:** `... a Ret in block entry returns none`.
- **Where:** audit as O14; the losing pass is not identified.
- **Is that a reason:** no blocker: it was not done. It contains O17.
- **Done means:** `test_join_of_bytes_generator` passes.
- **First step:** close O17, then rerun.

### O17 (A17): `bytes([..])`

- **Python:** `def root(a): return bytes([a & 255, (a >> 8) & 255])`.
- **Message:** `alias of 7 which is never defined` (number not stable).
- **Where:** `identity_concordance.py`, `sequence_roles_of` area (about line 20067).
- **Is that a reason:** no blocker: it was not done. `bytearray()` plus `append` plus `bytes(out)` already lowers, so
  that path is the comparison. Do not rewrite the row to use it.
- **Done means:** `test_bytes_of_list_display` passes.
- **First step:** reproduce and find who posts the alias to the undefined value.

### O18 (A18): `office_printer.print_packet`

- **Python:** `engine_toy/office_printer.py`: `packet = pcb.unpack(request,"i64")` ... `return pcb.pack((order, paper, feeds, jammed, cover_open, result),"i64")`, with an early return of `pcb.pack(print_single_sheet(*packet),"i64")`.
- **Message:** `the source returns 1 value(s), but a Ret in block entry returns none` (11.4 s).
- **Where:** audit as O14; the bytes from `pcb.pack` have no value at the return.
- **Smallest case:** none; O16 gives the same message class. That they are one fault is inferred.
- **Is that a reason:** no blocker beyond O5, O6 and question 8a.
- **Done means:** `piece.py` with `--wrap` on `print_packet`, `pcb` admitted, builds and matches Python on a 6-word and
  a 2-word packet; `test_print_packet` passes.
- **First step:** O14, O16, O5, O6, then this.

### O19 (A19): `_nodus_slime_stage.stage`

- **Python:** `nodus/module_library/source/tools/_nodus_slime_stage.py`; the returns are
  `return (_into(state, advanced), bytes(rk_x), bytes(rk_acc), ...)` and
  `return (bytes(state), _into(rk_x, point), _into(rk_acc, acc), ...)`.
- **Message:** `bytes snapshot before its authored return requires independent storage` (14 s).
- **Where:** `src/compiler/fortran_c_shell.py`, `_immutable_bytes_result_source` (line 24918).
- **Smallest case:** none; the chip-rows worker owes it. It has four bytes input ports, three bytes outputs, two
  return sites, and `np.isfinite`, `np.hypot`, `raise`.
- **Is that a reason:** no blocker: it was not done. O7 and O8 are behind it.
- **Done means:** the row builds and matches Python for `rk_stage` 0, 1 and 4; a named test passes.
- **First step:** `def _into(f): return bytes(f)` called from an entry that returns it, to find the smallest form that
  raises.

### O20 (A20): `_nodus_dt_policy.steer` did not finish

- **Python:** the row as written; it calls `step_with_dt_control_used(...)` with a nested `completed_step` and keeps a
  module-global `_controller` between calls.
- **Message:** none; stopped by hand at two minutes. Stack samples 40 s apart: source ingestion, entry digest,
  deployment strategy.
- **Why not done:** the note: "it is the size of the pursued dt system, not one loop". That is an inference from three
  samples.
- **Is that a reason:** no. It is to be diagnosed as a suspected loop, not waited out, and not accepted as size.
- **Done means:** a written account naming where the time goes (function, call counts), then either a compile under two
  minutes or a precise question. State outside the ports (`_controller`) is reported separately: a compiled row entry
  holds no state.
- **First step:** sample with a watchdog thread that prints `sys._current_frames()` (as `piece.py` does). Do not use
  `faulthandler.dump_traceback_later`: it crashed the compiling process twice. Do not change the dt system.

### O21 (A21): whole-module `fab_chips.py` did not finish

- **Python:** the whole module (about 990 lines) submitted with `printer_wifi_frame` as entry.
- **Message:** none. Samples: source-evidence digest (45 s), then `_planned_scalar_dtypes` under callsite folding
  twice (75 s, 105 s), "every function of the module being reduced". A one-function wrapper lowers in 9 s.
- **Why not done:** "Not diagnosed"; the wrapper in `piece.py --wrap` avoids it.
- **Is that a reason:** no. The wrapper is a way round, not a repair.
- **Done means:** the whole module with that entry lowers in seconds, or the reason every function is reduced is named
  and put to the owner; a test that bounds what is reduced (function count, not wall time).
- **First step:** compare the set of reduced functions between the wrapper and the whole-module submission.

### O22 (A22): the two older bytes tests

- **Asked:** find out why they fail before building on that lane.
- **What exists:** `tests/test_forwarded_local_bytes.py::test_direct_bytes_forwarding_executes_owned_native_result`
  was repaired in `618cfe89a` (the note: 2 passed, 34.34 s).
  `tests/test_dynamic_byte_tensor_view.py::test_public_octets_same_dtype_uses_proved_dynamic_sequence_view` was not:
  it asserts `value_aliases[8] == 0` (a written value number; the aliases are now `{4: 0, 5: 0}`), and past that writes
  to `page.cells[...]`, now read-only (`packed_edges.py:451`, `TypeError`).
- **Why not done:** "out of date twice; left as is."
- **Is that a reason:** for not editing a test, partly; it is still a failing test on the bytes lane and remains owed.
- **Done means:** you confirm the first test passes; for the second, a statement of whether the compiler behaviour it
  was checking still holds, shown by a check that does not depend on value numbers. Ask before rewriting the test.
- **First step:** run both tests, one at a time.

### O23 (A23): close-out per gap

- **Asked:** "a small test beside the existing ones that fails before and passes after, the matching `mini.py` case
  going through to a library with parity against Python"; a report to the main session of at most 30 lines (branch,
  hashes, closed, not closed with construct and message, every test with result, questions); one message to the rows
  session when a gap closes.
- **Is that a reason:** nothing to judge yet.
- **Done means:** all of the above, and each statement marked committed, test passed, or only read.
- **First step:** record the baseline: the six row tests and the two refusal files at `618cfe89a` before any edit.

## 5. Claims in your notes that are not proven

These are the chip-rows worker's claims. Do not build on them without checking.

| Claim | Why not to take it on trust | What would prove it |
|---|---|---|
| "Head is now `fd7f5ec60`" (and the brief repeats it) | Contradicted: the head is `618cfe89a` | Already checked with `git log` |
| `F_range_unpack` is an open stop (first part of the note) | Superseded by its own third pass and `bbf2ec1cd` | Run case `F` |
| Both older bytes tests fail at this head (hazards entry) | Out of date for one: `618cfe89a` came later and added no hazards entry | Run both tests |
| `618cfe89a` repair breaks nothing else | "Nothing else re-run after this edit" | The six row tests at head |
| The dataclass stop is the reason `freight_lift_control.step` stops at `pack.oil_l` | The reduced repros stop at the constructor refusal, an earlier and different message | Case `J` passing, then the row rerun |
| Every engine_toy object the rows reach is a dataclass with storing methods (bench 4, actuators 7, machines 9, pcb 13) | The counts of `@dataclass` lines were confirmed; which have storing methods or are reached was not | Read per class |
| Nothing lowers `struct`, `frombuffer`, `tobytes` | "Read, not run exhaustively" | One repro each |
| `fab_kpath.fraction` compiles | Emitted LLVM only; not built, not compared with Python | Build and compare |
| `steer` is slow from size, not a loop | Three stack samples | Call counts from an instrumented run |
| `energy_strategy` parity and the built libraries | Run once from a scratchpad; arm64 never run on ARM | The test file covers part; ARM run belongs to the rows worker |
| Shifts, masks and a widened `bitcast` are enough for words | A proposal; nothing built | O5 to O8 |
| A `uint8` declaration of a bytes span stops the same way as `int64` | One statement in the hazards entry for the pass-through only | Not needed unless the contract changes |
| Compile approval "covers small callables one at a time, seconds long" | Stated by the brief; the report writer saw no owner message | The main session confirms |

The lines of section 3 that describe the instance-slot route are this report writer's reading of the source, also not
proven by a run.

## 6. What the main session has taken over

- The chip-rows worker keeps: the rows themselves, the row adapter (how a compiled callable becomes a Nodus row, port
  class declaration, result type conversion, U8 to int64 widening at a bytes port, row state), and the runs of the
  built libraries on ARM.
- The main session keeps: every merge into `main`, Oracle, and Nodus (builds, the running house, the lay).
- You own: changes under `turing/src/compiler` and `turing/src/transmogrifier` on your branch, and their tests.
  Several stops point into `src/common/tensors/topological_reducer.py`, which is outside those two folders, and O1 is
  one of them. The brief does not cover that file by name. Tell the main session before editing it, so two sessions do
  not change it at once.
- Do not edit a row's or engine_toy's Python. Do not wait for Nodus: nothing on your list needs it.
- The note says the row adapter has its own gaps (port classes, result types, target, state, bytes ports). They are not
  yours.
- `generator_engine_chip.three_phase_plant` (the engine sim proper) has not been tried by anyone and is not on your
  list. It is the rows worker's to try; compiler stops it finds come to you.

## 7. Order of work from here

Nothing starts until the owner says to start the session.

1. Open the branch and record the baseline: row tests, the two refusal test files, the two bytes tests (O23, O4, O22).
2. O14, the smallest stop.
3. O1: dataclass method store and field read, on the instance-slot route. Stop and ask if that route cannot carry it.
4. O2, then O3, then run `freight_lift_control.step` again and report the next stop.
5. O4: report which pinned tests now conflict, unedited.
6. Send the rows session one message.
7. O17, O16, O15.
8. O12, O13.
9. O9, O11, O10.
10. O21, then O20 (both diagnosis first; neither needs a long run).
11. O5 to O8, after question 8a is answered; write their repros and record messages before that.
12. O19, then O18, which depend on the bytes work.

## 8. Needs the owner

0. **Start.** Should the session "compiler-row-gaps" be started? Meanwhile nothing in this report happens; the chip-rows
   worker's rows stay at 4 of 15.

a. **The bytes-as-words route.** May `struct.pack`, `struct.iter_unpack`, `np.frombuffer` and `ndarray.tobytes` get
   entries in `PYTHON_IDENTITY_PROGRAMS` built on `shl`/`shr`/`bitand`/`bitor`/`bitcast`, with `bitcast` widened to
   64-bit pairs, knowing that such an entry's meaning depends on a literal format or dtype argument (which no entry
   does today)? The chip-rows worker proposed it; the owner has not answered. Meanwhile: do O1 to O4, O9 to O17, O20,
   O21 and the repros for O5 to O8.

b. **The pinned refusal test.** Once dataclass fields are carried, may
   `tests/test_class_construction_refusals.py` be changed, since it was pinned on purpose? Until the owner answers, do
   not edit or delete it; add new tests beside it and report the conflict. Meanwhile: all other work continues.

## 9. Rules that apply to this task in particular

From `turing/AGENTS.md`, the workspace `AGENTS.md`, the read-first page and the standing owner rules:

- **One entry.** `src.compiler.fortran_c_shell.lower_ast_source_to_ssa`. `compile_class_to_dll`, `compile_ast_aot`
  and the Fortran field-arena path are tempting for classes; they are not the entry.
- **Valid Python must compile.** Do not change engine_toy or a row to use `bytearray` plus `append`, a helper function
  around branches, a literal tuple instead of `range`, or a one-function wrapper in place of a repair.
- **Use what is here.** Do not build a second object model, slot numbering or record layout. `instance_attribute_slot`
  says it is computed once.
- **Everything goes through the concordance.** A new record is posted on the book and the audit taught to read it. Do
  not remove or loosen an audit finding to get past it (O10, O14, O16, O18 are audit findings).
- **Fix the identity, not the intermediary.** No repair pass, tolerance, name match or positional guess.
- **Observe; do not patch to find out.** Trap the writer from a scratch script before editing.
- **Compiles.** Small callables, one at a time, seconds long. Stop at two minutes and report a suspect loop. The named
  test files take 90 to 140 s each: run single tests where you can, one file at a time, never the suite, the corpus or
  the fuzzer.
- **Never the interpreter lane.** Parity is against CPython running the same source.
- **Python:** the system `python` (3.11, has `llvmlite`), not `turing/.venv`.
- **Value numbers are not stable.** Never write one into a test (that is how one older bytes test broke).
- **Git:** every command in a checkout needs `-c safe.directory=<folder>`. Commit on your branch; do not push; do not
  merge.
- **Disk and drives:** C: is short (about 3 GB free per the brief; not re-measured). `mini_parity.py` builds into a new
  temporary folder each run. No logs in a repository root. A copy to `F:` is in progress; do not use copied checkout
  folders.
- **Leave alone** `C:/Users/alber/.codex/worktrees/native-ray-cross-diagnostic/turing`.
- **Hazards log:** write your own file in `docs/hazards/` with `python tools/hazards_log.py new`; do not prepend to
  `TEST_BASELINE_AND_HAZARDS.md`.

## 10. What your next report must contain

1. The branch, every commit hash with one line each, and the folder you worked in.
2. Baseline results at `618cfe89a` before any edit: each test file or test, the command, passed and failed counts.
3. For each of O1 to O23: closed or not. If closed, the commit, the test name, its command and result, and whether the
   case was built and compared with CPython (how many inputs, how many mismatches). If not, the file, function and
   exact message where it stops now, and what is needed.
4. The route you used for dataclass state, by file and function, and whether it is the one in section 3.
5. The result of every pinned refusal test, unedited, and each conflict.
6. For `freight_lift_control.step`: the furthest stop reached, with time and message.
7. For O20 and O21: what was measured and where the time goes.
8. Which `mini.py` cases now pass `mini_parity.py`, and which cases you added to tests.
9. Each message sent to the rows session.
10. Questions still open for the owner, one sentence each.
11. Each statement marked with one of: committed, test passed, running on the public site, actually played, or not
    checked.

## 11. The owner's answers, 2026-12-24 evening (these override section 8 where they differ)

The owner answered the gathered questions with "all your picks" (the main session's recommendations), with one
exception about the soil banks. For this task that means:

- Start this session: **yes**.
- The bytes-as-words route through identity-table entries: **yes**.
- The test that pins the dataclass refusal: it **may be replaced by tests of the new behaviour, after the owner has seen the conflict**. So: add the new tests beside it, show the main session exactly which assertions conflict, and change the pinned test only after that is acknowledged.
- You may edit `src/common/tensors/topological_reducer.py` on your branch (main session's assignment, read-first section 9).

Do not ask any of these again. A question that is still listed as unanswered stays open.
