"""The power room: the machines of the building's power chain (power_chain_law), and the room that joins them.

  transfer switch    a grey NEMA 1 wall enclosure: the three source lamps (UTILITY, GENERATOR, INVERTER), the
                     mode selector (AUTO, or a source held), its board carrying power_chain_law; conduit enters at
                     the bottom (utility, generator inlet, inverter) and leaves at the top (the load)
  inverter/charger   a wall unit, finned on its sides: its lamps (INVERT, CHARGE, FAULT), the DC lugs underneath for
                     the bank's cables, a knockout for its AC conduit
  generator          a portable open-frame generator: the tubular frame on two wheels, the engine with its finned
                     head and recoil start, the alternator, the fuel tank across the top, the muffler, and its panel
                     (ON/OFF, the output breaker, an hour meter, two 5-20R receptacles and the cord's twist-lock)
  power room         a wall: the generator's inlet box, the transfer switch, the inverter/charger over a 48 V string
                     of car batteries, the duplex outlet the rack's strip plugs into, EMT between them; the
                     generator on the floor, corded to its inlet
"""
from __future__ import annotations

import math

import numpy as np

import car_battery
import conduit_parts as emt
import connector_bin as cbin
import led_parts
from light_table_parts import _contact, _machine
from light_table_scene import Placement, compose
from machines import MachinePart
from modular_assembly import AssembledMachine

AX = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
GREY = "beige-wrinkle-paint"


def _box(identity, centre, half, material, role="structure", **attrs):
    return cbin._box(identity, centre, half, AX, material, role=role, **attrs)


def _drum(identity, at, axis, r, length, material, **attrs):
    return cbin._lathe(identity, at, axis, [[0.0, 0.0], [0.0, r], [length, r], [length, 0.0]], material,
                       role=attrs.pop("role", "structure"), segments=32, **attrs)


def _enclosure(m, ident, w, h, d, *, material=GREY, hull="front-panel"):
    """A wall enclosure from the wall (z = 0) out: back, sides, top and bottom, and its door -> the door's face z."""
    hw, hh = 0.5 * w, 0.5 * h
    m.parts.append(_box(f"{ident}.back", (0.0, 0.0, 0.0008), (hw, hh, 0.0008), material, hull="wrapper"))
    for name, c, half in (("left", (-hw + 0.0008, 0.0, 0.5 * d), (0.0008, hh, 0.5 * d)),
                          ("right", (hw - 0.0008, 0.0, 0.5 * d), (0.0008, hh, 0.5 * d)),
                          ("top", (0.0, hh - 0.0008, 0.5 * d), (hw, 0.0008, 0.5 * d)),
                          ("bottom", (0.0, -hh + 0.0008, 0.5 * d), (hw, 0.0008, 0.5 * d))):
        m.parts.append(_box(f"{ident}.{name}", c, half, material, hull="wrapper"))
    door = _box(f"{ident}.door", (0.0, 0.0, d + 0.001), (hw + 0.002, hh + 0.002, 0.001), material,
                hull=hull)
    m.parts.append(door)
    for sy in (-1, 1):                              # the hinges on the left, the latch on the right
        m.parts.append(_drum(f"{ident}.hinge_{'b' if sy < 0 else 't'}", (-hw - 0.003, sy * (hh - 0.04) - 0.02, d),
                             (0.0, 1.0, 0.0), 0.003, 0.04, "steel-plate"))
    m.parts.append(_drum(f"{ident}.latch", (hw - 0.025, 0.0, d + 0.002), (0.0, 0.0, 1.0), 0.008, 0.006,
                         "steel-plate"))
    return door, d + 0.002


