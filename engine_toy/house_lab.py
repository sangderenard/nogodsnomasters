"""Placed Machine Sim lab machines and the shared garage / lab service opening."""
import connector_bin as cbin
from house_parts import room_light, service_floor
from light_table_parts import _machine
from light_table_scene import Placement, compose
from modular_assembly import AssembledMachine
from room_parts import _box, hung_door

# The pit and its wheel bed, to published sizes. A Dynojet 424 sits in a pit 4.52 m long and 2.34 m (92 in) across and
# takes wheelbases from 88 to 130 in; a Mustang all-wheel-drive bed takes tyres from 18 in apart, inside, to 88 in,
# outside. The trench is the 0.76 to 0.92 m that an inspection pit is wide between its walls.
PIT_CENTRE=.16             # the car's middle, in the garage's z
PIT_WIDTH=2.34
TRACK=(.457,2.235)         # between the drums' inner ends, and over their outer ends
TRENCH_WIDTH=.80
WHEELBASE=2.60             # the front axle's bed as it stands: a mid-size four-wheel-drive car
WHEELBASE_RANGE=(2.235,3.302)
ROLLER_HALF=.57            # one axle's bed, west and east of the roller pair's centre
EDGE=.014                  # an opening's steel nosing and its gasket (house_parts.concrete_floor)
BAY_BACK=-2.16             # the service bay under the pit: its rear wall
PIT_Z=(PIT_CENTRE-PIT_WIDTH/2,PIT_CENTRE+PIT_WIDTH/2)
TRENCH_Z=(PIT_CENTRE-TRENCH_WIDTH/2,PIT_CENTRE+TRENCH_WIDTH/2)
BAY_FRONT=PIT_Z[1]+.28     # and its glass


def roller_x(garage_width):
    """The rear axle's roller pair: at the door end, so a car's driven axle sits on it with the body over the trench
    (rear-wheel drive drives in forward, front-wheel drive backs in) and its tail clears the closed door."""
    return garage_width-1.18


def pit_bounds(garage_width):
    """The garage floor's openings: the rear axle's roller well at the door end, the front axle's well, as long as its
    bed's travel over the wheelbase range, and the service trench joining them."""
    rear=roller_x(garage_width)
    front=(rear-WHEELBASE_RANGE[1]-ROLLER_HALF-EDGE,rear-WHEELBASE_RANGE[0]+ROLLER_HALF+EDGE)
    if front[0]<.35:
        raise ValueError("The garage is too narrow for the front axle's travel")
    return [(rear-ROLLER_HALF,rear+ROLLER_HALF,*PIT_Z),(front[1],rear-ROLLER_HALF,*TRENCH_Z),(*front,*PIT_Z)]


def pit_extent(pit):
    return (min(r[0] for r in pit),max(r[1] for r in pit),min(r[2] for r in pit),max(r[3] for r in pit))


