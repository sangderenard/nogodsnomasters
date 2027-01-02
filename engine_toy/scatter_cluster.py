"""Circular fill heads and the separate receiving channel of the scatter reader."""
from dataclasses import dataclass
import numpy as np

from connector_bin import _box, _lathe
from light_table_parts import _machine, _contact, _port, kit, laser_module, plano_convex
from light_table_scene import Placement, compose, yaw
from machines import MachinePart
from modular_assembly import AssembledMachine


X, Y, Z = np.eye(3)
PITCH = kit("cps_housing_d")+.002
FRONT = -.046
SENSOR_RADIUS = .0042
LENS_D = .009
FOCUS = .024
PROFILES = ("laser_532nm_green", "laser_633nm_HeNe", "laser_488nm_cyan")


@dataclass(frozen=True)
class CircularFill:
    rings: int = 1
    count: int = 3
    pitch_m: float = PITCH

    def __post_init__(self):
        if not (isinstance(self.rings,int) and 1 <= self.rings <= 6 and isinstance(self.count,int)
                and 1 <= self.count <= self.capacity and np.isfinite(self.pitch_m) and self.pitch_m >= PITCH):
            raise ValueError("Choose one to six rings and fit no more emitters than bores")

    @property
    def capacity(self):
        return 3*self.rings*(self.rings+1)

    @property
    def radius(self):
        return self.rings*self.pitch_m+kit("cps_housing_d")/2+.003

    def centres(self):
        remain = self.count
        for ring in range(1,self.rings+1):
            take = min(remain,6*ring)
            for j in range(take):
                theta=2*np.pi*j/take
                yield (ring*self.pitch_m*np.cos(theta),ring*self.pitch_m*np.sin(theta))
            remain-=take
            if not remain:
                break


def _seat(m,part,parent=None):
    m.parts.append(part)
    if parent is not None:
        m.lines.append(_contact(part.identity+".seat",parent.identity,part.identity))
    return part


def receiver(*, capped=False, fiber=True, aperture_m=None, image_distance_m=FOCUS):
    """One centre bore with a plano-convex N-BK7 objective, black stop and sensor."""
    m=_machine("scatter-receiver","Scatter receiver","Baffled receive path through the central bore.")
    barrel=_seat(m,_lathe("receiver.sleeve",FRONT*X,-X,[(0.,.0059),(.032,.0059),(.032,.0046),
        (0.,.0046),(0.,.0059)],"black_anodize",role="receiver-barrel"))
    rx=plano_convex(FOCUS,LENS_D)
    r=rx["radius_of_curvature_m"]
    profile=[(r-np.sqrt(r*r-h*h),h) for h in np.linspace(0.,LENS_D/2,25)]
    profile.extend([(rx["center_thickness_m"],LENS_D/2),(rx["center_thickness_m"],0.)])
    _seat(m,_lathe("receiver.objective",FRONT*X,-X,profile,"N-BK7",role="receiver-objective",
                    segments=64,optic={**rx,"vertex_m":(FRONT*X).tolist(),"axis":X.tolist()}),barrel)
    if not .020 <= image_distance_m <= .031 or (aperture_m is not None and not .00075 <= aperture_m <= .0042):
        raise ValueError("Receiver travel or aperture exceeds the barrel")
    opening = .0042 if aperture_m is None else aperture_m
    stop = _seat(m,_lathe("receiver.stop",FRONT*X,X,[(0.,opening),(0.,.005),(.0004,.005),(.0004,opening),
        (0.,opening)],"blackened_steel",role="receiver-stop",aperture_m=opening),barrel)
    if aperture_m is not None:
        stop.attributes["iris_blades"] = 8
        corners = [[0.,.005*np.cos(a),.005*np.sin(a)] for a in np.arange(64)*2*np.pi/64]
        hole = [[0.,opening*np.cos(a),opening*np.sin(a)] for a in np.arange(8)*np.pi/4]
        stop.attributes.update(shape="panel",panel_corners_m=corners,panel_holes_m=[hole],panel_thickness_m=.0004)
    sensor=_seat(m,_lathe("receiver.array",(FRONT-image_distance_m)*X,-X,[(0.,0.),(0.,SENSOR_RADIUS),
        (.0008,SENSOR_RADIUS),(.0008,0.)],"blackened_steel",role="optical-detector",
        sensor={"face_normal":X.tolist(),"tangent":Z.tolist(),"side":32,"radius_m":SENSOR_RADIUS}),barrel)
    _port(sensor,"face","optical-sensor",sensor.position,X,SENSOR_RADIUS,mating=False,role="sensor-face")
    for i,name in enumerate(("VCC","GND","TRIGGER","DATA","CLK","STB")):
        _port(sensor,name,"electrical-contact",np.array(sensor.position)-.001*X+(i-2.5)*.001*Y,
              -X,.0003,mating=False,role="detector-"+name)
    if fiber:
        from scatter_fiber import fit_transmitter
        fit_transmitter(m)
    if capped:
        _seat(m,_lathe("receiver.cap",(FRONT+.001)*X,X,[(0.,0.),(0.,.006),(.001,.006),(.001,0.)],
            "black_anodize",role="receiver-cap"),barrel)
    return m


