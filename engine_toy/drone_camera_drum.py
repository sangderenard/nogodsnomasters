"""Mechanical study of an elevated camera carousel on a separate yaw bearing.

The ring sits above the lateral pods. Each installed head retains its original
seat, back and optics. The index ring is rendered at the actual counter-speed.
"""
from pathlib import Path
import json
import numpy as np
from connector_bin import _box,_lathe
from light_table_parts import _machine,ALUMINIUM_KG_M3,STEEL_KG_M3
from drone_thruster_pack import _turn,_joint
from scatter_cluster import _seat,X,Y,Z
from engine_mass_properties import rigid_body_properties

HEIGHT = .100
RADIUS = .286
AXES = dict(forward=Z,left=-X,right=X,rear=-Z)
I = np.eye(3)
ZERO = np.zeros(3)


def journal():
    """The two concentric tracks and the four removable instrument shoes."""
    m = _machine("drum","Survey drum","Two independent races above the lateral pods")
    def band(key,a,b,ri,ro,material,role,seat=None):
        rho = STEEL_KG_M3 if material=="stainless-steel" else ALUMINIUM_KG_M3
        mass = rho*np.pi*(b-a)*(ro**2-ri**2)
        profile = [(a,ri),(a,ro),(b,ro),(b,ri),(a,ri)]
        return _seat(m,_lathe(key,ZERO,Y,profile,material,role=role,segments=192,
            mass_kg=mass,inertia_kg_m2=mass*(ri**2+ro**2)/2),seat)
    stator = band("fixed.track",.028,.047,.211,.215,"black_anodize","drum-stator")
    for i in range(12):
        mat = _turn(Y,30*i)
        _seat(m,_box("fixed.shoe"+str(i),.038*Y+.203*mat[:,2],(.006,.007,.008),mat.T,
                     "aluminium",role="stator-shoe",mass_kg=.012*.014*.016*ALUMINIUM_KG_M3),stator)
    rotor = band("drum.running",.043,.053,.2155,.226,"black_anodize","drum-bearing",stator)
    _joint(rotor,ZERO,Y,"camera-drum",stator.identity)
    band("drum.crown",.139,.145,.219,.226,"black_anodize","drum-crown",rotor)
    band("drum.lower",.053,.056,.222,.226,"aluminium","drum-land",rotor)
    band("drum.upper",.136,.139,.222,.226,"aluminium","drum-land",rotor)
    for i in range(24):
        mat = _turn(Y,15*i)
        w = .017 if i%6==0 else .003
        _seat(m,_box(f"drum.stay{i}",.096*Y+.221*mat[:,2],(w,.043,.003),mat.T,
            "black_anodize" if i%6 else "aluminium",role="drum-stay",
            mass_kg=8*w*.043*.003*ALUMINIUM_KG_M3),rotor)
    for name,axis in AXES.items():
        # The existing bezel lengths are retained. The nose is wider than the others.
        end = RADIUS-(.056 if name=="forward" else .042)
        a = .224
        ri,ro = .013,.019
        profile = [(a,ri),(a,ro),(end,ro),(end,ri),(a,ri)]
        _seat(m,_lathe("drum."+name,HEIGHT*Y,axis,profile,"aluminium",segments=80,
            mass_kg=ALUMINIUM_KG_M3*np.pi*(ro**2-ri**2)*(end-a),role="drum-socket"),rotor)
    balance = band("balance.hoop",.029,.041,.2155,.230,"stainless-steel","counter-rotor",stator)
    _joint(balance,ZERO,Y,"counter-rotor",stator.identity)
    for key,base,r,y in (("drum",rotor,.226,.048),("balance",balance,.230,.035)):
        for i in range(48):
            mat = _turn(Y,7.5*i)
            w = .006 if i%4==0 else .0012
            _seat(m,_box(key+".mark"+str(i),y*Y+(r+.0005)*mat[:,2],(w,.0035,.0005),mat.T,
                         "brass" if i%4==0 else "black_anodize",role="bearing-index",
                         mass_kg=8*w*.0035*.0005*(8500 if i%4==0 else ALUMINIUM_KG_M3)),base)
    from drone_slip import camera_rim
    for rotating in (rotor,balance):
        joint = rotating.attributes["joint"]
        # part_motion uses this span for a single authored turn. A
        # continuous joint has no mechanical stops in the exported model.
        joint.pop("parent",None)
        joint.update(type="continuous",limit_deg=[0.,360.],continuous_rotation=True)
        rotating.attributes["continuous_rotation"] = True
    camera_rim(m,rotor,stator,AXES)
    for p in m.parts:
        if p.identity.startswith("drum.") and p is not rotor:
            p.attributes["carrier"] = rotor.identity
        if p.identity.startswith("balance.") and p is not balance:
            p.attributes["carrier"] = balance.identity
    return m


