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


def start_terminals(identity, at, normal, up=(0.0, 1.0, 0.0), *, label, carries, flow):
    """A two-position barrier strip for a generator's two-wire start pair: a black nylon base, its divider and two
    nickel screw clamps (contacts "a" and "b"); dry contact, polarity free. -> its parts, the strip first."""
    from assembly_ports import PartPort
    n = np.asarray(normal, float) / np.linalg.norm(normal)
    u = np.asarray(up, float)
    v = np.cross(u, n)
    at = np.asarray(at, float)
    strip = cbin._box(identity, at + n * 0.005, (0.016, 0.009, 0.005), [v, u, n], "black-nylon",
                      role="terminal-strip", connector="2-pos barrier strip", connector_gender="female",
                      carries=carries, connector_flow=flow, control_label=label,
                      label_region={"center_m": (at + u * 0.014 + n * 0.0003).tolist(), "half_extent_m": [0.016, 0.004],
                                    "normal": n.tolist()})
    parts = [strip, cbin._box(f"{identity}.divider", at + n * 0.012, (0.0008, 0.009, 0.002), [v, u, n],
                              "black-nylon")]
    for k, side in enumerate(("a", "b")):
        c = at + v * (-0.008 + 0.016 * k) + n * 0.010
        parts.append(cbin._lathe(f"{identity}.screw_{side}", c, n,
                                 [[0.0, 0.0], [0.0, 0.0035], [0.0012, 0.0035], [0.0018, 0.0028], [0.0018, 0.0]],
                                 "nickel-plate", segments=16))
        strip.ports.append(PartPort(f"{identity}.{side}", identity, "signal-contact", c, n, 0.001, False,
                                    fluid="signal", role="dry-contact"))
    return parts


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
                        law={"module": "power_chain_law", "stages": ["start", "transfer", "supply", "meter"], "rows": "frame"}))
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
    # the generator-start dry contact: a strip inside on the right wall, its pair leaving by its own knockout
    m.parts += start_terminals(f"{ident}.gen_start", (0.5 * w - 0.002, -0.12, 0.5 * d), (-1.0, 0.0, 0.0),
                               label="GEN START", carries="ats_start", flow="out")
    m.document = {"knockouts": {"bottom": [-0.09, 0.09], "top": [0.0], "left": [0.0], "right_low": [0.5 * w, -0.12]},
                  "size": [w, h, d]}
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
    # its auto-generator-start: the transfer switch's contact lands on AGS IN, paralleled with its own relay; START
    # OUT is the pair on to the generator. Both strips on the underside beside the DC lugs (its sides are heatsink).
    for k, (name, label, col, flow) in enumerate((("ags_in", "AGS IN", "ats_start", "in"),
                                                  ("start_out", "GEN START", "gen_start", "out"))):
        m.parts += start_terminals(f"{ident}.{name}", (0.09 + 0.05 * k, -0.5 * h - 0.001, 0.05),
                                   (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), label=label, carries=col, flow=flow)
    m.parts.append(cbin._box(f"{ident}.ags_relay", (-0.12, -0.08, 0.05), (0.012, 0.008, 0.010), AX, "black-nylon",
                             role="relay", relay={"coil_v": 12, "contact": "SPST-NO", "drives": "gen_start"}))
    m.document = {"start_out": [0.14, -0.5 * h - 0.012, 0.05], "ags_in": [0.09, -0.5 * h - 0.012, 0.05],
                  "lugs": {"+": [-0.06, -0.5 * h - 0.034, 0.08], "-": [0.0, -0.5 * h - 0.034, 0.08]},
                  "knockout": [0.12, -0.5 * h, 0.08], "size": [w, h, d]}
    return m


#: the generator's engine, from the engine catalogue (engines.py), and where its crank's centre sits in the frame
# the generator set: the 420 cc single with its own tank and its 5.5 kW split-phase head (engines.py)
GENERATOR_ENGINE = "genset-420cc-ohv-single-5500w-split-phase"
GENERATOR_ENGINE_AT = (-0.12, 0.21, 0.0)


