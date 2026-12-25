"""Room modules, section walls, domestic fittings and pitched roofs."""
from math import ceil, cos, hypot, pi, sin, sqrt

import numpy as np

import appliance_production
import connector_bin as cbin
from light_table_parts import _machine
from light_table_scene import Placement, compose
from light_modifiers import _panel
from modular_assembly import AssembledMachine
from room_parts import CORE, SKIN, STUD, _box, glass_door, hung_door

FEET=.3048
HOUSE_BACK, HOUSE_FRONT = -3.56, 4.48
SHOP_MODELS = {"8ft-2tube":(8,2,.75),"4ft-2tube":(4,2,.75),
               "2ft-2tube":(2,2,.75),"4ft-4tube":(4,4,1.25)}


def assembled(identity,label,parts,*,room=None):
    document=compose(parts)
    document.update(identity=identity,label=label,automation=False)
    if room is not None:
        document["room"]=room
    return AssembledMachine(identity,label,label,document)


def shop_light(*, model="4ft-2tube", drop_feet=.5, power=.6):
    """Machine Sim version of Marble Studio's nominal two- and four-tube housings."""
    length,count,width=SHOP_MODELS[model]
    length,width=length*FEET,width*FEET
    top,bottom=-drop_feet*FEET,-(drop_feet+.15)*FEET
    pad=.125*FEET
    m=_machine(f"shop-{model}","Fluorescent shop light","Capped fluorescent tubes in the Studio's suspended housing.")
    m.parts.extend((
        _box(f"{m.identity}.housing",(-length/2-pad,bottom,-width/2),(length/2+pad,top,width/2),"black_matte_paint"),
        _box(f"{m.identity}.reflector",(-length/2-pad,bottom-.001,-width/2),(length/2+pad,bottom,width/2),"aluminium"),
    ))
    if drop_feet>0:
        r=.02*FEET
        for i, x in enumerate((-.30*length,.30*length)):
            m.parts.append(_box(f"{m.identity}.hanger_{i}",(x-r,top,-r),(x+r,0,r),"black_anodize"))
    r=FEET/24
    for k in range(count):
        z=-width/2+(k+1)*width/(count+1)
        at=(-length/2,bottom-(1/24+.04)*FEET,z)
        cap=.017
        m.parts.append(cbin._lathe(f"{m.identity}.tube_{k}",at,(1,0,0),
                                  [(cap,0),(cap,r),(length-cap,r),(length-cap,0)],"fluorescent-envelope",
                                  role="emitter",studio_exposure={"role":"shop_fluorescent",
                                  "profile":"fluorescent_cool_white","power":power/count,
                                  "sample_length_m":length-2*cap,"direction":[0,-1,0],"cone":[.78,.12]}))
        for sign in (0,1):
            x=at[0] if sign==0 else at[0]+length-cap
            m.parts.append(cbin._lathe(f"{m.identity}.cap_{k}_{sign}",(x,at[1],z),(1,0,0),
                                      [(0,0),(0,r*1.06),(cap,r*1.06),(cap,0)],"aluminium"))
    return m


def laundry_appliance(kind):
    """The production cabinet, working plant and feet placed in the house frame."""
    builder={"washer":appliance_production.build_washer,"dryer":appliance_production.build_dryer}[kind]
    built=builder(f"laundry.{kind}")
    doc=built.graph.as_document()
    nodes=doc["nodes"]
    feet=[n for n in nodes if n.get("part_role") in ("rail-foot","leveling-foot","cabinet-foot")
          or ".foot_" in n["identity"]]
    supports=feet or nodes
    lowest=min(n["reference_position"][1]-(n.get("body_half_extent_m") or n.get("half_extent_m") or [0,0,0])[1]
               for n in supports)
    for node in nodes:
        if node.get("material")=="steel-sheet":
            node["material"]="washer-enamel" if kind=="washer" else "dryer-enamel"
        else:
            node.setdefault("material","steel-plate")
    doc.update(identity=f"laundry.{kind}",label=kind.title(),automation=False)
    machine=AssembledMachine(doc["identity"],doc["label"],"Production appliance cabinet and mechanism.",doc)
    return machine,-lowest


WINDOW_STYLES = {"single":(.52,.88,2.16,1),"twin":(.62,.88,2.16,2),
                 "picture":(.76,.68,2.28,1),"clerestory":(.62,1.72,2.37,2)}
WALL_DEPTH = CORE+2*SKIN
FLOOR_DEPTH = CORE+.033
ROOM_FACES = frozenset({"front","rear","west","east"})


