"""Three analog error and compensation channels for the drone card cage."""

from functools import lru_cache

import numpy as np

import board_layout as bl
from drone_avionics import _connect
from drone_carousel import Bay, CARD_HEIGHT_MM, CARD_WIDTH_MM, LOGIC_PINS


AXES = ("throttle", "pitch", "yaw")
SELECT_LINES = tuple(f"SELECT_A{bit}" for bit in range(4))
ADDRESS_BITS = tuple(f"BANK_ID{bit}" for bit in range(4))
MONITOR_LINES = tuple(f"MONITOR_{axis.upper()}" for axis in AXES)
ADDRESS_PINS = (*SELECT_LINES, "SELECT_ENABLE", MONITOR_LINES[0], "LOGIC_RETURN", "VCC",
                *MONITOR_LINES[1:], None, "LOGIC_RETURN")
# LM358 sections in DIP-8, each with output, inverting and noninverting pins.
SECTIONS = ((1, 2, 3), (7, 6, 5))
# CD74HC85E A/B comparator input pins, least significant bit first.
COMPARE_A, COMPARE_B = (10, 12, 13, 15), (9, 11, 14, 1)
# CD74HC4066E analog terminals and their individual enable inputs.
MONITOR_SWITCHES = ((1, 2, 13), (3, 4, 5), (8, 9, 6))


