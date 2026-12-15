"""Pressure hatch and dry, cylindrical observation chamber for the pond descent."""

from dataclasses import dataclass
from math import asin, ceil, cos, isfinite, pi, sin, sqrt

import numpy as np

from connector_bin import _box as oriented_box, _lathe, _tube
from light_modifiers import _panel
from light_table_parts import _contact, _machine, _port
from room_parts import AXES, _box


UP = np.array([0.,1.,0.])
FORWARD = np.array([0.,0.,1.])
FRAME = "galvanized-steel"
PANE = "laminated-glass"


@dataclass(frozen=True)
class AquariumSection:
    radius_m: float = 2.30
    height_m: float = 2.56
    wall_m: float = .14
    collar_depth_m: float = .28
    door_width_m: float = 1.08
    door_height_m: float = 2.20
    porthole_radius_m: float = .215
    drop_m: float = 3.25
    arc_segments: int = 44

    def __post_init__(self):
        dimensions=(self.radius_m,self.height_m,self.wall_m,self.collar_depth_m,
                    self.door_width_m,self.door_height_m,self.porthole_radius_m,self.drop_m)
        if not all(isfinite(value) for value in dimensions):
            raise ValueError("Aquarium dimensions must be finite")
        if (self.radius_m<1.25 or not .07<=self.wall_m<=.30 or not .14<=self.collar_depth_m<=.8
            or not .88<=self.door_width_m<=min(1.65,self.radius_m)
            or not 2.03<=self.door_height_m<=self.height_m-.18
            or not .12<=self.porthole_radius_m<=self.door_width_m*.28
            or not .18<=self.drop_m<=5.
            or type(self.arc_segments) is not int or not 24<=self.arc_segments<=96):
            raise ValueError("Aquarium section needs a walkable hatch, collar and level chamber")

    @property
    def portal_half_width(self):
        return self.door_width_m*.5+.095

    @property
    def portal_plane(self):
        return sqrt(self.radius_m**2-self.portal_half_width**2)

    @property
    def steps(self):
        return ceil(self.drop_m/.17)

    def excavation(self):
        """Required finished-floor mounting plane and clearance below it."""
        stair_half=max(.68,self.portal_half_width)+.10
        return {
            "chamber_radius_m":self.radius_m+self.wall_m,
            "collar_bottom_y_m":-self.collar_depth_m,
            "roof_top_y_m":self.height_m+self.wall_m,
            "stairs_envelope_m":(
                (-stair_half,-.20,-self.portal_plane-2.0-.29*self.steps),
                (stair_half,self.drop_m+1.0,-self.portal_plane+.04),
            ),
            "incoming_plane_m":(0.,0.,-self.portal_plane),
            "next_plane_m":(0.,0.,self.portal_plane),
            "approach_support_m":(0.,self.drop_m,-self.portal_plane-1.81-.29*self.steps),
        }


