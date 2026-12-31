"""Machine Sim Tensor-to-Text Driver plugged into a Neural Network Machine.

Follows ``NODUS_MACHINE_SIM_NO_MAGIC_CODE.md`` and ``MACHINES_ON_NODUS.md``:
  * **Machine 1 — ``ascii-text-driver`` (2U rack machine):**
    Strictly a driver kernel + text-output shader board. Holds NO neural network
    weights. Accepts incoming image/feature tensors on ``tensor_in`` and any new
    charset/dataset on ``dataset_in``, wires patch tensors over LC-simplex fiber
    (``nn_sample_out`` / ``nn_train_out``) and BNC mode control (``nn_learn_out``)
    into the Neural Network Machine, receives glyph logits back on ``nn_pred_in``,
    and dumps decoded glyph indices to the text-output shader (``stream_atlas.frag``
    + UTF-8 terminal stream) on ``text_out``.
  * **Machine 2 — ``nn-training-carrier`` (reused directly from ``learning_rack.py``):**
    The existing 7U Neural Network Machine with removable ``FORWARD``, ``BACKWARD``,
    ``LOSS CARD``, and ``OPTIMIZER`` cards, running the pure-Python ``AbstractTensor``
    ASCII network (original ``ascii_diff/compiled_score.py`` source).
  * **Machine 3 — ``nn-dataset`` (reused from ``learning_rack.py``):**
    Delivers any new training set (folder/ZIP or rasterized charset) over
    ``batches -> dataset_in``.
  * **Verified wiring:** ``pcb.plan(ascii_text_pcb_bench())`` checks every pin,
    internal PCB trace, inter-machine cable, and ``EdgeTensorFifo`` contract.
  * **Meowdoku graph & text-play join:** emits the exact instance-joining spec
    compatible with ``own_nodus_graph.py``, ``own_nodus_play.py``, and
    ``run-signal-cabinet.ps1``.
"""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import numpy as np

import connector_bin
import crt_bench
import lab_instrument as lab
import learning_rack
import panel_adjusters
import pcb
import print_labels
import synth_rack_parts as rack
from room_parts import _box

import ascii_text_nn as atnn

DRIVER_IDENTITY = "ascii-text-driver"
RACK_IDENTITY = "ascii-text-nn-rack"
DEPTH = learning_rack.DEPTH
TENSORS = pcb.TENSOR_HANDLE
F64 = learning_rack.F64
BIT = learning_rack.BIT


def ascii_text_driver_board() -> pcb.Machine:
    """PCB design for ``ascii-text-driver``: driver kernel wired by PCB trace to text shader."""
    driver_pins = (
        pcb.Pin("tensor_in", "in", TENSORS),
        pcb.Pin("dataset_in", "in", TENSORS),
        pcb.Pin("nn_pred_in", "in", TENSORS),
        pcb.Pin("nn_sample_out", "out", TENSORS),
        pcb.Pin("nn_train_out", "out", TENSORS),
        pcb.Pin("nn_learn_out", "out", F64),
        pcb.Pin("glyph_ids", "out", TENSORS),
        pcb.Pin("mode_train", "state", BIT),
        pcb.Pin("columns", "state", F64),
        pcb.Pin("step_trigger", "in", BIT),
    )
    shader_pins = (
        pcb.Pin("glyph_ids", "in", TENSORS),
        pcb.Pin("text_out", "out", TENSORS),
    )
    driver_chip = pcb.Chip(
        "driver", "nodus", driver_pins,
        source="ascii_text_machine.driver_kernel",
        settings={
            "xtal": True,
            "clock": "16 MHz",
            "shader": "src/rendering/ascii_diff/stream_atlas.frag",
            "cell": [5, 8],
        },
    )
    shader_chip = pcb.Chip(
        "text_shader", "nodus", shader_pins,
        source="ascii_text_machine.text_shader_stage",
        settings={"vertex": "stream.vert", "fragment": "stream_atlas.frag"},
    )
    internal_trace = pcb.Trace("driver.glyph_ids", ("text_shader.glyph_ids",))

    connectors = [
        pcb.Connector("tensor_in", "driver.tensor_in", kind="lc-simplex"),
        pcb.Connector("dataset_in", "driver.dataset_in", kind="lc-simplex"),
        pcb.Connector("nn_sample_out", "driver.nn_sample_out", kind="lc-simplex"),
        pcb.Connector("nn_train_out", "driver.nn_train_out", kind="lc-simplex"),
        pcb.Connector("nn_pred_in", "driver.nn_pred_in", kind="lc-simplex"),
        pcb.Connector("text_out", "text_shader.text_out", kind="lc-simplex"),
        pcb.Connector("nn_learn_out", "driver.nn_learn_out", kind="bnc"),
        pcb.Connector("mode_train", "driver.mode_train", kind="panel-control"),
        pcb.Connector("columns", "driver.columns", kind="panel-control"),
        pcb.Connector("step_trigger", "driver.step_trigger", kind="panel-control"),
    ]
    return pcb.Machine(
        DRIVER_IDENTITY,
        [pcb.Board("main", [driver_chip, shader_chip], traces=[internal_trace])],
        connectors,
    )


