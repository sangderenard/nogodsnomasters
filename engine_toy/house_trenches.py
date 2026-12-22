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
    # 1 in steel fuel pipe, kept 0.12 m from the power lane
    "fuel":(TRENCH_Z[0]+.18,-.235,.0167,"steel-pipe"),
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
        for path in document.get("trench_contract",{}).get("rack_paths",()):
            if path["medium"]==medium and path["level"]=="floor" and _inside(path,at):
                tap=(path["spine_x_m"],y,FLOOR_LANES[medium][0])
                return [at,(at[0],y,at[2]),*_path_between(path,at,tap),(tap[0],y,z)]
        x=float(np.clip(at[0],low+.04,high-.04))
        return [at,np.array([at[0],y,at[2]]),np.array([x,y,at[2]]),np.array([x,y,z])]

    return _distinct([*drop(start),*reversed(drop(end))])


def _distinct(points):
    clean=[]
    for point in points:
        point=np.asarray(point,float)
        if not clean or np.linalg.norm(point-clean[-1])>1e-8:
            clean.append(point)
    return clean


def _inside(path,point):
    x0,x1,z0,z1=path["bounds_xz_m"]
    return x0<=point[0]<=x1 and z0<=point[2]<=z1


def _tap(path,point):
    """Nearest point on one of the finite branches or the common spine."""
    x,_,z=point
    sx,y=path["spine_x_m"],path["height_m"]
    options=[(None,np.array([sx,y,np.clip(z,*path["span_z_m"])]))]
    for i,(lo,hi,rz) in enumerate(path["rows_xxz_m"]):
        options.append((i,np.array([np.clip(x,lo,hi),y,rz])))
    return min(options,key=lambda pair:math.dist(pair[1],point))


def _path_between(path,start,end):
    a,p=_tap(path,start)
    b,q=_tap(path,end)
    points=[p]
    if a!=b:
        sx=path["spine_x_m"]
        points.extend(((sx,p[1],p[2]),(sx,q[1],q[2])))
    return _distinct([*points,q])


def rack_route(document,start,end,*,medium="data",level=None):
    """Keep a patch local to its room. Join the nearest compatible installed lane."""
    choices=[]
    for path in document.get("trench_contract",{}).get("rack_paths",[]):
        if path["medium"]!=medium or level and path["level"]!=level:
            continue
        if not all(_inside(path,p) for p in (start,end)):
            continue
        run=_path_between(path,start,end)
        y=path["height_m"]
        points=_distinct([start,(start[0],y,start[2]),*run,(end[0],y,end[2]),end])
        cost=sum(math.dist(a,b) for a,b in zip(points,points[1:]))
        choices.append((cost,path["id"],points))
    if choices:
        _,identity,points=min(choices,key=lambda item:item[0])
        return identity,points
    return None,None


def fit_data_drops(document,machine,name,points):
    """Sleeve each floor penetration up to its mouth and carry the tail into the duct."""
    from cable_factory import _fillet
    y=FLOOR_LANES["data"][1]
    for suffix,at in (("a",points[0]),("b",points[-1])):
        if at[1]<=0:
            continue
        for path in document.get("trench_contract",{}).get("rack_paths",()):
            if path["id"].endswith("/floor.data") and _inside(path,at):
                _,tap=_tap(path,at)
                spur=_distinct([(at[0],.034,at[2]),(at[0],y,at[2]),tap])
                machine.parts.append(cbin._tube(f"{name}.{suffix}_duct",_fillet(spur,.035),.011,
                    "pvc-pipe-blue",sweep_inner_radius_m=.008,role="optical-fiber-conduit",
                    service_layer="data",service_raceway=path["id"]))
                break


