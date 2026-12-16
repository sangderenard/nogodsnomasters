"""The fabricator's stock: what parts it holds, where, and how many. The start of a parts catalogue.

Every line of a board's BOM resolves to a stock item by its package (the footprint's name): a DIP-24 is a 24-pin DIP
from the DIP hopper, a 3-digit 0.5" display module comes from the DISPLAY drawer, an axial resistor off its tape
reel on the assembler's feeder, and so on. A stock item is (key, what it is, where it is held, how many). The
assembler draws one down for each part it picks; a board whose BOM names a package nothing holds is refused before
its job starts, and a bin that runs out holds the job (the assembler's HOLD lamp) until it is filled.

Catalogue entries carry what a buyer needs: a generic description, the package, and a typical manufacturer part
number for the family (a placeholder for a real catalogue: a line per real part, prices, alternates).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import fab_support


@dataclass
class Item:
    key: str                    # the stock key a package resolves to
    what: str                   # a buyer's description
    held: str                   # where in the rack: "hopper:DIP", "drawer:DISPLAY", "reel:2", "etcher:blanks"
    count: int
    typical: str = ""           # a typical part number for the family


#: package name (a regular expression on the footprint's name) -> stock key
PACKAGES = (
    (r"^DIP-(\d+)", "dip"),
    (r"^7SEG_", "display"),
    (r"^LED_D3", "led-3mm"),
    (r"^R_Axial", "resistor-axial"),
    (r"^C_Disc", "capacitor-disc"),
    (r"^CP_Radial", "capacitor-radial"),
    (r"^SW_PUSH_6mm", "switch-tact"),
    (r"^IDC-Header", "header-idc"),
    (r"^Crystal_HC49", "crystal"),
    (r"^RJ45", "rj45"),
)


def key_of(footprint_name):
    for pattern, key in PACKAGES:
        if re.match(pattern, footprint_name):
            return key
    return None


@dataclass
class Stock:
    items: dict = field(default_factory=dict)
    log: list = field(default_factory=list)

    def add(self, item: Item):
        self.items[item.key] = item

    def check(self, design):
        """The BOM's needs against what is held: {key: (needed, held)} for every shortfall, and the packages
        nothing holds as {footprint name: None}."""
        need = {}
        short = {}
        for c in design.placement_components:
            key = key_of(c.footprint.name)
            if key is None or key not in self.items:
                short[c.footprint.name] = None
                continue
            need[key] = need.get(key, 0) + 1
        need["blank"] = 1
        if hasattr(design, "vias"):
            need["rivet"] = design.vias
        for key, n in need.items():
            have = self.items[key].count if key in self.items else 0
            if have < n:
                short[key] = (n, have)
        return short

    def take(self, key, n=1):
        """Draw `n` from a stock item; False (nothing drawn) if it holds fewer."""
        item = self.items.get(key)
        if item is None or item.count < n:
            return False
        item.count -= n
        self.log.append((key, n, item.count))
        return True

    def table(self):
        return [f"{i.key:<17} {i.count:5d}  {i.held:<15} {i.what}" for i in self.items.values()]


#: the assembler's four tape-reel feeders, slot by slot
REELS = (("resistor-axial", "resistor, 1/4 W carbon film, axial, on ammo tape", 5000, "CFR-25JB"),
         ("capacitor-disc", "capacitor, ceramic disc, 5.08 mm, on tape", 2000, "K104K15X7RF5TL2"),
         ("capacitor-radial", "capacitor, aluminium electrolytic, 5x7 mm, on tape", 1000, "UVR1C100MDD"),
         ("led-3mm", "LED, 3 mm through-hole, on tape", 1000, "WP710A10"))


def fabricator_stock():
    """What the fabricator rack holds as built: its hoppers, its drawers, the assembler's reels, the etcher's
    blanks."""
    s = Stock()
    for label, kind, count, _feeds in fab_support.HOPPERS:
        if kind == "dip":
            s.add(Item("dip", "IC, DIP through-hole (any width it is told)", f"hopper:{label}", count, "MAX7219CNG"))
        elif kind == "knob":
            s.add(Item("knob", "knob cap, 6 mm D shaft", f"hopper:{label}", count))
        elif kind == "screw":
            s.add(Item("screw", "screw, M3 x 6 pan head", f"hopper:{label}", count))
    for k, (key, what, count, typical) in enumerate(REELS):
        if key == "led-3mm":
            continue                                       # the LEDs come from their hopper, not a reel slot
        s.add(Item(key, what, f"reel:{k + 1}", count, typical))
    s.add(Item("led-3mm", "LED, 3 mm through-hole, assorted colours", "hopper:LEDS", 500, "WP710A10"))
    drawers = {"DISPLAY": ("display", "7-segment display module, 0.5\", common cathode", 24, "LTC-5653"),
               "SWITCH": ("switch-tact", "tactile switch, 6 mm, through-hole", 200, "B3F-1000"),
               "HEADER": ("header-idc", "IDC box header, 2.54 mm, 2 rows", 60, "75869-131LF"),
               "RIVETS": ("rivet", "via rivet, 0.5 mm bore, tinned", 2000, "EasyContac 0.4"),
               "XTALS": ("crystal", "crystal, HC-49", 50, "ABL-16.000MHZ-B2"),
               "FUSES": ("fuse", "fuse, 5x20 mm glass", 100, "0217001.HXP"),
               "JACKS": ("rj45", "RJ45 jack with magnetics, through-hole", 30, "HR911105A")}
    for label in fab_support.DRAWERS:
        key, what, count, typical = drawers[label]
        s.add(Item(key, what, f"drawer:{label}", count, typical))
    s.add(Item("blank", "copper-clad FR4, double sided, 1.6 mm, 35 um, photoresist coated, 230 x 160 mm",
               "etcher:blanks", 10, "positive presensitised"))
    return s
