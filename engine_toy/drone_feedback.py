"""Physical, unpowered feedback equipment on the studio airframe.

No call here advances Machine Sim. The resistors consume a completed member
field, and the actuator wiring is brought out to service connectors.
"""
import numpy as np
from connector_bin import _box, _lathe, idc_header, IDC_HEIGHT
from light_table_parts import _contact, _machine, _port
from machines import MachineLine
from milspec import TubeSection, damage_record
from drone_instruments import LOAD_PINS, LOADS, orders, interfaces
from drone_inventory import LEGS, location
from drone_avionics import thrusters

X,Y,Z = np.eye(3)
NOMINAL_OHM = 350.
GAUGE_FACTOR = 2.


def foil_branches(document, member_field):
    """Return the actual four passive arms of each bonded bridge for CircuitGraph.

    The mean of opposite faces rejects first-order local bending and torsion.
    The frame reports engineering shear, twice the off-diagonal tensor entry.
    Absent signed strain is an error, never a fictitious zero reading.
    """
    from circuit_graph import Branch
    row = {key:i for i,key in enumerate(member_field["identities"])}
    for n in document["nodes"]:
        if n.get("part_role") != "bonded-strain-gauge":
            continue
        g = n["gauge"]
        i = row[g["member"]]
        ax = float(member_field["axial_strain"][i])
        shear = float(member_field["shear_strain_y"][i])
        angle = np.radians(g["angle_deg"])
        c,s = np.cos(angle),np.sin(angle)
        strain = ax*(c*c-g["poisson"]*s*s) + shear*s*c
        yield Branch(n["identity"],*g["nets"],"resistor",
                     g["nominal_ohm"]*(1.+g["factor"]*strain))


def _pos(n):
    return np.asarray(n["reference_position"],float)


def _terminal(part, name, at, direction, role):
    _port(part,name,"electrical-contact",at,direction,.00025,mating=False,role=role)
    return part.ports[-1]


def _lead(m,name,a,b,net,**attrs):
    m.lines.append(MachineLine(name,a.part,b.part,constraint="electrical",radius=.00015,
                   circuit_identity=net,material="copper",attributes=dict(
                       a_port=a.identity,b_port=b.identity,in_view=False,
                       structural_participation=False,**attrs)))


def _header(m,tag,parent,at,u,n,signals):
    pieces = idc_header(tag,at,u,n,pins=len(signals))
    for i,p in enumerate(pieces):
        p.mass_kg = .002 if not i else .00004
        m.parts.append(p)
        m.lines.append(_contact(p.identity+".seat",pieces[0].identity if i else parent,p.identity))
    ports = {}
    for i,(pin,key) in enumerate(zip(pieces[3:],signals,strict=True),1):
        pin.attributes.update(pin_number=i,signal=key)
        ports[key] = _terminal(pin,"contact",np.asarray(pin.position)+.0026*n,n,key)
    return ports


