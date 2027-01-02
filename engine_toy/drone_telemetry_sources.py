"""Mount the stock five-line pen modules in the telemetry drone's forward bay."""
import copy

import numpy as np

from connector_bin import _box, _lathe, _tube
from drone_five_focus import LINE
from drone_laser_wheel import assembly
from light_table_parts import _contact, _machine, _port
from light_table_scene import Placement, compose
from scatter_cluster import X, Y


def jacket():
    """Finned enclosure for the five-pen carrier, with a dry sealed jacket cavity."""
    case = _machine("telemetry-water-jacket", "Telemetry source cowl",
                    "Axial water supply, side return and dry jacket plenum")
    rear,front = -.120, -.0435
    bore,liner,outer_wall,skin = .0195,.0205,.022,.023
    cap_z = rear-.005
    lid_z = cap_z-.014

    def seat(part, parent=None):
        case.parts.append(part)
        if parent is not None:
            case.lines.append(_contact(part.identity+".seat",parent.identity,part.identity))
        return part

    def sleeve(name, left, right, inner, outer, role, parent=None):
        profile = [(left,inner),(left,outer),(right,outer),(right,inner),(left,inner)]
        return seat(_lathe(name,(0.,0.,0.),(0.,0.,1.),profile,"aluminium",role=role,segments=80),parent)

    wall = sleeve("jacket.shell",cap_z,front,outer_wall,skin,"coolant-jacket-shell")
    sleeve("jacket.liner",rear,front,bore,liner,"coolant-jacket-liner",wall)
    bulkhead = sleeve("jacket.dry-bulkhead",cap_z-.002,cap_z,.0027,skin,"coolant-jacket-bulkhead",wall)
    bay = sleeve("jacket.service-bay",lid_z+.002,cap_z-.002,.0206,skin,"dry-service-bay",bulkhead)
    bay.attributes.update(service_dry=True, service_clear_length_m=.010,
                          center_penetration_radius_m=.0034,
                          insert_options=["power","logic","passive-fiber"])
    lid = sleeve("jacket.screw-lid",lid_z-.002,lid_z,.0034,.0246,"coolant-jacket-cap")
    skirt = sleeve("jacket.lid-skirt",lid_z,lid_z+.006,.02325,.0246,"service-lid-skirt",lid)
    pitch = .0012
    lid.attributes.update(removable=True,thread_pitch_m=pitch,thread_axis=[0.,0.,-1.],
                          engaged_turns=3)
    joint = _contact("jacket.lid-thread",bay.identity,lid.identity)
    joint.constraint = "threaded"
    joint.attributes.update(axis=[0.,0.,-1.],pitch_m=pitch,turns_to_release=3.)
    case.lines.append(joint)
    turn = np.linspace(0.,6*np.pi,113)
    for key,r,z,parent in (("male",.0231,lid_z+.002,bay),("female",.0233,lid_z+.002,skirt)):
        centerline = np.column_stack((r*np.cos(turn),r*np.sin(turn),z+pitch*turn/(2*np.pi)))
        seat(_tube("jacket.thread-"+key,centerline,.00016,"aluminium",role="service-lid-thread"),parent)
    # The gap behind the liner is the distribution plenum. The supply tube
    # passes through the cap and ends in the plenum, clear of the source spindle.
    supply = sleeve("jacket.hp-center-tube",lid_z-.010,cap_z+.002,.0018,.0027,"coolant-hp-supply",bulkhead)
    sleeve("jacket.dry-feedthrough",lid_z+.002,cap_z-.002,.0027,.0034,"dry-feedthrough",bulkhead)
    _port(supply,"supply","coolant",(0.,0.,lid_z-.010),(0.,0.,-1.),.0018,
          mating=False,role="coolant-hp-inlet")
    sleeve("jacket.front-seal",front-.002,front,liner,outer_wall,"coolant-jacket-end",wall)
    for i,angle in enumerate(np.radians(np.linspace(-72.,72.,9))):
        radial = np.array([np.sin(angle),np.cos(angle),0.])
        tangent = np.array([np.cos(angle),-np.sin(angle),0.])
        at = (.5*(rear+front))*np.array([0.,0.,1.]) + (skin+.002)*radial
        seat(_box(f"fin-{i+1}",at,(.00055,.002,.031),np.stack((tangent,radial,[0.,0.,1.])),
                  "aluminium",role="radiator-fin"),wall)
    # The fold mount clocks local -Y across the craft, away from the
    # illuminator and the front optics.
    return_axis = -Y
    return_seat = np.array([0.,0.,front-.010]) + skin*return_axis
    return_length = .006
    lp = seat(_lathe("jacket.lp-side-return",return_seat,return_axis,
        [(-.002,.0018),(-.002,.0027),(.004,.0027),(return_length,.0022),
         (return_length,.0018),(-.002,.0018)],"brass",role="coolant-lp-return",segments=40),wall)
    _port(lp,"return","coolant",return_seat+return_length*return_axis,return_axis,.0018,
          mating=False,role="coolant-lp-outlet")
    return case