def ascii_text_driver_unit():
    """Physical 2U Machine Sim chassis for ``ascii-text-driver`` with real rear jacks & front controls."""
    design = ascii_text_driver_board()
    mesh, (_, y), face = rack.rack_chassis(
        design.name, "ASCII TEXT DRIVER", "TENSOR -> WIRED NN -> TEXT SHADER",
        units=2, depth=DEPTH, rated_w=10,
    )
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.title", "ASCII TEXT DRIVER", (-.171, y + .018, face + .001),
        (1, 0, 0), (0, 0, 1), .0055, ink="pad-white",
    ))
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.desc", "DRIVER KERNEL + STREAM_ATLAS SHADER", (-.171, y + .006, face + .001),
        (1, 0, 0), (0, 0, 1), .0036, ink="pad-white",
    ))

    # Rear LC-simplex optical jacks matching every tensor connector on the PCB.
    lc_ports = [port for port in design.connectors if port.kind == "lc-simplex"]
    for k, port in enumerate(lc_ports):
        parts = connector_bin.lc_adapter(
            f"{mesh.identity}.{port.name}", (-.165 + .052 * k, y, -DEPTH),
            (0, 0, -1), (0, 1, 0), duplex=False, caps=False,
        )
        port.part = parts[1].identity
        mesh.parts.extend(parts)

    # Rear BNC output jack driving the NN carrier's LEARN input.
    bnc_port = next(port for port in design.connectors if port.kind == "bnc")
    jack = rack.rear_row(mesh.identity, [(bnc_port.name, "NN LEARN", bnc_port.name, "out")],
                         y, DEPTH, left=.155, host=mesh)[0]
    bnc_port.part = jack.identity
    mesh.parts.append(jack)

    # Front-panel controls explicitly bound to PCB panel-control connectors.
    control_ports = {item.name: item for item in design.connectors if item.kind == "panel-control"}
    dip_parts = panel_adjusters.recessed_dip(
        f"{mesh.identity}.mode_train", (-.125, y - .014, face), (0, 0, 1),
        column="mode_train", label="TRAIN MODE", bits=(0,),
    )
    control_ports["mode_train"].part = dip_parts[0].identity
    mesh.parts.extend(dip_parts)
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.mode_label", "TRAIN", (-.100, y - .014, face + .001),
        (1, 0, 0), (0, 0, 1), .004, ink="pad-white",
    ))

    trim_parts = panel_adjusters.recessed_trimmer(
        f"{mesh.identity}.columns", (-.020, y - .014, face), (0, 0, 1),
        column="columns", label="COLUMNS", setting=(60.0 - 24.0) / (120.0 - 24.0),
        minimum=24.0, maximum=120.0,
    )
    control_ports["columns"].part = trim_parts[0].identity
    mesh.parts.extend(trim_parts)
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.columns_label", "COLS (60)", (.005, y - .014, face + .001),
        (1, 0, 0), (0, 0, 1), .004, ink="pad-white",
    ))

    step_btn = lab.push_button(
        mesh.identity, "step", .125, y - .014, face,
        {"setting": "step_trigger", "law_column": "step_trigger",
         "control_role": "button", "control_label": "STEP"},
    )
    control_ports["step_trigger"].part = step_btn.identity
    mesh.parts.append(step_btn)
    mesh.parts.append(print_labels.decal(
        f"{mesh.identity}.step_label", "STEP", (.145, y - .014, face + .001),
        (1, 0, 0), (0, 0, 1), .004, ink="pad-white",
    ))

    # Lay out the real PCB through the Fabricator's procedural board layout (no hand-boxed FR4 slab).
    import board_from_pcb
    import board_layout

    layout = board_from_pcb.lay_out(design, "main")
    fab_files = board_layout.fabrication_files(layout)
    revision = board_layout.fabrication_key(fab_files)
    bw, bh = layout.design.width * 0.001, layout.design.height * 0.001
    board_parts = board_layout.board_mesh(
        layout, f"{mesh.identity}.main",
        (-0.5 * bw, 0.012, -0.5 * DEPTH - 0.5 * bh),
        (1.0, 0.0, 0.0), (0.0, 0.0, 1.0),
    )
    board_parts[0].attributes.update(
        role="circuit-board",
        pcb_machine=asdict(design),
        ascii_text_driver=True,
        fab_revision=revision,
    )
    mesh.parts.extend(board_parts)
    return mesh


def order_driver_board(server):
    """Order the routed ``ascii-text-driver`` PCB from the House Fabricator (mirrors ``learning_rack.order_carrier``)."""
    import board_from_pcb

    design = ascii_text_driver_board()
    layout = board_from_pcb.lay_out(design, "main")
    return server.fabricate(layout), design, layout


