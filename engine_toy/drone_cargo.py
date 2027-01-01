"""Ventral avatar socket, mating cargo ring and the passive lateral relief circuit."""
import numpy as np
from connector_bin import _box, _lathe
from light_table_parts import _contact, _port
from machines import MachineLine

X, Y, Z = np.eye(3)
RADIUS = .106
PITCH = .235
AIR = "cargo-air"
JETS = (("right", X), ("left", -X), ("front", Z), ("rear", -Z))


def _fit(machine, part, parent):
    machine.parts.append(part)
    machine.lines.append(_contact(part.identity+".seat",parent.identity,part.identity))
    return part


def _line(machine, name, a, b, net):
    air = net == AIR
    machine.lines.append(MachineLine(name, a.identity, b.identity, circuit_identity=net,
        constraint="rigid-pneumatic-hard-line" if air else "electrical",
        radius=.0015 if air else .0004, material="tinned-copper", attributes={"in_view":False}))


def fit_receiver(machine, at, parent, prefix):
    """The ring carries the load. Its independent air nipple is outside the avatar barrel."""
    ring = _fit(machine, _lathe(prefix+".dock_ring",at,Y,[(0.,.034),(0.,.055),(.006,.055),
        (.018,.050),(.029,.045),(.029,.034),(0.,.034)],"black_anodize",role="cargo-ring"),parent)
    _port(ring,"seat","structural-mount",at,-Y,.055,role="cargo-seat")
    switch = _fit(machine,_box(prefix+".dock_switch",at+.043*X+.003*Y,(.004,.003,.003),np.eye(3),
        "black-nylon",role="dock-contact",signal="dock_connected",connector="J_DOCK"),ring)
    for i,net in enumerate(("GND","dock_connected","VCC")):
        _port(switch,net,"electrical-contact",at+.043*X+.006*Y+(i-1)*.002*Z,Y,.00045,mating=False,role="connector-pin")
    air = _fit(machine,_lathe(prefix+".dock_air",at-.043*X,Y,[(0.,.003),(.008,.003),(.008,.0015),(0.,.0015)],
        "brass",role="pneumatic-coupling"),ring)
    _port(air,"air","fluid-outlet",at-.043*X,-Y,.0015,role="cargo-air")
    return ring,air


def fit_pods(machine, count=1):
    """Install a train below an airframe. Return the same machine with authored electrical and air links."""
    from drone_electrical import PACK
    from ups_parts import MODELS, _batteries
    from drivetrain_graph import PNEUMATIC_RESERVE_PRESSURE_PA

    if not isinstance(count,int) or count < 0:
        raise ValueError("Pod count must be nonnegative")
    prefix = machine.identity
    refs = {p.identity:p for p in machine.parts}
    ring,air = (refs[prefix+suffix] for suffix in (".dock_ring",".dock_air"))
    contacts = [refs[f"{prefix}.socket_contact_{i+1}"] for i in range(8)]
    for number in range(1,count+1):
        key = f"{prefix}.pod{number}"
        at = np.asarray(ring.position)
        plug = _fit(machine,_lathe(key+".plug",at,-Y,[(-.007,.014),(.008,.014),(.008,.004),(-.007,.004),
            (-.007,.014)],"black-nylon",role="cargo-plug"),ring)
        hull = _fit(machine,_lathe(key+".can",at,-Y,[(.011,.053),(.027,RADIUS),(.193,RADIUS),(.202,.097),
            (.202,.040),(.199,.040),(.199,.095),(.191,.103),(.029,.103),(.014,.052),(.011,.053)],
            "aluminium",role="cargo-cylinder",envelope_radius_m=RADIUS, length_m=PITCH),plug)
        collar = _fit(machine,_lathe(key+".collar",at,-Y,[(0.,.033),(0.,.055),(.011,.055),(.011,.033),
            (0.,.033)],"stainless-steel",role="load-ring",spring_n_m=2000.,stroke_m=.001),hull)
        machine.lines.append(_contact(key+".lock",ring.identity,collar.identity))
        gallery = _fit(machine,_lathe(key+".gas",at-.043*X,-Y,[(0.,.003),(.043,.003),(.043,.0015),(0.,.0015)],
            "brass",role="pneumatic-coupling"),collar)
        _line(machine,key+".seal",air,gallery,AIR)
        for sign in (-1,1):
            tank = _fit(machine,_lathe(f"{key}.tank{sign}",at+sign*.065*Z-.035*Y,-Y,
                [(0.,0.),(.005,.020),(.103,.020),(.108,0.)],"stainless-steel",role="air-reservoir",
                working_pressure_pa=PNEUMATIC_RESERVE_PRESSURE_PA),hull)
            tank.fluid, tank.fluid_volume_l = "air", .1
            _line(machine,tank.identity+".feed",tank,gallery,AIR)
        for label,axis in JETS:
            valve = _fit(machine,_lathe(key+"."+label,at-.066*Y+.093*axis,axis,[(0.,.005),(.013,.005),
                (.014,.002),(.015,.0007)],"brass",role="cold-jet",ring=collar.identity,
                exhaust=axis.tolist(),port_radius_m=.0007),hull)
            _line(machine,valve.identity+".valve",gallery,valve,AIR)
        spec = {**MODELS["ups-1000-lfp"],"pack":dict(kind="cells",series=PACK.series,parallel=PACK.parallel,
                                                        across=PACK.cells,rows=1)}
        tray,_,_ = _batteries(key+".pack",spec,{"y0":at[1]-.188},-.070,.042)
        for part in tray:
            _fit(machine,part,hull if part is tray[0] else tray[0])
        ring,air = fit_receiver(machine,at-PITCH*Y,hull,key)
        _line(machine,key+".through_air",gallery,air,AIR)
        through=[]
        for i,source in enumerate(contacts):
            offset=.0095*(np.cos(i*np.pi/4)*X-np.sin(i*np.pi/4)*Z)
            pin=_fit(machine,_lathe(f"{key}.contact{i+1}",at+offset,Y,[(0.,.0015),(.008,.0015)],
                "gold-plate",role="cargo-contact"),plug)
            socket=_fit(machine,_lathe(f"{key}.socket_contact_{i+1}",at+offset-PITCH*Y,Y,
                [(.008,.0015),(.023,.0015)],"gold-plate",role="avatar-socket"),ring)
            net=f"avatar-contact-{i+1}"
            _line(machine,pin.identity+".mate",source,pin,net)
            _line(machine,pin.identity+".through",pin,socket,net)
            through.append(socket)
        contacts=through
    return machine


