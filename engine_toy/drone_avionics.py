"""Fabricator layouts for the drone's removable, inward-facing avionics stack."""
from copy import deepcopy
from dataclasses import replace
from functools import lru_cache

import numpy as np

import board_from_pcb
import board_layout as bl
import pcb
from pcb_sim.pcb_sim import VSource, _node_index
from drone_electrical import PACK, RESERVED_CONTACTS, socket_device


HULL_DIAMETER_M = .68
BACKPLANE_SIZE_MM = (172., 98.)
CARD_OFFSET_MM = (59., 22.)
STACK_NETS = ("GND", "VCC", "CLKIN", "voltage", "GND", "VCC", "GND", None)
STACK_GAP_M = .001 * (bl.SOCKET_HEIGHT + bl.HEADER_PLASTIC)
RIBBON_SIGNALS = (
    "throttle+", "throttle-", "pitch+", "pitch-", "yaw+", "yaw-",
    "ignition_cmd", "fuel_source_cmd", "flow", "load", "throttle_position", "pitch_angle",
    "yaw_angle", "temperature", "health", "sensor_5v", "sensor_return", "shield", None, None,
)
REGULATORS = (
    ("logic", "D24V22F5", "VCC", 5., 2., .90),
    ("servos", "D24V22F6", "SERVO_6V", 6., 2., .90),
    ("solenoids", "S18V20F12", "COIL_12V", 12., 1.5, .85),
)


def thrusters():
    return tuple(pin.name.removesuffix("_throttle") for pin in socket_device().pins if pin.signal.meaning == "throttle")


def expanded_socket():
    """Keep the current conductor numbers, then add four sensor contacts per thruster."""
    base = socket_device()
    sensors = tuple(pcb.Pin(f"{thruster}_{sense}", "in", pcb.Signal("f64", rate_hz=60., meaning=sense))
                    for thruster in thrusters() for sense in ("throttle_position", "pitch_angle", "yaw_angle", "temperature"))
    dock = pcb.Pin("dock_connected", "in", pcb.Signal("f64", rate_hz=60., meaning="dock_connected"))
    return replace(base, name="drone-socket-stack", pins=(*base.pins, *sensors, dock))


def _connect(nets, net, ref, number):
    if net is not None:
        nets.setdefault(net, []).append((ref, str(number)))


def _route(design):
    job = bl.route(design, passes=6)
    if job.unrouted:
        raise ValueError(f"{design.name}: unrouted contacts {job.unrouted}")
    return job


@lru_cache(maxsize=1)
def socket_card():
    """Plated socket and underside landing field on an inward-facing removable card."""
    wafer = board_from_pcb.cpu_contact_card(expanded_socket(), RESERVED_CONTACTS)
    design = deepcopy(wafer.design)
    design.rules = "coarse-socket"
    span = design.width
    design.components.append(bl.Component("JSTACK", bl.mezzanine(8, female=False), "KEYED STACK",
                                          (span / 2., span - 5.5), kind="mezz-header"))
    # A face-to-face fit reflects the row coordinate. Copper compensates for
    # that reflection, so pin 1 on the carrier meets pin 2 on this card.
    for pin, net in enumerate(STACK_NETS, 1):
        _connect(design.nets, net, "JSTACK", ((pin - 1) ^ 1) + 1)
    for number, at in enumerate(((span - 5., 7.), (5., span - 6.), (span - 5., span - 6.)), 1):
        ref = f"MH{number}"
        design.components.append(bl.Component(ref, bl.mount_hole(), "M3 GND", at, kind="mount-hole"))
        _connect(design.nets, "GND", ref, 1)
    return _route(design)


def landing_net(thruster, field):
    return {"sensor_5v": "VCC", "sensor_return": "GND", "shield": "GND"}.get(
        field, None if field is None else f"{thruster}/{field}")


