"""Machine Sim house utility modules and their placed connections."""
import math
from dataclasses import asdict

import numpy as np

import connector_bin as cbin
import pcb
from light_table_parts import _machine, _port
from light_table_scene import Placement, compose, yaw
from in_wall_parts import CONDUCTORS, nm_b_cable, recessed_box
from house_trenches import RIDGE_TRAY_Y, floor_service_route, ridge_datum
from power_room_parts import GENERATOR_ENGINE, utility_meter
from pvc_parts import pipe_route
from room_parts import _box
from rest_chip import ROUTE_ORDER
from solar import ChargeController, SolarArray, SolarPanel


FLOOR_DRAIN_XZ=(-1.36,.65)
DRAIN_STACK_XZ=(-1.58,.015)
FLOOR_EXTRACT_XZ=(-1.24,.015)
ENGINE_STACK_XZ=(-.47,.015)
HUB_STACKS=(DRAIN_STACK_XZ,FLOOR_EXTRACT_XZ,ENGINE_STACK_XZ)
FUEL_STORAGE_XZ=(.60,-.64)
LOT_REAR=-7.30
PV_SIZE=(1.04,1.64)


def _box_module(key,label,at,half,material,role,**fields):
    at,half=np.asarray(at),np.asarray(half)
    return _box(f"{key}.body",at-half,at+half,material,role=role,service_label=label,**fields)


def _routed_pvc(machine,key,waypoints,diameter,finish):
    pipes,path=pipe_route(f"{machine.identity}.{key}",waypoints,bore_m=diameter,
                          wall_m=.003,bend_radius_m=max(.075,diameter),finish=finish,circuit=key)
    machine.parts.extend(pipes)
    return math.fsum(math.dist(a,b) for a,b in zip(path,path[1:]))


