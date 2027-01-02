"""A machine's boards laid out from its pcb.Machine, procedurally: no board is drawn by hand.

A CARD IS A THING FROM THE FABRICATOR. This module prepares the board layout
and fabrication files. The Fabricator makes the board that carries the chips.
A Nodus canvas, table class, or Python row descriptor is a software artifact.

Every chip on a pcb.Board becomes a part the fabricator can build with:

* a programmed chip (python, nodus, rest, sympy, linear, bios) is a DIP socket sized to its conductors: one conductor
  a lane for a scalar pin, three (CLK, DATA, STB) for a serialized one (a tensor, a tape, a frame: a pin whose
  lanes x frame passes SERIAL_ABOVE), the memory bus lines (SCK, MOSI, MISO, /CS) of every memory chip it
  addresses, a clock (the crystal's two pins on the chip that owns it, CLK in on the rest), GND at pin n/2 and VCC
  at pin n. Its top marking is its kind and name.
* a memory chip is its declared part's real package and pinout (a 23LC1024 SPI SRAM: DIP-8).
* a machine connector on the board is its jack (an RJ45 with magnetics for kind "rj45").
* each ribbon touching the board is an IDC box header, its conductors as pcb.Ribbon declares them.
* pins nothing on the board writes or reads go to an I/O header (the panel's buttons and lamps, the motor drivers).
* every chip gets a 100 nF decoupler; the board a 10 uF bulk capacitor and a power header; the clock-owning chip a
  crystal and its two load capacitors.

Nets are the board's traces conductor by conductor. The board is sized from its parts, packed and routed by
board_layout, and its files are a fab job like any other.
"""
from __future__ import annotations

import math

import board_layout as bl
import pcb

DIPS = (8, 14, 16, 18, 20, 24, 28, 32, 40, 48, 64)
#: a DIP's row spacing (mm): 300 mil to 40 pins as these boards have them, 600 mil at 48, 900 mil at 64 (a 68000)
DIP_ROWS = {48: 15.24, 64: 22.86}
IDCS = (10, 16, 20, 26, 34, 40, 50)
SERIAL_ABOVE = 8                      # lanes x frame above this: a serialized pin (three conductors)
SERIAL = ("CLK", "DATA", "STB")
ETHERNET = ("TD+", "TD-", "RD+", "RD-")
SPI = ("SCK", "MOSI", "MISO", "CS")
PROGRAMMED = ("python", "nodus", "rest", "sympy", "linear", "bios")
CPU_KEY_REF = "MH_KEY"
CPU_KEY_MM = (5.0, 7.0)


def cpu_contacts(chip, reserve):
    """Number the real conductors, then leave a consecutive block of spare pads."""
    if reserve < 1:
        raise ValueError("The CPU socket needs an expansion block")
    names = ["GND", "VCC", "CLKIN", *(name for pin in chip.pins for name in conductors(pin))]
    if len(set(names)) != len(names):
        raise ValueError("CPU socket conductors must be unique")
    side = math.isqrt(len(names) + reserve - 1) + 1
    return side, dict(zip(names, range(1, len(names) + 1)))


def cpu_contact_card(chip, reserve):
    """A card with socket contacts above and individual landings below for the harness."""
    side, contacts = cpu_contacts(chip, reserve)
    top = bl.cpu_contact_pad(side)
    bottom = bl.cpu_contact_pad(side, face="bottom", contacts=contacts.values())
    span = 2 * top.body[0] + 12
    center = (span / 2, span / 2 + 1.5)
    components = [bl.Component("U1", top, chip.name, center, kind="cpu-contact-pad"),
                  bl.Component("J1", bottom, "Harness landings", center, kind="cpu-contact-pad"),
                  bl.Component("J_PWR", bl.idc(4), "Live supply and clock", (span / 2, 5.5),
                               kind="header", side="bottom"),
                  bl.Component(CPU_KEY_REF, bl.mount_hole(), "M3 GND", CPU_KEY_MM, kind="mount-hole")]
    nets = {name: [("U1", str(number)), ("J1", str(number))] for name, number in contacts.items()}
    for name, pad in (("GND", "1"), ("VCC", "2"), ("CLKIN", "3")):
        nets[name].append(("J_PWR", pad))
    nets["GND"].append((CPU_KEY_REF, "1"))
    return bl.route(bl.Design(chip.name, span, span, components, nets, title="AUTOPILOT"))

