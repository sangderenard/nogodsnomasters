"""Machine Sim learning rack and its Fabricator board specifications."""

from dataclasses import asdict

import connector_bin
import crt_bench
import panel_adjusters
import pcb
import print_labels
import synth_rack_parts as rack
from room_parts import _box
from simulation_override import OverridePort, SimulationOverride, TensorMessage


DEPTH = .32
TENSORS = pcb.TENSOR_HANDLE
F64 = pcb.Signal("f64", rate_hz=60., meaning="scalar setting")
BIT = pcb.Signal("i32", rate_hz=60., meaning="logic")
CARRIER_SIZE=(.308,.318)
CARRIER_API=(("sample","in",TENSORS),("training_batch","in",TENSORS),("prediction","out",TENSORS),
             ("weight_updates","out",TENSORS),("learning","in",F64))
CARRIER_EDGE=("SAMPLE","TRAIN","PREDICT","UPDATE","LEARN","VALID","READY","CLK",
              "ACK","RESET","CARD_ID","CARD_REV","PRESENT","ERROR","SYNC","GND","3V3","5V","GND","GND")
SLOTS = (
    ("forward", "FORWARD", ("sample", "weights"), ("prediction",)),
    ("reverse", "BACKWARD", ("sample", "weights", "seed"), ("gradients",)),
    ("loss", "LOSS CARD", ("prediction", "target"), ("loss", "seed")),
    ("optimizer", "OPTIMIZER", ("gradients", "weights", "settings"), ("weight_updates",)),
)
CONTROLS = (
    ("learning_rate", "RATE", .001, .00001, .05),
    ("beta1", "BETA 1", .9, 0., .9999),
    ("beta2", "BETA 2", .999, 0., .9999),
    ("epsilon", "EPSILON", 1e-8, 1e-9, 1e-4),
    ("clipping", "CLIP", 1., .01, 10.),
)


def carrier():
    """The paired-chip carrier, with separately removable loss and optimizer cards."""
    pins = []
    for name, _, inputs, outputs in SLOTS:
        pins.extend(pcb.Pin(f"{name}_{key}", "state", TENSORS) for key in inputs)
        pins.extend(pcb.Pin(f"{name}_{key}", "in", TENSORS) for key in outputs)
    controls = [pcb.Pin(key, "state", F64) for key, *_ in CONTROLS]
    controls.extend(pcb.Pin(key, "state", BIT) for key in ("accumulation", "clip_enable"))
    pins.extend(controls)
    external = tuple((key,direction) for key,direction,_ in CARRIER_API[:-1])
    pins.extend(pcb.Pin(name, direction, TENSORS) for name, direction in external)
    pins.append(pcb.Pin("learning", "in", F64))
    board_controls = [
        pcb.Connector(pin.name, f"carrier.{pin.name}", kind="panel-control") for pin in controls
    ]
    connectors = [
        pcb.Connector(name, f"carrier.{name}", kind="lc-simplex") for name, _ in external
    ]
    connectors.append(pcb.Connector("learning", "carrier.learning", kind="bnc"))
    controller = pcb.Chip("carrier", "nodus", tuple(pins), source="learning_rack.burn_nn_chip")
    machine = pcb.Machine("nn-training-carrier", [pcb.Board("main", [controller])],
                          [*connectors, *board_controls])
    for name, _, inputs, outputs in SLOTS:
        contract = SimulationOverride(
            f"nn-{name}",
            tuple(OverridePort(key, direction, (TensorMessage(key, "i64", ()),))
                  for direction, keys in (("in", inputs), ("out", outputs)) for key in keys),
            local_row=f"nn.{name}", connector_profile="expansion-20",
        )
        machine = contract.connect(machine, "main", name,
                                   {port.name: f"carrier.{name}_{port.name}" for port in contract.ports})
        machine.chips()[name].settings["installed"] = False
        if name in {"loss", "optimizer"}:
            machine.chips()[name].settings["default_product"] = {"loss": "mse", "optimizer": "adam"}[name]
    controller.settings.update(edge=CARRIER_EDGE,board_size_m=CARRIER_SIZE)
    return machine


def order_carrier(server, reverse):
    """Submit a routed carrier and return the complete socket and card design."""
    import board_from_pcb

    reverse.check_certificate()
    design = carrier()
    design.chips()["forward"].settings.update(
        source_sha256=reverse.forward.native.source_sha256,
        llvm_sha256=reverse.forward.binary_sha256,
    )
    design.chips()["reverse"].settings["llvm_sha256"] = reverse.binary_sha256
    layout = board_from_pcb.lay_out(design, "main")
    return server.fabricate(layout), design


