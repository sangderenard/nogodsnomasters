"""Concentric radial slip contacts for continuous rotation.

All copper upstream of the bands rides with the rotor. Brush carriers,
pickups and outbound terminals are stationary. A full ring is continuous
in azimuth. Its terminal is a tap, never the material point under a brush.
"""
import numpy as np
from connector_bin import _box, _lathe, _tube
from light_table_parts import _contact, _port
from machines import MachineLine

X,Y,Z = np.eye(3)


def _land(p,name,at,d,signal):
    _port(p,name,"electrical-contact",at,d,.00022,mating=False,role=signal)
    return p.ports[-1]


def _wire(m,ident,a,b,net,**attrs):
    m.lines.append(MachineLine(ident,a.part,b.part,constraint="electrical",radius=.0002,
        material="copper",circuit_identity=net,attributes=dict(a_port=a.identity,b_port=b.identity,
        in_view=False,structural_participation=False,**attrs)))


def _unit(m,part,host):
    m.parts.append(part)
    m.lines.append(_contact(part.identity+".seat",host,part.identity))
    return part


def _ring(m,key,host,origin,y0,y1,ri,ro,material,role,axis=Y,**kwargs):
    density = {"fr4-laminate":1850.,"gold-plate":8960.,"aluminium":2700.}[material]
    return _unit(m,_lathe(key,origin,axis,[(y0,ri),(y0,ro),(y1,ro),(y1,ri),(y0,ri)],material,
        role=role,segments=256,mass_kg=density*np.pi*(y1-y0)*(ro*ro-ri*ri),
        **kwargs),host)


def rim(m,origin,rotor,stator,moving,fixed,signals,radius,y0,pitch,width,*,inside=False,scale=1.,frame=(X,Y,Z),common_tail=True):
    """Two independently sprung, azimuthally separated fingers on each band."""
    if not 0.<width<pitch or len(set(signals))!=len(signals):
        raise ValueError("Each circuit needs one distinct insulated track")
    if not np.isfinite(scale) or scale<=0:
        raise ValueError("Positive brush scale required")
    u,axis,v = np.asarray(frame,dtype=float)
    if not (np.allclose(np.cross(u,axis),v) and np.allclose(np.array(frame)@np.array(frame).T,np.eye(3))):
        raise ValueError("Slip ring needs orthonormal right-handed axes")
    sign = -1. if inside else 1.
    rbase = radius-sign*.00020*scale
    riser = rbase-sign*.0012*scale
    sleeve = _ring(m,moving+".sleeve",rotor,origin,y0,y0+len(signals)*pitch,
        min(rbase,riser),max(rbase,riser),"fr4-laminate","slip-insulator",axis=axis,carrier=rotor)
    # Radial leaf travel includes room to follow the polygonal track surface.
    reach = .003*scale
    block_radius = radius+sign*(reach+.0006*scale)
    terminals = {}
    top = y0+len(signals)*pitch if inside or scale!=1 else -.149
    for j,angle in enumerate((0.,np.pi)):
        d = u*np.cos(angle)+v*np.sin(angle)
        _unit(m,_box(fixed+f".block{j}",origin+block_radius*d+(.5*(y0+top))*axis,
             (.0006*scale,.5*(top-y0),.0022*scale),[d,axis,np.cross(d,axis)],"fr4-laminate",
             role="brush-holder",mass_kg=.0006*scale**3),stator)
    for i,signal in enumerate(signals):
        h = y0+(i+.5)*pitch
        name = f"{moving}.band{i:02d}"
        track = _ring(m,name,sleeve.identity,origin,h-width/2,h+width/2,min(radius,rbase),
            max(radius,rbase),"gold-plate","slip-track",terminal=signal,axis=axis,carrier=rotor,
            track_radius_m=radius,track_width_m=width,plating="gold over copper")
        tap = _land(track,"rotor",origin+h*axis+rbase*v,-sign*v,signal)
        contacts = []
        for j,d in enumerate((u,-u)):
            key = fixed+f".brush{i:02d}_{j}"
            normal = sign*d
            face = origin+h*axis+radius*d
            spring = _unit(m,_box(key,face+.5*reach*normal,
                (reach/2,.24*width,.00035*scale),[normal,axis,np.cross(normal,axis)],"copper",
                role="slip-brush",terminal=signal,mass_kg=reach*.48*width*.0007*scale*8960.,
                contact_normal=(-normal).tolist(),brush_travel_m=.00025*scale),
                fixed+f".block{j}")
            pickup = _land(spring,"wipe",face,-normal,signal)
            out = _land(spring,"tail",face+reach*normal,normal,signal)
            land = _land(track,"wipe"+str(j),face,normal,signal)
            _wire(m,key+".wipe",land,pickup,name,sliding_contact=True,contact_radius_m=radius,
                  contact_half_width_m=.24*width,contact_axis=axis.tolist(),rotor=rotor)
            _wire(m,key+".leaf",pickup,out,name)
            _wire(m,key+".band",tap,land,name)
            contacts.append(out)
        if common_tail:
            _wire(m,name+".pickup",*contacts,name)
        terminals[signal] = dict(tap=tap,fixed=contacts[0],track=track,tails=tuple(contacts))
    return terminals