#: memory parts: package pins and the pin of each bus line
MEMORY_PARTS = {
    "23LC1024": (8, {"CS": 1, "MISO": 2, "GND": 4, "MOSI": 5, "SCK": 6, "HOLD": 7, "VCC": 8}),
    # The printer uses a pin-for-pin DIP-8 carrier for its SOIC-8 serial flash.
    "W25Q80BV carrier": (8, {"CS": 1, "MISO": 2, "WP": 3, "GND": 4, "MOSI": 5, "SCK": 6, "HOLD": 7, "VCC": 8}),
    "25LC256": (8, {"CS": 1, "MISO": 2, "WP": 3, "GND": 4, "MOSI": 5, "SCK": 6, "HOLD": 7, "VCC": 8}),
}
#: the RJ45 jack's contacts for the Ethernet pairs (T568B: 1, 2 transmit, 3, 6 receive)
RJ45_PINS = {"TD+": "1", "TD-": "2", "RD+": "3", "RD-": "6"}


def conductors(pin: pcb.Pin):
    """The conductor names a pin takes on copper."""
    sig = pin.signal
    if sig.meaning == "frame":
        return [f"{pin.name}_{c}" for c in ETHERNET] if pin.name == "line" else [f"{pin.name}_{c}" for c in SERIAL]
    if sig.lanes * sig.frame > SERIAL_ABOVE:
        return [f"{pin.name}_{c}" for c in SERIAL]
    return [pin.name] if sig.lanes == 1 else [f"{pin.name}{k}" for k in range(sig.lanes)]


def _clock_owner(board: pcb.Board):
    return next((chip for chip in board.chips
                 if chip.kind in PROGRAMMED and chip.settings.get("xtal")), None)