def _window_wall(machine,name,x0,x1,y0,y1,z,*,style="twin",outside=-1,cutaway_hidden=False):
    def wall_depth(at, depth):
        return sorted((z+outside*at,z+outside*depth))

    if style=="solid":
        z0,z1=wall_depth(0,WALL_DEPTH)
        machine.parts.append(_box(f"{machine.identity}.{name}",(x0,y0,z0),
                                  (x1,y1,z1),"house-plaster",role="exterior-wall",room_finish="walls",
                                  cutaway_hidden=cutaway_hidden))
        return
    width=x1-x0
    first=len(machine.parts)
    fraction,sill,head,count=WINDOW_STYLES[style]
    sill,head=y0+sill,y0+head
    a,b=x0+(1-fraction)*width/2,x1-(1-fraction)*width/2
    z0,z1=wall_depth(0,WALL_DEPTH)
    for key,p,q,bottom,top in (("sill",x0,x1,y0,sill),("lintel",x0,x1,head,y1),
                               ("left",x0,a,sill,head),("right",b,x1,sill,head)):
        machine.parts.append(_box(f"{machine.identity}.{name}_{key}",(p,bottom,z0),(q,top,z1),
                                  "house-plaster",role="exterior-wall",room_finish="walls"))
    bar=.045
    bars=np.linspace(a,b,count+1)
    z0,z1=wall_depth(.015,.06)
    for k,x in enumerate(bars):
        machine.parts.append(_box(f"{machine.identity}.{name}_mullion_{k}",(x-bar/2,sill,z0),
                                  (x+bar/2,head,z1),"white-stucco",role="window-frame"))
    for k,y in enumerate((sill,head)):
        machine.parts.append(_box(f"{machine.identity}.{name}_frame_{k}",(a-bar/2,y-bar/2,z0),
                                  (b+bar/2,y+bar/2,z1),"white-stucco",role="window-frame"))
    z0,z1=wall_depth(.031,.037)
    for k,(l,r) in enumerate(zip(bars,bars[1:])):
        machine.parts.append(_box(f"{machine.identity}.{name}_glazing_{k}",
                                  (l+bar/2,sill+bar/2,z0),(r-bar/2,head-bar/2,z1),
                                  "clear-glass",role="window-glazing"))
    if cutaway_hidden:
        for part in machine.parts[first:]:
            part.attributes["cutaway_hidden"]=True


def exterior_wall(length,height,*,window="twin"):
    """An exterior wall along local X with an optional glazed opening."""
    m=_machine("exterior-wall","Exterior wall","Plaster wall with an optional window sash.")
    _window_wall(m,"wall",0,length,0,height,0,style=window)
    return m


def add_bay_window(machine, name, width, front, height, *, cutaway_hidden=False):
    """A projecting box bay with three front lights and glazed end returns."""
    left, right = .46, width - .46
    sill, head = .54, height - .31
    projection, bar = .72, .058
    outer = front + projection

    def part(label, low, high, material, **attributes):
        machine.parts.append(_box(f"{machine.identity}.{name}_{label}", low, high, material,
                                  cutaway_hidden=cutaway_hidden, **attributes))

    for label, x0, x1, y0, y1 in (
        ("left", 0, left, 0, height), ("right", right, width, 0, height),
        ("sill_wall", left, right, 0, sill), ("lintel", left, right, head, height),
    ):
        part(label, (x0,y0,front), (x1,y1,front+WALL_DEPTH), "studio-wall",
             role="exterior-wall", room_finish="walls")
    for label, y in (("seat", sill), ("cap", head)):
        part(label, (left-.035,y-.058,front), (right+.035,y,outer+.045), "white-stucco")

    for i, x in enumerate(np.linspace(left, right, 4)):
        part(f"front_post_{i}", (x-bar/2,sill,outer-bar/2), (x+bar/2,head,outer+bar/2), "white-stucco")
    for i, (a, b) in enumerate(zip(np.linspace(left, right, 4)[:-1], np.linspace(left, right, 4)[1:])):
        part(f"front_glass_{i}", (a+bar/2,sill,outer-.004), (b-bar/2,head,outer+.004),
             "clear-glass", role="window-glazing")
    for label, x in (("left", left), ("right", right)):
        part(f"{label}_jamb", (x-bar/2,sill,front), (x+bar/2,head,front+bar), "white-stucco")
        part(f"{label}_glass", (x-.004,sill,front+bar), (x+.004,head,outer-bar/2),
             "clear-glass", role="window-glazing")


def add_room_wall(machine,face,width,back,front,low_y,high_y,material,*,name=None,cutaway_hidden=False):
    """Add a wall outside one face of a room, leaving its clear dimensions intact."""
    bounds={
        "west":((-WALL_DEPTH,low_y,back-WALL_DEPTH),(0,high_y,front+WALL_DEPTH)),
        "east":((width,low_y,back-WALL_DEPTH),(width+WALL_DEPTH,high_y,front+WALL_DEPTH)),
        "rear":((0,low_y,back-WALL_DEPTH),(width,high_y,back)),
        "front":((0,low_y,front),(width,high_y,front+WALL_DEPTH)),
    }
    low,high=bounds[face]
    machine.parts.append(_box(f"{machine.identity}.{name or face}",low,high,material,
                              role="room-wall",room_finish="walls",cutaway_hidden=cutaway_hidden))