def _waterwork(grade,eave,eave_z,bath_origin,garden_meter=None,beds=(),pond=None,reuse=None):
    """Keep wastewater, atmospheric vent, rainwater and the city supply independent."""
    key="water-service"
    machine=_machine(key,"House water services","Floor drain, sanitary vent and separate rain and supply networks.")
    dx,dz=FLOOR_DRAIN_XZ
    vx,vz=DRAIN_STACK_XZ
    drain=(dx,0,dz)
    sewer=(-3.25,-.68,.91)
    vent=(vx,grade+.36,vz)
    branch=(vx,-.22,vz)
    cistern=(14.70,1.16,.87)
    gutter=(2.10,eave,eave_z)
    overflow=(14.70,.30,-2.46)
    utility=(-3.72,-.42,0)
    supply=(18.35,grade+.51,.24)
    sink_at=(11.83,.85,.42)
    sink_supply=(sink_at[0],1.01,.18)
    drain_body=cbin._lathe(f"{key}.drain",drain,(0,1,0),
                          [(0,.043),(0,.073),(.008,.073),(.008,.043),(0,.043)],
                          "galvanized-steel",role="floor-drain",fluid="water",fluid_volume_l=.6)
    for i in range(-3,4):
        x=dx+i*.012
        # the strainer is walked on as one, over the slab's whole opening: its middle bar bears for all of them
        machine.parts.append(_box(f"{key}.grate_{i}",(x-.002,.003,dz-.039),(x+.002,.008,dz+.039),
                                  "blackened_steel",role="drain-grate",
                                  **({"opening_floor":"generator","walk_half_extent_m":[.044,.0025,.044]} if i==0 else {})))
    vent_body=cbin._lathe(f"{key}.vent_terminal",vent,(0,1,0),
                         [(0,.0381),(0,.046),(.028,.046),(.028,.0381),(0,.0381)],
                         "pvc-pipe-white",role="atmospheric-vent",fluid="air",pressure_pa=101325,
                         fluid_boundary="atmosphere")
    # The cabinet is a nonpotable vessel with a distinct inlet and overflow.
    tank=_box_module(key,"Rainwater cistern",(cistern[0],.57,cistern[2]),(.40,.57,.44),"pvc-pipe-blue",
                     "rainwater-cistern",fluid="water",fluid_volume_l=320.,home_module="rainwater-cistern",
                     home_room="laundry")
    collection=_box_module("roof-gutter","Roof gutter",(7.9,eave+.045,gutter[2]),
                           (5.80,.018,.062),"galvanized-steel","rainwater-catchment",
                           fluid="water",fluid_volume_l=4.,home_module="roof-gutter")
    for wall,z in (("front",gutter[2]-.064),("rear",gutter[2]+.064)):
        machine.parts.append(_box(f"{key}.gutter_{wall}",(2.10,eave+.043,z-.009),(13.70,eave+.102,z+.009),
                                  "galvanized-steel",role="gutter-edge"))
    machine.parts.extend((drain_body,vent_body,tank,collection))
    sink=_box_module("laundry-sink","Industrial laundry sink",sink_at,(.38,.026,.28),
                     "stainless-sheet","utility-sink",home_module="industrial-laundry-sink",
                     home_room="laundry",fluid="water",fluid_volume_l=20.)
    machine.parts.append(sink)
    sx,sy,sz=sink_at
    for i,x in enumerate((sx-.35,sx+.35)):
        machine.parts.append(_box(f"laundry-sink.side_{i}",(x-.021,sy,sz-.29),(x+.021,sy+.175,sz+.29),
                                  "stainless-sheet"))
        for j,z in enumerate((sz-.246,sz+.246)):
            machine.parts.append(_box(f"laundry-sink.leg_{i}_{j}",(x-.019,0,z-.019),(x+.019,sy,z+.019),
                                      "galvanized-steel"))
    for i,z in enumerate((sz-.275,sz+.275)):
        machine.parts.append(_box(f"laundry-sink.end_{i}",(sx-.37,sy,z-.018),(sx+.37,sy+.175,z+.018),
                                  "stainless-sheet"))
    machine.parts.append(cbin._tube("laundry-sink.faucet",[(sx,1.01,sz-.19),(sx,1.18,sz-.19),
                         (sx,1.22,sz-.10),(sx,1.20,sz+.035)],.015,"nickel-plate",role="faucet"))
    boundary_nodes=(
        ("sanitary_boundary",sewer,"sanitary-sewer","water"),("trap_air",branch,"trap-air","air"),
        ("rain_overflow",overflow,"stormwater-outfall","water"),("city_water",utility,"potable-source","water"),
        ("house_supply",supply,"potable-distribution","water"),
        ("laundry_supply",sink_supply,"potable-distribution","water"),
    )
    for identity,at,role,fluid in boundary_nodes:
        a=np.asarray(at)
        node=_box(f"{key}.{identity}",a-.035,a+.035,"galvanized-steel",role=role,fluid=fluid,
                  fluid_volume_l=1.,render_primitive=role in {"potable-source","potable-distribution"})
        if identity=="trap_air":
            node.attributes["vents"]=drain_body.identity
        machine.parts.append(node)
    _port(drain_body,"waste","wastewater",drain,(0,-1,0),.036,role="floor-waste")
    _port(tank,"rain","rainwater",cistern,(0,1,0),.022,role="cistern-inlet")
    tank_overflow=(cistern[0],.94,cistern[2]-.44)
    _port(tank,"overflow","rainwater",tank_overflow,(0,0,-1),.022,role="cistern-overflow")
    routes=(
        ("floor_waste",drain_body.identity,f"{key}.sanitary_boundary",
         [drain,(dx,-.32,dz),(sewer[0],-.32,dz),sewer],.0762,"blackwater","condensate-line","water"),
        ("laundry_waste",sink.identity,f"{key}.sanitary_boundary",
         [sink_at,(sx,-.32,sz),(sx,-.32,sewer[2]),sewer],.044,"blackwater","condensate-line","water"),
        ("sanitary_vent",f"{key}.trap_air",vent_body.identity,
         [branch,vent],.0762,"white","low-pressure-air-line","air"),
        ("roof_rain",collection.identity,tank.identity,
         [gutter,(gutter[0],grade-.45,gutter[2]),(cistern[0],grade-.45,gutter[2]),
          (cistern[0],grade-.45,cistern[2]),cistern],
         .0762,"greywater","condensate-line","water"),
        ("rain_overflow",tank.identity,f"{key}.rain_overflow",
         [tank_overflow,(cistern[0],.94,-.26),(overflow[0],overflow[1],-.26),overflow],
         .044,"greywater","condensate-line","water"),
        ("potable_supply",f"{key}.city_water",f"{key}.house_supply",
         [utility,(-.50,-.42,0),(-.50,grade-.082,0),(supply[0],grade-.082,0),
          (supply[0],grade-.082,supply[2]),supply],.026,"white","condensate-line","water"),
        ("laundry_feed",f"{key}.city_water",f"{key}.laundry_supply",
         [utility,(utility[0],-.56,0),(sink_at[0],-.56,0),(sink_at[0],-.56,.18),
          sink_supply],.022,"white","condensate-line","water"),
    )
    if bath_origin is not None:
        bx,by,bz=bath_origin
        feed=(bx+.36,by+.72,bz+.18)
        waste=(bx+.49,by+.07,bz+.34)
        for identifier,point in (("bath_feed",feed),("bath_waste",waste)):
            machine.parts.append(_box_module(identifier,"En-suite plumbing connection",point,
                                 (.023,.023,.023),"galvanized-steel","bath-service-port",home_room="master_bath"))
        routes+=(
            ("bath_feed",f"{key}.house_supply","bath_feed.body",
             [supply,(supply[0],grade-.18,supply[2]),(bx+.36,grade-.18,supply[2]),
              (bx+.36,grade-.18,feed[2]),feed],.022,"white","condensate-line","water"),
            ("bath_waste","bath_waste.body",f"{key}.sanitary_boundary",
             [waste,(waste[0],by-.12,waste[2]),(waste[0],by-.12,bz-.06),
              (waste[0],-.51,bz-.06),(sewer[0],-.56,bz-.06),sewer],
             .044,"blackwater","condensate-line","water"),
        )
    garden_circuit="garden-irrigation"
    outlets=[]
    if garden_meter is not None:
        inlet, outlet = (p["position"] for p in garden_meter["ports"])
        buried = grade-.24
        routes += (("irrigation_meter_feed",f"{key}.house_supply",garden_meter["identity"],
                    [supply,(supply[0],buried,supply[2]),(inlet[0],buried,supply[2]),
                     (inlet[0],buried,inlet[2]),inlet],
                    .016,"white","pressure-rated-hydraulic-line","water"),)
        outlet_end = (outlet[0]+.16, outlet[1], outlet[2])
        manifold=(outlet_end[0],grade-.46,outlet_end[2])
        header=_box_module("irrigation-header","Irrigation manifold",manifold,(.09,.04,.06),
                           "galvanized-steel","irrigation-manifold",fluid="water",fluid_volume_l=.29)
        machine.parts.append(header)
        trunk=[outlet,outlet_end,manifold]
        distance=_routed_pvc(machine,"irrigation_meter_outlet",trunk,.016,"white")
        outlets.append((garden_meter["identity"],f"water/{header.identity}","trunk",distance,.008))
        for number in sorted({node["irrigation_zone"] for node in beds}):
            mean=np.mean([node["reference_position"] for node in beds if node["irrigation_zone"]==number],axis=0)
            point=(float(mean[0]+.37),grade+.015,float(mean[2]-.37))
            head=cbin._lathe(f"irrigation-header.sprinkler_{number}",point,(0,1,0),
                            [(0,0),(0,.024),(.034,.024),(.044,.014),(.044,0)],
                            "black-nylon",role="garden-sprinkler", garden_bed=number,fluid="water",
                            fluid_volume_l=.01)
            _port(head,"jet","water",point,(0,1,0),.002,role="sprinkler-discharge")
            machine.parts.append(head)
            distance=abs(point[0]-manifold[0])+abs(point[2]-manifold[2])+point[1]-manifold[1]
            outlets.append((f"water/{header.identity}",f"water/{head.identity}",f"bed_{number}",distance,.004))
    if pond is not None:
        valve,nozzle,fill,outlet=pond
        a=valve["reference_position"]
        b=nozzle["reference_position"]
        buried=grade-.59
        routes+=(
            ("pond_city_feed",f"{key}.city_water",valve["identity"],
             [utility,(utility[0],buried,utility[2]),(a[0],buried,utility[2]),(a[0],buried,a[2]),a],
             .016,"white","pressure-rated-hydraulic-line","water"),
            ("pond_nozzle_feed",valve["identity"],nozzle["identity"],
             [a,(a[0],buried,a[2]),(b[0],buried,a[2]),(b[0],buried,b[2]),b],
             .016,"white","pressure-rated-hydraulic-line","water"),
        )
        if fill and outlet:
            u=fill["reference_position"]
            v=outlet["reference_position"]
            branch=grade-.38
            routes+=(
                ("pond_fill_feed",valve["identity"],fill["identity"],
                 [a,(a[0],branch,a[2]),(a[0]-.28,branch,a[2]),
                  (a[0]-.28,branch,u[2]),(u[0],branch,u[2]),u],
                 .012,"white","pressure-rated-hydraulic-line","water"),
                ("pond_fill_outlet",fill["identity"],outlet["identity"],
                 [u,(u[0],u[1],v[2]),(v[0],u[1],v[2]),v],
                 .010,"white","pressure-rated-hydraulic-line","water"),
            )
    if garden_meter and reuse:
        pickup,pump=reuse
        intake=pickup["ports"][0]["position"]
        inlet,outlet=(next(port for port in pump["ports"] if port["port_role"]==role)
                      for role in ("pump-suction","pump-discharge"))
        pump_in,pump_out=inlet["position"],outlet["position"]
        meter_at=garden_meter["reference_position"]
        riser=(meter_at[0]-.63,grade+.44,meter_at[2]+.62)
        cap=cbin._lathe(f"{key}.pond_irrigation_stub",riser,(0,1,0),
                        [(-.042,.031),(-.042,.040),(.030,.040),(.035,.030),(.035,0)],
                        "pvc-pipe-blue",role="pond-irrigation-stub",fluid="water",capped=True,bore_m=.0508)
        _port(cap,"stub","water",riser,(0,1,0),.0254,role="capped-discharge")
        machine.parts.append(cap)
        suction_depth=grade-.66
        discharge_depth=grade-.78
        inlet_drop=pump_in[0]+.20*inlet["direction"][0]
        outlet_drop=pump_out[0]+.20*outlet["direction"][0]
        routes+=(
            ("pond_reuse_pickup",pickup["identity"],pump["identity"],
             [intake,(intake[0],suction_depth,intake[2]),(inlet_drop,suction_depth,intake[2]),
              (inlet_drop,suction_depth,pump_in[2]),(inlet_drop,pump_in[1],pump_in[2]),pump_in],
             .0508,"greywater","pressure-rated-hydraulic-line","water"),
            ("pond_reuse_riser",pump["identity"],cap.identity,
             [pump_out,(outlet_drop,pump_out[1],pump_out[2]),(outlet_drop,discharge_depth,pump_out[2]),
              (outlet_drop,discharge_depth,riser[2]),(riser[0],discharge_depth,riser[2]),riser],
             .0508,"greywater","pressure-rated-hydraulic-line","water"),
        )
    links=[]
    for name,a,b,route,bore,finish,kind,fluid in routes:
        distance=_routed_pvc(machine,name,route,bore,finish)
        circuit={"roof_rain":"rainwater","rain_overflow":"rainwater","laundry_waste":"floor_waste",
                 "laundry_feed":"potable_supply","bath_feed":"potable_supply","bath_waste":"floor_waste"}.get(name,name)
        if name=="irrigation_meter_feed":
            target=b
            circuit=garden_circuit
        elif name.startswith("pond_reuse_"):
            target=b if name=="pond_reuse_pickup" else f"water/{b}"
            circuit="pond-irrigation-reuse"
        elif name.startswith("pond_"):
            target=b
            circuit="pond-city-water"
        else:
            target=f"water/{b}"
        source=a if name in {"pond_nozzle_feed","pond_fill_feed","pond_fill_outlet",
                             "pond_reuse_pickup","pond_reuse_riser"} else f"water/{a}"
        links.append({"identity":f"water/{name}","a":source,"b":target,
                      "constraint":kind,"circuit_identity":circuit,"radius":bore/2,"in_view":False,
                      "fluid_route_class":"rigid-orthogonal","route_length_m":distance,
                      "wall_thickness_m":.003,"fluid":fluid,"material":"pvc-pipe-white"})
    links.extend({"identity":f"water/irrigation_{name}","a":a,"b":b,"constraint":"pressure-rated-hydraulic-line",
                  "circuit_identity":garden_circuit,"radius":radius,"in_view":False,
                  "fluid_route_class":"rigid-orthogonal","route_length_m":distance,"wall_thickness_m":.002,
                  "fluid":"water","material":"pvc-pipe-white"}
                 for a,b,name,distance,radius in outlets)
    return machine,links