def chip_package(chip: pcb.Chip, owner: bool, shown=frozenset()):
    """(pins, {conductor: pad number}) for a chip: its in and out pins, and the state pins in `shown` (state a
    trace reads off the chip: the tape runner's cursor)."""
    if chip.kind == "memory":
        n, pins = MEMORY_PARTS[chip.settings.get("part", "23LC1024")]
        return n, {k: v for k, v in pins.items()}
    names = [c for p in chip.pins if p.direction in ("in", "out") or (chip.name, p.name) in shown
             for c in conductors(p)]
    for m in chip.bus:
        names += [f"{m}_{line}" for line in SPI]
        if chip.kind == "rest":
            names.append(f"{m}_RDY")                      # the storer raises the memory's handle line
    names += ["XTAL1", "XTAL2"] if owner else ["CLKIN"]
    need = len(names) + 2
    if chip.settings.get("pins"):
        need = max(need, int(chip.settings["pins"]))
    n = next((d for d in DIPS if d >= need), None)
    if n is None:
        raise ValueError(f"{chip.name}: {need} pins is more than a DIP-64: split it, or serialize its pins")
    free = [k for k in range(1, n + 1) if k not in (n // 2, n)]
    pins = {c: free[i] for i, c in enumerate(names)}
    pins["GND"], pins["VCC"] = n // 2, n
    return n, pins


def _idc_size(n):
    size = next((d for d in IDCS if d >= n), None)
    if size is None:
        raise ValueError(f"an I/O header of {n} conductors: more than a 50-way ribbon")
    return size


def design(machine: pcb.Machine, board_name: str, *, title=""):
    """The board_layout.Design of one of a machine's boards."""
    pcb.check_ribbons(machine)
    pcb.check_memory(machine)
    board = next(b for b in machine.boards if b.name == board_name)
    chips = machine.chips()
    here = {c.name for c in board.chips}
    owner = _clock_owner(board)
    # A trace can also drive a state pin, for instance a front-panel ribbon
    # writing the controls of a stateful Nodus chip.
    endpoints = {pcb._split(ref) for b in machine.boards for t in b.traces for ref in (t.writer, *t.readers)}
    panel_controls = {pcb._split(con.pin) for con in machine.connectors if con.kind == "panel-control"}
    endpoints.update(panel_controls)
    shown = {(name, pin) for name, pin in endpoints if chips[name].pin(pin).direction == "state"}
    comps, nets = [], {}

    def net(name, ref, pad):
        nets.setdefault(name, []).append((ref, str(pad)))

    # ---- the chips
    pad_of = {}                                           # (chip, conductor) -> (ref, pad)
    refs = {}
    for k, chip in enumerate(board.chips):
        n, pins = chip_package(chip, chip is owner, shown)
        ref = f"U{k + 1}"
        refs[chip.name] = ref
        if chip.kind == "memory":
            part = chip.settings.get("part", "")
            marking = f"{part}\n{chip.settings['capacity_bytes'] // 1024}K"
            value = f"{part} {chip.settings['medium'].upper()} {chip.settings['capacity_bytes'] // 1024} KB"
        else:
            part = chip.settings.get("part", "")
            marking = part or f"{chip.kind.upper()}\n{chip.name.upper()}"
            value = f"{part or chip.kind.upper()} {chip.name}"
        comps.append(bl.Component(ref, bl.dip(n, DIP_ROWS.get(n, 7.62)), value, None, kind="dip", marking=marking))
        for c, pad in pins.items():
            pad_of[(chip.name, c)] = (ref, pad)
        net("GND", ref, pins["GND"])
        net("VCC", ref, pins["VCC"])
        dc = f"C{k + 1}"
        comps.append(bl.Component(dc, bl.disc(), "100nF", None, kind="capacitor"))
        net("VCC", dc, 1)
        net("GND", dc, 2)

    # a memory chip's handle is the ready line its storer (the REST chip) raises after a write
    for m in [c for c in board.chips if c.kind == "memory"]:
        storer = next((c for c in board.chips if c.kind == "rest" and m.name in c.bus), None)
        if storer is not None:
            pad_of[(m.name, "handle")] = pad_of[(storer.name, f"{m.name}_RDY")]

    def conductor_pads(chip_name, pin_name):
        pin = chips[chip_name].pin(pin_name)
        return [pad_of[(chip_name, c)] for c in conductors(pin)]

    # ---- the memory chips' buses: one SPI bus per memory chip, every chip that addresses it on it
    for m in [c for c in board.chips if c.kind == "memory"]:
        for line in SPI:
            ref, pad = pad_of[(m.name, line)]
            net(f"{m.name}_{line}", ref, pad)
        # the handle line: raised by the chip that stores into it (the REST chip on its board)
        for tied in ("HOLD", "WP"):                           # /HOLD and /WP held high: never paused, writable
            if (m.name, tied) in pad_of:
                ref, pad = pad_of[(m.name, tied)]
                net("VCC", ref, pad)
    for c in board.chips:
        for m in c.bus:
            for line in SPI:
                ref, pad = pad_of[(c.name, f"{m}_{line}")]
                net(f"{m}_{line}", ref, pad)

    # ---- the clock
    if owner is not None:
        comps.append(bl.Component("Y1", bl.hc49(), owner.settings.get("clock", "16 MHz"), None, kind="crystal"))
        for i, xt in enumerate(("XTAL1", "XTAL2")):
            ref, pad = pad_of[(owner.name, xt)]
            net(xt, ref, pad)
            net(xt, "Y1", i + 1)
            cl = f"C{len(board.chips) + 1 + i}"
            comps.append(bl.Component(cl, bl.disc(), "22pF", None, kind="capacitor"))
            net(xt, cl, 1)
            net("GND", cl, 2)
        for c in board.chips:
            if c is not owner and (c.name, "CLKIN") in pad_of:
                ref, pad = pad_of[(c.name, "CLKIN")]
                net("XTAL2", ref, pad)                        # the oscillator's output drives the other clocks
    else:
        clocks = [pad_of[(chip.name, "CLKIN")] for chip in board.chips if chip.kind in PROGRAMMED]
        if clocks:
            comps.append(bl.Component("J_CLK", bl.idc(2), "CLOCK INPUT", None, kind="header"))
            net("CLKIN", "J_CLK", 1)
            net("GND", "J_CLK", 2)
            for ref, pad in clocks:
                net("CLKIN", ref, pad)
    bulk = f"C{len(board.chips) + 3}"
    comps.append(bl.Component(bulk, bl.radial(), "10uF", None, kind="capacitor"))
    net("VCC", bulk, 1)
    net("GND", bulk, 2)

    # ---- the traces on this board, conductor by conductor
    written, read = set(), set()
    for t in board.traces:
        wc, wp = pcb._split(t.writer)
        for r in t.readers:
            rc, rp = pcb._split(r)
            if wc not in here or rc not in here:
                continue
            written.add((rc, rp))
            read.add((wc, wp))
            for k, ((wr, wpad), (rr, rpad)) in enumerate(zip(conductor_pads(wc, wp), conductor_pads(rc, rp))):
                name = f"{wc}.{wp}" + (f"[{k}]" if k else "")
                net(name, wr, wpad)
                net(name, rr, rpad)

    # ---- the ribbons touching this board
    for i, rb in enumerate(r for r in machine.ribbons if board_name in (r.a, r.b)):
        ref = f"J{i + 1}"
        mother = board_name == rb.a
        if rb.kind == "card-edge":
            if mother:
                comps.append(bl.Component(ref, bl.edge_slot(rb.pins, rb.pitch), f"EDGE SKT {rb.pins} {rb.name.upper()}",
                                          None, kind="edge-socket"))
            else:                               # the card's own edge: no part to place, its fingers in the copper
                comps.append(bl.Component(ref, bl.edge_fingers(rb.pins, rb.pitch), f"EDGE {rb.pins} {rb.name.upper()}",
                                          None, kind="", edge="bottom"))
        elif rb.kind == "mezzanine":
            comps.append(bl.Component(ref, bl.mezzanine(rb.pins, rb.pitch, female=mother),
                                      f"{'MEZZ SKT' if mother else 'MEZZ HDR'} {rb.pins} {rb.name.upper()}", None,
                                      kind="mezz-socket" if mother else "mezz-header",
                                      side="top" if mother else "bottom"))
        else:
            comps.append(bl.Component(ref, bl.idc(rb.pins), f"IDC {rb.pins} {rb.name.upper()}", None, kind="header"))
        for g in rb.ground:
            net("GND", ref, g)
        for k, what in rb.fixed.items():
            if what == "+5V":
                net("VCC", ref, k)
                continue
            line = {"SCK": "SCK", "MOSI": "MOSI", "MISO": "MISO", "/CS": "CS"}.get(what)
            if line is not None:
                for m in rb.buses:
                    net(f"{m}_{line}", ref, k)
            else:
                net(f"{rb.name}_{what.strip('/')}", ref, k)
        for writer, first in rb.carries.items():
            wc, wp = pcb._split(writer)
            ends = []
            if wc in here:
                ends = [conductor_pads(wc, wp)]
                read.add((wc, wp))
            else:                                         # the readers of this writer on this board
                for t in (t for b in machine.boards for t in b.traces if t.writer == writer):
                    for r in t.readers:
                        rc, rp = pcb._split(r)
                        if rc in here:
                            ends.append(conductor_pads(rc, rp))      # every reader on this board, not the last one only
                            written.add((rc, rp))
            for j, pads in enumerate(ends):
                for k, (cref, cpad) in enumerate(pads):
                    name = f"{writer}" + (f"[{k}]" if k else "")
                    if j == 0:
                        net(name, ref, first + k)
                    net(name, cref, cpad)

    # ---- board-mounted RJ45 jacks. Panel harnesses terminate at J_IO.
    jacks = 0
    for con in machine.connectors:
        cc, cp = pcb._split(con.pin)
        if cc not in here or con.kind != "rj45":
            continue
        jacks += 1
        ref = f"J{sum(board_name in (r.a, r.b) for r in machine.ribbons) + jacks}"
        comps.append(bl.Component(ref, bl.rj45(), f"RJ45 {con.name.upper()}", None, kind="rj45"))
        for c in conductors(chips[cc].pin(cp)):
            cref, cpad = pad_of[(cc, c)]
            net(c, cref, cpad)
            net(c, ref, RJ45_PINS[c.rsplit("_", 1)[1]])
        for sh in ("SH1", "SH2"):
            net("GND", ref, sh)
        (written if chips[cc].pin(cp).direction == "in" else read).add((cc, cp))

    # ---- what nothing on the board writes or reads: the I/O header (panel, motor drivers)
    loose = []
    for c in board.chips:
        if c.kind == "memory":
            continue
        for p in c.pins:
            if (c.name,p.name) in panel_controls:
                loose += [(c.name, x) for x in conductors(p)]
            elif p.direction == "in" and (c.name, p.name) not in written:
                loose += [(c.name, x) for x in conductors(p)]
            elif p.direction == "out" and (c.name, p.name) not in read:
                loose += [(c.name, x) for x in conductors(p)]
    # Each physical ribbon has its own two returns and at most 48 signals.
    # Don't split a pin's lanes across connectors.
    banks = []
    for c in board.chips:
        for pin in c.pins:
            group = [(c.name, name) for name in conductors(pin) if (c.name, name) in loose]
            if not group:
                continue
            if not banks or len(banks[-1]) + len(group) > max(IDCS) - 2:
                banks.append([])
            banks[-1].extend(group)
    for index, bank in enumerate(banks, 1):
        size = _idc_size(len(bank) + 2)
        ref = "J_IO" if len(banks) == 1 else f"J_IO{index}"
        comps.append(bl.Component(ref, bl.idc(size), f"IDC {size} I/O", None, kind="header"))
        for k, (cn, cname) in enumerate(bank):
            cref, cpad = pad_of[(cn, cname)]
            net(f"{cn}.{cname}", ref, k + 1)
            net(f"{cn}.{cname}", cref, cpad)
        net("GND", ref, size - 1)
        net("GND", ref, size)

    # ---- power in
    comps.append(bl.Component("J_PWR", bl.idc(4), "POWER +5V", None, kind="header"))
    net("VCC", "J_PWR", 1)
    net("VCC", "J_PWR", 2)
    net("GND", "J_PWR", 3)
    net("GND", "J_PWR", 4)

    # the board's size from its parts: room for packing and routing, a 3:2 board, rounded up to 5 mm
    area = sum(4 * bl._extent(c)[0] * bl._extent(c)[1] for c in comps)
    h = 5.0 * math.ceil(math.sqrt(3.2 * area / 1.5) / 5.0)
    w = 5.0 * math.ceil(1.5 * h / 5.0)
    nets = {k: v for k, v in nets.items() if len(v) > 1}
    return bl.Design(f"{machine.name}-{board_name}", w, h, comps, nets,
                     title=title or f"{machine.name.upper()} {board_name.upper()}", rules=board.rules)


def _size(d, margin):
    """A 3:2 board with room for its parts each `margin` clear all round and a third again for the traces."""
    area = sum((2 * bl._extent(c)[0] + 2 * margin) * (2 * bl._extent(c)[1] + 2 * margin) for c in d.components)
    h = 5.0 * math.ceil(math.sqrt(1.35 * area / 1.5) / 5.0)
    return 5.0 * math.ceil(1.5 * h / 5.0), h


def lay_out(machine: pcb.Machine, board_name: str, *, margins=(2.5, 4.0, 5.5, 7.0, 9.0), stacked=None):
    """The board packed and routed. Parts are packed with a routing channel `margin` wide all round them; a
    board whose nets do not all route is packed again with wider channels (the board sized to suit), and one
    too small to pack is grown a step. Every board gets grounded M3 mounting holes at its corners and along long
    edges (bl.fit_holes).

    `stacked`: the laid-out Job of a board stacked on this one over a mezzanine link. It sits over this board's
    lower left corner: this board is grown to hold it, its socket is fixed under the daughter's header, and the
    daughter's holes are added to this board's so one standoff runs through both."""
    d = design(machine, board_name)
    extra, under = [], {}
    if stacked is not None:
        for rb in machine.ribbons:
            if rb.kind == "mezzanine" and rb.a == board_name:
                hdr = next(c for c in stacked.design.components if c.footprint.name.startswith("Mezz_Header")
                           and c.value.endswith(rb.name.upper()))
                skt = next(c for c in d.components if c.footprint.name.startswith("Mezz_Socket")
                           and c.value.endswith(rb.name.upper()))
                under[skt.ref] = hdr.at
        extra = [c.at for c in stacked.design.components if c.kind == "mount-hole"]
        for ref, at in under.items():
            next(c for c in d.components if c.ref == ref).fixed = at
    best = None
    for margin in margins:
        d.width, d.height = _size(d, margin)
        if stacked is not None:
            d.width = max(d.width, stacked.design.width)
            d.height = max(d.height, stacked.design.height)
        for _grow in range(4):
            for c in d.components:
                c.at = None
            bl.fit_holes(d, extra)
            bl.place_edges(d)
            try:
                bl.pack(d, margin=margin)
                break
            except ValueError:
                d.width, d.height = d.width + 10.0, 5.0 * math.ceil((d.height + 6.7) / 5.0)
        else:
            continue
        job = bl.route(d)
        if best is None or len(job.unrouted) < len(best.unrouted):
            best = job
        if not job.unrouted:
            return job
    if best is None:
        raise ValueError(f"{d.name}: does not pack")
    return best
