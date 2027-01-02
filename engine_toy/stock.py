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
    (r"^SW_Tact_6mm_Solenoid$", "switch-tact-solenoid"),
    (r"^IDC-Header_2x15_P1\.27mm$", "header-idc-127-30"),
    (r"^IDC-Header_2x17_P1\.27mm$", "header-idc-127-34"),
    (r"^IDC-Header", "header-idc"),
    (r"^Mezz_Header_2x04_P2\.54mm$", "mezz-header-8"),
    (r"^Mezz_Socket_2x04_P2\.54mm$", "mezz-socket-8"),
    (r"^CardEdge_Socket_2x10_P2\.54mm$", "edge-socket-20"),
    (r"^microsd-reader-socket$", "microsd-socket"),
    (r"^sd-reader-socket$", "sd-socket"),
    (r"^Crystal_HC49", "crystal"),
    (r"^RJ45", "rj45"),
    (r"^Potentiometer_Motor_RK16$", "motor-pot-rk16"),
    (r"^Rotary_Selector_Motor_5$", "motor-selector-5"),
    (r"^BNC_Vertical_PCB$", "bnc-vertical"),
)

def purchasable(item: Item):
    """Catalogue supply is independent of the bench printer's stock."""
    return (item.held != "drawer:PRINTED"
            and item.held.startswith(("hopper:", "drawer:", "reel:", "etcher:")))


def catalogue_items():
    return {key: part for key, part in fabricator_stock().items.items() if purchasable(part)}


def stock_lot(key, order_id):
    """The lot a delivered stock item belongs to: one delivery of one stock key is one lot (a supplier's heat or lot
    number), so everything made from it traces back to the order that brought it. The grammar's lot token."""
    import manufacture

    return manufacture.token(f"{key}-L{order_id}")


def deliver_order(mail, order_id, lines, *, catalogue=None):
    """Receive a fulfilled parts catalogue order in the office inventory."""
    from src.compiler.abstract_ui_tools import InventoryItem

    if not order_id or "/" in order_id or not lines:
        raise ValueError("A delivery needs an order number and at least one catalogue line")
    catalogue = catalogue_items() if catalogue is None else catalogue
    for key, count in lines.items():
        part = catalogue.get(key)
        if part is None:
            raise ValueError(f"{key}: unavailable from the parts catalogue")
        if type(count) is not int or count <= 0:
            raise ValueError(f"{key}: order a positive whole quantity")
        entity = f"{mail.identity}/deliveries/{order_id}/{key}"
        lot = stock_lot(key, order_id)
        mail = mail.add(InventoryItem(f"held:{entity}", entity, f"{part.what} [lot {lot}]",
                                      properties=(("catalogue_key", key), ("lot", lot)),
                                      quantity=count, maximum_stack=count))
    return mail


def collect_delivery(mail, carried, identity):
    """Move a delivered parcel into the player's Living Map inventory."""
    item = mail.item(identity)
    if "catalogue_key" not in dict(item.properties):
        raise ValueError("Select a catalogue parcel from the office mail")
    return mail.remove(identity), carried.add(item)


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

    def check(self, design, *, vias=None):
        """The BOM's needs against what is held: {key: (needed, held)} for every shortfall, and the packages
        nothing holds as {footprint name: None}."""
        need = {}
        short = {}
        for c in design.components:
            if not c.requires_placement:
                continue
            key = key_of(c.footprint.name)
            if key is None or key not in self.items:
                short[c.footprint.name] = None
                continue
            need[key] = need.get(key, 0) + 1
        need["blank"] = 1
        need["rivet"] = getattr(design, "vias", 0) if vias is None else vias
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

    def refill(self, key, n):
        """Receive stock into that part's assigned bin or magazine."""
        if not isinstance(n,int) or isinstance(n,bool) or n <= 0:
            raise ValueError("The refill count must be a positive integer")
        item = self.items[key]
        item.count += n
        return item.count

    def table(self):
        return [f"{i.key:<17} {i.count:5d}  {i.held:<15} {i.what}" for i in self.items.values()]