def porthole_hatch(*, width=1.08, height=2.20, glass_radius=.215, locked=False):
    """Model a sealed metal leaf, glazed through-hole, dogs and a real hinge."""
    if not (.82<=width<=1.8 and 2.03<=height<=2.45 and .10<=glass_radius<=width*.31):
        raise ValueError("Porthole hatch dimensions are outside their operating range")
    hatch=_machine("porthole-hatch","Porthole pressure hatch","Glazed bulkhead leaf with hinge and dog handles.")
    half,seal=.5*width,.048
    for name,x0,x1,y0,y1 in (
        ("left",-half-.095,-half,0.,height+.095),("right",half,half+.095,0.,height+.095),
        ("header",-half,half,height,height+.095),
    ):
        hatch.parts.append(_box(f"frame_{name}",(x0,y0,-.12),(x1,y1,.13),FRAME,role="opening-frame"))
    gasket=((-.5*width,.016,-.046),(-.5*width,height-.012,-.046),
            (.5*width,height-.012,-.046),(.5*width,.016,-.046))
    hatch.parts.append(_tube("stationary_gasket",(*gasket,gasket[0]),.011,"black-nylon",role="hatch-seal"))
    hinge=np.array([-half+.029,0.,.026])
    thick=.026
    bottom=.015
    top=height-.024
    edge=half-.010
    center=np.array([0.,(top+bottom)*.5,.0])
    # The perforated skin and its glazing together carry one collision leaf.
    leaf=oriented_box("leaf",center,(edge,(top-bottom)*.5,thick),AXES,FRAME,role="door-leaf",
                      render_primitive=False,view_hidden=True,
                      door_lock={"locked":locked},airtight_closed=True,water_permeability=0.,
                      joint={"type":"revolute","axis":[0.,1.,0.],"origin_offset":(hinge-center).tolist(),
                             "limit_deg":[0.,106.],"value_deg":0.,"action":"open"})
    hatch.parts.append(leaf)
    _port(leaf,"seat","door-frame",(-half,0.,0.),(0.,0.,-1.),half,role="door-frame-seat")
    window_y=height*.65
    directions=[np.array([cos(a),sin(a)]) for a in np.linspace(0.,2.*pi,49)]
    for face,z in (("front",-thick),("back",thick)):
        for index,(a,b) in enumerate(zip(directions,directions[1:])):
            points=[]
            for v in (a,b):
                vertical=top-window_y if v[1]>=0. else window_y-bottom
                radius=min(edge/max(1.e-10,abs(v[0])),vertical/max(1.e-10,abs(v[1])))
                points.append(((v[0]*glass_radius,window_y+v[1]*glass_radius,z),
                               (v[0]*radius,window_y+v[1]*radius,z)))
            (i,j),(k,l)=points
            face_points=(i,j,l,k) if z>0. else (k,l,j,i)
            hatch.parts.append(_panel(f"leaf.skin_{face}_{index}",*face_points,FRAME,role="hatch-skin"))
    rings=[(-thick-.012,glass_radius-.008),(-thick-.012,glass_radius+.045),
           (thick+.012,glass_radius+.045),(thick+.012,glass_radius-.008),(-thick-.012,glass_radius-.008)]
    hatch.parts.extend((
        _lathe("leaf.bronze_retainer",(0.,window_y,0.),FORWARD,rings,"brass",role="porthole-retainer"),
        _lathe("leaf.porthole",(0.,window_y,0.),FORWARD,
               [(-.017,0.),(-.017,glass_radius),(+.017,glass_radius),(+.017,0.)],
               PANE,role="pressure-window"),
    ))
    for name,h in (("lower",.32),("upper",height-.32)):
        hatch.parts.append(_lathe("hinge_knuckle_"+name,(hinge[0],h-.065,hinge[2]),UP,
                                  [(0.,.026),(.13,.026)],"stainless-sheet",role="hinge"))
    for face,z in (("inside",seal),("outside",-seal)):
        for index,level in enumerate((.46,1.02,height-.32)):
            hatch.parts.append(_box(f"leaf.dog_{face}_{index}",(edge-.135,level-.024,z-.017),
                                    (edge-.01,level+.024,z+.017),"brass",role="hatch-dog"))
    for part in hatch.parts:
        if part.identity.startswith("leaf."):
            hatch.lines.append(_contact(part.identity+".mount",leaf.identity,part.identity))
    return hatch


@dataclass(frozen=True)
class AquariumStack:
    radius: float = 2.30
    storeys: int = 8
    pitch: float = 3.
    piston_radius: float = .84
    stroke: float = 12.
    aperture: float = .52
    seal: float = 0.
    bar: float = .018
    spacing: float = .09

    @property
    def grate(self):
        return (1-self.bar/self.spacing)**2

    def __post_init__(self):
        if not (self.radius > self.piston_radius > 0 and self.storeys > 0 and
                0 < self.stroke < self.storeys*self.pitch and 0 < self.bar < self.spacing
                and 0 <= self.seal <= 1 and 0 < self.aperture < self.radius):
            raise ValueError("Invalid aquarium stack dimensions or seal")


