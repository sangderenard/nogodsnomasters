"""Serializable dimensions, finishes and furnishings for the studio house."""
from dataclasses import asdict, dataclass, field, replace
import json
from math import atan2, degrees, fsum, isfinite, radians
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

import numpy as np

from house_parts import WINDOW_STYLES, bed, bookcase, dining_table
from house_terrain import BASEMENT_SOIL_REGIONS, PRESS_SPEED, rectangle_area
from light_table_scene import Placement, compose, yaw
from modular_assembly import AssembledMachine
from room_parts import construction_wall
from studio_materials import BRIDGE


WINDOW_SLOTS = {"bathroom_rear","living_rear","garage_rear","bedroom_west_front",
                "bedroom_east_front","bedroom_west_side","master_front","master_rear"}
FURNITURE = {"bed":bed,"bookcase":bookcase,"dining-table":dining_table}
CONSTRUCTION = {"stud-wall":construction_wall}
ROOM_SHELLS = {"bathroom","kitchen","living_room","bedroom_west","bedroom_east","master_bedroom","garage",
               "rumpus_room","clinical_lab","cellar","office","vestibule","master_bath"}
FURNISHABLE = ROOM_SHELLS|{"photo_studio","dark_studio"}
LABEL = re.compile(r"[a-z][a-z0-9_-]*\Z")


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
    # the garage's front bay over the lab terrace, for the machine tools: never so far the arbor ends narrower than deep
    garage_forward_m: float = 3.0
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
    basement_split_m: float | None = None
    subsurface_regions: dict = field(default_factory=dict)
    basement_cuts: tuple = ()
    basement_voids: tuple = ()
    wall_edits: tuple = ()
    wall_excavation: dict = field(default_factory=dict)
    door_openings: dict = field(default_factory=dict)
    pond_aquarium: dict = field(default_factory=dict)
    garden_programmer: str = "wall"
    garden_slots: int = 20
    garden_cards: tuple = (1,)
    chicken_coop: bool = False
    chicken_free_roam: bool = False
    chicken_count: int = 4
    # The network players in the lab's avatar rack (1 to 5) whose rear rockers start ON; the others start OFF.
    network_players: tuple = (1,)
    public_player_seats: int = 0
    seated_text: bool = False

    def __post_init__(self):
        if type(self.public_player_seats) is not int or not 0 <= self.public_player_seats <= 255:
            raise ValueError("Public seats must fit the Player machine's eight switches")
        if type(self.seated_text) is not bool:
            raise ValueError("Seated text must be enabled or disabled")
        if type(self.chicken_count) is not int or self.chicken_count < 1:
            raise ValueError("chicken_count must be a positive integer")
        if self.chicken_free_roam and not self.chicken_coop:
            raise ValueError("Free-ranging chickens need a coop")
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
        if self.basement_split_m is not None and not isfinite(self.basement_split_m):
            raise ValueError("Basement partition needs a finite position")
        for region, soil in self.subsurface_regions.items():
            capacity = soil.get("cavity_m3",0.)
            if region not in BASEMENT_SOIL_REGIONS or soil.get("profile","loam") not in PRESS_SPEED or not (
                isfinite(capacity) and capacity>=0
            ):
                raise ValueError("An underground region needs a soil profile and nonnegative cavity volume")
        for cut in self.basement_cuts:
            rect = cut["footprint_m"]
            soil, stone, cavity = (cut[key] for key in ("soil_m3","stone_m3","cavity_m3"))
            if cut["region"] not in BASEMENT_SOIL_REGIONS or not all(isfinite(x) for x in (*rect,soil,stone,cavity)) or not (
                rect[0]<rect[1] and rect[2]<rect[3] and rectangle_area(rect)>0 and soil>=0 and stone>=0
                and 0<=cavity<=soil+stone
            ):
                raise ValueError("Invalid saved basement excavation")
        for left,right,back,front in self.basement_voids:
            if not (all(isfinite(x) for x in (left,right,back,front)) and left<right and back<front):
                raise ValueError("Invalid saved basement void")
        for edit in self.wall_edits:
            room,sep,face=edit["wall"].partition("/")
            if not (sep and LABEL.fullmatch(room) and face in {"west","east","rear","front"}
                    and isfinite(edit["distance_m"])):
                raise ValueError("A saved wall edit needs a room face and finite distance")
        if self.door_openings:
            from house_openings import validate_opening

            for wall, opening in self.door_openings.items():
                validate_opening(wall, opening)
        if self.pond_aquarium:
            from aquarium_parts import pond_aquarium_options

            pond_aquarium_options(self.pond_aquarium)
        if self.garden_programmer not in {"none", "shelf", "wall"}:
            raise ValueError("The garden programmer mount is none, shelf or wall")
        if type(self.garden_slots) is not int or not 1 <= self.garden_slots <= 20:
            raise ValueError("The garden programmer accepts 1 to 20 slots")
        if any(type(i) is not int or not 1 <= i <= self.garden_slots for i in self.garden_cards):
            raise ValueError("A garden card needs a slot in the programmer")
        if len(set(self.garden_cards)) != len(self.garden_cards):
            raise ValueError("Only one garden card fits in each slot")
        if any(type(i) is not int or not 1 <= i <= 5 for i in self.network_players):
            raise ValueError("The avatar rack holds network players 1 to 5")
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
                if not LABEL.fullmatch(item["name"]) or item["machine"] not in (FURNITURE.keys()|CONSTRUCTION.keys()):
                    raise ValueError("An item needs a placement name and a declared machine")
                x,y,z=item["at_m"]
                if not all(isfinite(value) for value in (x,y,z,item.get("yaw_deg",0))):
                    raise ValueError("An item needs a finite room-local position and yaw")
                if item.get("world_space") and item["machine"] not in CONSTRUCTION:
                    raise ValueError("Only construction work orders use world-space locations")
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

    def move_wall(self, room, face, distance_m, *, expand_lot=True, elapsed_s=None):
        from building_parts import studio_house
        from house_wall_geometry import press_wall, wall_controls

        target = next((wall for wall in wall_controls(studio_house(plan=self).document,self)
                       if wall["key"]==f"{room}/{face}"),None)
        if target is None:
            raise ValueError(f"No editable {face} wall on {room}")
        return press_wall(self,target,distance_m,elapsed_s=elapsed_s)[0]

    def subsurface_map(self, receivers):
        regions = {}
        for region, bounds in receivers.items():
            settings = self.subsurface_regions.get(region,{})
            profile = settings.get("profile","loam")
            cuts = [cut for cut in self.basement_cuts if cut["region"]==region]
            displaced = {material:fsum(cut[f"{material}_m3"] for cut in cuts) for material in ("soil","stone")}
            filled = fsum(cut["cavity_m3"] for cut in cuts)
            regions[region] = {
                "surface_bounds_m":bounds,"profile":profile,"press_speed_m_s":PRESS_SPEED[profile],
                "cavity_capacity_m3":settings.get("cavity_m3",0.),"cavity_filled_m3":filled,
                "surface_heave_m3":max(0.,fsum(displaced.values())-filled),"displaced_m3":displaced,
                "excavated_footprints_m":[cut["footprint_m"] for cut in cuts],
            }
        return regions

    def seat_garden_card(self, slot, *, installed):
        if type(slot) is not int or not 1 <= slot <= self.garden_slots:
            raise ValueError("A garden card needs a slot in the programmer")
        cards = set(self.garden_cards)
        if installed:
            cards.add(slot)
        else:
            cards.discard(slot)
        return replace(self, garden_cards=tuple(sorted(cards)))

    def install_pond_aquarium(self, request):
        from aquarium_parts import pond_aquarium_options

        if self.pond_aquarium:
            raise ValueError("The surveyed pond chamber is already installed")
        return replace(self,pond_aquarium=pond_aquarium_options(request))

    def place_furniture(self, room, name, machine, at_m, yaw_deg, *, expand_room=False, world_space=False, construction=None):
        if world_space and expand_room:
            raise ValueError("A world-space construction pose must fit the room as built")
        rooms = dict(self.items)
        items = list(rooms.get(room, ()))
        furniture = {"name": name, "machine": machine, "at_m": at_m, "yaw_deg": yaw_deg}
        if world_space:
            furniture["world_space"]=True
        if construction is not None:
            furniture["construction"] = construction
        for index, item in enumerate(items):
            if item["name"] == name:
                furniture = {**item, **furniture}
                if not world_space:
                    furniture.pop("world_space",None)
                items[index] = furniture
                break
        else:
            items.append(furniture)
        rooms[room] = items
        plan = replace(self, items=rooms)
        if not expand_room:
            return plan

        from building_parts import studio_house
        from house_wall_geometry import press_wall, wall_controls

        target = next((wall for wall in wall_controls(studio_house(plan=self).document,self)
                       if wall["key"]==f"{room}/east"),None)
        if target is None:
            raise ValueError(f"No adjustable east boundary for {room}")
        bounds = target["footprint"]
        width = bounds[1]-bounds[0]
        nodes = _placed_furniture(furniture)["nodes"]
        right = max(node["reference_position"][0]+_box_reach(node)[0] for node in nodes)
        if right <= width:
            return plan
        expanded, distance = press_wall(plan,target,right-width)
        if width+distance+1e-9<right:
            raise ValueError(f"The {room} east wall meets another room; {name} does not fit there")
        return expanded