def _web(m,tag,root,load,base,axis,radial,length,radius,wall,contacts,q,masters):
    """Metering tube and two opposite-face bridges on one supported web."""
    stem = tag+f".web{q}"
    tangent = np.cross(radial,axis)
    section = TubeSection(radius*2,wall)
    profile = [(0.,radius-wall),(0.,radius),(length,radius),
               (length,radius-wall),(0.,radius-wall)]
    web = _lathe(stem,base,axis,profile,"steel-shaft",role="metering-web",
                 segments=32,mass_kg=section.area_m2*length*section.mat.density_kg_m3)
    m.parts.append(web)
    m.lines.append(_contact(stem+".bond",root,stem))
    shoes = []
    for end,owner,point in (("fixed",root,base),("live",load,base+length*axis)):
        shoe = _lathe(stem+"."+end,point,axis,
                      [(-.00015,0.),(-.00015,radius*1.1),(.00015,radius*1.1),(.00015,0.)],
                      "steel-shaft",role="flexure-weld",mass_kg=.00002,solver_condensed_into=masters[owner])
        m.parts.append(shoe)
        m.lines.append(_contact(shoe.identity+".weld",owner,shoe.identity))
        shoes.append(shoe.identity)
    member = stem+".member"
    m.lines.append(MachineLine(member,*shoes,constraint="rigid-distance",radius=radius,
                   material="steel-shaft",circuit_identity="structure",
                   attributes=dict(in_view=False,rest_length=length,section_up=radial.tolist(),
                                   rigid=False,damage=damage_record(section,length))))
    nu = section.mat.youngs_pa/(2.*section.mat.shear_pa)-1.
    for kind,angles,lane in (("AX",(0.,90.,90.,0.),-.21),("SH",(45.,-45.,-45.,45.),.21)):
        ch = kind+str(q)
        # R1/R2 and R3/R4 form the two voltage dividers. Orient the positive
        # midpoint so increasing axial tension increases Vplus - Vminus.
        pairs = (("VCC",ch+"-"),(ch+"-","LOGIC_RETURN"),
                 ("VCC",ch+"+"),(ch+"+","LOGIC_RETURN"))
        for j,(theta,pair) in enumerate(zip(angles,pairs,strict=True)):
            side = 1 if j<2 else -1
            centre = base+(.5+lane)*length*axis+side*(radius+.000012)*radial
            centre += (1 if j%2 else -1)*radius*.33*tangent
            c,s = np.cos(np.radians(theta)),np.sin(np.radians(theta))
            along = axis*c+tangent*s
            across = np.cross(side*radial,along)
            nets = [tag+"."+k for k in pair]
            part = _box(stem+f".{kind}.R{j+1}",centre,(.22*radius,.112*radius,.000012),
                        [along,across,side*radial],"copper",role="bonded-strain-gauge",mass_kg=.000001,
                        gauge=dict(member=member,angle_deg=theta,poisson=nu,channel=ch,
                                   nominal_ohm=NOMINAL_OHM,factor=GAUGE_FACTOR,nets=nets))
            m.parts.append(part)
            m.lines.append(_contact(part.identity+".bond",web.identity,part.identity))
            for i,signal in enumerate(pair):
                pin = _terminal(part,str(i+1),centre+(.44*i-.22)*radius*along,side*radial,signal)
                _lead(m,part.identity+f".p{i+1}",pin,contacts[signal],nets[i])
    return dict(member=member,centre_m=(base+.5*length*axis).tolist(),
                axial=axis.tolist(),tangent=tangent.tolist(),channels=[f"AX{q}",f"SH{q}"])


