"""Stereo hub, absolute encoder and stationary actuator carriers."""
import numpy as np
from connector_bin import _box,_lathe
from light_table_parts import _machine,_contact
from drone_optical_pod import housing_plate,SS,SKIN,MM
from drone_slip import rim,_records,_land,_wire
from drone_thruster_pack import _joint,_turn
from scatter_cluster import X,Y,Z,_seat

from drone_spin import EYE_M


STOP_M = 80.e-6
# Nominal small-signal dynamic modulus and viscosity for the pad stock.
# These are design inputs to sweep, not measured properties of this build.
MODULUS_PA, VISCOSITY_PA_S = 1.e6, 600.


def collar(m,guide,clamp):
    """Four independent radial pads, encircling snubbers and an external flex bus."""
    from machines import MachineLine
    from connector_bin import _tube
    def turn(key,lo,hi,ri,ro,mat,role,host,rho=2700.,**attrs):
        section = np.array([(lo,ri),(lo,ro),(hi,ro),(hi,ri),(lo,ri)])*MM
        return _seat(m,_lathe("drive."+key,guide,X,section,mat,role=role,segments=96,
            mass_kg=rho*np.pi*(hi-lo)*(ro**2-ri**2)*MM**3,**attrs),host)
    col = turn("collar",1.55,9.,3.58,3.68,SKIN,"barrel-clamp",clamp)
    inner = turn("bus",1.65,4.37,3.68,3.95,"fr4-laminate","actuator-flex",col,1850.)
    shell = turn("armor",4.55,8.98,4.28,4.92,SKIN,"collar-armor",None)
    for i,(lo,hi) in enumerate(((4.55,4.86),(8.61,8.98))):
        turn("stop"+str(i),lo,hi,3.68+STOP_M/MM,4.28,SS,"collar-limit",shell,7900.,travel_m=STOP_M)
    length,width,depth = .60*MM,1.6*MM,3.2*MM
    for i,d in enumerate((Y,Z,-Y,-Z)):
        tangent = np.cross(X,d)
        base = guide+.00674*X
        # Sector faces match the two cylindrical lands.
        a = np.linspace(-width/(2*.00398),width/(2*.00398),17)
        face = np.cos(a[:,None])*d+np.sin(a[:,None])*tangent
        loop = np.vstack((3.68*face,4.28*face[::-1]))
        pad = housing_plate(m,"drive.pad"+str(i),base/MM,loop,[],depth/MM,SKIN,
                            "isolation-pad",shell)
        pad.material = "elastomer"
        pad.mass_kg = width*length*depth*1100.
        k,c = [value*width*depth/length for value in (MODULUS_PA,VISCOSITY_PA_S)]
        m.lines.append(MachineLine(f"drive.damper{i}",col.identity,pad.identity,
            constraint="spring-damper",radius=.0003,material="elastomer",circuit_identity="structure",
            attributes=dict(in_view=False,slide_axis=d.tolist(),stroke_m=STOP_M,rest_length=length,
                spring_rate_n_per_m=k,linear_damping_n_s_per_m=c,compression_damping_n_s_per_m=c,
                rebound_damping_n_s_per_m=c)))
        # Shoes react into the fixed outer collar, never across the rotary joint.
        foot = _seat(m,_box(f"drive.foot{i}",base+.00534*d,(.00063,.00042,.00036),
              [X,d,tangent],SKIN,role="collar-foot"),shell)
        m.lines.append(_contact(f"drive.foot{i}.pad",foot.identity,clamp.identity))
    for i,name in enumerate(("logic","feedback","ACT+","ACT-")):
        _land(inner,name,guide+.00165*X+.00382*(_turn(X,45.+90.*i)@Y),-X,name)


