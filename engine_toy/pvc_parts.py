"""Shared turned PVC sockets, hollow bends and Machine Sim fluid connections."""
import math

import numpy as np

import connector_bin as cbin
from conduit_parts import rounded_bend
from light_table_parts import _machine, _port
from light_table_scene import Placement, compose
from modular_assembly import AssembledMachine
from room_parts import _box

FINISHES = {"white":"pvc-pipe-white","blackwater":"pvc-pipe-black",
            "greywater":"pvc-pipe-grey","power":"pvc-pipe-grey",
            "sync":"pvc-pipe-violet","instrumentation":"pvc-pipe-blue"}
UTILITY_VENT_XZ = (2.27,.54)


def pipe_route(identity, waypoints, *, bore_m, wall_m, bend_radius_m, finish="white", circuit=None,
               mounting_wall_z=None):
    """Fit hollow straight sections and socketed bends to a positive-radius route."""
    points = np.asarray(waypoints,float)
    if (points.ndim != 2 or points.shape[1] != 3 or len(points) < 2 or not np.isfinite(points).all()
            or not (bore_m > 0 and wall_m > 0 and bend_radius_m > bore_m/2+wall_m)):
        raise ValueError("PVC route needs finite waypoints and room for its bore, wall, and bend")
    ri, ro = bore_m/2, bore_m/2+wall_m
    material = FINISHES[finish]
    path = [points[0]]
    parts = []

    def lathe(name, at, direction, length, inside, outside, role):
        return cbin._lathe(f"{identity}.{name}",at,direction,
                           [(0,inside),(0,outside),(length,outside),(length,inside),(0,inside)],
                           material,role=role,segments=32)

    def straight(k, a, b):
        length = float(np.linalg.norm(b-a))
        if length <= 1e-6:
            raise ValueError(f"{identity}: zero-length straight or overlapping sockets")
        direction = (b-a)/length
        body = lathe(f"straight_{k}",a,direction,length,ri,ro,"pvc-pipe")
        _port(body,"in","pipe-socket",a,-direction,ri,role="pipe-in")
        _port(body,"out","pipe-socket",b,direction,ri,role="pipe-out")
        parts.append(body)
        # Keep the pipe supported on the mounting face at either end of a long span.
        supports = () if mounting_wall_z is None else np.arange(.20,length-.08,1.25)
        for j,s in enumerate(supports):
            at = a+direction*s
            parts.append(lathe(f"clip_{k}_{j}",at,direction,.025,ro,ro+.006,"pipe-clip"))
            if abs(direction[2]) < .1 and at[2]>mounting_wall_z:
                parts.append(_box(f"{identity}.support_{k}_{j}",at-[.013,.013,at[2]-mounting_wall_z],
                                  at+[.013,.013,0],"galvanized-steel",role="pipe-stand-off"))

    cursor = points[0]
    for k in range(1,len(points)-1):
        earlier, corner, later = points[k-1:k+2]
        incoming, outgoing = corner-earlier,later-corner
        inc_len,out_len = np.linalg.norm(incoming),np.linalg.norm(outgoing)
        if min(inc_len,out_len) <= 1e-6:
            raise ValueError(f"{identity}: coincident waypoints")
        a,b = incoming/inc_len,outgoing/out_len
        if abs(a @ b) > .9999:
            raise ValueError(f"{identity}: a fitting needs a genuine turn between its ports")
        arc = np.asarray(rounded_bend(corner,a,b,bend_radius_m))
        if (arc[0]-cursor) @ a <= 0 or (later-arc[-1]) @ b <= 0:
            raise ValueError(f"{identity}: bend {k} does not fit its straight runs")
        straight(k-1,cursor,arc[0])
        elbow = cbin._tube(f"{identity}.elbow_{k}",arc,ro,material,sides=32,role="pvc-elbow",
                           sweep_inner_radius_m=ri,bend_radius_m=bend_radius_m)
        for side, at, direction in (("in",arc[0],-a),("out",arc[-1],b)):
            _port(elbow,side,"pipe-socket",at,direction,ri,role=f"pipe-{side}")
            parts.append(lathe(f"socket_{k}_{side}",at-.017*direction,direction,.045,ro,ro+.004,"pipe-coupling"))
        parts.append(elbow)
        path.extend(arc)
        cursor = arc[-1]
    straight(len(points)-2,cursor,points[-1])
    path.append(points[-1])
    length = sum(math.dist(a,b) for a,b in zip(path,path[1:]))
    parts[0].attributes["pipe_run"] = {"material":"PVC","finish":finish,"bore_m":bore_m,"wall_m":wall_m,
                                       "length_m":length,"circuit":circuit}
    return parts,np.asarray(path)


