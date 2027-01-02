"""Common train/stand coupler and the drone's concentric rotary service hub."""
import numpy as np
from assembly_ports import mate_ports
from connector_bin import _box, _lathe
from drone_thruster_pack import _turn, _joint
from drone_cargo import X, Y, Z, AIR, _fit, _line
from light_table_parts import _port, _contact
from light_table_scene import _placed


def _mate(a,b):
    if a.connected_to or b.connected_to:
        raise ValueError("Dock interface already occupied")
    if a.kind=="structural-mount":
        mate_ports([a,b])
    else:
        np.testing.assert_allclose(a.position,b.position,rtol=0,atol=1e-12)
        np.testing.assert_allclose(a.direction,-b.direction,rtol=0,atol=1e-12)
        a.connected_to,b.connected_to = b.identity,a.identity
    if (a.connected_to,b.connected_to)!=(b.identity,a.identity):
        raise ValueError("Coupler did not seat")


def _contact_offset(i):
    return .0095*(np.cos(i*np.pi/4)*X-np.sin(i*np.pi/4)*Z)


def lower_socket(machine,key,ring,pins):
    """Continue the eight individual terminals into another complete socket."""
    at = np.asarray(ring.position)
    _fit(machine,_lathe(key+".socket_barrel",at,Y,[(0,.015),(0,.019),(.028,.019),
        (.028,.034),(.033,.034),(.033,.004),(.023,.004),(.023,.015),(0,.015)],
        "black_anodize",role="avatar-socket"),ring)
    _fit(machine,_lathe(key+".socket_guide",at,Y,[(.003,0),(.005,.0035),(.028,.0035)],
        "gold-plate",role="avatar-socket",segments=14),ring)
    contacts = []
    for i,pin in enumerate(pins):
        socket = _fit(machine,_lathe(f"{key}.socket_contact_{i+1}",at+_contact_offset(i),Y,
            [(.008,0),(.009,.0016),(.023,.0016)],"gold-plate",role="avatar-socket",segments=10),ring)
        _line(machine,pin.identity+".through",pin,socket,f"avatar-contact-{i+1}")
        contacts.append(socket)
    return contacts


def couple(machine,key,ring,air,contacts,*,stand=False):
    """Seat, clamp, air seal and eight isolated blind mates at the same datum."""
    at = np.asarray(ring.position)
    if len(contacts)!=8 or ring.ports[0].connected_to:
        raise ValueError("Requires an empty eight-contact receiver")
    collar = _fit(machine,_lathe(key+".collar",at,-Y,[(0,.033),(0,.055),(.006,.055),
        (.006,.050),(.009,.050),(.009,.053),(.011,.053),(.011,.004),(.009,.004),
        (.009,.033),(0,.033)],"stainless-steel",role="stand-coupler" if stand else "load-ring",
        spring_n_m=2000.,stroke_m=.001),ring)
    _port(collar,"seat","structural-mount",at,Y,.055,role="cargo-plug-seat")
    _mate(ring.ports[0],collar.ports[0])
    machine.lines[-1].identity = key+".lock"
    plug = _fit(machine,_lathe(key+".plug",at,Y,[(-.009,.011),(-.009,.014),(.007,.014),
        (.007,.011),(-.009,.011)],"black-nylon",role="cargo-plug"),collar)
    # Three radial clamp shoes capture both raised flanges, outside the centre plug.
    for j in range(3):
        basis = _turn(Y,120*j)
        radial = basis@Z
        clamp = _fit(machine,_box(key+f".clamp{j}",at+.057*radial,(.005,.008,.002),
            basis.T,"black_anodize",role="docking-clamp"),collar)
        for sign in (-1,1):
            finger = _fit(machine,_box(key+f".clamp{j}.{sign}",at+.053*radial+sign*.007*Y,
                (.005,.001,.002),basis.T,"brass",role="clamp-jaw"),clamp)
            if sign>0:
                machine.lines.append(_contact(finger.identity+".capture",finger.identity,ring.identity))
    switch, = (p for p in machine.parts if p.identity==ring.identity.removesuffix("_ring")+"_switch")
    machine.lines.append(_contact(key+".sense",collar.identity,switch.identity))
    gallery = _fit(machine,_lathe(key+".gas",at-.043*X,-Y,[(0,.003),(.019 if stand else .043,.003),
        (.019 if stand else .043,.0015),(0,.0015),(0,.003)],"brass",role="pneumatic-coupling"),collar)
    _port(gallery,"air","fluid-inlet",at-.043*X,Y,.0015,role="cargo-inlet")
    _mate(air.ports[0],gallery.ports[0])
    _line(machine,key+".seal",air,gallery,AIR)
    pins = []
    for i,source in enumerate(contacts):
        base = at+_contact_offset(i)
        tip = base+.008*Y
        pin = _fit(machine,_lathe(f"{key}.contact{i+1}",base,Y,[(-.009,.0015),(.008,.0015),
            (.008,0)],"gold-plate",role="cargo-contact",segments=10),plug)
        # The tapered socket tip is a mesh datum, never inferred from the mate.
        t = min(source.attributes["lathe_profile_m"],key=lambda pair:pair[1])[0]
        end = np.asarray(source.position)+t*np.asarray(source.attributes["lathe_axis"])
        _port(source,"tip","electrical-contact",end,-Y,.0015,role="avatar-contact")
        _port(pin,"tip","electrical-contact",tip,Y,.0015,role="cargo-contact")
        _mate(source.ports[-1],pin.ports[-1])
        _line(machine,pin.identity+".mate",source,pin,f"avatar-contact-{i+1}")
        pins.append(pin)
    return collar,gallery,pins