def _instrument(m,tag,node,parent,edge,at,axis,u,dock):
    """The two flanges are connected ONLY through four elastic webs."""
    v = np.cross(axis,u)
    # The stator is below the fixed crown. Jet outlets point away from the hull.
    outer,bore,pitch,radius,wall,length = ((.055,.046,.0505,.00225,.00032,.008) if dock
                                  else (.0105,.004,.0073,.0015,.00020,.004))
    def flange(suffix,p):
        ring = _lathe(tag+"."+suffix,p,axis,[(0.,bore),(0.,outer),(.001,outer),(.001,bore),(0.,bore)],
                      "stainless-steel",role="load-flange",segments=64,
                      mass_kg=float(np.pi*(outer**2-bore**2)*.001*7800.))
        m.parts.append(ring)
        return ring.identity
    base = at-(length+.002)*axis
    fixed = flange("fixed",base)
    live = flange("live",at-.001*axis)
    m.lines.append(_contact(fixed+".seat",parent["identity"],fixed))
    edge["a"] = live
    # Header on the fixed side, outside the metering circle and fluid bore.
    header_at = base+u*(outer+.012)
    normal = -axis
    if parent["part_role"] == "thruster-pod":
        header_at = _pos(parent)+u*parent["body_half_extent_m"][1]
        normal = u
    if parent["part_role"] != "thruster-pod":
        bracket = _box(tag+".tab",header_at-.0005*normal-.008*u,(.016,.012,.0005),
                       [v,u,normal],"fr4-laminate",role="load-connector-tab",mass_kg=.0014)
        m.parts.append(bracket)
        m.lines.append(_contact(bracket.identity+".seat",fixed,bracket.identity))
        anchor = bracket.identity
    else:
        anchor = parent["identity"]
    head = _header(m,tag+".J",anchor,header_at,v,normal,LOAD_PINS)
    for sense,supply in (("EXC_SENSE+","VCC"),("EXC_SENSE-","LOGIC_RETURN")):
        _lead(m,tag+"."+sense,head[sense],head[supply],tag+"."+supply)
    webs = []
    for q in range(4):
        angle = np.pi*(.25+.5*q)
        radial = np.cos(angle)*u+np.sin(angle)*v
        webs.append(_web(m,tag,fixed,live,base+.001*axis+pitch*radial,axis,radial,
                         length,radius,wall,head,q,{fixed:parent["identity"],live:node["identity"]}))
    return dict(load=node["identity"],support=parent["identity"],fixed=fixed,live=live,stations=webs,
                header=tag+".J",mouth_m=(header_at+IDC_HEIGHT*normal).tolist(),
                frame=[v.tolist(),np.cross(normal,v).tolist(),normal.tolist()],
                pins=[head[k].identity for k in LOAD_PINS])


def _reduce(n,ratio):
    for key in ("mass_kg","thermal_capacity_j_k"):
        n[key] *= ratio


def _instruments(m,prefix,nodes,parents):
    stations = {}
    by_name = {n["thruster_id"]:n for n in nodes.values() if "thruster_id" in n}
    for name,key in zip(thrusters(),LOADS[:-1],strict=True):
        node = by_name[name]
        axis,at = np.array(node["lathe_axis"]),_pos(node)
        edge = parents[node["identity"]]
        if name.startswith("rcs_"):
            # Original pod buried the rear 8 mm of the nozzle. Preserve its
            # rear face, leaving 6 mm in front for the live cartridge.
            parent = nodes["rcs_pod_"+name[4:]]
            h = parent["body_half_extent_m"]
            cut = h[0] - float((_pos(node)-_pos(parent))@axis) + .006
            _reduce(parent,1.-cut/(2*h[0]))
            h[0] -= .5*cut
            parent["reference_position"] = (_pos(parent)-.5*cut*axis).tolist()
        else:
            parent = nodes[edge["a"].split(".")[-1]]
            if parent.get("part_role") not in ("lift-saddle","retro-saddle"):
                raise ValueError("Fit the structural rings before the load cartridges")
            # Replace the solid saddle by the actual bored support flange.
            if not np.allclose(_pos(parent)+.006*axis,at,atol=1e-9,rtol=0.):
                raise ValueError("Changed nozzle shoulder "+name)
            profile = np.asarray(parent["lathe_profile_m"])
            r = max(profile[:,1])
            vol = np.pi/3.*np.sum(np.diff(profile[:,0])*(profile[:-1,1]**2+
                    profile[:-1,1]*profile[1:,1]+profile[1:,1]**2))
            _reduce(parent,np.pi*.001*(r*r-.004**2)/vol)
            parent["lathe_profile_m"] = [[-.001,.004],[-.001,r],[0.,r],[0.,.004],[-.001,.004]]
            parent["body_half_extent_m"][2] = .0005
        u = Y-axis*axis[1]
        u /= np.linalg.norm(u)
        if name.startswith("lift_"):
            u = -u
        stations[key] = _instrument(m,prefix+key,node,parent,edge,at,axis,u,False)
    stator = nodes["hub.stator"]
    stations["DOCK"] = _instrument(m,prefix+"DOCK",stator,nodes["cap_bottom"],
                          parents[stator["identity"]],_pos(stator)+.040*Y,-Y,Z,True)
    for key,record in stations.items():
        record["card"] = location(orders()[key])
    return stations