def installed_nn_carrier_unit(
    design: pcb.Machine,
    layouts: dict,
    workpieces: dict,
    *,
    title: str = "ASCII NN ENGINE",
    detail: str = "CONV-POOL-TRANSFORMER / INSTALLED",
):
    """Build the physical 7U ``nn-training-carrier`` chassis from the Fabricator's real
    ``Workpiece`` boards with all 4 fabricated daughter cards seated in their sockets."""
    from fab_process import workpiece_mesh

    mesh, (_, y), face = rack.rack_chassis(
        design.name, title, detail, units=7, depth=DEPTH, rated_w=18,
    )
    learning_rack._legend(mesh, "title", title, (-.171, y + .034, face + .001), .006)
    learning_rack._legend(mesh, "description", detail, (-.171, y - .034, face + .001))

    sockets = [port for port in design.connectors if port.kind == "lc-simplex"]
    for k, port in enumerate(sockets):
        parts = connector_bin.lc_adapter(
            f"{mesh.identity}.{port.name}", (-.143 + .044 * k, y, -DEPTH),
            (0, 0, -1), (0, 1, 0), duplex=False, caps=False,
        )
        port.part = parts[1].identity
        mesh.parts.extend(parts)
    for port in design.connectors:
        if port.kind == "bnc":
            jack = rack.rear_row(
                mesh.identity, [(port.name, "LEARN", port.name, "in")],
                y, DEPTH, left=.073, host=mesh,
            )[0]
            port.part = jack.identity
            mesh.parts.append(jack)

    # Seat all 4 real Fabricator-built daughter cards directly into their upper sockets.
    for i, (name, label, _, _) in enumerate(learning_rack.SLOTS):
        x = -.147 + .098 * i
        layout = layouts[name]
        workpiece = workpieces[name]
        w, h = layout.design.width * .001, layout.design.height * .001
        if w > .09 or h > .067:
            raise ValueError(f"{name} card exceeds its socket bay: {w} by {h}")
        mesh.parts.append(_box(
            f"{mesh.identity}.seat_{name}",
            (x - .037, y + .063, face), (x + .037, y + .117, face + .004),
            "black-nylon",
            nn_slot=name, nn_label=label + " socket",
            installed=True, seated_revision=workpiece.fabrication_key,
        ))
        learning_rack._legend(mesh, name + "_label", label, (x - .031, y + .128, face + .001))
        card_parts = workpiece_mesh(
            layout, workpiece, f"{mesh.identity}.card_{name}",
            (x - w / 2, y + .090 - h / 2, face + .006), (1, 0, 0), (0, 1, 0),
        )
        card_parts[0].attributes.update(
            nn_card=name,
            nn_label=label,
            nn_revision=workpiece.fabrication_key,
            override_card=True,
            installed=True,
        )
        mesh.parts.extend(card_parts)
        learning_rack._legend(mesh, name + "_tray", label + " INSTALLED", (x - .035, y - .137, face + .001))

    mesh.parts.append(_box(
        f"{mesh.identity}.learn", (.142, y - .012, face),
        (.187, y + .012, face + .012), "fr4-laminate", nn_action="learn",
    ))
    learning_rack._legend(mesh, "learn_label", "LEARN", (.148, y, face + .013))

    control_ports = {item.name: item for item in design.connectors if item.kind == "panel-control"}
    for k, (key, ctrl_title, default, low, high) in enumerate(learning_rack.CONTROLS):
        x = -.139 + .061 * k
        parts = panel_adjusters.recessed_trimmer(
            f"{mesh.identity}.{key}", (x, y + .007, face), (0, 0, 1), column=key, label=ctrl_title,
            setting=(default - low) / (high - low), minimum=low, maximum=high,
        )
        control_ports[key].part = parts[0].identity
        mesh.parts.extend(parts)
        learning_rack._legend(mesh, f"{key}_legend", ctrl_title, (x - .011, y + .019, face + .001))
    for key, ctrl_title, x, bits in (("accumulation", "ACCUMULATE", -.115, (0, 0, 0, 0)),
                                     ("clip_enable", "CLIP ENABLE", .061, (0,))):
        parts = panel_adjusters.recessed_dip(
            f"{mesh.identity}.{key}", (x, y - .015, face), (0, 0, 1), column=key, label=ctrl_title, bits=bits,
        )
        control_ports[key].part = parts[0].identity
        mesh.parts.extend(parts)
        learning_rack._legend(mesh, f"{key}_legend", ctrl_title, (x + .026, y - .015, face + .001))

    # Mount the real Fabricator-built main carrier PCB inside the 7U chassis.
    main_layout = layouts["main"]
    main_wp = workpieces["main"]
    mw, mh = main_layout.design.width * .001, main_layout.design.height * .001
    main_parts = workpiece_mesh(
        main_layout, main_wp, f"{mesh.identity}.main",
        (-0.5 * mw, .012, -0.5 * DEPTH - 0.5 * mh), (1, 0, 0), (0, 0, 1),
    )
    main_parts[0].attributes.update(
        role="circuit-board",
        pcb_machine=asdict(design),
        nn_edge=learning_rack.CARRIER_EDGE,
        fabrication_key=main_wp.fabrication_key,
    )
    mesh.parts.extend(main_parts)
    return mesh