def _apertures(aperture):
    """One rectangle (x0, x1, z0, z1), or several: a service pit's roller well and its trench."""
    if aperture is None:
        return []
    return [tuple(aperture)] if isinstance(aperture[0],(int,float)) else [tuple(r) for r in aperture]


def _open_spans(lo,hi,holes):
    """The parts of [lo, hi] that no hole interval covers."""
    spans,at=[],lo
    for z0,z1 in sorted(holes):
        if z0>at:
            spans.append((at,z0))
        at=max(at,z1)
    if at<hi:
        spans.append((at,hi))
    return spans


def _deck_skin(machine,name,width,back,front,bottom,top,material,aperture,**attributes):
    holes=_apertures(aperture)
    faces=[("",0,width,back,front)]
    if len(holes)==1:
        a,b,c,d=holes[0]
        faces=[("_left",0,a,back,front),("_right",b,width,back,front),
               ("_rear",a,b,back,c),("_front",a,b,d,front)]
    elif holes:
        # strips between every opening's x edges, each solid where no opening covers it
        edges=sorted({0.,width,*(v for a,b,_,_ in holes for v in (a,b))})
        faces=[]
        for x0,x1 in zip(edges,edges[1:]):
            over=[(c,d) for a,b,c,d in holes if a<=x0 and x1<=b]
            faces.extend((f"_{len(faces)}",x0,x1,z0,z1) for z0,z1 in _open_spans(back,front,over))
    for suffix,x0,x1,z0,z1 in faces:
        if x1-x0<1e-9 or z1-z0<1e-9:   # an opening that reaches the deck's edge
            continue
        machine.parts.append(_box(f"{name}{suffix}",(x0,bottom,z0),(x1,top,z1),material,**attributes))


def service_floor(machine,name,width,back,front,*,finish="studio-oak",aperture=None):
    """Deck and soffit on a nominal 2×6 cavity, with separate two-by-six joists."""
    frame=f"{machine.identity}.{name}"
    _deck_skin(machine,frame,width,back,front,-.020,0,finish,aperture,room_finish="floor",service_cavity_m=CORE)
    _deck_skin(machine,f"{frame}_soffit",width,back,front,-FLOOR_DEPTH,-FLOOR_DEPTH+.013,
               "house-plaster",aperture)
    machine.parts.extend((
        _box(f"{frame}_front_rim",(0,-CORE-.020,front-STUD),(width,-.020,front),"pine-framing"),
        _box(f"{frame}_rear_rim",(0,-CORE-.020,back),(width,-.020,back+STUD),"pine-framing"),
    ))
    joists=np.linspace(STUD/2,width-STUD/2,ceil((width-STUD)/.406)+1)
    for i,x in enumerate(joists):
        spans=_open_spans(back+STUD,front-STUD,[(c,d) for a,b,c,d in _apertures(aperture)
                                                 if a-STUD/2<x<b+STUD/2])
        for j,(z0,z1) in enumerate(spans):
            machine.parts.append(_box(f"{frame}_joist_{i}_{j}",(x-STUD/2,-CORE-.020,z0),
                                     (x+STUD/2,-.020,z1),"pine-framing",role="floor-joist"))


SLAB=CORE+.007              # the concrete garage floor, from its top to the ceiling skins below it
TOPPING,RIB=.075,.051       # over the service bay: concrete over the flutes, and a 2 in composite steel deck
FLUTE=.3048                 # that deck's pitch, half of it trough
BEAM=(.201,.165,.010,.006)  # W8 beams: depth, flange width, flange and web thickness


def concrete_floor(machine,name,width,back,front,*,aperture,service):
    """A cast concrete floor on nominal service_floor's levels, and the steel that carries it over a service bay.

    `service` is (z0, z1, depth): the bay's span under the floor and how far down its own floor is. There the slab is
    composite, on a corrugated deck whose flutes span between beams that trim every opening; the rest is solid. Every
    opening's edge is a cast-in steel nosing with a gasket on it, so what is spilt on the floor stays on it."""
    frame=f"{machine.identity}.{name}"
    holes=_apertures(aperture)
    z0,z1,depth=service
    _deck_skin(machine,frame,width,back,front,-TOPPING,0,"concrete",holes,room_finish="floor")
    # past the house front the lab's own structural deck is under the topping
    for part,a,b in (("rear",back,z0),("front",z1,min(front,HOUSE_FRONT))):
        machine.parts.append(_box(f"{machine.identity}.slab_{part}",(0,-SLAB,a),(width,-TOPPING,b),"concrete",role="floor-slab"))
    for i,hole in enumerate(holes):
        x0,x1,c,d=hole
        for side,lo,hi in (("west",(x0,c),(x0,d)),("east",(x1,c),(x1,d)),("rear",(x0,c),(x1,c)),("front",(x0,d),(x1,d))):
            along=2 if side in ("west","east") else 0
            inward=1 if side in ("west","rear") else -1
            across=x0 if side=="west" else x1 if side=="east" else c if side=="rear" else d
            # where another opening goes on past this edge there is no slab to hold: the edge is what is left of it
            spans=_open_spans(lo[along//2],hi[along//2],[(o[2],o[3]) if along else (o[0],o[1]) for o in holes
                if o is not hole and ((o[0]<=across+inward*-1e-6<=o[1]) if along else (o[2]<=across+inward*-1e-6<=o[3]))])
            for j,(p,q) in enumerate(spans):
                for kind,near,far,bottom,material in (("nosing",0,.007,-TOPPING-RIB,"steel-plate"),
                                                       ("gasket",.007,.013,-.040,"black-nylon")):
                    u,v=sorted((across+inward*near,across+inward*far))
                    low=(u,bottom,p) if along else (p,bottom,u)
                    high=(v,0,q) if along else (q,0,v)
                    machine.parts.append(_box(f"{machine.identity}.opening_{i}_{side}_{kind}_{j}",low,high,material,
                                              role="opening-seal"))