def _airlock(shell, spec, stack):
    # One axis for the pond window, light well, wet lock and deep cylinder.
    r=stack.aperture
    bottom=-spec.collar_depth_m
    deep=bottom-stack.storeys*stack.pitch
    def ring(name,y,inner,outer,h,material,**attrs):
        shell.parts.append(_lathe(name,(0,y,0),UP,[(0,inner),(0,outer),(h,outer),(h,inner),(0,inner)],
                                  material,segments=64,**attrs))
    for tag,level in (("top",spec.height_m+.035),("bottom",bottom+.055)):
        ring(tag+"_flange",level-.028,r+.02,r+.104,.044,FRAME)
        ring(tag+"_rim",level,r-.092,r,.04,"brass",port_member=tag)
        ring(tag+"_window",level+.005,0,r-.09,.03,PANE,port_member=tag,port_window=True)
        shell.parts.append(_box(tag+"_hinge",(-r-.04,level,-.14),(-r+.04,level+.044,.14),FRAME,
                                port_pivot=tag))
        shell.parts.append(oriented_box(tag+"_lid",(0,level+.02,0),(r,r,.023),
            ((1,0,0),(0,0,1),(0,-1,0)),FRAME,role="door-leaf",render_primitive=False,view_hidden=True,
            port_member=tag,port_lid=tag,water_permeability=stack.seal))
    if spec.height_m+.077<spec.drop_m-.257:
        ring("light_well",spec.height_m+.077,r+.025,r+.058,spec.drop_m-.257-spec.height_m-.077,PANE)
    ring("throat",bottom,r+.02,r+.083,-bottom-.026,PANE)
    for i in range(stack.storeys):
        y=bottom-(i+1)*stack.pitch
        ring(f"laminate_{i}",y,stack.radius,stack.radius+.065,stack.pitch,PANE,role="tank-glass")
        ring(f"band_{i}",y,stack.radius+.065,stack.radius+.115,.13,FRAME)
        if i==0: continue  # The chip lab is the first observation level.
        ring(f"gallery_{i}",y,stack.radius+.09,stack.radius+1.38,.16,"reference-gray",role="tank-walkway")
        ring(f"rail_{i}",y+1.16,stack.radius+1.24,stack.radius+1.28,.04,FRAME)
        for n in range(16):
            a=n*pi/8
            x,z=(stack.radius+1.26)*sin(a),(stack.radius+1.26)*cos(a)
            shell.parts.append(_tube(f"stanchion_{i}_{n}",[(x,y+.15,z),(x,y+1.16,z)],.019,FRAME,sides=8))
    ring("shoulder",bottom-.08,r+.03,stack.radius+.065,.08,FRAME)
    ring("sump",deep-.16,stack.piston_radius,stack.radius+.07,.16,FRAME)
    ring("displacer",deep-stack.stroke,0.,stack.piston_radius,stack.stroke,"brass",aquarium_motion="plunger")
    ring("column_water",deep,0.,stack.radius-.006,stack.pitch*stack.storeys,"garden-water",aquarium_motion="column")
    ring("lock_water",0.,0.,spec.radius_m-.025,spec.height_m,"garden-water",aquarium_motion="lock")
    for tag,x,mat in (("raise",-.14,"brass"),("lower",.14,"black_anodize")):
        shell.parts.append(_box("ballast_"+tag,(x-.09,1.13,spec.portal_plane-.16),
                                (x+.09,1.31,spec.portal_plane-.07),mat,displacer_action=tag))