def _struts(m,prefix,nodes,parents):
    """A spring and damper inside each translating leg. Retain the whole
    deployment guide, with an independent compressible stroke at the toe.
    """
    legs = {}
    for i,leg in enumerate(LEGS,1):
        stem = "leg_"+leg+"_"
        mount,sleeve,rod,pad = [nodes[stem+k] for k in ("mount","sleeve","shaft","pad")]
        axis = np.array(rod["joint"]["axis"])
        base,tip = _pos(rod),_pos(pad)+.050*axis
        pad["reference_position"] = tip.tolist()
        length = float((tip-base)@axis)
        tag = prefix+f"L{i}"
        # A bored sleeve and shaft enclose a sliding follower on the foot.
        # 30 mm compression is independent of the 115 mm deployment stroke.
        stroke = .030
        r = .004
        body = .136
        rod["lathe_profile_m"] = [[0.,0.],[0.,.006],[body,.006],[body,r],
                                  [body-.055,r],[body-.055,0.],[0.,0.]]
        rod["body_half_extent_m"][2] = body/2
        if float((_pos(sleeve)-base)@axis)+.132-rod["joint"]["limit_m"][1] < .015:
            raise ValueError("Insufficient guide at full extension")
        # Two replaceable guides near the mouth. The first starts 116 mm
        # from the sleeve datum, after the parked rod's full travel.
        sleeve["lathe_profile_m"] = [[0.,.0125],[.126,.0125],[.132,.010],
            [.132,.0075],[.115,.0075],[.115,.0065],[0.,.0065],[0.,.0125]]
        for index,dist in enumerate((.116,.126)):
            point = _pos(sleeve)+axis*dist
            if (point-base)@axis < rod["joint"]["limit_m"][1] or (point-base)@axis+.006 > body:
                raise ValueError("Rod withdraws from guide "+leg)
            guide = _lathe(tag+f".bush{index}",point,axis,[(0.,.00605),(0.,.0075),
                (.006,.0075),(.006,.00605),(0.,.00605)],"brass",role="landing-guide-bushing",
                mass_kg=.00315,diametral_clearance_m=.0001)
            m.parts.append(guide)
            m.lines.append(_contact(guide.identity+".seat",sleeve["identity"],guide.identity))
        follower = _lathe(tag+".piston",base+length*axis,axis,[(-.054,0.),(-.054,.0038),(0.,.0038),(0.,0.)],
                          "steel-shaft",role="landing-shock-piston",mass_kg=.019,
                          joint=dict(type="prismatic",axis=axis.tolist(),limit_m=[-stroke,0.]))
        m.parts.append(follower)
        parents[sleeve["identity"]]["a"] = mount["identity"]
        parents[rod["identity"]].update(a=sleeve["identity"],constraint="single-axis-slider",
                slide_axis=axis.tolist(),stroke_m=rod["joint"]["limit_m"][1])
        parents[pad["identity"]]["a"] = follower.identity
        for key in ("charge_plus","charge_return"):
            if stem+key in nodes:
                contact = nodes[stem+key]
                contact["reference_position"] = (_pos(contact)+.050*axis).tolist()
                parents[contact["identity"]]["a"] = pad["identity"]
        # Preliminary spring selection at the original 9.166 kg dry design
        # point. Three equal reactions, 20 mm static sag along the sliders.
        vertical = abs(axis[1])
        k = 9.166*9.80665/(3.*vertical*.020)
        critical = 2*np.sqrt(k*9.166/(3*vertical**2))
        spring = MachineLine(tag+".shock",rod["identity"],follower.identity,
            constraint="spring-damper",radius=r,material="steel-shaft",circuit_identity="structure",
            attributes=dict(in_view=False,rest_length=length,slide_axis=axis.tolist(),stroke_m=stroke,
                            spring_rate_n_per_m=k,linear_damping_n_s_per_m=.45*critical,
                            compression_damping_n_s_per_m=.45*critical,
                            rebound_damping_n_s_per_m=.7*critical))
        m.lines.append(spring)
        from armature import ElectricLinearActuator
        ram = ElectricLinearActuator(identity=tag+".acme",stroke_m=rod["joint"]["limit_m"][1],
            lead_m=.002,motor_torque_nm=.01,motor_rated_rpm=600.,screw_kind="acme")
        radial = np.cross(axis,Y)
        radial /= np.linalg.norm(radial)
        d = np.cross(axis,radial)
        motor = _lathe(tag+".motor",_pos(mount),-axis,[(0.,.009),(.025,.009)],
                       "stainless-steel",role="landing-screw-motor",mass_kg=.025,drives_joint=rod["identity"])
        motor.actuator = ram
        pot = _box(tag+".pot",_pos(sleeve)+.062*axis+.014*d,(.003,.0015,.061),
                   [radial,d,axis],"black-nylon",role="linear-feedback-potentiometer",mass_kg=.006,
                   wiper_joint=rod["identity"],track_ohm=10000.,mechanical_limits_m=rod["joint"]["limit_m"])
        for part in (motor,pot):
            m.parts.append(part)
            m.lines.append(_contact(part.identity+".seat",mount["identity"] if part is motor else sleeve["identity"],part.identity))
        for j,k in enumerate(("drive-plus","drive-return")):
            _terminal(motor,k,_pos(mount)-.025*axis+(2*j-1)*.002*radial,-axis,k)
        for j,k in enumerate(("VREF","wiper","LOGIC_RETURN")):
            _terminal(pot,k,np.asarray(pot.position)-.061*axis+(j-1)*.0015*radial,-axis,k)
        legs[f"L{i}"] = dict(joint=rod["identity"],damper=spring.identity,motor=motor.identity,pot=pot.identity,
                            feedback=[p.identity for p in pot.ports],winding=[p.identity for p in motor.ports],
                            deployment_m=rod["joint"]["limit_m"][1],compression_m=stroke)
    return legs


