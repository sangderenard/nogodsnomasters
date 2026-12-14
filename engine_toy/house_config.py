"""Serializable dimensions, finishes and furnishings for the studio house."""
from dataclasses import asdict, dataclass, field, replace
import json
from math import isfinite, radians
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

import numpy as np

from house_parts import WINDOW_STYLES, bed, bookcase, dining_table
from light_table_scene import Placement, compose, yaw
from modular_assembly import AssembledMachine
from studio_materials import BRIDGE


WINDOW_SLOTS = {"bathroom_rear","living_rear","garage_rear","bedroom_west_front",
                "bedroom_east_front","bedroom_west_side","master_front","master_rear"}
FURNITURE = {"bed":bed,"bookcase":bookcase,"dining-table":dining_table}
ROOM_SHELLS = {"bathroom","kitchen","living_room","bedroom_west","bedroom_east","master_bedroom","garage",
               "rumpus_room","clinical_lab","cellar","office","vestibule","master_bath"}
FURNISHABLE = ROOM_SHELLS|{"photo_studio","dark_studio"}
LABEL = re.compile(r"[a-z][a-z0-9_-]*\Z")
MOVABLE_WALLS = {
    ("kitchen", "east"): "kitchen_width",
    ("living_room", "east"): "living_width",
    ("garage", "east"): "garage_width",
    ("vestibule", "front"): "vestibule_depth",
}


@dataclass(frozen=True)
class HousePlan:
    name: str = "Studio house"
    kitchen_width: float = 3.55
    living_width: float = 5.36
    stair_width: float = 1.42
    garage_width: float = 5.48
    master_width: float = 7.25
    office_width: float = 4.35
    vestibule_width: float = 3.12
    vestibule_depth: float = 7.30  # shared front-room depth for the office and vestibule
    lot_depth_scale: float = 3.
    courtyard_width_m: float = 8.60
    lab_extension_m: float = 10.85
    finish_basement: bool = True
    trench_covers: bool = True
    solar_travel_deg: float = 14.
    clip_depth_m: float | None = None
    service_layers: tuple = ("electrical","water","ventilation")
    dark_lighting: str = "laser"
    roof_overhang: float = .48
    roof_material: str = "roof-shingle"
    setbacks_m: tuple = (2.25,4.85,2.35,7.60)  # west, east, rear, front
    windows: dict = field(default_factory=dict)
    finishes: dict = field(default_factory=dict)
    items: dict = field(default_factory=dict)
    omit_beds: tuple = ()
    terrain_brushes: tuple = ()
    terrain_erosion_passes: int = 0
    garden_programmer: str = "wall"
    garden_slots: int = 20
    garden_cards: tuple = (1,)

    def __post_init__(self):
        for key,minimum in (("kitchen_width",3.23),("living_width",4.65),("stair_width",1.32),
                            ("garage_width",3.8),("master_width",3.6),("office_width",2.5),
                            ("vestibule_width",1.88),("vestibule_depth",2.20),("roof_overhang",0.),
                            ("lot_depth_scale",2.5),("courtyard_width_m",7.0),("lab_extension_m",0.)):
            number=getattr(self,key)
            if not isfinite(number) or number<minimum:
                raise ValueError(f"{key} must be at least {minimum:g} m")
        if len(self.setbacks_m)!=4 or not all(isfinite(value) and value>0 for value in self.setbacks_m):
            raise ValueError("The lot needs positive west, east, rear and front setbacks")
        if self.setbacks_m[1]<.22 or self.setbacks_m[2]<1.18:
            raise ValueError("The lot must contain the garage approach and rear entry path")
        if self.setbacks_m[3]<self.vestibule_depth+.30:
            raise ValueError("The lot needs space beyond the vestibule door")
        if not isfinite(self.solar_travel_deg) or not 0<=self.solar_travel_deg<=22:
            raise ValueError("Solar pivot travel must be between 0 and 22 degrees")
        if self.clip_depth_m is not None and (not isfinite(self.clip_depth_m) or self.clip_depth_m<0):
            raise ValueError("The section depth must be a nonnegative distance")
        if set(self.service_layers)-{"electrical","water","ventilation"}:
            raise ValueError("Service layers are electrical, water and ventilation")
        if self.dark_lighting not in {"laser","utility","off"}:
            raise ValueError("Dark studio lighting must be laser, utility or off")
        if self.windows.keys()-WINDOW_SLOTS or set(self.windows.values())-(WINDOW_STYLES.keys()|{"solid"}):
            raise ValueError("Unknown window location or window style")
        if self.roof_material not in BRIDGE:
            raise ValueError("The roof finish must name a Machine Sim material")
        if self.finishes.keys()-ROOM_SHELLS or self.items.keys()-FURNISHABLE:
            raise ValueError("A customization names a room outside its supported options")
        if set(self.omit_beds)-{"bedroom_west","bedroom_east","master_bedroom"}:
            raise ValueError("Standard beds can only be removed from bedrooms")
        if type(self.terrain_erosion_passes) is not int or not 0 <= self.terrain_erosion_passes <= 64:
            raise ValueError("Terrain erosion accepts 0 to 64 passes")
        if self.garden_programmer not in {"none", "shelf", "wall"}:
            raise ValueError("The garden programmer mount is none, shelf or wall")
        if type(self.garden_slots) is not int or not 1 <= self.garden_slots <= 20:
            raise ValueError("The garden programmer accepts 1 to 20 slots")
        if any(type(i) is not int or not 1 <= i <= self.garden_slots for i in self.garden_cards):
            raise ValueError("A garden card needs a slot in the programmer")
        if len(set(self.garden_cards)) != len(self.garden_cards):
            raise ValueError("Only one garden card fits in each slot")
        for x, z, radius, rise, *shape in self.terrain_brushes:
            if not all(isfinite(value) for value in (x, z, radius, rise)) or radius <= 0:
                raise ValueError("A terrain brush needs a finite position, positive radius and signed rise")
            if shape and shape != ["block"]:
                raise ValueError("Unknown terrain brush shape")
        for finishes in self.finishes.values():
            if finishes.keys()-{"floor","walls","ceiling"} or set(finishes.values())-BRIDGE.keys():
                raise ValueError("Finishes must name a room surface and a Machine Sim material")
        for items in self.items.values():
            if len({item["name"] for item in items})!=len(items):
                raise ValueError("Item names must be distinct within the room")
            for item in items:
                if not LABEL.fullmatch(item["name"]) or item["machine"] not in FURNITURE:
                    raise ValueError("An item needs a placement name and a furniture machine")
                x,y,z=item["at_m"]
                if not all(isfinite(value) for value in (x,y,z,item.get("yaw_deg",0))):
                    raise ValueError("An item needs a finite room-local position and yaw")
                if "material" in item and item["material"] not in BRIDGE:
                    raise ValueError("An item finish must name a Machine Sim material")

    def window(self, slot, default="twin"):
        return self.windows.get(slot,default)

    @classmethod
    def load(cls, path):
        return cls(**json.loads(Path(path).read_text(encoding="utf-8-sig")))

    def save(self, path):
        path = Path(path)
        payload = json.dumps(asdict(self), indent=2, allow_nan=False) + "\n"
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                delete=False) as temporary:
            pending = Path(temporary.name)
            try:
                temporary.write(payload)
                temporary.close()
                pending.replace(path)
            finally:
                pending.unlink(missing_ok=True)

    def move_wall(self, room, face, distance_m, *, expand_lot=False):
        """Move an authored dimension outward by a signed distance."""
        dimension = MOVABLE_WALLS.get((room, face))
        if dimension is None:
            raise ValueError(f"The {room} {face} wall has no movable dimension")
        value = getattr(self, dimension) + distance_m
        changes = {dimension: value}
        if dimension == "vestibule_depth" and expand_lot and isfinite(value):
            west, east, rear, front = self.setbacks_m
            changes["setbacks_m"] = (west, east, rear, max(front, value + .30))
        return replace(self, **changes)

    def seat_garden_card(self, slot, *, installed):
        if type(slot) is not int or not 1 <= slot <= self.garden_slots:
            raise ValueError("A garden card needs a slot in the programmer")
        cards = set(self.garden_cards)
        if installed:
            cards.add(slot)
        else:
            cards.discard(slot)
        return replace(self, garden_cards=tuple(sorted(cards)))

    def place_furniture(self, room, name, machine, at_m, yaw_deg, *, expand_room=False):
        rooms = dict(self.items)
        items = list(rooms.get(room, ()))
        furniture = {"name": name, "machine": machine, "at_m": at_m, "yaw_deg": yaw_deg}
        for index, item in enumerate(items):
            if item["name"] == name:
                furniture = {**item, **furniture}
                items[index] = furniture
                break
        else:
            items.append(furniture)
        rooms[room] = items
        plan = replace(self, items=rooms)
        if not expand_room:
            return plan

        dimension = MOVABLE_WALLS.get((room, "east"))
        if dimension is None:
            return plan
        width = getattr(plan, dimension)
        nodes = _placed_furniture(furniture)["nodes"]
        right = max(node["reference_position"][0] + _box_reach(node)[0] for node in nodes)
        return plan.move_wall(room, "east", right - width) if right > width else plan


