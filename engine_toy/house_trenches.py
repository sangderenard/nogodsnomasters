"""Projected service routes and removable floor access for the assembled house."""
import math

import numpy as np

import connector_bin as cbin
from light_modifiers import _panel
from light_table_parts import _machine, _port
from light_table_scene import Placement, compose
from pvc_parts import pipe_route
from room_parts import _box

TRENCH_Z=(2.68,3.04)
RIDGE_TRAY_Y=-.16
FLOOR_LANES={
    "power":(TRENCH_Z[0]+.06,-.21,.019,"black-nylon"),
    "audio":(TRENCH_Z[1]-.05,-.227,.011,"pvc-pipe-violet"),
    "data":(TRENCH_Z[1]-.10,-.249,.009,"pvc-pipe-blue"),
}


def _floor_span(document):
    lab=document["rooms"].get("clinical_lab")
    right=lab["at_m"][0]+lab["size_m"][0]-.25 if lab else 16.55
    return -1.74,right


def floor_service_route(document,start,end,medium,*,lane_offset_m=0.):
    """Land two drops in an installed trench lane and route along its span."""
    low,high=_floor_span(document)
    z,y,_,_=FLOOR_LANES[medium]
    z+=lane_offset_m
    if not TRENCH_Z[0]<z<TRENCH_Z[1]:
        raise ValueError("Cable lane leaves the floor trench")
    start,end=np.asarray(start,float),np.asarray(end,float)

    def drop(at):
        x=float(np.clip(at[0],low+.04,high-.04))
        return [at,np.array([at[0],y,at[2]]),np.array([x,y,at[2]]),np.array([x,y,z])]

    points=[]
    for point in (*drop(start),*reversed(drop(end))):
        if not points or np.linalg.norm(point-points[-1])>1e-8:
            points.append(point)
    return points


def ridge_datum(document):
    roof=next(n for n in document["nodes"] if n["identity"]=="bedrooms_roof/gable-roof.rear_deck")
    point=np.asarray(roof["reference_position"])
    x,_,t=np.asarray(roof["box_axes"])
    ridge=point+t*np.sign(t[1])*roof["body_half_extent_m"][2]
    return ridge,roof["body_half_extent_m"][0]


def _cut_trench_floor(document,covers):
    names=("generator/drain_floor/generator-floor.deck", "equipment/contents/shell/cutaway-shell.floor_right",
           "equipment/contents/shell/cutaway-shell.carpet","stairwell/structure/stair-and-landing.basement_floor",
           "stairwell/structure/stair-and-landing.bottom_landing","rumpus_room/shell/rumpus-room-shell.floor",
           "clinical_lab/shell/clinical-lab-shell.floor")
    z0,z1=TRENCH_Z
    additions=[]
    for node in document["nodes"]:
        identity=node["identity"]
        if not identity.startswith(names) or "shape" in node or "body_half_extent_m" not in node:
            continue
        x,y,z=node["reference_position"]
        w,h,d=node["body_half_extent_m"]
        if not z-d<z0<z1<z+d:
            continue
        far=dict(node,identity=f"{identity}_trench_front",reference_position=[x,y,(z+d+z1)/2],
                 body_half_extent_m=[w,h,(z+d-z1)/2],trench_floor_piece=identity)
        node.update(reference_position=[x,y,(z-d+z0)/2],body_half_extent_m=[w,h,(z0-z+d)/2])
        additions.append(far)
        if covers and "joist" not in identity and "soffit" not in identity and "rim" not in identity:
            additions.append(dict(node,identity=f"{identity}_trench_cover",material="galvanized-steel",
                reference_position=[x,y+h-.012,(z0+z1)/2],body_half_extent_m=[w,.012,(z1-z0)/2],
                part_role="removable-trench-cover",home_module="floor-trench-cover",trench_floor_piece=identity,
                access={"action":"lift","normally_installed":True}))
    document["nodes"].extend(additions)


