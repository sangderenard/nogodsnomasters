"""A rack UPS as boards: its chips, the traces between them, the ribbons and harnesses that carry them.

Read off the UPS's mesh (ups_parts): its five boards, the IDC ribbons from the control board to each of the others
(their pin counts are the mesh's headers), and its panel connectors. Every chip says which kind it is and so how it
lowers to a row of the UPS's one table:

  conditioner board  ac_path         LINEAR  the power path at the line frequency, solved for its steady state:
                                             line, input relay, EMI filter, AVR autotransformer and its taps, the
                                             transfer relay, the inverter's output winding, the backed outlets'
                                             load, the line's draw for the charger or the PFC (ups_circuit.ac_network)
                     line_sense      sympy   attenuator and true-RMS converter: the line and output volts to the MCU
  inverter board     bridge          sympy   the inverter's regulation: output volts from its enable, its draw on
                                             the DC bus from the load it carries and its efficiency
                     dc_path         LINEAR  the battery side: string, leads, the inverter's draw, the charger
                                             (ups_circuit.dc_network); the bus volts carried a step (its capacitors)
                     battery         sympy   charge from current (Peukert), open-circuit volts from charge
  charger board      charger         sympy   constant current to its limit, then constant voltage
  control board      mcu             sympy   the line window, AVR taps with hysteresis, transfer, low-battery
                                             shutdown, buttons, the stats; its relay and enable lines latched (state)
                     display_adapter NODUS   the stats to every readout's segment masks, sent to the display
                                             board's LED driver as an SPI frame: a row tool of its own (a lookup and
                                             a format: no law), the first Nodus chip on a board we have built
  display board      led_driver      sympy   a multiplexing LED driver: the SPI frame into lit segments, its colour
                                             and brightness held; the segments the front panel's readouts light

What crosses from one board to another rides a conductor: logic on the IDC ribbons (a conductor a lane, grounds
between, the SPI clock and latch and the +5 V rail named), power on wire harnesses on Molex housings. The SPI frame
is why the display ribbon is 16 pins and not one conductor a segment: 17 masks go as one serial lane.

The step behind these chips is prototyped in ups_circuit (PROTOTYPE, numpy and AbstractTensor): it is what each row
is to be built from and checked against, not Nodus content.
"""
from __future__ import annotations

import pcb
import ups_circuit
import ups_parts
from pcb import Board, Chip, Connector, Machine, Pin, Ribbon, Signal, Trace

#: the control rate: a half cycle of the line (steady state between, no transients)
STEP_HZ = 2 * ups_circuit.LINE_HZ
VRMS = Signal("f64", 1, 1, STEP_HZ, "volts-rms")
AMPS = Signal("f64", 1, 1, STEP_HZ, "amps")
WATTS = Signal("f64", 1, 1, STEP_HZ, "watts")
VOLTS = Signal("f64", 1, 1, STEP_HZ, "volts")
SOC = Signal("f64", 1, 1, STEP_HZ, "charge")
FLAG = Signal("bool", 1, 1, STEP_HZ, "enable")
RELAYS = Signal("i32", 4, 1, STEP_HZ, "relays")         # input, line side, inverter side, AVR tap (-1, 0, +1)
BUTTONS = Signal("i32", 4, 1, STEP_HZ, "buttons")       # POWER, MODE, AVR, DISPLAY/TEST
STATS = Signal("f64", len(ups_circuit.READOUTS), 1, STEP_HZ, "stats")
#: the readouts' digits, one mask each, and the same masks as an SPI frame on one lane
DIGITS = sum(len(fmt.format(0.0)) for _, fmt in ups_circuit.READOUTS)
SEGMENTS = Signal("i32", DIGITS, 1, STEP_HZ, "segments")
SPI = Signal("i32", 1, DIGITS, STEP_HZ * DIGITS, "spi-words")
SERIAL = Signal("i32", 1, 1, STEP_HZ, "serial-bytes")
#: a mains circuit at an outlet or the cord: its RMS volts (the circuit cable joins the strip into this table)
MAINS = Signal("f64", 1, 1, STEP_HZ, "mains")


def _ups_attrs(mesh):
    a = (getattr(mesh, "attributes", None) or {}).get("ups")
    if not a:
        raise ValueError(f"{mesh.identity} is not a UPS")
    return a


def _ribbon_parts(mesh):
    """{board: (ribbon identity, pins)} from the mesh's ribbons."""
    out = {}
    for p in mesh.parts:
        route = (p.attributes or {}).get("ribbon_route")
        if route:
            out[route["to"]] = (p.identity.rsplit(".", 1)[0] if p.identity.count(".") > 1 else p.identity,
                                route["pins"])
    return out