def _placed_furniture(item):
    machine = FURNITURE[item["machine"]]()
    return compose([Placement(item["name"], machine, item["at_m"], yaw(radians(item.get("yaw_deg", 0))))])


def _box_reach(node):
    return np.asarray(node["body_half_extent_m"]) @ np.abs(node["box_axes"])


def customize_room(placement, plan):
    name=placement.name
    if name not in (plan.finishes.keys()|plan.items.keys()|set(plan.omit_beds)):
        return placement
    source=placement.machine
    doc=source.build_graph()
    room=doc["room"]
    contents=room["contents"]
    if name in plan.omit_beds:
        doc["nodes"]=[node for node in doc["nodes"] if node["placement"]!="bed"]
        contents.remove("bed")
    finishes=plan.finishes.get(name,{})
    for node in doc["nodes"]:
        finish=node.get("room_finish")
        if finish in finishes:
            node["material"]=finishes[finish]
    for item in plan.items.get(name,()):
        identity=item["name"]
        if identity in contents:
            raise ValueError(f"{name} already has an item named {identity}")
        placed = _placed_furniture(item)
        width, height, depth = room["size_m"]
        back = room["back_m"]
        lower, upper = np.array((0., 0., back)), np.array((width, height, back + depth))
        for node in placed["nodes"]:
            center = np.asarray(node["reference_position"])
            reach = _box_reach(node)
            if np.any(center - reach < lower - 1e-9) or np.any(center + reach > upper + 1e-9):
                raise ValueError(f"{name}/{identity} crosses a wall, floor or ceiling")
            node["house_item"]=identity
            if "material" in item:
                node["material"]=item["material"]
        doc["nodes"].extend(placed["nodes"])
        doc["edges"].extend(placed["edges"])
        contents.append(identity)
    room["finishes"]=finishes
    custom=AssembledMachine(source.identity,source.label,source.note,doc)
    return Placement(name,custom,placement.at_m,placement.rotation)
