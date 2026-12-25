# Retiring pointer edges in Nodus: a plan

Written 2026-12-17 against nodus `nogodsnomasters` @ `14428cf`. Read-only study: no
source was changed, nothing was built. Line numbers are from that commit. Claims marked
**to confirm** were read in the code but not exercised by a test.

## Why this matters

Every Nodus FIFO slot is meant to hold a fixed-size, typed, self-describing value. That
property makes the canvas reconfigurable while it runs: capacity, storage backend,
threading mode and wiring can all change because the FIFO never has to understand what
it carries. Scalar edges meet that rule by value. Tensor edges meet it by carrying an
`AbstractTensorHandle`, a 64-bit id into the process arena, whose lifetime the mint
rows and the wheel's overwritten-handle capture already manage.

Pointer edges are the exception. In "pointer mode" a FIFO slot holds the bits of a raw
host address. The FIFO cannot say what kind of object it points to, who owns it, how
long it lives, or whether a second reader may touch it. So pointer edges cannot be
saved, replayed, sent over the link, rehomed on a device backend, or safely read by
more than one reader. They are also where the defects listed below live. Retiring them
makes every FIFO in Nodus either a primitive by value or an integer token into an
arena. That is the "token enough" state.

## What exists today

Three kinds of raw pointer travel on edges, and two host-side tables hold the objects
they point at.

**1. `EventPayload` pointers (canvas actions).** `canvas_abi.h:25` declares
`EventPayload { void* pending; int src_module; int frame_idx; }`. There are two producers:

- The action emitter (`canvas_abi_actions_edges.inl:368-398`) runs on the input thread
  when a mouse/scroll/text/tensor action fires on a bound module port. It `new`s a copy
  of the `PendingAction`, `new`s an `EventPayload` around it, and calls
  `gp_edge_publish_ptr` into the binding's root-table edge.
- An Output row on a module frame contact (`thread_manager.cpp:1738-1771`) publishes
  whatever pointer the module's frame slot holds. It first tries an in-backend transfer
  from the slot as a `RawStackFrame*`. If that fails it `new`s an `EventPayload` around
  the slot pointer and publishes that.

There are three consumers, all in `thread_manager.cpp`:

- The legacy pointer-mode Input row (`1156-1195`) takes `TEXT_RENDER` and
  `TENSOR_ALLOC` actions. It puts the `PendingAction*` into the module's receive frame
  slot and stashes it in `managed_event_payloads`; any other action it invokes and
  frees.
- `MouseListener` (`1358-1400`) consumes only when `unread > 0`.
- The root-module pre-pass (`1938-1956`) invokes and frees pending actions that reach
  the canvas toolbar edges.

**2. `BoxedSample` pointers (BYREF edges).** When an edge's subgroup flags include
`EDGE_SUBGROUP_BYREF` (bit 8, `table_abi_primitives.inl:38`), or a subgroup colour is
mapped to it, the edge "by reference" mode starts:

- Publish `malloc`s a `[BoxedSample][bytes]` block and pushes its address
  (`table_abi_edge_io.inl:569-583`, `751-767`).
- Consume peeks at the pointer, checks a magic word, copies the bytes out and frees the
  block (`table_abi_edge_io.inl:995-1030`, `1100-1110`, `1129-1150`).

`fifo_effective_byref` (`table_abi_edge_io.inl:13-18`) turns the same mode on whenever
the FIFO's attached backend advertises `GP_MEM_CAP_BYREF_SAFE`, and the host CPU
backend does advertise it (`mem_backend_host.cpp:776`). *(Correction to what I told you
earlier: that capability is consulted. It is not unused.)*

**3. Backend-handle pointers (meta-edge snapshot export).**
`meta_edge_snapshot_wrapper.cpp:134-143` allocates a filesystem-backend buffer per
snapshot chunk and publishes the `gp_mem_backend_handle_t` as an opaque pointer.

**Host-side tables the pointers lead into.**

- Each module's frame slots, `module_frame_links[m].ptrs[row][led]`, are untyped
  `void*` cells.
- `managed_event_payloads` (`graph_runtime.h:69`) is an `unordered_map<uint64, void*>`
  keyed by module and LED. A stashed object waits there for a tool to pop and free it.

Neither table records what kind of object a cell holds.

