"""Passive CPS inserts and a common-budget, remotely driven optical bench.

The existing five electrical loads and programmers stay at the source. Only
the exit pupils illuminate the table. The short multimode links carry radiant
power. Their unmeasured phase, modal distribution and polarization must not
be used for interferometry. SI units throughout.
"""
from dataclasses import replace
import numpy as np

from connector_bin import _lathe, _tube, _box
from drone_laser_wheel import module, NAMES, RADIUS
from drone_optical_loadout import wavelength
from hardware_construction import route_length_m
from light_table_parts import _machine, _port, kit, plano_convex
from light_table_cabling import relaxed_cable_route
from light_table_scene import Placement, compose, laser_gain
from scatter_cluster import X, Y, Z, _seat

KIND = "optical-delivery-fiber"
CORE = .000100
CLAD = .000110
NA = .22
FERRULE = .00125
LIMIT_W = 20.
REMOTE = .26
# Standoff between the image of the launch lens and the polished input.
# This is a mechanical dimension of the switch, not an insertion efficiency.
SWITCH_GAP_M = .00015
# Design dimensions of a keyed 200/220 um silica patch. No LC/data mating.
CABLE = dict(kind=KIND,core_radius_m=CORE,cladding_radius_m=CLAD,
             numerical_aperture=NA,jacket_radius_m=.0009,min_bend_m=.05)
HALF = kit("cps_housing_length")/2
OD = kit("cps_housing_d")
BORE = OD/2-kit("cps_wall")


def _end(machine,k,parent,tip,axis,launch,*,wavelength_m=None,bore_m=BORE,
         pupil_m=None,glass_radius_m=.0021,prefix=""):
    """Face two reciprocal aspheres toward the polished ends. Axis from tip into cell."""
    from camera_designer import volume_march as vm
    from camera_designer.light_bake_export import _sag
    wave = wavelength(k) if wavelength_m is None else wavelength_m
    n = float(vm.glass("FUSED-SILICA").index(np.array([wave]))[0])
    pupil=.5*kit("cps_beam_d") if pupil_m is None else pupil_m
    if not 0<pupil<=glass_radius_m<bore_m:
        raise ValueError("Fiber pupil, glass and seat must fit inside one another")
    f = pupil/np.tan(np.arcsin(NA))
    lens = plano_convex(f,2*glass_radius_m,n_d=n,edge_thickness_m=.00065,aspheric=True)
    lens.update(glass="FUSED-SILICA")
    r = np.linspace(0.,.5*lens["diameter_m"],49)
    t = lens["center_thickness_m"]
    z = _sag(lens["radius_of_curvature_m"],lens["conic_constant"],r)
    vertex = tip+f*axis
    name = "launch" if launch else "collimator"
    block = _seat(machine,_lathe(prefix+name+".socket",tip,axis,
        [(0,FERRULE),(0,bore_m),(f+t,bore_m),(f+t,r[-1]),(f,r[-1]),
         (f,glass_radius_m-.0001),(0.0006,FERRULE),(0,FERRULE)],"black_anodize",role="delivery-socket",
        delivery_line=k,delivery_end=name),parent)
    _port(block,"optical",KIND,tip-(SWITCH_GAP_M if launch else 0.)*axis,-axis,FERRULE,role=name)
    if launch:
        # Sleeve bears on the original bezel and on the launch-lens cell.
        _seat(machine,_lathe("launch.adapter",tip,axis,
            [(f+t,.0021),(f+t,BORE),(.012,BORE),(.012,.0021),(f+t,.0021)],
            "black_anodize",role="launch-adapter"),block)
    # The closed turned profile supplies the measured volume used for heat capacity.
    profile = [*zip(z,r),(t,r[-1]),(t,0.)]
    volume = np.pi*np.sum(np.diff(r*r)*(t-(z[1:]+z[:-1])/2))
    _seat(machine,_lathe(prefix+name+".lens",vertex,axis,profile,"FUSED-SILICA",
        role="delivery-lens",segments=64,delivery_line=k,delivery_end=name,
        enclosed_delivery_optic=True,mass_kg=volume*2200.,volume_m3=volume,
        optic=dict(lens,axis=axis.tolist(),vertex_m=vertex.tolist(),flat_m=(vertex+t*axis).tolist()),
        refractive_index=n,wavelength_m=wave),block)
    return block


