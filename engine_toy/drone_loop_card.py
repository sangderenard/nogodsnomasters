"""Three analog error and compensation channels for the drone card cage."""

from functools import lru_cache

import board_layout as bl
from drone_avionics import _connect
from drone_carousel import Bay, CARD_HEIGHT_MM, CARD_WIDTH_MM, LOGIC_PINS


AXES = ("throttle", "pitch", "yaw")
# LM358 sections in DIP-8, each with output, inverting and noninverting pins.
SECTIONS = ((1, 2, 3), (7, 6, 5))


@lru_cache(maxsize=2)
def control_card(seat=1):
    """Route an op-amp control card with the same power edge and pull envelope as the CPU."""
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
    fit("J1", bl.idc(12), "ANALOG CONTROL", (*inputs, "BIAS", "LOGIC_RETURN", "LOGIC_RETURN"))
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

    design = bl.Design("drone-carousel-analog-control", width, CARD_HEIGHT_MM, parts, nets,
                       title="3 AXIS ANALOG CONTROL", rules="coarse-socket", component_models=values)
    for component in parts:
        if component.at is not None:
            x, y = component.at
            component.at = (x, 2. * y)
    design.keepout = [(0., 0., width, CARD_HEIGHT_MM - 14.)]
    return Bay("logic", 1, seat).fit(design)
