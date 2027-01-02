"""Dorsal thrust ring and ventral, camera-indexed slewing bearing for the survey drone."""
import numpy as np
from connector_bin import _lathe, _box
from drone_scan import HEADS
from machines import MachinePart
from drone_thruster_pack import _joint, _turn
from light_table_parts import _contact, ALUMINIUM_KG_M3, STEEL_KG_M3
from burst import SOLID_DENSITY
from scatter_cluster import _seat, X, Y, Z

SHOULDER_RADIUS = .217
BEARING_FLOOR = -.187


def _move(part, centre, rotation, displacement):
    """Rigid change of basis for the complete subassembly including local hinge frames."""
    a = part.attributes
    part.position = tuple(centre+rotation@(np.asarray(part.position)-centre+displacement))
    for key in ("lathe_axis","lathe_u","box_axes"):
        if key in a:
            a[key] = (np.array(a[key])@rotation.T).tolist()
    if part.ports:
        raise ValueError(f"Update port and harness transforms for {part.identity}")
    if "joint" in a:
        for key in ("axis","origin_offset"):
            a["joint"][key] = (rotation@a["joint"][key]).tolist()


def index_arms(machine, camera):
    """Index on the fixed head boresights. Operates on a fitted airframe before composition."""
    ring, = (p for p in machine.parts if p.part_role=="grasper-carrier")
    a = ring.attributes
    if camera not in a["detents_deg"]:
        raise ValueError("Only a horizontal camera has a grasper detent")
    joint = a["joint"]
    target = a["detents_deg"][camera]
    turn = _turn(Y,target-joint["value_deg"])
    centre = np.asarray(ring.position)
    for part in machine.parts:
        if part.attributes.get("carrier")==ring.identity:
            _move(part,centre,turn,np.zeros(3))
    joint["value_deg"] = target
    a["work_camera"] = camera


