"""Export walk surfaces and connections from the placed Machine Sim house.

The footprint of each floor and tread comes from the same parts as the cutaway.
Port positions, door actions and garage poses are carried in the graph's Y-up
metre frame. A floor-plan consumer uses the XZ projection of these same records.
"""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

UP=np.array((0.,1.,0.))
# one opening splits a deck into _left/_right/_rear/_front; several (the garage's roller well and trench) into
# numbered strips (house_parts._deck_skin)
FLOOR_SUFFIXES=("", "_left","_right","_rear","_front",*(f"_{k}" for k in range(16)))
FLOORS={
    "generator":tuple("generator/drain_floor/generator-floor.deck"+suffix for suffix in FLOOR_SUFFIXES),
    "equipment":("equipment/contents/shell/cutaway-shell.floor_right","equipment/contents/shell/cutaway-shell.carpet"),
    "laundry":("stairwell/structure/stair-and-landing.basement_floor","stairwell/structure/stair-and-landing.bottom_landing"),
    "entry_gallery":("stairwell/structure/stair-and-landing.upper_deck_entry",
                     "stairwell/structure/stair-and-landing.upper_deck_rear"),
    "bright_studio":tuple("photo_studio/shell/photo-studio-shell.deck"+suffix
                          for suffix in (*FLOOR_SUFFIXES,"_extension")),
    "dark_studio":tuple("dark_studio/shell/dark-studio-shell.felt"+suffix for suffix in FLOOR_SUFFIXES),
    "bathroom":("bathroom/shell/bathroom-shell.floor",),
    "kitchen":("kitchen/shell/kitchen-shell.floor",),
    "living_room":("living_room/shell/dining-room-shell.floor",),
    "bedroom_stairs_bottom":("bedroom_stairwell/shell/house-stair-bay.floor",),
    "bedroom_stairs_top":("bedroom_stairwell/shell/house-stair-bay.landing",),
    "bedroom_gallery":("bedroom_gallery/bedroom-gallery.deck",),
    "bedroom_west":("bedroom_west/shell/bedroom-west-shell.floor",),
    "bedroom_east":("bedroom_east/shell/bedroom-east-shell.floor",),
    "master_bedroom":("master_bedroom/shell/master-bedroom-shell.floor",),
    "master_bath":("master_bath/shell/master-bath.floor",),
    "office":("office/shell/office-shell.floor",),
    "vestibule":("vestibule/shell/vestibule-shell.floor",),
    "garage":tuple("garage/shell/garage-shell.floor"+s for s in FLOOR_SUFFIXES),
    "driveway":("foundation_and_yard/house-foundation.driveway",),
    "rear_path":("foundation_and_yard/house-foundation.entry_path",),
    "front_path":("foundation_and_yard/house-foundation.front_path",),
}
BASEMENT_FLOORS={name:tuple(f"{name}/shell/{name.replace('_','-')}-shell.floor"+suffix for suffix in FLOOR_SUFFIXES)
                 for name in ("rumpus_room","clinical_lab","cellar","plant_room")}