def aquarium_section(spec=AquariumSection(), *, locked=False, next_hatch=False, stack=None):
    """The floor origin is the dry room datum, with the access stairs toward -Z."""
    from light_table_scene import Placement, compose, yaw
    from modular_assembly import AssembledMachine

    shell=_machine("aquarium-shell","Aquarium observation chamber",
                   "Dry circular chamber with laminated viewing panels and a sealed bulkhead.")
    rim=spec.radius_m
    portal=spec.portal_plane
    section_height=spec.height_m
    angle=asin(spec.portal_half_width/rim)
    # Each rectangular chord uses the same dimensions for rendering and collision.
    for side,start in enumerate((angle,pi+angle)):
        angles=np.linspace(start,start+pi-2.*angle,1+ceil(spec.arc_segments/2))
        for index,(a,b) in enumerate(zip(angles,angles[1:])):
            p=np.array([rim*sin(a),0.,rim*cos(a)])
            q=np.array([rim*sin(b),0.,rim*cos(b)])
            mid=(a+b)*.5
            outward=np.array([sin(mid),0.,cos(mid)])
            along=(q-p)/np.linalg.norm(q-p)
            half_span=np.linalg.norm(q-p)*.5+.009
            for label,y0,y1,material in (
                ("curb",0.,.42,FRAME),("glass",.42,section_height-.29,PANE),
                ("crown",section_height-.29,section_height,FRAME),
            ):
                at=(p+q)*.5+outward*(spec.wall_m*.5)+UP*((y0+y1)*.5)
                shell.parts.append(oriented_box(f"perimeter_{side}_{index}_{label}",at,
                    (half_span,(y1-y0)*.5,spec.wall_m*.5),(along,UP,outward),material,
                    role="opening-frame" if label=="glass" else "room-wall",
                    aquarium_view_window=label=="glass"))
    chords=np.linspace(-portal,portal,33)
    for index,(back,front) in enumerate(zip(chords,chords[1:])):
        width=sqrt((rim+spec.wall_m)**2-max(abs(back),abs(front))**2)
        lower=_box(f"collar_{index}",(-width,-spec.collar_depth_m,back),(width,0.,front),
                   "reference-gray",role="opening-frame",aquarium_floor="chamber")
        cap=_box(f"ceiling_{index}",(-width,section_height,back),(width,section_height+spec.wall_m,front),
                 FRAME,role="opening-frame")
        if stack is None:
            shell.parts.extend((lower,cap))
            continue
        # Collision uses the walking plane. Only the steel lattice is visible.
        lower.attributes.update(render_primitive=False,view_hidden=True,water_permeability=stack.grate)
        shell.parts.append(lower)
        cut=stack.aperture+.02
        if back>=cut or front<=-cut:
            shell.parts.append(cap)
        else:
            for side in (-1,1):
                u,v=sorted((side*cut,side*width))
                shell.parts.append(_box(f"ceiling_{index}_{side}",(u,section_height,back),
                    (v,section_height+spec.wall_m,front),FRAME,role="opening-frame"))
    if stack is not None:
        _airlock(shell,spec,stack)
        for i,z in enumerate(np.arange(-portal+.025,portal,stack.spacing)):
            w=sqrt(rim**2-z*z)
            shell.parts.append(_box(f"grate_x_{i}",(-w,-.027,z),(w,0.,z+stack.bar),FRAME,role="open-grate"))
        for i,x in enumerate(np.arange(-rim+.025,rim,stack.spacing)):
            w=min(portal,sqrt(rim**2-x*x))
            shell.parts.append(_box(f"grate_z_{i}",(x,-.052,-w),(x+stack.bar,-.027,w),FRAME,role="open-grate"))
    foot=next(part for part in shell.parts if part.identity=="collar_15")
    _port(foot,"collar_bottom","structural-mount",(0.,-spec.collar_depth_m,0.),(0.,-1.,0.),rim,
          role="aquarium-collar-bottom")
    half=spec.portal_half_width
    for name,plane,normal in (("arrival",-portal,-FORWARD),("extension",portal,FORWARD)):
        crown=_box(f"{name}_bulkhead",(-half,spec.door_height_m,plane-spec.wall_m*.5),
                   (half,section_height+spec.wall_m,plane+spec.wall_m*.5),FRAME,role="room-wall")
        shell.parts.append(crown)
        _port(crown,"collar_face","structural-mount",(0.,0.,plane),normal,half,
              role="aquarium-"+name)
    if not next_hatch:
        shell.parts.append(_box("removable_extension_blank",(-half,0.,portal-.07),
                              (half,spec.door_height_m,portal+.07),FRAME,role="room-wall",
                              aquarium_extension_blank=True))
    access=_machine("aquarium-access","Observation access stairs",
                    "Guarded descending run with level top and bottom landings.")
    stairs_start=-portal-.88
    stairs_end=stairs_start-.29*spec.steps
    width=max(.68,half)
    access.parts.extend((
        _box("lower_landing",(-width,-.20,stairs_start),(width,0.,-portal+.04),
             FRAME,role="opening-frame",aquarium_floor="landing"),
        _box("upper_landing",(-width,spec.drop_m-.16,stairs_end-.90),(width,spec.drop_m,stairs_end),
             FRAME,role="opening-frame",aquarium_floor="upper"),
    ))
    for index in range(spec.steps):
        high=(index+1)*spec.drop_m/spec.steps
        near=stairs_start-index*.29
        access.parts.append(_box(f"tread_{index}",(-width,high-.08,near-.29),(width,high,near),
                                 FRAME,role="opening-frame",aquarium_tread=index))
    for side in (-1,1):
        x=side*(width+.065)
        access.parts.append(_tube(f"handrail_{side}",
            [(x,.89,-portal-.13),(x,.89,stairs_start),(x,spec.drop_m+.89,stairs_end),
             (x,spec.drop_m+.89,stairs_end-.83)],.033,"stainless-sheet",role="stair-handrail"))
        for index in range(0,spec.steps+1,3):
            y=index*spec.drop_m/spec.steps
            z=stairs_start-index*.29
            access.parts.append(_box(f"rail_post_{side}_{index}",(x-.022,y-.05,z-.022),
                                     (x+.022,y+.90,z+.022),FRAME,role="opening-frame"))
    hatch=porthole_hatch(width=spec.door_width_m,height=spec.door_height_m,
                         glass_radius=spec.porthole_radius_m,locked=locked)
    installed=[Placement("chamber",shell,(0.,0.,0.)),Placement("stairs",access,(0.,0.,0.)),
               Placement("entry_hatch",hatch,(0.,0.,-portal))]
    if next_hatch:
        installed.append(Placement("extension_hatch",porthole_hatch(
            width=spec.door_width_m,height=spec.door_height_m,glass_radius=spec.porthole_radius_m),
            (0.,0.,portal),yaw(pi)))
    doc=compose(installed)
    doc["aquarium"]={**spec.excavation(),"next_hatch":next_hatch,"drop_m":spec.drop_m,
                     "door_width_m":spec.door_width_m,"door_height_m":spec.door_height_m}
    return AssembledMachine("aquarium-section","Aquarium observation section",
                            "Cylindrical dry viewing gallery under the pond.",doc)


