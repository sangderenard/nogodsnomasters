"""A ring of card slots: 24 bays, two cards back to back in each, between round plates made of four equal quarters.

The plate under the cards is general. It carries several separate power buses, each a supply and its own return on whole layers of
copper, and a bus is whatever voltage is hooked up to it: every slot has every bus and a card takes the ones it wants. Each slot
also has one line of its own, its ACTIVE contact. `quarter` lays out any plate with the slots in these places, so that one over the
cards, facing down, meets a second edge along their tops. The plates are open in the middle, which is the way for the cables, and
have no corners. Two neighbouring cards share the wedge of air between them, so the room in front of a card grows with its distance
from the middle: `Bay.limit` is that room, and the planner packs a card under it.
"""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

import board_layout as bl


BAYS, SEATS, QUADRANTS = 24, 2, 4
RING_MM = 116.84                # from the middle to the middle of a card's fingers
PAIR_MM = 9.4                   # between the middles of two cards standing back to back
CLEAR_MM = 1.                   # of air between what stands on two neighbours
TILE_MM = 149.86
STEP = 1.27
SLOTS_PER_TILE = BAYS * SEATS // QUADRANTS
RING = (32., 146.)              # the plates' inner and outer radius
FACE_MM = 140.                  # between the faces of the two plates: a card, and the floor of a slot at each end
#: a slot's contacts on the plate below: each power bus (its supplies, its returns) and the slot's own line
POWER = {"P1": ((1, 19), (2, 20)), "P2": ((5,), (6,)), "P3": ((15,), (16,))}
ACTIVE = 10


@dataclass(frozen=True)
class Shape:
    """How far a card reaches, from the ring's middle, and how tall it stands (mm)."""
    inner: float = 89.84
    outer: float = 143.84
    height: float = 136.

    @property
    def width(self):
        return self.outer - self.inner


