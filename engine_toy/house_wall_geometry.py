"""Clearance and geometry for walls discovered from the placed rooms."""

from dataclasses import replace

import numpy as np

from house_parts import WALL_DEPTH
from house_terrain import PRESS_SPEED, excavate, surface_heave
from light_table_scene import _placed


FACES = {"west":(0,-1),"east":(0,1),"rear":(2,-1),"front":(2,1)}
EPSILON = 1e-7


def room_bounds(room):
    width,height,depth = room["size_m"]
    back = room.get("back_m",0.)
    corners = np.array([(x,y,z) for x in (0,width) for y in (0,height) for z in (back,back+depth)])
    mapped = corners @ np.asarray(room["rotation"]).T+room["at_m"]
    return mapped.min(axis=0),mapped.max(axis=0)


def bounds(node):
    center = np.asarray(node["reference_position"])
    half = np.asarray(node["body_half_extent_m"]) @ np.abs(node.get("box_axes",np.eye(3)))
    return center-half,center+half


def _overlap(a,b,c,d):
    return min(b,d)>max(a,c)+EPSILON


def _same_span(a,b,axis):
    return all(_overlap(a[0][i],a[1][i],b[0][i],b[1][i]) for i in range(3) if i!=axis)


def _lawn_receiver(lawn, box, axis, sign, plane):
    along = (0,1) if axis==0 else (2,3)
    across = (2,3) if axis==0 else (0,1)
    cross_axis = 2-axis
    choices = []
    for lawn_rect in lawn:
        left = max(box[0][cross_axis],lawn_rect[across[0]])
        right = min(box[1][cross_axis],lawn_rect[across[1]])
        if right<=left+EPSILON:
            continue
        near,far = lawn_rect[along[0]],lawn_rect[along[1]]
        if sign>0:
            near=max(near,plane)
        else:
            far=min(far,plane)
        if far<=near+EPSILON:
            continue
        gap = abs((near if sign>0 else far)-plane)
        choices.append((gap,-(right-left),near,far,left,right))
    if not choices:
        return None
    _,_,near,far,left,right = min(choices)
    return (near,far,left,right) if axis==0 else (left,right,near,far)


