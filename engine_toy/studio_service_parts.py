"""Placed power, flash sync and instrumentation routes for the two studios."""
import math

import numpy as np

import connector_bin as cbin
from cable_bake import bnc_plug_parts, smooth
from light_table_parts import _machine
from light_table_scene import Placement, compose
from pvc_parts import pipe_route
from room_parts import _box

HOT_CONTROLS = (("key_left",1),("key_right",3),("background",4))
FLASH_CONTROLS = ("kicker_left","kicker_right","underlight","ceiling_fixture","fill_head")
SIGNALS = (("trigger_reference","tone_ch2/tone-generator.sync_output"),
           ("sensor_return","scope/chassis/crt-oscilloscope.z_axis_input"),
           ("reference_return","raster/raster-source.ref_input"))


def signal_patch():
    patch = _machine("optics-patch", "Dark studio instrumentation patch",
                     "Shielded BNC patch for the scientific cabinet's trigger and return lines.")
    patch.parts.append(_box("optics-patch.enclosure",(-.135,-.051,0),(.135,.051,.048),
                            "black_anodize",role="junction-box"))
    for k,(name,_socket) in enumerate(SIGNALS):
        patch.parts += cbin.bnc_panel_jack(f"optics-patch.{name}",((k-1)*.057,0,.051),(0,0,1))
    return patch


def _one(nodes, prefix, suffix):
    matches = [n for n in nodes.values() if n["identity"].startswith(prefix) and n["identity"].endswith(suffix)]
    if len(matches) != 1:
        raise ValueError(f"Expected one socket under {prefix} with suffix {suffix!r}, found {len(matches)}")
    return matches[0]


def _raceway(machine, name, route, trade, circuit):
    identity = f"{machine.identity}.{name}"
    bore = .027 if trade=="1" else .021
    finish = {"flash-sync":"sync","instrumentation":"instrumentation"}.get(circuit,"power")
    parts,path = pipe_route(identity,route,bore_m=bore,wall_m=.003,bend_radius_m=.13,
                            finish=finish,circuit=circuit,mounting_wall_z=0)
    machine.parts.extend(parts)
    for k, at in enumerate((path[0],path[-1])):
        machine.parts.append(_box(f"{identity}.pull_box_{k}",at-[.065,.055,.058],
                                 at+[.065,.055,.049],"galvanized-steel",role="pull-box"))
    return path, parts[0].identity


def _cord(machine, name, a, b, trunk, *, lane, kind, start_axis=(0,0,-1), end_axis=(0,0,-1)):
    first = len(machine.parts)
    start, finish = (np.asarray(n["reference_position"], float) for n in (a,b))
    start_axis, end_axis = np.asarray(start_axis,float),np.asarray(end_axis,float)
    path, raceway = trunk
    path = path + [lane,0,0]
    if kind == "sync":
        for suffix, point, axis in (("a",start,start_axis),("b",finish,end_axis)):
            machine.parts.extend(cbin.phone_plug(f"{machine.identity}.{name}_{suffix}",point,axis,size="3.5mm",poles=2))
        sleeve, radius, material = .034,.0019,"black-nylon"
    elif kind == "signal":
        sleeve,radius,material = .026,.0024,"cable-band-blue"
        for suffix, point, axis, endpoint in (("a",start,start_axis,a),("b",finish,end_axis,b)):
            machine.parts.extend(bnc_plug_parts(f"{machine.identity}.{name}_{suffix}",point,axis,radius,
                                                 connected_to=endpoint["identity"],band="blue"))
    else:
        make = cbin.nema_plug if kind == "dimmed_power" else cbin.iec_c14_plug
        machine.parts.extend(make(f"{machine.identity}.{name}_a",start,start_axis))
        up = (0,0,1) if abs(end_axis[1])>.95 else (0,1,0)
        make = cbin.nema_receptacle if kind == "dimmed_power" else cbin.iec_c13
        machine.parts.extend(make(f"{machine.identity}.{name}_b",finish,end_axis,up))
        sleeve,radius,material = .036,.0031,"pvc-grey-light"
    start_tail, finish_tail = start+sleeve*start_axis, finish+sleeve*end_axis
    lead_lower = [start_tail,start_tail+[0,.026,0],path[0]+[0,-.16,0],path[0]]
    if kind == "signal":
        lead_upper = [path[-1],path[-1]+[0,.13,0],finish_tail+[0,.08,0],finish_tail]
    else:
        wall_y, wall_z = 3.61+lane*1.9,.30
        dx = finish_tail[0]-path[-1,0]
        corner_x = finish_tail[0]+math.copysign(.095,dx)
        lead_upper = [path[-1],(path[-1,0],wall_y,wall_z),(corner_x,wall_y,wall_z),
                      (corner_x,3.13+lane,wall_z),(corner_x,3.13+lane,finish_tail[2]),
                      finish_tail+[0,-.072,0],finish_tail]
    lower = smooth(np.asarray(lead_lower),.012)
    upper = smooth(np.asarray(lead_upper),.012)
    line = np.vstack((lower,path[1:-1],upper))
    part = cbin._tube(f"{machine.identity}.{name}",line,radius,material,sides=14,role="studio-service-cord",
                       service={"from":a["identity"],"to":b["identity"],"raceway":raceway,"circuit":kind})
    machine.parts.append(part)
    for member in machine.parts[first:]:
        member.attributes["service_cable"] = name
    return part, float(np.linalg.norm(np.diff(line,axis=0),axis=1).sum())