def terminator(k):
    """Drop-in optical receiver. The clamp, bezel, datum and face are the stock parts."""
    m,e = module(k)
    m.identity,m.label,m.note = "fiber-terminator","Passive CPS fiber insert","No diode or electrical drive"
    can,back,bezel,disc = m.parts
    m.parts = [can,bezel,disc]
    m.lines = [line for line in m.lines if back.identity not in (line.a,line.b)]
    for part in m.parts:
        for key in ("drive_bank","drive_channel"):
            part.attributes.pop(key,None)
    e.update(electrical="passive",coherent=False,gain=0.,source_placement=NAMES[k])
    disc.attributes.update(delivery_line=k,delivery_end="exit")
    _end(m,k,can,OD/2*Y-HALF*Z,Z,False)
    return m,e


def remote_bank(parts,placements,centre,deck):
    """Move the electrically driven cans before the real bench leads are routed."""
    pumps = []
    rack = _machine("optical-source","Five-port optical source","Two programmable current banks, one 20 W input")
    rear = centre-REMOTE*X
    length = 2*HALF
    rim = RADIUS+OD/2+.0006
    barrel = _seat(rack,_lathe("source.sleeve",rear,X,
        [(-length,rim),(-length,rim+.0015),(.014,rim+.0015),(.014,rim),(-length,rim)],
        "black_anodize",role="source-housing",supply_limit_w=LIMIT_W,segments=96))
    h = rear[1]-deck-rim-.0015
    if h<=0:
        raise ValueError("Remote source does not clear the deck")
    _seat(rack,_box("source.post",rear-.5*length*X-(rim+.0015+h/2)*Y,
        (.016,h/2,.008),np.eye(3),"black_anodize",role="source-foot"),barrel)
    for k,p in enumerate(placements):
        m,e = terminator(k)
        parts.append(replace(p,name="insert_"+NAMES[k],machine=m))
        can,_,_,face = p.machine.parts
        face.attributes.update(delivery_line=k,delivery_end="pump")
        tip = OD/2*Y+(HALF+.012)*Z
        _end(p.machine,k,can,tip,-Z,True)
        c = p.matrix()@e["face_center_m"]+p.at_m-REMOTE*X
        for j,x in enumerate((-.006,-length+.006)):
            _seat(rack,_lathe(f"source.clamp.{k}.{j}",c+x*X,X,
                [(-.002,OD/2),(-.002,rim-RADIUS),(.002,rim-RADIUS),(.002,OD/2),(-.002,OD/2)],
                "black_anodize",role="source-clamp",retains=p.name),barrel)
        pumps.append(replace(p,at_m=tuple(np.array(p.at_m)-REMOTE*X)))
    parts.append(Placement("source",rack,(0.,0.,0.)))
    return pumps


def patch(k,a,b,deck):
    """Build a jacket and its own two ferrules from the placed optical ports."""
    if any(p["kind"]!=KIND or p["radius_m"]!=FERRULE for p in (a,b)):
        raise ValueError("A delivery patch only mates with a matching optical ferrule")
    m = _machine("delivery-patch","Silica delivery patch","Removable multimode power fiber")
    ends = []
    for end,p in zip(("in","out"),(a,b)):
        at,d = map(np.asarray,(p["position"],p["direction"]))
        plug = _seat(m,_lathe(end,at,d,[(0,CLAD),(0,FERRULE),(.004,FERRULE),
            (.004,.002),(.005,.002),(.007,.0011),(.007,CLAD),(0,CLAD)],
            "stainless-steel",role="delivery-ferrule",delivery_line=k))
        _port(plug,"tip",KIND,at,-d,FERRULE,role=end)
        ends.append(at+.007*d)
    pts = np.array(relaxed_cable_route(*ends,slack_fraction=.003,samples=32,
                                       floor_y=deck+CABLE["jacket_radius_m"]))
    span = np.diff(pts,axis=0)
    sides = np.linalg.norm(span,axis=1)
    curvature = 2*np.linalg.norm(np.cross(span[1:],span[:-1]),axis=1)/(
        sides[1:]*sides[:-1]*np.linalg.norm(span[1:]+span[:-1],axis=1))
    if np.max(curvature)>1/CABLE["min_bend_m"]:
        raise ValueError("Cable needs a larger bend or more stand clearance")
    jacket = _seat(m,_tube("jacket",pts,CABLE["jacket_radius_m"],"black_anodize",
        role="delivery-guide",delivery_line=k,cable_spec=CABLE.copy(),
        length_m=route_length_m(pts)+.014,peak_curvature_per_m=float(max(curvature))),m.parts[0])
    from light_table_parts import _contact
    m.lines.append(_contact("out.seat",jacket.identity,m.parts[1].identity))
    return m


