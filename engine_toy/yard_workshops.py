"""Free-standing workshops inside the private garden. Units are metres."""
from math import ceil, pi
from dataclasses import asdict
import numpy as np

import connector_bin as cbin
from house_parts import shop_light
from light_modifiers import _panel
from light_table_parts import _machine
from light_table_scene import Placement, compose, yaw
from modular_assembly import AssembledMachine
from room_parts import _box


def satellite_dish(kind, roof_x, roof_z, roof_height, terminal_z):
    """A real axisymmetric reflector, feed, roof mount, and coax to its terminal."""
    from game_io_parts import satellite_circuit
    identity=f"{kind}-dish"
    m=_machine(identity,f"{kind.upper()} satellite dish","Roof reflector and its indoor transceiver.")
    foot=np.array([roof_x,roof_height,roof_z])
    center=foot+np.array([0.,.63,0.])
    axis=np.array([0.,2**-.5,2**-.5])
    radius=.51 if kind=="av" else .63
    focus=.42 if kind=="av" else .49
    # The two surfaces of the parabolic steel reflector, closed at the rim.
    rings=np.linspace(0.,radius,17)
    profile=[(float(r*r/(4*focus)),float(r)) for r in rings]
    profile += [(float(r*r/(4*focus)+.006),float(r)) for r in rings[::-1]]
    m.parts.append(cbin._lathe(identity+".reflector",center,axis,profile,"galvanized-steel",
        role="satellite-dish",segments=64,satellite_service=kind))
    m.parts.append(cbin._tube(identity+".mast",[foot,center],.033,"galvanized-steel",role="satellite-mast"))
    m.parts.append(cbin._tube(identity+".mount",[foot+[-.19,0.,0.],foot,foot+[.19,0.,0.]],.030,
        "galvanized-steel",role="dish-mount"))
    feed=center+axis*focus
    m.parts.append(cbin._tube(identity+".feed_arm",[center+[0.,-.10,0.],feed],.015,"galvanized-steel",
        role="dish-feed-arm"))
    m.parts.append(cbin._lathe(identity+".feed",feed-axis*.035,axis,[(0,0),(0,.044),(.095,.044),(.095,0)],
        "black-nylon",role="satellite-feed"))
    m.parts.append(_box(identity+".cabinet",(.10,1.38,terminal_z-.16),(.18,1.76,terminal_z+.16),
        "galvanized-steel",role="satellite-terminal"))
    m.parts.append(_box(identity+".board",(.18,1.425,terminal_z-.115),(.184,1.715,terminal_z+.115),
        "fr4-laminate",role="circuit-board",pcb_machine=asdict(satellite_circuit(kind)),
        **{f"{kind}_dish_board":True}))
    # Follow the exposed roof slope over the ridge only for the far-side dish.
    roof_route=[(-.14,2.58,roof_z)]
    if kind=="data": roof_route.append((roof_x-.92,3.74,roof_z))
    m.parts.append(cbin._tube(identity+".coax",[(.18,1.42,terminal_z),(.12,2.25,terminal_z),
        (-.14,2.45,terminal_z),*roof_route,tuple(foot+[0.,.08,0.]),tuple(center),tuple(feed)],
        .006,"black-nylon",role="coax-feedline"))
    return m


