"""A machine not built yet: it stands in its place as a clear blue planned object on infrastructure already installed,
and takes the supplies its bill of materials names until it can be assembled.

The wall's construction site (construction_sheet.WallSite) is the same idea for a stud wall: a blue preview taking
deposited materials, assembled by the player when nothing is missing. A planned machine is a machine's own parts with
everything that makes them work taken off: no controls, no boards, no ports, no fuel, no law, only the shape, so
nothing of it runs until it is built. Its bill says what it takes and which house maker makes each line
(planned_bill); a line no house maker can make is reported, not hidden.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field, replace

#: the planned object's look (construction_sheet.WallSite.preview): a clear blue
PLANNED_MATERIAL = "planned-blue"
PLANNED_COLOUR = (.25, .78, 1.)
PLANNED_OPACITY = .28

#: the attributes a planned part keeps: its shape and where it is, nothing that works
SHAPE_KEYS = frozenset({
    "shape", "box_axes", "sweep_points_m", "sweep_radius_m", "sweep_sides", "lathe_axis", "lathe_profile_m",
    "lathe_segments", "lathe_u", "keyed_axis", "keyed_stations_m", "keyed_u", "in_view", "label_region",
})


@dataclass(frozen=True)
class BillLine:
    """One line of a planned machine's bill: what it is, how many, and every maker its work passes through in order
    (house fabricators, the engine shop, the woodshop, a maker still to be built, or `purchased` from a supplier).
    `made_with` names the stock it draws."""
    key: str
    count: float
    makers: tuple
    made_with: tuple = ()
    note: str = ""


@dataclass(frozen=True)
class PlannedMachine:
    site: str
    label: str
    machine: str            # the builder that makes the finished machine
    bill: tuple             # BillLine
    deposited: dict = field(default_factory=dict)

    def needed(self) -> Counter:
        need = Counter({line.key: line.count for line in self.bill})
        need.subtract(self.deposited)
        return +need

    def deposit(self, key: str, count: float) -> "PlannedMachine":
        if count <= 0 or count > self.needed()[key]:
            raise ValueError(f"{self.label} does not take {count} of {key}")
        return replace(self, deposited={**self.deposited, key: self.deposited.get(key, 0) + count})

    def ready(self) -> bool:
        return not self.needed()

    def record(self) -> dict:
        return {"site": self.site, "label": self.label, "machine": self.machine,
                "colour": list(PLANNED_COLOUR), "opacity": PLANNED_OPACITY,
                "bill": [{"key": line.key, "count": line.count, "makers": list(line.makers),
                          "made_with": list(line.made_with), "note": line.note} for line in self.bill],
                "deposited": dict(self.deposited), "needed": dict(self.needed()),
                # the makers the house must build before it can make every line
                "makers_to_build": sorted({m for line in self.bill for m in line.makers if m not in HOUSE_MAKERS})}


def _house_makers():
    import manufacture

    return frozenset(manufacture.FABRICATOR) | {"purchased"}


#: who in the house can make a bill line (manufacture.FABRICATOR's fabricators), and `purchased`: bought finished
HOUSE_MAKERS = _house_makers()


def plan(machine, site: str, *, keep=()):
    """Turn `machine`'s parts into the planned site `site`, except those whose identity is in `keep` (the
    infrastructure already installed, which works). A planned part keeps its shape and its place; it is drawn
    planned-blue and carries `planned`, and an engine bay keeps its engine's mesh, drawn the same way."""
    for part in machine.parts:
        if part.identity in keep:
            continue
        bay = part.attributes.get("engine_bay")
        part.attributes = {k: v for k, v in part.attributes.items() if k in SHAPE_KEYS}
        if bay:
            part.attributes["engine_bay"] = {**bay, "planned": True}
        part.attributes["planned"] = {"site": site}
        part.material = PLANNED_MATERIAL
        part.part_role = "planned"
        part.ports = []
        part.actuator = None
        part.fluid = None
    return machine