def _generator_extracts(document,grade):
    """Two distinct Machine Sim pickups, both grounded in the scene geometry."""
    from engine_bay import _engine_mesh

    key="generator-extract"
    machine=_machine(key,"Generator-room extraction","Fitted engine pickup and low room-air intake.")
    bay=next(n for n in document["nodes"] if n["identity"]=="generator/contents/generator/generator.engine")
    vertices=next(v for name,v,_,_ in _engine_mesh(GENERATOR_ENGINE) if name.endswith("catalytic_converter"))
    face=vertices[np.isclose(vertices[:,0],vertices[:,0].max())]
    tip=(face.max(axis=0)+face.min(axis=0))*.5
    origin=np.asarray(bay["reference_position"],float)+tip
    axis=np.array((1.,0.,0.))
    seat=origin+axis*.065
    machine.parts.extend((
        cbin._lathe(f"{key}.outlet_stub",origin,axis,
                    [(0,.016),(0,.021),(.065,.021),(.065,.016),(0,.016)],
                    "blackened_steel",role="engine-exhaust-stub"),
        cbin._lathe(f"{key}.engine_coupling",seat-axis*.018,axis,
                    [(0,.021),(0,.029),(.046,.029),(.046,.021),(0,.021)],
                    "galvanized-steel",role="fitted-exhaust-coupling",home_module="fitted-exhaust-pickup",
                    connected_engine=bay["identity"],exhaust_origin_m=origin.tolist()),
    ))
    dx,dz=FLOOR_DRAIN_XZ
    intake=(dx+.18,.011,dz-.16)
    ix,iy,iz=intake
    plate=_box(f"{key}.floor_pickup",(ix-.083,.002,iz-.067),(ix+.083,.009,iz+.067),
               "blackened_steel",role="floor-level-air-pickup",home_module="floor-exhaust-pickup",
               fluid="air",fluid_volume_l=1.1)
    machine.parts.append(plate)
    _port(plate,"air","room-air",intake,(0,1,0),.038,role="low-exhaust-inlet")
    for k in range(-3,4):
        x=ix+k*.020
        machine.parts.append(_box(f"{key}.floor_louver_{k}",(x-.004,.009,iz-.061),
                                  (x+.004,.013,iz+.061),"galvanized-steel"))
    fx,fz=FLOOR_EXTRACT_XZ
    ex,ez=ENGINE_STACK_XZ
    engine_out=(ex,grade+.42,ez)
    floor_out=(fx,grade+.34,fz)
    paths=(
        ("engine_exhaust",f"{key}.engine_coupling",
         [seat,seat+axis*.09,(ex,seat[1],seat[2]),(ex,seat[1],.30),
          (ex,seat[1]+.15,ez),engine_out],"exhaust-flow-path",.026),
        ("floor_extract",plate.identity,
         [intake,(ix,-.13,iz),(fx,-.13,iz),(fx,-.13,.17),(fx,.05,fz),floor_out],
         "low-pressure-air-line",.0381),
    )
    links=[]
    for name,source,route,kind,radius in paths:
        machine.parts.append(cbin._tube(f"{key}.{name}",route,radius+.004,"galvanized-steel",
                             role="exhaust-duct",sweep_inner_radius_m=radius))
        x,y,z=route[-1]
        terminal=cbin._lathe(f"{key}.{name}_outlet",(x,y,z),(0,1,0),
                            [(0,radius),(0,radius+.009),(.03,radius+.009),(.03,radius),(0,radius)],
                            "galvanized-steel",role="exhaust-discharge",fluid="air",pressure_pa=101325,
                            fluid_boundary="atmosphere")
        machine.parts.append(terminal)
        links.append({"identity":f"air/{name}","a":f"extract/{source}","b":f"extract/{terminal.identity}",
                      "constraint":kind,"circuit_identity":name,"radius":radius,"in_view":False,
                      "route_length_m":math.fsum(math.dist(a,b) for a,b in zip(route,route[1:])),
                      "wall_thickness_m":.004,"fluid":"air","material":"galvanized-steel"})
    return machine,links


def _tracker_normal(pitch,travel,sun):
    target=math.atan2(sun[2],sun[1]) if sun[1]>0 else pitch
    angle=pitch+max(-travel,min(travel,target-pitch))
    return np.array((0.,math.cos(angle),math.sin(angle)))


def _solar_angles(normal):
    return {"tilt_deg":math.degrees(math.acos(normal[1])),
            "azimuth_deg":math.degrees(math.atan2(normal[0],-normal[2]))%360}


def _solar_roof(document,stage):
    from garden_services import roof_weather_station

    roofs={n["identity"]:n for n in document["nodes"] if n["identity"].startswith("bedrooms_roof/")}
    sun=-np.asarray(document["outdoor_sun"]["direction"],float)
    width,depth=PV_SIZE
    travel=math.radians(stage["solar_travel_deg"])
    machine=_machine("roof-solar","Roof photovoltaic array","One tracking bank on each upper roof slope.")
    geometry=[]
    for side in ("front","rear"):
        roof=roofs[f"bedrooms_roof/gable-roof.{side}_deck"]
        x,n,_=np.asarray(roof["box_axes"])
        n=n if n[1]>0 else -n
        pitch=math.atan2(n[2],n[1])
        normal=_tracker_normal(pitch,travel,sun)
        tangent=np.cross(x,normal)
        center=np.asarray(roof["reference_position"])
        lift=.09+math.sin(travel)*depth/2
        for i in range(4):
            foot=center+x*((i-1.5)*(width+.10))
            at=foot+n*lift
            identity=f"roof-solar.module_{len(geometry)+1}"
            model=SolarPanel(identity,area_m2=width*depth,system_voltage_v=stage["nominal_bank_v"],
                             **_solar_angles(normal))
            machine.parts.append(cbin._box(identity,at,(width/2,.019,depth/2),(x,normal,tangent),
                "black_anodize",role="pv-module",home_module="roof-pv-panel",pv_panel=vars(model),
                pv_tracker={"slope":side,"roof_pitch_rad":pitch,"travel_rad":travel},
                joint={"type":"revolute","axis":x.tolist(),"limit_deg":[-stage["solar_travel_deg"],
                stage["solar_travel_deg"]],"value_deg":math.degrees(math.atan2(normal[2],normal[1])-pitch),
                "action":"track_sun","origin_offset":[0.,0.,0.]}))
            geometry.append(at)
            for k in (-1,0,1):
                machine.parts.append(cbin._box(f"{identity}.cells_{k}",at+normal*.020+x*k*width/3,
                    (width/6-.004,.003,depth/2-.022),(x,normal,tangent),"pv-cell-blue",role="pv-cell-surface"))
            for j,dx in enumerate((-.33,.33)):
                base=foot+x*dx+n*.036
                bearing=at+x*dx
                machine.parts.append(cbin._tube(f"{identity}.pivot_stand_{j}",[base,bearing],.024,"aluminium",
                                                 role="pv-pivot-stand"))
                machine.parts.append(cbin._tube(f"{identity}.pivot_pin_{j}",[bearing-x*.060,bearing+x*.060],.022,
                                                 "galvanized-steel",role="pv-pivot-bearing"))
    box_at=geometry[0]-np.array([.65,.08,0])
    combiner=_box_module("pv-combiner","PV combiner",box_at,(.105,.064,.083),"galvanized-steel","pv-combiner")
    machine.parts.append(combiner)
    for i,at in enumerate(geometry):
        machine.parts.append(cbin._tube(f"roof-solar.string_{i}",
                             [at+[0,-.025,0],at+[0,-.06,.22],box_at+[0,0,.22],box_at],
                             .006,"black-nylon",role="pv-string-lead"))
    station=roof_weather_station(roofs["bedrooms_roof/gable-roof.rear_deck"],stage["grade_m"])
    machine.parts.extend(station.parts)
    return machine,box_at