def _arms(m,prefix,nodes,parents):
    from automation import POT_GEARBOX,POT_MOTOR
    from drone_thruster_pack import _motor
    arms = {}
    for side,sign in (("left",-1),("right",1)):
        stem = "grasper_"+side+"_"
        for item,owner in (("upper_inner","upper_outer"),("elbow_pin","upper_outer"),
                           ("tendon","forearm"),("wrist","forearm"),
                           ("jaw_upper_tip","jaw_upper_base"),("jaw_lower_tip","jaw_lower_base")):
            parents[nodes[stem+item]["identity"]]["a"] = nodes[stem+owner]["identity"]
        for item,owner in (("upper_outer","shoulder_pin"),("forearm","elbow_pin"),
                           ("jaw_upper_base","wrist"),("jaw_lower_base","wrist")):
            node = nodes[stem+item]
            joint = node["joint"]
            a = np.asarray(joint["axis"])
            pivot = _pos(node)+np.asarray(joint["origin_offset"])
            # Jaw motors occupy opposite cheeks of the clevis.
            d = a*sign*(-1 if item=="jaw_lower_base" else 1)
            cross = np.cross(d,Y)
            reach = .017 if item.startswith("jaw") else .026
            code = f"A{len(arms)+1}"
            tag = prefix+code
            anchor = nodes[stem+owner]["identity"]
            parents[node["identity"]].update(a=anchor,constraint="pinned-clevis",
                        joint_axis=a.tolist(),joint_origin_m=pivot.tolist())
            gear = _box(tag+".gear",pivot+(reach+.004)*d,POT_GEARBOX,[Y,cross,d],
                        "black_matte_paint",role="servo-gearbox",mass_kg=.008)
            axle = _lathe(tag+".output",pivot,d,[(0.,.002),(reach,.002)],"steel-shaft",
                          role="servo-output-shaft",mass_kg=.002,drives_joint=node["identity"])
            radius,length = POT_MOTOR
            can = _lathe(tag+".motor",pivot+(reach+.008)*d,d,[(0.,radius),(length,radius)],
                         "stainless-steel",role="servo-motor",mass_kg=.020,drives_joint=node["identity"])
            can.actuator = _motor(tag+".winding")
            pot = _lathe(tag+".pot",pivot+(reach-.004)*d,d,[(0.,.005),(.004,.005)],
                         "black-nylon",role="servo-feedback-potentiometer",mass_kg=.003,
                         wiper_joint=node["identity"],mechanical_limits_deg=joint["limit_deg"],
                         track_ohm=10000.)
            for p,host in ((gear,anchor),(axle,gear.identity),(can,gear.identity),(pot,gear.identity)):
                m.parts.append(p)
                m.lines.append(_contact(p.identity+".seat",host,p.identity))
            for j,k in enumerate(("drive-plus","drive-return")):
                _terminal(can,k,pivot+(reach+.008+length)*d+(2*j-1)*.002*Y,d,k)
            for j,k in enumerate(("VREF","wiper","LOGIC_RETURN")):
                _terminal(pot,k,pivot+(reach-.002)*d+.005*Y+(j-1)*.0015*cross,Y,k)
            arms[code] = dict(joint=node["identity"],motor=can.identity,pot=pot.identity,
                              feedback=[p.identity for p in pot.ports],winding=[p.identity for p in can.ports])
    return arms