def transfer_switch():
    ident = "transfer-switch"
    m = _machine(ident, "Automatic transfer switch",
                 "Utility, generator or battery inverter to the panel, chosen automatically: utility when it is "
                 "good, the generator once it has run good for its dwell, else the inverter.")
    w, h, d = 0.30, 0.40, 0.12
    door, face = _enclosure(m, ident, w, h, d)
    m.parts.append(_box(f"{ident}.board", (0.0, -0.02, 0.03), (0.11, 0.14, 0.0008), "fr4-laminate", "circuit-board",
                        law={"module": "power_chain_law", "stages": ["transfer", "supply"], "rows": "frame"}))
    for k, (name, colour, text) in enumerate((("utility", "green", "UTILITY"), ("generator", "amber", "GENERATOR"),
                                              ("inverter", "blue", "INVERTER"))):
        led = led_parts.led(ident, f"{name}_lamp", -0.08 + 0.08 * k, 0.12, face, colour,
                            {"column": f"{name}_lamp", "threshold": 0.5}, label=text)
        m.parts.append(led)
    # the mode selector: a big pointer knob, AUTO and each source held
    knob = cbin._lathe(f"{ident}.mode", (0.0, 0.03, face), (0.0, 0.0, 1.0),
                       [[0.0, 0.0], [0.0, 0.022], [0.006, 0.022], [0.008, 0.020], [0.008, 0.0]], "black_matte_paint",
                       role="control-knob", segments=40, control_role="mode", control_label="MODE",
                       control_positions=["AUTO", "UTILITY", "GENERATOR", "INVERTER"], law_column="mode")
    bar = cbin._box(f"{ident}.mode_bar", (0.0, 0.03, face + 0.012), (0.004, 0.020, 0.004), AX, "black_matte_paint")
    m.parts += [knob, bar]
    m.lines += [_contact(f"{ident}.door_holds_mode", door.identity, knob.identity),
                _contact(f"{ident}.mode_bar_on", knob.identity, bar.identity)]
    m.parts.append(_box(f"{ident}.nameplate", (0.0, -0.11, face + 0.0003), (0.09, 0.03, 0.0003), "aluminium",
                        label_region={"center_m": [0.0, -0.11, face + 0.0006], "half_extent_m": [0.085, 0.025],
                                      "normal": [0.0, 0.0, 1.0]}, control_label="TRANSFER SWITCH 30A 120/240V"))
    m.document = {"knockouts": {"bottom": [-0.09, 0.0, 0.09], "top": [0.0]}, "size": [w, h, d]}
    return m


def inverter_charger():
    ident = "inverter-charger"
    m = _machine(ident, "Inverter/charger", "A 48 V sine inverter and its charger in one wall unit: the bank in "
                                             "through its DC lugs, 120 V out through its conduit.")
    w, h, d = 0.36, 0.26, 0.16
    door, face = _enclosure(m, ident, w, h, d, material="black_matte_paint", hull="door")
    for side in (-1, 1):                              # the fins down each side
        for k in range(9):
            m.parts.append(_box(f"{ident}.fin_{'l' if side < 0 else 'r'}_{k}",
                                (side * (0.5 * w + 0.012), -0.11 + k * 0.0275, 0.5 * d), (0.012, 0.0012, 0.45 * d),
                                "aluminium", role="heatsink"))
    for k, (name, colour) in enumerate((("invert", "green"), ("charge", "amber"), ("fault", "red"))):
        m.parts.append(led_parts.led(ident, f"{name}_lamp", 0.10 + 0.03 * k, 0.09, face, colour,
                                     {"column": {"invert": "inverter_lamp", "charge": "utility_lamp",
                                                 "fault": "fault"}[name], "threshold": 0.5}, label=name.upper()))
    # the DC lugs underneath, + red and - black, on studs through the bottom
    for k, (pol, mat) in enumerate((("+", "cable-band-red"), ("-", "cable-band-black"))):
        x = -0.06 + 0.06 * k
        m.parts.append(_drum(f"{ident}.lug_{'pos' if pol == '+' else 'neg'}", (x, -0.5 * h, 0.08), (0.0, -1.0, 0.0),
                             0.009, 0.022, mat, role="dc-terminal", polarity=pol))
        m.parts.append(_drum(f"{ident}.stud_{'pos' if pol == '+' else 'neg'}", (x, -0.5 * h - 0.022, 0.08),
                             (0.0, -1.0, 0.0), 0.004, 0.012, "tinned-copper"))
    m.document = {"lugs": {"+": [-0.06, -0.5 * h - 0.034, 0.08], "-": [0.0, -0.5 * h - 0.034, 0.08]},
                  "knockout": [0.12, -0.5 * h, 0.08], "size": [w, h, d]}
    return m