def outbuilding(name, width, depth):
    barn = name == "barn"
    label = "Barn" if barn else "Woodshop"
    shell = _machine(name, label, "Timber frame with a weatherboard skin and hinged entrance.")
    mid, eaves, clear = width/2, 2.76 if barn else 2.54, 1.76 if barn else 1.15
    face = "cable-band-red" if barn else "studio-oak"
    trim = "white-stucco" if barn else "blackened_steel"
    def box(part, lo, hi, material, role="timber-trim", **extra):
        shell.parts.append(_box(name+"."+part,lo,hi,material,role=role,**extra))
    box("floor",(0,-.16,0),(width,.018,depth),"concrete","shed-floor",garden_zone=name)
    box("back",(0,.018,0),(width,eaves,.1),face,"room-wall")
    for side,x in enumerate((0,width-.1)):
        box(f"end_{side}",(x,.018,.1),(x+.1,eaves,depth),face,"room-wall")
        for index in range(ceil(depth/.29)):
            z=.12+index*.29
            box(f"batten_{side}_{index}",(x-.014,.02,z),(x+.114,eaves,z+.04),face)
    for i,(left,right,h) in enumerate(((0,mid-clear/2,.018),(mid+clear/2,width,.018),
                                        (mid-clear/2,mid+clear/2,2.3))):
        box(f"front_{i}",(left,h,depth-.1),(right,eaves,depth),face,"room-wall")
        for j in range(int((right-left)/.23)):
            x=left+.09+j*.23
            box(f"board_{i}_{j}",(x,h,depth),(x+.037,eaves,depth+.018),face)
    for i,x in enumerate((.07,mid-clear/2-.06,mid+clear/2+.06,width-.07)):
        box(f"post_{i}",(x-.055,.02,depth),(x+.055,eaves,depth+.055),trim)
    box("lintel",(mid-clear/2-.12,2.3,depth),(mid+clear/2+.12,2.42,depth+.055),trim)
    radius=clear/2-.018
    box("door.leaf",(mid-radius,.026,depth),(mid+radius,2.28,depth+.052),face,"door-leaf",
        joint={"type":"revolute","axis":[0,-1,0],"value_deg":0.,"limit_deg":[0.,103.],
               "action":"open","origin_offset":[-radius,0.,0.]})
    for k,y in enumerate((.11,2.16)):
        box(f"door.rail{k}",(mid-radius,y,depth+.053),(mid+radius,y+.082,depth+.08),trim)
        x0,x1=(mid-radius,mid+radius) if k else (mid+radius,mid-radius)
        shell.parts.append(_panel(f"{name}.door.cross{k}",(x0,.18,depth+.08),(x1,2.09,depth+.08),
            (x1,2.2,depth+.08),(x0,.29,depth+.08),trim,role="door-brace",panel_thickness_m=.018))
    box("door.handle",(mid+radius-.14,.95,depth+.056),(mid+radius-.09,1.14,depth+.128),"blackened_steel")
    # Gambrel barn and straight gable shop. Cap each end under the same roof profile.
    half=[(-.23,eaves-.1),(.71,eaves+1.39),(mid,eaves+2.02)] if barn else [(-.23,eaves-.09),(mid,eaves+1.12)]
    profile=half+[(width-x,y) for x,y in reversed(half[:-1])]
    for i,((x,y),(u,v)) in enumerate(zip(profile,profile[1:])):
        shell.parts.append(_panel(f"{name}.roof{i}",(x,y,-.23),(x,y,depth+.29),(u,v,depth+.29),
            (u,v,-.23),"blackened_steel",role="shed-roof",panel_thickness_m=.068))
        for end,z in enumerate((0.,depth)):
            lo,hi=max(.001,x),min(width-.001,u)
            h=lambda a:y+(v-y)*(a-x)/(u-x)
            shell.parts.append(_panel(f"{name}.gable{end}_{i}",(lo,eaves-.13,z),(hi,eaves-.13,z),
                (hi,h(hi),z),(lo,h(lo),z),face,role="gable",panel_thickness_m=.064))
            shell.parts.append(cbin._tube(f"{name}.fascia{end}_{i}",[(x,y,z-.23 if not end else z+.29),
                (u,v,z-.23 if not end else z+.29)],.055,trim,role="barge-board"))
    box("disconnect",(.18,1.12,depth-.58),(.34,1.54,depth-.32),"galvanized-steel",
        "branch-disconnect",outbuilding_service=name)
    if not barn:
        # Each shelf carries three independent rough pine lengths as one pickup.
        # Keep the stock on the right wall clear of the door and design controls.
        for level in range(8):
            y=.16+level*.208
            box(f"cantilever_{level}",(width-.44,y-.035,.12),(width-.105,y,2.52),"galvanized-steel")
            for n in range(3):
                x=width-.433+n*.108
                stock={"construction_stock":{"label":"Raw pine lumber (2.4 m)","material":"raw-pine",
                        "quantity":3,"siblings":[f"woodshop.lumber_{level}_{j}" for j in (1,2)]}} if n==0 else {}
                box(f"lumber_{level}_{n}",(x,y,.12),(x+.10,y+.10,2.52),"pine-framing","raw-lumber",**stock)
        box("bench",(.47,.82,.22),(width-.47,.91,1.12),"studio-oak","room-wall")
        for i,x in enumerate((.58,width-.68)):
            for j,z in enumerate((.32,.97)):
                box(f"leg{i}_{j}",(x,.018,z),(x+.095,.82,z+.095),"studio-oak","room-wall")
        box("projection",(.53,1.04,.11),(width-.53,2.27,.16),"white-stucco","workshop-screen",
            wall_design_screen=True)
        for k,action in enumerate(("frame","clamp","glue","bake")):
            x=mid-.45+.30*k
            box("key_"+action,(x-.09,.91,.89),(x+.09,.94,1.04),"black-nylon","shop-button",shop_action=action)
            import print_labels
            shell.parts.append(print_labels.decal("woodshop.legend_"+action,action.upper(),
                (x-.077,.941,.962),(1,0,0),(0,1,0),.023,ink="pad-white"))
    placements=[Placement("shell",shell,(0,0,0)),Placement("light",shop_light(),(mid,eaves,depth/2))]
    if not barn:
        # The radio rack stands off the left wall between the bench and the disconnect, facing into the shop, its
        # back clear for the wall cords; its coax runs along the floor to the wall, climbs it, passes out under the
        # eaves and runs up the mast beside the shop to a dipole.
        from game_io_parts import pirate_radio_rack

        rack_z=1.70
        rack_x=1.50
        placements.append(Placement("radio_rack",pirate_radio_rack(),(rack_x,.018,rack_z),yaw(pi/2)))
        # Separate dishes on the gable, each with a coax to its wall terminal.
        for kind,dx,fraction,terminal_offset in (("av",-.92,.34,-.22),("data",.92,.70,.22)):
            terminal_z=depth*.61+terminal_offset
            x=mid+dx
            roof_y=eaves+1.12-abs(dx)*1.21/(mid+.23)
            placements.append(Placement(kind+"_dish",satellite_dish(kind,x,depth*fraction,roof_y,terminal_z),(0,0,0)))
        # The metal corner (2026-12-19): the MIG welder on its cart front left, clear of the radio rack and the door;
        # the cold saw against the right wall past the lumber rack, its length stop running toward the door.
        from plant_makers import cold_saw, welder

        placements.append(Placement("welder",welder(),(.85,.018,max(rack_z+1.0,depth-1.25)),yaw(pi/2)))
        placements.append(Placement("cold_saw",cold_saw(),(width-.45,.018,min(2.85,depth-1.55)),yaw(-pi/2)))
        mast_x,top=-.36,eaves+1.75
        shell.parts.append(cbin._tube(f"{name}.radio_mast",[(mast_x,-.05,rack_z),(mast_x,top,rack_z)],.025,
                                      "galvanized-steel",role="antenna-mast"))
        shell.parts.append(cbin._tube(f"{name}.radio_dipole",[(mast_x,top-.08,rack_z-.75),(mast_x,top-.08,rack_z+.75)],
                                      .006,"galvanized-steel",role="antenna-element"))
        box("radio_feedpoint",(mast_x-.03,top-.12,rack_z-.03),(mast_x+.03,top-.04,rack_z+.03),"black-nylon",
            "antenna-insulator")
        shell.parts.append(cbin._tube(f"{name}.radio_coax",[(rack_x-.15,.26,rack_z+.08),(rack_x-.25,.026,rack_z+.08),(.14,.026,rack_z+.08),
                                      (.12,2.20,rack_z+.08),(-.30,2.20,rack_z+.08),
                                      (mast_x+.03,2.30,rack_z),(mast_x+.03,top-.12,rack_z)],.005,"black-nylon",
                                      role="coax-feedline"))
    graph=compose(placements)
    graph.update(identity=name,label=label)
    return AssembledMachine(name,label,"Detached workshop",graph),clear


def workshops(lot,grounds,grade,garden):
    from house_garden import _path
    mid=(grounds[0]+grounds[1])/2
    divider=grounds[2]-1.62
    cross=(lot[2]+divider)/2
    depth=min(5.4,divider-cross-2.9)
    if depth<2.6:
        return ()
    result=[]
    for name,left,width in (("barn",mid-7.25,6.1),("woodshop",mid+1.15,5.1)):
        front=divider-2.1
        building,clear=outbuilding(name,width,depth)
        result.append(Placement(name,building,(left,grade,front-depth)))
        x=left+width/2
        garden.document["gateways"].append(dict(id=name+"_entry",center_xz_m=[x,front],
             from_zone="private_garden",to_zone=name,clear_m=clear-.036,height_m=2.26,
             door_prefix=f"{name}/shell/{name}.door."))
        _path(garden,name+"_walk",[(mid,front+1.18),(x,front+1.18),(x,front)],1.12,"private_garden")
    _path(garden,"workshop_spine",[(mid,cross),(mid,front+1.18)],1.24,"private_garden")
    return result