# The freight access (freight_access.py): the hall, the elevator's car, the plant stair's bottom landing, middle
# landing and top landing.
FREIGHT_FLOORS={
    "freight_hall":("freight_hall/shell/freight-hall-shell.floor","freight_elevator/shaft/freight-elevator.landing_sill"),
    "freight_car":("freight_elevator/car/freight-elevator-car.platform",),
    "plant_stair_bottom":("plant_stairwell/shell/plant-stairwell-shell.floor",),
    "plant_stair_landing":("plant_stairwell/shell/plant-stairwell-shell.landing",),
    "plant_stair_top":("stair_head/shell/stair-head-shell.floor",),
}
THRESHOLDS=(
    ("generator_equipment","generator","equipment","basement_services/contents/partition/",
     "basement_services/contents/portal/"),
    ("equipment_laundry","equipment","laundry","stair_portal/frame/","stair_portal/door/"),
    ("house_entry","rear_path","entry_gallery","stairwell/outside_entry/","stairwell/outside_entry/"),
    ("front_entry","front_path","vestibule","vestibule/front_door/","vestibule/front_door/"),
    ("vestibule_entry","vestibule","entry_gallery","stairwell/front_entry/","stairwell/front_entry/"),
    ("office_entry","vestibule","office","office_entry/frame/","office_entry/door/"),
    ("office_studio_entry","office","bright_studio","office_studio_entry/frame/","office_studio_entry/door/"),
    ("optics_entry","entry_gallery","dark_studio","dark_entry/frame/","dark_entry/door/"),
    ("studio_link","bright_studio","dark_studio","studio_arch/studio-arch.beam",None),
    ("bathroom_entry","entry_gallery","bathroom","bathroom_entry/frame/","bathroom_entry/door/"),
    ("kitchen_entry","entry_gallery","kitchen","kitchen_entry/frame/",None),
    ("kitchen_living","kitchen","living_room","kitchen_living_portal/frame/",None),
    ("living_stairs","living_room","bedroom_stairs_bottom","living_stairs_portal/frame/",None),
    ("garage_service_door","bedroom_stairs_bottom","garage","garage_separation/frame/","garage_separation/door/"),
    ("bedroom_west_entry","bedroom_gallery","bedroom_west","bedroom_west/entry/","bedroom_west/entry/"),
    ("bedroom_east_entry","bedroom_gallery","bedroom_east","bedroom_east/entry/","bedroom_east/entry/"),
    ("master_entry","bedroom_gallery","master_bedroom","master_entry/frame/","master_entry/door/"),
    ("master_bath","master_bedroom","master_bath","master_bath/entry/","master_bath/entry/"),
)
BASEMENT_THRESHOLDS=tuple((door,first,second,f"{door}/frame/",f"{door}/door/") for door,first,second in (
    ("rumpus_entry","laundry","rumpus_room"),("clinical_entry","rumpus_room","clinical_lab"),
    ("cellar_entry","rumpus_room","cellar"),
))+(("bay_hall_entry","cellar","clinical_lab","clinical_lab/entry/","clinical_lab/entry/"),)
LAB_THRESHOLD=("lab_entry","rumpus_room","clinical_lab","lab_entry/frame/","lab_entry/door/")
BAY_LAB_THRESHOLD=("bay_lab_entry","clinical_service_bay","clinical_lab","clinical_service_bay/door/","clinical_service_bay/door/")
FREIGHT_THRESHOLDS=(
    ("plant_stair_door","cellar","plant_stair_top","cellar/entry/",None),
    ("freight_stair_door","freight_hall","plant_stair_bottom","freight_hall/stair_door/frame/","freight_hall/stair_door/door/"),
)
STATIC_PARTS=(
    "stairwell/structure/","stairwell/flight/","bedroom_stairwell/shell/","solar/roof-weather-station.guard_mesh_",
    "bedroom_stairwell/flight/","bedroom_gallery/","foundation_and_yard/",
    "photo_studio/shell/","dark_studio/shell/","bathroom/shell/","bathroom/fixtures/",
    "kitchen/shell/","living_room/shell/","bedroom_west/shell/","bedroom_east/shell/",
    "bedroom_partition/",
    "bedroom_west_exterior/","bedroom_hall_exterior/","site/","generator/facade/","equipment/facade/",
    "generator/drain_floor/","generator/service_chase/","water/water-service.body",
    "bedroom_west/bed/","bedroom_east/bed/","photo_studio/photo_desk/photo-desk.","garage/shell/","garage/floor_steel/garage-steel.post_","garage/dyno/garage-dyno.stand_","studio_arch/",
    "master_bedroom/","master_bath/","office/","office_entry/","office_studio_entry/frame/",
    "vestibule/","master_entry/frame/",
    "rumpus_room/","clinical_lab/","clinical_service_bay/","cellar/","plant_room/","freight_hall/shell/","freight_hall/stair_door/frame/",
    "freight_elevator/shaft/","plant_stairwell/","stair_head/","driveway_wall/","service_trenches/","garden_shed/shell/",
    "rumpus_entry/frame/","clinical_entry/frame/","lab_entry/frame/","cellar_entry/frame/","stairwell/workbench/",
    "stairwell/fridge_freezer/","stairwell/chest_freezer/","water/laundry-sink.",
    "dark_entry/frame/","stair_portal/frame/","bathroom_entry/frame/","kitchen_entry/frame/",
    "kitchen_living_portal/frame/","living_stairs_portal/frame/","garage_separation/frame/",
    "basement_services/contents/partition/","generator/contents/shell/","equipment/contents/shell/",
)