def _rack_paths(document,nodes,contract):
    """Derive divided ceiling trays and buried data branches from placed rack drops."""
    from cable_factory import _fillet
    from collections import defaultdict
    feeds=defaultdict(list)
    for node in nodes.values():
        if feed:=node.get("rack_ceiling_feed"):
            # Sweep offsets have already been rotated by compose.
            point=np.asarray(node["reference_position"])+node["sweep_points_m"][0]
            feeds[node["room_id"]].append((node,feed,point))
    branches={b["room"]:b for b in document.get("house_electrical",{}).get("branches",())}
    for room,drops in feeds.items():
        if room not in branches or room not in document["rooms"]:
            continue
        branch=branches[room]
        breaker=nodes[branch["part"]]
        panel=nodes["electrical/"+branch["panel"]+".body"]
        x0,_,z0=document["rooms"][room]["at_m"]
        w,_,depth=document["rooms"][room]["size_m"]
        px,py,pz=panel["reference_position"]
        sx=float(np.clip(px,x0+.16,x0+w-.16))
        ceiling=float(min(p[1] for _,_,p in drops))
        rows=[]
        for _,_,p in sorted(drops,key=lambda drop:drop[2][2]):
            if not rows or p[2]-rows[-1][0][2]>.32:
                rows.append([])
            rows[-1].append(p)
        layout=[]
        for row in rows:
            xs=[p[0] for p in row]
            layout.append((min(sx,min(xs)-.30),max(sx,max(xs)+.30),float(np.median([p[2] for p in row]))-.17))
        machine=_machine("rack-services","Rack service paths","Ceiling tray and floor branches to the rack aisles.")
        scope=f"rack_services_{room}"
        paths={}
        for key,medium,y,offset,origin_z in (
                ("ceiling","power",ceiling-.046,-.042,pz),
                ("ceiling","data",ceiling-.046,.042,pz),
                ("floor","data",FLOOR_LANES["data"][1],0.,FLOOR_LANES["data"][0])):
            lane=f"{key}.{medium}"
            spine=sx-offset
            rows_at=[(min(lo,spine),max(hi,spine),z+offset) for lo,hi,z in layout]
            zs=[origin_z,*[row[2] for row in rows_at]]
            path={"id":f"{scope}/{lane}","room":room,"medium":medium,"level":key,
                  "height_m":y,"bounds_xz_m":[x0,x0+w,z0,z0+depth],"spine_x_m":spine,
                  "span_z_m":[min(zs),max(zs)],"rows_xxz_m":rows_at}
            paths[lane]=path
            contract.setdefault("rack_paths",[]).append(path)
            spans=[((spine,y,min(zs)),(spine,y,max(zs))),
                   *[((lo,y,z),(hi,y,z)) for lo,hi,z in rows_at]]
            for i,(a,b) in enumerate(spans):
                name=f"{lane}.{i}"
                if key=="floor":
                    machine.parts.append(cbin._tube(name,[a,b],.034,"pvc-pipe-blue",sweep_inner_radius_m=.029,
                        role="optical-fiber-conduit",service_layer="data",service_raceway=path["id"]))
                else:
                    # Each half of the divided tray has its own bed and upturned outside lip.
                    side=np.array((1,0,0) if i==0 else (0,0,1))
                    for suffix,off,span,h in (("bed",0,.042,.003),("lip",-.040,.002,.024),("lip2",.040,.002,.024)):
                        shift=side*off+[0,h-.026,0]
                        half=side*span+[0,h,0]
                        machine.parts.append(_box(f"{name}.{suffix}",a+shift-half,b+shift+half,
                            "galvanized-steel",role="ceiling-cable-tray",service_raceway=path["id"],
                            service_layer="electrical" if medium=="power" else "data"))
        power=paths["ceiling.power"]
        y=power["height_m"]
        root=(power["spine_x_m"],y,pz)
        machine.parts.append(cbin._tube("panel_riser",[(root[0],py+panel["body_half_extent_m"][1],pz),root],
            .030,"galvanized-steel",role="power-conduit",service_layer="electrical",sweep_inner_radius_m=.026))
        for i,(node,feed,at) in enumerate(sorted(drops,key=lambda d:d[0]["identity"])):
            base=node["identity"].removesuffix(feed["conduit"])
            rack=base.rstrip("/").rsplit("/",1)[0]
            outlet=base+feed["outlet"]
            inlet=rack+"/"+feed["inlet"]
            cord=base+feed["cord"]
            if any(k not in nodes for k in (outlet,inlet,cord)):
                raise ValueError(f"Unseated ceiling drop {outlet} to {inlet}")
            tap=(at[0],y,at[2])
            layout_run=_path_between(power,root,tap)
            seat=np.asarray(node["reference_position"])+node["sweep_points_m"][-1]
            route=_distinct([(root[0],py+panel["body_half_extent_m"][1],pz),root,*layout_run,tap,seat])
            points=_fillet(route,.024)
            name=f"feed_{i}"
            machine.parts.append(cbin._tube(name,points,.005,"black-nylon",role="rack-branch-cable",
                service_layer="electrical",service_raceway=power["id"],service_cable=name))
            spur=_distinct([layout_run[-1],tap])
            if len(spur)>1:
                machine.parts.append(cbin._tube(f"spur_{i}",spur,.011,"galvanized-steel",
                    role="power-conduit",service_layer="electrical",sweep_inner_radius_m=.008))
            contract.setdefault("rack_drops",[]).append({"outlet":outlet,"inlet":inlet,"circuit":branch["id"],
                "tap_m":layout_run[-1].tolist(),"path":power["id"],"jacket":f"{scope}/{name}"})
            for leg,a,b,jacket in (("branch",breaker["identity"],outlet,f"{scope}/{name}"),
                                  ("inlet",outlet,inlet,cord)):
                for core in ("line","neutral","protective-earth"):
                    document["edges"].append({"identity":f"home-service/{room}/{outlet}/{leg}/{core}",
                        "a":a,"b":b,"jacket":jacket,"in_view":False,"constraint":"electrical-service",
                        "transport_domain":"electrical","circuit_identity":branch["id"],"conductor":core})
        graph=compose([Placement(scope,machine,(0,0,0))])
        document["nodes"].extend(graph["nodes"])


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
           "clinical_lab/shell/clinical-lab-shell.floor", "clinical_service_bay/frame/dyno-service-bay.floor")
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
    _rack_paths(document,nodes,document["trench_contract"])