def piece_group(part):
    name,role = part["id"],part["role"] or ""
    branch = name.partition(".feedback.")[2].split(".")[0]
    if branch in ("left","right","graspers") or (branch.startswith("A") and branch[1:].isdigit()):
        return "arms"
    if name.startswith("craft/stand.") or role in ("cargo-ring","dock-rotor","slip-track","dock-contact",
            "avatar-socket","pneumatic-coupling") or "button_socket_press" in name:
        return "foot"
    if "grasper_" in name or "slew_index" in name or role=="grasper-carrier":
        return "arms"
    if "flightlight." in name or name.endswith(".optic_bezel"):
        return "forward"
    for k in AXES:
        if name.endswith("camera_"+k+"_bezel") or name=="craft/"+k+".collar":
            return k
    if role.startswith("battery"):
        return "battery"
    if role in ("propellant-tank","propellant-feed","propellant-manifold"):
        return "gas"
    if role.startswith("sample") or role=="tank-cap":
        return "sampler"
    if "flight_card" in name or role.startswith(("pcb","cpu")):
        return "electronics"
    if role.startswith(("landing-","charging-")) or name.endswith("cap_bottom") or "hub." in name:
        return "bottom"
    return "hull"


def read_mesh(folder,name):
    with np.load(folder/(name+".npz")) as mesh:
        return dict(mesh),json.loads((folder/(name+".json")).read_bytes())


def prepare(take,folder):
    """Retain authored detail and group by the shaft that actually owns each part."""
    import engine_mesh,studio_materials
    doc = journal().build_graph()
    mesh = engine_mesh.merge_engine_meshes(engine_mesh.build_engine_mesh(doc))
    materials = json.loads(take.host.assets)["material_index"]
    parts = {n["identity"].replace(".","_"):n for n in doc["nodes"]}
    g = np.empty(mesh.n_triangles,dtype="U7")
    mat = np.empty(mesh.n_triangles,np.int32)
    for name,(a,b) in zip(mesh.part_names,mesh.part_ranges):
        n = parts[name[5:]]
        g[a:b] = n["identity"].split(".")[0]
        mat[a:b] = materials[studio_materials.entry(n["material"])["studio"]]
    v,norm = mesh.tri_vertices(),mesh.tri_normals()
    for label in np.unique(g):
        mask = g==label
        take.store(label,v[mask],norm[mask],mat[mask])
    def inertia(nodes):
        props = rigid_body_properties(None,dict(nodes=[dict(mass_in_total=True,mass_kg=mass,
            reference_position=pos) for mass,pos in nodes]))
        x,_,z = props.center_of_gravity
        return float(props.inertia_tensor_kg_m2[1,1]+props.total_mass_kg*(x*x+z*z))
    def moment(label):
        nodes = [n for n in doc["nodes"] if n["identity"].startswith(label+".")]
        return inertia([(n["mass_kg"],n["reference_position"]) for n in nodes])+sum(
            n.get("inertia_kg_m2",0.) for n in nodes)
    spin = moment("drum")
    counter = moment("balance")
    source,items = read_mesh(folder,"craft")
    groups = np.array([piece_group(p) for p in items])
    for label in np.unique(groups):
        pick = groups[source["body"]]==label
        take.store("base-"+label,source["xyz"][pick],source["norm"][pick],source["mat"][pick])
    offsets = {}
    for k in [*AXES,"high","low"]:
        mesh,parts = read_mesh(folder,k)
        take.store(k,mesh["xyz"],mesh["norm"],mesh["mat"])
        if k in AXES:
            socket, = (p for p in parts if p["role"]=="ball-socket")
            offset = HEIGHT*Y+RADIUS*AXES[k]-socket["at"]
            offsets[k] = offset
            spin += inertia([(x["mass"] or 0,np.array(x["at"])+offset)
                for x in parts+[p for p in items if piece_group(p)==k]])
    return offsets,spin,counter