def ups_machine(mesh) -> Machine:
    a = _ups_attrs(mesh)
    model = a["model"]
    spec = ups_parts.MODELS[model]
    units = spec["units"]
    ribbons_in_mesh = _ribbon_parts(mesh)

    conditioner = Board("conditioner", [
        Chip("ac_path", "linear", (
            Pin("line", "in", MAINS), Pin("relays", "in", RELAYS), Pin("inverter_v", "in", VRMS),
            Pin("out", "out", MAINS), Pin("pass_through", "out", MAINS), Pin("filtered_v", "out", VRMS),
            Pin("out_v", "out", VRMS), Pin("load_w", "state", WATTS), Pin("line_draw_w", "out", WATTS)),
            source="ups_circuit.ac_network", settings={"line_hz": ups_circuit.LINE_HZ,
                                                       "taps": dict(ups_circuit.TAP)}),
        Chip("line_sense", "sympy", (
            Pin("filtered_v", "in", VRMS), Pin("out_v", "in", VRMS),
            Pin("line_sense", "out", VRMS), Pin("out_sense", "out", VRMS)),
            source="true-RMS converter (prototype: ups_circuit.step)"),
    ], [
        Trace("ac_path.filtered_v", ("line_sense.filtered_v",)),
        Trace("ac_path.out_v", ("line_sense.out_v",)),
    ])
    inverter = Board("inverter", [
        Chip("bridge", "sympy", (
            Pin("enable", "in", FLAG), Pin("load_w", "in", WATTS), Pin("bus_v", "in", VOLTS),
            Pin("inverter_v", "out", VRMS), Pin("dc_draw_a", "out", AMPS)),
            source="inverter regulation (prototype: ups_circuit.step)",
            settings={"efficiency": spec["efficiency"], "topology": spec["inverter"]}),
        Chip("dc_path", "linear", (
            Pin("ocv", "in", VOLTS), Pin("dc_draw_a", "in", AMPS), Pin("charge_a", "in", AMPS),
            Pin("external", "in", VOLTS), Pin("bus_v", "state", VOLTS), Pin("battery_a", "out", AMPS)),
            source="ups_circuit.dc_network"),
        Chip("battery", "sympy", (
            Pin("battery_a", "in", AMPS), Pin("ocv", "state", VOLTS), Pin("soc", "state", SOC)),
            source="charge and open-circuit volts (prototype: ups_circuit.Batch.ocv, PEUKERT)",
            settings={"chemistry": spec["chemistry"], "pack": dict(spec["pack"]), "bus_v": spec["bus_v"]}),
    ], [
        Trace("bridge.dc_draw_a", ("dc_path.dc_draw_a",)),
        Trace("battery.ocv", ("dc_path.ocv",)),
    ])
    charger = Board("charger", [
        Chip("charger", "sympy", (
            Pin("enable", "in", FLAG), Pin("bus_v", "in", VOLTS), Pin("charge_a", "out", AMPS)),
            source="CC/CV charger (prototype: ups_circuit.step)",
            settings={"c_rate": ups_parts.CHARGE_C[spec["chemistry"]]}),
    ])
    control = Board("control", [
        Chip("mcu", "sympy", (
            Pin("line_sense", "in", VRMS), Pin("out_sense", "in", VRMS), Pin("bus_v", "in", VOLTS),
            Pin("battery_a", "in", AMPS), Pin("soc", "in", SOC), Pin("load_w", "in", WATTS),
            Pin("buttons", "in", BUTTONS),
            Pin("relays", "state", RELAYS), Pin("inverter_enable", "state", FLAG),
            Pin("charger_enable", "state", FLAG), Pin("stats", "out", STATS), Pin("serial", "out", SERIAL)),
            source="the UPS's firmware (prototype: ups_circuit.step)",
            settings={"mode": a["mode"], "avr": a["avr"], "transfer_v": ups_circuit.TRANSFER,
                      "avr_v": (ups_circuit.AVR_BOOST, ups_circuit.AVR_BUCK, ups_circuit.AVR_HYST)}),
        Chip("display_adapter", "nodus", (
            Pin("stats", "in", STATS), Pin("spi", "out", SPI)),
            source="row tool: the readouts' format and glyph lookup (prototype: ups_circuit.display_adapter)",
            settings={"readouts": [n for n, _ in ups_circuit.READOUTS], "colour": a["display_colour"]}),
    ], [
        Trace("mcu.stats", ("display_adapter.stats",)),
        # crossing to other boards
        Trace("mcu.relays", ("ac_path.relays",)),
        Trace("mcu.inverter_enable", ("bridge.enable",)),
        Trace("mcu.charger_enable", ("charger.enable",)),
        Trace("display_adapter.spi", ("led_driver.spi",)),
    ])
    display = Board("display", [
        Chip("led_driver", "sympy", (
            Pin("spi", "in", SPI), Pin("segments", "state", SEGMENTS)),
            source="multiplexing LED driver", settings={"colour": a["display_colour"], "brightness": 12}),
    ])
    conditioner.traces += [
        Trace("line_sense.line_sense", ("mcu.line_sense",)),
        Trace("line_sense.out_sense", ("mcu.out_sense",)),
        Trace("ac_path.load_w", ("bridge.load_w", "mcu.load_w")),
    ]
    inverter.traces += [
        Trace("bridge.inverter_v", ("ac_path.inverter_v",)),
        Trace("dc_path.bus_v", ("bridge.bus_v", "charger.bus_v", "mcu.bus_v")),
        Trace("dc_path.battery_a", ("battery.battery_a", "mcu.battery_a")),
        Trace("battery.soc", ("mcu.soc",)),
    ]
    charger.traces += [Trace("charger.charge_a", ("dc_path.charge_a",))]
    boards = [conditioner, inverter, charger, control, display]
    chips = {c.name: c for b in boards for c in b.chips}

    def ribbon(name, a_board, b_board, pins, carries, fixed, *, part="", kind="idc"):
        """lay the carried traces on consecutive free conductors, the rest grounds (between signals, as IDC wants)."""
        free = [k for k in range(1, pins + 1) if k not in fixed]
        layout, at = {}, 0
        for writer in carries:
            c, p = writer.split(".")
            lanes = chips[c].pin(p).signal.lanes
            if at + lanes > len(free):
                raise ValueError(f"{name}: {writer} does not fit its {pins} conductors")
            layout[writer] = free[at]
            at += lanes
        return Ribbon(name, a_board, b_board, pins, layout, tuple(free[at:]), dict(fixed), part, kind)

    def idc(board, carries, fixed):
        part, pins = ribbons_in_mesh.get(board, ("", {"inverter": 16, "display": 16}.get(board, 10)))
        return ribbon(f"ribbon_{board}", "control", board, pins, carries, fixed, part=part)

    ribbons = [
        idc("conditioner", ("mcu.relays", "line_sense.line_sense", "line_sense.out_sense", "ac_path.load_w"),
            {9: "+12V relays", 10: "GND"}),
        idc("inverter", ("mcu.inverter_enable", "dc_path.bus_v", "dc_path.battery_a", "battery.soc"),
            {15: "+5V", 16: "GND"}),
        idc("charger", ("mcu.charger_enable",), {9: "+5V", 10: "GND"}),
        idc("display", ("display_adapter.spi",), {3: "SCK", 5: "LATCH", 15: "+5V", 16: "GND"}),
        # power between the power boards: wire harnesses on Molex housings (declared; not drawn yet)
        ribbon("harness_inverter_conditioner", "inverter", "conditioner", 6,
               ("bridge.inverter_v", "ac_path.load_w"), {5: "L", 6: "N"}, kind="harness"),
        ribbon("harness_charger_inverter", "charger", "inverter", 4,
               ("charger.charge_a", "dc_path.bus_v"), {3: "BAT+", 4: "BAT-"}, kind="harness"),
    ]

    connectors = [
        Connector("mains_in", "ac_path.line", f"{model}.input_cord", "mains-cord"),
        Connector("backed", "ac_path.out", f"{model}.outlet_backed", "iec-c13"),
        Connector("pass_through", "ac_path.pass_through", f"{model}.outlet_bypass", "iec-c13"),
        Connector("display", "led_driver.segments", f"{model}.readouts", "segment-display"),
        Connector("buttons", "mcu.buttons", f"{model}.front_buttons", "panel-buttons"),
        Connector("network", "mcu.serial", f"{model}.rj45", "rj45"),
    ]
    if units > 1:
        connectors.append(Connector("serial", "mcu.serial", f"{model}.serial", "de9"))
    if spec["external_battery"]:
        connectors.append(Connector("external_battery", "dc_path.external", f"{model}.sb50", "anderson-sb50"))
    return Machine(model, boards, connectors, "realtime", ribbons)


def plan(model="ups-1500-vrla"):
    mesh = ups_parts.ups(model)
    return pcb.plan(pcb.Bench([ups_machine(mesh)]))


if __name__ == "__main__":
    for m in ups_parts.MODELS:
        print(plan(m).describe())
        print()
