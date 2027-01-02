"""Motor and solenoid output stages for the lower deck of the drone carousel."""
from functools import lru_cache

import numpy as np

import board_layout as bl
from drone_avionics import REGULATORS, AveragedRegulator, _connect
from drone_carousel import Bay, CARD_WIDTH_MM, CARD_HEIGHT_MM
from drone_electrical import MOTOR_BALLAST_OHMS


CONVERTER_INPUT = ("BAT_IN", "PACK_RETURN")
CONVERTER_RETURNS = {"VCC": "LOGIC_RETURN", "SERVO_6V": "SERVO_RETURN", "COIL_12V": "COIL_RETURN"}
# Board outlines in mm, without the optional upright terminal blocks.
REGULATOR_DIMENSIONS = {"D24V22F5": (17.8, 17.8, 8.), "D24V22F6": (17.8, 17.8, 8.),
                        "S18V20F12": (20.955, 43.18, 9.652)}


def _driver_layout(kind, seat):
    """Expose the command and load connectors separately on the service edge."""
    bay = Bay("power", 1, seat)
    parts = [bl.Component("E1", bl.edge_fingers(20), "SUPPLY", edge="bottom")]
    nets, models = {}, {}
    coil = kind == "coils"
    used = {"COIL_12V", "COIL_RETURN"} if coil else {"SERVO_6V", "SERVO_RETURN", "VCC"}
    for pin, net in bay.pins.items():
        if net in used:
            _connect(nets, net, "E1", pin)

    def fit(ref, package, value, signals, at=None, part_type="header", si=None):
        parts.append(bl.Component(ref, package, value, at, kind=part_type))
        for pin, net in enumerate(signals, 1):
            _connect(nets, net, ref, pin)
        if si is not None:
            models[ref] = {"value_si": si}

    if coil:
        supply, common = "COIL_12V", "COIL_RETURN"
        commands = ["S1_CMD", "S2_CMD", "S3_CMD"]
        outputs = ["S1_RET", "S2_RET", "S3_RET"]
        fit("U1", bl.dip(16), "ULN2003A", (*commands, *([common] * 5), supply, *([None] * 4), *reversed(outputs)),
            (26.67, 62.23), "ic")
        loads = [net for outlet in outputs for net in (supply, outlet)]
    else:
        supply, common = "SERVO_6V", "SERVO_RETURN"
        commands = [f"M{n}{sign}_CMD" for n in range(1, 4) for sign in ("+", "-")]
        loads = [f"M{n}{sign}" for n in range(1, 4) for sign in ("+", "-")]
        # The second half of U2 is disabled. Pins 4, 5, 12 and 13 carry the bridge return.
        for n in range(2):
            a = n * 4
            second = ("VCC", commands[2], loads[2], common, common, "M2_B", commands[3]) if n == 0 else (
                common, common, None, common, common, None, common)
            fit(f"U{n+1}", bl.dip(16), "L293D",
                ("VCC", commands[a], loads[a], common, common, f"M{1 + n*2}_B", commands[a+1], supply,
                 *second, "VCC"), (26.67, 38.1 + n * 45.72), "ic")
            fit(f"C{n+1}", bl.disc(), "100nF", ("VCC", common), (13.97, 46.99 + n * 45.72),
                "capacitor", 100e-9)
        for number, at in enumerate(((15.24, 53.34), (35.56, 53.34), (15.24, 98.06)), 1):
            fit(f"RB{number}", bl.axial(), "4R7 2W", (f"M{number}_B", f"M{number}-"), at,
                "resistor", MOTOR_BALLAST_OHMS)

    fit("C0", bl.radial(pitch=2.54), "10uF 25V", (supply, common), (26.67, 19.05), "capacitor", 10.e-6)
    fit("JLOAD", bl.idc(6), "LOAD PAIRS", loads)
    fit("JCMD", bl.idc(len(commands) + (1 if coil else 2)), "COMMAND", (*commands, common))
    design = bl.Design(f"drone-carousel-{kind}", CARD_WIDTH_MM, CARD_HEIGHT_MM, parts, nets,
                       title="COIL BANK" if coil else "TRIPLE MOTOR BRIDGE", rules="coarse-socket",
                       keepout=[(0., 0., CARD_WIDTH_MM, 106.)], component_models=models)
    return bay.fit(design)


@lru_cache(maxsize=2)
def driver_card(seat=1):
    return _driver_layout("motor", seat)


@lru_cache(maxsize=2)
def coil_card(seat=1):
    return _driver_layout("coils", seat)


def _regulator(rail):
    for spec in REGULATORS:
        if spec[2] == rail:
            return spec
    raise ValueError(f"No carousel converter for {rail!r}")