def service_deck(width,openings,service):
    """The steel under a concrete_floor's service bay: composite deck, beams, trimmers round the openings, and posts."""
    m=_machine("garage-steel","Garage floor steel","Corrugated steel deck on wide-flange beams over the service bay.")
    z0,z1,depth=service
    holes=_apertures(openings)
    under=-TOPPING-RIB
    def box(name,lo,hi,material,role):
        m.parts.append(_box(f"garage-steel.{name}",lo,hi,material,role=role))
    # the deck: crests under the topping, troughs full of concrete, cut where the slab is
    edges=sorted({0.,width,*(v for a,b,_,_ in holes for v in (a,b))})
    count=0
    for x0,x1 in zip(edges,edges[1:]):
        over=[(c,d) for a,b,c,d in holes if a<=x0 and x1<=b]
        for a,b in _open_spans(z0,z1,over):
            for k in range(int(x0/FLUTE)-1,int(x1/FLUTE)+2):
                crest=(max(x0,k*FLUTE),min(x1,(k+.5)*FLUTE))
                trough=(max(x0,(k+.5)*FLUTE),min(x1,(k+1)*FLUTE))
                if crest[1]-crest[0]>1e-6:
                    box(f"crest_{count}",(crest[0],-TOPPING-.0012,a),(crest[1],-TOPPING,b),"galvanized-steel","steel-deck")
                if trough[1]-trough[0]>1e-6:
                    p,q=trough
                    box(f"trough_{count}",(p,under,a),(q,under+.0012,b),"galvanized-steel","steel-deck")
                    box(f"web_{count}_0",(p,under+.0012,a),(p+.0012,-TOPPING-.0012,b),"galvanized-steel","steel-deck")
                    box(f"web_{count}_1",(q-.0012,under+.0012,a),(q,-TOPPING-.0012,b),"galvanized-steel","steel-deck")
                    box(f"fill_{count}",(p+.0012,under+.0012,a),(q-.0012,-TOPPING,b),"concrete","floor-slab")
                count+=1
    h,flange,tf,tw=BEAM
    def beam(name,axis,a,b,at):
        for piece,half,lo,hi in (("top",flange/2,-tf,0.),("bottom",flange/2,-h,-h+tf),("web",tw/2,-h+tf,-tf)):
            low,high=(a,under+lo,at-half),(b,under+hi,at+half)
            if axis=="z":
                low,high=(at-half,under+lo,a),(at+half,under+hi,b)
            box(f"{name}_{piece}",low,high,"steel-plate","floor-beam")
    half=flange/2
    x0,x1,c,d=(min(o[0] for o in holes),max(o[1] for o in holes),min(o[2] for o in holes),max(o[3] for o in holes))
    mains=(c-half,d+half)
    for side,z in zip(("rear","front"),mains):
        beam(f"main_{side}","x",0,width,z)
    for side,x in (("west",x0-half),("east",x1+half)):
        beam(f"header_{side}","z",mains[0]+half,mains[1]-half,x)
    posts=[(half,z) for z in mains]
    # the trench: between two wells, narrower than they are, its slab edges trimmed and posted at the corners
    for i,(a,b,p,q) in enumerate(holes):
        if (p,q)==(c,d):
            continue
        for side,z,main in (("rear",p-half,mains[0]+half),("front",q+half,mains[1]-half)):
            beam(f"trimmer_{i}_{side}","x",a+flange,b-flange,z)
            for end,x in (("west",a+half),("east",b-half)):
                lo,hi=sorted((main,z+(half if side=="rear" else -half)))
                beam(f"stub_{i}_{side}_{end}","z",lo,hi,x)
                posts.append((x,z))
    for k,(x,z) in enumerate(posts):
        box(f"post_{k}",(x-.05,-depth,z-.05),(x+.05,under-h,z+.05),"steel-plate","floor-post")
    return m