**What the FIFO provides for this.** `EdgeTensorFifo` has `push_ptr`, `pop_ptr`,
`peek_ptr` and a blocking pop. They write `sizeof(void*)` bytes into the slot. Binding
an edge with BYREF flags grows the stride to fit a pointer
(`table_abi_pending_ops.inl:351-366`).

No Python, tool or test in the tracked tree calls the pointer APIs: every caller is in
the C++ files named above. That makes removing them a contained change.

## Defects that come from the pointers being untyped

All of these were found while reading for this plan. Each is an instance of the same
cause: a reader has to guess what a pointer is.

1. **Validation is a guess.** `is_valid_event_payload_ptr` (`thread_manager.cpp:165`)
   checks only that the address is not null, not all-ones, and is aligned. Anything
   else is trusted and dereferenced.

2. **BYREF consumers dereference foreign pointers to find out what they are.** To tell
   a box from an `EventPayload`, the consumer reads the first four bytes behind any
   pointer it peeks and compares them with `BOXED_SAMPLE_MAGIC`. On an `EventPayload`
   those bytes are the low half of another pointer. A collision is unlikely but
   possible, and the read itself assumes the memory is still live.

3. **The `PendingAction` layout is redeclared, and one copy is wrong (to confirm).**
   - The real struct (`canvas_abi_context.inl:140`) is: `action_id`, `hit`,
     **`aux_uid` (uint64)**, `dx`, `dy`, `button`, `scroll`, the masks, `device_id`.
   - `MouseListener` declares its own `LocalPendingAction` (`thread_manager.cpp:1367`)
     without `aux_uid`. Every field after `hit` is therefore read from the wrong offset:
     `dx`/`dy` come out of `aux_uid`'s bytes, and `button`/`scroll`/the masks are shifted.
   - If this reading is right, mouse deltas, buttons and scroll delivered through bound
     ports are wrong today. A single test would show it.

4. **One frame slot, two types (to confirm).**
   - For `TENSOR_ALLOC`, the event path puts the `PendingAction*` into the module's
     receive frame slot and stashes it (`1178-1186`).
   - The `TensorAllocator` row reads the same slot as a `RawStackFrame*`
     (`1496-1503`), pops "handles" from it, and finally destroys the stashed payload
     with `raw_stack_destroy_frame` (`1594-1603`).
   - Unless another producer replaces the slot with a real `RawStackFrame` first (I
     found none), this treats a `PendingAction` as a stack frame and frees it the wrong
     way.

5. **Dropped pointers leak.** When a pointer edge refuses a push (full ring), the
   producer's `new`ed `EventPayload` and `PendingAction` are never freed: the emitter
   ignores the return value (`canvas_abi_actions_edges.inl:392`). When a wheel edge
   (`top_k > 0`) overwrites unread pointer slots, nothing captures them. The
   overwritten-capture (`edge_tensor_fifo.h:845`) runs only on 8-byte tensor-typed edges.
   The same applies to `BoxedSample` blocks.

6. **Readers have no ownership rule.** A FIFO allows up to 64 readers. With a pointer
   edge, the first consumer deletes the object and any other reader then holds a
   dangling address. Today this works only because each pointer edge happens to have
   one reader, and nothing enforces that.

7. **Attaching a host backend changes the edge's semantics.** Because the CPU backend
   advertises `BYREF_SAFE`, attaching one to an edge would switch it to
   `malloc`-per-sample boxing with no flag set by anyone. Today only Vulkan backends
   are attached to edges (`contract_port_canvas.cpp:283`,
   `nodus_headless_abi.cpp:180,231`). I did not check whether the Vulkan backend
   advertises `BYREF_SAFE`.

8. **The FIFO's value features run on address bits.** `delta_mode` compares raw slot
   bytes, and `dirty_mask` and `last_sample` record them. On a pointer edge that means
   they compare addresses, not contents.

## The target

Every slot that holds an address today will instead hold one of two things.

**A value**, when the payload is small and fixed-size. A canvas event is a plain record
of about 60 bytes. It belongs in the slot itself as a registered value type (one
`ValueTypeRegistry` entry, stride equal to the record size). Then there is no
allocation, no lifetime, no ownership question and no leak on drop, and any number of
readers each get their own copy. This is the KPN-clean answer, and it uses only what
the FIFO already does: fixed-stride typed slots.