def generator():
    ident = "generator"
    m = _machine(ident, "Portable generator", "A 5.5 kW open-frame generator: a single-cylinder engine driving a "
                                              "permanent-magnet alternator, its panel with the output breaker, "
                                              "receptacles and the cord's twist-lock.")
    L, W, H = 0.68, 0.52, 0.54
    tr = 0.0127
    # the frame: two hoops of tube and the rails between them
    for side in (-1, 1):
        z = side * 0.5 * W
        loop = [(-0.5 * L, 0.06, z), (-0.5 * L, H - 0.03, z), (-0.5 * L + 0.04, H, z), (0.5 * L - 0.04, H, z),
                (0.5 * L, H - 0.03, z), (0.5 * L, 0.06, z), (-0.5 * L, 0.06, z)]
        m.parts.append(cbin._tube(f"{ident}.frame_{'l' if side < 0 else 'r'}", loop, tr, "black_matte_paint",
                                  role="structure", sides=12))
    for k, (x, y) in enumerate(((-0.5 * L, 0.06), (0.5 * L, 0.06), (-0.5 * L + 0.04, H), (0.5 * L - 0.04, H))):
        m.parts.append(cbin._tube(f"{ident}.rail_{k}", [(x, y, -0.5 * W), (x, y, 0.5 * W)], tr, "black_matte_paint",
                                  role="structure", sides=12))
    # the wheels at one end, the feet at the other
    for side in (-1, 1):
        m.parts.append(_drum(f"{ident}.wheel_{'l' if side < 0 else 'r'}", (-0.5 * L + 0.05, 0.10, side * 0.5 * W),
                             (0.0, 0.0, side), 0.10, 0.06, "polypropylene-black"))
        m.parts.append(_box(f"{ident}.foot_{'l' if side < 0 else 'r'}", (0.5 * L - 0.05, 0.03, side * 0.4 * W),
                            (0.025, 0.03, 0.025), "polypropylene-black"))
    # the engine: crankcase, the finned cylinder leaning over, the recoil start, the air cleaner
    m.parts.append(_box(f"{ident}.crankcase", (0.06, 0.20, 0.0), (0.12, 0.09, 0.14), "aluminium", "engine"))
    for k in range(8):
        m.parts.append(_box(f"{ident}.head_fin_{k}", (0.16, 0.30 + 0.012 * k, 0.0), (0.07, 0.002, 0.09),
                            "aluminium", "engine"))
    m.parts.append(_drum(f"{ident}.recoil", (0.06, 0.20, 0.14), (0.0, 0.0, 1.0), 0.09, 0.04, "cable-band-red"))
    m.parts.append(_box(f"{ident}.air_cleaner", (0.24, 0.34, -0.10), (0.04, 0.06, 0.06), "black_matte_paint"))
    # the alternator behind the engine, its end bell vented
    m.parts.append(_drum(f"{ident}.alternator", (-0.06, 0.21, -0.18), (0.0, 0.0, 1.0), 0.12, 0.17, "cable-band-red",
                         role="alternator"))
    m.parts.append(_drum(f"{ident}.end_bell", (-0.06, 0.21, -0.20), (0.0, 0.0, 1.0), 0.10, 0.02, "aluminium"))
    # the fuel tank across the top, its cap and gauge
    m.parts.append(cbin._box(f"{ident}.tank", (0.0, H - 0.09, 0.0), (0.26, 0.07, 0.20), AX, "cable-band-red",
                             role="fuel-tank", fuel={"litres": 25.0}))
    m.parts.append(_drum(f"{ident}.cap", (0.12, H - 0.02, 0.05), (0.0, 1.0, 0.0), 0.03, 0.02, "black_matte_paint"))
    m.parts.append(_drum(f"{ident}.gauge", (-0.10, H - 0.02, 0.05), (0.0, 1.0, 0.0), 0.022, 0.004, "clear-glass"))
    # the muffler
    m.parts.append(_drum(f"{ident}.muffler", (0.28, 0.24, -0.20), (0.0, 0.0, 1.0), 0.06, 0.16, "steel-plate"))
    # the panel, facing the frame's open side (+z), on the alternator end
    px, py, pz = -0.18, 0.30, 0.5 * W - 0.02
    panel = _box(f"{ident}.panel", (px, py, pz), (0.13, 0.11, 0.002), "black_matte_paint", hull="control-panel")
    m.parts.append(panel)
    face = pz + 0.002
    for k in range(2):
        m.parts += cbin.nema_receptacle(f"{ident}.receptacle_{k + 1}", (px - 0.07 + 0.05 * k, py - 0.05, face),
                                        (0.0, 0.0, 1.0), amps=20)
    m.parts += cbin.push_breaker(f"{ident}.breaker", (px + 0.07, py + 0.06, face), (0.0, 0.0, 1.0), rating_a=30)
    sw = cbin._box(f"{ident}.switch", (px - 0.07, py + 0.06, face + 0.006), (0.010, 0.016, 0.006), AX,
                   "cable-band-red", role="control-switch", control_role="gen_run", control_label="ON / OFF",
                   control_positions=["OFF", "ON"], law_column="gen_run")
    m.parts.append(sw)
    m.parts.append(_box(f"{ident}.hour_meter", (px, py + 0.06, face + 0.004), (0.02, 0.012, 0.004),
                        "black_matte_paint", role="readout", readout={"column": "gen_hours", "format": "{:05.1f}"}))
    # the twist-lock outlet the cord to the inlet takes, and its cover
    tl = (px + 0.06, py - 0.05, face)
    m.parts.append(_drum(f"{ident}.twist_lock", tl, (0.0, 0.0, 1.0), 0.022, 0.012, "ivory-nylon",
                         role="power-outlet", connector="NEMA L14-30R"))
    m.document = {"cord_outlet": list(tl)}
    return m