def _entry_x(rear_entry):
    return .35 if rear_entry is True else float(rear_entry)


def _shell(name,width,height,back,front,*,floor="studio-oak",interfaces=(),section_front=False,
           hide_front_wall=False,rear_entry=False,rear_window="twin",front_window="solid",
           floor_aperture=None,ceiling_aperture=None,service=None):
    shared=set(interfaces)
    if shared-ROOM_FACES or (rear_entry and "rear" in shared):
        raise ValueError("Room interfaces must take the place of a specific wall")
    m=_machine(f"{name}-shell",name.replace("-"," ").title(),"Enclosed room shell with authored openings.")
    if service:
        concrete_floor(m,"floor",width,back-.14,front,aperture=floor_aperture,service=service)
    else:
        service_floor(m,"floor",width,back-.14,front,finish=floor,aperture=floor_aperture)
    if rear_entry:
        at=_entry_x(rear_entry)
        for label,x0,x1,y in (("left",0,at,0),("right",at+1.04,width,0),("head",at,at+1.04,2.18)):
            m.parts.append(_box(f"{m.identity}.rear_{label}",(x0,y,back-.13),(x1,height,back),"house-plaster",room_finish="walls"))
    elif "rear" not in shared:
        _window_wall(m,"rear",0,width,0,height,back,style=rear_window)
    if "front" not in shared:
        _window_wall(m,"front_window",0,width,0,height,front,style=front_window,outside=1,
                     cutaway_hidden=section_front or hide_front_wall)
    _deck_skin(m,f"{m.identity}.ceiling",width,back-.14,front-.42 if section_front else front,
               height,height+.013,"white-stucco",ceiling_aperture,room_finish="ceiling",service_cavity_m=CORE)
    if section_front:
        m.parts.append(_box(f"{m.identity}.ceiling_at_cut",(0,height,front-.42),(width,height+.013,front),
                            "white-stucco",room_finish="ceiling",cutaway_hidden=True))
    for side in ("west","east"):
        if side not in shared:
            add_room_wall(m,side,width,back,front,0,height,"house-plaster")
    return m


def domestic_room(name,width,*,height=2.76,back=HOUSE_BACK,front=HOUSE_FRONT,
                  level="ground",interfaces=(),section_front=False,hide_front_wall=False,
                  rear_window="twin",front_window="twin",entry_open_deg=0.,
                  rear_entry=None,glass_entry=False,bed_width=1.43,furnishings=(),ceiling_aperture=None,
                  floor_aperture=None,entry_frame_only=False):
    """`rear_entry` True puts a hung door in the rear wall at its usual place, a number puts it at that x."""
    upper=level=="upper"
    rear_entry=upper if rear_entry is None else rear_entry
    shell=_shell(name,width,height,back,front,interfaces=interfaces,section_front=section_front,
                 hide_front_wall=hide_front_wall,
                 rear_entry=rear_entry,rear_window=rear_window,front_window=front_window if upper else "solid",
                 ceiling_aperture=ceiling_aperture,floor_aperture=floor_aperture)
    light=shop_light(model="2ft-2tube",drop_feet=.15,power=.32) if name=="kitchen" else room_light(name)
    parts=[Placement("shell",shell,(0,0,0)),Placement("ceiling_light",light,(width*.5,height,(back+front)/2))]
    if rear_entry:
        door=glass_door(entry_open_deg) if glass_entry and not entry_frame_only else \
             hung_door(open_deg=entry_open_deg,finish_faces=("white-stucco","white-stucco"),frame_only=entry_frame_only)
        parts.append(Placement("entry",door,(_entry_x(rear_entry),0,back)))
    if upper:
        parts.append(Placement("bed",bed(width=bed_width),(width*.55,0,1.36)))
    parts.extend(furnishings)
    return assembled(name,name.replace("-"," ").title(),parts,
                     room={"level":level,"size_m":[width,height,front-back],"back_m":back,"contents":[p.name for p in parts]})


def bed(width=1.43,length=2.05):
    m=_machine("bed","Bed with white linens","Headboard, raised bed frame, mattress, pillow and folded cover.")
    hw,hd=width/2,length/2
    for i,x in enumerate((-.86*hw,.86*hw)):
        for j,z in enumerate((-.86*hd,.86*hd)):
            m.parts.append(_box(f"bed.foot_{i}_{j}",(x-.025,0,z-.025),(x+.025,.26,z+.025),"studio-oak"))
    m.parts.extend((
        _box("bed.frame",(-hw-.025,.23,-hd-.025),(hw+.025,.34,hd+.025),"studio-oak"),
        _box("bed.headboard",(-hw-.042,.17,-hd-.08),(hw+.042,.96,-hd-.021),"door-panel"),
        _box("bed.mattress",(-hw,.34,-hd),(hw,.55,hd),"bed-linen",role="mattress"),
        _box("bed.duvet",(-hw-.009,.547,-hd+.48),(hw+.009,.606,hd+.005),"bed-linen"),
        _box("bed.throw",(-hw-.013,.606,hd-.45),(hw+.013,.632,hd-.053),"bed-throw"),
    ))
    for i,x in enumerate((-.30*hw,.30*hw)):
        m.parts.append(_box(f"bed.pillow_{i}",(x-.22,.551,-hd+.12),(x+.22,.656,-hd+.45),"bed-linen"))
    return m


