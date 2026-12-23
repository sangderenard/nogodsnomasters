"""Placed Machine Sim lab machines and the shared garage / lab service opening."""
import connector_bin as cbin
from house_parts import room_light, service_floor
from light_table_parts import _machine
from light_table_scene import Placement, compose
from modular_assembly import AssembledMachine
from room_parts import _box, hung_door

PIT_Z=(-.94,1.26)          # the roller well, across the car
TRENCH_Z=(-.24,.56)        # the open service trench, between the wheel tracks
WHEELBASE=2.60             # rear axle to front axle, a mid-size four-wheel-drive car
ROLLER_HALF=(.57,.62)      # the well, west and east of the roller pair's centre


def roller_x(garage_width):
    """The roller pair's centre: at the door end, so a car's driven axle sits on it with the body over the trench
    (rear-wheel drive drives in forward, front-wheel drive backs in)."""
    return garage_width*.75


def pit_bounds(garage_width):
    """The garage floor's openings: the rear axle's roller well at the door end, the front axle's well a wheelbase west
    of it, and the open service trench joining them."""
    rear=roller_x(garage_width)
    front=rear-WHEELBASE
    if front-ROLLER_HALF[0]<.6:
        raise ValueError("The garage is too narrow for both axles' roller wells")
    return [(rear-ROLLER_HALF[0],rear+ROLLER_HALF[1],*PIT_Z),(front+ROLLER_HALF[1],rear-ROLLER_HALF[0],*TRENCH_Z),
            (front-ROLLER_HALF[0],front+ROLLER_HALF[1],*PIT_Z)]


def pit_extent(pit):
    return (min(r[0] for r in pit),max(r[1] for r in pit),min(r[2] for r in pit),max(r[3] for r in pit))


def dyno_train(garage_width):
    """A four-wheel-drive roller dynamometer: one cradle of four rollers under each axle. In each, the drum pair away
    from the car's middle shares one shaft with its own eddy-current absorber between the wheel tracks: Engine Sim's
    dyno_brakes.EddyCurrentBrake, sized for a road car at the wheels. The two are held to one road speed electrically."""
    from dataclasses import asdict

    from dyno_brakes import EddyCurrentBrake
    m=_machine("garage-dyno","Garage 4WD roller dynamometer","A cradle of four rollers under each axle, each with its "
               "own eddy-current absorber, over the service trench.")
    rear=roller_x(garage_width)
    wells=pit_bounds(garage_width)
    for axle,x,well,braked in (("rear",rear,wells[0],1),("front",rear-WHEELBASE,wells[2],-1)):
        a,b,c,d=well
        absorber=EddyCurrentBrake(identity=f"chassis-dyno-eddy-current-{axle}",peak_torque_nm=3000.,critical_rpm=1200.)
        shaft=f"garage-dyno.{axle}_absorber"
        for i,dx in enumerate((.31*braked,-.31*braked)):
            for side,z0,z1 in (("left",c+.11,-.19),("right",.39,d-.11)):
                m.parts.append(cbin._lathe(f"garage-dyno.{axle}_drum_{i}_{side}",(x+dx,-.226,z0),(0,0,1),
                    [(0,.17),(0,.225),(z1-z0,.225),(z1-z0,.17),(0,.17)],"steel-plate",role="dyno-roller",axle=axle,
                    joint={"type":"revolute","axis":[0,0,1],"action":"spin","origin_offset":[0,0,0]},
                    **({"shaft":shaft} if i==0 else {})))
        m.parts.append(cbin._lathe(shaft,(x+.31*braked,-.226,-.18),(0,0,1),
            [(0,0),(0,.20),(.56,.20),(.56,0)],"blackened_steel",role="dyno-absorber",axle=axle,
            absorber={"class":"dyno_brakes.EddyCurrentBrake",**asdict(absorber)},
            couples=[f"garage-dyno.{axle}_drum_0_left",f"garage-dyno.{axle}_drum_0_right"],
            joint={"type":"revolute","axis":[0,0,1],"action":"spin","origin_offset":[0,0,0]}))
        for side,p,q in (("middle",x-.05,x+.05),("east",x+.57,b)):
            m.parts.append(_box(f"garage-dyno.{axle}_apron_{side}",(p,-.08,c),(q,-.009,d),"blackened_steel"))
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
                  Placement("task_light",room_light("dyno-service",power=.39),(width*.50,height,depth*.53)),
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