**An arena token**, when the payload is variable-size or large. That covers BYREF
samples, snapshot chunks, and anything a `RawStackFrame` held:

- The slot holds an `AbstractTensorHandle` (`uint64`) and the bytes live in the
  process arena.
- Allocation goes through the mint.
- Drops are caught by the existing overwritten-handle capture and returned through
  the table's Returns row, exactly as tensor edges work now.

This needs no new mechanism. The exec row already carries byte spans as rank-1 U8
tensor handles, so that is the precedent.

After both changes, no FIFO slot anywhere in Nodus holds an address. The pointer APIs,
`EventPayload`, `BoxedSample`, `is_valid_event_payload_ptr` and the local struct
redeclarations can all be deleted.

## The steps

Each phase can land on its own and leaves the canvas working. Every phase needs a
build, so each one waits for your approval. The work goes through a SpeakToMe checkout
(one branch for the whole line), not an ad-hoc worktree.

### Phase 0: pin the behaviour and expose the defects

Before changing anything, add native tests that drive the real ABI
(`gp_canvas_*` action emit → root edge → `thread_manager` tick) and assert on:

- the `dx`/`dy`/`button`/`scroll` a `MouseListener` row receives for a known action;
- what `TensorAllocator` finds in its frame slot after a `TENSOR_ALLOC` event;
- allocation balance when a pointer edge refuses and when a wheel overwrites;
- a two-reader pointer edge.

These are the four "to confirm" items above. The tests will fail where the defects are
real, and become the acceptance tests for the later phases. No production code changes.

### Phase 1: one declaration of the event record

Move the event's layout into a single header: the fields of today's `PendingAction`
plus the `src_module` and `frame_idx` that `EventPayload` adds.

- Add `static_assert`s on size and offsets.
- Register it once as a value type, for example `canvas_event`.
- Make every reader include that header. `MinimalPending` and `LocalPendingAction` are
  deleted.

Doing this alone fixes defect 3 while the transport is still pointers. It follows the
rule "fix identities, not intermediaries": the record gets one name and one layout, and
nobody redeclares it.

### Phase 2: events travel by value

- **Binding.** When an action is bound to a module port
  (`gp_canvas_bind_action_enum_to_module_port`), configure that root edge with the
  `canvas_event` type and its stride. The edge contract then states what it carries.
- **Producing.** The emitter fills a record on its stack and `push`es it. Nothing is
  allocated. A refused push is counted in the FIFO's existing `refused_pushes`, with
  nothing to leak.
- **Consuming.** The three consumers pop records. The root pre-pass and the legacy
  Input row invoke the action from the record. `MouseListener` reads the fields
  directly.
- **The pending-action invoker.** `gp_canvas_invoke_pending_action` takes the record
  by value or by const reference, not a heap pointer. `gp_canvas_free_pending_action`
  disappears from these paths.

**`TEXT_RENDER` and `TENSOR_ALLOC` replace the stash.** Today these park the
`PendingAction*` in the frame slot and in `managed_event_payloads` for a later tool to
pick up. With records, the event goes to the receiving module the way every other
input does:

- The Input row pushes the record's fields (or the record as one typed stack item)
  onto the module's stack.
- The tool row that needs it pops it.

`managed_event_payloads` then has no users for events. This is also where defect 4 is
resolved: what `TensorAllocator` operates on must be stated as a stack argument or a
tensor handle, not found by reinterpreting a slot. The phase 0 test decides which
behaviour was intended. If it is not clear, I ask you before writing it.

### Phase 3: frame-contact Output rows publish values or handles only

The Output row's frame-contact branch (`thread_manager.cpp:1738-1771`) keeps its
in-backend transfer, `gp_table_edge_publish_from_frame`, which already moves typed
values and tensor handles. The `EventPayload` fallback is removed. If the transfer
cannot happen, the row publishes nothing and the refusal is counted. Since the frame
slot no longer receives event pointers after phase 2, the slot can only hold a
`RawStackFrame`. Phase 6 makes that a declared fact rather than an assumption.

### Phase 4: BYREF means "carries an arena token"

Redefine the BYREF mode on the same flag bit and the same subgroup-colour mapping. Both
are saved in the canvas file's EDGE records and can be toggled live with
`gp_table_set_subgroup_color_mapping`, so the "switch modes at any time" property
comes for free.

