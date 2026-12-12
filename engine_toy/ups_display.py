"""The UPS's display board, designed from the UPS's own front panel: a board_layout.Design.

Every digit of every readout sits right behind its window, every status LED behind its lens, every front button's
tactile switch behind its cap: their positions are read off the mesh (the panel's parts), so the board fits the
panel it serves. The rest is the circuit a segment display of this size is built on:

  U1..Un   LED display drivers, 8 digits x 8 segments each (the MAX7219 pinout, DIP-24 0.3"), daisy-chained:
           the control board shifts a frame in on DIN, CLK, LOAD from the ribbon; DOUT feeds the next driver
  DS1..    0.5" multi-digit modules, one per readout (segments bussed inside), common cathode: segments to
           their driver's SEG lines, each digit's common on a DIG line; the decimal points unused
  D1..     the status LEDs, on a driver's spare digit line (anode on a SEG line, cathode on that DIG)
  SW1..    6 mm tactile switches behind the front buttons, each to its own ribbon line, pulled down to GND
  R1..     each driver's ISET resistor (10k: about 40 mA peak a segment)
  C1..     each driver's 100 nF decoupling, and a 10 uF bulk capacitor
  J1       the 16-pin IDC header the control board's ribbon lands on (its pinout below)
"""
from __future__ import annotations

import numpy as np

import board_layout as bl

#: the driver's DIP-24 pinout
DRIVER = {"DIN": 1, "DIG0": 2, "DIG4": 3, "GND": 4, "DIG6": 5, "DIG2": 6, "DIG3": 7, "DIG7": 8, "GND2": 9,
          "DIG5": 10, "DIG1": 11, "LOAD": 12, "CLK": 13, "SEGA": 14, "SEGF": 15, "SEGB": 16, "SEGG": 17,
          "ISET": 18, "V+": 19, "SEGC": 20, "SEGE": 21, "SEGDP": 22, "SEGD": 23, "DOUT": 24}
#: the digit's pinout (5161)
DIGIT = {"E": 1, "D": 2, "COM": 3, "C": 4, "DP": 5, "B": 6, "A": 7, "COM2": 8, "F": 9, "G": 10}
#: the ribbon header's pinout
HEADER = {1: "VCC", 2: "GND", 3: "DIN", 4: "GND", 5: "CLK", 6: "GND", 7: "LOAD", 8: "GND", 9: "BTN_POWER",
          10: "BTN_MODE", 11: "BTN_AVR", 12: "BTN_DISPLAY", 13: "BTN_TEST", 14: "GND", 15: "VCC", 16: "GND"}
MARGIN = 6.0                                # mm beside the panel's parts
CLEAR_FLOOR, CLEAR_LID = 3.0, 4.0           # mm: the floor's standoffs; under the lid


def panel_positions(mesh):
    """(digits [(column, index, x, y)], leds [(name, x, y)], buttons [(name, x, y)]) in metres, panel order."""
    digits, leds, buttons = [], [], []
    for p in mesh.parts:
        a = p.attributes or {}
        name = p.identity.rsplit(".", 1)[-1]
        if a.get("seven_segment"):
            s = a["seven_segment"]
            digits.append((s["column"], s["index"], p.position[0], p.position[1]))
        elif name.startswith("led_status_"):
            leds.append((name[len("led_status_"):], p.position[0], p.position[1]))
        elif p.part_role == "control-button":
            buttons.append((name[len("button_"):] if name.startswith("button_") else name, p.position[0],
                            p.position[1]))
    return digits, leds, buttons