def generator():
    """A 5.5 kW open-frame generator: Engine Sim's generator set (`GENERATOR_ENGINE`, its flyweight governor
    holding 3600 rpm) seated in the frame as an engine bay, its two-pole split-phase head on the crank flange, its
    fuel tank across the top, the starting battery, and the panel. The load the house asks of the head is the
    crank's load inside Engine Sim (generator_head.py); the panel's card runs it (generator_engine_chip.py)."""
    import engine_bay
    from engines import get

    genset = get(GENERATOR_ENGINE)
    head = genset.generator_head
    ident = "generator"
    m = _machine(ident, "Portable generator", "A 5.5 kW open-frame generator: a 420 cc OHV single held at 3600 rpm "
                                              "by its governor, driving a two-pole alternator; the panel with the "
                                              "output breaker, receptacles and the cord's twist-lock.")
    L, W, H = 0.88, 0.58, 0.80
    tr = 0.0127
    ex, ey, ez = GENERATOR_ENGINE_AT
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
    # the cradle the engine and alternator stand on, on rubber isolators
    for side in (-1, 1):
        m.parts.append(_box(f"{ident}.cradle_{'l' if side < 0 else 'r'}", (0.02, 0.075, side * 0.11),
                            (0.36, 0.012, 0.02), "black_matte_paint"))
    # the wheels at one end, the feet at the other
    for side in (-1, 1):
        m.parts.append(_drum(f"{ident}.wheel_{'l' if side < 0 else 'r'}", (-0.5 * L + 0.06, 0.11, side * 0.5 * W),
                             (0.0, 0.0, side), 0.11, 0.07, "polypropylene-black"))
        m.parts.append(_box(f"{ident}.foot_{'l' if side < 0 else 'r'}", (0.5 * L - 0.06, 0.03, side * 0.4 * W),
                            (0.025, 0.03, 0.025), "polypropylene-black"))
    # the engine itself: the engine sim's engine, seated in its bay
    m.parts.append(engine_bay.bay_part(f"{ident}.engine", GENERATOR_ENGINE, GENERATOR_ENGINE_AT,
                                       half=(0.36, 0.26, 0.17)))
    # the alternator on the crank flange (over the engine's bellhousing), its end bell vented
    m.parts.append(_drum(f"{ident}.alternator", (ex + 0.27, ey, ez), (1.0, 0.0, 0.0), 0.13, 0.20,
                         "cable-band-red", role="alternator",
                         alternator={"poles": head.poles, "rated_w": head.rated_w, "volts": head.rated_line_v,
                                     "phases": head.phases, "engine": GENERATOR_ENGINE}))
    m.parts.append(_drum(f"{ident}.end_bell", (ex + 0.47, ey, ez), (1.0, 0.0, 0.0), 0.11, 0.03, "aluminium"))
    for k in range(6):
        a = k * math.pi / 3
        m.parts.append(_box(f"{ident}.bell_vent_{k}", (ex + 0.502, ey + 0.07 * math.sin(a), ez + 0.07 * math.cos(a)),
                            (0.002, 0.012, 0.012), "black_matte_paint"))
    # the fuel tank across the top, its cap and gauge
    m.parts.append(cbin._box(f"{ident}.tank", (-0.04, H - 0.085, 0.0), (0.32, 0.07, 0.22), AX, "cable-band-red",
                             role="fuel-tank", fuel={"litres": genset.fuel_delivery.tank_capacity_l, "feeds": f"{ident}.engine"}))
    m.parts.append(_drum(f"{ident}.cap", (0.12, H - 0.015, 0.06), (0.0, 1.0, 0.0), 0.03, 0.02, "black_matte_paint"))
    m.parts.append(_drum(f"{ident}.gauge", (-0.14, H - 0.015, 0.06), (0.0, 1.0, 0.0), 0.022, 0.004, "clear-glass"))
    # the starting battery on the cradle's far side
    m.parts.append(_box(f"{ident}.battery", (-0.34, 0.15, -0.17), (0.04, 0.06, 0.075), "polypropylene-black",
                        "battery", battery={"volts": 12, "ah": 18}))
    # the panel, facing the frame's open side (+z), over the alternator
    px, py, pz = 0.22, 0.40, 0.5 * W - 0.02
    panel = _box(f"{ident}.panel", (px, py, pz), (0.13, 0.11, 0.002), "black_matte_paint", hull="control-panel")
    m.parts.append(panel)
    face = pz + 0.002
    for k in range(2):
        m.parts += cbin.nema_receptacle(f"{ident}.receptacle_{k + 1}", (px - 0.07 + 0.05 * k, py - 0.05, face),
                                        (0.0, 0.0, 1.0), amps=20)
    m.parts += cbin.push_breaker(f"{ident}.breaker", (px + 0.07, py + 0.06, face), (0.0, 0.0, 1.0), rating_a=30)
    sw = cbin._box(f"{ident}.switch", (px - 0.07, py + 0.06, face + 0.006), (0.010, 0.016, 0.006), AX,
                   "cable-band-red", role="control-switch", control_role="gen_mode", control_label="OFF  RUN  AUTO",
                   control_positions=["OFF", "RUN", "AUTO"], law_column="gen_mode")
    m.parts.append(sw)
    m.parts.append(_box(f"{ident}.hour_meter", (px, py + 0.06, face + 0.004), (0.02, 0.012, 0.004),
                        "black_matte_paint", role="readout", readout={"column": "gen_hours", "format": "{:05.1f}"}))
    m.parts += start_terminals(f"{ident}.start_in", (px - 0.09, py + 0.0, face), (0.0, 0.0, 1.0),
                               label="2-WIRE START", carries="gen_start", flow="in")
    tl = (px + 0.06, py - 0.05, face)
    m.parts.append(_drum(f"{ident}.twist_lock", tl, (0.0, 0.0, 1.0), 0.022, 0.012, "ivory-nylon",
                         role="power-outlet", connector="NEMA L14-30R"))
    m.document = {"cord_outlet": list(tl), "engine": GENERATOR_ENGINE,
                  "start_in": [px - 0.09, py, face + 0.012]}
    return m