def dining_table(width=1.60,depth=.85):
    m=_machine("dining-table","Dining table","Top and four legs in the room's furniture layout.")
    x,z=width/2,depth/2
    m.parts.append(_box("dining-table.top",(-x,.72,-z),(x,.76,z),"studio-oak"))
    for i,px in enumerate((-x+.10,x-.10)):
        for j,pz in enumerate((-z+.10,z-.10)):
            m.parts.append(_box(f"dining-table.leg_{i}_{j}",(px-.027,0,pz-.027),
                                (px+.027,.72,pz+.027),"studio-oak"))
    return m


def bookcase(width=.92,height=1.62,depth=.31):
    m=_machine("bookcase","Bookcase","Two sides, closed back and four shelves.")
    x,z=width/2,depth/2
    for i,px in enumerate((-x,x-.021)):
        m.parts.append(_box(f"bookcase.side_{i}",(px,0,-z),(px+.021,height,z),"studio-oak"))
    m.parts.append(_box("bookcase.back",(-x+.021,0,-z),(x-.021,height,-z+.015),"studio-oak"))
    for i,y in enumerate(np.linspace(.05,height-.022,5)):
        m.parts.append(_box(f"bookcase.shelf_{i}",(-x+.021,y,-z+.015),(x-.021,y+.021,z),"studio-oak"))
    return m


def bathroom(width,back,front,*,height=2.76,window="clerestory",interfaces=()):
    """A ground-floor bathroom with its real partition into the kitchen."""
    shell=_shell("bathroom",width,height,back,front,floor="bath-tile",
                 interfaces=(*interfaces,"front"),rear_window=window)
    shell.parts.extend((
        _box("bathroom-shell.kitchen_partition",(.048,0,front-.115),(width-.048,height-.045,front),
             "house-plaster",role="room-wall",separates="kitchen",cutaway_material="cutaway-section-wall"),
        _box("bathroom-shell.partition_header",(0,height-.045,front-.115),(width,height,front),"house-plaster"),
        _box("bathroom-shell.partition_post",(width-.048,0,front-.115),(width,height-.045,front),"house-plaster"),
        _box("bathroom-shell.partition_left",(0,0,front-.115),(.048,height-.045,front),"house-plaster"),
    ))
    fixtures=_machine("bathroom-fittings","Bathroom fittings","Porcelain toilet and basin, shower tray and glazed screen.")
    sink_x,sink_z=1.64,back+.46
    fixtures.parts.extend((
        _box("bathroom-fittings.vanity",(sink_x-.32,0,sink_z-.24),(sink_x+.32,.78,sink_z+.20),"studio-oak"),
        cbin._lathe("bathroom-fittings.basin",(sink_x,.785,sink_z),(0,1,0),
                    [(0,.08),(0,.185),(.095,.246),(.112,.246),(.112,.221),(.08,.193),(.022,.071),(0,.08)],
                    "bath-porcelain",role="basin"),
        cbin._tube("bathroom-fittings.tap",[(sink_x,.80,sink_z-.205),(sink_x,.997,sink_z-.205),
                                   (sink_x,1.022,sink_z-.13),(sink_x,1.005,sink_z-.087)],.012,"nickel-plate"),
        _box("bathroom-fittings.toilet_base",(2.25,0,back+.28),(2.57,.27,back+.64),"bath-porcelain"),
        cbin._lathe("bathroom-fittings.toilet_bowl",(2.41,.24,back+.46),(0,1,0),
                    [(0,0),(0,.104),(.104,.17),(.16,.184),(.167,.171),(.167,.119),(.122,.106),(.052,0)],
                    "bath-porcelain",role="toilet-bowl"),
        _box("bathroom-fittings.cistern",(2.22,.36,back+.15),(2.60,.76,back+.31),"bath-porcelain"),
        _box("bathroom-fittings.shower_tray",(width-.91,0,back+.14),(width-.06,.075,back+1.08),"bath-porcelain"),
        _box("bathroom-fittings.shower_screen",(width-.92,.08,back+.15),(width-.908,1.94,back+.86),
             "clear-glass",role="window-glazing"),
    ))
    parts=[Placement("shell",shell,(0,0,0)),Placement("fixtures",fixtures,(0,0,0)),
           Placement("ceiling_light",room_light("bathroom"),(width*.48,height,(back+front)/2))]
    return assembled("bathroom","Bathroom",parts,
                     room={"level":"ground","size_m":[width,height,front-back],"back_m":back,"contents":[p.name for p in parts]})