@lru_cache(maxsize=1)
def backplane():
    """Routed power fanout, service headers and ten separated harness landings."""
    socket = socket_card().design
    span = socket.width
    parts, nets = [], {}
    component_models = {}

    def fit(ref, footprint, value, at, signals, *, kind="header", model=None):
        parts.append(bl.Component(ref, footprint, value, at, kind=kind))
        for pin, net in enumerate(signals, 1):
            _connect(nets, net, ref, pin)
        if model is not None:
            component_models[ref] = {"value_si": model}

    dx, dy = CARD_OFFSET_MM
    fit("JSTACK", bl.mezzanine(8), "KEYED STACK", (dx + span / 2., dy + 5.5), STACK_NETS, kind="mezz-socket")
    for number, part in enumerate(p for p in socket.components if p.kind == "mount-hole"):
        px, py = part.at
        fit(f"MH{number}", bl.mount_hole(), "M3 GND", (dx + px, dy + span - py), ("GND",), kind="mount-hole")
    fit("JPACK", bl.idc(2), "4S PACK", (12., 52.), ("BAT_IN", "GND"))
    for index, (label, _, rail, _, _, _) in enumerate(REGULATORS, 1):
        fit(f"JREG{index}", bl.idc(4), label.upper() + " REGULATOR", (31., 29. + 16. * index),
            ("BAT_IN", "GND", rail, "GND"))
    fit("JPOWER", bl.idc(8), "DRIVER POWER", (50., 45.),
        ("BAT_IN", "GND", "COIL_12V", "GND", "VCC", "GND", "SERVO_6V", "GND"))
    fit("R1", bl.axial(), "39K", (14., 31.), ("BAT_IN", "voltage"), kind="resistor", model=39_000.)
    fit("R2", bl.axial(), "10K", (32., 31.), ("voltage", "GND"), kind="resistor", model=10_000.)
    fit("JJIG", bl.idc(6), "CLOCK / BATTERY TEST", (56., 56.),
        ("CLKIN", "GND", "voltage", "GND", "VCC", "GND"))
    fit("JCAM", bl.idc(10), "CAMERAS", (143., 31.),
        (*[f"camera_{i}" for i in range(1, 7)], "VCC", "GND", "VCC", "GND"))
    fit("JARM", bl.idc(10), "ARM SERVO", (143., 43.),
        (*[f"arm_signal_{i}" for i in range(1, 7)], "SERVO_6V", "GND", "SERVO_6V", "GND"))
    fit("JLEG", bl.idc(8), "LANDING STRUTS", (143., 55.),
        ("leg_front", "leg_left", "leg_right", "SERVO_6V", "GND", "SERVO_6V", "GND", None))
    fit("JTOOL", bl.idc(8), "TANK / SAMPLER", (143., 67.),
        ("tank_1", "tank_2", "tank_3", "hose_motor", "VCC", "SERVO_6V", "GND", "GND"))

    # Pads behind each outbound ribbon let a probe reach the signal from the
    # top while the ribbon is plugged in. Each otherwise open pin has no trace.
    test_lands = bl.Footprint("Ribbon_Probe_Lands", [
        bl.Pad(pad.number, pad.x, np.copysign(4.445, pad.y), size=1.05, drill=0., face="top")
        for pad in bl.idc(len(RIBBON_SIGNALS)).pads
    ], (13., 5.), 0.)
    for index, name in enumerate(thrusters()):
        row, column = divmod(index, 5)
        x, y = 22.225 + 31.75 * column, 8.89 if row == 0 else 88.9
        signals = tuple(landing_net(name, field) for field in RIBBON_SIGNALS)
        fit(f"JTH{index + 1}", bl.idc(20), name.upper(), (x, y), signals)
        fit(f"TP{index + 1}", test_lands, "PROBE LANDS", (x, y), signals, kind="cpu-contact-pad")
    return _route(bl.Design("drone-avionics-backplane", *BACKPLANE_SIZE_MM, parts, nets,
                            title="DRONE AVIONICS", rules="coarse", component_models=component_models))