def harmonic(doc,rpm,mass_kg,unbalance_kg_m,*,damping_scale=1.,stiffness_scale=1.,lost=()):
    """One frequency per speed. Force/current, velocity/potential mobility analogy.

    Small-signal lateral response of one end support. No contact response is
    inferred once a stop is reached. The rear support, shaft modes, drive
    harmonics and bearing nonlinearities are outside this estimate.
    """
    from circuit_graph import Branch,CircuitGraph
    if (not np.isfinite([rpm,mass_kg,unbalance_kg_m,damping_scale,stiffness_scale]).all() or
            min(rpm,mass_kg,stiffness_scale)<=0 or min(unbalance_kg_m,damping_scale)<0):
        raise ValueError("Invalid steady harmonic load")
    pads = [e for e in doc["edges"] if e.get("constraint")=="spring-damper" and
            e["identity"].split("/")[-1].startswith("drive.damper")]
    if len(pads)!=4:
        raise ValueError("Select exactly one fitted collar")
    hz = rpm/60.
    omega = 2*np.pi*hz
    force = unbalance_kg_m*omega**2
    # Two orthogonal sinusoidal components of a rotating unbalance.
    axes = [np.array(pads[i]["slide_axis"]) for i in (0,1)]
    stroke = min(p["stroke_m"] for p in pads)
    displacement = []
    loads = []
    for axis,ph in zip(axes,(1.,-1j)):
        network = [Branch("moving","support","shaft","capacitor",mass_kg)]
        k,c = 0.,0.
        for i,p in enumerate(pads):
            if i in lost:
                continue
            projection = np.dot(p["slide_axis"],axis)**2
            if projection<1e-15:
                continue
            kp = stiffness_scale*p["spring_rate_n_per_m"]*projection
            cp = damping_scale*p["linear_damping_n_s_per_m"]*projection
            network.extend((Branch(f"k{i}","support","shaft","inductor",1/kp),
                            Branch(f"c{i}","support","shaft","conductance",cp)))
            k,c = k+kp,c+cp
        graph = CircuitGraph("radial",tuple(network),ports=("support","shaft"))
        v = graph.solve(hz,reference="support",injected={"shaft":force*ph})["shaft"]
        x = v/(1j*omega)
        displacement.append(x)
        loads.append(abs(x*(k+1j*omega*c)))
    matrix = np.column_stack((np.real(displacement),-np.imag(displacement)))
    peak = float(np.linalg.svd(matrix,compute_uv=False)[0])
    return dict(rpm=rpm,force_n=force,travel_um=peak*1.e6,stop_um=stroke*1.e6,
                within_travel=bool(peak<stroke),support_n=max(loads) if peak<stroke else None,
                unbalance_g_mm=unbalance_kg_m*1.e6,axes_um=[[q.real*1.e6,q.imag*1.e6] for q in displacement])



# One turned drum with one open register. The fixed bushing extends past
# the most forward focus setting (7 + 11.6 mm) even with the nose off.
SHELL_RX = ((13.65,18.45),(13.65,20.1),(18.8,22.5),(44.65,22.5),
            (45.45,21.7),(45.45,20.55),(44.65,20.55),(44.65,21.25),
            (19.35,21.25),(18.95,18.45),(13.65,18.45))
COLLAR_RX = ((4.5,5.78),(4.5,17.25),(18.95,17.25),(18.95,3.58),
             (14.,3.58),(14.,5.78),(4.5,5.78))


def armor(m,*,nose=True):
    """Stock, focus suspension and bearing outers stay with the collector."""
    def body(key,profile,role,parent=None,material=SKIN,fixed=True):
        return _seat(m,_lathe(key,np.zeros(3),X,MM*np.array(profile),material,role=role,
                   segments=144,stationary=fixed),parent)
    stock=body("armor.stock",COLLAR_RX,"collar-stock")
    collar(m,.005*X,stock)
    for p in m.parts:
        p.attributes["stationary"]=True
    if not nose:
        return stock
    for i,(a,b) in enumerate(((13.65,14.85),(17.75,18.95))):
        body("armor.race"+str(i),[(a,17.25),(a,18.45),(b,18.45),(b,17.25),(a,17.25)],
             "drum-bearing",stock,SS)
    shell=body("armor.shell",SHELL_RX,"mirror-block",fixed=False)
    _joint(shell,np.zeros(3),X,"head_roll")
    shell.attributes["joint"].update(type="continuous",continuous_rotation=True,limit_deg=[0.,360.])
    shell.attributes.update(register_m=.02125,service_parent=stock.identity)
    for i in range(2):
        edge=_contact("armor.journal"+str(i),"armor.race"+str(i),shell.identity)
        edge.constraint="revolute"
        edge.attributes.update(axis=X.tolist(),continuous_rotation=True)
        m.lines.append(edge)
    return shell
