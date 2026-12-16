"""Author the wall fabric and walk connections approved by the Room Edit machine."""

from dataclasses import replace
from math import isfinite

import numpy as np

from house_wall_geometry import EPSILON, FACES, WALL_DEPTH, bounds, room_bounds, wall_controls
from light_table_parts import _machine
from light_table_scene import Placement, compose
from room_parts import AXES, ROUGH_HEIGHT, ROUGH_WIDTH, _box, hung_door


STYLES = {"cavity", "casing", "door"}
FRAMING = {"pine-framing", "aluminium", "galvanized-steel"}
MAX_GAP_M = 1.0
JAMB = .029


def validate_opening(wall, opening):
    from house_config import LABEL

    room, separator, face = wall.partition("/")
    if not separator or not LABEL.fullmatch(room) or face not in FACES:
        raise ValueError("An opening needs an editable room face")
    center, width, height = (opening[key] for key in ("center_m", "width_m", "height_m"))
    across, depth = opening["stud_m"]
    if not all(isfinite(value) for value in (center, width, height, across, depth)) or not (
        center >= 0. and .82 <= width <= 1.55 and 2.07 <= height <= 2.35
        and .025 <= across <= .10 and .064 <= depth <= .25
    ):
        raise ValueError("Opening or framing dimensions are outside the room tool's range")
    if opening["style"] not in STYLES or opening["material"] not in FRAMING:
        raise ValueError("Unknown opening style or stud material")


def edit_opening(plan, wall, *, center=None, style="door", material="pine-framing", stud=(.038,.14)):
    openings = dict(plan.door_openings)
    if center is None:
        if openings.pop(wall, None) is None:
            return plan
    else:
        openings[wall] = {"center_m":center,"width_m":ROUGH_WIDTH,"height_m":ROUGH_HEIGHT,
                          "style":style,"material":material,"stud_m":stud}
    return replace(plan, door_openings=openings)


def _intersects(low, high, a, b):
    return np.all(np.minimum(high,b)-np.maximum(low,a)>EPSILON)


def _wall_fragments(low, high, cross, left, right, lintel):
    for x0,x1,y0 in ((low[cross], max(low[cross],left),low[1]),
                     (min(high[cross],right),high[cross],low[1]),
                     (max(low[cross],left),min(high[cross],right),max(low[1],lintel))):
        a,b=low.copy(),high.copy()
        a[cross],b[cross],a[1]=x0,x1,y0
        if np.all(b-a>EPSILON):
            yield a,b