def fabricate_and_install_ascii_nn_machine(
    output_dir: str | Path,
    *,
    nodus_root: str | Path | None = None,
    turing_root: str | Path | None = None,
    batch_size: int = 16,
    channels: int = 8,
    glyph_count: int = 16,
    learning_rate: float = 0.015,
    accumulation: int = 1,
    clipping: float | None = 1.0,
    seed: int = 29,
    publish_nodus: bool = True,
) -> dict:
    """Fabricate the real ``nn-training-carrier`` motherboard and all 4 expansion-20 daughter cards
    (``forward``, ``reverse``, ``loss``, ``optimizer``) through the House Fabricator (``Server`` + ``FabBus``),
    collect every finished ``Workpiece``, install the fabricated cards into the carrier's 4 sockets,
    burn the seated Nodus NN table, and write Gerbers/OBJs/receipts."""
    import json
    import sys

    _repo_root = Path(__file__).resolve().parents[1]
    for _extra in (_repo_root / "turing" / "examples", _repo_root / "turing" / "examples" / "meowdoku"):
        if _extra.is_dir() and str(_extra) not in sys.path:
            sys.path.insert(0, str(_extra))

    import board_from_pcb
    import board_layout
    import learning_chips
    import network
    import rest_chip
    from fab_process import FabBus, workpiece_mesh
    from fabricator import fabricator_rack
    from machine_obj import part_obj
    from machines import Machine
    from server_os import Server
    from simulation_override import OverridePort, SimulationOverride, TensorMessage
    from studio_parts import studio_part

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    chip_dir = out / "chip-build"
    chip_dir.mkdir(parents=True, exist_ok=True)

    # 1. Boot the real Fabricator server and process bus (same path as camera_exposure_card & curtain_parts).
    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    manifests = rest_chip.fabricator_manifests({
        name: {"nodes": [node for node in nodes if node["identity"].startswith(name + "/")]}
        for name, _, _ in network.FABRICATOR
    })
    bus = FabBus()
    server = Server(manifests, bus)

    def _run_and_collect(order, stock, layout, board_label):
        if stock:
            raise RuntimeError(f"{board_label}: Fabricator stock shortfall: {stock}")
        expected_key = board_layout.fabrication_key(board_layout.fabrication_files(layout))
        expected_parts = {part.ref for part in layout.design.components if part.requires_placement}
        previous = set(bus.finished_outputs)
        for _ in range(1200):
            server.tick(15.)
            if order.state in ("done", "failed"):
                break
        finished = set(bus.finished_outputs) - previous
        if order.state != "done" or len(finished) != 1:
            raise RuntimeError(
                f"{board_label}: Fabricator job {order.id} ended in {order.state} "
                f"(outputs={len(finished)}, log={order.log})"
            )
        output_num = finished.pop()
        collected = []

        def _accept(board):
            if board.fabrication_key != expected_key:
                return False
            if set(board.soldered) != expected_parts:
                return False
            collected.append(board)
            return True

        if not bus.collect_output(output_num, _accept):
            raise RuntimeError(f"{board_label}: finished board failed acceptance check")
        board = collected[0]
        board_dir = out / "boards" / board_label
        board_layout.write(layout, board_dir)
        parts = workpiece_mesh(layout, board, f"nn-training-carrier.{board_label}", (0, 0, 0), (1, 0, 0), (0, 1, 0))
        mesh = studio_part(board_label, Machine(board_label, f"NN {board_label}", parts=parts))
        obj, mtl = part_obj(mesh)
        (board_dir / f"{board_label}.obj").write_text(obj, encoding="utf-8")
        (board_dir / f"{board_label}.mtl").write_text(mtl, encoding="utf-8")
        return board, {
            "job_id": order.id,
            "state": order.state,
            "where": board.where,
            "fabrication_key": board.fabrication_key,
            "width_mm": layout.design.width,
            "height_mm": layout.design.height,
            "soldered": sorted(board.soldered),
            "holes": len(board.holes),
            "vias": len(board.riveted),
        }

    # 2. Certify our Conv2D + Smooth-MaxPool + Transformer forward chip, then run learning_rack.adamize()
    #    which burns the verified ProcessGraph reverse chip AND orders the main NN carrier board on the Fabricator.
    net = atnn.ascii_transformer_network(batch_size=batch_size, channels=channels, glyph_count=glyph_count)
    cases = atnn.initial_transformer_examples(
        batch_size=batch_size, channels=channels, glyph_count=glyph_count, seed=seed,
    )
    forward = learning_chips.assemble_forward(net, cases, chip_dir)
    reverse, (carrier_order, carrier_stock), carrier_design = learning_rack.adamize(forward, chip_dir, server)

    card = atnn.resolve_loss_card("specificity")
    loss_cases = atnn._onehot_loss_cases(
        atnn.ascii_conv_pool_transformer, cases,
        batch_size=batch_size, glyph_count=glyph_count, seed=seed,
    )
    loss_chip = learning_chips.compile_loss_card(card, loss_cases, chip_dir)
    adam_card = learning_chips.AdamCard(
        learning_rate=learning_rate, accumulation=accumulation, clipping=clipping,
    )

    carrier_design.chips()["carrier"].settings.update(
        product="ascii_text_nn.burn_ascii_transformer_chip",
        original_source="turing/src/rendering/ascii_diff/compiled_score.py",
    )
    carrier_design.chips()["loss"].settings.update(
        product=card.name,
        llvm_sha256=loss_chip.binary_sha256,
    )
    carrier_design.chips()["optimizer"].settings.update(
        learning_rate=float(learning_rate),
        accumulation=int(accumulation),
        clipping=None if clipping is None else float(clipping),
    )

    # 3. Run the Fabricator for the main carrier board submitted by adamize().
    main_layout = board_from_pcb.lay_out(carrier_design, "main")
    workpieces: dict = {}
    layouts: dict = {"main": main_layout}
    board_receipts: dict = {}
    workpieces["main"], board_receipts["main"] = _run_and_collect(
        carrier_order, carrier_stock, main_layout, "main",
    )

    # 4. Fabricate all 4 expansion-20 daughter cards (forward, reverse, loss, optimizer) on the same Fabricator.
    slot_contracts = {}
    for slot, _, inputs, outputs in learning_rack.SLOTS:
        slot_layout = board_from_pcb.lay_out(carrier_design, slot)
        layouts[slot] = slot_layout
        order, stock = server.fabricate(slot_layout)
        workpieces[slot], board_receipts[slot] = _run_and_collect(order, stock, slot_layout, slot)

        # 5. Negotiate the SimulationOverride socket contract and install the fabricated card into its socket.
        contract = SimulationOverride(
            f"nn-{slot}",
            tuple(OverridePort(key, direction, (TensorMessage(key, "i64", ()),))
                  for direction, keys in (("in", inputs), ("out", outputs)) for key in keys),
            local_row=f"nn.{slot}", connector_profile="expansion-20",
        )
        chip = carrier_design.chips()[slot]
        contract_digest = contract.negotiate(chip.settings["simulation_override"])
        chip.settings.update(
            installed=True,
            fabrication_key=workpieces[slot].fabrication_key,
            contract_sha256=contract_digest,
            soldered=sorted(workpieces[slot].soldered),
            holes=len(workpieces[slot].holes),
            vias=len(workpieces[slot].riveted),
        )
        slot_contracts[slot] = {
            "interface": f"nn.{slot}",
            "installed": True,
            "fabrication_key": workpieces[slot].fabrication_key,
            "contract_sha256": contract_digest,
        }

    # Verify the assembled machine schematic after all 4 cards are installed.
    pcb.plan(pcb.Bench([carrier_design], []))

    # 6. Build the physical 7U NN carrier chassis with all 5 real Fabricator workpieces installed.
    unit = installed_nn_carrier_unit(carrier_design, layouts, workpieces)
    assembled_mesh = studio_part("nn-training-carrier-installed", unit)
    obj, mtl = part_obj(assembled_mesh)
    (out / "nn-training-carrier-installed.obj").write_text(obj, encoding="utf-8")
    (out / "nn-training-carrier-installed.mtl").write_text(mtl, encoding="utf-8")

    # 7. Assemble the seated TrainingChip (and optionally publish its Nodus machine-table.v1 + DLL).
    training_chip = learning_chips.assemble_nn_chip(forward, reverse, loss_chip, adam_card, chip_dir)
    nodus_product = None
    if publish_nodus:
        repo_root = Path(__file__).resolve().parents[1]
        n_root = Path(nodus_root) if nodus_root is not None else repo_root / "nodus"
        t_root = Path(turing_root) if turing_root is not None else repo_root / "turing"
        nodus_product = learning_chips.publish_nodus_chip(
            training_chip, out / "nodus-products", nodus_root=n_root, turing_root=t_root,
        )

    receipt = {
        "schema": "machine-sim.nn-machine-fabrication.v1",
        "machine": carrier_design.name,
        "network": net.name,
        "product": "ascii_text_nn.burn_ascii_transformer_chip",
        "forward_source_sha256": forward.native.source_sha256,
        "forward_llvm_sha256": forward.binary_sha256,
        "reverse_llvm_sha256": reverse.binary_sha256,
        "loss_llvm_sha256": loss_chip.binary_sha256,
        "boards": board_receipts,
        "sockets": slot_contracts,
        "assembled_obj": str(out / "nn-training-carrier-installed.obj"),
        "nodus_product": None if nodus_product is None else {
            "table_class": nodus_product["table_class"],
            "machine_table": str(nodus_product["machine_table"]),
            "receipt": str(nodus_product["receipt"]),
            "library": str(nodus_product["library"]),
        },
    }
    (out / "fabrication-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return {
        "design": carrier_design,
        "unit": unit,
        "layouts": layouts,
        "workpieces": workpieces,
        "training_chip": training_chip,
        "nodus_product": nodus_product,
        "receipt": receipt,
    }