def poses(take,offsets,spin,counter,phase,*,lift=None,continuous=False):
    """For continuous rotation pass unwrapped turns as phase, including across clips."""
    yaw = 22*np.sin(2*np.pi*phase)
    travel = 360.*phase if continuous else 180*(1-np.cos(2*np.pi*phase))
    hull = _turn(Y,yaw)
    arms = hull@_turn(Y,-yaw)
    rotor = hull@_turn(Y,travel)
    opposing = hull@_turn(Y,-travel*spin/counter)
    for name in take.counts:
        group = name.removeprefix("base-")
        axis = (rotor if group in AXES or group=="drum" else opposing if group=="balance" else
                arms if group=="arms" else I if group=="foot" else hull)
        translation = axis@offsets.get(group,ZERO)
        if lift is not None:
            if group not in lift:
                continue
            translation = translation+lift[group]
        yield name,axis,translation+.27*Y



def wired_array(source):
    """Bench subassembly using the four actual heads from a composed studio craft.

    Give every circuit one stationary outlet. Keep the LC detector outputs on
    the moving bodies until the raster line drivers have their own hardware.
    """
    from light_table_scene import _placed
    from light_table_parts import _contact
    from connector_bin import _tube
    from machines import MachineLine
    from drone_slip import _unit
    from modular_assembly import AssembledMachine

    m = journal()
    rotor, = (p for p in m.parts if p.part_role=="drum-bearing")
    contacts = rotor.attributes["slip_contacts"]
    ports = {p.identity:p for part in m.parts for p in part.ports}
    heads,edges = [],[]
    for head,d in AXES.items():
        original = [n for n in source["nodes"] if n.get("placement")==head]
        ball, = (n for n in original if n.get("part_role")=="ball-socket")
        delta = HEIGHT*Y+RADIUS*d-np.asarray(ball["reference_position"])
        keep = {n["identity"] for n in original}
        for old in original:
            n = _placed(old,I,delta)
            n["reference_position"] = (np.array(old["reference_position"])+delta).tolist()
            for p,q in zip(n.get("ports",()),old.get("ports",()),strict=True):
                p["position"] = (np.array(q["position"])+delta).tolist()
            n["carrier"] = rotor.identity
            if n.get("joint") and not n["joint"].get("parent"):
                n["joint"]["parent"] = rotor.identity
            heads.append(n)
        for e in source["edges"]:
            if e["a"] in keep and e["b"] in keep:
                edge = dict(e)
                if "waypoints" in e:
                    edge["waypoints"] = [(np.array(x)+delta).tolist() for x in e["waypoints"]]
                edges.append(edge)
        m.lines.append(_contact(head+".mounted","drum."+head,ball["identity"]))
        for i,(key,suffix) in enumerate((("5V","J1.pin_1"),("GND","J1.pin_2"),
                                         ("DT","dt_sync.pin_1"),("DT_RETURN","dt_sync.pin_2"))):
            node, = (n for n in heads if n.get("placement")==head and
                     n["identity"].endswith("scatter-receiver."+suffix))
            lane = contacts[head+"."+key]
            socket = ports[lane["head"]]
            if i<2:
                land, = (p for p in node["ports"] if p["port_role"]==("supply-positive","supply-negative")[i])
            else:
                if node["pcb_net"]!=("dt_sync" if i==2 else "GND"):
                    raise ValueError("Timing pickup on the wrong BNC leg")
                land = dict(identity=node["identity"]+".tap",part=node["identity"],kind="electrical-contact",
                            position=list(node["reference_position"]),direction=(-Y).tolist(),
                            radius_m=.00025,mating=False,connected_to=None,fluid="",joint="bolted-flange",
                            joint_axis=None,port_role=key)
                node.setdefault("ports",[]).append(land)
            lane["camera_pin"] = land["identity"]
            ident = f"drum.{head}.lead{i}"
            end = np.asarray(land["position"])
            wire = _tube(ident,[socket.position,np.asarray(socket.position)+.004*Y,
                           end-.004*Y,end],.00035,"ribbon-grey",role="camera-harness",carrier=rotor.identity)
            _unit(m,wire,socket.part)
            m.lines.append(MachineLine(ident+".wire",socket.part,node["identity"],constraint="electrical",
                radius=.00017,circuit_identity=lane["track"],material="copper",attributes=dict(
                    a_port=socket.identity,b_port=land["identity"],in_view=False,structural_participation=False)))
    doc = m.build_graph()
    for n in doc["nodes"]:
        n["placement"] = "journal"
    doc["nodes"].extend(heads)
    doc["edges"].extend(edges)
    doc["camera_contacts"] = contacts
    return AssembledMachine(doc["identity"],doc["label"],"Four horizontal readers on the continuous journal",doc)