def _surface(node):
    x,y,z=np.asarray(node["box_axes"],float)
    if not np.allclose(y,UP,atol=1e-8):
        raise ValueError(f"{node['identity']}: a walk surface needs a horizontal top")
    width,height,depth=np.asarray(node["body_half_extent_m"],float)
    top=np.asarray(node["reference_position"],float)+height*y
    polygon=[(top+i*width*x+j*depth*z).tolist() for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    return {"part":node["identity"],"polygon_m":polygon}


def _supported(surfaces, point, max_step=.046):
    candidates=[]
    for surface in surfaces:
        polygon=np.asarray(surface["polygon_m"])
        center=np.mean(polygon,axis=0)
        if abs(center[1]-point[1])>max_step:
            continue
        a=polygon[1]-polygon[0]
        b=polygon[3]-polygon[0]
        delta=np.asarray(point)-polygon[0]
        if all(-1e-6<=delta@axis/(axis@axis)<=1+1e-6 for axis in (a,b)):
            candidates.append(float(center[1]))
    return max(candidates) if candidates else None


def _door_data(nodes,prefix):
    if prefix is None:
        return None
    leaf, = (n for name,n in nodes.items() if name.startswith(prefix) and n.get("part_role")=="door-leaf")
    joint=leaf["joint"]
    origin=np.asarray(leaf["reference_position"])+joint["origin_offset"]
    data={"part":leaf["identity"],"open_action":joint["action"],"axis":joint["axis"],
            "hinge_m":origin.tolist(),"current_deg":joint["value_deg"],"limits_deg":joint["limit_deg"]}
    if "door_lock" in leaf:
        data["lock"]=leaf["door_lock"]
    if leaf.get("garden_gate"):
        data["members"]=[name for name,n in nodes.items() if name.startswith(prefix) and n.get("gate_leaf")]
    else:
        data["members"]=[name for name in nodes if name.startswith(leaf["identity"]+".")]
    return data


def _port(nodes,prefix):
    port, = (p for name,n in nodes.items() if name.startswith(prefix) for p in n.get("ports",())
             if p.get("port_role") in {"door-rough-opening","door-frame-seat"})
    return port


def _collision_boxes(nodes):
    # The photographic section walls take the same solid bounds as the room fabric.
    for name,node in nodes.items():
        role=node.get("part_role")
        if role=="tree-trunk" and node.get("shape")=="swept-tube":
            ends=np.asarray(node["sweep_points_m"])[[0,-1]]+node["reference_position"]
            radius=node["sweep_radius_m"]
            yield {"part":name,"center_m":ends.mean(axis=0).tolist(),"half_extent_m":[radius,float(ends[1,1]-ends[0,1])*.5,radius],
                   "axes":np.eye(3).tolist(),"moves":False,"role":role,"material":node.get("material"),
                   "walk_support":False,"item":None}
            continue
        half=node.get("body_half_extent_m")
        if (half is None or node.get("shape") is not None
                or (node.get("render_primitive") is False and not
                    (node.get("cutaway_hidden") or node.get("view_hidden") or node.get("garden_gate")))
                or any(float(value)<=0 for value in half)
                or not (name.startswith(STATIC_PARTS) or role in
                        {"door-leaf","door-panel","opening-frame","room-wall","exterior-wall","garden-wall","gate-post",
                         "lab-structural-deck","sculpture-plinth","arbor-post","arbor-girder","arbor-rafter","arbor-lath",
                         "yard-bin","garden-tool-rack","pv-service-platform","wheelbarrow-tub","sidewalk-door",
                         "coop-siding","coop-service-door","coop-run-frame"}
                        or node.get("house_item") or node.get("edited_terrain"))):
            continue
        yield {"part":name,"center_m":node["reference_position"],"half_extent_m":half,
               "axes":node.get("box_axes",np.eye(3).tolist()),
               "moves":role in {"door-leaf","door-panel","sidewalk-door"},"role":role,
               "material":node.get("physical_material",node.get("material")),"item":node.get("house_item")}
    # The tripod feet and modifiers stay visible. Walking contact follows
    # the narrow mast with a reduced player margin so the gaps remain usable.
    for name,base in nodes.items():
        if not name.startswith(("photo_studio/","dark_studio/")) or not name.endswith("light_table.tripod.hub"):
            continue
        prefix=name.removesuffix("hub")
        cap=nodes[prefix+"mast_top"]
        first=np.asarray(base["reference_position"],float)
        first[1]=min(n["reference_position"][1]-n["body_half_extent_m"][1] for part,n in nodes.items() if part.startswith(prefix+"foot_"))
        last=np.asarray(cap["reference_position"],float)
        radius=base["body_half_extent_m"][0]
        yield {"part":prefix+"mast","center_m":((first+last)*.5).tolist(),
               "half_extent_m":[radius,(last[1]-first[1])*.5,radius],"axes":np.eye(3).tolist(),
               "role":"light-stand-mast","walk_radius_scale":.22,"walk_support":False,
               "moves":False,"material":base.get("material"),"item":None}


def house_walk(graph):
    """Return floor polygons, stairs and openable thresholds for the full house."""
    nodes={n["identity"]:n for n in graph["nodes"]}
    finished_basement="rumpus_room" in graph["rooms"]
    freight="freight_hall" in graph["rooms"]
    floor_parts={**FLOORS,**BASEMENT_FLOORS,**(FREIGHT_FLOORS if freight else {})} if finished_basement else FLOORS
    segments=defaultdict(list)
    for node in nodes.values():
        if source:=node.get("trench_floor_piece"):
            segments[source].append(node)
    floors={room:[_surface(part) for name in names if name in nodes
                  for part in (nodes[name],*segments[name])] for room,names in floor_parts.items()}
    floors["driveway"].extend(_surface(node) for node in nodes.values()
                              if node["identity"].startswith("foundation_and_yard/house-foundation.driveway_"))
    for node in nodes.values():
        if zone:=node.get("garden_zone"):
            floors.setdefault(zone,[]).append(_surface(node))
        if room:=node.get("opening_floor"):
            # a cover of many pieces is walked on as one: its bearer's half extents, up to the cover's top
            walked=node if "walk_half_extent_m" not in node else {**node,"body_half_extent_m":node["walk_half_extent_m"]}
            floors.setdefault("bright_studio" if room=="photo_studio" else room,[]).append(_surface(walked))
    if "clinical_service_bay" in graph["rooms"]:
        # Append new places after all existing rooms so their saved archive
        # room ordinals, including the garden, retain their identities.
        part="clinical_service_bay/frame/dyno-service-bay.floor"
        floors["clinical_service_bay"]=[_surface(node) for node in (nodes[part],*segments[part])]
    if any(not surfaces for surfaces in floors.values()):
        missing=[name for name,surfaces in floors.items() if not surfaces]
        raise ValueError(f"The walk map requires these floors: {', '.join(missing)}")
    for node in nodes.values():
        if not node.get("house_item"):
            continue
        room=node["room_id"]
        surfaces=floors["bright_studio" if room=="photo_studio" else room]
        center=np.asarray(node["reference_position"],float)
        center[1]=surfaces[0]["polygon_m"][0][1]
        x,_,z=np.asarray(node.get("box_axes",np.eye(3)))
        dx,_,dz=node["body_half_extent_m"]
        if any(_supported(surfaces,center+i*dx*x+j*dz*z) is None for i in (-1,1) for j in (-1,1)):
            raise ValueError(f'{node["house_item"]} extends beyond its room floor ({room})')
    links=[]

    def link(name,a,b,threshold,normal,width,height,*,door=None):
        for sign in (-1,1):
            p1=np.asarray(threshold)+sign*.22*np.asarray(normal)
            p2=np.asarray(threshold)-sign*.22*np.asarray(normal)
            y1,y2=_supported(floors[a],p1),_supported(floors[b],p2)
            if y1 is not None and y2 is not None:
                p1[1],p2[1]=y1,y2
                links.append({"id":name,"kind":"door" if door else "opening","from":a,"to":b,
                              "threshold_m":list(threshold),"approaches_m":[p1.tolist(),p2.tolist()],
                              "clear_width_m":width,"clear_height_m":height,"door":door})
                return
        raise ValueError(f"{name}: its two approaches need floor support")

    def threshold_link(name,a,b,prefix,leaf):
        port=_port(nodes,prefix)
        normal=np.asarray(port["direction"])
        seat=port["port_role"]=="door-frame-seat"
        across=np.cross(normal,UP) if seat else np.cross(UP,normal)
        middle=np.asarray(port["position"])+float(port["radius_m"])*across
        framed=seat or leaf is not None
        link(name,a,b,middle,normal,2*float(port["radius_m"])-(.058 if framed else 0.),
             2.147 if framed else 2.18,door=_door_data(nodes,leaf))

    for name,a,b,prefix,leaf in (*THRESHOLDS,*(BASEMENT_THRESHOLDS if finished_basement else ()),
                                 *(FREIGHT_THRESHOLDS if finished_basement and freight else ())):
        if name in ("bay_hall_entry","clinical_entry") and "clinical_service_bay" in floors:
            b="clinical_service_bay"
        threshold_link(name,a,b,prefix,leaf)
    collisions=list(_collision_boxes(nodes))
    for opening in graph.get("room_openings",()):
        name=opening["id"]
        normal=np.asarray(opening["normal"])
        threshold=np.asarray(opening["threshold"])
        p1,p2=(threshold+sign*opening["reach"]*normal for sign in (-1,1))
        source={"photo_studio":"bright_studio"}.get(opening["room"],opening["room"])
        from_room=source if source in floors and _supported(floors[source],p1,.08) is not None else None
        if from_room is None:
            from_room=next((room for room,surfaces in floors.items() if _supported(surfaces,p1,.08) is not None),None)
        to_room=next((room for room,surfaces in floors.items() if room!=from_room
                      and _supported(surfaces,p2,.08) is not None),None)
        if from_room is None or to_room is None:
            raise ValueError("The opening needs supported approaches on both sides")
        p1[1]=_supported(floors[from_room],p1,.08)
        p2[1]=_supported(floors[to_room],p2,.08)
        cross=np.abs(np.cross(UP,normal))
        low=np.minimum(p1,p2)-.18*cross+[0.,.08,0.]
        high=np.maximum(p1,p2)+.18*cross+[0.,1.93,0.]
        for body in collisions:
            if body["part"].startswith(name+"/"):
                continue
            center=np.asarray(body["center_m"])
            half=np.asarray(body["half_extent_m"])@np.abs(body["axes"])
            if np.all(np.minimum(high,center+half)-np.maximum(low,center-half)>.005):
                raise ValueError("A fixed object obstructs the opening approach")
        door=_door_data(nodes,opening["leaf"])
        links.append({"id":name,"kind":"door" if door else "opening","from":from_room,"to":to_room,
                      "threshold_m":threshold.tolist(),"approaches_m":[p1.tolist(),p2.tolist()],
                      "clear_width_m":opening["width"],"clear_height_m":opening["height"],"door":door})
    garden=graph.get("site",{}).get("garden",{})
    for gate in garden.get("gateways",()):
        x,z=gate["center_xz_m"]
        y=graph["site"]["grade_y_m"]
        prefix=gate.get("door_prefix",f'estate_garden/garden.{gate["id"]}.')
        link(gate["id"],gate["from_zone"],gate["to_zone"],[x,y,z],[0,0,1],
             gate["clear_m"],gate["height_m"],door=_door_data(nodes,prefix))
    for opening in garden.get("side_openings",()):
        x,z=opening["at_xz_m"]
        link(opening["id"],"rear_path",opening["zone"],[x,graph["site"]["grade_y_m"],z],
             [1,0,0],1.38,2.4)
    # Openings into the outdoor rooms. An open-edged room (the lab arbor's deck) is entered over
    # whichever edge has the parent's floor beside it; if none does, the deck stays part of its parent.
    for opening in garden.get("room_openings",()):
        if opening["to"] not in floors or opening["from"] not in floors:
            continue
        y=graph["site"]["grade_y_m"]
        if "edges_xz" in opening:
            left,right,back,face=opening["edges_xz"]
            candidates=[((left+right)/2,face,(0,1)),((left+right)/2,back,(0,-1)),
                        (left,(back+face)/2,(-1,0)),(right,(back+face)/2,(1,0))]
        else:
            candidates=[(*opening["at_xz_m"],tuple(opening["normal_xz"]))]
        for x,z,(nx,nz) in candidates:
            try:
                link(opening["id"],opening["from"],opening["to"],[x,y,z],[nx,0,nz],opening["clear_m"],opening["height_m"])
                break
            except ValueError:
                continue
        else:
            floors[opening["from"]].extend(floors.pop(opening["to"]))

    a,b="bedroom_stairs_top","bedroom_gallery"
    p1=np.array(floors[a][0]["polygon_m"])
    p2=np.array(floors[b][0]["polygon_m"])
    join_z=(max(np.min(p1[:,2]),np.min(p2[:,2]))+min(np.max(p1[:,2]),np.max(p2[:,2])))/2
    link("upper_hall",a,b,[np.min(p1[:,0]),p1[0,1],join_z],[1,0,0],1.1,2.76)

    gate, = (n for n in nodes.values() if n.get("garage_opening"))
    g=gate["garage_opening"]
    garage_floor=np.concatenate([f["polygon_m"] for f in floors["garage"]])
    gate_x=float(np.max(garage_floor[:,0]))
    gate_y=float(garage_floor[0,1])
    z0,z1=g["span_m"]
    gate_poses={pose:[[gate_x+x,gate_y+y] for x,y in hinges] for pose,hinges in g["poses"].items()}
    from house_parts import garage_hinges
    panel_tracks=[[[gate_x+x,gate_y+y] for x,y in garage_hinges(index/48)] for index in range(49)]
    garage_prefix=gate["identity"].rpartition(".")[0]
    panel_members=[[name for name in nodes if name==f"{garage_prefix}.panel_{index}"
                    or name.startswith(f"{garage_prefix}.inset_{index}_")] for index in range(5)]
    link("garage_yard","garage","driveway",[gate_x,gate_y,(z0+z1)/2],[1,0,0],
         z1-z0,g["aperture_height_m"],door={"part":gate["identity"],"open_action":"open",
         "current_pose":g["pose"],"openness":g["openness"],"hinges_xy_m":gate_poses,
         "track":panel_tracks,"span_z_m":[z0,z1],"panels":panel_members})

    if "freight_hall" in floors:
        # the plant room's rear wall is open to the hall; the hall's end is open to the elevator's car
        def span(room):
            points=np.concatenate([surface["polygon_m"] for surface in floors[room]])
            return points.min(axis=0),points.max(axis=0)
        (h0,h1),(p0,_),(c0,c1)=span("freight_hall"),span("plant_room"),span("freight_car")
        x=(h0[0]+h1[0])/2
        link("freight_hall_entry","plant_room","freight_hall",[x,h1[1],(h1[2]+p0[2])/2],[0,0,1],h1[0]-h0[0],3.6)
        link("freight_car_entry","freight_hall","freight_car",[x,h1[1],(h0[2]+c1[2])/2],[0,0,1],h1[0]-h0[0],3.45)
        link("freight_apron_path","private_garden","rear_path",[x,3.0,-4.885],[0,0,1],5.6,2.4)
        # the car's ride: from the hall's floor up through the sidewalk doors to the yard at grade
        grade=graph["site"]["grade_y_m"]
        top=[x,grade,(c0[2]+c1[2])/2]
        yard=next((room for room,surfaces in floors.items() if room!="freight_car"
                   and _supported(surfaces,[x,grade,c1[2]+.30],.08) is not None),None)
        if yard is None:
            raise ValueError("freight_lift: the elevator needs yard at grade beside its doors")
        car, = (n for n in nodes.values() if n["identity"].endswith("freight-elevator-car.platform"))
        prefix="freight_elevator/car/"
        door_prefix="freight_elevator/doors/freight-elevator-doors."
        hall_prefix="freight_hall/shell/freight-hall-shell."
        lift={"car_members":[name for name in nodes if name.startswith(prefix) and not name.endswith(".gate")],
              "gate":prefix+"freight-elevator-car.gate",
              "leaves":[door_prefix+"leaf_w",door_prefix+"leaf_e"],
              "stations":[hall_prefix+"bottom_station",door_prefix+"top_station",hall_prefix+"lift_key",
                          prefix+"freight-elevator-car.car_station"],
              "controller":hall_prefix+"controller"}
        # shut, the two leaves carry whoever walks over them; they are boxes on the lift's own poses, not room floor
        lift["leaf_surfaces"]=[_surface(nodes[name]) for name in lift["leaves"]]
        centers=[np.asarray(nodes[name]["reference_position"]) for name in lift["stations"]]
        centers[0]+=np.array([.04,0,0])
        centers[1]+=np.array([0,.47,-.075])
        centers[3]+=np.array([.085,0,0])
        lift["controls_m"]=[center.tolist() for center in centers]
        links.append({"id":"freight_lift","kind":"lift","from":"freight_car","to":yard,
                      "threshold_m":top,"path_m":[[x,h1[1],top[2]],top],"travel_m":grade-h1[1],
                      "approaches_m":[[x,h1[1],top[2]],[x,grade,c1[2]+.30]],
                      "car":car["identity"],"car_record":car.get("car"),"lift":lift,"clear_width_m":c1[0]-c0[0],"clear_height_m":2.4})
    for name,a,b,prefix,count in (
        ("basement_stair","laundry","entry_gallery","stairwell/flight/straight-flight.tread_",16),
        ("bedroom_stair","bedroom_stairs_bottom","bedroom_stairs_top",
         "bedroom_stairwell/flight/straight-flight.tread_",16),
        *((("plant_stair_lower","plant_stair_bottom","plant_stair_landing",
            "plant_stairwell/shell/plant-stairwell-shell.flight_a.tread_",None),
           ("plant_stair_upper","plant_stair_landing","plant_stair_top",
            "plant_stairwell/shell/plant-stairwell-shell.flight_b.tread_",None))
          if "plant_stair_bottom" in floors else ()),
    ):
        treads=sorted((n for n in nodes.values() if n["identity"].startswith(prefix)),
                      key=lambda n:int(n["identity"].rpartition("_")[2]))
        surfaces=[_surface(tread) for tread in treads]
        if len(surfaces)<2 or (count is not None and len(surfaces)!=count):
            raise ValueError(f"{name}: expected {count or 'its'} treads and an upper landing")
        centers=np.asarray([np.mean(surface["polygon_m"],axis=0) for surface in surfaces])
        stride=centers[1]-centers[0]
        bottom,top=centers[0]-stride,centers[-1]+stride
        y0,y1=_supported(floors[a],bottom),_supported(floors[b],top)
        if y0 is None or y1 is None:
            raise ValueError(f"{name}: the stair needs two accessible landings")
        bottom[1],top[1]=y0,y1
        riser_prefix=prefix.replace("tread_","riser_")
        links.append({"id":name,"kind":"stair","from":a,"to":b,
                      "path_m":[bottom.tolist(),*centers.tolist(),top.tolist()],"treads":surfaces,
                      "risers":[identity for identity in nodes if identity.startswith(riser_prefix)]})

    # Keep every existing portal ordinal stable for the stored traversals.
    if "clinical_service_bay" in floors:
        threshold_link(*BAY_LAB_THRESHOLD)
        threshold_link(*LAB_THRESHOLD)

    reached={"rear_path"}
    while True:
        next_rooms={room for link_info in links for room in (link_info["from"],link_info["to"])
                    if {link_info["from"],link_info["to"]}&reached}
        if next_rooms<=reached:
            break
        reached.update(next_rooms)
    if reached!=set(floors):
        raise ValueError(f"Rooms disconnected from the rear entrance: {sorted(set(floors)-reached)}")

    entry=next(conn for conn in links if conn["id"]=="house_entry")
    walk={"schema":"engine-toy.house-walk-v1","frame":{"unit":"m","up":"Y","plan_axes":["X","Z"]},
          "floor_surfaces":floors,"connections":links,"collision_boxes":collisions,
          "spawn":{"floor":"rear_path","position_m":entry["approaches_m"][0]}}
    if terrain := [_surface(node) for node in nodes.values() if node.get("edited_terrain") or node.get("service_platform")]:
        walk["terrain_surfaces"] = terrain
    if pond := next((n for n in nodes.values() if n.get("part_role")=="pond-floor"),None):
        # the pond's bottom, out to the step on the basin's side (house_garden._pond): the package lays it on the round
        # tile's own pose, so it goes when the pond is dug
        x,y,z=np.asarray(pond["reference_position"],float)
        y+=max(at for at,_ in pond["lathe_profile_m"])
        walk["pond_floor"]=[{"part":pond["identity"],"polygon_m":
                             [[x+i*a,y,z+j*b] for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]}
                            for a,b in ((1.17,1.17),(1.65,1.),(1.,1.65))]
    walk["room_contracts"]={name:{"floor_parts":[surface["part"] for surface in surfaces],
          "interfaces":[connection["id"] for connection in links if name in (connection["from"],connection["to"])],
          "parent":graph["rooms"].get(name,{}).get("parent",{"laundry":"stairwell","entry_gallery":"stairwell","master_bath":"master_bedroom"}.get(name,"house"))}
          for name,surfaces in floors.items()}
    walk["camera"] = house_cameras(walk)
    if "site" in graph:
        walk["site"]=graph["site"]
    if "home_name" in graph:
        walk["home_name"]=graph["home_name"]
    if "architectural_view" in graph:
        walk["architectural_view"]=graph["architectural_view"]
    if "trench_contract" in graph:
        walk["trench_contract"]=graph["trench_contract"]
    if "outdoor_sun" in graph:
        sun=graph["outdoor_sun"]
        direction=np.asarray(sun["direction"],float)
        walk["outdoor_sun"]={**sun,"direction":(direction/np.linalg.norm(direction)).tolist()}
    return walk


def house_cameras(walk, *, overhead_azimuth=32., overhead_elevation=52., overhead_distance=None,
                  first_person_floor=None, first_person_at=None, first_person_yaw=None,
                  first_person_pitch=0., eye_height=1.64):
    """Use the same metre frame for freely placed overhead and eye-level cameras."""
    geometry=np.concatenate([polygon["polygon_m"] for floor in walk["floor_surfaces"].values()
                             for polygon in floor])
    low,high=geometry.min(axis=0),geometry.max(axis=0)
    pivot=(low+high)/2
    distance=np.linalg.norm(high-low)*1.2 if overhead_distance is None else overhead_distance
    if distance <= 0 or not 0 < overhead_elevation < 90 or eye_height <= 0:
        raise ValueError("House cameras need positive distance and eye height, and elevation in (0, 90]")
    yaw,pitch=np.radians([overhead_azimuth,overhead_elevation])
    orbit=np.array([np.sin(yaw)*np.cos(pitch),np.sin(pitch),np.cos(yaw)*np.cos(pitch)])
    entry=next(link for link in walk["connections"] if link["id"]=="house_entry")
    floor=walk["spawn"]["floor"] if first_person_floor is None else first_person_floor
    foot=np.array(walk["spawn"]["position_m"] if first_person_at is None else first_person_at)
    foot_y=_supported(walk["floor_surfaces"][floor],foot)
    if foot_y is None:
        raise ValueError(f"First-person camera needs floor support in {floor}")
    eye=np.array([foot[0],foot_y+eye_height,foot[2]])
    across=np.subtract(entry["approaches_m"][1],entry["approaches_m"][0])
    yaw=np.arctan2(across[0],across[2]) if first_person_yaw is None else np.radians(first_person_yaw)
    pitch=np.radians(first_person_pitch)
    direction=np.array([np.sin(yaw)*np.cos(pitch),np.sin(pitch),np.cos(yaw)*np.cos(pitch)])
    return {
        "overhead":{"eye_m":(pivot+distance*orbit).tolist(),"target_m":pivot.tolist(),
                    "fov_degrees":36.,"pivot_m":pivot.tolist(),"distance_m":float(distance)},
        "first_person":{"eye_m":eye.tolist(),"target_m":(eye+direction).tolist(),"fov_degrees":62.,
                        "floor":floor,"eye_height_m":eye_height},
    }


def main():
    from dataclasses import replace

    from building_parts import studio_cutaway, studio_house
    from house_config import HousePlan

    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--garage-pose",choices=("closed","vent","open"))
    parser.add_argument("--cutaway",action="store_true",help="use the cutaway display and door poses")
    parser.add_argument("--blueprint",type=Path,help="write a vector floor plan from the same house graph")
    parser.add_argument("--plan",type=Path,help="build the house from a JSON recipe")
    parser.add_argument("--clip-depth",type=float,help="cutaway depth in metres from the front facade")
    parser.add_argument("--move-wall", nargs=3, action="append", default=[],
                        metavar=("ROOM", "FACE", "METRES"), help="push a supported wall outward by a signed distance")
    parser.add_argument("--press-wall", nargs=4, action="append", default=[],
                        metavar=("ROOM", "FACE", "METRES", "SECONDS"), help="advance a wall at its soil region's press speed")
    parser.add_argument("--soil-region", nargs=3, action="append", default=[],
                        metavar=("REGION", "PROFILE", "CAVITY_M3"), help="configure an underground region")
    parser.add_argument("--expand-lot", action=argparse.BooleanOptionalAction, default=True,
                        help="extend the lot where a free exterior wall needs space")
    parser.add_argument("--expand-room", action="store_true", help="expand a supported east wall to fit furniture")
    parser.add_argument("--wall-finish", nargs=2, action="append", default=[],
                        metavar=("ROOM", "MATERIAL"), help="change a room's wall finish")
    parser.add_argument("--place", nargs=7, action="append", default=[],
                        metavar=("ROOM", "NAME", "FURNITURE", "X", "Y", "Z", "YAW"),
                        help="place or move furniture using room-local metres and yaw in degrees")
    parser.add_argument("--save-plan", type=Path, help="save the validated recipe after exporting the walk map")
    parser.add_argument("--grade", nargs=4, type=float, action="append", default=[],
                        metavar=("X", "Z", "RADIUS", "RISE"), help="raise or lower the lawn in world metres")
    parser.add_argument("--erode", type=int, help="thermal erosion passes over edited lawn")
    parser.add_argument("--dig", nargs=3, action="append", default=[], metavar=("X","Z","STEPS"),
                        help="raise or lower one half-metre lawn cell by signed 12.5 cm steps")
    parser.add_argument("--garden-programmer",choices=("none","shelf","wall"), help="add the two-door garden shed")
    parser.add_argument("--garden-slots",type=int, help="number of PCB slots in the shared sprinkler programmer")
    parser.add_argument("--garden-card",type=int,action="append",help="set the populated slots (repeatable)")
    card_changes = parser.add_argument_group("Edit the saved programmer")
    card_changes.add_argument("--install-garden-card",type=int,action="append",default=[],metavar="SLOT")
    card_changes.add_argument("--remove-garden-card",type=int,action="append",default=[],metavar="SLOT")
    args=parser.parse_args()
    plan=HousePlan.load(args.plan) if args.plan else HousePlan()
    if args.soil_region:
        regions = dict(plan.subsurface_regions)
        for region, profile, cavity in args.soil_region:
            regions[region] = {"profile":profile,"cavity_m3":float(cavity)}
        plan = replace(plan,subsurface_regions=regions)
    for room, face, distance in args.move_wall:
        plan = plan.move_wall(room, face, float(distance), expand_lot=args.expand_lot)
    for room, face, distance, elapsed in args.press_wall:
        plan = plan.move_wall(room,face,float(distance),expand_lot=args.expand_lot,elapsed_s=float(elapsed))
    if args.wall_finish:
        finishes = dict(plan.finishes)
        for room, material in args.wall_finish:
            finishes[room] = {**finishes.get(room, {}), "walls": material}
        plan = replace(plan, finishes=finishes)
    for room, name, furniture, x, y, z, yaw_deg in args.place:
        plan = plan.place_furniture(room, name, furniture, [float(x), float(y), float(z)],
                                    float(yaw_deg), expand_room=args.expand_room)
    blocks = [((math.floor(float(x)*2)+.5)*.5, (math.floor(float(z)*2)+.5)*.5, .25,
               int(steps)*.125, "block") for x,z,steps in args.dig]
    if args.grade or blocks:
        plan = replace(plan, terrain_brushes=(*plan.terrain_brushes, *args.grade, *blocks))
    if args.erode is not None:
        plan = replace(plan, terrain_erosion_passes=args.erode)
    plan = replace(plan, **{key: value for key, value in
                   (("garden_programmer",args.garden_programmer),("garden_slots",args.garden_slots),
                    ("garden_cards",args.garden_card)) if value is not None})
    for slot in args.remove_garden_card:
        plan = plan.seat_garden_card(slot,installed=False)
    for slot in args.install_garden_card:
        plan = plan.seat_garden_card(slot,installed=True)
    if args.clip_depth is not None:
        plan=replace(plan,clip_depth_m=args.clip_depth)
    build=studio_cutaway if args.cutaway or args.clip_depth is not None else studio_house
    options={} if args.garage_pose is None else {"garage_pose":args.garage_pose}
    data=house_walk(build(plan=plan,**options).document)
    args.output.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    if args.blueprint:
        from house_blueprint import blueprint
        args.blueprint.write_text(blueprint(data),encoding="utf-8")
    if args.save_plan:
        plan.save(args.save_plan)


if __name__=="__main__":
    main()