def available_solar_inputs(document, *, sun_elevation_deg, sun_azimuth_deg, ambient_c=25., cloud_cover=0.,
                           bank_v=51.2):
    """Input row for the existing power-chain law, using the installed solar modules."""
    controller=document["home_utilities"]["pv_controller"]
    az,el=map(math.radians,(sun_azimuth_deg,sun_elevation_deg))
    sun=(math.cos(el)*math.sin(az),math.sin(el),-math.cos(el)*math.cos(az))
    panels=[]
    for node in document["nodes"]:
        if "pv_panel" in node:
            model=dict(node["pv_panel"])
            tracking=node.get("pv_tracker")
            if tracking:
                model.update(_solar_angles(_tracker_normal(tracking["roof_pitch_rad"],tracking["travel_rad"],sun)))
            panels.append(SolarPanel(**model))
    array=SolarArray(panels=panels,controller=ChargeController(**controller))
    power=array.output(sun_elevation_deg=sun_elevation_deg,sun_azimuth_deg=sun_azimuth_deg,
                       ambient_c=ambient_c,cloud_cover=cloud_cover,battery_v=bank_v)
    return {"pv_available_a":power["delivered_w"]/max(bank_v,1.),"pv_delivered_w":power["delivered_w"]}


#: the bedroom floor's rooms with a cable each, by its place in the chase
UPPER_ROOMS=("bedroom_west","bedroom_east","master_bedroom","master_bath")
#: the wall between kitchen and living room, and the one that stands on it between the hall and the master bedroom
CHASE_WALLS=("kitchen_living_portal/frame/stud-wall.","master_entry/frame/stud-wall.")


def riser_chase(document):
    """The widest stud bay that runs through both CHASE_WALLS, clear of their doorways: (x, z from, z to)."""
    open_z,middle=[(-math.inf,math.inf)],[]
    for wall in CHASE_WALLS:
        studs,skin=[],[]
        for node in document["nodes"]:
            if not node["identity"].startswith(wall) or "body_half_extent_m" not in node:
                continue
            at=np.asarray(node["reference_position"],float)
            half=np.abs(np.asarray(node.get("box_axes",np.eye(3)),float)).T@np.asarray(node["body_half_extent_m"],float)
            if half[1]<1.:
                continue
            (skin if ".skin_1_" in node["identity"] else studs if ".skin_" not in node["identity"] else []).append(
                (at[2]-half[2],at[2]+half[2]))
            if ".skin_" not in node["identity"]:
                middle.append(at[0])
        gaps=[]
        for low,high in skin:                    # a doorway has no skin
            edges=[low,*sorted(z for lo,hi in studs for z in (lo,hi) if low<z<high),high]
            gaps+=[(a,b) for a,b in zip(edges,edges[1:]) if not any(lo<(a+b)/2<hi for lo,hi in studs)]
        open_z=[(max(a,c),min(b,d)) for a,b in open_z for c,d in gaps if min(b,d)>max(a,c)]
    if not open_z or max(b-a for a,b in open_z)<.2:
        raise ValueError("No stud bay runs from the crawl space to the attic")
    low,high=max(open_z,key=lambda bay:bay[1]-bay[0])
    return float(np.mean(middle)),low,high


def upper_route(chase,slot,start,crawl_y,x,wall_z,floor_y,ceiling):
    """A cable from under the ground floor to a bedroom wall: up the chase, over the ceilings, down inside that wall.
    `slot` is its own place in the chase, `ceiling` the bedrooms' height."""
    cx,low,high=chase
    cz=low+.04+slot*min(.04,(high-low-.08)/6)
    attic=floor_y+ceiling+.17+slot*.007
    return [(cx,crawl_y,start[2]),(cx,crawl_y,cz),(cx,attic,cz),(x,attic,cz),(x,attic,wall_z+.40),
            (x,floor_y+ceiling+.03,wall_z)]


def _branch_outlets(document,grade,panels,breakers):
    rooms=document["rooms"]
    outlet_rooms=("photo_studio","dark_studio","kitchen","living_room","bedroom_west",
                  "bedroom_east","master_bedroom","garage","office","vestibule","master_bath","clinical_lab",
                  "exterior")
    chase=riser_chase(document) if any(room in rooms for room in UPPER_ROOMS) else None
    placements,connections=[],[]
    for index,name in enumerate(outlet_rooms):
        if name not in rooms and name!="exterior":
            continue
        if name=="exterior":
            x,_,z=panels["studio-panel"]
            y=grade
            xyz=np.array((x-.13,grade+.52,z+.71))
            turn=yaw(-math.pi/2)
        elif name=="photo_studio":
            x,y,_=rooms[name]["at_m"]
            xyz=np.array((x,y+.46,.90))
            turn=yaw(math.pi/2)
        else:
            x,y,z=rooms[name]["at_m"]
            width=rooms[name]["size_m"][0]
            wall_z={"kitchen":-1.28,"bedroom_east":-2.37,"bedroom_west":-2.37,
                    "office":4.48,"clinical_lab":-2.16}.get(name,-3.56)
            if name=="vestibule":
                xyz=np.array((x+width,y+.46,z+.64))
                turn=yaw(-math.pi/2)
            else:
                # the lab's sits west of the glass service bay, which now reaches its rear wall
                xyz=np.array((x+width*(.20 if name=="clinical_lab" else .76),y+.46,wall_z))
                turn=np.eye(3)
        circuit=breakers[name]
        outlet=recessed_box(cover="gfci" if circuit.get("gfci")=="outlet" else "duplex",entries=("top",))
        circuit.update(outlet_at=xyz.tolist(),outlet_normal=np.asarray(turn)[:,2].tolist(),
                       outlet_part=f"branch_wiring/{name}_receptacle/recessed-box.back")
        for part in outlet.parts:
            part.attributes["home_room"]=name
        key=f"{name}_receptacle"
        placements.append(Placement(key,outlet,xyz,turn))
        port=next(p for n in outlet.build_graph()["nodes"] for p in n.get("ports",())
                  if p.get("port_role")=="nm-entry-top")
        at=np.asarray(turn)@np.asarray(port["position"])+xyz
        panel=breakers[name]["panel"]
        upstream=panels[panel]
        track_y=y-.065-index*.006
        channel_z=at[2]-.016-index*.018
        anchor=np.array(upstream)+[0.,-.060,0.]
        path=[anchor,anchor+[.16,-.13,0.],(anchor[0]+.16,track_y,anchor[2]),
              (anchor[0]+.16,track_y,channel_z),(at[0],track_y,channel_z),
              (at[0],at[1]+.10,channel_z),at+[0,.043,0],at]
        if name in UPPER_ROOMS:
            slot=UPPER_ROOMS.index(name)
            crawl_y=grade-.11-slot*.012
            path=[anchor,(anchor[0]+.16,crawl_y,anchor[2]),
                  *upper_route(chase,slot,anchor,crawl_y,at[0],channel_z,y,rooms[name]["size_m"][1]),
                  (at[0],at[1]+.10,channel_z),at+[0,.043,0],at]
        if name=="clinical_lab":
            entrance=anchor+[.16,-.13,0.]
            exit=(at[0],at[1]+.10,channel_z)
            path=[anchor,*floor_service_route(document,entrance,exit,"power"),at+[0,.043,0],at]
        # The NM builder uses world coordinates and keeps the exact box entry.
        cable=nm_b_cable(path,normal=(0,0,1))
        for part in cable.parts:
            part.attributes.update(home_room=name,service_layer="electrical",service_cable=f"{name}_nm")
        placements.append(Placement(f"{name}_nm",cable,(0,0,0)))
        for conductor in CONDUCTORS:
            connections.append({"identity":f"home-service/{name}/{conductor}",
                 "a":breakers[name]["part"],"b":f"branch_wiring/{key}/recessed-box.terminal_{conductor}",
                 "constraint":"flexible-cable","transport_domain":"electrical","in_view":False,
                 "circuit_identity":f"{name}-receptacles","conductor":conductor,
                 "jacket":f"branch_wiring/{name}_nm/nm-b.jacket"})
    branch=_machine("home-branch-wiring","House branch wiring","Recessed outlets and their home-run branch cables.")
    from modular_assembly import AssembledMachine
    graph=compose(placements)
    graph.update(automation=False)
    return Placement("branch_wiring",AssembledMachine(branch.identity,branch.label,branch.note,graph),(0,0,0)),connections