def append_aquarium_walk(graph, walk, placement, *, approach_zone):
    """Adopt the installed chamber's named surfaces into the existing walk map."""
    from house_walk import _collision_boxes, _door_data, _supported, _surface

    prefix=placement+"/"
    nodes={node["identity"]:node for node in graph["nodes"] if node["identity"].startswith(prefix)}
    floors=walk["floor_surfaces"]
    chamber=placement+"_chamber"
    landing=placement+"_landing"
    chamber_floor=[_surface(node) for node in nodes.values() if node.get("aquarium_floor")=="chamber"]
    landing_floor,=(_surface(node) for node in nodes.values() if node.get("aquarium_floor")=="landing")
    upper,=(_surface(node) for node in nodes.values() if node.get("aquarium_floor")=="upper")
    tread_parts=sorted((node for node in nodes.values() if "aquarium_tread" in node),
                       key=lambda node:node["aquarium_tread"],reverse=True)
    treads=[_surface(node) for node in tread_parts]
    middle=lambda surface:np.mean(surface["polygon_m"],axis=0)
    approach=middle(upper)
    below=middle(landing_floor)
    climb=-np.asarray(treads[0]["polygon_m"])[2]+np.asarray(treads[0]["polygon_m"])[1]
    climb/=np.linalg.norm(climb)
    outside=approach+climb*.48
    if _supported(floors[approach_zone],outside,.08) is None:
        raise ValueError("Aquarium access needs the upper deck to meet a supported approach")
    door=_door_data(nodes,prefix+"entry_hatch/")
    seat,=(p for node in nodes.values() if node["identity"]==door["part"] for p in node.get("ports",())
           if p.get("port_role")=="door-frame-seat")
    outward=np.asarray(seat["direction"])
    across=np.cross(outward,UP)
    midpoint=np.asarray(seat["position"])+seat["radius_m"]*across
    near,inside=midpoint+outward*.24,midpoint-outward*.24
    if _supported([landing_floor],near) is None or _supported(chamber_floor,inside) is None:
        raise ValueError("Aquarium hatch needs a floor on both sides")
    floors[approach_zone].append(upper)
    floors[chamber]=chamber_floor
    floors[landing]=[landing_floor]
    name=placement+"_stairs"
    hatch=placement+"_entry_hatch"
    walk["connections"].extend((
        {"id":name,"kind":"stair","from":approach_zone,"to":landing,
         "path_m":[approach.tolist(),*(middle(tread).tolist() for tread in treads),below.tolist()],
         "treads":treads,"risers":[tread["part"] for tread in treads]},
        {"id":hatch,"kind":"door","from":landing,"to":chamber,"threshold_m":midpoint.tolist(),
         "approaches_m":[near.tolist(),inside.tolist()],"clear_width_m":seat["radius_m"]*2-.021,
         "clear_height_m":next(node["body_half_extent_m"][1]*2 for node in nodes.values()
                                 if node["identity"]==door["part"]),"door":door},
    ))
    appended={node["part"] for node in walk["collision_boxes"]}
    walk["collision_boxes"].extend(box for box in _collision_boxes(nodes) if box["part"] not in appended)
    contracts=walk["room_contracts"]
    for room,links in ((chamber,[hatch]),(landing,[name,hatch])):
        contracts[room]={"floor_parts":[surface["part"] for surface in floors[room]],"interfaces":links,"parent":"house"}
    contracts[approach_zone]["interfaces"].append(name)
    contracts[approach_zone]["floor_parts"].append(upper["part"])


