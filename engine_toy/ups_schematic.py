"""The UPS's schematic: every component on its boards with a reference, a value, its nodes and how it runs.

Each component is a part of the mesh (ups_parts names the part; `annotate` writes the component onto it as its
`circuit` attribute), so the circuit is read off the machine, and the parts on the cards are the circuit:

  ref      the schematic reference (K1, L1, CX1, Q1 ...), printed on the board's silkscreen beside the part
  kind     how it runs (RUNS below)
  value    its value (ohms, henries, farads, a ratio, a rating), or its part number for a chip
  nodes    the nets it joins (conductor names; "0" is neutral on the AC side and battery minus on the DC side)
  side     "ac" (phasors at the line frequency), "dc" (the battery side), "logic" (no solve), "chip" (a row)
  driven   for a switching part, the logic line that sets it: mcu.relays[k], mcu.inverter_enable, ...

RUNS: what the solver does with each kind
  solver    R, L, C, T (ideal ratio; an autotransformer's taps chosen by its relays), F (a fuse or breaker: a
            switch that opens past its rating), K (relay contacts: a switch set by its coil's logic line),
            MOV (open in steady state: it only clamps a surge), BATTERY (open-circuit volts and resistance),
            BRIDGE (MOSFETs switching a bus: averaged, so the group is one source of the bus times its duty,
            with its legs' on-resistance in series; each MOSFET a member), CHARGER (an averaged converter: a
            current into the battery, its power drawn from the line)
  logic     relay coils, buttons: their state is a bit, no solve
  indicator LEDs: a diode lit from a logic line (no solve: their current is the driver's business)
  chip      the MCU, the LED driver, the crystal, the buzzer: rows (or, prototyped, python chips in sockets)
  data      the network jack's and serial port's internals: drawn for looks, the data handed off as integers
"""
from __future__ import annotations

from dataclasses import dataclass, field

SOLVER = ("R", "L", "C", "T", "F", "K", "MOV", "BATTERY", "BRIDGE", "CHARGER")
KINDS = SOLVER + ("logic", "indicator", "chip", "data")
#: a MOSFET's on-resistance (the TO-247s on the inverter bar), ohms
RDS_ON = 0.008


@dataclass
class Component:
    ref: str
    kind: str
    part: str                       # the mesh part's name after the machine's identity ("input_relay")
    nodes: tuple = ()
    value: object = None
    side: str = "ac"
    driven: str = ""
    board: str = ""
    note: str = ""
    members: tuple = ()             # a group's member parts (a bridge's MOSFETs)

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"{self.ref}: kind {self.kind!r} not in {KINDS}")


