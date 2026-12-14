"""Placed Machine Sim lab machines and the shared garage / lab service opening."""
import connector_bin as cbin
from house_parts import room_light
from light_table_parts import _machine
from light_table_scene import Placement, compose
from modular_assembly import AssembledMachine
from room_parts import _box, hung_door
from studio_materials import BRIDGE

PIT_Z=(-.94,1.26)
PIT_HALF_X=1.02


def pit_bounds(garage_width):
    x=garage_width*.60
    return x-PIT_HALF_X,x+PIT_HALF_X,*PIT_Z


def dyno_train(garage_width):
    a,b,c,d=pit_bounds(garage_width)
    m=_machine("garage-dyno","Garage roller dynamometer","Four rollers carried by the framed service aperture.")
    x=(a+b)/2
    for i,dx in enumerate((-.31,.31)):
        for side,z0,z1 in (("left",c+.11,-.19),("right",.39,d-.11)):
            m.parts.append(cbin._lathe(f"garage-dyno.drum_{i}_{side}",(x+dx,-.226,z0),(0,0,1),
                [(0,.17),(0,.225),(z1-z0,.225),(z1-z0,.17),(0,.17)],"steel-plate",role="dyno-roller",
                joint={"type":"revolute","axis":[0,0,1],"action":"spin","origin_offset":[0,0,0]}))
    for side,p,q in (("left",a,x-.57),("middle",x-.05,x+.05),("right",x+.57,b)):
        m.parts.append(_box(f"garage-dyno.apron_{side}",(p,-.08,c),(q,-.009,d),"blackened_steel"))
    return m


def glazed_bay(width,depth,height,*,sectioned=False):
    frame=_machine("dyno-service-bay","Glazed maintenance bay","Partitioned service bay below the garage rollers.")
    for s,x in (("west",0),("east",width)):
        frame.parts.append(_box(f"dyno-service-bay.{s}_glass",(x-.008,0,0),(x+.008,height,depth),
                                "clear-glass",role="room-wall"))
    frame.parts.append(_box("dyno-service-bay.rear_glass",(0,0,-.009),(width,height,.008),
                            "clear-glass",role="room-wall"))
    door_x=(width-1.04)/2
    for name,a,b,y in (("left",0,door_x,0),("right",door_x+1.04,width,0),
                       ("head",door_x,door_x+1.04,2.18)):
        frame.parts.append(_box(f"dyno-service-bay.glass_{name}",(a,y,depth-.009),(b,height,depth+.008),
            "clear-glass",role="room-wall"))
    for x in (0,width):
        for z in (0,depth):
            frame.parts.append(_box(f"dyno-service-bay.post_{x:.2f}_{z:.2f}",(x-.024,0,z-.024),
                                    (x+.024,height,z+.024),"aluminium"))
    frame.parts.append(_box("dyno-service-bay.catch_pan",(.17,.006,.15),(width-.17,.053,depth-.24),
                            "galvanized-steel",role="fluid-collection",home_module="dyno-catch-pan"))
    door=hung_door(open_deg=32 if sectioned else 0)
    door.parts=[p for p in door.parts if ".panel_" not in p.identity]
    door.lines=[line for line in door.lines if ".panel_" not in line.identity]
    for p in door.parts:
        if p.part_role=="door-leaf":
            p.material="clear-glass"
    graph=compose([Placement("frame",frame,(0,0,0)),Placement("door",door,(door_x,0,depth)),
                  Placement("task_light",room_light("dyno-service",power=.39),(width*.50,height,depth*.53))])
    graph.update(automation=False)
    return AssembledMachine(frame.identity,frame.label,frame.note,graph)


def _production_asset(identity,label,graph):
    document=graph.as_document()
    for node in document["nodes"]:
        original=node.get("material")
        if original not in BRIDGE:
            node["production_material"]=original
            node["material"]="stainless-sheet"
        node["home_room"]="clinical_lab"
    document.update(identity=identity,label=label,automation=False)
    return AssembledMachine(identity,label,label,document)


def lab_rack_row(width, front, lab_front):
    """Front-facing rack rail origins along the same service aisle."""
    z = lab_front-3.35 if lab_front >= front+4.0 else front-1.60
    return {name:(width*fraction,z) for name,fraction in (
        ("resident_rack",.15),("compute_rack",.38),("scope_cabinet",.62),("fabricator_rack",.85))}


def lab_equipment(width):
    import battery_pack
    import cabinet_autoclave_production
    import dewar_production
    import ups_parts

    dewar=_production_asset("clinical-dewar","Laboratory dewar",
                dewar_production.build("clinical-dewar",chamber_shape=(4,4,4),cell_size_m=.20))
    autoclave=_production_asset("lab-autoclave","Cabinet autoclave",
                cabinet_autoclave_production.build("lab-autoclave"))
    pack=battery_pack.battery_pack("pack-51-lfp")
    ups=ups_parts.ups("ups-1000-lfp",line_v=0.)
    power=_machine("isolated-lab-power","Rugged isolated lab battery cabinet","Dedicated battery and inverter supply for the lab.")
    power.parts.append(_box("isolated-lab-power.case",(-.34,0,-.36),(.34,.54,.32),
                             "olive-drab-anodise",role="lab-battery-cabinet",home_module="isolated-lab-battery"))
    power.parts.append(_box("isolated-lab-power.bus",(-.12,.54,-.12),(.12,.64,.06),
                             "black_anodize",role="isolated-lab-bus",electrical_isolation="lab-only"))
    tanks=_machine("lab-tank-set","Laboratory gas bottles and transfer pump","Separate stowed process assemblies.")
    for i,x in enumerate((-.18,.18)):
        tanks.parts.append(cbin._lathe(f"lab-tank-set.tank_{i}",(x,.034,0),(0,1,0),[(0,0),(0,.114),
                (.70,.114),(.78,.049),(.85,.049),(.85,0)],"stainless-sheet",role="laboratory-tank"))
    tanks.parts.append(_box("lab-tank-set.hydrogen_pump",(-.30,0,.29),(.30,.29,.68),
                             "galvanized-steel",role="hydrogen-transfer-pump",
                             pump_model="hydrogen-diaphragm",home_module="hydrogen-pump-assembly"))
    return (Placement("dewar",dewar,(1.18,0,-1.10)),
            Placement("autoclave",autoclave,(width-1.16,0,-1.36)),
            Placement("gas_set",tanks,(2.42,0,-1.31)),
            Placement("isolated_power",power,(width-1.12,0,3.33)),
            Placement("lab_battery_pack",pack,(width-1.12,.66,3.34)),
            Placement("lab_isolated_ups",ups,(width-1.12,.79,3.34)))