def _design(seat, addressed):
    width = CARD_WIDTH_MM
    parts, nets, values = [], {}, {}

    def fit(ref, part, value, signals, *, at=None, kind="header", edge="", model=None):
        parts.append(bl.Component(ref, part, value, at, kind=kind, edge=edge))
        for pin, net in enumerate(signals, 1):
            _connect(nets, net, ref, pin)
        if model is not None:
            values[ref] = {"value_si": model}

    def component(ref, spec, a, b, at):
        value, label, footprint, kind = spec
        fit(ref, footprint, label, (a, b), at=at, kind=kind, model=value)

    def resistor(ohms, label):
        return ohms, label, bl.axial(7.62), "resistor"

    def capacitor(farads, label):
        return farads, label, bl.disc(2.54), "capacitor"

    def stage(ref, index, out, minus, plus):
        for pin, net in zip(SECTIONS[index], (out, minus, plus), strict=True):
            _connect(nets, net, ref, pin)

    clean = tuple(LOGIC_PINS.get(pin) for pin in range(1, 21))
    fit("E1", bl.edge_fingers(20), "LOGIC POWER", clean, edge="bottom", kind="")
    inputs = tuple(f"{axis}_{signal}" for axis in AXES for signal in ("setpoint", "feedback", "drive_request"))
    service_x = 45.72 if seat == 1 else 8.89
    fit("J1", bl.idc(12), "ANALOG CONTROL", (*inputs, "BIAS", "LOGIC_RETURN", "LOGIC_RETURN"),
        at=(service_x, 123.19) if addressed else None)
    if addressed:
        parts[-1].rot = 90.
    equal = resistor(10e3, "10K")
    low_z = resistor(1e3, "1K")
    component("RREF1", low_z, "VCC", "BIAS", (7.62, 5.08))
    component("RREF2", low_z, "BIAS", "LOGIC_RETURN", (45.72, 5.08))

    for channel, axis in enumerate(AXES, 1):
        center = 8.89 + 17.78 * (channel - 1)
        stem = f"R{channel}"
        device = f"U{channel}"
        fit(device, bl.dip(8), "LM358N", (), at=(center, 40.64), kind="ic")
        _connect(nets, "VCC", device, 8)
        _connect(nets, "LOGIC_RETURN", device, 4)
        component(f"C{channel}B", capacitor(100e-9, "100nF"), "VCC", "LOGIC_RETURN", (center, 33.02))
        command, measured, drive = (f"{axis}_{signal}" for signal in ("setpoint", "feedback", "drive_request"))
        em, ep, error, summing = (f"{axis}_{node}" for node in ("diff_m", "diff_p", "error", "sum"))
        stage(device, 0, error, em, ep)
        stage(device, 1, drive, summing, "BIAS")
        for number, (a, b) in enumerate(((command, em), (measured, ep), (error, em), ("BIAS", ep)), 1):
            component(f"{stem}{number}", equal, a, b, (center, 43.18 + 3.81 * number))
        # The DC input and series RC input feed an inverting summer. Its RC
        # feedback gives finite low-frequency gain and a filtered D branch.
        component(f"{stem}P", equal, error, summing, (center, 29.21))
        component(f"C{channel}D", capacitor(100e-9, "100nF"), error, f"{axis}_diff", (center, 25.4))
        component(f"{stem}D", resistor(22e3, "22K"), f"{axis}_diff", summing, (center, 21.59))
        component(f"{stem}F", equal, drive, f"{axis}_int", (center, 17.78))
        component(f"C{channel}I", capacitor(470e-9, "470nF"), f"{axis}_int", summing, (center, 13.97))
        component(f"{stem}I", resistor(100e3, "100K"), f"{axis}_int", summing, (center, 10.16))

    for fitted_part in parts:
        if fitted_part.at is not None and fitted_part.ref != "J1":
            x, y = fitted_part.at
            fitted_part.at = (x, (1.39 if addressed else 2.) * y)

    if addressed:
        fit("JADDR", bl.idc(12), "BANK SELECT / MONITOR", ADDRESS_PINS, at=(service_x, 99.06))
        parts[-1].rot = 90.
        fit("JID", bl.mezzanine(8, female=False), "BANK ADDRESS",
            tuple(net for bit in ADDRESS_BITS for net in (bit, "VCC")),
            at=(34.29 if seat == 1 else 20.32, 85.09), kind="mezz-header")
        device_x = width - service_x
        fit("U4", bl.dip(16), "CD74HC85E", (), at=(device_x, 120.), kind="ic")
        parts[-1].rot = 90.
        fit("U5", bl.dip(14), "CD74HC4066E", (), at=(device_x, 94.), kind="ic")
        parts[-1].rot = 90.
        for bit, (select, strap, pin_a, pin_b) in enumerate(zip(SELECT_LINES, ADDRESS_BITS, COMPARE_A, COMPARE_B), 1):
            _connect(nets, select, "U4", pin_a)
            _connect(nets, strap, "U4", pin_b)
            component(f"RA{bit}", equal, strap, "LOGIC_RETURN", (27., 89. + 5. * bit))
        # Only the equality output can close a monitor switch. Disable via the
        # cascade-equality input and keep both other cascade inputs low.
        for pin, net in ((2, "LOGIC_RETURN"), (3, "SELECT_ENABLE"), (4, "LOGIC_RETURN"),
                         (6, "BANK_SELECTED"), (8, "LOGIC_RETURN"), (16, "VCC")):
            _connect(nets, net, "U4", pin)
        for pin, net in ((7, "LOGIC_RETURN"), (12, "LOGIC_RETURN"), (14, "VCC")):
            _connect(nets, net, "U5", pin)
        component("REN", equal, "SELECT_ENABLE", "LOGIC_RETURN", (27., 114.))
        for index, (axis, monitor, (source, sink, enable)) in enumerate(zip(AXES, MONITOR_LINES, MONITOR_SWITCHES), 1):
            tap = f"{axis}_monitor_tap"
            component(f"RM{index}", low_z, f"{axis}_drive_request", tap, (8.89 + 17.78 * (index - 1), 8.))
            for pin, net in ((source, tap), (sink, monitor), (enable, "BANK_SELECTED")):
                _connect(nets, net, "U5", pin)
        component("C4B", capacitor(100e-9, "100nF"), "VCC", "LOGIC_RETURN", (device_x, 133.))
        component("C5B", capacitor(100e-9, "100nF"), "VCC", "LOGIC_RETURN", (device_x, 107.))

    name = "drone-carousel-addressed-pid" if addressed else "drone-carousel-analog-control"
    return bl.Design(name, width, CARD_HEIGHT_MM, parts, nets, title="3 AXIS ANALOG CONTROL",
                     rules="coarse-socket", component_models=values,
                     keepout=[] if addressed else [(0., 0., width, CARD_HEIGHT_MM - 14.)],
                     planes={"LOGIC_RETURN": 1, "VCC": 2} if addressed else {})