def _network(document,grade):
    machine=_machine("house-network","Structured wiring","Utility coax, patch point, and separate data and audio runs.")
    rooms=document["rooms"]
    source=(-5.25,grade+5.26,-6.85)
    demarc=(2.27,grade+1.64,2.34)
    hub_x=rooms.get("office",rooms["stairwell"])["at_m"][0]+.55
    hub=(hub_x,grade+.74,4.59)
    edges=[]

    def terminal(identifier,point,label,room):
        machine.parts.append(_box_module(identifier,label,point,(.05,.067,.023),"white-stucco",
                             "signal-terminal",home_room=room,home_module=identifier))
        return f"{identifier}.body"

    def run(key,a,b,points,medium,finish,room):
        machine.parts.append(cbin._tube(f"house-network.{key}",points,.005,finish,role="in-wall-signal",
                                        home_room=room,home_module=f"{medium}-cable",service_cable=key))
        edges.append({"identity":f"home-service/{key}","a":f"network_wiring/{a}","b":f"network_wiring/{b}",
                      "constraint":"flexible-cable","circuit_identity":medium,"transport_domain":"signal",
                      "in_view":False})

    pole=terminal("city-coax",source,"Utility coax tap","site_and_shared")
    demarcation=terminal("coax-demarc",demarc,"Coax demarcation","site_and_shared")
    router = pcb.Chip("rest_route", "nodus",
                      (pcb.Pin("request", "in", ROUTE_ORDER), pcb.Pin("reply", "out", ROUTE_ORDER)),
                      source="RestRoute", settings={"class": "RestRoute"})
    route_board = pcb.Machine("coax-service", [pcb.Board("router", [router])], [])
    machine.parts.append(_box_module("coax-route-board", "REST route service", np.asarray(demarc)+(0,0,-.008),
                         (.042,.052,.0015), "fr4-laminate", "circuit-board",
                         pcb_machine=asdict(route_board), rest_route_service=True, in_view=False))
    patch=terminal("network-patch",hub,"Office network patch point","office")
    run("coax_drop",pole,demarcation,[source,(-1.55,grade+4.13,-2.05),(2.27,grade+3.91,2.34),demarc],
        "utility-coax","black-nylon","site_and_shared")
    run("coax_feed",demarcation,patch,[demarc,(2.39,grade-.112,2.34),(hub_x,grade-.112,2.34),
        (hub_x,grade-.112,hub[2]),hub],"office-coax","black-nylon","office")
    chase=riser_chase(document) if any(room in rooms for room in UPPER_ROOMS) else None
    hub_z=hub[2]-.15                 # inside the office wall
    for index,room in enumerate(("office","photo_studio","dark_studio","clinical_lab","master_bedroom",
                                 "bedroom_west","bedroom_east")):
        if room not in rooms:
            continue
        x,y,_=rooms[room]["at_m"]
        x+=rooms[room]["size_m"][0]*.54
        z={"office":4.53,"clinical_lab":-2.11,"bedroom_west":-2.32,"bedroom_east":-2.32,
           "master_bedroom":-3.51,"photo_studio":-3.49,"dark_studio":-3.49}[room]
        at=(x,y+.51,z)
        identifier=f"{room}-data"
        terminal(identifier,at,"Network wall plate",room)
        jack=cbin.modular_jack(f"{identifier}.jack",np.asarray(at)+[0,0,.027],(0,0,1),(0,1,0),leds=False)
        for part in jack:
            part.attributes["home_room"]=room
        machine.parts.extend(jack)
        route_y=grade-.11-index*.008
        inside=z-.09                 # its cable is behind the plaster, its plate on it
        if room in UPPER_ROOMS:
            path=[hub,(hub_x,hub[1],hub_z),(hub_x,route_y,hub_z),
                  *upper_route(chase,4+UPPER_ROOMS.index(room),(hub_x,route_y,hub_z),route_y,x,inside,y,
                               rooms[room]["size_m"][1]),
                  (x,at[1],inside),at]
        elif room=="clinical_lab":
            path=floor_service_route(document,hub,at,"data")
        else:
            path=[hub,(hub_x,hub[1],hub_z),(hub_x,route_y,hub_z),(x,route_y,hub_z),(x,route_y,inside),
                  (x,at[1],inside),at]
        run(f"{room}_data",patch,f"{identifier}.jack",path,"ethernet","pvc-pipe-blue",room)
    if "clinical_lab" in rooms:
        x=rooms["clinical_lab"]["at_m"][0]+1.20
        den=(7.92,.65,2.69)
        lab=(x,.66,2.44)
        a=terminal("den-audio",den,"Den audio patch plate","equipment")
        b=terminal("lab-audio",lab,"Lab audio patch plate","clinical_lab")
        run("den_lab_audio",a,b,floor_service_route(document,den,lab,"audio"),
            "balanced-audio","pvc-pipe-violet","clinical_lab")
    return machine,edges


def _rest_work_edges(document):
    """Bind NIC work queues to the board in the coax demarcation."""
    nodes = {part["identity"]: part for part in document["nodes"]}
    service, = (name for name, part in nodes.items() if part.get("rest_route_service"))
    cards = {name for name, part in nodes.items() if part.get("network_interface")}
    cards.update(name.removesuffix("_rest") for name, part in nodes.items()
                 if name.endswith("_rest") and part.get("chip_contract", {}).get("kind") == "rest"
                 and name.removesuffix("_rest") in nodes)
    for card in sorted(cards):
        for direction, a, b in (("request", card, service), ("reply", service, card)):
            document["edges"].append({
                "identity": f"home-service/rest/{card}/{direction}",
                "a": a, "b": b, "constraint": "flexible-cable", "transport_domain": "rest-work-order",
                "in_view": False, "render_primitive": False, "slots": 4, "keep": 0,
                "rest_work": {"card": card, "service": service, "direction": direction},
            })