def wall_controls(graph,plan=None):
    # Built walls are pressed; an outdoor room gives way to the house wall that borders it.
    rooms = {name:room_bounds(room) for name,room in graph["rooms"].items() if room.get("kind")!="outdoor"}
    site = graph.get("site",{})
    grade = site.get("grade_y_m",0.)
    lot = np.asarray(site.get("lot_m",()))
    nodes = {node["identity"]:node for node in graph["nodes"] if "body_half_extent_m" in node}
    boxes = {name:bounds(node) for name,node in nodes.items()}
    owned = {room:[] for room in rooms}
    walls = []
    for name,node in nodes.items():
        if node.get("room_id") in owned:
            owned[node["room_id"]].append(name)
        if node.get("room_finish")=="walls" or node.get("part_role") in {"room-wall","exterior-wall","framing"}:
            walls.append(name)
    result = []
    for room, box in rooms.items():
        for face,(axis,sign) in FACES.items():
            near,far = (0,1) if sign>0 else (1,0)
            plane = float(box[far][axis])
            anchor = float(box[near][axis])
            at_boundary = [name for name in walls if _same_span(box,boxes[name],axis)
                           and boxes[name][1][axis]-boxes[name][0][axis]<=3*WALL_DEPTH
                           and boxes[name][0][axis]-WALL_DEPTH<=plane<=boxes[name][1][axis]+WALL_DEPTH]
            members = [name for name in at_boundary if name in owned[room]]
            if not at_boundary:
                continue
            if members:
                members.extend(name for name in owned[room] if nodes[name].get("part_role") in
                               {"window-frame","window-glazing","door-leaf","weather-seal"}
                               and _same_span(box,boxes[name],axis)
                               and boxes[name][1][axis]-boxes[name][0][axis]<=3*WALL_DEPTH
                               and boxes[name][0][axis]-WALL_DEPTH<=plane<=boxes[name][1][axis]+WALL_DEPTH)
            # Shared boundaries may use a separate party-wall or portal assembly.
            # Register it for targeting; its adjoining room supplies the limit.
            forward = np.inf
            for name,other in rooms.items():
                if name==room or not _same_span(box,other,axis):
                    continue
                contact=(other[near][axis]-plane)*sign
                if (other[far][axis]-plane)*sign>EPSILON and contact>=-WALL_DEPTH:
                    forward=min(forward,max(0.,contact))
            if not members:
                forward=0.
            if lot.size:
                edge = lot[:,0 if axis==0 else 1]
                lot_limit = ((max(edge) if sign>0 else min(edge))-plane)*sign
                forward=min(forward,max(0.,lot_limit))
            else:
                forward=0.
            depth = abs(plane-anchor)
            minimum = min(depth,2*WALL_DEPTH)
            slabs = {}
            for name in owned[room]:
                if name in members:
                    continue
                node=nodes[name]
                lo,hi=boxes[name]
                side=(lo,hi)[far][axis]
                horizontal_shell=(hi[1]-lo[1]<=WALL_DEPTH and
                                  (abs(hi[1]-box[0][1])<=.04 or abs(lo[1]-box[1][1])<=.04)
                                  and hi[2-axis]-lo[2-axis]>.75)
                if abs(side-plane)<=WALL_DEPTH and (
                    node.get("room_finish") in {"floor","ceiling","walls"} or horizontal_shell
                ):
                    fixed=(lo,hi)[near][axis]
                    if abs(plane-fixed)>WALL_DEPTH and np.allclose(np.abs(node.get("box_axes",np.eye(3))).sum(axis=0),1.):
                        slabs[name]=float(fixed)
                    continue
                if _same_span(box,(lo,hi),axis) and -depth<(side-plane)*sign<-EPSILON:
                    minimum=max(minimum,abs(side-anchor)+.01)
            inward=max(0.,depth-minimum) if members and forward>EPSILON else 0.
            low,high=box[0].copy(),box[1].copy()
            low[axis],high[axis]=plane-WALL_DEPTH,plane+WALL_DEPTH
            soil_depth=max(0.,grade-box[0][1])
            lawn=_lawn_receiver(site.get("lawn_bounds_m",()),box,axis,sign,plane) if soil_depth else None
            if soil_depth:
                if lawn is None:
                    forward=0.
                else:
                    edge=lawn[(0 if axis==0 else 2)+(sign>0)]
                    forward=min(forward,max(0.,(edge-plane)*sign-.30))
            has_opening=any(
                abs(opening["normal"][axis])>.99 and _same_span(box,opening["cut_bounds"],axis)
                and opening["cut_bounds"][0][axis]-EPSILON<=plane<=opening["cut_bounds"][1][axis]+EPSILON
                for opening in graph.get("room_openings",())
            )
            result.append({
                "key":f"{room}/{face}","label":f"{room.replace('_',' ').title()} · {face} wall",
                "axis":axis,"sign":sign,"plane":plane,"low":low.tolist(),"high":high.tolist(),
                "room":room,"forward":float(forward),"inward":float(inward),"members":members,"slabs":slabs,
                "has_opening":has_opening,
                "terrain":[name for name in boxes if name.startswith(f"wall_berms/{room}-{face}/")],
                "floor_to_grade":float(soil_depth),"lawn":lawn,
                "footprint":[float(box[0][0]),float(box[1][0]),float(box[0][2]),float(box[1][2])],
                "grade":grade,"site_regions":site.get("subsurface",{}),
                "origin_offset":sum(edit["distance_m"] for edit in plan.wall_edits
                                    if edit["wall"]==f"{room}/{face}") if plan else 0.,
            })
    return result


def _tiles(target,cuts):
    if not cuts or not target["lawn"]:
        return []
    rect=list(target["lawn"])
    i=0 if target["axis"]==0 else 2
    lo=min(cut["footprint_m"][i] for cut in cuts)
    hi=max(cut["footprint_m"][i+1] for cut in cuts)
    if target["sign"]>0:
        rect[i]=max(rect[i],hi)
        rect[i+1]=min(rect[i+1],rect[i]+3.)
    else:
        rect[i+1]=min(rect[i+1],lo)
        rect[i]=max(rect[i],rect[i+1]-3.)
    return [(bounds,target["grade"]-.006+rise)
            for bounds,rise in surface_heave(cuts,{target["key"]:rect},(rect,))]


def _soil_region(target):
    axis=target["axis"]
    return next((settings for settings in target["site_regions"].values()
                 if (region_bounds:=settings.get("underground_bounds_m"))
                 and region_bounds[axis]<=target["plane"]<=region_bounds[axis+1]),{})


def runtime_press(plan, target):
    region=_soil_region(target)
    cuts=plan.wall_excavation.get(target["key"],())
    axis,sign=target["axis"],target["sign"]
    cut_edge=axis+(sign>0)
    soil_start=max(0.,-target["origin_offset"],
                   *((cut["footprint_m"][cut_edge]-target["plane"])*sign for cut in cuts))
    cavity=sum(cut["cavity_m3"] for cut in cuts)
    heave=sum(cut["soil_m3"]+cut["stone_m3"]-cut["cavity_m3"] for cut in cuts)
    cross=2-axis
    area=target["floor_to_grade"]*(target["footprint"][cross+1]-target["footprint"][cross])
    return {"speed":PRESS_SPEED[region.get("profile","loam")],"soil_start":soil_start,
            "cavity":max(0.,region.get("cavity_capacity_m3",0.)-cavity),"saved_heave":heave,
            "area":area,"lawn":target["lawn"]}