def fit(doc):
    """Fit the instruments once, after all studio placement transforms."""
    if "feedback" in doc:
        raise ValueError("Feedback cartridges already fitted")
    prefix, = (n["identity"].removesuffix("hull_lower") for n in doc["nodes"]
               if n.get("placement")=="craft" and n["identity"].endswith(".hull_lower"))
    nodes = {n["identity"][len(prefix):]:n for n in doc["nodes"] if n["identity"].startswith(prefix)}
    parents = {e["b"]:e for e in doc["edges"] if e.get("circuit_identity")=="structure"}
    prefix += "feedback."
    m = _machine(prefix+"assembly","Load and position instrumentation","Unpowered wiring inspection.")
    loads = _instruments(m,prefix,nodes,parents)
    legs = _struts(m,prefix,nodes,parents)
    arms = _arms(m,prefix,nodes,parents)
    channels = list(interfaces())
    for i,record in enumerate((*arms.values(),*legs.values()),30):
        record["interface"] = channels[i]
    from drone_looms import install
    looms = install(m,prefix,nodes,loads,arms,legs)
    from drone_slip import arm_rims
    looms["rings"] = arm_rims(m,prefix,nodes,looms)
    extra = m.build_graph()
    groups = {**{tag:"arms" for tag in (*arms,"left","right")},
              **{tag:"gear" for tag in (*legs,"gear")},"DOCK":"dock",
              "graspers":"rim","pickups":"fixed-rim"}
    for key,record in loads.items():
        if key!="DOCK":
            groups[key] = nodes[record["load"].removeprefix(prefix.removesuffix("feedback."))]["thruster_id"].split("_")[0]
    for node in extra["nodes"]:
        node["placement"] = "craft"
        group = groups[node["identity"].removeprefix(prefix).split(".")[0]]
        node["feedback_assembly"] = group
        if group in ("arms","rim"):
            node["carrier"] = nodes["grasper_left_turret"]["carrier"]
    doc["nodes"].extend(extra["nodes"])
    doc["edges"].extend(extra["edges"])
    doc["feedback"] = dict(loads=loads,legs=legs,arms=arms,looms=looms)
    return doc["feedback"]

