"""Motor and solenoid output stages for the lower deck of the drone carousel."""
from functools import lru_cache

import board_layout as bl
from drone_avionics import _connect
from drone_carousel import Bay, CARD_WIDTH_MM, CARD_HEIGHT_MM
from drone_electrical import MOTOR_BALLAST_OHMS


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