def room_light(name, *, power=.56):
    m=_machine("ceiling-disc","Ceiling light","A flush opal ceiling disc.")
    m.parts.append(cbin._lathe("ceiling-disc.plate",(0,0,0),(0,-1,0),
                             [(0,0),(0,.16),(.018,.16),(.018,0)],"white-stucco"))
    m.parts.append(cbin._lathe("ceiling-disc.opal",(0,-.017,0),(0,-1,0),
                             [(0,.145),(.032,.132),(.041,0)],"technical-opal-emitter",role="emitter",
                             studio_exposure={"role":f"{name}_ceiling",
                             "profile":"led_cool_white" if name.startswith("bedroom") else "led_warm_white","power":power,
                             "direction":[0,-1,0],"cone":[.84,.05],"offset_m":.051}))
    return m


def bedroom_partition(back, front, height):
    """Full-height partition with a gypsum and stud edge at the section."""
    wall=_machine("bedroom-partition","Bedroom partition","Shared framed bedroom wall.")
    wall.parts.extend((
        _box("bedroom-partition.core",(-.06,0,back),(.06,height,front-.038),"pine-framing",role="partition"),
        _box("bedroom-partition.end_stud",(-.06,0,front-.038),(.06,height,front),"pine-framing",role="partition"),
        _box("bedroom-partition.west",(-.073,0,back),(-.06,height,front),"house-plaster",role="partition"),
        _box("bedroom-partition.east",(.06,0,back),(.073,height,front),"house-plaster",role="partition"),
    ))
    return wall


GARAGE_APERTURE=2.28
GARAGE_SPAN=(-2.25,1.18)
GARAGE_POSES={"closed":0.0,"vent":.12,"open":1.0}


def _garage_track(s):
    vertical,radius=2.29,.265
    if s <= vertical:
        return (-.055,s)
    turn=pi*radius/2
    run=s-vertical
    if run < turn:
        angle=run/radius
        return (-.055-radius*(1-cos(angle)),vertical+radius*sin(angle))
    return (-.055-radius-(run-turn),vertical+radius)


def garage_hinges(openness):
    """The five rigid panels share hinge points along one continuous track."""
    if not 0 <= openness <= 1:
        raise ValueError("Garage door travel must be between closed and open")
    pitch=GARAGE_APERTURE/5
    end=2.29+pi*.265/2
    s=end*openness
    hinges=[_garage_track(s)]
    for _ in range(5):
        x,y=hinges[-1]
        low,high=s+pitch,s+pitch*1.6
        for _ in range(38):
            mid=(low+high)*.5
            px,py=_garage_track(mid)
            if hypot(px-x,py-y)<pitch:
                low=mid
            else:
                high=mid
        s=(low+high)*.5
        hinges.append(_garage_track(s))
    return hinges


def sectional_garage_door(pose="open"):
    openness=GARAGE_POSES[pose] if isinstance(pose,str) else float(pose)
    hinges=garage_hinges(openness)
    z0,z1=GARAGE_SPAN
    m=_machine("sectional-garage-door","Sectional garage door","Five track-guided panels on common hinge points.")
    seam=.006
    for k,(a,b) in enumerate(zip(hinges,hinges[1:])):
        direction=np.array((*np.subtract(b,a),0))
        length=np.linalg.norm(direction)
        up=direction/length
        lateral=np.array((0,0,1))
        outward=np.cross(up,lateral)
        axes=(outward,up,lateral)
        centre=np.array(((a[0]+b[0])*.5,(a[1]+b[1])*.5,(z0+z1)*.5))
        m.parts.append(cbin._box(f"{m.identity}.panel_{k}",centre,(.022,length/2-seam,(z1-z0)/2-.016),
                                 axes,"garage-door-enamel",role="door-panel",panel_index=k))
        for i in range(4):
            at=centre+outward*.024+lateral*((i-1.5)*(z1-z0)/4)
            m.parts.append(cbin._box(f"{m.identity}.inset_{k}_{i}",at,(.004,length*.29,.302),
                                     axes,"white-stucco"))
    for i,z in enumerate((z0+.024,z1-.024)):
        path=[(*_garage_track(s),z) for s in [.025,2.29,*np.linspace(2.31,2.29+pi*.265/2,14),5.22]]
        m.parts.append(cbin._tube(f"{m.identity}.track_{i}",path,.012,"galvanized-steel",role="track"))
    m.parts[-2].attributes["garage_opening"]={"aperture_height_m":GARAGE_APERTURE,"span_m":[z0,z1],
                     "pose":pose,"openness":openness,
                     "poses":{state:garage_hinges(value) for state,value in GARAGE_POSES.items()}}
    return m


