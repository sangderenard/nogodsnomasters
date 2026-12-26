# Kits, cloning and buds: the owner's decisions, in their words

Copied 2026-12-25 from the Claude session's memory notes, which no repository holds. Names in `backquotes` like `project-...` are other notes
of that folder (`00-coordinator.md`, "My memory folder"). "Not a work order" means just that.

Owner's words, 2026-12-23 night, while kits were being made to work on the running house (Nodus, base level only, see `feedback-link-is-base-level-nodus`):

- **Two kinds of cloning.** "the existing spheres are good for cloning into space" (a whole instance copied as a new process: `nodus_headless_copy_instance`, drawn as a shell budding off the sphere). Cloning **into a Nodus location** (an instance that already runs, e.g. Oracle) is the other: "the common connection gets the signal from the home canvas to clear its canvas, then through that main connection the root is grown into the remote server up until all the api connections for the entire original source to have budded every kit, then every api hooks into the grown root". "that growing from roots and connecting to kits budding is for cloning into a nodus location".
- **Wires from the common ancestor are roots already.** "be careful they already are roots relatively because they come directly from an ancestor common to both". Implemented so: a wire between nested canvases keeps its own FIFO; at hand-over the root's link table shares that FIFO, and neither table at the wire's ends is touched (kits.inl `wire_to_root`). Do not add canvas ports or new cables for them.
- **Canvas kits, two forms, one contract option, timed against each other before a default:** "nodus can fuse canvases, all the problems we have can be shifted to the right ports"; "not all ports are the same ... to not have a canvas to canvas port may be seriously worse if it's replaced with canvas frame to table ports which run on different schedules, we'll have to test our implementations against their alternatives and then end up recognizing when to keep all configuration options as a contract"; "make sure fusing handles cross nested fifo".
- **Byte cables across a link:** "if there isn't already a packager you can just call a byte string a tensor" (checked: no general cable packager exists; `stack_pack` is the ring's; U8 tensors already cross links).
- **Stateful and non-stateful clones (a thought, not a work order):** "they will become divergent from anything non deterministic inside them ... they would have to be synchronized for a moment, and compared at the same frames. there could be some synch error that defines a key frame period. things like neural network learning may want special hooks to combine influences in key frames instead of using deterministic copies". Today a kit's state is what its rows held when it was planted; nothing compares or re-synchronizes.
- Node masks over A ∪ B ∪ N with a coordinator (quiet nodes on in one graph only; "double up hard work and split up light work") and a shadow GNN deciding are direction, see `project-shadow-gnn-load-balancing`.

**Why:** these are the owner's design decisions for the link/kit work; a later session must not re-derive or contradict them.
**How to apply:** build on kits (`src/headless/nodus_headless_kits.inl`, `include/kit_records.h`) and the copy (`nodus_headless_copy.inl`); keep both forms selectable; record what each step reached (committed / tested / on the live house / played).

**FIFO state can be captured and restored (owner, 2026-12-23, said while kits were being built):** "there are file dumping fifo made to handle state recovery, it's possible it might be useful for this situation or others". Found in Nodus: `gp_table_edge_transaction_snapshot_size/fill/restore` (a quiescent checkpoint of one FIFO with its writer and every reader's place), `gp_table_edge_serialize_snapshot`, `gp_meta_edge_snapshot_capture_to_edge` (sends a FIFO's snapshot in chunks through another FIFO), and file-backed FIFO storage on `EdgeTensorFifo`.
**How to apply:** when a kit or copy has to carry what is waiting on its cables (instead of holding supply back until it drains), use these, not a new capture format. My reading, not yet built: a paused carried kit is quiescent, so its inner cables could be captured at hand-over and sent through the planter. Tensor cables hold handles, so their tensors' bytes would have to go with them.

**Two FIFO facts that cost time (2026-12-23):** a FIFO keeps its first writer and refuses any other (`gp_table_edge_release_writer` hands the writing end on); a joined wire's stored cable positions go stale when another cable of that table is removed (look the cable up by key: `joined_edge`). A new reader starts after what is waiting; `gp_table_edge_pass_reader` hands a reader's place on instead.

**Flow rows in a fused table (owner, 2026-12-23):** when I said fusing refuses flow rows (power_latch, flow_break, flow_if, flow_end, flow_loop open nearly every house board), the owner answered: "flow rows that's not the hardest we have those operators lowered to c in the turing compiler". **How to apply:** for the fused form of a whole board or canvas, take the control flow from Turing's existing C lowering of those operators; do not write a second version in `fuse_source.h`. Not yet located or built.

**Shell for a wholly fused canvas (owner's idea, 2026-12-23, not a work order):** a durable-looking shell around the outside that copies the inner geometry's form; the inner geometry shrinks and lies dormant, "representing that it can take back over at any time or be edited and relowered at any time". Draw it only when a whole canvas really is fused.

**Drawing for a wholly compiled canvas (owner, 2026-12-23, replaces their earlier shell idea):** every table sits on its
ring, so a root-to-leaves compiled version is drawn as a gold copy of every leaf, each linked to its original, giving
the cell the look of a bilayer. Animations and drawing come after the workings work (their words: "we're going to work
on animations and things after the workings work"). Draw only what really exists.

**Flow rows in a fused board (owner, 2026-12-23):** the flow operators are lowered to C in the Turing compiler: "we
should be able to use that or copy it". Do not write a second version.

**Owner, 2026-12-24 (later than the bilayer note above, and it supersedes it):** a wholly compiled canvas has no
leaves and no API of its own ("if the whole thing was compiled there's just the whole thing"), so gold copies of the
leaves would mislead. They floated "making a spore" or "encasidating"; my reading: draw it as one closed gold body, with
ports only if shell faculty edges are shown. Not decided by the owner; ask before drawing it.

**Owner, 2026-12-24, on kits as machinery:** "kitting should be some kind of machine eventually, budding, all the stuff
we've been working on, if it had rows, it probably wouldn't be a bad thing, feel it out". And: "do not make the kit a
blocking process put it on a free table" (done: row `nodus.kit.pack`). **How to apply:** when touching the kit code
that still lives inside the Nodus core (hand-over, fuse planner, group finder, instance copy), prefer moving the work
into rows and table objects.

**Owner, 2026-12-24, what comes after a whole clone lands:** "cooperative toggling of rows, we'd just get the topology
and then likely shut down the whole area", with the end goal "shutting off all quiet tables on the local and letting
them run in their relative silence on oracle, leaving the local server on only runtime active pieces". Capacity:
"capacity based contracts that become compensated parts or dead portions of the graph".

**Owner, 2026-12-24, how the kit drawing should go (queued for the animation pass, after the workings):**
- Not one bud for the whole House. "every single independent group of code should make a bud, we want to grow out from
  the center of the nodus link, the roots, and then attach the mid-root to mid-root from buds all over the sphere that
  all connect to the remote then detach and drift off from the source signifying they were delivered and connected."
- Finish: "make the budding detach and the whole thing fade away", or their original intention: "the trunk would reach to
  the center of the remote place and be the actual root to the actual leaves that were duplicated to show the budding".
  Either way it must show "it is no longer building/holding that scaffolding"; but "if it is to be saved - retained on
  either side, it should remain as long as it is held that way".
- They liked the count-driven bud as it is ("this is what I wanted yes") and is willing to keep looking at it meanwhile.

**Clear (built 2026-12-24, Nodus 9eeeb36):** gateway `{"do":"clear"}` / `nodus_headless_hand_kit` hand = 5 on a lifted kit
takes its table out of the other instance's canvas. Only a canvas's LAST table can be taken out
(`nodus_headless_remove_last_module`): a table's index is part of its rows' and readers' keys.

**Owner, 2026-12-25 late evening, an idea (not a work order), the service bud:** "suggest the entity thing might have been superceded by our actual machines, kits are great, kits are a great system, so too are buds, we might could use a rundown on the differences, because if buds were allowed to disconnect from their home they'd be doing a kit-like behavior and be able to hook back in whenever the home comes back online, this would allow non durable vital or backup services to be installed on the domain and user protected nodus system outside the house but give a real and simple api bridge that stays live and does it's work for the home, not on the installed in root - or rather at the root, because of that, subtle subtle differences". **Kits and buds are two things (owner's correction the same evening):** "can't a kit get fully installed from the root, while a bud shows a unique personal connection, that is already the difference". The kit is what is delivered over the shared link and laid whole; the bud is the group's own connection, one link per cable. They share one record in kit_records.h and a drawing comment says "A bud is a kit": do not repeat that as a definition. The nearest existing piece to the service bud is a kit handed over to stay (hand = 3), which still comes home when home is loaded again. The rundown is in engine_toy/bulletin/crossover-to-codex-2026-12-25/grounds-power-dyno.md. See `project-one-map-text-objects-rack-photos`.
