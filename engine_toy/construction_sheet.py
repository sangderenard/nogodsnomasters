"""Material custody and assembly for the stud-wall build sheet."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from math import isfinite, radians
from typing import TYPE_CHECKING

import numpy as np

from dataclasses import asdict
from room_parts import STUD, stud_wall_sheet
from construction_work import DEFAULT_FRAMING, FRAMING, Fastener, JointTreatment

if TYPE_CHECKING:
    from src.compiler.abstract_ui_tools import EntityInventory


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
        from src.compiler.abstract_ui_tools import EntityInventory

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

    def assemble(self, plan, actor, name, *, world_space=False, fastener=None, head_standout_mm=0., treatment=None, reverse_skins=False):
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
        if tool_kind=="screwdriver":
            tool_kind="phillips"
        selected = fastener or FRAMING["wood-screw-50" if tool_kind=="phillips" else DEFAULT_FRAMING]
        work = selected.estimate(tool_kind,recipe["framing_fasteners"],STUD*1000,head_standout_mm)
        work["framing_members"] = recipe["framing_members"]
        work["joint_treatment"] = asdict(treatment or JointTreatment())
        if type(reverse_skins) is not bool:
            raise ValueError("Skin orientation must be a flag")
        if reverse_skins:
            work["reverse_skins"] = True
        finished = plan.place_furniture(self.room,name,"stud-wall",self.at_m,self.yaw_deg,world_space=world_space,construction=work)
        return finished,replace(self,materials=replace(self.materials,items=()),assembled=True)


def project_wall(plan, controls, request):
    """Validate an approved native work order against the authored wall recipe."""
    from house_config import FURNISHABLE, LABEL
    from light_table_scene import yaw
    from src.compiler.abstract_ui_tools import EntityInventory, InventoryItem

    name=request["site"]
    at=request["at_m"]
    angle=request["yaw_deg"]
    if (not isinstance(name,str) or not LABEL.fullmatch(name) or not isinstance(at,list) or len(at)!=3
        or not all(type(value) in (int,float) and isfinite(value) for value in (*at,angle))):
        raise ValueError("Construction needs a named site and a finite world-space pose")
    recipe=stud_wall_sheet()
    if request["tool"]!="screwdriver" and not request.get("fastener"):
        raise ValueError("Equip a screwdriver for the supplied screws or deposit compatible fasteners")
    amounts=request["escrow"]
    if (not isinstance(amounts,dict) or set(amounts)!=set(recipe["materials"]) or
        any(type(amounts[key]) is not int or amounts[key]!=count for key,count in recipe["materials"].items())):
        raise ValueError("Deposit the exact build sheet materials before assembly")
    rotation=np.asarray(yaw(radians(angle)))
    wall=recipe["parts"]
    centers=np.asarray([part["at_m"] for part in wall])@rotation.T+np.asarray(at)
    half=np.asarray([part["half_m"] for part in wall])@np.abs(rotation.T)
    lo,hi=(centers-half).min(axis=0),(centers+half).max(axis=0)
    room=next((entry["room"] for entry in controls if entry.get("room") in FURNISHABLE
               and abs(entry["low"][1]-at[1])<=.08 and hi[1]<=entry["high"][1]+.01
               and entry["footprint"][0]-.002<=lo[0]<=hi[0]<=entry["footprint"][1]+.002
               and entry["footprint"][2]-.002<=lo[2]<=hi[2]<=entry["footprint"][3]+.002),None)
    if room is None:
        raise ValueError("The wall needs one room with enough floor area and headroom")
    if any(part["name"]==name for parts in plan.items.values() for part in parts):
        raise ValueError("The construction site was already assembled")
    site=WallSite.place_sheet(name,room,tuple(at),angle)
    actor=EntityInventory("builder","builder")
    for material,quantity in amounts.items():
        item=InventoryItem(material,material,material,properties=(("material",material),),
                           maximum_stack=quantity,quantity=quantity)
        actor=actor.add(item)
        site,actor=site.deposit(actor,item.identity,quantity)
    tool=InventoryItem("assembly-tool","assembly-tool","Assembly tool",is_tool=True,
                       properties=(("tool_kind",request["tool"]),))
    actor=actor.add(tool).equip(tool.identity)
    completed,_=site.assemble(plan,actor,name,world_space=True,
        fastener=Fastener(**request["fastener"]) if request.get("fastener") else None,
        head_standout_mm=request.get("head_standout_mm",0.),treatment=JointTreatment(**request.get("joint",{})),
        reverse_skins=request.get("reverse_skins", False))
    return completed


def stock_rack():
    """Two sets of pre-cut material bundles available for physical pickup."""
    from light_table_parts import _machine
    from room_parts import _box

    rack=_machine("construction-stock","Wall construction stock","Bundles for the office's stud-wall sheet.")
    materials=stud_wall_sheet()["materials"]
    for y in (.42,.91):
        rack.parts.append(_box(f"shelf_{int(y*100)}",(-.22,y-.045,-.94),(.22,y,.94),"galvanized-steel"))
    for sign in (-1,1):
        z=sign*.91
        rack.parts.append(_box(f"side_{sign}",(-.22,0,z-.02),(.22,.96,z+.02),"galvanized-steel"))
    descriptions={
        "pine-framing":"Pine framing",
        "utility-plaster":"Utility plaster panels",
        "white-stucco":"White wall panels",
    }
    for level,y in enumerate((.42,.91),1):
        for column,(material,quantity) in enumerate(materials.items()):
            z=(column-1)*.55
            rack.parts.append(_box(f"kit_{level}_{material}",(-.14,y,z-.225),(.14,y+.13,z+.225),
                                   material,construction_stock={"material":material,"quantity":quantity,
                                                                "label":descriptions[material]}))
    return rack


def stock_inventory(nodes):
    entries=[]
    for name,node in nodes.items():
        if stock:=node.get("construction_stock"):
            count=stock.get("quantity",stock.get("count"))
            fastener=stock.get("fastener",{})
            label=stock.get("label",fastener.get("label",stock["material"]))
            siblings=[name.rpartition("/")[0]+"/"+suffix for suffix in stock.get("siblings",())]
            if any(member not in nodes for member in siblings):
                raise ValueError(f"Missing bundle members for {name}")
            entries.append({"part":name,"label":f"{label} × {count}","tool":False,
                            "requires_tool":False,"members":[name,*siblings],"position":node["reference_position"],
                            "normal":[0,0,0],"radius":.13 if fastener else .21,
                            "construction_material":stock["material"] or "fastener",
                            "construction_quantity":count,"fastener":fastener})
        if tool:=node.get("construction_tool"):
            members=[key for key in nodes if any(key.endswith(suffix) for suffix in node["tool_members"])]
            entries.append({"part":name,"label":tool["label"],"tool":True,"requires_tool":False,
                            "members":members,"position":node["reference_position"],"normal":[0,0,0],
                            "radius":.105,"construction_tool":tool})
    return sorted(entries,key=lambda entry: entry.get("construction_material")=="raw-pine")
