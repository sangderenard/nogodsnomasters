"""Fabricator job for the assembler's Nodus ring station.

The address and data between the chips are the two fields of the Nodus
stack. The packed links are the board's external ring contacts. The chip
sources name the unpack, station and pack rows of the existing ring table.
"""

from dataclasses import asdict

import numpy as np

import board_from_pcb
import pcb


STACK_ADDRESS = pcb.Signal("i64", rate_hz=60., meaning="Nodus row address")
STACK_DATA = pcb.TENSOR_HANDLE
# The Nodus ring_clock::Contract (TCK1) is one 32-byte frame.
TIMING_CONTRACT = pcb.Signal("i32", frame=8, rate_hz=60., meaning="TCK1 timing contract")


def stack_card():
    unpack = pcb.Chip("unpack", "nodus", (
        pcb.Pin("ring_in", "in", STACK_DATA),
        pcb.Pin("address", "out", STACK_ADDRESS),
        pcb.Pin("data", "out", STACK_DATA),
    ), source="stack_unpack")
    station = pcb.Chip("station", "nodus", (
        pcb.Pin("requests", "in", STACK_DATA),
        pcb.Pin("address_in", "in", STACK_ADDRESS),
        pcb.Pin("data_in", "in", STACK_DATA),
        pcb.Pin("address_out", "out", STACK_ADDRESS),
        pcb.Pin("data_out", "out", STACK_DATA),
    ), source="ring_card")
    pack = pcb.Chip("pack", "nodus", (
        pcb.Pin("address", "in", STACK_ADDRESS),
        pcb.Pin("data", "in", STACK_DATA),
        pcb.Pin("ring_out", "out", STACK_DATA),
    ), source="stack_pack")
    traces = [
        pcb.Trace("unpack.address", ("station.address_in",)),
        pcb.Trace("unpack.data", ("station.data_in",)),
        pcb.Trace("station.address_out", ("pack.address",)),
        pcb.Trace("station.data_out", ("pack.data",)),
    ]
    connectors = [
        pcb.Connector("stack_in", "unpack.ring_in", "assembler.stack_card.stack_in", "ibm-data-connector"),
        pcb.Connector("stack_out", "pack.ring_out", "assembler.stack_card.stack_out", "ibm-data-connector"),
    ]
    return pcb.Machine("assembler-stack-card", [pcb.Board("stack-card", [unpack, station, pack], traces)],
                       connectors, klass="realtime")


def layout():
    card = stack_card()
    pcb.plan(pcb.Bench([card]))
    job = board_from_pcb.lay_out(card, "stack-card")
    if job.unrouted:
        raise ValueError(f"Assembler stack card has unrouted copper: {job.unrouted}")
    return job


def connect(machine):
    """Route the addressed stack through the timing, controller and network boards.

    `ring_timing` intercepts contracts addressed to its board and leaves other
    frames on the stack. The final link returns to the stack card's pack chip.
    """
    card = stack_card()
    carrier = card.boards[0]
    carrier.traces = carrier.traces[:2]
    machine.boards.append(carrier)
    machine.connectors.extend(card.connectors)
    import timing_card

    timing_card_design = timing_card.machine(crystal_hz=16_000_000, boot=True)
    timing = timing_card_design.boards[0]
    machine.boards.append(timing)
    machine.connectors.extend(timing_card_design.connectors)
    previous = carrier
    address, data = "station.address_out", "station.data_out"
    for board_name in ("main", "controller", "network"):
        board = next(board for board in machine.boards if board.name == board_name)
        receiver = f"{board.name}_ring"
        pins = (
            pcb.Pin("address_in", "in", STACK_ADDRESS),
            pcb.Pin("data_in", "in", STACK_DATA),
            pcb.Pin("address_out", "out", STACK_ADDRESS),
            pcb.Pin("data_out", "out", STACK_DATA),
        )
        if board is timing:
            pins += (pcb.Pin("ribbon", "out", TIMING_CONTRACT),)
            board.chips.append(pcb.Chip("ring_gate", "nodus", (
                pcb.Pin("ribbon", "in", TIMING_CONTRACT),
            ), source="timing_gate"))
            board.traces.append(pcb.Trace(f"{receiver}.ribbon", ("ring_gate.ribbon",)))
        board.chips.append(pcb.Chip(receiver, "nodus", pins, source="ring_timing"))
        _link(machine, previous, board, address, data, f"{receiver}.address_in", f"{receiver}.data_in")
        previous = board
        address, data = f"{receiver}.address_out", f"{receiver}.data_out"
    _link(machine, previous, carrier, address, data, "pack.address", "pack.data")
    machine.chips()["phy"].source = "assembler_job_io:receive_assembler_frame"
    pcb.plan(pcb.Bench([machine]))


def job_controller(record):
    """The original job-board sockets, excluding hardware laid on the Nodus ring."""
    from fab_chips import assembler_machine

    machine = pcb.machine_from_record(record)
    baseline = assembler_machine()
    board_names = {board.name for board in baseline.boards}
    chip_names = set(baseline.chips())
    machine.boards = [board for board in machine.boards if board.name in board_names]
    for board in machine.boards:
        board.chips = [chip for chip in board.chips if chip.name in chip_names]
        board.traces = [trace for trace in board.traces if trace.writer.partition(".")[0] in chip_names
                        and all(reader.partition(".")[0] in chip_names for reader in trace.readers)]
    machine.connectors = [conn for conn in machine.connectors if conn.pin.partition(".")[0] in chip_names]
    machine.ribbons = [ribbon for ribbon in machine.ribbons if ribbon.name == "net"]
    pcb.plan(pcb.Bench([machine]))
    return asdict(machine)