@lru_cache(maxsize=2)
def control_card(seat=1):
    """Route the existing op-amp control card in its original upper seat."""
    return Bay("logic", 1, seat).fit(_design(seat, False))


@lru_cache(maxsize=2)
def pid_card(seat=1):
    """Route the lower deck PID. Addressing reads the drive without gating it."""
    return Bay("power", 1, seat).fit(_design(seat, True))


def address_jumpers(machine, job, address, identity, origin, u, v):
    """Fit four-bit address shunts on the completed card's JID pin pairs."""
    from connector_bin import _box
    from light_table_parts import _contact, _port
    from machines import MachineLine

    if type(address) is not int or not 0 <= address < 2 ** len(ADDRESS_BITS):
        raise ValueError("Bank address must fit the four address bits")
    x, y = np.asarray(u), np.asarray(v)
    n = np.cross(x, y)
    origin = np.asarray(origin)
    part, = (component for component in job.design.components if component.ref == "JID")
    pads = {int(number): (px, py) for ref, number, px, py, *_ in job.pads if ref == part.ref}
    installed = {item.identity: item for item in machine.parts}
    header = installed[f"{identity}.{part.ref}"]
    header.attributes.update(bank_address=address, address_shunts=[bit for bit in range(4) if address & (1 << bit)])
    termini = {}
    for number in pads:
        metal = installed[f"{header.identity}_pin_{number}"]
        land = installed[f"{identity}.pad_{part.ref}_{number}_f"]
        _port(metal, "land", "electrical-contact", metal.position, n, .0003, mating=False)
        _port(land, "solder", "electrical-contact", land.position, n, .0003, mating=False)
        net = ADDRESS_BITS[(number-1)//2] if number % 2 else "VCC"
        machine.lines.append(MachineLine(f"{header.identity}.wire_{number}", land.identity, metal.identity,
                                         constraint="electrical", radius=.00025, material="tinned-copper",
                                         circuit_identity=f"{identity}.{net}", attributes={
                                             "a_port": land.ports[-1].identity, "b_port": metal.ports[-1].identity,
                                             "in_view": False, "structural_participation": False}))
        termini[number] = metal.ports[-1]
    for bit in range(len(ADDRESS_BITS)):
        if not address & (1 << bit):
            continue
        pins = (2 * bit + 1, 2 * bit + 2)
        a, b = (np.asarray(pads[pin]) * .001 for pin in pins)
        middle = (a + b) / 2.
        at = origin + middle[0] * x + middle[1] * y + .0044 * n
        key = f"{identity}.JID_shunt_{bit}"
        jumper = _box(key, at, (.00115, .00230, .00110), np.stack((x, y, n)),
                      "black-nylon", role="address-shunt", jumper={"ref": part.ref, "pins": list(pins)})
        machine.parts.append(jumper)
        machine.lines.append(_contact(key + ".seat", header.identity, jumper.identity))
        a_port, b_port = (termini[pin] for pin in pins)
        machine.lines.append(MachineLine(key + ".bridge", a_port.part, b_port.part,
                                         constraint="electrical", radius=.00025, material="tinned-copper",
                                         circuit_identity=f"{identity}.{ADDRESS_BITS[bit]}",
                                         attributes={"a_port": a_port.identity, "b_port": b_port.identity,
                                                     "in_view": False, "structural_participation": False}))