POND_SECTION_ID = "pond_aquarium"


def pond_aquarium_options(request):
    """The first surveyed chamber is fixed to pond site 1; its room size can change."""
    if (not isinstance(request,dict) or set(request)-{"site","radius_m","height_m","shell_allowable_pa","stack"}
        or type(request.get("site")) is not int or request["site"]!=1):
        raise ValueError("Select the surveyed aquarium section at pond site 1")
    radius,height=(request.get(key,default) for key,default in (("radius_m",1.52),("height_m",2.56)))
    if any(type(value) not in (int,float) for value in (radius,height)):
        raise ValueError("Aquarium radius and height must be dimensions in metres")
    allowable=request.get("shell_allowable_pa",80000.)
    if type(allowable) not in (int,float) or not isfinite(allowable) or allowable<=0.:
        raise ValueError("The shell needs a positive modeled differential pressure limit")
    AquariumSection(radius_m=radius,height_m=height)
    if type(request.get("stack",False)) is not bool:
        raise ValueError("Invalid aquarium extension")
    return {"site":1,"radius_m":radius,"height_m":height,"shell_allowable_pa":allowable,
            "stack":request.get("stack",False)}


def pond_aquarium_survey(graph, request=None):
    """Calculate the chamber, yard cut and in-lattice entrance clearance from the pond survey."""
    options=pond_aquarium_options(request if request else {"site":1})
    spec=AquariumSection(radius_m=options["radius_m"],height_m=options["height_m"])
    floor=next((node for node in graph["nodes"] if node.get("part_role")=="pond-floor"),None)
    if floor is None:
        raise ValueError("The surveyed pond floor is absent")
    grade=float(graph["site"]["grade_y_m"])
    x,y,z=floor["reference_position"]
    anchor=(x,grade-spec.drop_m,z)
    pond_bottom=y+max(axial*floor["lathe_axis"][1] for axial,_ in floor["lathe_profile_m"])
    outer=spec.radius_m+spec.wall_m
    chamber=((x-outer,anchor[1]-spec.collar_depth_m,z-outer),
             (x+outer,anchor[1]+spec.height_m+spec.wall_m,z+outer))
    if outer>2.4 or chamber[0][1]<pond_bottom-4.8 or chamber[1][1]>pond_bottom:
        raise ValueError("The chamber collar and crown must fit below the surveyed pond floor")
    left,right=spec.excavation()["stairs_envelope_m"]
    stair=((x-right[0],anchor[1]+left[1],z-right[2]),
           (x-left[0],grade,z-left[2]))
    entrance=((stair[0][0],stair[0][1],stair[0][2]),
              (stair[1][0],pond_bottom,min(stair[1][2],z+2.4)))
    access=spec.excavation()["approach_support_m"]
    return {"site":1,"anchor_m":anchor,"yaw_deg":180.,"section":options,
            "shell_allowable_pa":options["shell_allowable_pa"],
            "chamber_clearance_m":chamber,"entrance_clearance_m":entrance,
            "yard_stair_cut_m":stair,"approach_m":(x,grade,z-access[2])}