def adamize(forward, directory, server):
    """Burn a verified backward chip, then order the carrier for the pair."""
    from learning_chips import invert_forward

    reverse = invert_forward(forward, directory)
    order, design = order_carrier(server, reverse)
    return reverse, order, design


def burn_nn_chip(forward, reverse, loss, optimizer, directory, *, nodus_root, turing_root):
    """Burn the seated products and publish the resulting Nodus machine table."""
    from pathlib import Path
    from learning_chips import assemble_nn_chip, publish_nodus_chip

    directory = Path(directory)
    training = assemble_nn_chip(forward, reverse, loss, optimizer, directory)
    return publish_nodus_chip(training, directory / "nodus-products",
                              nodus_root=nodus_root, turing_root=turing_root)


def _legend(mesh, key, label, at, size=.004):
    mesh.parts.append(print_labels.decal(f"{mesh.identity}.{key}", label, at,
                                        (1, 0, 0), (0, 0, 1), size, ink="pad-white"))


def _logic_board(name, function, connections):
    chip = pcb.Chip("controller", "nodus", tuple(
        pcb.Pin(key, direction, TENSORS) for key, direction in connections), source=function)
    plugs = [pcb.Connector(key, f"controller.{key}", kind="lc-simplex") for key, _ in connections]
    return pcb.Machine(name, [pcb.Board("main", [chip])], plugs)


def _unit(design, title, detail, *, tall=False):
    mesh, (_, y), face = rack.rack_chassis(design.name, title, detail, units=7 if tall else 1,
                                          depth=DEPTH, rated_w=18 if tall else 7)
    _legend(mesh, "title", title, (-.171, y + (.034 if tall else .005), face+.001), .006)
    _legend(mesh, "description", detail, (-.171, y - (.034 if tall else .006), face+.001))
    sockets = [port for port in design.connectors if port.kind == "lc-simplex"]
    for k, port in enumerate(sockets):
        parts = connector_bin.lc_adapter(f"{mesh.identity}.{port.name}", (-.143+.044*k, y, -DEPTH),
                                         (0, 0, -1), (0, 1, 0), duplex=False, caps=False)
        port.part = parts[1].identity
        mesh.parts.extend(parts)
    for port in design.connectors:
        if port.kind == "bnc":
            jack = rack.rear_row(mesh.identity, [(port.name, "LEARN", port.name, "in")],
                                y, DEPTH, left=.073, host=mesh)[0]
            port.part = jack.identity
            mesh.parts.append(jack)
    if tall:
        import board_from_pcb
        import board_layout
        for i, (name, label, _, _) in enumerate(SLOTS):
            x = -.147 + .098*i
            layout = board_from_pcb.lay_out(design, name)
            revision = board_layout.fabrication_key(board_layout.fabrication_files(layout))
            w, h = layout.design.width*.001, layout.design.height*.001
            if w>.09 or h>.067:
                raise ValueError(f"{name} card exceeds its tray: {w} by {h}")
            mesh.parts.append(_box(f"{mesh.identity}.seat_{name}",
                (x-.037, y+.063, face), (x+.037, y+.117, face+.004),
                "black-nylon", nn_slot=name, nn_label=label+" socket"))
            _legend(mesh, name+"_label", label, (x-.031, y+.128, face+.001))
            parts = board_layout.board_mesh(layout, f"{mesh.identity}.card_{name}",
                (x-w/2, y-.092-h/2, face+.006), (1,0,0), (0,1,0))
            parts[0].attributes.update(nn_card=name, nn_label=label, nn_revision=revision)
            mesh.parts.extend(parts)
            _legend(mesh, name+"_tray", label, (x-.031, y-.137, face+.001))
    if tall or design.name=="nn-dataset":
        action = "learn" if tall else "load"
        mesh.parts.append(_box(f"{mesh.identity}.{action}", (.142,y-.012,face),
            (.187,y+.012,face+.012), "fr4-laminate", nn_action=action))
        _legend(mesh, action+"_label", action.upper(), (.148,y,face+.013))
    if tall:
        control_ports = {item.name: item for item in design.connectors if item.kind == "panel-control"}
        for k, (key, title, default, low, high) in enumerate(CONTROLS):
            x = -.139 + .061*k
            parts = panel_adjusters.recessed_trimmer(
                f"{mesh.identity}.{key}", (x, y+.007, face), (0, 0, 1), column=key, label=title,
                setting=(default-low)/(high-low), minimum=low, maximum=high,
            )
            control_ports[key].part = parts[0].identity
            mesh.parts.extend(parts)
            _legend(mesh, f"{key}_legend", title, (x-.011, y+.019, face+.001))
        for key, title, x, bits in (("accumulation", "ACCUMULATE", -.115, (0, 0, 0, 0)),
                                     ("clip_enable", "CLIP ENABLE", .061, (0,))):
            parts = panel_adjusters.recessed_dip(
                f"{mesh.identity}.{key}", (x, y-.015, face), (0, 0, 1), column=key, label=title, bits=bits,
            )
            control_ports[key].part = parts[0].identity
            mesh.parts.extend(parts)
            _legend(mesh, f"{key}_legend", title, (x+.026, y-.015, face+.001))
    mesh.parts.append(_box(f"{mesh.identity}.main", (-.154, .012, -.283), (.154, .014, -.035),
                           "fr4-laminate", role="circuit-board", pcb_machine=asdict(design),**({"nn_edge":CARRIER_EDGE} if tall else {})))
    return mesh


