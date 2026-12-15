"""Lay out the solid ground behind accessible basement walls."""

import math

from house_terrain import rectangle_overlap
from house_wall_geometry import _soil_region


CELL = .65
LAYERS = 4
DEPTH_CELLS = 4
MAX_DEPTH_CELLS = 10


def excavation_sites(controls, walk):
    """Reserve a bounded, non-overlapping excavation and a surface spoil bank."""
    sites = []
    candidates = []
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
                wall["forward"]<2*CELL+.15 or right-left<1.3 or height<2.10):
            continue
        plane=wall["plane"]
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
        members=set(wall["members"])
        obstacles=[(lo[axis],hi[axis]) for part,lo,hi in solids if part not in members and
                   min(hi[cross],right)-max(lo[cross],left)>.08 and
                   min(hi[1],floor+height)-max(lo[1],floor+.04)>.08]
        limit=min(MAX_DEPTH_CELLS,math.floor((wall["forward"]-.15+1e-8)/CELL))
        site={"wall":wall["key"],"axis":axis,"sign":sign,"plane":plane,"floor":floor,
                      "left":left,"columns":math.ceil((right-left)/CELL),"across":right-left,
                      "depth":CELL,"layers":LAYERS,"rise":height/LAYERS,
                      "packing":packing,"cavity":wall["runtime"]["cavity"],"grade":wall["grade"],
                      "lawn":lawn}
        candidates.append((site,limit,obstacles))

    def reserve(site,count,obstacles):
        plane,sign,axis=site["plane"],site["sign"],site["axis"]
        tip=plane+sign*CELL*count
        contact=sorted((plane+sign*.32,tip))
        if any(min(hi,contact[1])-max(lo,contact[0])>.035 for lo,hi in obstacles):
            return False
        near,far=sorted((plane,tip))
        left,right=site["left"],site["left"]+site["across"]
        footprint=(near,far,left,right) if axis==0 else (left,right,near,far)
        if any(other is not site and rectangle_overlap(footprint,other["footprint"]) for other in sites):
            return False
        site.update(depth_cells=count,footprint=footprint)
        return True

    # Give the established banks their original footprint before any bank grows.
    # Additional rows append after the saved cells at that wall.
    for site,limit,obstacles in candidates:
        if limit>=DEPTH_CELLS and reserve(site,DEPTH_CELLS,obstacles):
            sites.append(site)
    for site,limit,obstacles in candidates:
        existing=site.get("depth_cells",1)
        for depth in range(limit,existing,-1):
            if reserve(site,depth,obstacles):
                if existing==1:
                    sites.append(site)
                break
    return sites