def schematic(model: str, spec: dict) -> list:
    """the components of a `spec` UPS (ups_parts.MODELS[model])."""
    units = spec["units"]
    lf = spec["inverter"] == "low-frequency"
    fets = 8 if lf else 4
    c = []
    add = lambda *a, **k: c.append(Component(*a, **k))       # noqa: E731
    # ---- the panel: the cord, the protection, the outlets
    add("F1", "F", "input_fuse" if spec["protection"][0] == "fuse" else "input_breaker", ("line", "inlet"), spec["protection"][1], board="panel",
        note={"fuse": "panel fuse", "push": "push-to-reset thermal breaker",
              "magnetic": "hydraulic-magnetic breaker"}[spec["protection"][0]])
    # ---- conditioner board: input relay, EMI filter, MOVs, AVR and its taps, the transfer relay
    b = "conditioner"
    add("K1", "K", "input_relay", ("inlet", "k1"), None, driven="mcu.relays[0]", board=b, note="input relay")
    add("L1", "L", "emi_choke", ("k1", "filt"), 1.0e-3, board=b, note="common-mode choke")
    add("CX1", "C", "x_cap_0", ("filt", "0"), 0.47e-6, board=b, note="X2 capacitor")
    add("CX2", "C", "x_cap_1", ("inlet", "0"), 0.47e-6, board=b, note="X2 capacitor")
    for k, (a, n) in enumerate((("inlet", "0"), ("inlet", "pe"), ("0", "pe"))):
        add(f"RV{k + 1}", "MOV", f"mov_{k}", (a, n), 180.0, board=b, note="metal-oxide varistor, 180 V")
    add("T1", "T", "avr_autotransformer", ("filt", "0", "avr", "0"),
        {"buck": 0.87, "through": 1.0, "boost": 1.15}, board=b, driven="K2,K3", note="AVR autotransformer")
    add("K2", "K", "avr_tap_relay_0", (), None, driven="mcu.relays[3]>0", board=b, note="AVR boost tap")
    add("K3", "K", "avr_tap_relay_1", (), None, driven="mcu.relays[3]<0", board=b, note="AVR buck tap")
    add("K4", "K", "transfer_relay", ("avr", "out", "inv"), None, driven="mcu.relays[1]", board=b,
        note="transfer relay: closed to the line side, open to the inverter")
    # ---- inverter board: the bridge, its bus capacitors, its transformer or choke
    b = "inverter"
    legs = 2 if lf else 1
    add("Q1-Q%d" % fets, "BRIDGE", "mosfet_0", ("bus", "0", "pri", "pri_n"), RDS_ON * 2 / legs,
        driven="mcu.inverter_enable", board=b, members=tuple(f"mosfet_{k}" for k in range(fets)),
        note=f"full bridge, {legs} MOSFET{'s' if legs > 1 else ''} a switch, averaged")
    caps = 3 if units == 1 else 4
    for k in range(caps):
        add(f"C{k + 1}", "C", f"bulk_cap_{k}", ("bus", "0"), 4700e-6 if units > 1 else 2200e-6, side="dc",
            board=b, note="bus capacitor")
    if lf:
        add("T2", "T", "output_transformer", ("pri", "pri_n", "inv", "0"), 120.0 / (0.70 * spec["bus_v"]),
            board=b, note="toroidal output transformer")
    else:
        add("T2", "T", "hf_transformer_0_core", ("pri", "pri_n", "hv", "0"), 340.0 / (0.95 * spec["bus_v"]),
            board=b, note="push-pull ferrite: the bus up to the HV bus")
        add("T3", "T", "hf_transformer_1_core", ("hv", "0", "inv_f", "0"), 0.5, board=b,
            note="second ferrite stage (paralleled windings)")
        add("L2", "L", "output_choke", ("inv_f", "inv"), 2.2e-3, board=b, note="output filter choke")
    # ---- charger board: rectifier, flyback, its switch, choke, caps, relay
    b = "charger"
    add("U1", "CHARGER", "charger_flyback_core", ("filt", "0", "bus", "0"), spec["chemistry"], board=b,
        members=("charger_flyback_core", "charger_bridge", "charger_switch", "charger_choke"),
        note="flyback charger, averaged: CC then CV into the string")
    add("D1-D4", "logic", "charger_bridge", (), "GBU8J", board=b, note="bridge rectifier (inside U1's average)")
    add("Q9", "logic", "charger_switch", (), "TO-220", board=b, note="flyback switch (inside U1's average)")
    add("L3", "logic", "charger_choke", (), 0.22e-3, board=b, note="output choke (inside U1's average)")
    for k in range(2):
        add(f"C{10 + k}", "C", f"charger_cap_{k}", ("bus", "0"), 1000e-6, side="dc", board=b,
            note="charger output capacitor")
    add("K5", "K", "charger_relay", (), None, driven="mcu.charger_enable", board=b, note="charger enable")
    # ---- the battery string and its leads
    add("BT1", "BATTERY", "battery_0" if spec["pack"]["kind"] == "blocks" else "cell_0", ("cells", "0"),
        spec["chemistry"], side="dc", board="battery", note="the battery string")
    add("W1", "R", "battery_lead_0", ("cells", "bus"), 0.004, side="dc", board="battery",
        note="battery leads, AWG 8, and the SB50 inside")
    if spec.get("external_battery"):
        add("BT2", "BATTERY", "external_battery", ("bus", "0"), "external", side="dc", board="battery",
            note="the external string on the EXT BATTERY port, on the bus beside the internal one: its open "
                 "circuit and its resistance (cells, harness) come in on the port; nothing plugged, it is open")
    # ---- control and display boards: chips and logic
    add("U2", "chip", "mcu", (), "MCU, 64-pin LQFP", board="control", note="the firmware")
    add("U3", "chip", "display_driver", (), "LED matrix driver", board="control", note="drives the readouts")
    add("Y1", "chip", "crystal", (), "16 MHz", board="control", note="MCU clock")
    add("BZ1", "chip", "buzzer", (), "piezo", board="control", note="alarm")
    add("PS1", "logic", "transformer", (), "auxiliary SMPS", board="supply",
        note="the logic boards' own supply (+5 V, +12 V relays), from the line or the bus")
    for k in range(2 if units > 1 else 1):
        add(f"K{6 + k}", "K", f"outlet_group_relay_{k}", (), None, driven=f"mcu.relays[2]", board="control",
            note=f"backed outlet group {k + 1}")
    # ---- the panel's lamps and buttons, the data ports
    for name in ("online", "battery", "avr", "bypass", "fault"):
        if units == 1 and name == "bypass":
            continue
        add(f"LED_{name.upper()}", "indicator", f"led_status_{name}", (), None, driven=f"mcu.led_{name}",
            board="panel")
    for name in ("power", "mode", "avr", "display", "test"):
        add(f"SW_{name.upper()}", "logic", f"button_{name}", (), None, driven=f"mcu.buttons", board="panel")
    add("J1", "data", "network", (), "RJ45, 10/100 magnetics", board="panel")
    if units > 1:
        add("J2", "data", "serial", (), "DE-9 RS-232", board="panel")
    return c