def design(mesh, name="ups-display"):
    digits, leds, buttons = panel_positions(mesh)
    xs = [d[2] for d in digits] + [l[1] for l in leds] + [b[1] for b in buttons]
    # the board's height is the case's inside: off the floor's standoffs, under the lid
    floor = next(p for p in mesh.parts if p.attributes.get("hull") == "bottom-pan")
    front = next(p for p in mesh.parts if p.attributes.get("hull") == "front-panel")
    ylo = (floor.position[1] + floor.half_extent_m[1]) * 1e3 + CLEAR_FLOOR
    yhi = (front.position[1] + front.half_extent_m[1]) * 1e3 - CLEAR_LID
    ox, oy = min(xs) * 1e3 - MARGIN - 8.0, ylo
    w = (max(xs) - min(xs)) * 1e3 + 2 * (MARGIN + 8.0)
    h = yhi - ylo

    def local(x, y):
        return (x * 1e3 - ox, y * 1e3 - oy)

    comps, nets = [], {}

    def net(n, ref, pad):
        nets.setdefault(n, []).append((ref, pad))

    # one module per readout, centred on its digits; each readout's digits on one driver's digit lines
    readouts = {}
    for col, idx, x, y in digits:
        readouts.setdefault(col, []).append((idx, x, y))
    drivers, line, plan = 1, 0, []
    for col, ds in readouts.items():
        if line + len(ds) > 8:
            drivers, line = drivers + 1, 0
        plan.append((col, sorted(ds), drivers, line))
        line += len(ds)
    if leds and line + 1 > 8:
        drivers, line = drivers + 1, 0
    led_driver, led_line = drivers, line
    for i, (col, ds, u, first) in enumerate(plan):
        ref = f"DS{i + 1}"
        fp = bl.digit_module(len(ds))
        x = sum(d[1] for d in ds) / len(ds)
        comps.append(bl.Component(ref, fp, f"7SEG {len(ds)}x0.5in CC {col.upper()}", local(x, ds[0][2]),
                                  kind="7seg"))
        for pad, pin in fp.pin_names.items():
            if pin in ("A", "B", "C", "D", "E", "F", "G"):
                net(f"U{u}_SEG{pin}", ref, pad)
            elif pin.startswith("DIG"):
                net(f"U{u}_DIG{first + int(pin[3:]) - 1}", ref, pad)
    led_fp, sw_fp = bl.led_3mm(), bl.tact()
    # the status LEDs on the next digit line: anode on a SEG line each
    if leds:
        for k, (nm, x, y) in enumerate(leds):
            ref = f"D{k + 1}"
            comps.append(bl.Component(ref, led_fp, f"LED 3mm {nm.upper()}", local(x, y), kind="led"))
            net(f"U{led_driver}_SEG{'ABCDEFG'[k % 7]}", ref, 2)       # anode (pad 2), cathode (pad 1, square)
            net(f"U{led_driver}_DIG{led_line}", ref, 1)
    # the drivers, chained; their resistors and capacitors, packed under the panel's parts
    for d in range(drivers):
        ref = f"U{d + 1}"
        comps.append(bl.Component(ref, bl.dip(24), "MAX7219", None, kind="dip", marking="MAX7219\nCNG"))
        for k in range(8):                       # only the lines something hangs on
            if f"U{d + 1}_DIG{k}" in nets:
                net(f"U{d + 1}_DIG{k}", ref, DRIVER[f"DIG{k}"])
        for seg in ("A", "B", "C", "D", "E", "F", "G", "DP"):
            if f"U{d + 1}_SEG{seg}" in nets:
                net(f"U{d + 1}_SEG{seg}", ref, DRIVER[f"SEG{seg}"])
        net("GND", ref, DRIVER["GND"])
        net("GND", ref, DRIVER["GND2"])
        net("VCC", ref, DRIVER["V+"])
        net("CLK", ref, DRIVER["CLK"])
        net("LOAD", ref, DRIVER["LOAD"])
        net("DIN" if d == 0 else f"CHAIN{d}", ref, DRIVER["DIN"])
        if d + 1 < drivers:
            net(f"CHAIN{d + 1}", ref, DRIVER["DOUT"])
        comps.append(bl.Component(f"R{d + 1}", bl.axial(), "10k", None, kind="resistor"))
        net(f"U{d + 1}_ISET", ref, DRIVER["ISET"])
        net(f"U{d + 1}_ISET", f"R{d + 1}", 1)
        net("VCC", f"R{d + 1}", 2)
        comps.append(bl.Component(f"C{d + 1}", bl.disc(), "100nF", None, kind="capacitor"))
        net("VCC", f"C{d + 1}", 1)
        net("GND", f"C{d + 1}", 2)
    comps.append(bl.Component(f"C{drivers + 1}", bl.radial(), "10uF", None, kind="capacitor"))
    net("VCC", f"C{drivers + 1}", 1)
    net("GND", f"C{drivers + 1}", 2)
    # the switches behind the buttons, to their ribbon lines
    for k, (nm, x, y) in enumerate(buttons):
        ref = f"SW{k + 1}"
        comps.append(bl.Component(ref, sw_fp, f"TACT {nm.upper()}", local(x, y), kind="switch"))
        net(f"BTN_{nm.upper()}", ref, 1)
        net(f"BTN_{nm.upper()}", ref, 2)
        net("GND", ref, 3)
        net("GND", ref, 4)
    # the ribbon's header on the bottom face: it comes in from the case's inside, and it is taller than the gap
    # the parts on top have under the panel
    comps.append(bl.Component("J1", bl.idc(16), "IDC 2x8", None, kind="header", side="bottom"))
    for pin, n in HEADER.items():
        if n.startswith("BTN_") and n not in nets:
            continue
        net(n, "J1", pin)
    d = bl.Design(name, round(w, 2), round(h, 2), comps, nets, title="UPS DISPLAY REV A")
    d.origin_m = (ox * 1e-3, oy * 1e-3)                      # the board's lower left in the UPS's x, y
    return d


#: the board's top face behind the panel: the digit modules' faces 1 mm off the panel's back
MODULE_FACE_GAP = 0.001


def fit(mesh, job, identity=None):
    """The fabricated board into the UPS, in the old stand-in board's place: lower left at the design's origin,
    its parts facing the panel."""
    d = job.design
    front = next(p for p in mesh.parts if p.attributes.get("hull") == "front-panel")
    inner = front.position[2] - front.half_extent_m[2]
    tallest = max(c.footprint.height for c in d.components if c.side == "top") * 1e-3
    z = inner - MODULE_FACE_GAP - tallest
    identity = identity or f"{mesh.parts[0].identity.split('.')[0]}.display_pcb"
    mesh.parts = [p for p in mesh.parts if not p.identity.endswith(".display_board")]
    mesh.parts += bl.board_mesh(job, identity, (d.origin_m[0], d.origin_m[1], z), (1, 0, 0), (0, 1, 0))
    mesh.attributes["display_pcb"] = {"design": d.name, "parts": len(d.components), "nets": len(d.nets),
                                      "vias": len(job.vias), "unrouted": len(job.unrouted)}
    return mesh