def ascii_nn_carrier_board() -> pcb.Machine:
    """Reuse ``learning_rack.carrier()`` seated with ``ascii_text_nn.burn_ascii_transformer_chip``."""
    board = learning_rack.carrier()
    board.chips()["carrier"].settings.update(
        product="ascii_text_nn.burn_ascii_transformer_chip",
        original_source="turing/src/rendering/ascii_diff/compiled_score.py",
    )
    return board


def ascii_text_pcb_bench() -> pcb.Bench:
    """Wired PCB schematic: ``nn-dataset`` + ``ascii-text-driver`` <-> ``nn-training-carrier``.

    Verified by ``pcb.plan(ascii_text_pcb_bench())``: every cable's signal type,
    lanes, rate, meaning, and FIFO contract must match.
    """
    dataset_board = learning_rack._logic_board(
        "nn-dataset", "learning_chips.dataset", (("location", "in"), ("batches", "out")),
    )
    driver_board = ascii_text_driver_board()
    nn_board = ascii_nn_carrier_board()
    cables = [
        pcb.Cable("nn-dataset.batches", f"{DRIVER_IDENTITY}.dataset_in"),
        pcb.Cable(f"{DRIVER_IDENTITY}.nn_sample_out", "nn-training-carrier.sample"),
        pcb.Cable(f"{DRIVER_IDENTITY}.nn_train_out", "nn-training-carrier.training_batch"),
        pcb.Cable(f"{DRIVER_IDENTITY}.nn_learn_out", "nn-training-carrier.learning"),
        pcb.Cable("nn-training-carrier.prediction", f"{DRIVER_IDENTITY}.nn_pred_in"),
    ]
    return pcb.Bench([dataset_board, driver_board, nn_board], cables)


