"""Material custody and assembly for the stud-wall build sheet."""
from collections import Counter
from dataclasses import dataclass, replace

import numpy as np

from src.compiler.abstract_ui_tools import EntityInventory, InventoryItem
from house_walk import _supported
from light_table_scene import yaw
from room_parts import STUD, stud_wall_sheet
from construction_work import DEFAULT_FRAMING, FRAMING, Fastener, JointTreatment
from dataclasses import asdict


@dataclass(frozen=True)
class WallSite:
    identity: str
    room: str
    at_m: tuple
    yaw_deg: float
    materials: EntityInventory
    assembled: bool = False

    @classmethod
    def place_sheet(cls, identity, room, at_m, yaw_deg):
        if not identity:
            raise ValueError("The construction sheet needs an identity")
        return cls(identity,room,at_m,yaw_deg,EntityInventory(f"{identity}/materials",identity))

    def preview(self):
        """Room-local wall parts, with the same transforms used for permanent placement."""
        return {"room":self.room,"at_m":self.at_m,"yaw_deg":self.yaw_deg,
                "parts":stud_wall_sheet()["parts"],"colour":(.25,.78,1.),"opacity":.28}

    def needed(self):
        required = Counter(stud_wall_sheet()["materials"])
        for item in self.materials.items:
            required[dict(item.properties)["material"]] -= item.quantity
        return +required

    def deposit(self, actor, item_id, quantity):
        if self.assembled:
            raise ValueError("The sheet has already become a wall")
        item = actor.item(item_id)
        material = dict(item.properties).get("material")
        if item.is_tool or type(quantity) is not int or not 0 < quantity <= min(item.quantity,self.needed()[material]):
            raise ValueError("The sheet cannot take that material or quantity")
        remaining = actor.remove(item_id)
        if quantity < item.quantity:
            remaining = remaining.add(replace(item,quantity=item.quantity-quantity))
        existing = next((part for part in self.materials.items if part.stack_key == material),None)
        if existing:
            stock = self.materials.remove(existing.identity).add(replace(existing,quantity=existing.quantity+quantity))
        else:
            bound = f"{self.identity}/materials/{material}"
            capacity = stud_wall_sheet()["materials"][material]
            stock = self.materials.add(replace(item,identity=bound,entity=bound,quantity=quantity,
                                               maximum_stack=capacity,stack_key=material,slot=None))
        return replace(self,materials=stock),remaining

    def assemble(self, plan, actor, name, *, fastener=None, head_standout_mm=0., treatment=None):
        if self.assembled:
            raise ValueError("This sheet has already been used")
        if self.needed():
            raise ValueError("The construction site needs its remaining materials")
        tool = actor.item(actor.active_tool.item) if actor.active_tool else None
        tool_kind = dict(tool.properties).get("tool_kind") if tool else None
        if not tool_kind:
            raise ValueError("Equip a fastening tool to assemble the wall")
        if any(item["name"] == name for item in plan.items.get(self.room,())):
            raise ValueError("A construction site needs a new placement identity")
        recipe = stud_wall_sheet()
        selected = fastener or FRAMING[DEFAULT_FRAMING]
        work = selected.estimate(tool_kind,recipe["framing_fasteners"],STUD*1000,head_standout_mm)
        work["framing_members"] = recipe["framing_members"]
        work["joint_treatment"] = asdict(treatment or JointTreatment())
        finished = plan.place_furniture(self.room,name,"stud-wall",self.at_m,self.yaw_deg,construction=work)
        return finished,replace(self,materials=replace(self.materials,items=()),assembled=True)


def assemble_at(plan, rooms, origin, heading, materials, *, tool="hammer",
                fastener=None, head_standout_mm=0., joint=None):
    """Resolve the live ghost's world pose to a room and use the same site and stock rules."""
    recipe = stud_wall_sheet()
    if materials != recipe["materials"]:
        raise ValueError("The site needs the entire sheet's materials")
    origin = np.asarray(origin, dtype=float)
    heading = float(heading)
    if origin.shape != (3,) or not np.all(np.isfinite(origin)) or not np.isfinite(heading):
        raise ValueError("Invalid placed construction sheet pose")
    rotation = np.asarray(yaw(np.radians(heading)))
    parts = recipe["parts"]
    corners = np.asarray([np.asarray(part["at_m"])+np.asarray(part["half_m"])*[x,y,z]
                          for part in parts for x in (-1,1) for y in (-1,1) for z in (-1,1)])
    occupied = {item["name"] for items in plan.items.values() for item in items}
    serial = 1
    while f"built-wall-{serial}" in occupied:
        serial += 1
    identity = f"built-wall-{serial}"
    for name, room in rooms.items():
        floor_points = origin + (corners*[1,0,1]) @ rotation.T
        if any(_supported(room["floors"],point) is None for point in floor_points):
            continue
        basis = np.asarray(room["rotation"])
        relative = (origin-np.asarray(room["at_m"])) @ basis
        local_basis = basis.T @ rotation
        world_corners = relative + corners @ local_basis.T
        back = room["back_m"]
        width,height,depth = room["size_m"]
        if np.any(world_corners.min(axis=0)<np.array([0.,0.,back])-1e-7) or np.any(
                world_corners.max(axis=0)>np.array([width,height,back+depth])+1e-7):
            continue
        angle = float(np.degrees(np.arctan2(local_basis[0,2],local_basis[0,0])))
        site = WallSite.place_sheet(identity,name,tuple(map(float,relative)),angle)
        actor = EntityInventory("wall-builder","Player")
        for material,count in materials.items():
            item = InventoryItem(material,material,material,quantity=count,maximum_stack=count,
                                 properties=(("material",material),))
            actor = actor.add(item)
            site,actor = site.deposit(actor,material,count)
        installed = InventoryItem("tool","tool",tool,is_tool=True,properties=(("tool_kind",tool),))
        finished,_ = site.assemble(plan,actor.add(installed).equip(installed.identity),identity,
                                   fastener=Fastener(**fastener) if fastener else None,
                                   head_standout_mm=head_standout_mm,
                                   treatment=JointTreatment(**joint) if joint else None)
        return finished
    raise ValueError("Choose a level indoor floor with space for the whole wall")