def docked(machine):
    """Require mechanical capture, seated switch, air seal and all eight contacts."""
    key = machine.identity
    parts = {p.identity:p for p in machine.parts}
    ring = parts[key+".dock_ring"]
    seat = ring.ports[0].connected_to
    if not seat:
        return False
    mate = seat.removesuffix(".collar.seat")
    links = {(e.a,e.b) for e in machine.lines}
    if (mate+".collar",key+".dock_switch") not in links:
        return False
    if not all((mate+f".clamp{j}.1",ring.identity) in links for j in range(3)):
        return False
    pairs = [(ring,parts[mate+".collar"]),(parts[key+".dock_air"],parts[mate+".gas"])]
    pairs.extend((parts[f"{key}.socket_contact_{i}"],parts[f"{mate}.contact{i}"]) for i in range(1,9))
    for a,b in pairs:
        p,q = a.ports[-1],b.ports[-1]
        if p.connected_to!=q.identity or q.connected_to!=p.identity or not np.allclose(
            p.position,q.position,rtol=0,atol=1e-12) or not np.allclose(p.direction,-q.direction):
            return False
    return True


def rotary_hub(machine):
    """Retain the avatar release and every mating part on the rotor."""
    key = machine.identity
    refs = {p.identity:p for p in machine.parts}
    ring = refs[key+".dock_ring"]
    at = np.asarray(ring.position)
    parent = refs[key+".cap_bottom"]
    def annulus(name,base,low,high,inner,outer,material,role,**attrs):
        return _fit(machine,_lathe(key+".hub."+name,at,Y,[(low,inner),(low,outer),(high,outer),
            (high,inner),(low,inner)],material,role=role,segments=48,**attrs),base)
    case = annulus("stator",parent,.035,.040,.007,.055,"aluminium","dock-stator",
                   rotary_union=True,slip_ring=True,on_axis_of=ring.identity)
    bearing = annulus("bearing",case,.030,.035,.048,.055,"stainless-steel","dock-bearing")
    rotor = annulus("rotor",bearing,.029,.030,.007,.055,"fr4-laminate","dock-rotor")
    _joint(rotor,at,Y,"dock-swivel",bearing.identity)
    rotor.attributes["joint"].update(limit_deg=[-180.,180.],value_deg=0.)
    rotating = [p for p in machine.parts if p.identity.startswith(key+".socket_") or
                p.identity in (key+".button_socket_press",ring.identity)]
    for p in rotating:
        link, = (e for e in machine.lines if e.b==p.identity and e.circuit_identity=="structure")
        link.a = rotor.identity
    rotating.extend([rotor,refs[key+".dock_switch"],refs[key+".dock_air"]])
    # Slip tracks preserve the existing pin names. No invented battery pinout.
    lines = [(refs[f"{key}.socket_contact_{i}"],f"avatar-contact-{i}") for i in range(1,9)]
    lines.extend((refs[key+".dock_switch"],name) for name in ("GND","dock_connected","VCC"))
    for i,(source,net) in enumerate(lines):
        radius = .010+.0024*i
        track = annulus(f"track{i}",rotor,.030,.0305,radius-.00085,radius+.00085,
                        "gold-plate","slip-track",terminal=net)
        brush = _fit(machine,_box(key+f".hub.brush{i}",at+.03275*Y+radius*X,
            (.00055,.00225,.00075),np.eye(3),"copper",role="slip-brush",terminal=net),case)
        _port(brush,"out","electrical-contact",at+.035*Y+radius*X,Y,.00055,
              role=net,mating=False)
        _line(machine,track.identity+".feed",source,track,net)
        _line(machine,brush.identity+".wipe",track,brush,net)
        rotating.append(track)
    # Concentric face seals straddle the off-axis receiver's 43 mm air passage.
    for i,r in enumerate((.039,.046)):
        annulus(f"seal{i}",case,.030,.035,r,r+.001,"black-nylon","rotary-air-seal")
    gallery = _fit(machine,_lathe(key+".hub.inlet",at-.043*X,Y,[(.035,.003),(.047,.003),
        (.047,.0015),(.035,.0015),(.035,.003)],"brass",role="rotary-air-inlet"),case)
    _port(gallery,"supply","fluid-inlet",at-.043*X+.047*Y,Y,.0015,role="hub-supply",mating=False)
    _line(machine,key+".hub.air",gallery,refs[key+".dock_air"],AIR)
    for p in rotating:
        p.attributes["dock_rotor"] = rotor.identity
    return rotor