class AveragedRegulator(VSource):
    """The regulated DC port with input current coupled to its solved output power."""

    def __init__(self, circuit, inlet, outlet, ground, nominal, efficiency, name):
        super().__init__(circuit, outlet, ground, Vdc=nominal, name=name)
        self.inlet = self.lead("VIN", inlet)
        self.efficiency = efficiency

    def stamp_nonlinear(self, matrix, rhs, sample, state, dt):
        source_current = state["N"] + self.idx
        vin = state["node_voltage"](sample, self.inlet.net)
        if vin > 0. and sample[source_current] < 0.:
            inlet = _node_index(state, self.inlet.net)
            matrix[inlet - 1, source_current] -= self.Vdc / (vin * self.efficiency)


def power_test(job, load_ohms, soc=.8):
    """Measure the actual regulator pads and bench loads using the UPS cell law."""
    from battery_cells import CellBank
    from pcb_sim.pcb_sim import PCB, R

    if set(load_ohms) != {rail for _, _, rail, _, _, _ in REGULATORS}:
        raise ValueError("Supply a bench load for each of the three regulated rails")
    if not all(np.isfinite(load) and load > 0. for load in load_ohms.values()):
        raise ValueError("Bench loads must be positive resistances")
    circuit = PCB()
    ground = circuit.ground()
    nets = {name: ground if name == "GND" else circuit.net(name) for name in job.design.nets}
    contacts = {tuple(pad): nets[net] for net, pads in job.design.nets.items() for pad in pads}
    cell_bank = CellBank()
    cell_bank.add(PACK.name, PACK, soc=soc)
    ocv = cell_bank.open_circuit(PACK.name)
    source = circuit.net("cell-string")
    VSource(circuit, source, ground, Vdc=ocv)
    R(circuit, source, contacts["JPACK", "1"], PACK.r_ohm, name="cell string resistance")
    for ref in ("R1", "R2"):
        R(circuit, contacts[ref, "1"], contacts[ref, "2"], job.design.component_models[ref]["value_si"], name=ref)
    feeds = []
    for index, (_, model, rail, nominal, amps, efficiency) in enumerate(REGULATORS, 1):
        if nominal / load_ohms[rail] > amps:
            raise ValueError(f"{rail} load exceeds the bench model's rated range")
        ref = f"JREG{index}"
        inlet, outlet = contacts[ref, "1"], contacts[ref, "3"]
        landing = contacts[{"VCC": ("JJIG", "5"), "SERVO_6V": ("JPOWER", "7"), "COIL_12V": ("JPOWER", "3")}[rail]]
        if inlet is not nets["BAT_IN"] or outlet is not landing or outlet is not nets[rail]:
            raise ValueError(f"{ref} lacks its routed inlet or landing")
        AveragedRegulator(circuit, inlet, outlet, ground, nominal, efficiency, model)
        R(circuit, landing, ground, load_ohms[rail], name=f"{rail} bench load")
        feeds.append((rail, outlet, efficiency))
    sim = circuit.build_sim(480.)
    solved = sim.step()
    volts = lambda net: sim.node_voltage(solved, net)  # noqa: E731
    pack_v = volts(nets["BAT_IN"])
    readings = {rail: {"volts": volts(outlet), "amps": volts(outlet) / load_ohms[rail]}
                for rail, outlet, _ in feeds}
    divider_ohms = sum(job.design.component_models[ref]["value_si"] for ref in ("R1", "R2"))
    expected_input_power = sum(readings[rail]["volts"] * readings[rail]["amps"] / efficiency
                               for rail, _, efficiency in feeds) + pack_v ** 2 / divider_ohms
    pack_a = (ocv - pack_v) / PACK.r_ohm
    if not np.isclose(pack_v * pack_a, expected_input_power, rtol=1e-5):
        raise ValueError("Input power failed to balance with the three loaded rails")
    return {"pack_v": pack_v, "pack_a": pack_a, "rails": readings,
            "calculated_input_w": expected_input_power, "voltage_sense_v": volts(nets["voltage"])}