def _portal(graph, target, spec):
    axis,sign=target["axis"],target["sign"]
    cross=2-axis
    plane=target["plane"]
    bottom=min(target["low"][1],target["high"][1])
    center=target["low"][cross]+spec["center_m"]
    width,height=(spec[key] for key in ("width_m","height_m"))
    stud,depth=spec["stud_m"]
    left,right=center-width*.5,center+width*.5
    top=bottom+height
    if min(left-target["low"][cross],target["high"][cross]-right)<2*stud or top+stud*2>target["high"][1]:
        raise ValueError("An opening needs clearance for its two jamb studs and header")
    # Continue straight into a nearby room only when its floor and whole cut line up.
    neighbors=[]
    for name,room in graph["rooms"].items():
        if name==target["room"] or room.get("kind")=="outdoor":
            continue
        a,b=room_bounds(room)
        near=a[axis] if sign>0 else b[axis]
        gap=(near-plane)*sign
        if -EPSILON<=gap<=MAX_GAP_M and a[cross]<right and b[cross]>left and b[1]>bottom+.05 and a[1]<top:
            neighbors.append((gap,a,b))
    gap, a, b=min(neighbors,key=lambda entry:entry[0]) if neighbors else (0.,None,None)
    if a is not None and (abs(a[1]-bottom)>.04 or a[cross]>left-stud or b[cross]<right+stud or b[1]<top):
        raise ValueError("The adjoining room has no aligned passage clearance")
    other=plane+sign*gap
    cut_low,cut_high=np.zeros(3),np.zeros(3)
    cut_low[axis],cut_high[axis]=min(plane,other)-WALL_DEPTH,max(plane,other)+WALL_DEPTH
    cut_low[cross],cut_high[cross]=left,right
    cut_low[1],cut_high[1]=bottom,top
    if any(_intersects(cut_low,cut_high,*entry["cut_bounds"]) for entry in graph["room_openings"]):
        raise ValueError("This cut overlaps an opening on another wall face")
    revised=[]
    faces=[]
    for node in graph["nodes"]:
        can_cut=(node.get("part_role") in {"room-wall","exterior-wall","framing"}
                 or node.get("room_finish")=="walls") and node.get("shape") is None
        hazard=node.get("part_role") in {"door-leaf","door-panel","window-frame","window-glazing"}
        if can_cut or hazard:
            low,high=bounds(node)
            if _intersects(low, high, cut_low, cut_high):
                orthogonal=np.allclose(np.abs(node.get("box_axes",AXES)).max(axis=0),1.)
                if hazard or not orthogonal or high[axis]-low[axis]>3*WALL_DEPTH:
                    raise ValueError("An existing fixture or wall corner blocks this opening")
                faces.append((low[axis],high[axis]))
                for index,(lo,hi) in enumerate(_wall_fragments(low,high,cross,left,right,top)):
                    piece={**node,"reference_position":((lo+hi)*.5).tolist(),"box_axes":AXES.tolist(),
                           "body_half_extent_m":((hi-lo)*.5).tolist()}
                    if index:
                        piece["identity"]+=f".opening_{index}"
                        piece.pop("ports",None)
                    revised.append(piece)
                continue
        revised.append(node)
    if not faces:
        raise ValueError("Aim at a solid wall to cut an opening")
    graph["nodes"]=revised
    lo_face=min(plane,other,*(face[0] for face in faces))
    hi_face=max(plane,other,*(face[1] for face in faces))
    throat=hi_face-lo_face
    normal=np.eye(3)[axis]*sign
    along=np.cross([0.,1.,0.],normal)
    rotation=np.column_stack([along,[0.,1.,0.],normal])
    origin=np.array([0.,bottom,0.])
    origin[axis]=plane
    origin[cross]=center-along[cross]*width*.5
    first,last=sorted(((lo_face-plane)*sign,(hi_face-plane)*sign))
    casing=_machine("opening","Door opening","Framing and jambs for a cut in the house fabric.")
    framing=spec["material"]
    if spec["style"]!="cavity":
        half=min(depth,throat)*.5
        for name,x0,x1 in (("left_stud",-stud,0.),("right_stud",width,width+stud)):
            casing.parts.append(_box(name,(x0,0,-half),(x1,height,half),framing,role="opening-frame"))
        casing.parts.append(_box("header",(-stud,height,-half),(width+stud,height+stud,half),
                                 framing,role="opening-frame"))
        for name,x0,x1,y0,y1 in (("left",0.,JAMB,0.,height),("right",width-JAMB,width,0.,height),
                                 ("head",JAMB,width-JAMB,height-JAMB,height)):
            casing.parts.append(_box(name,(x0,y0,first),(x1,y1,last),"door-enamel",role="opening-frame"))
        trim=.052
        for label,z0,z1 in (("near",first-.012,first),("far",last,last+.012)):
            for name,x0,x1,y0,y1 in (
                ("left",-trim,0.,0.,height),("right",width,width+trim,0.,height),
                ("head",-trim,width+trim,height,height+trim),
            ):
                casing.parts.append(_box(f"{label}_trim_{name}",(x0,y0,z0),(x1,y1,z1),
                                         "door-enamel",role="opening-frame"))
    gap_floor=gap>.02
    if gap_floor:
        casing.parts.append(_box("sill",(0.,-.14,first),(width,0.,last),"house-plaster",
                                 role="opening-frame",opening_floor=target["room"]))
        casing.parts.append(_box("ceiling",(0.,height,first),(width,height+.085,last),"house-plaster",
                                 role="opening-frame"))
        for name,x0,x1 in (("west",-stud,0.),("east",width,width+stud)):
            casing.parts.append(_box("tunnel_"+name,(x0,0.,first),(x1,height,last),"house-plaster",
                                     role="opening-frame"))
    name="room_opening_"+target["key"].replace("/","_")
    placements=[Placement(name,casing,origin,rotation)]
    leaf_prefix=None
    if spec["style"]=="door":
        door=hung_door(width=width,height=height,swing=-1)
        # The casing already supplies the full-depth jambs. Preserve stops, hardware, and the leaf.
        door.parts=[part for part in door.parts if ".jamb_" not in part.identity or ".jamb_hinge_" in part.identity]
        leaf_prefix=name+"/leaf/hung-door"
        placements.append(Placement(name+"/leaf",door,origin,rotation))
    parts=compose(placements)
    graph["nodes"].extend(parts["nodes"])
    graph["edges"].extend(parts["edges"])
    threshold=origin+along*width*.5
    threshold[axis]=(plane+other)*.5
    jamb=0. if spec["style"]=="cavity" else JAMB
    return {"id":name,"room":target["room"],"threshold":threshold.tolist(),"normal":normal.tolist(),
            "width":width-2*jamb,"height":height-jamb,
            "reach":gap*.5+.25,"leaf":leaf_prefix,"cut_bounds":[cut_low.tolist(),cut_high.tolist()]}


def apply_openings(graph,plan):
    if not plan.door_openings:
        return
    targets={target["key"]:target for target in wall_controls(graph)}
    graph["room_openings"]=[]
    for key,spec in plan.door_openings.items():
        if key not in targets:
            raise ValueError(f"The saved opening has no room face at {key}")
        graph["room_openings"].append(_portal(graph,targets[key],spec))
