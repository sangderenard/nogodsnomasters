"""The airframe side of the analog harness. Ends stay open until mated.

The strain and position cables use the stock IDC parts. Every contact of
both sockets is addressable. Winding currents use separate Micro-Fit pairs.
"""
import numpy as np

from connector_bin import IDC_PITCH, IDC_HEIGHT, ribbon_cable, molex, _tube
from drone_instruments import LOAD_PINS, interfaces, orders
from drone_inventory import location
from drone_feedback import _terminal, _lead, _header, _pos, Y
from light_table_parts import _contact


def _ribbon(m,tag,host,pins,names,mouth,frame,across,run):
    """Form a U service loop. The controller end is loose on the inspection jig."""
    along,_,n = frame
    free = mouth+run*across
    if not np.allclose(frame@frame.T,np.eye(3),atol=1.e-10,rtol=0):
        raise ValueError("Unseatable ribbon frame "+tag)
    if abs(along@across)>1.e-9 or abs(n@across)>1.e-9:
        raise ValueError("Ribbon run must be square to the fold")
    # IDC pin 1 is the negative row end. ribbon_cable marks its positive edge.
    pieces = ribbon_cable(tag,mouth,free,-along,pins=len(names),lift=.014,end_axes=(frame,frame))
    a,b = pieces[:2]
    length = sum(2*p.half_extent_m[0] for p in pieces if ".run_" in p.identity)
    for part in pieces:
        if part is a or part is b:
            part.mass_kg = .002
        else:
            part.mass_kg = (2*part.half_extent_m[0]*len(names)*.00127*.0009*1650.
                            if ".run_" in part.identity else 0.)
        m.parts.append(part)
        m.lines.append(_contact(part.identity+".seat",host if part is a else a.identity,part.identity))
    b.attributes["unmated"] = True
    ends = []
    for i,(name,src) in enumerate(zip(names,pins,strict=True)):
        x = (i//2-.5*(len(names)//2-1))*IDC_PITCH
        y = (i%2-.5)*IDC_PITCH
        offset = x*along+y*frame[1]-.0002*n
        plug = _terminal(a,str(i+1),mouth+offset,-n,name)
        tail = _terminal(b,str(i+1),free+offset,-n,name)
        if not np.allclose(plug.position,src.position,atol=1.e-10,rtol=0):
            raise ValueError(f"{tag} misses header pin {i+1}")
        net = tag.rsplit(".",1)[0]+"."+name
        _lead(m,tag+f".mate{i+1}",src,plug,net,connector_pin=i+1)
        _lead(m,tag+f".wire{i+1}",plug,tail,net,conductor=i+1,harness=tag,
              wire_length_m=length)
        ends.append(tail.identity)
    return dict(identity=tag,pins=ends,signals=list(names),width_m=len(names)*.00127,
                free_mouth_m=free.tolist(),frame=frame.tolist(),
                formed_length_m=length,unmated=True)


def _motor_plug(m,tag,host,face,normal,up,axes):
    labels = [code+sign for code in axes for sign in ("+","-")]
    pieces = molex(tag,face,-normal,up,family="Micro-Fit-3.0",rows=2,cols=len(axes),
                   gender="female",side="board",pinout=[{"label":name} for name in labels])
    sockets = {}
    for p in pieces:
        m.parts.append(p)
        m.lines.append(_contact(p.identity+".seat",host if p is pieces[0] else tag,p.identity))
        if ".socket_" in p.identity:
            number = int(p.identity.rsplit("_",1)[1])
            sockets[number] = _terminal(p,str(number),p.position,normal,labels[number-1])
    return [sockets[i+1] for i in range(len(labels))]


def _bundle(m,ports,prefix,codes,devices,origin,host,row,n,waypoints):
    side = np.cross(n,row)
    signal = [k+"."+s for k in codes for s in ("VREF","wiper","LOGIC_RETURN","guard")]
    h = prefix+".JPOS"
    header = _header(m,h,host,origin,row,n,signal)
    ribbon = _ribbon(m,h+".loom",h,list(header.values()),signal,origin+n*IDC_HEIGHT,
                     np.stack([row,side,n]),side,.058)
    power = _motor_plug(m,prefix+".JM",host,origin-.018*side,n,side,codes)
    connections = []
    for i,k in enumerate(codes):
        record = devices[k]
        for j,port in enumerate(record["feedback"]+record["winding"]):
            src = ports[port]
            motor = j>=3
            dst = power[2*i+j-3] if motor else header[signal[i*4+j]]
            label = prefix+"."+k+(".W" if motor else ".P")+str(j+1)
            route = [src.position,*waypoints(k,motor,j),dst.position]
            p = _tube(label,route,.00055 if motor else .00030,
                      ("cable-band-red" if j==3 else "black-nylon") if motor else "ribbon-grey",
                      role="actuator-harness")
            dist = float(np.linalg.norm(np.diff(route,axis=0),axis=1).sum())
            p.mass_kg = dist*(.006 if motor else .002)
            m.parts.append(p)
            m.lines.append(_contact(label+".clamp",host,p.identity))
            _lead(m,label+".conductor",src,dst,label,wire_length_m=dist,harness=prefix)
        # Leave the guard unconnected at the transducer. Terminate once on
        # the controller side and never return any motor current on it.
        spec = record["interface"]
        connections.append(dict(axis=k,wiper=ribbon["pins"][4*i+1],
            pid=f'{spec["logic"]}.J1.{spec["feedback"]}',
            winding=[port.identity for port in power[2*i:2*i+2]],
            drive=[f'{spec["power"]}.JLOAD.{pin}' for pin in spec["winding"]]))
    return dict(position=ribbon,motor_header=prefix+".JM",connections=connections)


def install(m,prefix,nodes,loads,arms,legs):
    ports = {p.identity:p for part in m.parts for p in part.ports}
    cables = {}
    for key,record in loads.items():
        basis = np.array(record["frame"])
        direction = basis[1]
        # Dress toward the centre on the pod, otherwise along the stationary
        # flange. Never bridge the dock swivel with an electrical load path.
        if key=="DOCK" or record["load"].split(".")[-1].startswith("nozzle_lat"):
            direction = -direction
        tag = record["header"].removesuffix(".J")+".loom"
        cables[key] = _ribbon(m,tag,record["header"],[ports[p] for p in record["pins"]],
                         LOAD_PINS,np.array(record["mouth_m"]),basis,direction,.052)
        cables[key]["destination"] = record["card"]+".JB"
    bundles = {}
    for i,side in enumerate(("left","right")):
        codes = [f"A{k+1}" for k in range(4*i,4*i+4)]
        stem = "grasper_"+side+"_"
        hub = nodes[stem+"turret"]
        row = np.array(nodes[stem+"upper_outer"]["joint"]["axis"])*(2*i-1)
        out = np.cross(row,Y)*(2*i-1)
        # Park both IDC ends on the underside of the moving race, on
        # one chord outside the shoulder. The loop never crosses the seam.
        centre = _pos(nodes["slew_carrier"])
        r = _pos(hub)-centre
        r[1] = 0.
        r /= np.linalg.norm(r)
        hand = 2*i-1
        radial = np.cos(.48)*r + hand*np.sin(.48)*np.cross(Y,r)
        across = -hand*radial
        origin = centre-.187*Y+.216*radial-.029*np.cross(-Y,across)
        def points(k,motor,j):
            # Separate each joint's winding pair from its wiper loom, loop
            # around the hinge pins, and return along the two cheeks.
            idx = codes.index(k)
            offset = row*((.019 if motor else -.019)+.001*j)
            if idx>=2:
                yield _pos(nodes[stem+"wrist"])+offset-.006*Y
            if idx>=1:
                yield _pos(nodes[stem+"elbow_pin"])+offset+.009*Y
            yield _pos(nodes[stem+"shoulder_pin"])+offset+.008*Y+.030*out
        bundles[side] = _bundle(m,ports,prefix+side,codes,arms,origin,nodes["slew_carrier"]["identity"],across,-Y,points)
    def leads(k,motor,j):
        mount = _pos(nodes[("leg_front","leg_rear_left","leg_rear_right")[int(k[1:])-1]+"_mount"])
        yield mount+(.011+.001*j)*Y
        yield .55*mount+.45*origin+(.016 if motor else .003)*Y
    hub = nodes["cap_bottom"]
    origin = _pos(hub)+.065*Y+np.array([0.,0.,-.060])
    bundles["gear"] = _bundle(m,ports,prefix+"gear",list(legs),legs,origin,hub["identity"],
                                np.array([1.,0.,0.]),Y,leads)
    return dict(bridges=cables,servos=bundles)


def schedule(feedback):
    """Individual harness contacts, including the still-open controller side."""
    loom = feedback["looms"]
    installed = {(row["station"], row["signal"]): row for row in loom.get("lower", ())}
    for key,lead in loom["bridges"].items():
        for pin,(src,signal) in enumerate(zip(lead["pins"],lead["signals"],strict=True),1):
            yield (key,signal,src,lead["destination"]+"."+str(pin),"loose IDC-20")
    for name,bundle in loom["servos"].items():
        lead = bundle["position"]
        for i,axis in enumerate(bundle["connections"]):
            code = axis["axis"]
            for j,role in enumerate(("VREF","wiper","LOGIC_RETURN","guard")):
                if (row := installed.get((code,role))) is not None:
                    yield (code,role,row["pickup"],row["destination"],"mated lower IDC")
                    continue
                dst = axis["pid"] if j==1 else ("LOGIC_RETURN" if j==3 else role)
                if code.startswith("A"):
                    track = code+".wiper" if j==1 else name+"."+role
                    yield (code,role,loom["rings"][track]["stator"],dst,"fixed brush")
                elif "jack" in lead:
                    yield (code,role,lead["jack"][4*i+j],dst,"open breakout")
                else:
                    yield (code,role,lead["pins"][4*i+j],dst,"loose IDC-"+str(len(lead["pins"])))
            for j,(src,dst) in enumerate(zip(axis["winding"],axis["drive"],strict=True)):
                if (row := installed.get((code,"winding"+"+-"[j]))) is not None:
                    yield (code,"motor"+"+-"[j],row["pickup"],row["destination"],"mated lower IDC")
                    continue
                if code.startswith("A"):
                    src = loom["rings"][code+"+-"[j]]["stator"]
                yield (code,"motor"+"+-"[j],src,dst,"fixed brush" if code.startswith("A") else "Micro-Fit")
    for i,spec in enumerate(interfaces()):
        name = (f"T{i//3+1:02d}."+("throttle","pitch","yaw")[i%3] if i<30 else
                f"A{i-29}" if i<38 else f"L{i-37}" if i<41 else "H1")
        pid = spec["logic"]+".J1."
        yield (name,"setpoint",location(orders()[spec["set_card"]])+f'.JA.{spec["dac_pin"]}',
               pid+str(spec["setpoint"]),"fan-out")
        yield (name,"drive request",pid+str(spec["request"]),
               spec["power"]+".JCMD."+"/".join(map(str,spec["command"])),"requires modulator")


        if i<30:
            role = ("throttle","pitch","yaw")[i%3]
            yield (name,role+" pickup",name+".wiper",pid+str(spec["feedback"]),"pickup required")
            for j,sign in enumerate("+-"):
                target = (f"meter.M{i//3+1}{sign}" if i%3==0 else name+".motor"+sign)
                yield (name,"motor"+sign,spec["power"]+f'.JLOAD.{spec["winding"][j]}',
                       target,"meter bank" if i%3==0 else "pack required")


def connect_lower(doc, *, pid_bays):
    """Seat the stationary grasper and gear leads on the fitted lower deck."""
    from drone_lower_harness import connect_lower as fit

    return fit(doc, pid_bays=pid_bays)