def service_stack(carrier_pickup, socket_pickup, *, opened=False):
    """Use the Fabricator pickup workpieces in the assembled or service position."""
    from connector_bin import _box, _tube, ribbon_cable
    from fab_process import workpiece_mesh
    from fabricator import pan_screw, standoff
    from light_table_parts import _contact, _machine, _port
    from machines import MachineLine
    from print_labels import decal
    from ups_parts import CELL_32700, MODELS, _batteries

    identity = "drone-avionics"
    assembly = _machine(identity, "Drone avionics", "Two inward-facing wiring boards on a metal service frame.")
    x, y, z = np.eye(3)
    m_job, m_board = carrier_pickup
    d_job, d_board = socket_pickup
    for job, board in ((m_job, m_board), (d_job, d_board)):
        revision = bl.fabrication_key(bl.fabrication_files(job))
        fitted = {p.ref for p in job.design.components if p.requires_placement}
        if board.where != "done" or board.fabrication_key != revision or set(board.soldered) != fitted:
            raise ValueError(f"{job.design.name} needs its completed Fabricator pickup workpiece")
    if (m_job.design.name, d_job.design.name) != ("drone-avionics-backplane", "drone-socket-stack"):
        raise ValueError("Use the matched avionics backplane and socket card")

    def fit(part, parent=None):
        assembly.parts.append(part)
        if parent is not None:
            assembly.lines.append(_contact(part.identity + ".seat", parent.identity, part.identity))
        return part

    base = np.array((0., .015, 0.))
    dx, dy = np.array(CARD_OFFSET_MM) * .001
    span = d_job.design.height * .001
    daughter_origin = base + dx * x + STACK_GAP_M * y - (dy + span) * z
    dv = z
    if opened:
        daughter_origin = np.array((.218, .012, -.025))
        dv = -z
    daughter_normal = np.cross(x, dv)
    m_name, d_name = f"{identity}.backplane", f"{identity}.socket"
    for job, board, name, origin, v in ((m_job, m_board, m_name, base, -z),
                                        (d_job, d_board, d_name, daughter_origin, dv)):
        pieces = workpiece_mesh(job, replace(board, stage="finished"), name, origin, x, v)
        for part in pieces:
            fit(part, pieces[0] if part is not pieces[0] else None)
    parts = {part.identity: part for part in assembly.parts}
    lower, upper = parts[m_name], parts[d_name]
    lower.attributes.update(service_module="backplane", fabricated_revision=m_board.fabrication_key)
    upper.attributes.update(service_module="socket", fabricated_revision=d_board.fabrication_key)
    spine = fit(_box(f"{identity}.frame", (.086, .004, -.049), (.089, .003, .052), np.eye(3),
                     "black_anodize", role="heat-spreading-frame"))
    for number, hole in enumerate(part for part in d_job.design.components if part.kind == "mount-hole"):
        hx, hy = np.asarray(hole.at) * .001
        at = base + (dx + hx) * x - (dy + span - hy) * z
        foot = fit(standoff(f"{identity}.foot_{number}", at - .008 * y, y, .0064), spine)
        assembly.lines.append(_contact(foot.identity + ".board", foot.identity, lower.identity))
        stud = fit(standoff(f"{identity}.stack_post_{number}", at, y, STACK_GAP_M), lower)
        if not opened:
            assembly.lines.append(_contact(stud.identity + ".board", stud.identity, upper.identity))
        screw = daughter_origin + hx * x + hy * dv - .0016 * daughter_normal
        fit(pan_screw(f"{identity}.socket_screw_{number}", screw, -daughter_normal), upper)

    def contacts(job, name, origin, v, ref, *, reach):
        parent = parts[f"{name}.{ref}"]
        part = next(component for component in job.design.components if component.ref == ref)
        normal = np.cross(x, v)
        for pad in part.footprint.pads:
            px, py = bl._pad_xy(part, pad)
            _port(parent, pad.number, "electrical-contact",
                  origin + .001 * (px * x + py * v) + reach * normal, normal,
                  .00045, mating=False, role="connector-pin")
        return parent

    def wire(name, a, b, net):
        assembly.lines.append(MachineLine(f"{identity}.{name}", a.part, b.part, constraint="electrical",
                                          radius=.00025, material="copper", circuit_identity=net,
                                          attributes={"a_port": a.identity, "b_port": b.identity, "in_view": False}))

    a = contacts(m_job, m_name, base, -z, "JSTACK", reach=bl.SOCKET_HEIGHT * .001)
    b = contacts(d_job, d_name, daughter_origin, dv, "JSTACK", reach=bl.HEADER_PLASTIC * .001)
    carrier_lands, socket_lands = ({tuple(landing): net for net, landings in job.design.nets.items()
                                   for landing in landings} for job in (m_job, d_job))
    for index, net in enumerate(STACK_NETS):
        mate = index ^ 1
        if carrier_lands.get(("JSTACK", str(index + 1))) != net or socket_lands.get(("JSTACK", str(mate + 1))) != net:
            raise ValueError(f"Stack connector pin {index + 1} has the wrong circuit on a fabricated pad")
        if net is not None and not opened:
            first, second = a.ports[index], b.ports[mate]
            if not np.allclose(first.position, second.position, atol=1e-9):
                raise ValueError(f"Stack connector pin {index + 1} misses its physical mate")
            wire(f"stack-pin-{index + 1}", first, second, net)

    # The existing rack UPS cells are cylinders laid flat in a tray.
    spec = {**MODELS["ups-1000-lfp"], "pack": {"kind": "cells", "series": PACK.series,
            "parallel": PACK.parallel, "across": PACK.cells, "rows": 1}}
    tray, _, _ = _batteries(f"{identity}.pack", spec, {"y0": .004}, .010, .102)
    for part in tray:
        fit(part, tray[0] if part is not tray[0] else None)
        parts[part.identity] = part
    cell_ports = []
    for index in range(PACK.cells):
        cell = parts[f"{identity}.pack.cell_{index}"]
        toward_positive = cell.attributes["battery"]["positive_end"] * z
        for end, axis in (("minus", -toward_positive), ("plus", toward_positive)):
            _port(cell, end, "electrical-contact", np.asarray(cell.position) + .5 * CELL_32700["l"] * axis,
                  axis, .002, mating=False, role="cell-terminal")
        cell_ports.append(tuple(cell.ports))
    for index in range(PACK.cells - 1):
        strap = parts[f"{identity}.pack.strip_{index}_{index + 1}"]
        first, second = cell_ports[index][1], cell_ports[index + 1][0]
        for pin, terminal in enumerate((first, second), 1):
            _port(strap, str(pin), "electrical-contact", terminal.position, y, .001,
                  mating=False, role="bus-strap-contact")
            wire(f"series-{index}-{pin}", terminal, strap.ports[-1], f"pack-series-{index + 1}")
    packet = contacts(m_job, m_name, base, -z, "JPACK", reach=.009)
    for index, (end, net, cell) in enumerate((("positive_terminal", "BAT_IN", cell_ports[-1][1]),
                                              ("negative_terminal", "GND", cell_ports[0][0]))):
        terminal = parts[f"{identity}.pack.strip_{end}"]
        _port(terminal, "pack", "electrical-contact", terminal.position, y, .001,
              mating=False, role="pack-terminal")
        wire(f"pack-end-{index + 1}", cell, terminal.ports[0], net)
        wire(f"pack-wire-{index + 1}", terminal.ports[0], packet.ports[index], net)
        p, q = np.asarray(terminal.position), np.asarray(packet.ports[index].position)
        fit(_tube(f"{identity}.battery-lead-{index + 1}", [p, p + .010 * y, q + .009 * y, q],
                  .0011, ("cable-band-red", "black-nylon")[index], role="battery-lead"))
    for index, (role, model, rail, nominal, capacity, efficiency) in enumerate(REGULATORS, 1):
        cx = .024 + (index - 1) * .041
        platform = fit(_box(f"{identity}.{role}-regulator", (cx, .011, -.132), (.015, .001, .019),
                            np.eye(3), "fr4-laminate", role="regulator-module", model=model,
                            regulator={"output_v": nominal, "bench_current_a": capacity, "efficiency": efficiency}))
        fit(_box(f"{platform.identity}.choke", (cx, .018, -.136), (.006, .006, .006), np.eye(3), "black_matte_paint",
                 role="ferrite-choke"),
            platform)
        fit(decal(f"{platform.identity}.legend", f"{nominal:g}V {role.upper()}",
                  (cx, .012, -.124), x, y, .0026, ink="silkscreen"), platform)
        header = contacts(m_job, m_name, base, -z, f"JREG{index}", reach=.009)
        mating = np.array((cx, .019, -.117))
        mouth = (header.ports[0].position + header.ports[-1].position) * .5
        for lead in ribbon_cable(f"{platform.identity}.loom", mouth, mating, x, pins=4):
            fit(lead)
        for pin, (net, source) in enumerate(zip(("BAT_IN", "GND", rail, "GND"), header.ports, strict=True)):
            at = mating + (source.position - mouth)
            _port(platform, str(pin + 1), "electrical-contact", at, y, .00045, mating=False, role="regulator-pin")
            wire(f"{role}-ribbon-{pin + 1}", source, platform.ports[-1], net)

    for index, name in enumerate(thrusters()):
        row, column = divmod(index, 5)
        header = contacts(m_job, m_name, base, -z, f"JTH{index + 1}", reach=.009)
        test = next(part for part in m_job.design.components if part.ref == f"TP{index + 1}")
        for pad, field in zip(test.footprint.pads, RIBBON_SIGNALS, strict=True):
            net = landing_net(name, field)
            if net is None:
                continue
            land = parts[f"{m_name}.pad_{test.ref}_{pad.number}_f"]
            px, py = bl._pad_xy(test, pad)
            land.attributes["probe_pin"] = {"group": m_name, "component": m_name,
                                             "part": header.identity, "pin": pad.number,
                                             "net": net, "label": field, "diagram_mm": [px, py]}
            _port(land, "contact", "electrical-contact", base + .001 * (px * x - py * z) + .00005 * y,
                  y, .0003, mating=False, role="probe-pin")
        mouth = (header.ports[0].position + header.ports[-1].position) * .5
        # A service fixture shows the as-planned harness ends along both banks.
        remote = np.array((.018 + .043 * column, .017, .190 if row == 0 else -.200))
        tail = fit(_box(f"{identity}.{name}.harness-breakout", remote - .006 * y, (.015, .005, .007),
                        np.eye(3), "black-nylon", role="keyed-ribbon-breakout", thruster=name))
        fit(decal(f"{tail.identity}.legend", name.upper(), remote - .001 * y, x, y, .0028, ink="silkscreen"), tail)
        for lead in ribbon_cable(f"{identity}.{name}.ribbon", mouth, remote, x, pins=len(RIBBON_SIGNALS),
                                 lift=.034 + .002 * (index % 5)):
            fit(lead)
        for pin, (field, source) in enumerate(zip(RIBBON_SIGNALS, header.ports, strict=True), 1):
            _port(tail, str(pin), "electrical-contact", remote + source.position - mouth, y, .00045,
                  mating=False, role="thruster-breakout-pin")
            net = landing_net(name, field)
            if net is not None:
                wire(f"{name}-lead-{pin}", source, tail.ports[-1], net)
    return assembly