def connect(doc,deck,detent=0):
    """Bind actual sockets to removable patches. A missing mating edge opens the path."""
    from drone_thruster_pack import _turn
    if type(detent) is not int or detent not in range(-2,3):
        raise ValueError("Select a seated switch index from -2 to 2")
    for node in doc["nodes"]:
        if node.get("delivery_end")=="pump":
            node["pump_emitter"] = node.pop("emitter")
    sockets = {(n["delivery_line"],n["delivery_end"]):n["ports"][0]
               for n in doc["nodes"] if n.get("part_role")=="delivery-socket"}
    pivot = np.mean([sockets[k,"launch"]["position"] for k in range(5)],axis=0)
    turn = _turn(X,detent*72.)
    rotor = _machine("fiber-switch","Five-stop fiber selector","Lift, index and seat before enabling current")
    radius = RADIUS+.003
    ring = _seat(rotor,_lathe("ring",pivot,X,[(.002,radius),(.002,.018),(.004,.018),
        (.004,radius),(.002,radius)],"black_anodize",role="delivery-switch",
        angle_deg=detent*72.,detents_deg=[72*i for i in range(-2,3)],gap_m=SWITCH_GAP_M,segments=96))
    for slot in range(5):
        # Each ferrule moves with the ring. The output end stays in its original clamp.
        at = pivot+turn@(sockets[slot,"launch"]["position"]-pivot)
        _seat(rotor,_lathe(f"bush.{slot}",at,X,[(.002,FERRULE),(.002,.003),
            (.004,.003),(.004,FERRULE),(.002,FERRULE)],"brass",role="switch-bushing",slot=slot),ring)
    fitted = compose([Placement("selector",rotor,(0.,0.,0.))])
    doc["nodes"].extend(fitted["nodes"])
    doc["edges"].extend(fitted["edges"])
    links = []
    for k in range(len(NAMES)):
        a = sockets[k,"launch"]
        bush, = (n for n in fitted["nodes"] if n["part_role"]=="switch-bushing"
                 and np.linalg.norm(np.subtract(n["reference_position"],a["position"]))<1e-10)
        slot = bush["slot"]
        b = sockets[slot,"collimator"]
        name = "delivery_"+NAMES[slot]
        cable = compose([Placement(name,patch(k,a,b,deck),(0.,0.,0.))])
        doc["nodes"].extend(cable["nodes"])
        doc["edges"].extend(cable["edges"])
        doc["edges"].append(dict(identity=name+"/key",a=bush["identity"],b=name+"/in",
            constraint="rigid-distance",in_view=False,removable=True))
        for end,p,plug in zip(("in","out"),(a,b),cable["nodes"][:2]):
            q, = plug["ports"]
            if p["position"]!=q["position"] or not np.allclose(p["direction"],-np.array(q["direction"])):
                raise ValueError("Unseated delivery contact")
            doc["edges"].append(dict(identity=name+"/"+end+".mate",a=p["part"],b=q["part"],
                a_port=p["identity"],b_port=q["identity"],constraint="rigid-distance",
                transport_domain=KIND,in_view=False,removable=True))
        links.append(dict(channel=k,slot=slot,patch=name,wavelength_m=wavelength(k)))
    doc["delivery"] = dict(limit_w=LIMIT_W,links=links,phase_calibrated=False,detent=detent)

    for link in links:
        link.update(absorption_db_m=0.,scatter_db_m=0.,glass_absorption_per_m=0.,
                    nominal_w=kit("cps_power_w"))
        group = _channel(doc,link["channel"])
        pump = group["emitter","pump"]["pump_emitter"]
        exit_face = group["emitter","exit"]["emitter"]
        exit_face.update(profile=pump["profile"],source_placement=NAMES[link["channel"]])
        exit_face.pop("inline_profile",None)
        if "inline_profile" in pump:
            exit_face["inline_profile"] = pump["inline_profile"]
    doc["delivery"]["loss_basis"] = "Clear bulk reference. Absorption and scatter unmeasured."


def _channel(doc,k):
    slot = doc["delivery"]["links"][k]["slot"]
    return {(n["part_role"],n.get("delivery_end")):n for n in doc["nodes"]
            if n.get("delivery_line")== (slot if n.get("delivery_end") in ("exit","collimator") else k)}