@dataclass(frozen=True)
class Bay:
    number: int
    seat: int

    def __post_init__(self):
        if not 1 <= self.number <= BAYS or not 1 <= self.seat <= SEATS:
            raise ValueError(f"The ring has bays 1 to {BAYS} with seats 1 and 2")

    @classmethod
    def at(cls, place):
        return cls((place - 1) // SEATS + 1, (place - 1) % SEATS + 1)

    @property
    def place(self):
        """1 to 48 round the ring."""
        return SEATS * (self.number - 1) + self.seat

    @property
    def quarter(self):
        return (self.number - 1) // (BAYS // QUADRANTS)

    @property
    def slot(self):
        return f"J{(self.place - 1) % SLOTS_PER_TILE + 1}"

    @property
    def above(self):
        """The same seat's slot on a plate over the cards, which faces down: its quarter is seen in a mirror."""
        return f"J{SLOTS_PER_TILE + 1 - int(self.slot[1:])}"

    def radius(self, shape, x):
        """How far from the middle a card's own x is. The second seat faces the other way, so its x runs inward."""
        return shape.inner + x if self.seat == 1 else shape.outer - x

    def fingers(self, shape):
        return round((RING_MM - shape.inner if self.seat == 1 else shape.outer - RING_MM) / STEP) * STEP

    def limit(self, shape):
        half = np.pi / BAYS
        def front(x):
            return max(0., float(self.radius(shape, x) * np.tan(half) - .5 * (PAIR_MM + bl.CARD_THICKNESS) - .5 * CLEAR_MM / np.cos(half)))
        back = .5 * (PAIR_MM - bl.CARD_THICKNESS - CLEAR_MM)
        return bl.HeightLimit((front(0.), front(shape.width)), (back, back))


def fit(design, bay, shape=Shape(), *, margins=(2.5, 3.5, 5., 1.5)):
    """A card's design packed and routed for that bay, every part under the air it has there. Its edge component goes along the
    bottom; one called JTOP, along the top, the other way up, so that both are reached at the same distance from the middle."""
    best = None
    design.width, design.height, design.height_limit = shape.width, shape.height, bay.limit(shape)
    design.components.sort(key=lambda c: -np.prod(c.footprint.body))
    for margin in margins:
        for c in design.components:
            c.at = None
        bl.place_edges(design)
        edge = next(c for c in design.components if c.edge == "bottom" and c.ref != "JTOP")
        edge.at = (bay.fingers(shape), edge.at[1])
        for c in design.components:
            if c.ref == "JTOP":
                c.at, c.rot = (edge.at[0], shape.height - edge.at[1]), 180.
        try:
            bl.pack(design, margin=margin)
        except ValueError:
            continue
        job = bl.route(design)
        if best is None or len(job.unrouted) < len(best.unrouted):
            best = job
        if not job.unrouted:
            return job
    raise ValueError(f"{design.name}: {'does not pack' if best is None else f'unrouted {best.unrouted}'} at {shape}")


def polar(radius, degrees):
    return tuple(float(x) for x in radius * np.array((np.cos(np.radians(degrees)), np.sin(np.radians(degrees)))))


#: where a quarter is held: between the bays at the rim, and inside the cards, where a post can stand from one plate to the other
RIM_HOLES = tuple(polar(139.7, a) for a in (15., 45., 75.))
POST_HOLES = tuple(polar(84., a) for a in (15., 75.))


#: the middle plate's upper slots, turned this far round the ring (and this far out) from the ones under them, so that the contacts
#: of both faces have holes of their own
MIDDLE_TURN, MIDDLE_OUT = np.degrees(2.54 / RING_MM), 1.27


def _from_below(pin):
    """The contact of a slot on a plate's underside that a card's finger `pin` meets: its two rows change places, seen from above."""
    return pin + 1 if pin % 2 else pin - 1


def quarter(name, title, slot, headers, planes, *, under=None, turn=0., outward=0., holes=(), passes=8, rules="standard"):
    """A quarter of a plate. `slot`: contact -> net, a net ending in * being each slot's own. `headers`: ref -> (at, rot, size, side,
    pin -> net). `planes`: the nets that have a layer to themselves. `under`: the same as `slot`, for slots on the
    plate's underside that the tops of the cards below go into; `turn` and `outward` then move the upper ones off them. `holes`: more to hold something by. Its corner is the ring's middle."""
    parts, nets = [], {}

    def wire(ref, pins):
        for pin, net in pins.items():
            nets.setdefault(net, []).append((ref, str(pin)))

    for ref, (at, rot, size, side, pins) in headers.items():
        parts.append(bl.Component(ref, bl.idc(size), ref, at, rot=rot, kind="header", side=side))
        wire(ref, pins)
    for face, contacts, turned, moved in (("top", slot, turn, outward), ("bottom", under or {}, 0., 0.)):
        for place in range(1, SLOTS_PER_TILE + 1) if contacts else ():
            bay = Bay.at(place)
            angle = (bay.number - .5) * 360. / BAYS + turned
            out = np.array(polar(1., angle))
            across = np.array((out[1], -out[0]))
            at = (RING_MM + moved) * out + (.5 if bay.seat == 1 else -.5) * PAIR_MM * across
            ref = bay.slot if face == "top" else f"B{bay.slot[1:]}"
            flip = (bay.seat == 1) != (face == "top")
            parts.append(bl.Component(ref, bl.edge_slot(20), "CARD", tuple(float(x) for x in at),
                                      rot=angle + 180. if flip else angle, kind="edge-socket", side=face))
            wire(ref, {pin if face == "top" else _from_below(pin): net.replace("*", str(place)) for pin, net in contacts.items()})
    for k, at in enumerate((*RIM_HOLES, *POST_HOLES, *holes), 1):
        parts.append(bl.Component(f"MH{k}", bl.mount_hole(), "FRAME", at, kind="mount-hole"))
    return bl.route(bl.Design(name, RING[1], RING[1], parts, nets, title=title, ring=RING, rules=rules,
                              planes={net: k for k, net in enumerate(planes, 1)}), passes=passes)


BUS_NETS = {**{pin: bus for bus, (supply, _) in POWER.items() for pin in supply}, **{pin: f"{bus}_RETURN" for bus, (_, back) in POWER.items() for pin in back}}
LINK = {pin: (f"P{(pin - 1) % 6 // 2 + 1}" + ("" if pin % 2 else "_RETURN")) for pin in range(1, 13)}


PLANES = [f"{bus}{pole}" for bus in POWER for pole in ("_RETURN", "")]


def _lines(net):
    return {**{k: f"{net}{k}" for k in range(1, SLOTS_PER_TILE + 1)}, **{pin: "P1_RETURN" for pin in range(13, 17)}}


HEADERS = {"PA": ((54.61, 8.89), 0., 12, "top", LINK), "PB": ((8.89, 54.61), 90., 12, "top", LINK), "JS": ((50.8, 50.8), 135., 16, "top", _lines("A")),
           **{bus: (at, turn, 4, "top", {1: bus, 2: f"{bus}_RETURN", 3: bus, 4: f"{bus}_RETURN"})
              for bus, at, turn in (("P1", (66.04, 27.94), 0.), ("P2", (27.94, 66.04), 90.), ("P3", (34.29, 34.29), 135.))}}


@lru_cache(maxsize=1)
def power_plate():
    """A quarter of the plate under the cards: every power bus on every slot, each slot's own line to JS, a header for each bus to be
    hooked up at, and one at either end to the next quarter. All of them are inside the ring of cards."""
    return quarter("slot-ring-power", "POWER RING", {**BUS_NETS, ACTIVE: "A*"}, HEADERS, PLANES)


@lru_cache(maxsize=1)
def middle_plate():
    """A quarter of a plate between two rows of cards: what the power plate is to the row that stands on it, and the same buses and a
    line of its own (to JU, underneath) at the top edge of every card in the row below, whether a card comes up that far or not. Its
    buses are hooked up at its own headers, through the middle, so they need not be the voltages of the plate below."""
    contacts = lambda line: {**BUS_NETS, ACTIVE: f"{line}*"}
    return quarter("slot-ring-middle", "MIDDLE RING", contacts("A"), {**HEADERS, "JU": ((42.545, 42.545), 135., 16, "bottom", _lines("B"))}, PLANES,
                   under=contacts("B"), turn=MIDDLE_TURN, outward=MIDDLE_OUT)