def dyno_train(garage_width,wheelbase=WHEELBASE,*,depth=None):
    """A four-wheel-drive roller dynamometer: one bed of four rollers under each axle. In each, the drum pair away
    from the car's middle shares one shaft with its own eddy-current absorber between the wheel tracks: Engine Sim's
    dyno_brakes.EddyCurrentBrake, sized for a road car at the wheels. The two are held to one road speed electrically.

    The rear bed is fixed. The front bed rolls on two rails to the car's `wheelbase`; a roll-up steel slat cover on
    each side of it closes the rest of its well at any setting. With the plates round the rollers and the gratings
    over the trench the whole pit is a floor. `depth` is the service bay's floor below the garage's: the rails stand
    on it."""
    from dataclasses import asdict

    from dyno_cell_chip import absorber as absorber_on
    low,high=WHEELBASE_RANGE
    if not low<=wheelbase<=high:
        raise ValueError(f"The front bed reaches wheelbases from {low} to {high} m, not {wheelbase}")
    m=_machine("garage-dyno","Garage 4WD roller dynamometer","A bed of four rollers under each axle, each with its "
               "own eddy-current absorber; the front bed moves to the car's wheelbase.")
    rear=roller_x(garage_width)
    rear_well,trench,front_well=pit_bounds(garage_width)
    inner,outer=TRACK[0]/2,TRACK[1]/2
    z0,z1=PIT_Z[0]+EDGE,PIT_Z[1]-EDGE
    def box(name,lo,hi,material="blackened_steel",**attributes):
        m.parts.append(_box(f"garage-dyno.{name}",lo,hi,material,**attributes))
    for axle,x,braked in (("rear",rear,1),("front",rear-wheelbase,-1)):
        shaft=f"garage-dyno.{axle}_absorber"
        for i,dx in enumerate((.31*braked,-.31*braked)):
            for side,start in (("left",PIT_CENTRE-outer),("right",PIT_CENTRE+inner)):
                m.parts.append(cbin._lathe(f"garage-dyno.{axle}_drum_{i}_{side}",(x+dx,-.226,start),(0,0,1),
                    [(0,.17),(0,.225),(outer-inner,.225),(outer-inner,.17),(0,.17)],"steel-plate",
                    role="dyno-roller",axle=axle,
                    joint={"type":"revolute","axis":[0,0,1],"action":"spin","origin_offset":[0,0,0]},
                    **({"shaft":shaft} if i==0 else {})))
        m.parts.append(cbin._lathe(shaft,(x+.31*braked,-.226,PIT_CENTRE-.20),(0,0,1),
            [(0,0),(0,.20),(.40,.20),(.40,0)],"blackened_steel",role="dyno-absorber",axle=axle,
            absorber={"class":"dyno_brakes.EddyCurrentBrake",**asdict(absorber_on(axle))},
            couples=[f"garage-dyno.{axle}_drum_0_left",f"garage-dyno.{axle}_drum_0_right"],
            joint={"type":"revolute","axis":[0,0,1],"action":"spin","origin_offset":[0,0,0]}))
        # the bed: a bearing plate past each drum end, on two beams across the car
        travel={"wheelbase_m":wheelbase,"wheelbase_range_m":list(WHEELBASE_RANGE),"travel_axis":[1,0,0]} if braked<0 else {}
        for side,sign in (("left",-1),("right",1)):
            p,q=sorted((PIT_CENTRE+sign*(outer+.005),PIT_CENTRE+sign*(outer+.025)))
            box(f"{axle}_bearing_{side}",(x-.54,-.46,p),(x+.54,-.11,q),role="dyno-bed",axle=axle)
        for i,dx in enumerate((-.46,.46)):
            box(f"{axle}_bed_{i}",(x+dx-.04,-.52,PIT_CENTRE-outer-.025),(x+dx+.04,-.46,PIT_CENTRE+outer+.025),
                role="dyno-bed",axle=axle,**travel)
        # plates at floor level round the drums; the middle one's surface is the whole bed's, drums and all
        reach=ROLLER_HALF-(EDGE if braked>0 else .005)
        box(f"{axle}_apron_middle",(x-.05,-.012,z0),(x+.05,-.001,z1),opening_floor="garage",
            walk_half_extent_m=[reach,.0055,(z1-z0)/2])
        for name,a,b in (("west",x-reach,x-.05),("east",x+.05,x+reach)):
            box(f"{axle}_apron_{name}",(a,-.012,PIT_CENTRE-inner+.01),(b,-.001,PIT_CENTRE+inner-.01))
            for side,p,q in (("left",z0,PIT_CENTRE-outer-.01),("right",PIT_CENTRE+outer+.01,z1)):
                box(f"{axle}_apron_{name}_{side}",(a,-.012,p),(b,-.001,q))
    # the front well's covers: hollow slats across the car, deep enough for a wheel at mid-span, each cover reeled up
    # below its end of the well as the bed comes that way; a sheet under the slats keeps the drips off the bay
    front=rear-wheelbase
    for name,a,b,reel in (("west",front_well[0]+EDGE,front-ROLLER_HALF,front_well[0]+.12),
                          ("east",front+ROLLER_HALF,front_well[1]-EDGE,front_well[1]-.12)):
        m.parts.append(cbin._lathe(f"garage-dyno.cover_{name}_reel",(reel,-.72,z0+.05),(0,0,1),
            [(0,0),(0,.10),(z1-z0-.10,.10),(z1-z0-.10,0)],"galvanized-steel",role="pit-cover"))
        if b-a<.01:
            continue
        count=max(1,round((b-a)/.05))
        step=(b-a)/count
        for i in range(count):
            box(f"cover_{name}_{i}",(a+i*step+.001,-.061,z0),(a+(i+1)*step-.001,-.001,z1),"steel-plate",role="pit-cover")
        box(f"cover_{name}_sheet",(a,-.064,z0),(b,-.062,z1),"black-nylon",role="pit-cover",opening_floor="garage",
            walk_half_extent_m=[(b-a)/2,.062,(z1-z0)/2])
    # the trench: two lift-out gratings, bearing bars across it
    a,b=trench[0]+EDGE,trench[1]-EDGE
    c,d=TRENCH_Z[0]+EDGE,TRENCH_Z[1]-EDGE
    half=(b-a)/2
    for i in range(2):
        p,q=a+i*half+.002,a+(i+1)*half-.002
        for side,r,s in (("rear",c,c+.006),("front",d-.006,d)):
            box(f"grating_{i}_{side}",(p,-.041,r),(q,-.001,s),"galvanized-steel",role="pit-cover")
        bars=round((q-p-.005)/.030)
        for k in range(bars+1):
            at=p+k*(q-p-.005)/bars
            box(f"grating_{i}_bar_{k}",(at,-.041,c+.006),(at+.005,-.001,d-.006),"galvanized-steel",role="pit-cover")
        for k in range(1,8):
            at=c+k*(d-c)/8
            box(f"grating_{i}_rod_{k}",(p,-.008,at-.003),(q,-.002,at+.003),"galvanized-steel",role="pit-cover",
                **({"opening_floor":"garage","walk_half_extent_m":[half,.004,(d-c)/2]} if k==4 else {}))
    if depth is not None:
        for side,z in (("left",PIT_CENTRE-.95),("right",PIT_CENTRE+.95)):
            box(f"rail_{side}",(front_well[0]+EDGE,-.60,z-.04),(rear_well[1]-EDGE,-.52,z+.04),"steel-plate",role="dyno-rail")
            for k,x in enumerate((front_well[0]+.28,front_well[1]-.28,rear_well[0]-.06,rear_well[1]-.36)):
                box(f"stand_{side}_{k}",(x-.04,-depth,z-.04),(x+.04,-.60,z+.04),"steel-plate",role="dyno-stand")
    return m