def install_trenches(document,*,covers):
    _cut_trench_floor(document,covers)
    nodes={n["identity"]:n for n in document["nodes"]}
    lab=document["rooms"].get("clinical_lab")
    if lab:
        left=lab["at_m"][0]
        low=left-.31
    else:
        low=16.05
    start,right=_floor_span(document)
    z0,z1=TRENCH_Z
    mid=(z0+z1)/2
    ground=_machine("floor-trench","Basement service trench","Covered raceway, divided conductors, and a low-point drain.")
    for side,z in (("rear",z0-.012),("front",z1+.012),("divider",mid)):
        ground.parts.append(_box(f"floor-trench.{side}",(start,-.46 if side!="divider" else -.279,z-.012),
                                 (right,-.023 if side!="divider" else -.126,z+.012),
                                 "galvanized-steel",role="trench-divider" if side=="divider" else "trench-wall"))
    drain_z=z0+.083
    outer=((start,-.304,z0),(right,-.319,z0),(right,-.319,z1),(start,-.304,z1))
    aperture=tuple((low+dx,-.425,drain_z+dz) for dx,dz in
                   ((-.056,-.056),(.056,-.056),(.056,.056),(-.056,.056)))
    for index,(point,seat) in enumerate(zip(outer,aperture)):
        next_index=(index+1)%len(outer)
        ground.parts.append(_panel(f"floor-trench.bed_{index}",point,outer[next_index],aperture[next_index],
                                   seat,"galvanized-steel",role="trench-bed",panel_thickness_m=.012))
    drain=(low,-.447,drain_z)
    grate=cbin._lathe("floor-trench.sump",drain,(0,1,0),
                     [(0,.031),(0,.053),(.018,.053),(.018,.031),(0,.031)],
                     "galvanized-steel",role="trench-drain",home_module="trench-low-point-drain",
                     fluid="water",fluid_volume_l=.9,home_room="rumpus_room" if lab else "laundry",
                     invert_y_m=drain[1],service_layer="water")
    ground.parts.append(grate)
    _port(grate,"out","wastewater",drain,(0,-1,0),.030,role="trench-waste")
    for medium,(z,y,radius,material) in FLOOR_LANES.items():
        ground.parts.append(cbin._tube(f"floor-trench.{medium}",[(start,y,z),(right,y,z)],radius,material,
                                       role="trench-service",home_module=f"trench-{medium}-run"))
    drain_ends=[]
    if "water/water-service.sanitary_boundary" in nodes:
        out=nodes["water/water-service.sanitary_boundary"]["reference_position"]
        path=[drain,(drain[0],-.58,drain[2]),(-2.44,-.64,drain[2]),out]
        parts,path=pipe_route("floor-trench.drain_pipe",path,bore_m=.052,wall_m=.004,
                              bend_radius_m=.065,finish="greywater",circuit="trench_sump")
        for part in parts:
            part.attributes["service_layer"]="water"
        ground.parts.extend(parts)
        drain_ends.append({"identity":"water/trench_sump","a":"service_trenches/floor-trench.sump",
             "b":"water/water-service.sanitary_boundary","constraint":"condensate-line","circuit_identity":"floor_waste",
             "in_view":False,"radius":.026,"wall_thickness_m":.004,"fluid":"water","material":"pvc-pipe-grey",
             "route_length_m":math.fsum(math.dist(a,b) for a,b in zip(path,path[1:]))})
    ridge,half=ridge_datum(document)
    elevated=_machine("ridge-tray","Ridge service gutter","Separate roof lanes for the upper-room drops.")
    x0,x1=ridge[0]-half+.60,ridge[0]+half-.60
    for material,dz,role in (("galvanized-steel",-.071,"edge"),("galvanized-steel",.071,"divider"),
                             ("pvc-pipe-blue",.105,"data"),("black-nylon",-.026,"power")):
        at=ridge+[0,RIDGE_TRAY_Y,dz]
        elevated.parts.append(_box(f"ridge-tray.{role}",(x0,at[1]-.012,at[2]-.013),
                                    (x1,at[1]+.012,at[2]+.013),material,role="roof-ridge-raceway"))
    for module,placement in ((ground,"service_trenches"),(elevated,"roof_services")):
        graph=compose([Placement(placement,module,(0,0,0))])
        document["nodes"].extend(graph["nodes"])
    document["edges"].extend(drain_ends)
    document["trench_contract"]={"covers_installed":covers,"floor_bounds_xz_m":[start,right,z0,z1],
       "drain_m":list(drain),"roof_ridge_m":ridge.tolist(),"ridge_span_x_m":[x0,x1],
       "lanes":{"floor":["power","audio","data"],
       "ridge":["power","data"]}}