def _records(groups):
    return {name:dict(rotor=r["tap"].identity,stator=r["fixed"].identity,
                     track=r["track"].identity) for name,r in groups.items()}


CAMERA_NETS = ("5V","GND","DT","DT_RETURN","DATA+","DATA-")


def camera_rim(m,rotor,case,heads):
    """Inside wiping leaves do not enter the opposing flywheel's race."""
    stationary = _ring(m,"fixed.feed",case.identity,np.zeros(3),.047,.053,.211,.214,
                       "fr4-laminate","brush-base")
    signals = tuple(f"{head}.{k}" for head in heads for k in CAMERA_NETS)
    contacts = rim(m,np.zeros(3),rotor.identity,stationary.identity,"drum.camera","fixed.camera",
                   signals,.2158,.053,.001,.00064,inside=True)
    rotor.attributes["slip_contacts"] = _records(contacts)
    rotor.attributes["raster_interface"] = "LC at head; differential line drivers not fitted"
    # Keep each head's harness wholly on the rotating side, and each service
    # tail on the fixed side. Only the brush tips cross the moving boundary.
    for head,d in heads.items():
        side = np.cross(Y,d)
        for moving,point,host in ((True,.212*d+.081*Y,rotor.identity),
                                  (False,.205*d+.051*Y,case.identity)):
            key = ("drum." if moving else "fixed.")+head+".service"
            block = _unit(m,_box(key,point,(.0045,.0018,.0022),[side,Y,d],
                      "black-nylon",role="camera-harness-terminal",mass_kg=.001,
                      service_head=head,carrier=host),host)
            for i,net in enumerate(CAMERA_NETS):
                signal = head+"."+net
                lane = contacts[signal]
                tip = point+(i-2.5)*.00127*side
                terminal = _land(block,str(i+1),tip,Y if moving else -Y,signal)
                if moving:
                    # Bond through the insulated back at the head azimuth.
                    track = lane["track"]
                    y = np.dot(lane["tap"].position,Y)
                    tap = _land(track,"drop",.216*d+y*Y,d,signal)
                    _wire(m,key+f".ring{i}",lane["tap"],tap,track.identity)
                    source = tap
                else:
                    source = lane["fixed"]
                _wire(m,key+f".feed{i}",source,terminal,lane["track"].identity)
                rotor.attributes["slip_contacts"][signal]["head" if moving else "hull"] = terminal.identity
                if moving:
                    p = np.asarray(source.position)
                    elbow = .2174*d+.078*Y+(i-2.5)*.00127*side
                    lead = _tube(key+f".flex{i}",[p,p+.0014*d,elbow,tip],.00022,
                                 "ribbon-grey",role="camera-harness",carrier=host)
                    lead.mass_kg = .00008
                    _unit(m,lead,block.identity)
    return contacts


def arm_rims(m,prefix,nodes,looms):
    """Separate analog tracks from the sixteen reversible winding conductors."""
    rotor = nodes["slew_carrier"]["identity"]
    case = nodes["slew_race"]["identity"]
    origin = np.array(nodes["slew_carrier"]["reference_position"])
    root = prefix+"graspers"
    fixed = prefix+"pickups"
    # A fixed bridge extends from the inner race, above both running drums.
    post = _ring(m,fixed+".post",case,origin,-.163,-.149,.184,.187,
                 "fr4-laminate","brush-support")
    frame = _ring(m,fixed+".bridge",post.identity,origin,-.149,-.1475,.184,.237,
                  "fr4-laminate","brush-support")
    sense,drive = {},{}
    ports = {p.identity:p for part in m.parts for p in part.ports}
    for side in ("left","right"):
        arm = looms["servos"][side]
        from drone_feedback import _header
        from connector_bin import IDC_HEIGHT
        lead = arm["position"]
        u,_,n = np.array(lead["frame"])
        hdr = root+"."+side
        tail = _header(m,hdr,rotor,np.array(lead["free_mouth_m"])-n*IDC_HEIGHT,u,n,lead["signals"])
        lead["unmated"] = False
        end = next(p for p in m.parts if p.identity==lead["identity"]+".socket_b")
        end.attributes["unmated"] = False
        for i,(label,p) in enumerate(zip(lead["signals"],lead["pins"],strict=True)):
            if not np.allclose(ports[p].position,tail[label].position,atol=1e-10,rtol=0):
                raise ValueError("Arm connector reversed "+side)
            _wire(m,hdr+f".pin{i}",ports[p],tail[label],hdr+"."+label)
            code,role = label.split(".")
            key = label if role=="wiper" else side+"."+role
            sense.setdefault(key,[]).append(tail[label])
        for rec in arm["connections"]:
            for suffix,p in zip("+-",rec["winding"],strict=True):
                drive[rec["axis"]+suffix] = [ports[p]]
    lines = {}
    for kind,bank,radius,pitch,width in (("signals",sense,.216,.0012,.00068),
                                         ("motors",drive,.231,.00145,.00088)):
        c = rim(m,origin,rotor,frame.identity,root+"."+kind,fixed+"."+kind,
                tuple(bank),radius,-.174,pitch,width)
        for k,(net,src) in enumerate(bank.items()):
            for i,p in enumerate(src):
                _wire(m,root+f".{kind}.feed{k}_{i}",p,c[net]["tap"],c[net]["track"].identity)
        lines.update(_records(c))
    return lines