- **Publishing.** A BYREF edge's slots are 8-byte `abstract_tensor_handle` slots. A
  publish takes a blank tensor of the sample's size from the canvas mint (or creates
  one when no mint is wired), writes the sample into its arena region, and pushes the
  handle.
- **Consuming.** A consumer maps the region, copies or uses the bytes in place, and
  hands the handle back on its Returns row.
- **Drops.** Wheel overwrites are captured by the existing overwritten path, because
  the slot is now a tensor-typed 8-byte slot.
- **What disappears.** The `malloc`ed box, the magic peek and its foreign dereference
  (defect 2) are all gone.

**Value features on BYREF edges.** `delta_mode`, sparse delta, `order_mode`,
`dirty_mask` and `last_sample` would operate on handle ids. Configuring any of them on a
BYREF edge should be refused at configuration time, with a counted reason, rather than
quietly computing on ids. Dereferencing inside the FIFO to support them would put arena
reads in the push path and is not worth it for a comparison mode.

**Host backend.** `fifo_effective_byref` stops treating "the backend advertises
`BYREF_SAFE`" as "this edge is BYREF". BYREF becomes only what the edge's flags say.
That closes defect 7. `BYREF_SAFE` remains a statement about the backend (it can hold a
handle-sized slot), not a mode switch.

### Phase 5: snapshot chunks as tokens

The meta-edge snapshot export (`meta_edge_snapshot_wrapper.cpp:134-143`) publishes one
handle per chunk instead of a backend-handle address. Two options:

- a tensor handle in the arena; or
- if the chunk must stay on the filesystem backend, an id from a table of
  filesystem-backend buffers that the snapshot code owns.

The arena path is the default unless the snapshot is deliberately meant to land on
disk. The `"./.fs_snapshot"` root suggests it is, so this is a question for you before
phase 5.

### Phase 6: delete the pointer surface and type the frame slots

Remove:

- `push_ptr`, `pop_ptr`, `peek_ptr` and the blocking pointer pop from
  `EdgeTensorFifo`;
- `gp_table_edge_publish_ptr` and `consume_ptr` (with their `_many` and `gp_edge_*`
  wrappers);
- `BoxedSample`;
- `EventPayload` and `is_valid_event_payload_ptr`;
- the stride-for-pointer growth in `table_abi_pending_ops.inl`;
- the `managed_event_payloads` map, if phase 2 left it without users.

Then change the module frame slot cells from `void*` to a declared kind plus an id. The
kinds are: empty, stack frame, tensor handle. This is the last place where Nodus guesses
the type behind an address. It is a canvas-side table, not an edge, but it is the same
defect, and leaving it would let a pointer find its way back onto an edge.

### Phase 7: the measurement you asked for

With phases 2-4 in place, a scalar or wide edge can be flipped between by-value and
BYREF (arena token) on the running canvas with its subgroup colour. The FIFO's existing
counters (`refused_pushes`, `dropped_pushes`) and tick timing give the comparison. Run
it on a real canvas with a mix of wide and narrow edges:

- I expect by-value to win for scalars.
- Tokens should win for wide payloads only when readers use the region in place rather
  than copying it out.

The numbers decide, not the expectation.

## What does not change

- **The canvas file format.** EDGE records already save the subgroup flags, and
  nothing persisted a pointer.
- **Tensor edges.** They already carry handles.
- **The link and GPU edges.** These never carried pointers. The link sends bytes, and
  device FIFOs hold data on the device. A BYREF edge that crosses the link or the GPU
  boundary is the one new case. It must be resolved to bytes at that boundary, and the
  edge contract should refuse BYREF on a link or device edge until that resolution is
  written.

## Decisions that are yours

1. **The tensor-alloc slot (defect 4).** Is the frame slot meant to hold a
   `RawStackFrame`, which some producer I did not find should put there, or is
   `TENSOR_ALLOC` meant to carry its request in the event? This decides phase 2's
   handling of that action.
2. **Whether snapshot chunks are meant to live on the filesystem backend or in the
   arena** (phase 5).
3. **Refusing value features on BYREF edges** (phase 4), as opposed to dereferencing to
   support them.
4. **Build approval** for each phase, and whether the line goes through one checkout
   branch or one per phase.