def allowed_ignition(machine, readings, connected):
    """Intersect the measured exhaust corridors with every fitted can in body coordinates.
    Missing ring state or disagreement between switch and installed shape inhibits the bank.
    """
    pods=[p for p in machine.parts if p.part_role=="cargo-cylinder"]
    if connected is None or bool(connected)!=bool(pods):
        return dict.fromkeys(readings,False)
    result={}
    for name,(at,exhaust,radius) in readings.items():
        v=np.asarray(exhaust,float)
        p=np.asarray(at,float)
        good=(np.isfinite(v).all() and np.isfinite(p).all() and np.linalg.norm(v)>0 and np.isfinite(radius) and radius>=0)
        for pod in pods:
            if not good:
                break
            delta=p-pod.position
            if v[1]==0:
                if not -pod.attributes["length_m"]-radius<=delta[1]<=radius:
                    continue
                lo,hi=0.,np.inf
            else:
                lo,hi=sorted(((radius-delta[1])/v[1],(-pod.attributes["length_m"]-radius-delta[1])/v[1]))
                lo=max(0.,lo)
                if hi<lo:
                    continue
            origin,axis=delta[[0,2]],v[[0,2]]
            t=np.clip(-origin@axis/(axis@axis),lo,hi) if axis@axis else lo
            good=np.linalg.norm(origin+t*axis)>pod.attributes["envelope_radius_m"]+radius
        result[name]=bool(good)
    return result


def relief(machine, ring_forces, pressure_pa, ambient_pa):
    """Steady port readings for the fitted spring valves. The caller owns gas inventory and dynamics."""
    from fluid_circuit_laws import compressible_orifice_mass_flow_kg_s
    from drivetrain_graph import _discover_fluid_circuits
    networks = [c for c in _discover_fluid_circuits(machine.build_graph()) if c.circuit_identity==AIR]
    fitted={p.identity:p for p in machine.parts}
    readings={}
    for circuit in networks:
        for name in circuit.nodes:
            p=fitted[name]
            if p.part_role!="cold-jet":
                continue
            a=p.attributes
            ring=fitted[a["ring"]].attributes
            force=np.asarray(ring_forces[a["ring"]])
            # Force is the load of the suspended pod on the parent. Exhaust points with the load.
            opening=float(np.clip(force@a["exhaust"]/(ring["spring_n_m"]*ring["stroke_m"]),0.,1.))
            area=np.pi*a["port_radius_m"]**2*opening
            flow=compressible_orifice_mass_flow_kg_s(pressure_pa,ambient_pa,p.temperature_k,area,287.,1.4,.65)
            readings[name]=(opening,float(flow))
    return readings