def fit_driver(doc,pickup):
    """Install a finished analogue board. Retain only serializable design data."""
    from drone_delivery_mount import mount,inspect
    specs = [pickup.job.design.component_models[f"JDRV{k+1}"]["driver"] for k in range(5)]
    mount(doc,pickup.job,pickup.board)
    doc["delivery"]["drivers"] = specs
    return inspect(doc)


def board_reading(doc,commands):
    from drone_delivery_card import DriverSpec,card,measure
    from drone_delivery_mount import inspect
    import board_layout as bl
    copper = inspect(doc)
    job = card(tuple(DriverSpec(**d) for d in doc["delivery"]["drivers"]))
    if bl.fabrication_key(bl.fabrication_files(job))!=copper["fabrication_key"]:
        raise ValueError("Driver model does not match the mounted artwork")
    return measure(job,commands,lead_ohms=copper["lead_ohms"],feed_ohms=copper["feed_ohms"],
                   limit_w=doc["delivery"]["limit_w"])


def calibrate(doc,*,power=12):
    """Run after fitting or changing glass. No electrical stimulus or thermal time advance."""
    for link in doc["delivery"]["links"]:
        for field in ("glass_absorption_per_m","absorption_db_m","scatter_db_m","nominal_w"):
            if not np.isfinite(link[field]) or link[field]<0:
                raise ValueError(f"Invalid delivery coefficient {field}")
        from delivery_phase import trace
        link["optics"],_ = trace(doc,link,power)
        link["calibrated_absorption_per_m"] = link["glass_absorption_per_m"]
    return doc["delivery"]


def _mated(doc,link,parts):
    if not any(e["identity"]==link["patch"]+"/key" and
               e["a"]=="selector/bush."+str(link["slot"]) and
               e["b"]==link["patch"]+"/in" for e in doc["edges"]):
        return False
    by_id = {e["identity"]:e for e in doc["edges"] if e.get("transport_domain")==KIND}
    for end,tip in (("launch","in"),("collimator","out")):
        a, = parts["delivery-socket",end]["ports"]
        edge = by_id.get(link["patch"]+"/"+tip+".mate")
        if not edge or edge["a_port"]!=a["identity"] or edge["b_port"]!=link["patch"]+"/"+tip+".tip":
            return False
        b = next((p for n in doc["nodes"] if n["identity"]==edge["b"]
                  for p in n["ports"] if p["identity"]==edge["b_port"]),None)
        if (not b or a["kind"]!=KIND or b["kind"]!=KIND or edge["a"]!=a["part"]
            or not np.allclose(a["position"],b["position"],atol=1e-10,rtol=0)
            or not np.allclose(a["direction"],-np.asarray(b["direction"]))):
            return False
    guide = parts.get(("delivery-guide",None))
    if guide is None or guide["placement"]!=link["patch"] or guide["cable_spec"]["kind"]!=KIND:
        return False
    joined = {e["b"] if e["a"]==guide["identity"] else e["a"]
              for e in doc["edges"] if guide["identity"] in (e["a"],e["b"])}
    return all(link["patch"]+"/"+end in joined for end in ("in","out"))


