"""Material custody and assembly for the stud-wall build sheet."""
from collections import Counter
from dataclasses import dataclass, replace

from src.compiler.abstract_ui_tools import EntityInventory
from room_parts import stud_wall_sheet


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

    def assemble(self, plan, actor, name):
        if self.assembled:
            raise ValueError("This sheet has already been used")
        if self.needed():
            raise ValueError("The construction site needs its remaining materials")
        tool = actor.item(actor.active_tool.item) if actor.active_tool else None
        if not tool or dict(tool.properties).get("tool_kind") != stud_wall_sheet()["required_tool"]:
            raise ValueError("Equip a screwdriver to assemble the wall")
        if any(item["name"] == name for item in plan.items.get(self.room,())):
            raise ValueError("A construction site needs a new placement identity")
        finished = plan.place_furniture(self.room,name,"stud-wall",self.at_m,self.yaw_deg)
        return finished,replace(self,materials=replace(self.materials,items=()),assembled=True)