def by_part(components) -> dict:
    out = {}
    for comp in components:
        for p in (comp.part,) + tuple(comp.members):
            out[p] = comp
    return out


def annotate(mesh, model: str, spec: dict) -> list:
    """write each component onto its mesh part (`circuit`), and check both ways: every component is a part of the
    mesh, and every component part of the mesh's boards is a component of the schematic."""
    comps = schematic(model, spec)
    parts = {p.identity.split(".", 1)[1]: p for p in mesh.parts if "." in p.identity}
    missing = [f"{c.ref} ({p})" for c in comps for p in (c.part,) + tuple(c.members) if p not in parts]
    if missing:
        raise ValueError(f"{model}: components with no part in the mesh: {missing}")
    owned = by_part(comps)
    loose = [n for n, p in parts.items() if p.part_role in ("component", "transformer")
             and not n.endswith(("_tab", "_top", "_bobbin")) and n not in owned]
    if loose:
        raise ValueError(f"{model}: parts on its boards in no component: {loose}")
    for name, comp in owned.items():
        p = parts[name]
        p.attributes = dict(p.attributes or {})
        p.attributes["circuit"] = {"ref": comp.ref, "kind": comp.kind, "value": comp.value,
                                   "nodes": list(comp.nodes), "side": comp.side, "driven": comp.driven,
                                   "board": comp.board, "note": comp.note,
                                   "member": name != comp.part}
    return comps


def components_of(mesh) -> list:
    """the components read back off a mesh: one Component a ref (members folded into their group)."""
    seen = {}
    for p in mesh.parts:
        c = (p.attributes or {}).get("circuit")
        if not c or c["member"]:
            continue
        seen[c["ref"]] = Component(c["ref"], c["kind"], p.identity.split(".", 1)[1], tuple(c["nodes"]),
                                   c["value"], c["side"], c["driven"], c["board"], c["note"])
    return list(seen.values())