def fit(machine, camera="forward"):
    """Fit once, retaining the course airframe's part IDs, pod axes and arm articulation."""
    parts = {p.identity.rsplit(".",1)[-1]:p for p in machine.parts}
    lower,upper = parts["hull_lower"],parts["hull_upper"]
    origin = np.array(lower.position)
    prefix = lower.identity.removesuffix("hull_lower")
    def turned(name,parent,at,profile,material,role,axis=Y,segments=96,**attrs):
        # Integrate the signed first moment of a closed radial section.
        z,r = np.array(profile).T
        volume = np.pi/3*abs(np.sum((r+np.roll(r,1))*(z*np.roll(r,1)-np.roll(z,1)*r)))
        density = {"aluminium":ALUMINIUM_KG_M3,"black_anodize":ALUMINIUM_KG_M3,
                   "stainless-steel":STEEL_KG_M3,"blackened_steel":STEEL_KG_M3,
                   "brass":SOLID_DENSITY["brass"]}[material]
        return _seat(machine,_lathe(prefix+name,origin+at,axis,profile,material,mass_kg=volume*density,
            role=role,segments=segments,**attrs),parent)

    def mount(part,parent):
        edge, = (e for e in machine.lines if e.a==lower.identity and e.b==part.identity
                 and e.circuit_identity=="structure")
        edge.a = parent.identity

    def bracket(name,parent,role,points,width):
        vertices = np.array(points)
        mid = vertices.mean(0)
        area = .5*np.linalg.norm(np.cross(vertices-mid,np.roll(vertices-mid,1,axis=0)).sum(0))
        return _seat(machine,MachinePart(prefix+name,"structural-member",tuple(origin+mid),
            tuple(np.max(abs(vertices-mid),axis=0)+width/2),mass_kg=width*area*ALUMINIUM_KG_M3,
            material="aluminium",part_role=role,
            attributes=dict(shape="panel",panel_corners_m=(vertices-mid).tolist(),
                            panel_thickness_m=width)),parent)

    def shoe(name,parent,role,foot,normal,axis,radius,height):
        # Extrude a trapezoid, its sloped mounting plane normal to the bell.
        along = axis-normal*(axis@normal)
        along /= np.linalg.norm(along)
        slope = (axis@along)/(axis@normal)
        seat = foot+height*normal
        r = radius*along
        pad = bracket(name,parent,role,[foot-r,foot+r,seat+r-radius*slope*normal,
                                       seat-r+radius*slope*normal],2*radius)
        return pad,seat

    def skin(hull,y):
        ys,rs = np.array(hull.attributes["lathe_profile_m"]).T
        return float(np.interp(y,ys,rs))

    # Dorsal load path. Trace the actual turned hull under the annulus.
    low,high = .160,.180
    outer = [(low,.144),(.162,.147),(.166,.147),(.167,.144),(.175,.144),
             (.176,.147),(.179,.147),(high,.145)]
    inside = [(y,r) for y,r in upper.attributes["lathe_profile_m"] if low<y<high]
    profile = [(low,skin(upper,low)),*outer,(high,skin(upper,high)),*inside[::-1]]
    thrust = turned("retro_ring",upper,np.zeros(3),profile+[profile[0]],
                    "aluminium","retro-load-ring")
    for i in range(12):
        turn = _turn(Y,30*i)
        turned(f"retro_stud_{i}",thrust,turn@(.133*Z)+high*Y,
            [(0,0),(0,.0045),(.003,.0045),(.003,0)],"blackened_steel","retro-stud",segments=6)
    for side in ("left","right"):
        bell = parts["nozzle_retro_"+side]
        axis = np.asarray(bell.attributes["lathe_axis"])
        radial = np.asarray(bell.position)-origin
        radial[1] = 0.
        foot = high*Y+.126*radial/np.linalg.norm(radial)
        # Machine the upper face of a boss normal to the existing nozzle axis.
        pad,seat = shoe("retro_boss_"+side,thrust,"retro-boss",foot,Y,axis,.014,.005)
        ferrule = turned("retro_seat_"+side,pad,seat,
            [(0,0),(0,.013),(.005,.013),(.006,.01125),(.006,0)],
            "stainless-steel","retro-saddle",axis=axis,segments=32)
        bell.position = tuple(origin+seat+.006*axis)
        bell.attributes["thruster_arm_m"] = (np.asarray(bell.position)-origin).tolist()
        mount(bell,ferrule)

    # Three webs occupy the gaps between the three undercarriage struts.
    race = turned("slew_race",None,np.zeros(3),[
        (-.172,.181),(-.172,.206),(-.169,.206),(-.169,.194),(-.163,.194),
        (-.163,.181),(-.172,.181)],"stainless-steel","grasper-fixed-race")
    for i,angle in enumerate((60.,180.,-60.)):
        basis = _turn(Y,angle)
        radial = basis@Z
        web = bracket(f"slew_web_{i}",lower,"bearing-web",
            [r*radial+y*Y for y,r in [(-.171,skin(lower,-.171)),(-.171,.181),
              (-.163,.181),(-.163,skin(lower,-.163))]],.026)
        machine.lines.append(_contact(web.identity+".outer",web.identity,race.identity))
    # Inner fixed ledge carries lift. The outer bearing and both shoulder
    # clevises must pass these four stations at every azimuth.
    for tag in ("fl","fr","rl","rr"):
        bell = parts["nozzle_lift_"+tag]
        radial = np.asarray(bell.position)-origin
        radial[1] = 0.
        radial /= np.linalg.norm(radial)
        axis = np.asarray(bell.attributes["lathe_axis"])
        anchor = .158*radial-.180*Y
        yoke = bracket("lift_yoke_"+tag,race,"lift-yoke",
            [r*radial+y*Y for y,r in [(-.172,.142),(-.172,.188),(-.180,.188),(-.180,.142)]],.032)
        pad,seat = shoe("lift_boss_"+tag,yoke,"lift-boss",anchor,-Y,axis,.016,.010)
        ferrule = turned("lift_seat_"+tag,pad,seat,
            [(0,0),(0,.015),(.004,.015),(.006,.0125),(.006,0)],
            "stainless-steel","lift-saddle",axis=axis,segments=32)
        bell.position = tuple(origin+seat+.006*axis)
        bell.attributes["thruster_arm_m"] = (np.asarray(bell.position)-origin).tolist()
        mount(bell,ferrule)
    liner = turned("slew_liner",race,np.zeros(3),[
        (-.174,.190),(-.174,.207),(-.168,.207),(-.168,.196),(-.169,.196),
        (-.169,.206),(-.172,.206),(-.172,.190),(-.174,.190)],"brass","slew-bushing")
    stops = {}
    for p in machine.parts:
        if p.part_role=="camera-lens":
            x,y,z = p.attributes["camera_forward"]
            if abs(y)<1e-12:
                stops[HEADS[p.attributes["camera_index"]]] = float(np.degrees(np.arctan2(x,z)))
    if set(stops)!={"forward","right","rear","left"}:
        raise ValueError("Fit all four horizontal heads before indexing the bearing")
    carrier = turned("slew_carrier",liner,np.zeros(3),[
        (BEARING_FLOOR,.196),(BEARING_FLOOR,.236),(-.185,.238),(-.177,.238),
        (-.174,.235),(-.174,.213),(-.165,.213),(-.163,.211),(-.163,.196),
        (-.168,.196),(-.168,.207),(-.174,.207),(-.174,.196),(BEARING_FLOOR,.196)],
        "black_anodize","grasper-carrier",detents_deg=stops)
    _joint(carrier,origin,Y,"index-graspers",liner.identity)
    carrier.attributes["joint"].update(limit_deg=[-180.,180.],value_deg=0.)
    for i in range(24):
        basis = _turn(Y,i*15.)
        location = basis@(.238*Z)-.181*Y
        major = i%6==0
        _seat(machine,_box(prefix+f"slew_index_{i}",origin+location+.0005*(basis@Z),
            (.006 if major else .0015,.003 if major else .002,.0005),basis.T,
            "brass" if major else "aluminium",role="bearing-index",carrier=carrier.identity),carrier)
    for side in ("left","right"):
        key = "grasper_"+side+"_"
        turret = parts[key+"turret"]
        x,y,z = np.asarray(turret.position)-origin
        shift = np.array([0.,BEARING_FLOOR-y,np.sqrt(SHOULDER_RADIUS**2-x*x)-z])
        for name,part in parts.items():
            if name.startswith(key):
                _move(part,origin,np.eye(3),shift)
                part.attributes["carrier"] = carrier.identity
                mount(part,carrier if part is turret else turret)
    index_arms(machine,camera)
    return carrier