def garage(width,height=2.76,back=HOUSE_BACK,front=HOUSE_FRONT,*,door_pose="closed",window="twin",
           interfaces=(),section_front=False,service_pit=None,service_bay=None,furnishings=()):
    """`service_pit` is the floor's openings and `service_bay` the room under them, (z0, z1, depth): with one the floor is
    concrete, on steel over that room."""
    from construction_sheet import stock_rack

    shell=_shell("garage",width,height,back,front,floor="reference-gray",rear_window=window,
                 interfaces=(*interfaces,"east"),section_front=section_front,floor_aperture=service_pit,service=service_bay)
    z0,z1=GARAGE_SPAN
    post=.12
    for name,a,b in (("left",back,z0),("right",z1,front)):
        shell.parts.append(_box(f"garage-shell.jamb_{name}",(width,0,a),(width+post,height,b),"house-plaster"))
    shell.parts.append(_box("garage-shell.header",(width,2.28,z0),(width+post,height,z1),"house-plaster"))
    parts=[Placement("shell",shell,(0,0,0)),Placement("yard_door",sectional_garage_door(door_pose),(width,0,0)),
           Placement("shop_light",shop_light(model="8ft-2tube",drop_feet=.19,power=.66),(width*.46,height,.64)),
           Placement("construction_stock",stock_rack(),(.31,0,2.36 if service_pit else -.85)),
           *((Placement("floor_steel",service_deck(width,service_pit,service_bay),(0,0,0)),) if service_bay else ()),
           *furnishings]
    return assembled("garage","Garage",parts,room={"level":"ground","size_m":[width,height,front-back],"back_m":back,
                      "contents":[p.name for p in parts],"yard_exit_direction":[1,0,0]})


def pitched_roof(*, width, back, front, rise, section_front=None, overhang=.48, material="roof-shingle"):
    """A complete gable roof with an optional marked section line."""
    m=_machine("gable-roof","Pitched gable roof","Rafters, eaves and roof panels with a cut section.")
    rear,edge=back-overhang,front+overhang
    ridge=(edge+rear)/2
    if not (width>0 and rise>0 and overhang>=0 and rear<ridge<edge and
            (section_front is None or ridge<section_front<=edge)):
        raise ValueError("A gable roof needs positive width, span and rise with the cut on its front slope")
    peak=np.array((rise,ridge))
    slope=rise/(edge-ridge)
    cut=edge if section_front is None else section_front
    cut_point=(rise-slope*(cut-ridge),cut)
    sections=[("rear",(0,rear),peak,False),("front",cut_point,peak,False)]
    if cut<edge:
        sections.append(("front_eave",(0,edge),cut_point,True))
    for name,(y,z),mate,hidden in sections:
        dy,dz=mate-np.array((y,z))
        length=sqrt(dy**2+dz**2)
        tangent=np.array((0,dy/length,dz/length))
        normal=np.cross(tangent,(1,0,0))
        axes=np.asarray(((1,0,0),normal,tangent))
        center=np.array((width/2,(y+mate[0])/2,(z+mate[1])/2))
        m.parts.append(cbin._box(f"{m.identity}.{name}_deck",center,
                                 (width/2+overhang,.035,length/2),axes,material,role="roof-panel",
                                 cutaway_hidden=hidden))
        if name in {"rear","front_eave"} or cut==edge:
            fascia=np.array((width/2,y-.076,z))
            m.parts.append(cbin._box(f"{m.identity}.{name}_fascia",fascia,
                                     (width/2+overhang,.069,.029),np.eye(3),"white-stucco",role="roof-fascia",
                                     cutaway_hidden=hidden))
        for i,x in enumerate(np.linspace(0,width,max(2,round(width/.55)+1))):
            at=center+np.array((x-width/2,0,0))-normal*.073*np.sign(normal[1])
            m.parts.append(cbin._box(f"{m.identity}.{name}_rafter_{i}",at,(.021,.041,length/2),
                                     axes,"pine-framing",role="rafter",cutaway_hidden=hidden))
    for side,x in (("west",0),("east",width)):
        for half,a,b,ha,hb in (("rear",back,ridge,slope*overhang,rise),
                               ("front",ridge,front,rise,slope*overhang)):
            m.parts.append(_panel(f"{m.identity}.{side}_gable_{half}",(x,-.055,a),(x,ha,a),
                                  (x,hb,b),(x,-.055,b),"house-plaster",role="gable-wall",
                                  panel_thickness_m=.13))
    m.document={"width_m":width,"span_m":edge-rear,"rise_m":rise,"cut_at_z_m":section_front,"overhang_m":overhang}
    return m

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

# furniture: the woodshop's
manufacture.declare_catalogue("furniture", ("bed", "bookcase", "dining-table"), make="Studio", version="1",
                              lot="kiln-dried-pine-1", batch="0", made_by=manufacture.FABRICATOR["woodshop"])