def ascii_text_rack(*, power_drop=None):
    """Physical 10U open rack mounting the Dataset loader, Tensor-to-Text Driver, and NN Carrier."""
    dataset_unit = learning_rack._unit(
        learning_rack._logic_board("nn-dataset", "learning_chips.dataset", (("location", "in"), ("batches", "out"))),
        "DATASET", "CHARSET / NPZ STREAM",
    )
    driver_unit = ascii_text_driver_unit()
    nn_board = ascii_nn_carrier_board()
    nn_unit = learning_rack._unit(
        nn_board, "ASCII NN ENGINE", "ABSTRACT TENSOR / COMPILED SCORE", tall=True,
    )
    rows = [
        [("nn-dataset", dataset_unit)],
        [(DRIVER_IDENTITY, driver_unit)],
        [("nn-training-carrier", nn_unit)],
    ]
    return crt_bench.racked_bench(
        RACK_IDENTITY, "Tensor-to-Text NN Rack",
        "Wired ASCII driver kernel plugged into a trainable AbstractTensor NN carrier.",
        10, rows, [], rack_style="open", keep_order=True,
        mau=False, binder=False, remote_wall=True, power_drop=power_drop,
    )


def meowdoku_graph_join_spec(
    *,
    label: str = "Tensor-to-Text NN Bench",
    serve_graph_port: int = 47678,
    link_name: str = "ascii-nn",
    link_port: int = 47679,
) -> dict:
    """Emit the Meowdoku graph-page & text-play instance-joining spec.

    Matches ``turing/examples/meowdoku/own_nodus_graph.py``, ``own_nodus_play.py``,
    and ``engine_toy/run-signal-cabinet.ps1``.
    """
    plan = pcb.plan(ascii_text_pcb_bench())
    return {
        "schema": "meowdoku.nodus-instance-join.v1",
        "label": label,
        "play": {"text": True, "shaders": True},
        "serve_graph_port": int(serve_graph_port),
        "link": {
            "name": link_name,
            "arg": f"{link_name}:ws:127.0.0.1:{link_port}:{link_name}:<key_path>",
            "share_graph": link_name,
            "share_samples": link_name,
        },
        "tables": [
            {
                "name": sched.machine,
                "klass": sched.klass,
                "rows": list(sched.rows),
                "fields": [name for name, _sig in sched.fields],
            }
            for sched in plan.schedules
        ],
        "cables": [
            {
                "writer": fifo.writer,
                "reader": fifo.reader,
                "signal": fifo.signal.legend(),
                "slots": fifo.slots,
                "keep": fifo.keep,
            }
            for fifo in plan.fifos
        ],
    }