#: the assembler's four tape-reel feeders, slot by slot
REELS = (("resistor-axial", "resistor, 1/4 W carbon film, axial, on ammo tape", 5000, "CFR-25JB"),
         ("capacitor-disc", "capacitor, ceramic disc, 5.08 mm, on tape", 2000, "K104K15X7RF5TL2"),
         ("capacitor-radial", "capacitor, aluminium electrolytic, 5x7 mm, on tape", 1000, "UVR1C100MDD"),
         ("led-3mm", "LED, 3 mm through-hole, on tape", 1000, "WP710A10"))


ETCHER_SUPPLIES = {
    "developer": "PCB resist developer reservoir charge",
    "etchant": "PCB copper etchant reservoir charge",
    "rinse": "PCB rinse reservoir charge",
}


def fabricator_stock():
    """What the fabricator rack holds as built: its hoppers, its drawers, the assembler's reels, the etcher's
    blanks."""
    s = Stock()
    for label, kind, count, _feeds in fab_support.HOPPERS:
        if kind == "dip":
            s.add(Item("dip", "IC, DIP through-hole (any width it is told)", f"hopper:{label}", count, "MAX7219CNG"))
        elif kind == "programmable-blank":
            s.add(Item(kind, "blank programmable IC for the chip programmer", f"hopper:{label}", count))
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
               "JACKS": ("rj45", "RJ45 jack with magnetics, through-hole", 30, "HR911105A"),
               "SERVO": ("motor-pot-rk16", "16 mm motorised potentiometer, through-hole", 20, ""),
               "BNC": ("bnc-vertical", "vertical BNC jack with four shell connections", 32, ""),
               "IDC127": ("header-idc-127-30", "30-contact shrouded header, 1.27 mm pitch", 20, "")}
    for label in fab_support.DRAWERS:
        key, what, count, typical = drawers[label]
        s.add(Item(key, what, f"drawer:{label}", count, typical))
    s.add(Item("switch-tact-solenoid", "6 mm tactile switch with two-pin push solenoid", "drawer:SWITCH", 48))
    s.add(Item("motor-selector-5", "Motorized rotary selector, five throws", "drawer:SERVO", 12))
    s.add(Item("header-idc-127-34", "34-contact shrouded header, 1.27 mm pitch", "drawer:IDC127", 20))
    for key,what,count in (("edge-socket-20","20-contact expansion edge socket",12),
                           ("mezz-header-8","8-contact 2.54 mm stacking header",16),
                           ("mezz-socket-8","8-contact 2.54 mm stacking receptacle",16),
                           ("microsd-socket","MicroSD surface-mount receptacle",8),
                           ("sd-socket","Full-size SD surface-mount receptacle",8)):
        s.add(Item(key,what,"drawer:HEADER",count))
    s.add(Item("blank", "copper-clad FR4, double sided, 1.6 mm, 35 um, photoresist coated, 230 x 160 mm",
               "etcher:blanks", 10, "positive presensitised"))
    for liquid, description in ETCHER_SUPPLIES.items():
        s.add(Item(liquid, description, f"etcher:{liquid}", 1))
    return s


def bench_printer_stock():
    """The repair bench has its own material spool and printed-parts tray."""
    stock = Stock()
    stock.add(Item("filament","Polymer filament, measured in cubic millimetres","printer:spool",250000))
    stock.add(Item("knob","Printed control knob","drawer:PRINTED",0))
    stock.add(Item("bracket","Printed mounting bracket","drawer:PRINTED",0))
    stock.add(Item("board-bracket","PCB foot with case tab","drawer:PRINTED",0))
    stock.add(Item("fan-bracket","Inline fan strap adapter","drawer:PRINTED",0))
    return stock