def inspect_rim(doc,contacts):
    """Cold inspection of the conductors and analytic circular contact envelope.

    Prove both sides are isolated when separated, each brush can carry its
    own path, and no other wire routes through the bearing. This is not an
    energized test of resistance, wear, bounce or bandwidth.
    """
    from collections import defaultdict

    nodes = {n["identity"]:n for n in doc["nodes"]}
    ports = {p["identity"]:p for n in nodes.values() for p in n.get("ports",())}
    fixed = {rec.get("hull",rec["stator"]) for rec in contacts.values()}
    rotating = {rec.get("camera_pin",rec.get("head",rec["rotor"])) for rec in contacts.values()}
    tracks = {rec["track"] for rec in contacts.values()}
    if len(fixed)!=len(contacts) or len(rotating)!=len(contacts) or len(tracks)!=len(contacts):
        raise ValueError("Two channels share a termination")
    banks = defaultdict(list)
    paths = defaultdict(set)
    for e in doc["edges"]:
        if e.get("constraint")!="electrical" or not e.get("a_port") or not e.get("b_port"):
            continue
        a,b = e["a_port"],e["b_port"]
        if e.get("sliding_contact") and e["a"] in tracks:
            banks[e["a"]].append(e)
            continue
        paths[a].add(b)
        paths[b].add(a)

    def reach(start):
        stack,seen = [start],set()
        while stack:
            key = stack.pop()
            if key not in seen:
                seen.add(key)
                stack.extend(paths[key]-seen)
        return seen

    worst_runout = 0.
    margin = np.inf
    for signal,r in contacts.items():
        moving = r.get("camera_pin",r.get("head",r["rotor"]))
        static = r.get("hull",r["stator"])
        a,b = reach(moving),reach(static)
        if a & fixed or b & rotating or a & rotating!={moving} or b & fixed!={static}:
            raise ValueError("Crossed circuits or bearing bypass at "+signal)
        track = nodes[r["track"]]
        origin = np.array(track["reference_position"])
        wipes = banks[r["track"]]
        if len(wipes)!=2:
            raise ValueError("Missing redundant pickup "+signal)
        for e in wipes:
            leaf = nodes[e["b"]]
            if e["a_port"] not in a or e["b_port"] not in b or leaf["terminal"]!=signal:
                raise ValueError("Disconnected pickup "+signal)
            if ports[e["a_port"]]["part"]!=track["identity"] or ports[e["b_port"]]["part"]!=leaf["identity"]:
                raise ValueError("Wrong brush contact "+signal)
            p = np.asarray(ports[e["b_port"]]["position"])
            normal = np.array(leaf["contact_normal"])
            np.testing.assert_allclose(p,np.array(leaf["reference_position"])+leaf["body_half_extent_m"][0]*normal,
                                       atol=1e-12,rtol=0)
            profile = np.asarray(track["lathe_profile_m"])
            low,high = profile[:,0].min(),profile[:,0].max()
            axis = np.asarray(track['lathe_axis'])
            y = (p-origin)@axis
            clearance = min(high-y,y-low)-leaf["body_half_extent_m"][1]
            radius = np.linalg.norm(p-origin-y*axis)
            if clearance<=0 or abs(radius-track["track_radius_m"])>1.e-12:
                raise ValueError("Brush is off its band "+signal)
            runout = radius*(1.-np.cos(np.pi/track["lathe_segments"]))
            if runout>leaf["brush_travel_m"]:
                raise ValueError("Brush travel insufficient for faceted surface")
            worst_runout = max(worst_runout,runout)
            margin = min(margin,clearance)
    return dict(tracks=len(contacts),pickups=sum(map(len,banks.values())),
                minimum_axial_margin_mm=margin*1000.,max_polygon_sag_mm=worst_runout*1000.,
                isolated_with_brushes_lifted=True)