def _link(machine, source, target, address, data, address_in, data_in):
    source.traces.extend([pcb.Trace(address, (address_in,)), pcb.Trace(data, (data_in,))])
    machine.ribbons.append(pcb.Ribbon(f"ring-{source.name}-{target.name}", source.name, target.name, 10,
                                      carries={address: 1, data: 3}, ground=(2, 4, 6, 8, 10)))


def mount_stack_card(machine, job, *, center_height=.080):
    """Fit the PCB and its two panel-mounted IBM data connectors."""
    import connector_bin as connectors
    from fab_process import fabricated_board_mesh
    from fabricator import pan_screw, standoff

    parts = {part.identity: part for part in machine.parts}
    name = machine.identity
    wrapper = parts[f"{name}.wrapper"]
    attrs = wrapper.attributes
    wall = attrs["sheet_path_m"]
    segment = len(wall) - 2
    left, top = wall[segment]
    _, base, depth = wrapper.position
    y, z = base + center_height, depth - .035
    reach = connectors.IBM_DC["body"] + connectors.IBM_DC["nose"] - .008
    x = left + reach + .009
    origin = (x, y - .0005 * job.design.height, z + .0005 * job.design.width)
    board_name = f"{name}.stack_card"
    u, v, normal = (0., 0., -1.), (0., 1., 0.), (1., 0., 0.)
    board = fabricated_board_mesh(job, board_name, origin, u, v)
    board[0].attributes.update(stack_card=name)
    machine.parts.extend(board)
    for i, hole in enumerate(part for part in job.design.components if part.kind == "mount-hole"):
        px, py, pz = x, origin[1] + .001 * hole.at[1], origin[2] - .001 * hole.at[0]
        machine.parts.append(standoff(f"{board_name}.foot_{i}", (left + attrs["sheet_thickness_m"], py, pz),
                                      normal, px - left - attrs["sheet_thickness_m"] - .0016))
        machine.parts.append(pan_screw(f"{board_name}.screw_{i}", (px, py, pz), normal))

    io = next(p for p in board if p.identity == f"{board_name}.J_IO")
    half = .5 * connectors.IBM_DC["face"]
    for end, dz in (("in", .022), ("out", -.022)):
        along, axial = top - (y - base), z + dz - depth
        attrs.setdefault("sheet_windows_m", []).append([segment, along - half, along + half, axial - half, axial + half])
        attrs["stack_cut"] = True
        identity = f"{board_name}.stack_{end}"
        port = connectors.ibm_data_connector(identity, (left, y, z + dz), (-1., 0., 0.), (0., 1., 0.), mount="panel", flange=False)
        port[0].attributes.update(stack_port=end, stack_machine=name, label=f"STACK {end.upper()}")
        machine.parts.extend(port)
        pin = "unpack.ring_in" if end == "in" else "pack.ring_out"
        pcb_ref, pad = next((ref, pad) for ref, pad in job.design.nets[pin] if ref == "J_IO")
        path = [(left + reach, y, z + dz), (x + .014, y, z + dz), io.position]
        machine.parts.append(connectors._tube(f"{identity}.tail", path, .002, "pvc-grey-dark", role="stack-cable",
                                              stack_cable={"medium": "stack", "pin": pin, "to": f"{pcb_ref}.{pad}"}))
    return board


def mount(machine, circuit, jobs):
    """Fit the routed board set and its addressed-stack ribbons in the chassis."""
    import connector_bin as connectors

    for board_name, routed in jobs.items():
        if routed.unrouted:
            raise ValueError(f"Assembler {board_name} has unrouted copper: {routed.unrouted}")

    board = mount_stack_card(machine, jobs["stack-card"])
    parts = {part.identity: part for part in machine.parts}
    name = machine.identity
    board_name = f"{name}.stack_card"
    board_names = {"controller": f"{name}.controller_board", "network": f"{name}.network_board",
                   "main": f"{name}.timing_card", "stack-card": board_name}
    parts.update((part.identity, part) for part in board)
    design = asdict(circuit)
    for ribbon in circuit.ribbons[1:]:
        headers = []
        for name_at_end in (ribbon.a, ribbon.b):
            relevant = [r for r in circuit.ribbons if name_at_end in (r.a, r.b)]
            ref = f"J{relevant.index(ribbon) + 1}"
            for signal, pad in ribbon.carries.items():
                pads = jobs[name_at_end].design.nets.get(signal, ())
                if (ref, str(pad)) not in pads or not any(chip.startswith("U") for chip, _ in pads):
                    raise ValueError(f"{name_at_end}.{ref} has no routed {signal} on contact {pad}")
            headers.append(parts[f"{board_names[name_at_end]}.{ref}"])
        a, b = headers
        tag = f"{name}.{ribbon.name}"
        frames = np.asarray([part.attributes["box_axes"] for part in headers])
        mouths = [np.asarray(part.position) + frame[2] * part.half_extent_m[2]
                  for part, frame in zip(headers, frames, strict=True)]
        wire = connectors.ribbon_cable(tag, *mouths, (0., 0., 1.), pins=ribbon.pins, end_axes=frames)
        record = next(part.attributes["ribbon"] for part in wire if "ribbon" in part.attributes)
        record.update(ends=[a.identity, b.identity], carries=ribbon.carries)
        machine.parts.extend(wire)
    for record in design["boards"]:
        record["ring_header"] = {"address": True, "data": True}
    carrier = next(record for record in design["boards"] if record["name"] == "stack-card")
    board[0].attributes["pcb_machine"] = {**asdict(stack_card()), "boards": [carrier]}
    parts[board_names["controller"]].attributes["pcb_machine"] = design
