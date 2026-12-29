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
import ups_chips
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
FLAG_F = Signal("f64", 1, 1, STEP_HZ, "fraction")        # a duty cycle, 0..1
RELAYS = Signal("i32", 4, 1, STEP_HZ, "relays")         # input, line side, inverter side, AVR tap (-1, 0, +1)
BUTTONS = Signal("i32", 4, 1, STEP_HZ, "buttons")       # POWER, MODE, AVR, DISPLAY/TEST
SERIAL = Signal("i32", 1, 1, STEP_HZ, "serial-bytes")
EXTERNAL = Signal("f64", 2, 1, STEP_HZ, "volts-ohms")   # what's on the EXT BATTERY port: open circuit, resistance
#: a mains circuit at an outlet or the cord: its RMS volts (the circuit cable joins the strip into this table)
MAINS = Signal("f64", 1, 1, STEP_HZ, "mains")


def _ups_attrs(mesh):
    a = (getattr(mesh, "attributes", None) or {}).get("ups")
    if not a:
        raise ValueError(f"{mesh.identity} is not a UPS")
    return a


def _panel(mesh):
    """the mesh's panel parts by what they are: {kind: [identity]}, read off their attributes, never guessed."""
    out = {}
    for p in mesh.parts:
        a = p.attributes or {}
        kind = None
        if "mains_input" in a:
            kind = "mains_in"
        elif "ups_outlet" in a:
            kind = "backed" if a["ups_outlet"]["backed"] else "pass_through"
        elif p.part_role == "control-button":
            kind = "buttons"
        elif "seven_segment" in a:
            kind = "display"
        elif a.get("connector") == "8P":
            kind = "network"
        elif a.get("connector") == "DE-9":
            kind = "serial"
        elif a.get("connector") == "Anderson-SB50":
            kind = "external_battery"
        if kind:
            out.setdefault(kind, []).append(p.identity)
    return out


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
    import ups_schematic
    comps = ups_schematic.components_of(mesh)
    readouts = ups_circuit.readouts_of(mesh)
    STATS = Signal("f64", len(ups_chips.STAT_COLUMNS), 1, STEP_HZ, "stats")
    SEGMENTS = Signal("i32", ups_chips.DIGITS, 1, STEP_HZ, "segments")
    SPI = Signal("i32", 1, ups_chips.DIGITS, STEP_HZ * ups_chips.DIGITS, "spi-words")
    LEDS = Signal("f64", len(ups_chips.LEDS), 1, STEP_HZ, "leds")
    bank = ups_circuit.Bank([mesh])

    def refs(*kinds, side=None):
        return [c.ref for c in comps if c.kind in kinds and (side is None or c.side == side)]

    def py(name, function, pins, **settings):
        """a prototype chip in a socket: nodus's interpreted Python row runs ups_chips.<function>."""
        return Chip(name, "python", pins, source=f"ups_chips:{function}",
                    settings={k: float(v) for k, v in settings.items()})

    conditioner = Board("conditioner", [
        Chip("ac_path", "linear", (
            Pin("line", "in", MAINS), Pin("relays", "in", RELAYS), Pin("inverter_v", "in", VRMS),
            Pin("tripped", "in", FLAG), Pin("charge_w", "in", WATTS), Pin("dc_draw_a", "in", AMPS),
            Pin("bus_v", "in", VOLTS),
            Pin("out", "out", MAINS), Pin("pass_through", "out", MAINS), Pin("inlet_v", "out", VRMS),
            Pin("filtered_v", "out", VRMS),
            Pin("out_v", "out", VRMS), Pin("line_a", "out", AMPS), Pin("load_w", "state", WATTS),
            Pin("line_draw_w", "out", WATTS)),
            source="ups_circuit.ac_path (the AC network, read off the mesh's components)",
            settings={"line_hz": ups_circuit.LINE_HZ,
                      "components": refs("F", "K", "L", "C", "MOV", "T", "BRIDGE", "CHARGER", side="ac")}),
        py("line_sense", "line_sense", (
            Pin("filtered_v", "in", VRMS), Pin("out_v", "in", VRMS),
            Pin("line_sense", "state", VRMS), Pin("out_sense", "state", VRMS)), gain=1.0, window=0.5),
        py("breaker", "breaker", (Pin("line_a", "in", AMPS), Pin("tripped", "state", FLAG)),
           rating_a=bank.rating_a, trip_factor=ups_circuit.TRIP_FACTOR),
    ], [
        # Sense utility on the protected inlet before K1, including during battery operation.
        Trace("ac_path.inlet_v", ("line_sense.filtered_v",)),
        Trace("ac_path.out_v", ("line_sense.out_v",)),
        Trace("ac_path.line_a", ("breaker.line_a",)),
    ])
    inverter = Board("inverter", [
        py("bridge", "bridge", (
            Pin("enable", "in", FLAG), Pin("load_w", "in", WATTS), Pin("bus_v", "in", VOLTS),
            Pin("out_sense", "in", VRMS),
            Pin("inverter_v", "out", VRMS), Pin("dc_draw_a", "out", AMPS), Pin("duty", "state", FLAG_F)),
           nominal_v=ups_circuit.NOMINAL_V, efficiency=bank.efficiency),
        Chip("dc_path", "linear", (
            Pin("ocv", "in", VOLTS), Pin("dc_draw_a", "in", AMPS), Pin("charge_a", "in", AMPS),
            Pin("relays", "in", RELAYS),
            Pin("external", "in", EXTERNAL), Pin("bus_v", "state", VOLTS), Pin("battery_a", "out", AMPS),
            Pin("external_a", "out", AMPS)),
            source="ups_circuit.dc_path (the DC network, read off the mesh's components)",
            settings={"components": refs("R", "C", "BATTERY", side="dc") + refs("BRIDGE", "CHARGER")}),
        py("battery", "battery", (
            Pin("battery_a", "in", AMPS), Pin("ocv", "state", VOLTS), Pin("soc", "state", SOC)),
           chemistry=0 if bank.chemistry == "agm" else 1, series=bank.series, ah=bank.ah, peukert=bank.peukert,
           dt=1.0 / STEP_HZ),
    ])
    charger = Board("charger", [
        py("charger", "charger", (
            Pin("enable", "in", FLAG), Pin("ocv", "in", VOLTS),
            Pin("charge_a", "out", AMPS), Pin("charge_w", "out", WATTS)),
           charge_cv=bank.charge_cv, charge_cc=bank.charge_cc, pack_r=bank.pack_r, conversion=0.88),
    ])
    control = Board("control", [
        py("mcu", "mcu", (
            Pin("line_sense", "in", VRMS), Pin("out_sense", "in", VRMS), Pin("bus_v", "in", VOLTS),
            Pin("battery_a", "in", AMPS), Pin("soc", "in", SOC), Pin("load_w", "in", WATTS),
            Pin("tripped", "in", FLAG), Pin("buttons", "in", BUTTONS),
            Pin("stats", "out", STATS), Pin("serial", "out", SERIAL), Pin("leds", "out", LEDS),
            Pin("relays", "state", RELAYS), Pin("inverter_enable", "state", FLAG),
            Pin("charger_enable", "state", FLAG), Pin("shutdown", "state", FLAG)),
           transfer_lo=ups_circuit.TRANSFER[0], transfer_hi=ups_circuit.TRANSFER[1],
           avr_boost=ups_circuit.AVR_BOOST, avr_buck=ups_circuit.AVR_BUCK, avr_hyst=ups_circuit.AVR_HYST,
           cutoff=bank.cutoff, watts=bank.watts, usable_wh=bank.usable_wh, efficiency=bank.efficiency,
           line_hz=ups_circuit.LINE_HZ),
        py("display_adapter", "display_adapter", (Pin("stats", "in", STATS), Pin("spi", "out", SPI)),
           **ups_chips.readout_settings(readouts)),
    ], [
        Trace("mcu.stats", ("display_adapter.stats",)),
        # crossing to other boards
        Trace("mcu.relays", ("ac_path.relays", "dc_path.relays")),
        Trace("mcu.inverter_enable", ("bridge.enable",)),
        Trace("mcu.charger_enable", ("charger.enable",)),
        Trace("display_adapter.spi", ("led_driver.spi",)),
        Trace("mcu.leds", ("indicators.leds",)),
    ])
    display = Board("display", [
        py("led_driver", "led_driver", (Pin("spi", "in", SPI), Pin("segments", "state", SEGMENTS)),
           brightness=12),
        py("indicators", "indicators", (Pin("leds", "in", LEDS), Pin("lit", "out", LEDS))),
    ])
    conditioner.traces += [
        Trace("line_sense.line_sense", ("mcu.line_sense",)),
        Trace("line_sense.out_sense", ("mcu.out_sense", "bridge.out_sense")),
        Trace("ac_path.load_w", ("bridge.load_w", "mcu.load_w")),
        Trace("breaker.tripped", ("ac_path.tripped", "mcu.tripped")),
    ]
    inverter.traces += [
        Trace("bridge.inverter_v", ("ac_path.inverter_v",)),
        Trace("bridge.dc_draw_a", ("dc_path.dc_draw_a", "ac_path.dc_draw_a")),
        Trace("dc_path.bus_v", ("bridge.bus_v", "mcu.bus_v", "ac_path.bus_v")),
        Trace("dc_path.battery_a", ("battery.battery_a", "mcu.battery_a")),
        Trace("battery.soc", ("mcu.soc",)),
        Trace("battery.ocv", ("dc_path.ocv", "charger.ocv")),
    ]
    charger.traces += [Trace("charger.charge_a", ("dc_path.charge_a",)),
                       Trace("charger.charge_w", ("ac_path.charge_w",))]
    boards = [conditioner, inverter, charger, control, display]
    chips = {c.name: c for b in boards for c in b.chips}

    def ribbon(name, a_board, b_board, pins, carries, fixed, *, part="", kind="idc"):
        """lay the carried traces on consecutive free conductors, the rest grounds (between signals, as IDC wants)."""
        taken = set(fixed)
        layout = {}
        for writer in carries:                 # each signal on a run of adjacent conductors, clear of the fixed
            c, p = writer.split(".")
            lanes = chips[c].pin(p).signal.lanes
            first = next((k for k in range(1, pins - lanes + 2)
                          if all(j not in taken for j in range(k, k + lanes))), None)
            if first is None:
                raise ValueError(f"{name}: {writer} does not fit its {pins} conductors")
            layout[writer] = first
            taken.update(range(first, first + lanes))
        grounds = tuple(k for k in range(1, pins + 1) if k not in taken)
        return Ribbon(name, a_board, b_board, pins, layout, grounds, dict(fixed), part, kind)

    def idc(board, carries, fixed):
        part, pins = ribbons_in_mesh.get(board, ("", {"inverter": 16, "display": 16}.get(board, 10)))
        return ribbon(f"ribbon_{board}", "control", board, pins, carries, fixed, part=part)

    ribbons = [
        idc("conditioner", ("mcu.relays", "line_sense.line_sense", "line_sense.out_sense", "ac_path.load_w",
                            "breaker.tripped"),
            {9: "+12V relays", 10: "GND"}),
        idc("inverter", ("mcu.inverter_enable", "dc_path.bus_v", "dc_path.battery_a", "battery.soc", "mcu.relays"),
            {15: "+5V", 16: "GND"}),
        idc("charger", ("mcu.charger_enable",), {9: "+5V", 10: "GND"}),
        idc("display", ("display_adapter.spi", "mcu.leds"), {3: "SCK", 5: "LATCH", 15: "+5V", 16: "GND"}),
        # power between the power boards: wire harnesses on Molex housings (declared; not drawn yet)
        ribbon("harness_inverter_conditioner", "inverter", "conditioner", 8,
               ("bridge.inverter_v", "bridge.dc_draw_a", "line_sense.out_sense", "ac_path.load_w", "dc_path.bus_v"),
               {7: "L", 8: "N"}, kind="harness"),
        ribbon("harness_charger_inverter", "charger", "inverter", 6,
               ("battery.ocv", "charger.charge_a"), {5: "BAT+", 6: "BAT-"}, kind="harness"),
        ribbon("harness_charger_conditioner", "charger", "conditioner", 4,
               ("charger.charge_w",), {3: "L", 4: "N"}, kind="harness"),
    ]

    # the panel's connectors, from the mesh's own parts: a kind the mesh lacks is no connector
    pins = {"mains_in": ("ac_path.line", "mains-cord"), "backed": ("ac_path.out", "iec-c13"),
            "pass_through": ("ac_path.pass_through", "iec-c13"), "display": ("led_driver.segments", "segment-display"),
            "buttons": ("mcu.buttons", "panel-buttons"), "network": ("mcu.serial", "rj45"),
            "serial": ("mcu.serial", "de9"), "external_battery": ("dc_path.external", "anderson-sb50")}
    connectors = []
    for kind, idents in _panel(mesh).items():
        pin, ckind = pins[kind]
        for k, ident in enumerate(idents):
            if kind in ("display", "buttons") and k:
                continue                     # one connector for the whole readout window, the button row
            name = kind if kind in ("mains_in", "display", "buttons", "network", "serial", "external_battery") \
                else f"{kind}_{k}"
            connectors.append(Connector(name, pin, ident, ckind))
    return Machine(model, boards, connectors, "realtime", ribbons)