def glazed_bay(width,depth,height,*,sectioned=False,pan=None,furnishings=()):
    """The lab's back office, wall to wall under the garage's service opening: one glass front with its door to the lab.
    The rumpus room's wall, the house's end wall and the lab's rear wall, with the hall door, are its other three sides.
    `pan` is the drip footprint (x0, x1, z0, z1) under the pit, in the bay's frame."""
    frame=_machine("dyno-service-bay","Glazed maintenance bay","Partitioned service bay below the garage rollers.")
    service_floor(frame,"floor",width,0,depth)
    door_x=(width-1.04)/2
    for name,a,b,y in (("left",0,door_x,0),("right",door_x+1.04,width,0),
                       ("head",door_x,door_x+1.04,2.18)):
        frame.parts.append(_box(f"dyno-service-bay.glass_{name}",(a,y,depth-.009),(b,height,depth+.008),
            "clear-glass",role="room-wall"))
    for x in (.024,width-.024):
        frame.parts.append(_box(f"dyno-service-bay.post_{x:.2f}_{depth:.2f}",(x-.024,0,depth-.024),
                                (x+.024,height,depth+.024),"aluminium"))
    a,b,c,d=pan if pan is not None else (.17,width-.17,.15,depth-.24)
    frame.parts.append(_box("dyno-service-bay.catch_pan",(a,.006,c),(b,.040,d),
                            "galvanized-steel",role="fluid-collection",home_module="dyno-catch-pan"))
    door=hung_door(open_deg=32 if sectioned else 0)
    door.parts=[p for p in door.parts if ".panel_" not in p.identity]
    door.lines=[line for line in door.lines if ".panel_" not in line.identity]
    for p in door.parts:
        if p.part_role=="door-leaf":
            p.material="clear-glass"
    graph=compose([Placement("frame",frame,(0,0,0)),Placement("door",door,(door_x,0,depth)),
                  Placement("task_light",room_light("dyno-service",power=.39),(.71,height,depth*.53)),
                  *furnishings])
    graph.update(automation=False, room={"level":"ground","parent":"clinical_lab",
                                        "size_m":[width,height,depth],"back_m":0.,
                                        "contents":["frame","door","task_light",*(p.name for p in furnishings)]})
    return AssembledMachine(frame.identity,frame.label,frame.note,graph)


def lab_rack_row(width, front, lab_front):
    """Front-facing rack rail origins along the same service aisle."""
    z = lab_front-3.35 if lab_front >= front+4.0 else front-1.60
    return {name:(width*fraction,z) for name,fraction in (
        ("resident_rack",.15),("compute_rack",.38),("scope_cabinet",.62),("fabricator_rack",.85))}


def lab_equipment(width):
    # The dewar, the gas bottles and the autoclave stood unconnected where the service bay now reaches the
    # back wall; they are gone. The isolated battery cabinet, its pack and UPS stay at the lab's front.
    import battery_pack
    import ups_parts

    pack=battery_pack.battery_pack("pack-51-lfp")
    ups=ups_parts.ups("ups-1000-lfp",line_v=0.)
    power=_machine("isolated-lab-power","Rugged isolated lab battery cabinet","Dedicated battery and inverter supply for the lab.")
    power.parts.append(_box("isolated-lab-power.case",(-.34,0,-.36),(.34,.54,.32),
                             "olive-drab-anodise",role="lab-battery-cabinet",home_module="isolated-lab-battery"))
    power.parts.append(_box("isolated-lab-power.bus",(-.12,.54,-.12),(.12,.64,.06),
                             "black_anodize",role="isolated-lab-bus",electrical_isolation="lab-only"))
    return (Placement("isolated_power",power,(width-1.12,0,3.33)),
            Placement("lab_battery_pack",pack,(width-1.12,.66,3.34)),
            Placement("lab_isolated_ups",ups,(width-1.12,.79,3.34)))