@lru_cache(maxsize=6)
def converter_card(rail, seat=1):
    """Carrier for a stock module, with distinct source, module and zone loom ports.

    The card edge only seats this board. It has no traces to the carousel's
    shared bus. Zone feeds leave the cable-side JOUT.
    """
    role, model, _, volts, _, _ = _regulator(rail)
    output = rail, CONVERTER_RETURNS[rail]
    service_x = 46.99 if seat == 1 else 6.35
    parts = [bl.Component("E1", bl.edge_fingers(20), "CARD RETAINER", edge="bottom")]
    nets, values = {}, {}

    def fit(ref, package, marking, signals, y, kind, value=None):
        parts.append(bl.Component(ref, package, marking, (service_x, y), kind=kind))
        for pin, net in enumerate(signals, 1):
            _connect(nets, net, ref, pin)
        if value is not None:
            values[ref] = {"value_si": value}

    fit("JIN", bl.idc(2), "4S PACK", CONVERTER_INPUT, 123., "header")
    fit("JOUT", bl.idc(2), f"{volts:g}V ZONE", output, 110., "header")
    fit("JREG", bl.idc(4), model, (*CONVERTER_INPUT, *output), 96., "header")
    for leg, signals, y in (("IN", CONVERTER_INPUT, 80.), ("OUT", output, 66.)):
        fit(f"C{leg}", bl.radial(pitch=2.54), "22uF 25V", signals, y, "capacitor", 22.e-6)
        fit(f"CB{leg}", bl.disc(2.54), "100nF", signals, y - 8., "capacitor", 100.e-9)

    design = bl.Design(f"drone-carousel-converter-{role}", CARD_WIDTH_MM, CARD_HEIGHT_MM, parts, nets,
                       title=f"{volts:g}V {role.upper()} CONVERTER", rules="coarse", component_models=values)
    return Bay("power", 1, seat).fit(design)


def install_converter(machine, job, rail, identity, origin, u, v):
    """Clip the stock regulator onto its carrier and fit the short JREG loom."""
    from connector_bin import _box, _tube, ribbon_cable
    from light_table_parts import _contact, _port
    from machines import MachineLine
    from print_labels import decal

    role, model, _, volts, rated_a, efficiency = _regulator(rail)
    dims = np.asarray(REGULATOR_DIMENSIONS[model])
    mount, = (part for part in job.design.components if part.ref == "JREG")
    header, = (part for part in machine.parts if part.identity == f"{identity}.{mount.ref}")
    width = job.design.width
    edge = dims[0] / 2. + .35
    center = width - edge if mount.at[0] > width / 2. else edge
    lo, hi = job.design.height_limit.top
    thickness = dims[2] + .2
    across = center + (-1. if hi > lo else 1.) * dims[0] / 2.
    clearance = lo + (hi - lo) * across / width - thickness
    if clearance < 0.:
        raise ValueError(f"{identity}: {model} needs {thickness:.2f} mm mounted height, clearance {clearance:.2f} mm")
    u, v, origin = np.asarray(u), np.asarray(v), np.asarray(origin)
    n = np.cross(u, v)
    axes = np.stack((u, v, n))
    site = origin + .001 * (center * u + 34. * v)
    key = f"{identity}.{role}_regulator"
    module = _box(key, site + .001 * n, (.0005 * dims[0], .0005 * dims[1], .0008), axes,
                  "fr4-laminate", role="regulator-module", model=model,
                  regulator={"output_v": volts, "bench_current_a": rated_a, "efficiency": efficiency,
                             "mounted_clearance_mm": clearance})
    machine.parts.append(module)
    machine.lines.append(_contact(key + ".seat", identity, key))

    def install(part):
        machine.parts.append(part)
        machine.lines.append(_contact(part.identity + ".seat", key, part.identity))

    scale = np.minimum(dims[:2] / (18., 18.), (1.0, 1.4))
    for name, dx, dy, x, y, z, material, part_role in (
            ("choke", -2.3, -2.0, 4.4, 3.6, (thickness - 1.8) / 2., "black_matte_paint", "ferrite-choke"),
            ("switch", 4.6, -.8, 2.1, 2.3, 1.3, "black-nylon", "power-switch"),
            ("filter", 1.3, 5.9, 4.7, 1.5, 1.6, "tinned-copper", "converter-filter")):
        at = site + .001 * (dx * scale[0] * u + dy * scale[1] * v + (1.8 + z) * n)
        install(_box(f"{key}.{name}", at, (.001 * x, .001 * y, .001 * z), axes, material, role=part_role))
    for sign in (-1, 1):
        install(_box(f"{key}.clip_{sign}", site + sign * (.0005 * dims[1] + .0005) * v + .0014 * n,
                     (.004, .0010, .0014), axes, "black-nylon", role="regulator-retainer"))
    install(decal(f"{key}.legend", f"{volts:g}V", site + .006 * v + .00183 * n, u, n, .002, ink="pad-white"))

    # JREG presents separate wires to the stock converter's two ends. Both
    # return conductors land at module ground, with no carrier-plane short.
    mouth = np.mean([port.position for port in header.ports], axis=0)
    plug = ribbon_cable(f"{key}.loom", mouth, mouth - .03 * v, -u, pins=4, end_axes=(axes, axes))[0]
    machine.parts.append(plug)
    machine.lines.append(_contact(plug.identity + ".seat", header.identity, plug.identity))
    bearing = (1. if mount.at[0] <= width / 2. else -1.) * u
    for index, net in enumerate((*CONVERTER_INPUT, rail, CONVERTER_RETURNS[rail]), 1):
        source, = (port for port in header.ports if port.identity.rsplit(".", 1)[-1] == str(index))
        offset = index - 2.5
        at = site + .0021 * offset * u + (.0005 * dims[1] - .0015) * v + .0018 * n
        _port(module, str(index), "electrical-contact", at, n, .0004, mating=False, role="regulator-pin")
        _port(plug, str(index), "electrical-contact", source.position, -n, .0004, mating=False, role="plug-contact")
        install(_tube(f"{key}.lead_{index}", (source.position, np.asarray(source.position) - .009 * v,
                                             at + .007 * v + .0018 * n + .002 * bearing, at),
                      .00065, "cable-band-red" if index in (1, 3) else "cable-band-black", role="regulator-lead"))
        machine.lines.append(MachineLine(f"{key}.mate_{index}", header.identity, plug.identity,
                                         constraint="electrical", radius=.00025, material="copper",
                                         circuit_identity=f"{identity}.{net}", attributes={
                                             "a_port": source.identity, "b_port": plug.ports[-1].identity,
                                             "in_view": False, "structural_participation": False}))
        machine.lines.append(MachineLine(f"{key}.feed_{index}", plug.identity, module.identity,
                                         constraint="electrical", radius=.00025, material="copper",
                                         circuit_identity=f"{identity}.{net}", attributes={
                                             "a_port": plug.ports[-1].identity, "b_port": module.ports[-1].identity,
                                             "in_view": False, "structural_participation": False}))