def utility_meter():
    """The utility's socket meter: a ring-type meter base on the wall, the meter plugged into its jaws under a
    glass globe -- its nameplate, the five-dial register (the law's utility_kwh) and the aluminium disk turning
    through the window under them -- and the service mast up from its hub."""
    ident = "utility-meter"
    m = _machine(ident, "Utility meter", "A single-phase socket kWh meter (form 2S, CL200, 240 V) in its ring base.")
    base = _box(f"{ident}.base", (0.0, 0.0, 0.045), (0.11, 0.17, 0.045), "galvanized-steel", "meter-base")
    m.parts.append(base)
    m.parts.append(_drum(f"{ident}.hub", (0.0, 0.17, 0.045), (0.0, 1.0, 0.0), 0.024, 0.03, "galvanized-steel"))
    z0 = 0.09
    m.parts.append(_drum(f"{ident}.ring", (0.0, 0.01, z0), (0.0, 0.0, 1.0), 0.090, 0.012, "steel-plate"))
    m.parts.append(cbin._lathe(f"{ident}.globe", (0.0, 0.01, z0 + 0.012), (0.0, 0.0, 1.0),
                               [[0.0, 0.0], [0.0, 0.082], [0.06, 0.082], [0.085, 0.07], [0.105, 0.045],
                                [0.115, 0.0]], "clear-glass", role="meter-cover", segments=40))
    m.parts.append(_drum(f"{ident}.faceplate", (0.0, 0.01, z0 + 0.03), (0.0, 0.0, 1.0), 0.072, 0.003,
                         "white-enamel", label_region={"center_m": [0.0, -0.045, z0 + 0.034],
                                                        "half_extent_m": [0.05, 0.010], "normal": [0.0, 0.0, 1.0]},
                         control_label="kWh  CL200  240V  FM2S"))
    for k in range(5):                                      # the register's five dials
        x = -0.048 + 0.024 * k
        m.parts.append(_drum(f"{ident}.dial_{k}", (x, 0.035, z0 + 0.033), (0.0, 0.0, 1.0), 0.010, 0.001,
                             "white-enamel", role="readout",
                             readout={"column": "utility_kwh", "digit": 4 - k, "style": "clock-dial"}))
        m.parts.append(_box(f"{ident}.pointer_{k}", (x, 0.039, z0 + 0.0345), (0.0008, 0.005, 0.0004),
                            "black_matte_paint"))
    m.parts.append(_drum(f"{ident}.disk", (0.0, -0.012, z0 + 0.05), (0.0, 1.0, 0.0), 0.045, 0.0012, "aluminium",
                         role="meter-disk", meter_disk={"kh_wh_per_rev": 7.2, "column": "source_w"}))
    m.parts.append(_box(f"{ident}.disk_mark", (0.040, -0.011, z0 + 0.05), (0.004, 0.0004, 0.0015),
                        "black_matte_paint"))
    m.parts.append(_box(f"{ident}.seal", (0.0, -0.08, z0 + 0.012), (0.006, 0.004, 0.003), "cable-band-red"))
    return m


#: the racks along the room's wall: (placement, builder), each fed from its own duplex box
def _room_racks(*, cutaway=False):
    import crt_bench
    import fabricator
    import photo_cabinet
    import synth_rack_parts
    # The scope cabinet and the photo cabinet are designs to build, not placed (2026-12-19): the house holds only what
    # the game needs to run and the player needs to build the rest.
    return [("synth_rack", synth_rack_parts.synth_rack(cabled=True, remote_wall=True)),
            ("fabricator_rack", fabricator.fabricator_rack(cabled=False))]