def drain_and_vent(*, outlet_height=3.30):
    """Utility wash basin, receiver and open atmospheric vent on the Engine Sim fluid graph."""
    m = _machine("utility-drain","Vented utility wash drain","PVC drain to a finite receiver and independent air headspace.")
    x,z = .64,.50
    bowl = cbin._lathe("utility-drain.basin",(x,.79,z),(0,1,0),
                        [(0,.022),(0,.105),(.115,.208),(.126,.209),(.126,.193),
                         (.111,.188),(.014,.084),(.014,.022),(0,.022)],
                        "white-stucco", role="wash-basin",fluid="water",fluid_volume_l=8.0)
    receiver = _box("utility-drain.receiver",(1.55,.05,.27),(2.02,.29,.76),"reference-gray",
                    role="drain-receiver",fluid="water",fluid_volume_l=32.0)
    m.parts.extend((bowl,receiver,
                    _box("utility-drain.basin_bracket",(x-.13,.73,.025),(x+.13,.79,z),"black_anodize")))
    drain,run = pipe_route("utility-drain.waste",[(x,.79,z),(x,.28,z),(1.78,.255,z)],
                           bore_m=.044,wall_m=.003,bend_radius_m=.078,finish="greywater",circuit="utility-waste")
    vx,vz = UTILITY_VENT_XZ
    vent,vpath = pipe_route("utility-drain.air",[(1.84,.29,vz),(1.84,1.47,vz),(vx,1.47,vz),
                                  (vx,outlet_height,vz)],
                            bore_m=.031,wall_m=.003,bend_radius_m=.068,finish="white",circuit="utility-vent")
    vent_tip = cbin._lathe("utility-drain.vent_termination",(vx,outlet_height,vz),(0,1,0),
                           [(0,.0155),(0,.024),(.025,.024),(.025,.0155),(0,.0155)],
                           "pvc-pipe-white", role="atmospheric-vent",fluid="air",pressure_pa=101325,
                           fluid_boundary="atmosphere")
    headspace = _box("utility-drain.headspace",(1.68,.264,.45),(1.99,.288,.68),"reference-gray",
                     role="receiving-headspace",fluid="air",fluid_volume_l=4.0,render_primitive=False)
    m.parts.extend((*drain,*vent,vent_tip,headspace))
    doc = compose([Placement("plumbing",m,(0,0,0))])
    for name,a,b,kind,radius,path in (
        ("utility-waste",bowl,receiver,"condensate-line",.022,run),
        ("utility-vent",headspace,vent_tip,"low-pressure-air-line",.0155,vpath),
    ):
        doc["edges"].append({"identity":f"plumbing/{name}","a":f"plumbing/{a.identity}","b":f"plumbing/{b.identity}",
                             "constraint":kind,"circuit_identity":name,"radius":radius,"in_view":False,
                             "fluid_route_class":"rigid-orthogonal","route_length_m":sum(
                                 math.dist(x,y) for x,y in zip(path,path[1:])),
                             "wall_thickness_m":.003,"fluid":"water" if name=="utility-waste" else "air",
                             "material":"pvc-pipe-grey" if name=="utility-waste" else "pvc-pipe-white"})
    doc.update(identity=m.identity,label=m.label,automation=False)
    return AssembledMachine(m.identity,m.label,m.note,doc)