def measure_converter(job, rail, load_ohms, *, soc=.8):
    """Loaded DC check of the card pads with the installed averaged module law."""
    from battery_cells import CellBank
    from drone_electrical import PACK
    from pcb_sim.pcb_sim import C, PCB, R, VSource

    _, model, _, nominal, rated_a, efficiency = _regulator(rail)
    if job.unrouted or not np.isfinite(load_ohms) or load_ohms <= 0. or nominal / load_ohms > rated_a:
        raise ValueError("Use routed converter copper and a positive load within its bench limit")
    winding_return = CONVERTER_RETURNS[rail]
    expected = {"JIN": CONVERTER_INPUT, "JOUT": (rail, winding_return),
                "JREG": (*CONVERTER_INPUT, rail, winding_return)}
    contacts = {(ref, pin): net for net, pads in job.design.nets.items() for ref, pin in pads}
    for ref, nets in expected.items():
        if tuple(contacts[ref, str(pin)] for pin in range(1, len(nets)+1)) != nets:
            raise ValueError(f"{ref} lacks its ordered pack and zone conductors")

    circuit = PCB()
    ground = circuit.ground()
    # The purchased module joins its two returns internally. Keep their
    # PCB and loom pad identities separate for inspection.
    nets = {net: ground if net in ("PACK_RETURN", winding_return) else circuit.net(net) for net in job.design.nets}
    def pad(ref, pin):
        return nets[contacts[ref, str(pin)]]
    bank = CellBank()
    bank.add(PACK.name, PACK, soc=soc)
    open_v = bank.open_circuit(PACK.name)
    pack = circuit.net("cell-string")
    VSource(circuit, pack, ground, Vdc=open_v, name="Pack OCV")
    R(circuit, pack, pad("JIN", 1), PACK.r_ohm, name="Cell string resistance")
    for ref, data in job.design.component_models.items():
        C(circuit, pad(ref, 1), pad(ref, 2), data["value_si"], name=ref)
    AveragedRegulator(circuit, pad("JREG", 1), pad("JREG", 3), pad("JREG", 2), nominal, efficiency, model)
    R(circuit, pad("JOUT", 1), pad("JOUT", 2), load_ohms, name="Zone bench load")
    sim = circuit.build_sim(480.)
    for _ in range(10):
        solved = sim.step()
    vin = sim.node_voltage(solved, pad("JIN", 1))
    vout = sim.node_voltage(solved, pad("JOUT", 1))
    ain = (open_v - vin) / PACK.r_ohm
    aout = vout / load_ohms
    if not np.isclose(vin * ain, vout * aout / efficiency, rtol=1e-5):
        raise ValueError("Pack and loaded output power do not balance in the averaged module law")
    return {"model": model, "pack_v": vin, "pack_a": ain, "volts": vout, "amps": aout}