PHOTO_RACK = "equipment/contents/photo_cabinet/"


def photo_cords(names):
    """Whether the photo cabinet is placed, among a house's part names. Its cords are the only thing that goes through
    the sleeve in the equipment room's ceiling and the bright studio's floor: without it neither is cut."""
    return any(name.startswith(PHOTO_RACK) for name in names)


def install_services(document, *, photo, signal,lab_signal=False):
    """Install service modules only when their connected rooms are present."""
    nodes = {n["identity"]:n for n in document["nodes"]}
    machine = _machine("studio-services","Studio service risers","Wall-mounted PVC and panel-to-fixture cords.")
    links = []
    # the photo and scope cabinets may be designs not placed yet (2026-12-19): no cabinet, no cords from it
    photo = photo and photo_cords(nodes)
    signal = signal and any(name.startswith(("lab_scope_cabinet/scope_cabinet/", "equipment/contents/scope_cabinet/"))
                            for name in nodes)
    if photo:
        power_hot = _raceway(machine,"dimmed_power",[(7.28,1.02,.26),(7.28,3.75,.26)],"1","dimmed-power")
        power_flash = _raceway(machine,"flash_power",[(7.13,1.02,.29),(7.13,3.75,.29)],"1","flash-power")
        sync = _raceway(machine,"flash_sync",[(7.005,1.02,.22),(7.005,3.75,.22)],"3/4","flash-sync")
        rack = PHOTO_RACK
        for lane,(role,channel) in enumerate(HOT_CONTROLS):
            a = _one(nodes,rack,f"/dimmer-pack.out_{channel}")
            b = _one(nodes,f"photo_studio/{role}/",".plug")
            links.append(_cord(machine,f"{role}_power",a,b,power_hot,lane=(lane-1)*.008,
                               kind="dimmed_power",end_axis=(0,-1,0)))
        for k,role in enumerate(FLASH_CONTROLS):
            a = _one(nodes,rack+ "aux_strip_0/",f".outlet_{k}")
            b = _one(nodes,f"photo_studio/{role}/",".inlet")
            links.append(_cord(machine,f"{role}_power",a,b,power_flash,lane=(k-2)*.0055,
                               kind="flash_power",end_axis=b.get("box_axes",np.eye(3))[0]))
            a = _one(nodes,rack+ "sync/",f"/sync-distributor-rack.out_{k+1}")
            b = _one(nodes,f"photo_studio/{role}/",".sync")
            links.append(_cord(machine,f"{role}_sync",a,b,sync,lane=(k-2)*.004,
                               kind="sync",end_axis=b.get("lathe_axis",b.get("keyed_axis",(0,0,-1)))))
    if signal:
        scope="lab_scope_cabinet/scope_cabinet/" if lab_signal else "equipment/contents/scope_cabinet/"
        if lab_signal:
            x,_,z=_one(nodes,scope,SIGNALS[0][1])["reference_position"]
            rear=z-.20
            route=[(x,1.82,rear),(x,-.20,rear),(10.23,-.20,rear),
                   (10.23,-.20,.085),(10.23,3.48,.085)]
        else:
            route=[(4.99,2.07,.085),(4.99,2.685,.085),(10.23,2.685,.085),(10.23,3.48,.085)]
        trunk = _raceway(machine,"instrumentation",route,"3/4","instrumentation")
        for k,(name,jack) in enumerate(SIGNALS):
            a = _one(nodes,scope,jack)
            b = _one(nodes,"dark_studio/signal_patch/",f".{name}")
            links.append(_cord(machine,name,a,b,trunk,lane=(k-1)*.006,kind="signal",
                               start_axis=a.get("lathe_axis",(0,0,-1)),end_axis=(0,0,1)))
    if not links:
        return
    addition = compose([Placement("studio_services",machine,(0,0,0))])
    document["nodes"].extend(addition["nodes"])
    document["edges"].extend(addition["edges"])
    for part,length in links:
        service = part.attributes["service"]
        jacket = f"studio_services/{part.identity}"
        document["edges"].append({"identity":f"{jacket}.circuit","a":service["from"],"b":service["to"],
                                  "circuit_identity":service["circuit"],"transport_domain":"electrical",
                                  "constraint":"flexible-cable","in_view":False,"jacket":jacket,
                                  "raceway":f"studio_services/{service['raceway']}","length_m":length})
