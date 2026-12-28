"""Fabricator board set for the installed UPS."""

from dataclasses import asdict

import pcb


def simulation_board():
    """A clocked processor whose pins are its only path to other equipment.

    Firmware owns its local state. Board traces and harnesses carry pin
    signals. The circuit model owns the state of the connected components.
    """
    volts = pcb.Signal("f64", rate_hz=120., meaning="RMS voltage")
    chip = pcb.Chip("circuits", "nodus", (
        pcb.Pin("line", "in", volts), pcb.Pin("load_sense", "in", volts),
        pcb.Pin("output", "out", volts),
    ), source="ups_simulation", settings={"part": "AbstractTensor UPS processor",
                                         "xtal": True, "clock": "16 MHz",
                                         "firmware": "ups-board.txt"})
    bios = pcb.Chip("boot", "bios", (), source="field_init")
    ports = [pcb.Connector(pin.name, f"circuits.{pin.name}", kind="board-header") for pin in chip.pins]
    return pcb.Machine("ups-simulation", [pcb.Board("simulation", [chip, bios])], ports, klass="realtime")


def fit_cards(machine, room):
    """Fit the routed IBM card and simulation PCB with their case fasteners."""
    import board_from_pcb
    import connector_bin
    from assembler_ring import layout, mount_stack_card, stack_card
    from house_compute import _fit_case_board
    from ups_parts import _header

    stack = mount_stack_card(machine, layout(), center_height=.047)
    stack[0].attributes["pcb_machine"] = asdict(stack_card())
    design = simulation_board()
    job = board_from_pcb.lay_out(design, "simulation")
    simulation = f"{machine.identity}.simulation_board"
    _fit_case_board(machine, design, simulation, -.095, room["z_back"] + .100, job=job)
    parts = {part.identity: part for part in machine.parts}
    ident = machine.identity
    control = parts[f"{ident}.control_board"]
    x, y, z = control.position
    _, hy, _ = control.half_extent_m
    io = next(component for component in job.design.components if component.ref == "J_IO")
    pins = len(io.footprint.pads)
    header, origin = _header(ident, "control_simulation_header", x - .035, y + hy, z - .055, pins)
    endpoint = parts[f"{simulation}.J_IO"]
    target = (endpoint.position[0], endpoint.position[1] + endpoint.half_extent_m[2], endpoint.position[2])
    ribbon = connector_bin.ribbon_cable(f"{ident}.ribbon_simulation", origin, target, (1., 0., 0.), pins=pins)
    conductors = {pad: net for net, contacts in job.design.nets.items()
                  for ref, pad in contacts if ref == "J_IO"}
    ribbon[-1].attributes["ribbon_route"] = {"from": "control", "to": "simulation", "pins": pins,
                                           "conductors": conductors}
    machine.parts.extend((*header, *ribbon))

    power = parts[f"{ident}.power_board"]
    px, py, pz = power.position
    _, phy, _ = power.half_extent_m
    horizontal = ((1., 0., 0.), (0., 0., -1.), (0., 1., 0.))
    side = ((0., 0., -1.), (0., 1., 0.), (1., 0., 0.))
    for index, (destination, axes) in enumerate(((simulation, horizontal), (f"{ident}.stack_card", side))):
        rail, origin = _header(ident, f"control_dc_{index}", px + .022 * index, py + phy, pz + .014, 4)
        plug = parts[f"{destination}.J_PWR"]
        target = tuple(at + plug.half_extent_m[2] * normal for at, normal in zip(plug.position, axes[2], strict=True))
        cable = connector_bin.ribbon_cable(f"{destination}.power_harness", origin, target, (1., 0., 0.),
                                          pins=4, end_axes=(horizontal, axes))
        cable[-1].attributes["power_harness"] = {"from": power.identity, "to": plug.identity,
                                                "pins": ["5 V", "5 V", "common", "common"]}
        machine.parts.extend((*rail, *cable))