def install(drone):
    """Place the mechanical source bank behind the structural ring, with drives off."""
    if drone.get("forward_optics") != "five-line-survey-ball":
        raise ValueError("The source carrier seats behind the telemetry survey head")
    if any(n["identity"].startswith("telemetry-source-") for n in drone["nodes"]):
        raise ValueError("The telemetry source carrier is already installed")
    drone = copy.deepcopy(drone)
    datum, = (n for n in drone["nodes"] if n["identity"] == "forward/survey/head/forward/hood.body")
    ring, = (n for n in drone["nodes"] if n["identity"].endswith(".equator_ring"))
    origin = np.asarray(datum["reference_position"], dtype=float)
    forward = np.asarray(datum["lathe_axis"], dtype=float)
    if not np.allclose(forward,(0.,0.,1.),atol=1e-10):
        raise ValueError("Seat the gimbal straight ahead when fitting the fixed source bank")
    rotation = np.column_stack((forward,Y,np.cross(forward,Y)))
    # The cans sit behind the structural shell, on the established five input axes.
    # Reserve the axial space in front of the cans for a future feed-through.
    bank = origin - .044 * forward
    carrier, modules = assembly(LINE)
    spindle = carrier.parts[0]
    ring_radius = np.interp(bank[1] - ring["reference_position"][1],
                            *np.asarray(ring["lathe_profile_m"]).T)
    ring_station = ring["reference_position"][2] + ring_radius - bank[2]
    spindle_tip = max(p[0] for p in spindle.attributes["lathe_profile_m"])
    if ring_station <= spindle_tip:
        raise ValueError("The source spindle must clear the equator ring")
    # A bored flange keys the existing spindle to the hull; the ring stays whole.
    foot = _lathe("forward.ring-seat", (0.,0.,0.), X,
                  [(spindle_tip-.003,.0025),(spindle_tip-.003,.004),
                   (ring_station-.001,.004),(ring_station,.006),
                   (ring_station,.0025),(spindle_tip-.003,.0025)],
                  "aluminium", role="telemetry-source-mount")
    carrier.parts.append(foot)
    carrier.lines.append(_contact("forward.spindle-seat",spindle.identity,foot.identity))
    turn = tuple(map(tuple,rotation))
    placed = [Placement("telemetry-source-carrier",carrier,tuple(bank),turn)]
    for module in modules:
        placed.append(Placement("telemetry-source-"+module.name,module.machine,
                                tuple(bank+rotation@module.at_m),
                                tuple(map(tuple,rotation@module.matrix()))))
    added = compose(placed)
    for key in ("nodes","edges","work_edges","actions","interaction_poses","wires"):
        drone.setdefault(key,[]).extend(added[key])
    foot_id = "telemetry-source-carrier/"+foot.identity
    drone["edges"].append(dict(identity="telemetry.source-carrier.hull-seat",a=ring["identity"],b=foot_id,
                               constraint="contact",in_view=False,radius=0.))
    for k,module in enumerate(modules):
        for end in range(2):
            drone["edges"].append(dict(identity=f"telemetry.source-{k}.clamp-{end}",
                a=f"telemetry-source-carrier/wheel.{k}.{end}.clamp",
                b=f"telemetry-source-{module.name}/light_table.laser.can",
                constraint="contact",in_view=False,radius=0.))
    drone["telemetry_sources"] = dict(datum_m=origin.tolist(),axis=forward.tolist(),
        placement=[p.name for p in placed[1:]],carrier=placed[0].name,
        optical_feedthrough=False,drive_connected=False)
    return drone