def power_room(batteries=4):
    """The wall of the power chain, the generator on the floor before it, the bank on the floor under the
    inverter/charger. The wall is the plane z = 0, the floor y = 0."""
    W = 0.0
    placements = []
    wall = _machine("power-room-wall", "Wall", "A painted wall.")
    wall.parts.append(_box("power-room-wall.board", (0.9, 1.3, -0.0064), (2.2, 1.3, 0.0064), "painted-drywall"))
    # the boxes on the wall: the generator's inlet, the outlet the strip plugs into
    inlet, in_holes = emt.square_box("power-room-wall.inlet", (-0.9, 0.6, W), (0.0, 0.0, 1.0), cover="blank",
                                     knockouts=[("top", "3/4")])
    inlet[0].attributes["box"]["inlet"] = "NEMA L14-30P"
    wall.parts += inlet
    wall.parts.append(_drum("power-room-wall.inlet_plug", (-0.9, 0.6, emt.BOX_DEPTH + 0.002), (0.0, 0.0, 1.0),
                            0.026, 0.016, "black_matte_paint", role="power-inlet", connector="NEMA L14-30P"))
    outlet, out_holes = emt.square_box("power-room-wall.outlet", (2.4, 0.45, W), (0.0, 0.0, 1.0), cover="duplex",
                                       knockouts=[("top", "1/2")])
    wall.parts += outlet
    placements.append(Placement("wall", wall, (0.0, 0.0, 0.0)))
    ts = transfer_switch()
    ts_at = np.array((0.3, 1.5, W))
    placements.append(Placement("transfer", ts, tuple(ts_at)))
    inv = inverter_charger()
    inv_at = np.array((1.3, 1.1, W))
    placements.append(Placement("inverter", inv, tuple(inv_at)))
    tray, bats = car_battery.battery_bank(batteries)
    bank_at = np.array((1.3, 0.0, 0.25))
    placements.append(Placement("bank", tray, tuple(bank_at)))
    for name, bat, off in bats:
        placements.append(Placement(name, bat, tuple(bank_at + off)))
    gen = generator()
    gen_at = np.array((-0.9, 0.0, 1.1))
    placements.append(Placement("generator", gen, tuple(gen_at)))
    # the conduit: inlet -> transfer switch bottom; inverter -> transfer switch bottom; transfer top -> over and
    # down to the outlet
    runs = _machine("power-room-conduit", "Conduit", "EMT between the power room's boxes.")
    off = 0.5 * emt.BOX_DEPTH
    ts_bottom = ts_at[1] - 0.20
    ts_top = ts_at[1] + 0.20
    def run(name, pts, trade, ends, conductors):
        runs.parts.extend(emt.conduit_run(f"power-room-conduit.{name}", [np.array((p[0], p[1], off)) for p in pts],
                                          trade=trade, ends=ends, conductors=conductors))
    a, into, _t = in_holes["top"]
    run("generator", [a - into * 0.024, (a[0], ts_bottom - 0.25, 0), (ts_at[0] - 0.09, ts_bottom - 0.25, 0),
                      (ts_at[0] - 0.09, ts_bottom - 0.024, 0)], "3/4",
        [(a, into), (np.array((ts_at[0] - 0.09, ts_bottom, off)), np.array((0.0, 1.0, 0.0)))], [10, 10, 10, 10])
    inv_ko = inv_at + np.array(inv.document["knockout"]) - np.array((0.0, 0.0, 0.08 - off))
    run("inverter", [inv_ko - np.array((0.0, 0.024, 0.0)), (inv_ko[0], ts_bottom - 0.12, 0),
                     (ts_at[0] + 0.09, ts_bottom - 0.12, 0), (ts_at[0] + 0.09, ts_bottom - 0.024, 0)], "1/2",
        [(inv_ko, np.array((0.0, 1.0, 0.0))), (np.array((ts_at[0] + 0.09, ts_bottom, off)), np.array((0.0, 1.0, 0.0)))],
        [10, 10, 10])
    b, binto, _t = out_holes["top"]
    run("load", [(ts_at[0], ts_top + 0.024, 0), (ts_at[0], ts_top + 0.30, 0), (b[0], ts_top + 0.30, 0),
                 b - binto * 0.024], "1/2",
        [(np.array((ts_at[0], ts_top, off)), np.array((0.0, -1.0, 0.0))), (b, binto)], [12, 12, 12])
    # the bank's cables up to the inverter's lugs, and the generator's cord to the inlet
    first = bank_at + bats[0][2]
    last = bank_at + bats[-1][2]
    for pol, bat, mat in (("+", first, "cable-band-red"), ("-", last, "cable-band-black")):
        post = car_battery.post_points(bat[0], bat[2], bat[1])[pol]
        lug = inv_at + np.array(inv.document["lugs"][pol])
        mid = np.array((lug[0], post[1] + 0.15, 0.5 * (post[2] + lug[2])))
        runs.parts.append(cbin._tube(f"power-room-conduit.bank_{'pos' if pol == '+' else 'neg'}",
                                     [post, post + np.array((0.0, 0.08, 0.0)), mid, lug], 0.0055, mat, sides=12,
                                     cable={"awg": 2, "role": f"bank {pol}"}))
    cord_from = gen_at + np.array(gen.document["cord_outlet"]) + np.array((0.0, 0.0, 0.03))
    cord_to = np.array((-0.9, 0.6, emt.BOX_DEPTH + 0.02))
    runs.parts.append(cbin._tube("power-room-conduit.generator_cord",
                                 [cord_from, cord_from + np.array((0.0, -0.05, 0.25)), (cord_from[0], 0.02, 0.6),
                                  (cord_to[0], 0.02, 0.35), cord_to + np.array((0.0, -0.1, 0.12)), cord_to],
                                 0.0075, "cable-band-yellow", sides=14, cable={"kind": "10/4 SOOW", "amps": 30}))
    placements.append(Placement("conduit", runs, (0.0, 0.0, 0.0)))
    doc = compose(placements)
    doc.update(identity="power-room", label="Power room")
    return AssembledMachine("power-room", "Power room",
                            "Utility, a portable generator and a 48 V battery bank through an automatic transfer "
                            "switch to the outlet the rack's strip plugs into.", doc)


POWER_ROOM_PARTS = {"transfer-switch": transfer_switch, "inverter-charger": inverter_charger,
                    "generator": generator, "power-room": power_room}