def drive(doc,settings):
    """Solve both wired banks under one DC power ceiling. Fixed-resistance DC
    loads scale linearly with rail voltage, hence the square root when limited.
    Reapply the diode threshold *after* calculating the rail drop.
    """
    from scatter_spectrum import solve_programmers
    delivery = doc["delivery"]
    limit = float(delivery["limit_w"])
    if not np.isfinite(limit) or not 0<=limit<=LIMIT_W:
        raise ValueError("Invalid shared electrical limit")
    if len(delivery["links"])!=len(NAMES):
        raise ValueError("Missing bank channels")
    if any("optics" not in link for link in delivery["links"]):
        calibrate(doc)
    parts = [_channel(doc,k) for k in range(len(NAMES))]
    connected = [_mated(doc,link,p) for p,link in zip(parts,delivery["links"],strict=True)]
    if set(settings)!=set(range(len(NAMES))) or any(not 0<=s<=1 for s in settings.values()):
        raise ValueError("Supply all five drive fractions")
    commands = {k:v if connected[k] else 0. for k,v in settings.items()}
    mounted = "delivery_driver" in doc
    raw = board_reading(doc,commands) if mounted else solve_programmers(doc,commands)
    requested = raw.get("requested_w",raw["supply_w"])
    scale = 1. if mounted or requested<=limit else np.sqrt(limit/requested)
    amps,gains,channels = {},{},[]
    for k,(link,nodes) in enumerate(zip(delivery["links"],parts,strict=True)):
        if link["channel"]!=k or link["glass_absorption_per_m"]!=link["calibrated_absorption_per_m"]:
            raise ValueError("Recalibrate changed delivery optics")
        if any(not np.isfinite(link[key]) or link[key]<0 for key in
               ("nominal_w","absorption_db_m","scatter_db_m")):
            raise ValueError("Invalid launch power or fiber loss")
        amps[k] = float(raw["amps"][k]*scale)
        electrical = amps[k]*kit("cps_supply_v")*scale
        gain = laser_gain(amps[k]) if connected[k] else 0.
        nodes["emitter","pump"]["pump_emitter"]["gain"] = gain
        launch = link["nominal_w"]*gain
        load = amps[k]**2*kit("cps_supply_v")/kit("cps_supply_current_a")
        if mounted:
            dc = raw["channels"][k]
            electrical,load,launch = dc["electrical_w"],dc["load_w"],dc["optical_w"]
            nodes["emitter","pump"]["pump_emitter"]["gain"] = dc["gain"]
        if launch>load:
            raise ValueError("Specified output exceeds diode load")
        a,b = [link["optics"][end] for end in ("launch","collimator")]
        n = nodes["delivery-lens","launch"]["refractive_index"]
        fresnel = 1.-((n-1.)/(n+1.))**2
        into = launch*a["transmitted"]*fresnel
        loss = link["absorption_db_m"]+link["scatter_db_m"]
        length = nodes["delivery-guide",None]["length_m"] if connected[k] else 0.
        removed = -into*np.expm1(-np.log(10.)*.1*length*loss)
        heat = removed*link["absorption_db_m"]/loss if loss else 0.
        out = (into-removed)*fresnel
        delivered = out*b["transmitted"]
        entrance = launch*a["absorbed"]
        exit_heat = out*b["absorbed"]
        scattered = removed-heat
        rejected = launch-delivered-entrance-exit_heat-removed
        gains[k] = delivered/kit("cps_power_w")
        nodes["emitter","exit"]["emitter"]["gain"] = gains[k]
        channels.append(dict(channel=k,connected=connected[k],electrical_w=electrical,
            feed_and_regulator_w=electrical-load,diode_heat_w=load-launch,launch_w=launch,
            launch_lens_heat_w=entrance,guided_w=into,fiber_heat_w=heat,scatter_w=scattered,
            collimator_heat_w=exit_heat,rejected_w=rejected,delivered_w=delivered))
    feed = raw.get("common_feed_loss_w",0.)
    return dict(amps=amps,gains=gains,supply_w=feed+sum(row["electrical_w"] for row in channels),
                requested_w=requested,common_feed_loss_w=feed,dc=raw if mounted else None,
                rail_fraction=float(raw["rail_v"]/kit("cps_supply_v") if mounted else scale),
                channels=channels)


class MixController:
    """Five independent regulator commands. Supply measured watts from the
    last exposure. No graph stepping and no implicit photometer in a cable.
    kp, ki, kd operate on error as a fraction of rated optical power.
    """
    def __init__(self,*,kp,ki,kd):
        from regulator import ClosedLoopRegulator
        if not all(np.isfinite(x) and x>=0 for x in (kp,ki,kd)):
            raise ValueError("Use finite nonnegative regulator gains")
        self.loops = [ClosedLoopRegulator(kp,ki,0.,1.) for _ in NAMES]
        self.previous = [None]*len(NAMES)
        self.kd = kd

    def commands(self,dt_s,target_w,measured_w,*,limited=False):
        if not np.isfinite(dt_s) or dt_s<=0:
            raise ValueError("Use the positive interval between two measurements")
        signals = np.asarray([target_w,measured_w],dtype=float)
        if signals.shape!=(2,len(NAMES)) or not np.isfinite(signals).all() or (signals<0).any():
            raise ValueError("Supply five optical setpoints and five photometer readings")
        result = {}
        for k,(goal,reading) in enumerate(zip(*(signals/kit("cps_power_w")))):
            loop = self.loops[k]
            if goal==0:
                loop.reset()
                self.previous[k] = None
                result[k] = 0.
                continue
            # Differentiate the measurement to avoid a kick on mix changes.
            previous = self.previous[k]
            correction = 0. if previous is None else -self.kd*(reading-previous)/dt_s
            self.previous[k] = reading
            # Stop winding up against the upstream budget, still allow unloading.
            step = 0. if limited and goal>reading else dt_s
            result[k] = float(loop.regulate(step,goal,reading,base=goal+correction))
        return result