def _placed_furniture(item):
    factory = FURNITURE.get(item["machine"]) or CONSTRUCTION[item["machine"]]
    reverse = item.get("construction",{}).get("reverse_skins", False) if item["machine"]=="stud-wall" else False
    machine = factory(reverse_skins=True) if reverse else factory()
    placed = compose([Placement(item["name"], machine, item["at_m"], yaw(radians(item.get("yaw_deg", 0))))])
    if construction := item.get("construction"):
        framing = set(construction["framing_members"])
        for node in placed["nodes"]:
            if node["identity"].rpartition("/")[2] in framing:
                node["framing_connection"] = {
                    **construction["fastening"],
                    "count":4,
                    "entry_thickness_mm":construction["entry_thickness_mm"],
                    "engagement_mm":construction["engagement_mm"],
                    "profile_engagement_mm":construction["profile_engagement_mm"],
                    "profile_depth_mm":construction["profile_depth_mm"],
                    "head_standout_mm":construction["head_standout_mm"],
                    "tool":construction["tool"],
                    "treatment":construction["joint_treatment"],
                }
    return placed


def _box_reach(node):
    return np.asarray(node["body_half_extent_m"]) @ np.abs(node.get("box_axes",np.eye(3)))


def _room_item(item, placement):
    if not item.get("world_space"):
        return item
    rotation=np.eye(3) if placement.rotation is None else np.asarray(placement.rotation)
    location=rotation.T@(np.asarray(item["at_m"])-placement.at_m)
    right=rotation.T@np.asarray(yaw(radians(item["yaw_deg"])))[:,0]
    if abs(location[1])>.08:
        raise ValueError("The assembled wall must sit on the room floor")
    location[1]=0.
    return {**item,"at_m":location,"yaw_deg":degrees(atan2(-right[2],right[0]))}