def carrier(spec):
    """Two bored retaining plates. The laser cans slide in along X."""
    m=_machine("scatter-carrier","Circular laser carrier","Two perforated clamping plates around the receive tube.")
    def circle(y,z,r,segments):
        return [[0.,y+r*np.cos(t),z+r*np.sin(t)] for t in np.arange(segments)*2*np.pi/segments]
    holes=[circle(0.,0.,.0061,36),*[circle(y,z,kit("cps_housing_d")/2+.00015,28) for y,z in spec.centres()]]
    for k,x in enumerate((-.065,-.074)):
        _seat(m,MachinePart(f"carrier.plate_{k}","structural-member",(x,0.,0.),(.0015,spec.radius,spec.radius),
            mass_kg=.003*np.pi*(spec.radius**2-.0061**2-spec.count*.00565**2)*2700.,
            material="black_anodize",part_role="laser-carrier",attributes=dict(shape="panel",
                panel_corners_m=circle(0.,0.,spec.radius,96),panel_holes_m=holes,panel_thickness_m=.003)),
            m.parts[0] if k else None)
    # Two rails below the outermost cans bear the readout board. Leave
    # the -Z LC mating face open for the plug and its strain relief.
    for side in (-1,1):
        tip = np.array((-.0755,-spec.radius+.00165,side*.005))
        base = np.array((-.166,tip[1],tip[2]))
        rail = _seat(m,_box(f"carrier.rail{side}",(base+tip)/2,(.04525,.00085,.001),
                            np.eye(3),"aluminium",role="tray-rail"),m.parts[1])
        for anchor in (-.165,-.137):
            _seat(m,_lathe(f"carrier.pillar{side}_{anchor}",(anchor,base[1]+.00085,base[2]),Y,
                [(0.,.0013),(-.0043-base[1]-.00085,.0013)],"brass",role="board-standoff"),rail)
    return m


def placements(spec, fold, modules, *, capped=False, **optics):
    if len(modules)!=spec.count:
        raise ValueError("The bore allocation and emitter order differ")
    result=[Placement("receiver",receiver(capped=capped,**optics),tuple(fold)),Placement("carrier",carrier(spec),tuple(fold))]
    for i,((y,z),(name,laser)) in enumerate(zip(spec.centres(),modules,strict=True)):
        centre=fold-.093*X+y*Y+z*Z
        placed=tuple(centre-.5*kit("cps_housing_d")*Y)
        for part in laser.parts:
            part.attributes.update(drive_bank=i//4,drive_channel=i%4)
        result.append(Placement(name,laser,placed,yaw(np.pi/2)))
    return result


def cluster(spec=CircularFill(), *, profiles=PROFILES, capped=False):
    units=[(f"source{i}",laser_module(profile=profiles[i%len(profiles)],gain=0.)) for i in range(spec.count)]
    doc=compose(placements(spec,np.zeros(3),units,capped=capped))
    doc.update(identity="circular-scatter-reader",rings=spec.rings,diameter_m=2*spec.radius,
               driver_banks=(spec.count+3)//4, nominal_emitter_w=spec.count*kit("cps_supply_v")*kit("cps_supply_current_a"))
    return AssembledMachine(doc["identity"],"Circular fill reader","Unpowered head. Bank and channel on each can.",doc)
