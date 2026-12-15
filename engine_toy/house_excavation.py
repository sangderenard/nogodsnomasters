"""Lay out the solid ground behind accessible basement walls."""

import math

from house_terrain import rectangle_overlap
from house_wall_geometry import _soil_region


CELL = .65
LAYERS = 4
DEPTH_CELLS = 4


def excavation_sites(controls, walk):
    """Reserve a bounded, non-overlapping excavation and a surface spoil bank."""
    sites = []
    boxes = walk["collision_boxes"]
    solids = []
    for box in boxes:
        center = box["center_m"]
        extent = [sum(abs(axis[i])*r for axis,r in zip(box["axes"],box["half_extent_m"])) for i in range(3)]
        solids.append((box["part"],[v-r for v,r in zip(center,extent)],[v+r for v,r in zip(center,extent)]))
    for wall in controls:
        axis,sign=wall["axis"],wall["sign"]
        cross=2-axis
        floor=wall["low"][1]
        left,right=wall["low"][cross],wall["high"][cross]
        height=min(2.45,wall["high"][1]-floor)
        if (wall["floor_to_grade"]<height+.15 or not wall["members"] or not wall["lawn"] or
                wall["forward"]<CELL*DEPTH_CELLS+.15 or right-left<1.3 or height<2.10):
            continue
        plane=wall["plane"]
        tip=plane+sign*CELL*DEPTH_CELLS
        near,far=sorted((plane,tip))
        inside=sorted((plane+sign*.32,tip))
        if any(part not in wall["members"] and min(hi[axis],inside[1])-max(lo[axis],inside[0])>.035 and
               min(hi[cross],right)-max(lo[cross],left)>.08 and
               min(hi[1],floor+height)-max(lo[1],floor+.04)>.08 for part,lo,hi in solids):
            continue
        footprint=(near,far,left,right) if axis==0 else (left,right,near,far)
        if any(rectangle_overlap(footprint,site["footprint"]) for site in sites):
            continue
        lawn=list(wall["lawn"])
        if sign>0:
            lawn[axis]=max(lawn[axis],plane)
            lawn[axis+1]=min(lawn[axis+1],lawn[axis]+4.)
        else:
            lawn[axis+1]=min(lawn[axis+1],plane)
            lawn[axis]=max(lawn[axis],lawn[axis+1]-4.)
        if lawn[axis+1]-lawn[axis]<1.:
            continue
        region=_soil_region(wall)
        packing={"clay":.24,"loam":.17,"sand":.09}[region.get("profile","loam")]
        sites.append({"wall":wall["key"],"axis":axis,"sign":sign,"plane":plane,"floor":floor,
                      "left":left,"columns":math.ceil((right-left)/CELL),"across":right-left,
                      "depth_cells":DEPTH_CELLS,"depth":CELL,"layers":LAYERS,"rise":height/LAYERS,
                      "packing":packing,"cavity":wall["runtime"]["cavity"],"grade":wall["grade"],
                      "lawn":lawn,"footprint":footprint})
    return sites