def learning_rack(*, power_drop=None):
    """One open rack with independent dataset, graph, compiler, and assembly machines."""
    specs = (
        ("nn-dataset", "DATASET", "FOLDER / ZIP", "learning_chips.dataset",
         (("location", "in"), ("batches", "out"))),
        ("nn-tensor-assembler", "ABSTRACT TENSOR", "PYTHON / LLVM PARITY", "learning_chips.assemble_forward",
         (("notebook", "in"), ("examples", "in"), ("certified_chip", "out"))),
        ("nn-evolution", "NEURON EVOLUTION", "SMALL MUTABLE GRAPHS", "learning_chips.mutate_connection",
         (("genome", "in"), ("variant", "out"))),
        ("nn-adamizer", "ADAM-IZER", "PROCESSGRAPH REVERSE", "learning_rack.adamize",
         (("forward", "in"), ("reverse", "out"), ("carrier_order", "out"))),
    )
    units = [(name, _unit(_logic_board(name, function, pins), title, detail))
             for name, title, detail, function, pins in specs]
    board = carrier()
    units.append((board.name, _unit(board, "NN CHIP ASSEMBLY", "FORWARD / BACKWARD / LOSS / OPTIMIZER", tall=True)))
    return crt_bench.racked_bench("machine-learning-rack", "Learning rack",
                                  "Certified AbstractTensor chips and native training cards.",
                                  14, [[item] for item in units], [], rack_style="open",
                                  keep_order=True, power_drop=power_drop)


def avatar_learning_rack(*, power_drop=None, switched_on=(1,)):
    """Five independent carriers with the same native survival network product. `switched_on`: whose rear rockers start ON
    (HousePlan.network_players)."""
    rows = []
    for index in range(1, 6):
        board = carrier()
        identity = f"NN-{index}"
        board.chips()["carrier"].settings.update(
            avatar_identity=identity,
            product="avatar_learning.reference_product",
            seed=28 + index,
        )
        unit = _unit(board, f"AVATAR {index}", "SURVIVAL VALUE / LEARNING", tall=True)
        for part in unit.parts:
            if part.attributes.get("pcb_machine") or part.attributes.get("nn_action"):
                part.attributes["avatar_identity"]=identity
        rocker = next(part for part in unit.parts if part.attributes.get("power_switch"))
        rocker.attributes["control_position"] = "ON" if index in switched_on else "OFF"
        rows.append([(f"avatar-{index}", unit)])
    return crt_bench.racked_bench("avatar-learning-rack", "Avatar learning rack",
                                 "Five independently trainable resident carriers.",
                                 40, rows, [], rack_style="open", keep_order=True,
                                 power_drop=power_drop)


def coop_learning_carrier():
    board = carrier()
    board.chips()["carrier"].settings["product"] = "chicken_flock.reference_product"
    unit = _unit(board, "FLOCK POLICY", "MUTABLE NEURAL GRAPH", tall=True)
    for part in unit.parts:
        if part.attributes.get("pcb_machine") or part.attributes.get("nn_action"):
            part.attributes["chicken_carrier"] = True
    return unit

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("learning-rack", ('nn-adamizer', 'nn-dataset', 'nn-evolution', 'nn-tensor-assembler', 'nn-training-carrier'), make="Studio", version="1", lot="chassis-sheet-1",
                              batch="0", made_by=manufacture.FABRICATOR["assembler"])