def _occupied_bounds(nodes):
    for node in nodes:
        if ("body_half_extent_m" not in node or node.get("shape") is not None
            or node.get("render_primitive") is False):
            continue
        center=np.asarray(node["reference_position"])
        reach=_box_reach(node)
        yield center-reach,center+reach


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
        placed = _placed_furniture(_room_item(item,placement))
        width, height, depth = room["size_m"]
        back = room["back_m"]
        delta = {face:sum(edit["distance_m"] for edit in plan.wall_edits if edit["wall"]==f"{name}/{face}")
                 for face in ("west","east","rear","front")}
        lower = np.array((-delta["west"],0.,back-delta["rear"]))
        upper = np.array((width+delta["east"],height,back+depth+delta["front"]))
        occupied=tuple(_occupied_bounds(doc["nodes"])) if item.get("world_space") else ()
        for node in placed["nodes"]:
            center = np.asarray(node["reference_position"])
            reach = _box_reach(node)
            if np.any(center - reach < lower - 1e-9) or np.any(center + reach > upper + 1e-9):
                raise ValueError(f"{name}/{identity} crosses a wall, floor or ceiling")
            if any(np.all(np.minimum(hi,center+reach)-np.maximum(lo,center-reach)>.005)
                   for lo,hi in occupied):
                raise ValueError(f"{name}/{identity} overlaps existing room equipment or structure")
            node["house_item"]=identity
            if "material" in item:
                node["material"]=item["material"]
        doc["nodes"].extend(placed["nodes"])
        doc["edges"].extend(placed["edges"])
        contents.append(identity)
    room["finishes"]=finishes
    custom=AssembledMachine(source.identity,source.label,source.note,doc)
    return Placement(name,custom,placement.at_m,placement.rotation)