def install_home_services(document,*,grade,solar_travel_deg=14.):
    from house_electrical import (PANEL_LABELS, SERVICE_PART, TRANSFER_PART, attach_room_loads,
                                  connect_equipment_rack_feeds, distribution, panel_feeders, install_transformers,
                                  register_distribution)

    roof=next(n for n in document["nodes"] if n["identity"]=="studio_wing_roof/gable-roof.rear_deck")
    roof_center=np.asarray(roof["reference_position"])
    roof_axis=np.asarray(roof["box_axes"])[2]
    rear=roof_center-np.sign(roof_axis[2])*roof_axis*roof["body_half_extent_m"][2]
    bath=document["rooms"].get("master_bath")
    garden_meter=next((node for node in document["nodes"] if node.get("garden_control")=="water-meter"),None)
    beds=[node for node in document["nodes"] if node.get("irrigation_zone")]
    valve=next((node for node in document["nodes"] if node.get("pond_control")=="shutoff"),None)
    nozzle=next((node for node in document["nodes"] if node.get("part_role")=="pond-nozzle"),None)
    fill=next((node for node in document["nodes"] if node.get("pond_fill")),None)
    outlet=next((node for node in document["nodes"] if node.get("part_role")=="pond-fill-outlet"),None)
    pickup=next((node for node in document["nodes"] if node.get("part_role")=="pond-irrigation-pickup"),None)
    pump=next((node for node in document["nodes"] if node.get("part_role")=="pond-irrigation-pump"),None)
    water,links=_waterwork(grade,rear[1]-.09,rear[2]-.052,bath["at_m"] if bath else None,garden_meter,beds,
                          (valve,nozzle,fill,outlet) if valve and nozzle else None,
                          (pickup,pump) if pickup and pump else None)
    extracts,air_links=_generator_extracts(document,grade)
    stage={"nominal_bank_v":48.,"grade_m":grade,"pv_controller":{"kind":"mppt","maximum_input_w":3000.},
           "power_frame_input":"pv_available_a","meter_siting":"outside utility-facing model location",
           "solar_travel_deg":solar_travel_deg}
    panels,pv_start=_solar_roof(document,stage)
    power=_machine("house-power-service","House electrical service","Roof solar, grid meter, transfer equipment and studio branch.")
    battery_nodes=[n for n in document["nodes"] if n["identity"].startswith("generator/contents/battery_")]
    pos=next((n,p) for n in battery_nodes for p in n.get("ports",())
             if n["identity"].startswith("generator/contents/battery_0/") and p.get("port_role")=="battery-plus")
    neg=[(n,p) for n in battery_nodes for p in n.get("ports",()) if p.get("port_role")=="battery-minus"][-1]
    pv_hub=(1.43,1.76,.25)
    meter_pos=(2.29,grade+1.36,1.80)
    service_box=(.35,1.98,.27)
    studio_box=(2.413,grade+1.36,1.80)
    main_box=(.95,1.82,.22)
    panel_at={"studio-panel":studio_box,"house-branch-panel":main_box,"utility-junction":(.45,1.04,.25)}
    half={"studio-panel":(.26,.32,.042),"house-branch-panel":(.24,.29,.068),
          "utility-junction":(.27,.34,.11)}
    rated={"studio-panel":100.,"house-branch-panel":60.,"utility-junction":150.}
    outside={n["outbuilding_service"]:n for n in document["nodes"] if n.get("outbuilding_service")}
    # The existing service blocks are the mounting locations in the two sheds.
    yard_panels={key+"-panel":key for key in outside}
    for panel,key in yard_panels.items():
        x,y,z=outside[key]["reference_position"]
        panel_at[panel]=(x+.125,y,z)
        half[panel]=(.19,.27,.045)
        rated[panel]=175.
    # Receptacle branches serve the wired rooms; the yard buildings come in by their own service.
    assignments=distribution([*(name for name,room in document["rooms"].items()
                               if room.get("kind")!="outdoor"),*outside])
    feeders=panel_feeders(assignments)
    switched=[f for f in feeders if f["feed"]!="service"]
    from mv_backbone import backbone, pole_lamp_placements
    estate,estate_edges,estate_record=backbone(document,grade)
    from fuel_service import fuel_service
    fuel,fuel_edges,fuel_record,_=fuel_service(document,grade)
    cabinet=(1.79,1.55,.22)
    panel_at["branch-transfer"]=cabinet
    half["branch-transfer"]=(.50,.49,.09)
    ports={}
    if lab:=document["rooms"].get("clinical_lab"):
        panel_at["clinical-panel"]=(lab["at_m"][0]+.85,lab["at_m"][1]+1.42,-2.05)
        half["clinical-panel"]=(.20,.27,.065)
        rated["clinical-panel"]=80.
    mppt=_box_module("pv-controller","MPPT charge controller",pv_hub,(.15,.17,.071),"black_anodize",
                    "pv-controller",home_module="mppt-controller",controller=stage["pv_controller"])
    service=_box_module("service-disconnect","Main service disconnect",service_box,(.20,.23,.095),
                       "galvanized-steel","service-disconnect",home_module="service-disconnect")
    panel_bodies={}
    for key,at in panel_at.items():
        axes=((0,0,-1),(0,1,0),(1,0,0)) if key=="studio-panel" or key in yard_panels else ((1,0,0),(0,1,0),(0,0,1))
        room={"studio-panel":"photo_studio","clinical-panel":"clinical_lab",**yard_panels}.get(key,"generator")
        if key=="branch-transfer":
            face=cbin._box(f"{key}.body",at,half[key],axes,"galvanized-steel",role="transfer-switch",
                home_module=key,home_room=room,inputs=["service","battery"],outputs=[f["id"] for f in switched])
            for lane,offset in (("service",-.12),("battery",.12)):
                _port(face,lane,"branch-ac",np.asarray(at)+[offset,half[key][1],0],(0,1,0),.022,role=lane)
        elif key=="utility-junction":
            face=cbin._box(f"{key}.body",at,half[key],axes,"galvanized-steel",role="junction-box",
                           home_module=key,home_room=room)
        else:
            face=cbin._box(f"{key}.body",at,half[key],axes,"galvanized-steel",role="branch-panel",
                           home_module="inset-studio-panel" if key=="studio-panel" else key,home_room=room,
                           power_panel_label=PANEL_LABELS[key],breaker_rating_a=rated[key])
        panel_bodies[key]=face
        power.parts.append(face)
        right,up,normal=np.asarray(axes)
        surface=np.asarray(at)+normal*(half[key][2]+.008)
        if key=="utility-junction":
            continue
        power.parts.append(cbin._box(f"{key}.main",surface+up*.232,(.073,.022,.016),axes,
            "black-nylon",role="main-disconnect" if key=="branch-transfer" else "breaker-main"))
        if key=="studio-panel":
            power.parts.append(cbin._box("studio-lighting-section.bus",surface+up*.271,(.14,.008,.011),axes,
                                         "black-nylon",role="isolated-lighting-bus"))
        if key=="branch-transfer":
            import print_labels
            for index,record in enumerate(switched):
                blade=record["selector"].removeprefix("electrical/")
                center=surface+right*((index-(len(switched)-1)/2)*.195)
                ports[record["id"]]=np.asarray(at)+right*((index-(len(switched)-1)/2)*.195)-up*half[key][1]
                _port(face,record["id"],"branch-ac",ports[record["id"]],(0,-1,0),.023,role="panel-supply")
                power.parts.append(cbin._box(blade,center,(.095,.052,.009),axes,"black-nylon",
                    role="transfer-carrier",destination=record["panel"],supply_zone=record["id"],gang=["L","N"],break_before_make=True))
                for blade_side in (-1,1):
                    for throw in (-1,1):
                        power.parts.append(cbin._box(f"{blade}.contact_{blade_side}_{throw}",
                            center+right*.04*blade_side+up*.032*throw+normal*.016,(.01,.009,.008),axes,"brass",
                            role="transfer-contact"))
                    power.parts.append(cbin._box(f"{blade}.blade_{blade_side}",
                        center+right*.04*blade_side+normal*.031,(.006,.018,.006),axes,"brass",role="switch-blade"))
                power.parts.append(cbin._box(blade+".grip",center+normal*.043,(.064,.012,.012),axes,
                    "cable-band-red",role="transfer-handle",transfer_handle=record["id"]))
                power.parts.append(print_labels.decal(blade+".label",record["label"].upper(),
                    center+(-.089,-.088,.013),right,normal,.006,ink="pad-white"))
            for legend,offset in (("BATTERY",.131),("OFF",.082),("UTILITY",-.18)):
                power.parts.append(print_labels.decal("transfer."+legend,legend,
                    surface+up*offset+normal*.012-right*.04,right,normal,.013,ink="pad-white"))
            continue
        from gaussian_current import detector
        power.parts.extend((
            cbin._box(key+".detector",surface-up*.176,(.076,.028,.003),axes,"fr4-laminate",
                      role="circuit-board",pcb_machine=asdict(detector())),
            cbin._box(key+".meter",surface-up*.176+normal*.006,(.065,.021,.004),axes,"black-nylon",
                      role="panel-meter",power_panel_meter=key),
        ))
        rows=[record for record in assignments if record["panel"]==key]
        for index,record in enumerate(rows):
            record["part"]=f"electrical/{key}.breaker_{index}"
            cell=surface+right*((index%2)*.20-.10)+up*(.18-(index//2)*.046)
            power.parts.extend((
                cbin._box(f"{key}.breaker_{index}",cell,(.043,.016,.009),axes,"black-nylon",
                          role="room-breaker",breaker_branch=record["id"],gfci=record.get("gfci")=="breaker"),
                cbin._box(f"{key}.card_slot_{index}",cell+right*.057,(.007,.014,.010),axes,"fr4-laminate",
                          role="pcb-slot",breaker_branch=record["id"],permitted_card=record["card"]),
            ))
    install_transformers(power,panel_at,document["rooms"])
    power.parts.extend((mppt,service,
        _box_module("meter-bracket","Exterior meter bracket",(2.313,meter_pos[1],meter_pos[2]),
                    (.026,.19,.135),"galvanized-steel","meter-mount"),
        _box_module("fuel-cabinet","Outdoor fuel container cabinet",(.60,grade+.40,FUEL_STORAGE_XZ[1]),(.23,.40,.21),
                    "cable-band-red","outdoor-fuel-storage",home_module="outdoor-fuel-cabinet")))
    can_at=(1.24,grade+.009,FUEL_STORAGE_XZ[1])
    can=cbin._lathe("outdoor-fuel-can.vessel",can_at,(0,1,0),
                    [(0,0),(0,.145),(.36,.145),(.38,.063),(.42,.063),(.42,0)],
                    "cable-band-red",role="sealed-fuel-container",home_module="outdoor-fuel-container",
                    storage={"medium":"generator-fuel","refill":"manual-outdoors"})
    cap_at=(can_at[0],can_at[1]+.42,can_at[2])
    power.parts.extend((can,cbin._lathe("outdoor-fuel-can.cap",cap_at,(0,1,0),
                       [(0,0),(0,.068),(.018,.068),(.018,0)],"black_anodize",role="sealed-cap")))
    _port(can,"refill","manual-fuel",cap_at,(0,1,0),.034,role="outdoor-refill")
    for node,name,medium,at,axis in ((mppt,"pv","photovoltaic-dc",pv_hub,(0,1,0)),
                                    (mppt,"bank","battery-dc",pv_hub,(0,-1,0)),
                                    (service,"in","utility-ac",service_box,(0,1,0)),
                                    *((panel_bodies[key],"feed","branch-ac",at,(0,-1,0)) for key,at in panel_at.items() if key!="branch-transfer")):
        _port(node,name,medium,at,axis,.012,role=medium)
    from_meter=(meter_pos[0]-.045,meter_pos[1]-.16,meter_pos[2])
    upper_service_y=document["rooms"]["master_bedroom"]["at_m"][1]+2.28
    studio_service_y=grade+document["rooms"].get("photo_studio",document["rooms"]["dark_studio"])["size_m"][1]-.11
    rear_wall_z=-3.51
    transfer_origin=next(node["reference_position"] for node in document["nodes"] if node["identity"]==TRANSFER_PART)
    pv_route=[pv_start,(pv_start[0],upper_service_y,pv_start[2]),(pv_start[0],upper_service_y,rear_wall_z),
              (pv_start[0],studio_service_y,rear_wall_z),(2.24,studio_service_y,rear_wall_z),
              (2.24,2.14,rear_wall_z),(2.24,2.14,.25),pv_hub]
    routes=(
        ("meter_to_disconnect",[from_meter,(from_meter[0],2.12,from_meter[2]),
                                 (from_meter[0],2.12,.27),service_box],.024,"galvanized-steel"),
        ("service_input",[service_box,(.35,2.22,.27),(1.67,2.22,.27),(1.67,2.04,.22)],.024,"galvanized-steel"),
        ("battery_input",[transfer_origin,(transfer_origin[0],2.32,.22),(1.91,2.32,.22),(1.91,2.04,.22)],.024,"galvanized-steel"),
        ("downstairs_feed",[ports["downstairs"],(.95,1.06,.22),main_box],.022,"galvanized-steel"),
        ("studio_feed",[ports["upstairs"],(2.33,1.06,.22),(2.33,grade-.08,.22),
                        (2.33,grade-.08,1.80),studio_box],.022,"galvanized-steel"),
        ("pv_riser",pv_route,.016,"galvanized-steel"),
    )
    if "clinical-panel" in panel_at:
        routes+=(("clinical_feed",floor_service_route(document,service_box,
                  panel_at["clinical-panel"],"power",lane_offset_m=.04),.023,"galvanized-steel"),)
    from underground_feeder import underground_run
    for feed in feeders:
        key=feed["id"]
        panel=feed["panel"]
        feed["rating_a"]=rated[panel]
        if panel not in yard_panels:
            continue
        x,y,z=panel_at[panel]
        level=grade-.35
        lane=z+(.54 if key=="barn" else 1.04)
        if feed["feed"]=="service":
            # The can's secondary comes down its pole and crosses the yard
            # underground to the building's own panel.
            can=estate_record["outbuildings"][key]
            start=np.asarray(can["secondary_from"])
            feed["transformer"]=can["transformer"]
            route=[start,(start[0],level,start[2]),(x,level,z),(x,y-half[panel][1],z)]
        else:
            start=ports[key]
            # Separate trenches and risers terminate at the switch and destination.
            route=[start,(start[0],.77,.22),(start[0],.77,-.28),(start[0],level,-.28),
                   (start[0],level,lane),(x,level,lane),(x,level,z),(x,y-half[panel][1],z)]
        parts,spec=underground_run(key+"-supply",route,rated[panel])
        power.parts.extend(parts)
        feed["cable"]=spec
    for name,points,radius,material in routes:
        power.parts.append(cbin._tube(f"house-power-service.{name}",points,radius,material,role="service-route"))
    for pole_id,(node,terminal),offset,material in (("positive",pos,.044,"cable-band-red"),
                                                    ("negative",neg,-.044,"black-nylon")):
        at=np.asarray(terminal["position"])
        lug=np.asarray(pv_hub)+[offset,-.17,.057]
        power.parts.append(cbin._tube(f"house-power-service.bank_{pole_id}",
                           [lug,lug+[0,-.14,.08],at+[0,.13,.10],at],.008,material,role="battery-lead"))
    branches,branch_links=_branch_outlets(document,grade,panel_at,
        {row["room"]:row for row in assignments if row["room"]})
    network,signal_links=_network(document,grade)
    modules=compose((Placement("water",water,(0,0,0)),Placement("extract",extracts,(0,0,0)),
                     Placement("solar",panels,(0,0,0)),
                     Placement("electrical",power,(0,0,0)),Placement("outdoor_meter",utility_meter(),meter_pos,yaw(-math.pi/2)),
                     Placement("mv_backbone",estate,(0,0,0)),Placement("fuel",fuel,(0,0,0)),
                     Placement("network_wiring",network,(0,0,0)),*pole_lamp_placements(grade),
                     branches))
    document["nodes"].extend(modules["nodes"])
    document["edges"].extend((*modules["edges"],*links,*air_links,*branch_links,*signal_links))
    wifi = {name:node["identity"] for node in document["nodes"]
            for name in ("printer_wifi_peer","router_wifi_peer") if node.get(name)}
    if len(wifi) == 2:
        document["edges"].append({"identity":"printer-wifi/radio", "a":wifi["router_wifi_peer"],"b":wifi["printer_wifi_peer"],
            "constraint":"flexible-cable","transport_domain":"ethernet-frame","circuit_identity":"printer-wifi",
            "in_view":False,"render_primitive":False,"slots":4,"wifi_peer":True})
    office_radio = next((node["identity"] for node in document["nodes"] if node.get("office_printer_radio")),None)
    if office_radio and "router_wifi_peer" in wifi:
        document["edges"].append({"identity":"office-printer-wifi/radio",
            "a":wifi["router_wifi_peer"],"b":office_radio,"constraint":"flexible-cable",
            "transport_domain":"ethernet-frame","circuit_identity":"office-printer-wifi",
            "in_view":False,"render_primitive":False,"slots":4,"paper_wifi_peer":True})
    _rest_work_edges(document)
    known={n["identity"] for n in document["nodes"]}
    transfer=TRANSFER_PART
    planned=[
        ("solar_riser","solar/pv-combiner.body","electrical/pv-controller.body","photovoltaic-dc"),
        ("battery_charge_positive","electrical/pv-controller.body",pos[0]["identity"],"battery-dc"),
        ("battery_charge_negative","electrical/pv-controller.body",neg[0]["identity"],"battery-dc"),
        ("service_lateral","mv_backbone/house-padmount.body","outdoor_meter/utility-meter.base","utility-ac"),
        ("service_disconnect","outdoor_meter/utility-meter.base","electrical/service-disconnect.body","utility-ac"),
        ("transfer_feed","electrical/service-disconnect.body",transfer,"utility-ac"),
        ("selector_utility",SERVICE_PART,"electrical/branch-transfer.body","utility-ac"),
        ("selector_backup",transfer,"electrical/branch-transfer.body","branch-ac"),
        ("generator_inlet","generator/contents/generator/generator.twist_lock",
         "generator/contents/wall/power-room-wall.inlet_plug","generator-ac"),
        ("generator_transfer","generator/contents/wall/power-room-wall.inlet_plug",transfer,"generator-ac"),
    ]
    planned.extend((f"pv_module_{i}",f"solar/roof-solar.module_{i}","solar/pv-combiner.body","photovoltaic-dc")
                   for i in range(1,len([n for n in document["nodes"] if "pv_panel" in n])+1))
    if "clinical_lab" in document["rooms"]:
        first=lambda predicate:next(n["identity"] for n in document["nodes"] if predicate(n))
        battery=first(lambda n:n.get("battery_port",{}).get("index")==0 and
                      n["identity"].startswith("clinical_lab/lab_battery_pack/"))
        inlet=first(lambda n:n["identity"].startswith("clinical_lab/lab_isolated_ups/") and
                    n.get("control_label")=="EXT BATTERY")
        backed=first(lambda n:n["identity"].startswith("clinical_lab/lab_isolated_ups/") and
                     n.get("ups_outlet",{}).get("index")==0 and n["ups_outlet"]["backed"])
        planned.extend((("lab_battery",battery,inlet,"isolated-lab-dc"),
            ("lab_backed_bus",backed,"clinical_lab/isolated_power/isolated-lab-power.bus","isolated-lab-ac")))
    if "clinical-panel" in panel_at:
        planned.append(("clinical_feed",SERVICE_PART,"electrical/clinical-panel.body","utility-ac"))
    for feeder in feeders:
        if feeder["feed"]=="service":
            planned.append(("feeder/"+feeder["id"],feeder["transformer"],
                            "electrical/"+feeder["panel"]+".body","service-ac"))
            continue
        planned.append(("selector/"+feeder["id"],"electrical/branch-transfer.body",
                        feeder["selector"],"selectable-ac"))
        planned.append(("feeder/"+feeder["id"],feeder["selector"],
                        "electrical/"+feeder["panel"]+".body","selectable-ac"))
    for record in assignments:
        if record["room"] in outside:
            planned.append(("yard/"+record["room"],record["part"],
                            outside[record["room"]]["identity"],"branch-ac"))
    planned.extend((f"estate/{name}",a,b,medium,extra) for name,a,b,medium,extra in estate_edges)
    for name,a,b,medium,*extra in planned:
        if a not in known or b not in known:
            raise ValueError(f"House service {name} has an unplaced endpoint")
        document["edges"].append({"identity":f"home-service/{name}","a":a,"b":b,"in_view":False,
            "constraint":"electrical-service","transport_domain":"electrical","circuit_identity":medium,
            **(extra[0] if extra else {})})
    document["mv_backbone"]=estate_record
    for name,a,b,fluid,extra in fuel_edges:
        if a not in known or b not in known:
            raise ValueError(f"Fuel service {name} has an unplaced endpoint")
        document["edges"].append({"identity":f"fuel-service/{name}","a":a,"b":b,"in_view":False,
            "constraint":"fuel-line","transport_domain":"fluid","fluid":fluid,"circuit_identity":f"fuel.{fluid}",**extra})
    document["fuel_service"]=fuel_record
    plant_record=None
    if "plant_room" in document["rooms"]:
        from cat_plant import cat_plant
        plant,plant_edges,plant_external,plant_record=cat_plant(document,grade,backbone=estate_record,fuel=fuel_record)
        placed=compose((Placement("cat_plant",plant,(0,0,0)),))
        document["nodes"].extend(placed["nodes"])
        document["edges"].extend(placed["edges"])
        known|={n["identity"] for n in placed["nodes"]}
        for name,a,b,medium,extra in plant_edges:
            a,b=(endpoint if "/" in endpoint else f"cat_plant/{endpoint}" for endpoint in (a,b))
            if a not in known or b not in known:
                raise ValueError(f"The plant's {name} has an unplaced endpoint")
            document["edges"].append({"identity":f"cat-plant/{name}","a":a,"b":b,
                                      "in_view":False,"circuit_identity":medium,**extra})
        for name,a,b,medium,extra in plant_external:
            if a not in known or b not in known:
                raise ValueError(f"The plant's {name} has an unplaced endpoint")
            document["edges"].append({"identity":f"cat-plant/{name}","a":a,"b":b,"in_view":False,
                                      "circuit_identity":medium,**extra})
        # the capped ends the backbone and the fuel service left for the plant are now joined to it, once it is built
        for node in document["nodes"] if "planned" not in plant_record else ():
            if node["identity"] in (plant_record["lv_stub"],plant_record["fuel_stub"]):
                node["terminated"]=False
                node.pop("pending",None)
                node["joined_to"]=plant_record["head" if node["identity"]==plant_record["lv_stub"] else "day_tank"]
        document["cat_plant"]=plant_record
        if "planned" in plant_record:
            # the set is built in place: the heavy engine bay stands over its skid until it is done
            from plant_makers import heavy_engine_bay
            bay=compose((Placement("heavy_engine_bay",heavy_engine_bay(height=plant_record["build_height"]-.25,
                                   crank_y=plant_record["crank_y"]),tuple(plant_record["build_at"])),))
            document["nodes"].extend(bay["nodes"])
            document["edges"].extend(bay["edges"])
    from energy_controller import energy_controller
    # a planned plant is not there to control yet
    controller,controller_edges,controller_record=energy_controller(document,grade,backbone=estate_record,fuel=fuel_record,
        plant=plant_record if plant_record and "planned" not in plant_record else None)
    placed=compose((Placement("energy_controller",controller,(0,0,0)),))
    document["nodes"].extend(placed["nodes"])
    document["edges"].extend(placed["edges"])
    known|={n["identity"] for n in placed["nodes"]}
    for name,a,b,medium in controller_edges:
        if a not in known or b not in known:
            raise ValueError(f"Energy controller {name} has an unplaced endpoint")
        document["edges"].append({"identity":f"energy-controller/{name}","a":a,"b":b,"in_view":False,
            "constraint":"flexible-cable" if medium=="ethernet-frame" else "electrical-service",
            "transport_domain":"signal" if medium=="ethernet-frame" else "electrical","circuit_identity":medium})
    document["energy_controller"]=controller_record
    edges={e["identity"]:e for e in document["edges"]}
    for feeder in feeders:
        line=edges["home-service/feeder/"+feeder["id"]]
        line.update(feeder.get("cable",{}),rating_a=feeder["rating_a"],switch_output=feeder["id"])
    for record in assignments:
        a="electrical/"+record["panel"]+".body"
        switch=record["part"]
        document["edges"].append({"identity":f"home-service/breaker/{record['id']}","a":a,"b":switch,
                                  "in_view":False,"constraint":"electrical-service","transport_domain":"electrical",
                                  "circuit_identity":record["id"],"rating_a":record["amps"]})
    light_supply=attach_room_loads(document,assignments)
    connect_equipment_rack_feeds(document,assignments)
    register_distribution(document,assignments,panel_at,half,rated,light_supply,feeders)
    circuits={row["id"]:row for row in assignments}
    for transformer in document["house_electrical"]["transformers"]:
        circuit=circuits[transformer["branch"]]
        document["edges"].append({"identity":f"home-service/{transformer['id']}",
            "a":circuit["part"],"b":transformer["part"],"in_view":False,
            "constraint":"electrical-service","transport_domain":"electrical","circuit_identity":circuit["id"]})
    # The fuel control unit and its pumps run from the generator room's receptacle branch.
    if "generator-receptacles" in circuits:
        circuit=circuits["generator-receptacles"]
        for name,part in (("fuel-control-unit",fuel_record["control_unit"]),("energy-controller-ups",controller_record["ups"])):
            document["edges"].append({"identity":f"home-service/{name}","a":circuit["part"],
                "b":part,"in_view":False,"constraint":"electrical-service",
                "transport_domain":"electrical","circuit_identity":circuit["id"]})
    document["home_utilities"]=stage
    direction=-np.asarray(document["outdoor_sun"]["direction"])
    elevation=math.degrees(math.atan2(direction[1],math.hypot(direction[0],direction[2])))
    azimuth=math.degrees(math.atan2(direction[0],-direction[2]))%360
    daylight=available_solar_inputs(document,sun_elevation_deg=elevation,sun_azimuth_deg=azimuth)
    document["house_electrical"]["pv_available_a"]=daylight["pv_available_a"]
    board=next(n for n in document["nodes"] if n["identity"]==transfer)
    board["law"].setdefault("parameters",{})["pv_available_a"]=daylight["pv_available_a"]