# ---------------------------------------------------------------------
#  EXACT CABLE-BOUNDARY DRIVER OVER THE REAL learning_chips TrainingChip
# ---------------------------------------------------------------------
class WiredAsciiSystem:
    """Drives the REAL ``learning_chips.TrainingChip`` (native LLVM forward + VJP + Adam)
    strictly across the 5 declared ``pcb.Cable`` edges of ``ascii_text_pcb_bench()``.

    The driver holds NO weights and NO optimizer code:
      * Inference crosses ``nn_sample_out -> sample`` with ``nn_learn_out = 0.0``
        (executing ``training_chip.forward.native.artifact``).
      * Training crosses ``nn-dataset.batches -> dataset_in -> nn_train_out -> training_batch``
        with ``nn_learn_out = 1.0`` (executing ``training_chip.artifact`` with native LLVM Adam).
      * Predictions return across ``prediction -> nn_pred_in`` and dump to the
        original ``stream_atlas.frag`` text-output shader & UTF-8 text lines.
    """

    def __init__(
        self,
        training_chip,
        *,
        ramp: str,
        atlas: np.ndarray,
        cell_w: int = 5,
        cell_h: int = 8,
        columns: int = 60,
        weights: np.ndarray | None = None,
        bias: np.ndarray | None = None,
    ):
        self.plan = pcb.plan(ascii_text_pcb_bench())
        self.training_chip = training_chip
        self.ramp = str(ramp)
        self.atlas = np.asarray(atlas, dtype=np.uint8)
        self.cell_w = int(cell_w)
        self.cell_h = int(cell_h)
        self.columns = int(columns)
        self.batch_size = int(training_chip.forward.output.shape[0])
        self.glyph_count = int(training_chip.forward.output.shape[1])
        self.pixels = self.cell_w * self.cell_h

        # Persistent parameter & Adam state owned by the nn-training-carrier's TrainingChip
        # (works generically for any seated learning_chips.Network: linear, Conv-Pool-Transformer, etc.).
        default_case = training_chip.forward.examples[0]
        self.param_names = tuple(port.name for port in training_chip.forward.network.ports if port.parameter)
        self.static_input_names = tuple(
            port.name for port in training_chip.forward.network.ports
            if not port.parameter and port.name != "patches"
        )
        self.static_inputs = {
            name: np.ascontiguousarray(default_case[name], dtype=np.float64).copy()
            for name in self.static_input_names
        }
        overrides = {}
        if weights is not None and "weights" in self.param_names:
            overrides["weights"] = np.ascontiguousarray(weights, dtype=np.float64)
        if bias is not None and "bias" in self.param_names:
            overrides["bias"] = np.ascontiguousarray(bias, dtype=np.float64).reshape(1, self.glyph_count)
        self.carrier_state = {
            **{name: np.ascontiguousarray(overrides.get(name, default_case[name]), dtype=np.float64).copy()
               for name in self.param_names},
            **training_chip.initial_optimizer_state(),
        }
        self.cable_packets: dict[str, int] = {
            f"{f.writer}->{f.reader}": 0 for f in self.plan.fifos
        }

    def _send_cable(self, writer: str, reader: str, payload):
        key = f"{writer}->{reader}"
        if key not in self.cable_packets:
            raise KeyError(f"undeclared cable {key!r}")
        self.cable_packets[key] += 1
        return payload

    def _carrier_forward_batch(self, batch_patches: np.ndarray) -> np.ndarray:
        """Execute ``nn-training-carrier``'s certified native LLVM forward chip."""
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution

        native = self.training_chip.forward.native
        feeds = {
            native.input_value_ids["patches"]: np.ascontiguousarray(batch_patches, dtype=np.float64),
            **{native.input_value_ids[name]: self.static_inputs[name] for name in self.static_input_names},
            **{native.input_value_ids[name]: self.carrier_state[name] for name in self.param_names},
        }
        out = prepare_artifact_execution(native.artifact, feeds).run().buffers[native.output_value_ids[0]]
        return np.asarray(out, dtype=np.float64).reshape(self.batch_size, self.glyph_count)

    def _carrier_train_batch(self, batch_patches: np.ndarray, batch_target: np.ndarray) -> dict:
        """Execute ``nn-training-carrier``'s native LLVM forward + VJP + Adam ``TrainingChip``."""
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution

        chip = self.training_chip
        cols = chip.columns
        controls = chip.controls(learning=True)

        def _cycle(arr: np.ndarray) -> np.ndarray:
            return (arr[None, ...] if chip.steps_per_call == 1
                    else np.broadcast_to(arr[None, ...], (chip.steps_per_call, *arr.shape)).copy())

        feeds = {
            cols["patches"]: np.ascontiguousarray(_cycle(batch_patches), dtype=np.float64),
            cols["target"]: np.ascontiguousarray(_cycle(batch_target), dtype=np.float64),
            **{cols[name]: np.ascontiguousarray(_cycle(self.static_inputs[name]), dtype=np.float64)
               for name in self.static_input_names},
            **{cols[k]: v for k, v in controls.items()},
            **{cols[k]: self.carrier_state[k] for k in chip.inouts},
        }
        buffers = prepare_artifact_execution(chip.artifact, feeds).run().buffers
        # Persist updated weights & Adam moments owned by the carrier.
        for name in chip.inouts:
            self.carrier_state[name] = np.array(buffers[cols[name]], copy=True)
        pred = np.asarray(buffers[cols["prediction"]], dtype=np.float64).reshape(self.batch_size, self.glyph_count)
        loss = float(np.asarray(buffers[cols["loss"]], dtype=np.float64).ravel()[-1])
        acc = float(np.mean(np.argmax(pred, axis=1) == np.argmax(batch_target, axis=1)))
        return {"loss": loss, "accuracy": acc, "prediction": pred}

    def infer_tensor_to_text(
        self,
        image_or_tensor,
        *,
        columns: int | None = None,
        run_gl_shader: bool = False,
    ) -> dict:
        """Driver receives ``tensor_in`` -> cables patches to ``nn-training-carrier`` -> dumps to text shader."""
        cols = int(columns) if columns is not None else self.columns
        patches_mono, rows, cols = atnn.slice_image_to_patches(
            image_or_tensor, cols=cols, cell_w=self.cell_w, cell_h=self.cell_h, rgb=False,
        )

        def _eval_all(patches: np.ndarray) -> np.ndarray:
            n = len(patches)
            logits = np.empty((n, self.glyph_count), dtype=np.float64)
            bs = self.batch_size
            for off in range(0, n, bs):
                chunk = patches[off:off + bs]
                padded = chunk if len(chunk) == bs else np.vstack([chunk, np.zeros((bs - len(chunk), self.pixels))])
                learn_sig = self._send_cable(f"{DRIVER_IDENTITY}.nn_learn_out", "nn-training-carrier.learning", 0.0)
                pkt = self._send_cable(f"{DRIVER_IDENTITY}.nn_sample_out", "nn-training-carrier.sample", padded)
                assert learn_sig == 0.0
                raw_pred = self._carrier_forward_batch(pkt)
                returned = self._send_cable("nn-training-carrier.prediction", f"{DRIVER_IDENTITY}.nn_pred_in", raw_pred)
                logits[off:off + len(chunk)] = returned[:len(chunk)]
            return logits

        pred_logits = _eval_all(patches_mono)
        glyph_ids = np.argmax(pred_logits, axis=1).astype(np.int64)
        lines = atnn.glyph_ids_to_text_lines(glyph_ids, self.ramp, rows, cols)

        shader_rgb = None
        if run_gl_shader:
            patches_rgb, r_rgb, c_rgb = atnn.slice_image_to_patches(
                image_or_tensor, cols=cols, cell_w=self.cell_w, cell_h=self.cell_h, rgb=True,
            )
            ids_rgb = np.argmax(_eval_all(patches_rgb), axis=1).astype(np.int64)
            shader_rgb = atnn.render_glyphs_via_stream_atlas_shader(
                ids_rgb, self.atlas, rows=r_rgb, cols=c_rgb, cell_w=self.cell_w, cell_h=self.cell_h,
            )

        return {
            "rows": rows,
            "cols": cols,
            "ramp": self.ramp,
            "lines": lines,
            "text": "\n".join(lines),
            "glyph_ids": glyph_ids,
            "shader_rgb": shader_rgb,
            "cable_packets": dict(self.cable_packets),
        }

    def train_on_delivered_dataset(self, dataset_path: str | Path, *, epochs: int = 20) -> dict:
        """Read ``.npz`` minibatches via ``learning_chips.dataset`` and train on the real LLVM ``TrainingChip``."""
        import learning_chips

        ports = (
            learning_chips.Port("patches", (self.batch_size, self.pixels)),
            learning_chips.Port("target", (self.batch_size, self.glyph_count)),
        )
        history = []
        for epoch in range(int(epochs)):
            ep_loss = 0.0
            ep_acc = 0.0
            count = 0
            for batch in learning_chips.dataset(dataset_path, ports):
                delivered = self._send_cable("nn-dataset.batches", f"{DRIVER_IDENTITY}.dataset_in", batch)
                learn_sig = self._send_cable(f"{DRIVER_IDENTITY}.nn_learn_out", "nn-training-carrier.learning", 1.0)
                pkt = self._send_cable(f"{DRIVER_IDENTITY}.nn_train_out", "nn-training-carrier.training_batch", delivered)
                assert learn_sig == 1.0
                res = self._carrier_train_batch(pkt["patches"], pkt["target"])
                self._send_cable("nn-training-carrier.prediction", f"{DRIVER_IDENTITY}.nn_pred_in", res["prediction"])
                ep_loss += res["loss"]
                ep_acc += res["accuracy"]
                count += 1
            history.append({
                "epoch": epoch + 1,
                "loss": ep_loss / max(1, count),
                "accuracy": ep_acc / max(1, count),
            })

        return {
            "ramp": self.ramp,
            "glyph_count": self.glyph_count,
            "epochs": int(epochs),
            "initial_loss": history[0]["loss"],
            "final_loss": history[-1]["loss"],
            "initial_accuracy": history[0]["accuracy"],
            "final_accuracy": history[-1]["accuracy"],
            "history": history,
            "cable_packets": dict(self.cable_packets),
        }


import manufacture  # noqa: E402

manufacture.declare_catalogue(
    RACK_IDENTITY,
    (DRIVER_IDENTITY,),
    make="Studio",
    version="1",
    lot="chassis-sheet-1",
    batch="0",
    made_by=manufacture.FABRICATOR["assembler"],
)