def check(mesh, machine: Machine):
    """the invariants between the UPS's mesh and its boards: every connector is a part of the mesh; every readout
    the panel shows is a column the MCU reports; every IDC ribbon is the mesh's own; every component the linear
    chips name is a component of the mesh's schematic."""
    import ups_schematic
    ids = {p.identity for p in mesh.parts}
    bad = [c.name for c in machine.connectors if c.part not in ids]
    if bad:
        raise ValueError(f"{machine.name}: connectors with no part: {bad}")
    shown = [c for c, _, _ in ups_circuit.readouts_of(mesh)]
    unreported = [c for c in shown if c not in ups_chips.STAT_COLUMNS]
    if unreported:
        raise ValueError(f"{machine.name}: readouts no chip writes: {unreported}")
    undrawn = [r.name for r in machine.ribbons if r.kind == "idc" and r.part not in {i.rsplit(".", 1)[0] for i in ids}]
    if undrawn:
        raise ValueError(f"{machine.name}: IDC ribbons not in the mesh: {undrawn}")
    refs = {c.ref for c in ups_schematic.components_of(mesh)}
    for chip in machine.chips().values():
        stray = [r for r in chip.settings.get("components", ()) if r not in refs]
        if stray:
            raise ValueError(f"{machine.name}: {chip.name} names components not on the boards: {stray}")


def plan(model="ups-1500-vrla"):
    mesh = ups_parts.ups(model)
    machine = ups_machine(mesh)
    check(mesh, machine)
    return pcb.plan(pcb.Bench([machine]))


if __name__ == "__main__":
    for m in ups_parts.MODELS:
        print(plan(m).describe())
        print()