def _open_access_cut(graph, survey):
    from house_terrain import rectangle_overlap, subtract_rectangle
    from house_wall_geometry import bounds

    low,high=survey["yard_stair_cut_m"]
    cut=(low[0],high[0],low[2],high[2])
    trimmed=[]
    for node in graph["nodes"]:
        if node.get("part_role") not in {"yard-grade","yard-soil"} or node.get("shape") is not None:
            trimmed.append(node)
            continue
        a,b=bounds(node)
        if b[1]<=low[1] or a[1]>high[1]+.08:
            trimmed.append(node)
            continue
        rect=a[0],b[0],a[2],b[2]
        if rectangle_overlap(rect,cut) is None:
            trimmed.append(node)
            continue
        pieces=[(x0,x1,a[1],b[1],z0,z1) for x0,x1,z0,z1 in subtract_rectangle(rect,cut)]
        if a[1]<low[1]:
            x0,x1,z0,z1=rectangle_overlap(rect,cut)
            pieces.append((x0,x1,a[1],low[1],z0,z1))
        for index,(x0,x1,y0,y1,z0,z1) in enumerate(pieces):
            part={**node,"box_axes":AXES.tolist(),
                  "reference_position":[(x0+x1)*.5,(y0+y1)*.5,(z0+z1)*.5],
                  "body_half_extent_m":[(x1-x0)*.5,(y1-y0)*.5,(z1-z0)*.5]}
            if index:
                part["identity"]+=f".aquarium_cut_{index}"
                part.pop("ports",None)
            trimmed.append(part)
    graph["nodes"]=trimmed


def install_pond_aquarium(graph, request):
    """Install the authored chamber and leave the remaining yard walk surfaces intact."""
    from light_table_scene import Placement, compose, yaw

    survey=pond_aquarium_survey(graph,request)
    _open_access_cut(graph,survey)
    x,y,z=survey["approach_m"]
    path=next((node for node in graph["nodes"]
               if node["identity"].startswith("estate_garden/garden.east_middle_walk")),None)
    if path is None:
        raise ValueError("The aquarium access needs the existing east courtyard path")
    path_x=path["reference_position"][0]
    link=_machine("aquarium-approach","Aquarium path connection","Grade-level link from the east courtyard.")
    a,b=sorted((path_x,x+.27))
    link.parts.append(_box("walk",(a-.08,y-.055,z-.48),(b,y,z+.48),
                           "yard-paver",role="opening-frame",garden_zone="east_courtyard"))
    spec=AquariumSection(radius_m=survey["section"]["radius_m"],height_m=survey["section"]["height_m"])
    stack=AquariumStack(radius=max(2.30,spec.radius_m+.45)) if survey["section"]["stack"] else None
    placed=compose([Placement(POND_SECTION_ID,aquarium_section(spec,stack=stack),survey["anchor_m"],yaw(pi)),
                    Placement("pond_aquarium_approach",link,(0.,0.,0.))])
    graph["nodes"].extend(placed["nodes"])
    graph["edges"].extend(placed["edges"])
    return survey