def _extent(machine):
    g = machine.build_graph()
    P = np.array([n["reference_position"] for n in g["nodes"]], float)
    H = np.array([n.get("body_half_extent_m") or (0.0, 0.0, 0.0) for n in g["nodes"]], float)
    return (P - H).min(axis=0), (P + H).max(axis=0)


def _room_enclosure(front_wall):
    room = _machine("power-room-enclosure", "Power room enclosure", "Walls, floor, ceiling and a pendant bulb.")
    left, right, height, depth, wall = -1.6, 5.6, 2.8, 3.8, 0.10
    width, cx, cz = right - left, (left + right) / 2, depth / 2
    prefix = room.identity + "."
    room.parts += [
        _box(prefix + "floor", (cx, -0.06, cz), (width / 2, 0.06, cz), GREY),
        _box(prefix + "ceiling", (cx, height + wall / 2, cz), (width / 2, wall / 2, cz), "painted-drywall"),
        _box(prefix + "left", (left - wall / 2, height / 2, cz), (wall / 2, height / 2, cz), "painted-drywall"),
        _box(prefix + "right", (right + wall / 2, height / 2, cz), (wall / 2, height / 2, cz), "painted-drywall"),
    ]
    if front_wall:
        door_left, door_right, door_height = -0.85, 0.05, 2.10
        for side, x0, x1 in (("left", left, door_left), ("right", door_right, right)):
            room.parts.append(_box(prefix + "front_" + side, ((x0 + x1) / 2, height / 2, depth + wall / 2),
                                   ((x1 - x0) / 2, height / 2, wall / 2), "painted-drywall"))
        room.parts.append(_box(prefix + "front_header", ((door_left + door_right) / 2,
                               (door_height + height) / 2, depth + wall / 2),
                               ((door_right - door_left) / 2, (height - door_height) / 2, wall / 2), "painted-drywall"))

    room.parts += _pendant(prefix, cx, cz, height)
    return room


def _pendant(prefix, cx, cz, height, *, opal=False):
    down = (0.0, -1.0, 0.0)
    socket = height - 0.32
    material = "technical-opal-emitter" if opal else "clear-glass"
    envelope = ({"role": "emitter", "studio_exposure": {
        "role": "utility_pendant", "profile": "led_warm_white", "power": .56,
        "direction": [0, -1, 0], "cone": [.84, .05], "offset_m": .07}}
        if opal else {"role": "lamp-envelope"})
    wire = ({"role": "lamp-lead"} if opal else
            {"role": "emitter", "emitter": {"profile": "tungsten_2800k", "light_group": "pendant"}})
    return [
        _drum(prefix + "pendant_canopy", (cx, height, cz), down, 0.045, 0.016, "black_matte_paint"),
        _drum(prefix + "pendant_cord", (cx, height - 0.016, cz), down, 0.003, 0.304, "black-nylon"),
        _drum(prefix + "pendant_socket", (cx, socket, cz), down, 0.019, 0.045, "black_matte_paint"),
        cbin._lathe(prefix + "bulb_envelope", (cx, socket - 0.035, cz), down,
                    [(0.0, 0.013), (0.015, 0.014), (0.028, 0.025), (0.042, 0.030),
                     (0.054, 0.027), (0.065, 0.017), (0.070, 0.0)], material, **envelope),
        cbin._tube(prefix + "bulb_filament", [(cx - 0.011, socket - 0.070, cz), (cx - 0.006, socket - 0.078, cz),
                   (cx + 0.006, socket - 0.078, cz), (cx + 0.011, socket - 0.070, cz)], 0.00035,
                   "steel-plate" if opal else "tungsten-filament", **wire),
    ]


CUTAWAY_LEFT, CUTAWAY_DIVIDER, CUTAWAY_RIGHT = -1.85, 2.43, 8.65
CUTAWAY_HEIGHT, CUTAWAY_DEPTH = 2.84, 4.48
CUTAWAY_VENT_XZ = (-1.38, .80)