def press_wall(plan,target,distance,*,elapsed_s=None):
    key=target["key"]
    axis,sign=target["axis"],target["sign"]
    cuts=list(plan.wall_excavation.get(key,()))
    region=_soil_region(target)
    if not np.isfinite(distance) or (elapsed_s is not None and (not np.isfinite(elapsed_s) or elapsed_s<0.)):
        raise ValueError("A wall press needs a finite distance and nonnegative elapsed time")
    if elapsed_s is not None:
        cap=PRESS_SPEED[region.get("profile","loam")]*elapsed_s
        distance=max(-cap,min(cap,distance))
    edits=list(plan.wall_edits)
    previous=sum(edit["distance_m"] for edit in edits if edit["wall"]==key)-target["origin_offset"]
    offset=max(-target["inward"],min(target["forward"],previous+distance))
    accepted=offset-previous
    if abs(accepted)<EPSILON:
        return plan,0.
    if accepted>0 and target["floor_to_grade"]:
        i=0 if axis==0 else 2
        footprint=target["footprint"].copy()
        outer=target["plane"]+sign*offset
        original=target["plane"]+sign*max(-target["origin_offset"],previous)
        footprint[i:i+2]=sorted((outer,original))
        if (outer-original)*sign>EPSILON:
            cuts=excavate(cuts,key,footprint,(target["footprint"],),target["floor_to_grade"],
                          region.get("cavity_capacity_m3",0.))
            _tiles(target,cuts)
    if edits and edits[-1]["wall"]==key:
        edits[-1]={"wall":key,"distance_m":edits[-1]["distance_m"]+accepted}
    else:
        edits.append({"wall":key,"distance_m":accepted})
    return replace(plan,wall_edits=tuple(edits),wall_excavation={**plan.wall_excavation,key:cuts}),accepted*sign


def preview_tiles(plan,target):
    return _tiles(target,plan.wall_excavation.get(target["key"],()))


def apply_wall_edits(graph,plan):
    if not plan.wall_edits:
        return
    from light_table_parts import _machine
    from room_parts import _box
    from light_table_scene import Placement, compose

    nodes={node["identity"]:node for node in graph["nodes"]}
    targets={target["key"]:target for target in wall_controls(graph)}
    for key in dict.fromkeys(record["wall"] for record in plan.wall_edits):
        if key not in targets:
            continue
        target=targets[key]
        distance=sum(record["distance_m"] for record in plan.wall_edits if record["wall"]==key)
        axis,sign=target["axis"],target["sign"]
        delta=distance*sign
        shift=np.eye(3)[axis]*delta
        for name in target["members"]:
            node=_placed(nodes[name],np.eye(3),shift)
            node["reference_position"]=(np.asarray(node["reference_position"])+shift).tolist()
            for port in node.get("ports",()):
                port["position"]=(np.asarray(port["position"])+shift).tolist()
                graph.get("ports",{})[port["identity"]]=port
            nodes[name].clear()
            nodes[name].update(node)
        for name,anchor in target["slabs"].items():
            node=nodes[name]
            scale=1+delta/(target["plane"]-anchor)
            axis_local=int(np.argmax(np.abs(np.asarray(node.get("box_axes",np.eye(3)))[:,axis])))
            if scale>0:
                node["reference_position"][axis]=anchor+(node["reference_position"][axis]-anchor)*scale
                node["body_half_extent_m"][axis_local]*=scale
        room=graph["rooms"][target["room"]]
        rotation=np.asarray(room["rotation"])
        local_axis=int(np.argmax(np.abs(rotation[axis,:])))
        room["size_m"][local_axis]+=distance
        if sign*rotation[axis,local_axis]<0:
            room["at_m"][axis]+=delta
        tiles=preview_tiles(plan,target)
        if tiles:
            machine=_machine(key.replace("/","-"),"Displaced earth","Raised ground under the room-wall press.")
            for index,((a,b,c,d),height) in enumerate(tiles):
                machine.parts.append(_box(f"tile_{index}",(a,target["grade"]-.03,c),(b,height,d),
                                        "yard-turf",role="yard-grade",edited_terrain=True))
            graph["nodes"].extend(compose([Placement(f"wall_berms/{machine.identity}",machine,(0,0,0))])["nodes"])