def swivel(machine,degrees):
    """Set the relative pose. Hull, cameras, stator and grasper bearing stay fixed."""
    if not np.isfinite(degrees):
        raise ValueError("Specify a finite dock angle")
    rotor, = (p for p in machine.parts if p.part_role=="dock-rotor")
    target = (float(degrees)+180.)%360.-180.
    joint = rotor.attributes["joint"]
    turn = _turn(Y,target-joint["value_deg"])
    for p in machine.parts:
        if p.attributes.get("dock_rotor")!=rotor.identity:
            continue
        p.position = tuple(turn@np.asarray(p.position))
        axes = p.attributes.get("box_axes")
        p.attributes = _placed(p.attributes,turn,np.zeros(3))
        if axes is not None or "shape" not in p.attributes:
            p.attributes["box_axes"] = (np.asarray(axes if axes is not None else np.eye(3))@turn.T).tolist()
        if "exhaust" in p.attributes:
            p.attributes["exhaust"] = (turn@p.attributes["exhaust"]).tolist()
        for port in p.ports:
            port.position = turn@port.position
            port.direction = turn@port.direction
    rotor.attributes["joint"]["value_deg"] = target


def install(machine,count=0,*,stand=True,yaw_deg=0.):
    from drone_cargo import fit_pods
    rotor = rotary_hub(machine)
    first = len(machine.parts)
    fit_pods(machine,count)
    if stand:
        key = machine.identity+(f".pod{count}" if count else "")
        parts = {p.identity:p for p in machine.parts}
        ring,air = parts[key+".dock_ring"],parts[key+".dock_air"]
        contacts = [parts[f"{key}.socket_contact_{i+1}"] for i in range(8)]
        collar,_,_ = couple(machine,"stand",ring,air,contacts,stand=True)
        at = np.asarray(ring.position)
        cup = _fit(machine,_lathe("stand.cup",at,-Y,[(.011,.034),(.011,.053),(.020,.053),(.027,.039),
            (.044,.029),(.044,.020),(.031,.020),(.031,.034),(.011,.034)],
            "black_anodize",role="stand-cup",segments=64),collar)
        h = at[1]
        if h<=.080:
            raise ValueError("Insufficient space under the last car for the stand")
        mast = _fit(machine,_lathe("stand.mast",.036*Y,Y,[(0,.018),(0,.026),(h-.080,.026),
            (h-.080,.018),(0,.018)],"stainless-steel",role="stand-column",segments=64),cup)
        foot = _fit(machine,_lathe("stand.foot",np.zeros(3),Y,[(0,0),(0,.152),(.009,.152),(.014,.142),
            (.015,.065),(.026,.045),(.036,.036),(.036,0)],"black_anodize",role="stand-foot",segments=64),mast)
        for i in range(8):
            _fit(machine,_lathe(f"stand.stud{i}",.128*(_turn(Y,45*i)@X),Y,
                [(.014,0),(.014,.006),(.018,.006),(.018,0)],"stainless-steel",role="stand-bolt",segments=12),foot)
    for p in machine.parts[first:]:
        p.attributes["dock_rotor"] = rotor.identity
    swivel(machine,yaw_deg)
    if docked(machine)!=bool(count or stand):
        raise ValueError("Dock did not pass its mate check")
    return rotor


def fixed_stand(machine,stops):
    """Index the rotor under a stationary stand. Return hull angles relative to the start."""
    if not docked(machine):
        raise ValueError("Survey requires the captured dock")
    rotor, = (p for p in machine.parts if p.part_role=="dock-rotor")
    studs = [p for p in machine.parts if p.part_role=="stand-bolt"]
    if not studs:
        raise ValueError("A free docking ring supplies no azimuth reference")
    def encoder():
        return rotor.attributes["joint"]["value_deg"]
    start = encoder()
    fixed = np.array([p.position for p in studs])
    readings = []
    try:
        for command in stops:
            swivel(machine,command)
            if not docked(machine):
                raise ValueError("A dock contact opened during indexing")
            yaw = start-encoder()
            moved = np.array([p.position for p in studs])@_turn(Y,yaw).T
            np.testing.assert_allclose(moved,fixed,atol=1e-12,rtol=0.)
            readings.append(dict(rotor_deg=encoder(),hull_deg=yaw,
                                 max_stud_motion_m=float(np.linalg.norm(moved-fixed,axis=1).max())))
    finally:
        swivel(machine,start)
    return readings