def _cutaway(door_open_deg):
    from duct_parts import duct_port, flex_duct
    from light_table_scene import port_landing, yaw
    from room_parts import egg_crate, hung_door, leg_lamp, stud_wall

    left, divider, right = CUTAWAY_LEFT, CUTAWAY_DIVIDER, CUTAWAY_RIGHT
    h, depth = CUTAWAY_HEIGHT, CUTAWAY_DEPTH
    room = _machine("cutaway-shell", "Two-room shell", "Utility room and carpeted equipment studio, open at the cut face.")

    def slab(name, x0, x1, y0, y1, z0, z1, material):
        room.parts.append(_box(f"cutaway-shell.{name}", ((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),
                               ((x1-x0)/2,(y1-y0)/2,(z1-z0)/2), material))

    slab("floor_left", left, divider, -.14, 0, 0, depth, "reference-gray")
    slab("floor_right", divider, right, -.14, -.012, 0, depth, "pine-framing")
    slab("carpet", divider+.07, right, -.012, 0, .018, depth, "studio-carpet")
    slab("rear_left", left, divider, 0, h, -.115, 0, "utility-plaster")
    slab("rear_right", divider, right, 0, h, -.115, 0, "white-stucco")
    slab("return_left", left-.11, left, 0, h, -.115, depth, "utility-plaster")
    slab("return_right", right, right+.11, 0, h, -.115, depth, "white-stucco")
    slab("studio_ceiling", divider, right, h, h+.11, -.115, depth, "white-stucco")
    # Four roof pieces leave a real opening around the extraction riser.
    vx, vz = CUTAWAY_VENT_XZ
    aperture = .094
    for name, x0, x1, z0, z1 in (("left",left,vx-aperture,-.115,depth),
                                  ("right",vx+aperture,divider,-.115,depth),
                                  ("back",vx-aperture,vx+aperture,-.115,vz-aperture),
                                  ("front",vx-aperture,vx+aperture,vz+aperture,depth)):
        slab(f"utility_ceiling_{name}", x0,x1,h,h+.11,z0,z1,"utility-plaster")
    slab("cut_base_left", left-.11, divider, -.175, -.14, -.115, depth+.017, "door-panel")
    slab("cut_base_right", divider, right+.11, -.175, -.14, -.115, depth+.017, "door-panel")
    room.parts += _pendant("cutaway-shell.", (left+divider)/2, depth/2, h, opal=True)

    vent = _machine("exhaust-extractor", "Generator exhaust extractor", "Pickup, riser and roof termination.")
    vent.parts += flex_duct("exhaust-extractor.hose", [(-1.24,.52,1.10),(-1.48,.71,1.10),
                                                       (-1.53,.99,.99),(-1.44,1.27,.84),(vx,1.48,vz)],
                            '6"', clamps=(False, True))
    vent.parts += duct_port("exhaust-extractor.ceiling", (vx,h,vz),(0,-1,0),'6"', flap_open_deg=78)
    vent.parts.append(cbin._lathe("exhaust-extractor.riser", (vx,1.47,vz), (0,1,0),
                                  [(0,.075),(0,.078),(h+.31-1.47,.078),(h+.31-1.47,.075)],
                                  "galvanized-steel", role="exhaust-vent", segments=48,
                                  exhaust={"source":"generator","outlet":"yard-above-grade"}))
    vent.parts.append(cbin._lathe("exhaust-extractor.roof_cowl", (vx,h+.30,vz), (0,1,0),
                                  [(0,.093),(.034,.126),(.041,.126),(.079,0)],
                                  "galvanized-steel", role="exhaust-vent", segments=48))
    vent.parts.append(cbin._lathe("exhaust-extractor.pickup", (-1.24,.52,1.10), (1,0,0),
                                  [(0,.076),(.075,.105),(.085,.105),(.085,.095)],
                                  "blackened_steel", role="exhaust-vent", segments=40))

    rotation=yaw(-math.pi/2)
    frame=stud_wall(depth,h)
    door=hung_door(open_deg=door_open_deg, swing=-1)
    rough=frame.document["rough_opening"]["at_m"]
    door_at=port_landing(door,"door-frame-seat", (divider,0,rough[0]), rotation)
    lamp=leg_lamp()
    table=_machine("lamp-table","Lamp table","A small wood side table for the shaded tungsten lamp.")
    table.parts.append(_box("lamp-table.top",(0,.62,0),(.31,.024,.28),"door-panel"))
    for k,(x,z) in enumerate(((-.255,-.225),(-.255,.225),(.255,-.225),(.255,.225))):
        table.parts.append(_box(f"lamp-table.leg_{k}",(x,.297,z),(.022,.297,.022),"door-panel"))
    lamp_xyz=(8.06,.644,.94)
    placements=[Placement("shell",room,(0,0,0)),Placement("exhaust",vent,(0,0,0)),
                Placement("partition",frame,(divider,0,0),rotation),Placement("portal",door,door_at,rotation),
                Placement("lamp_table",table,(lamp_xyz[0],0,lamp_xyz[2])),
                Placement("leg_lamp",lamp,lamp_xyz,yaw(math.radians(29)))]
    for i,(x,y,w,d,finish) in enumerate(((3.12,2.30,.61,.42,"acoustic-felt"),
                                         (6.50,2.40,.56,.34,"black_felt"),
                                         (7.69,2.21,.71,.45,"acoustic-felt"))):
        placements.append(Placement(f"baffle_{i}",egg_crate(w,d,material=finish),(x,y,.012)))
    return placements


def power_room(batteries=4, *, enclosed=False, front_wall=True, cutaway=False, door_open_deg=78.0,
               cable_paths=None):
    """The power room: on its wall the utility meter and its mast, the generator's inlet box, the transfer switch,
    the inverter/charger over a 48 V string of car batteries on the floor, and a row of racks, each corded into its
    own duplex box; EMT joins the boxes. The generator stands on the floor before its inlet. The wall is the plane
    z = 0, the floor y = 0. The enclosed variant adds the shell and pendant. An open front gives the elevation
    camera a clear view from outside the room."""
    W = 0.0
    placements = []
    wall = _machine("power-room-wall", "Wall", "A painted wall.")
    if not cutaway:
        wall.parts.append(_box("power-room-wall.board", (2.0, 1.4, -0.0064), (3.6, 1.4, 0.0064), "painted-drywall"))
    inlet, in_holes = emt.square_box("power-room-wall.inlet", (-0.9, 0.6, W), (0.0, 0.0, 1.0), cover="blank",
                                     knockouts=[("top", "3/4")])
    inlet[0].attributes["box"]["inlet"] = "NEMA L14-30P"
    wall.parts += inlet
    wall.parts.append(_drum("power-room-wall.inlet_plug", (-0.9, 0.6, emt.BOX_DEPTH + 0.002), (0.0, 0.0, 1.0),
                            0.026, 0.016, "black_matte_paint", role="power-inlet", connector="NEMA L14-30P"))
    placements.append(Placement("wall", wall, (0.0, 0.0, 0.0)))
    if cutaway:
        placements.extend(_cutaway(door_open_deg))
    elif enclosed:
        placements.append(Placement("enclosure", _room_enclosure(front_wall), (0.0, 0.0, 0.0)))
    meter = utility_meter()
    meter_at = np.array((-0.45, 1.95, W))
    placements.append(Placement("meter", meter, tuple(meter_at)))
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
    # the generator is planned (2026-12-19): it stands in its place, clear blue, taking its bill until it is built
    from planned_machine import plan

    gen = plan(generator(), "generator")
    gen_at = np.array((-0.9, 0.0, 1.1))
    placements.append(Placement("generator", gen, tuple(gen_at)))
    # the racks, backs 15 cm off the wall, 10 cm apart
    racks, x = [], 3.74 if cutaway else 2.0
    rack_feeds = {}
    for name, rack in _room_racks(cutaway=cutaway):
        lo, hi = _extent(rack)
        at = np.array((x - lo[0], 0.0, 0.15 - lo[2]))
        placements.append(Placement(name, rack, tuple(at)))
        racks.append((name, at, lo, hi))
        if name in {"synth_rack", "photo_cabinet"}:
            nodes = rack.build_graph()["nodes"]
            gland = next((n for n in nodes if n.get("mains_input")), None)
            strips = [n for n in nodes if (n.get("law") or {}).get("module") == "power_strip_law"]
            rack_feeds[name] = []
            for endpoint in ([gland] if gland else strips):
                cord_end = at + np.asarray(endpoint["reference_position"])
                if gland is None:
                    cord_end[1] -= endpoint["body_half_extent_m"][1] + .004
                rack_feeds[name].append((endpoint["identity"],cord_end))
        x += (hi[0] - lo[0]) + 0.10
    runs = _machine("power-room-conduit", "Conduit", "EMT between the power room's boxes, and the cords.")
    off = 0.5 * emt.BOX_DEPTH
    ts_bottom, ts_top = ts_at[1] - 0.20, ts_at[1] + 0.20

    def run(name, pts, trade, ends, conductors):
        runs.parts.extend(emt.conduit_run(f"power-room-conduit.{name}", [np.array((p[0], p[1], off)) for p in pts],
                                          trade=trade, ends=ends, conductors=conductors))
    up, down = np.array((0.0, 1.0, 0.0)), np.array((0.0, -1.0, 0.0))
    # the service: the mast up from the meter's hub through the ceiling, the meter's feed into the switch's side
    mast_base = meter_at + np.array((0.0, 0.20, 0.0))
    run("mast", [mast_base, mast_base + np.array((0.0, 0.60, 0.0))], "1", [(mast_base, up)], [6, 6, 8])
    m_bot = meter_at + np.array((0.0, -0.17, 0.0))
    ts_left = np.array((ts_at[0] - 0.15, ts_at[1], off))
    run("service", [m_bot - np.array((0.0, 0.024, 0.0)), (m_bot[0], ts_at[1], 0), ts_left - np.array((0.024, 0, 0))],
        "3/4", [(np.array((m_bot[0], m_bot[1], off)), up), (ts_left, np.array((1.0, 0.0, 0.0)))], [8, 8, 10])
    a, into, _t = in_holes["top"]
    run("generator", [a - into * 0.024, (a[0], ts_bottom - 0.25, 0), (ts_at[0] - 0.09, ts_bottom - 0.25, 0),
                      (ts_at[0] - 0.09, ts_bottom - 0.024, 0)], "3/4",
        [(a, into), (np.array((ts_at[0] - 0.09, ts_bottom, off)), up)], [10, 10, 10, 10])
    inv_ko = inv_at + np.array(inv.document["knockout"]) - np.array((0.0, 0.0, 0.08 - off))
    inv_switch = np.array((ts_at[0] + 0.09, ts_bottom, off))
    # Leave both bottom knockouts downwards. The power run passes under the
    # separate start pair, whose endpoints are between the two power legs.
    ac_height = inv_ko[1] - 0.40
    run("inverter", [inv_ko - 0.024 * up, (inv_ko[0], ac_height, off),
                     (inv_switch[0], ac_height, off), inv_switch - 0.024 * up], "1/2",
        [(inv_ko, up), (inv_switch, up)], [10, 10, 10])
    # the start pair: the switch's contact to the inverter's AGS IN in its own 1/2" EMT (Class 2 wiring kept apart
    # from the power conductors), then a two-wire start cable from the inverter's START OUT down the wall and
    # across the floor to the generator's start terminals
    sw_side = ts_at + np.array((0.15, -0.12, off - ts_at[2]))
    ags_in = inv_at + np.array(inv.document["ags_in"]) * np.array((1, 1, 0)) + np.array((0.0, 0.0, off))
    run("start_pair", [sw_side + np.array((0.024, 0.0, 0.0)), (sw_side[0] + 0.17, sw_side[1], 0),
                       (sw_side[0] + 0.17, ags_in[1] - 0.22, 0), (ags_in[0], ags_in[1] - 0.22, 0),
                       ags_in - np.array((0.0, 0.024, 0.0))], "1/2",
        [(sw_side, np.array((-1.0, 0.0, 0.0))), (ags_in, np.array((0.0, 1.0, 0.0)))], [18, 18])
    s_out = inv_at + np.array(inv.document["start_out"])
    g_in = gen_at + np.array(gen.document["start_in"])
    runs.parts.append(cbin._tube("power-room-conduit.start_cable",
                                 [s_out, s_out + np.array((0.0, -0.05, 0.0)), (s_out[0], 0.012, s_out[2] + 0.03),
                                  (s_out[0], 0.012, g_in[2] + 0.25), (g_in[0], 0.012, g_in[2] + 0.25),
                                  g_in + np.array((0.0, -0.05, 0.08)), g_in],
                                 0.0028, "cable-band-orange", sides=10,
                                 cable={"kind": "18/2 two-wire start", "carries": "gen_start",
                                        "connects": [f"{inv.identity}.start_out", f"{gen.identity}.start_in"]}))
    # a duplex box behind each rack at outlet height, chained along the wall from the switch's top
    boxes = []
    for k, (name, at, lo, hi) in enumerate(racks):
        bx = at[0] + 0.5 * (lo[0] + hi[0])
        sides = [("top", "1/2")] if k == 0 else [("left", "1/2")]
        if k < len(racks) - 1:
            sides.append(("right", "1/2"))
        parts, holes = emt.square_box(f"power-room-wall.outlet_{k}", (bx, 0.45, W), (0.0, 0.0, 1.0),
                                      cover="duplex", knockouts=sides)
        wall.parts += parts
        boxes.append((bx, holes))
    b, binto, _t = boxes[0][1]["top"]
    run("load", [(ts_at[0], ts_top + 0.024, 0), (ts_at[0], ts_top + 0.30, 0), (b[0], ts_top + 0.30, 0),
                 b - binto * 0.024], "1/2", [(np.array((ts_at[0], ts_top, off)), down), (b, binto)], [12, 12, 12])
    for k in range(len(boxes) - 1):
        a_at, a_in, _t = boxes[k][1]["right"]
        b_at, b_in, _t = boxes[k + 1][1]["left"]
        run(f"branch_{k}", [a_at - a_in * 0.024, b_at - b_in * 0.024], "1/2", [(a_at, a_in), (b_at, b_in)],
            [12, 12, 12])
    # each rack's cord: from under its back to a plug in the lower receptacle of its box
    face = emt.BOX_DEPTH + 0.0127 + 0.0012
    for k, ((name, at, lo, hi), (bx, _h)) in enumerate(zip(racks, boxes)):
        leave = np.array((at[0] + hi[0] - 0.05, 0.05, at[2] + lo[2] + 0.02))
        for index,(inlet,end) in enumerate(rack_feeds.get(name, [(None,leave)])):
            suffix = f"{k}_upper" if index else str(k)
            plug_at = np.array((bx,.45+(.0195 if index else -.0195),face+(.006 if inlet else .003)))
            runs.parts += cbin.nema_plug(f"power-room-conduit.cord_{suffix}_plug",plug_at,(0.,0.,1.))
            target = {"rack_wall_feed":{"outlet":f"wall/power-room-wall.outlet_{k}.receptacle_{2-index}",
                                       "inlet":f"{name}/{inlet}"}} if inlet else {}
            z = .09 + .02*index
            runs.parts.append(cbin._tube(f"power-room-conduit.cord_{suffix}",
                                         [plug_at+[0.,0.,.03],plug_at+[0.,-.08,.06],
                                          (plug_at[0],.015,z),(end[0],.015,z),end],
                                         .0042,"pvc-grey-light",sides=12,
                                         cable={"kind":"SJT 14/3","feeds":name},**target))
    # the bank's cables up to the inverter's lugs, and the generator's cord to the inlet
    first, last = bank_at + bats[0][2], bank_at + bats[-1][2]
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
    outlet = next((n for n in doc["nodes"] if n["identity"] == "photo_cabinet/dimmer/dimmer-pack.out_2"), None)
    if cutaway and outlet is not None:      # the leg lamp's feed is the photo cabinet's dimmer, when it is placed
        lamp_at = next(p for p in placements if p.name == "leg_lamp")
        socket = np.asarray(outlet["reference_position"], float)
        cord = _machine("leg-lamp-feed", "Tungsten dimmer feed", "Channel 2 of the photo rack to the shaded leg lamp.")
        cord.parts += cbin.nema_plug("leg-lamp-feed.plug", socket - [0,0,.005], (0,0,-1), material="black-nylon")
        supply = lamp_at.matrix() @ np.array(lamp_at.machine.document["power_at"]) + lamp_at.at_m
        cord.parts.append(cbin._tube("leg-lamp-feed.cord",
                                     [supply, supply+[.13,-.05,-.19], supply+[.15,-.55,-.40],
                                      (supply[0]+.11,.016,.18),(socket[0]+.08,.016,.07),
                                      socket+[.02,-.12,-.061],socket+[0,0,-.043]],
                                     .0038,"black-nylon",role="mains-cord",
                                     cable={"connects":[outlet["identity"],"leg_lamp/leg-lamp.plinth.power"]}))
        feed = compose([Placement("tungsten_feed",cord,(0,0,0))])
        doc["nodes"].extend(feed["nodes"])
        doc["edges"].extend(feed["edges"])
        doc["lamp_feed"] = {"source": outlet["identity"], "column": "ch_2_output_v",
                             "destination": "leg_lamp/leg-lamp.filament", "input": "lamp_voltage_v"}
    if cable_paths is not None:
        from power_room_cables import apply

        apply(doc, cable_paths)
    doc.update(identity="power-room", label="Power room")
    return AssembledMachine("power-room", "Power room",
                            "Utility through its meter, a portable generator and a 48 V battery bank through an "
                            "automatic transfer switch to a row of racks, each corded into its own outlet.", doc)


POWER_ROOM_PARTS = {"utility-meter": utility_meter, "transfer-switch": transfer_switch, "inverter-charger": inverter_charger,
                    "generator": generator, "power-room": power_room,
                    "power-room/enclosed": lambda: power_room(enclosed=True),
                    "power-room/cutaway": lambda: power_room(cutaway=True)}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("power-room", POWER_ROOM_PARTS, make=manufacture.SUPPLIER, version="1", lot="vendor-stock-1", batch="0",
                               made_by="", source="purchased")
