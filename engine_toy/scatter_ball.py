"""Packaging study for a compact, manually aimed scatter head.

Separate from the calibrated lab cans. The RGB package envelope is 7 x 4.6 x
1.2 mm (STMicroelectronics, Rajagopalan, EPIC 2022, p. 10). Die spacing,
collimator prescriptions, thermal path and scan optics are design choices
to test, not the internals of that part. No laser output until calibrated.
"""
import numpy as np

from connector_bin import _box, _lathe, _tube
from drone_thruster_pack import _pose, _joint
from light_table_parts import _contact, _machine, _port, plano_convex
from light_table_scene import Placement, compose, yaw
from modular_assembly import AssembledMachine
from machines import MachinePart
from scatter_cluster import FRONT, X, Y, Z, _seat, receiver
from scatter_fiber import SOURCE, _port as fiber_port

RADIUS = .026
GAP = .00035
FRONT_Z = .018


def _belt(radius,wall,back,front,samples=41):
    meridian = np.linspace(back,front,samples)
    outside = [(z,np.sqrt(radius**2-z**2)) for z in meridian]
    inside = [(z,np.sqrt((radius-wall)**2-z**2)) for z in meridian[::-1]]
    return [*outside,*inside,outside[0]]


def socket_parts(m,outer,aim,*,back=-.023,front=.020,segments=256,samples=97):
    socket = _seat(m,_lathe("base.socket",np.zeros(3),Z,_belt(RADIUS+GAP+.002,.002,-.014,.010,samples),
                            "black_anodize",role="ball-socket",segments=segments))
    flange = _seat(m,_lathe("base.rim",np.zeros(3),Z,[(-.014,.0242),(-.014,.033),(-.0115,.033),
                     (-.0115,.026),(-.014,.0242)],"aluminium",role="mounting-flange",segments=segments),socket)
    _port(flange,"attachment","structural-mount",-.014*Z,-Z,.029,role="head-seat")
    for i,a in enumerate(np.arange(6)*np.pi/3):
        p = .030*(np.cos(a)*X+np.sin(a)*Y)
        _seat(m,_lathe(f"base.bolt{i}",p,Z,[(-.0115,.0019),(-.0105,.0019),(-.010,.0013),(-.010,0.)],
                       "stainless-steel",role="retainer-screw",segments=6),flange)
    ring = _seat(m,_lathe("carrier",np.zeros(3),outer@Z,_belt(.024,.001,-.002,.002,samples),
                            "brass",role="tilt-ring",segments=segments),socket)
    _joint(ring,np.zeros(3),X,"pitch")
    ball = _seat(m,_lathe("ball",np.zeros(3),aim@Z,_belt(RADIUS,.0015,back,front,samples),
                            "black_anodize",role="spherical-shell",segments=segments),ring)
    _joint(ball,np.zeros(3),outer@Y,"yaw",ring.identity)
    return socket,flange,ball


def stationary_tail(m,flange,socket,aim,x_sync):
    from scatter_fiber import controller
    tail = _seat(m,_box("base.tail",(.0015,-.0035,-.042),(.024,.0008,.012),np.eye(3),
                 "fr4-laminate",role="circuit-board"),flange)
    face = fiber_port(m,"raster_out",(0.,0.,-.052))
    controller(m,tail,face,(-.012,-.0006,-.054),(-.005,-.0043,-.041))
    if x_sync:
        from drone_lights import camera_sync
        camera_sync(m,tail)
    _seat(m,_tube("base.flex",[aim@(-.014*Z),aim@(-.023*Z),-.028*Z,-.034*Z-.003*Y],
                 .001,"pvc-grey-light",role="detector-flex"),socket)
    return tail


def aimable(*,pitch=0.,yaw_deg=0.,zoom=None,focus_m=None,x_sync=False,insert=None,guide_ir=False,core_only=False,scatter=False,dot_pair=False,mark_mm=500.):
    """A socket, two nested angular coordinates, a removable objective and a stationary LC tail."""
    if insert is not None and (zoom is not None or focus_m is not None):
        raise ValueError("Set the insert's own focus before installation")
    outer,inner = _pose(pitch,yaw_deg)
    aim = outer@inner
    m = _machine(SOURCE,"Ball reader","52 mm diameter optical head. Packaging study only.")
    if scatter and not guide_ir:
        raise ValueError("The guide grating mounts on the single 850 nm aperture")
    if core_only and (not guide_ir or x_sync or pitch or yaw_deg):
        raise ValueError("Place the bare guide cartridge by its housing, with sync on its rear contacts")
    if not core_only:
        socket,flange,ball = socket_parts(m,outer,aim)
    if guide_ir:
        from drone_guide_lamp import FOCUS_M
        if zoom is None and insert is None:
            zoom = 0.
        if zoom==0. and focus_m is None:
            focus_m = FOCUS_M
        # A 27 mm removable guide core. The stationary lens pole is the roll datum.
        case = _seat(m,_lathe("guide.shell",np.zeros(3),aim@Z,
            [(.004,.0127),(.004,.0135),(.020,.0135),(.020,.0127),(.004,.0127)],
            "black_anodize",role="guide-sleeve",segments=96),None if core_only else ball)
        if not core_only:
            _seat(m,_lathe("guide.shoulder",np.zeros(3),aim@Z,
                [(.019,.0135),(.019,.0154),(.020,.0165),(.020,.0135),(.019,.0135)],
                "aluminium",role="guide-adapter",segments=96),case)
        ball = case
    # Annular shoulder of the turned shell at z=20 mm. A removable bored
    # cover carries the objective and masks the spaces between collimators.
    def bore(x,y,r,n=32):
        return [(aim@((x+r*np.cos(t))*X+(y+r*np.sin(t))*Y)).tolist()
                for t in 2*np.pi*np.arange(n)/n]
    emitters = (1,) if guide_ir else (0,1,2)
    holes = [bore(0.,0.,.0068,64),*[bore((i-1)*.0022,.010,.00103) for i in emitters]]
    cover = .0135 if guide_ir else .016
    if guide_ir:
        holes.append(bore(0.,-.010,.0021))
    if dot_pair:
        from drone_coincidence import SMALL
        holes.extend(bore(k*SMALL*.001,0.,.00137,64) for k in (-1,1))
    panel = _seat(m,MachinePart("ball.cover","structural-member",tuple(.0205*(aim@Z)),(cover,cover,.001),
        mass_kg=.0017,material="aluminium",part_role="objective-cover",attributes=dict(shape="panel",
        panel_corners_m=bore(0.,0.,cover,96),panel_thickness_m=.001,panel_holes_m=holes)),ball)
    for i,a in enumerate(np.pi*np.arange(4)/2+np.pi/4):
        q = aim@((cover-.0027)*(np.cos(a)*X+np.sin(a)*Y))
        _seat(m,_lathe(f"ball.screw{i}",q,aim@Z,[(.021,0.),(.021,.00115),(.0217,.00115),(.0217,0.)],
                      "blackened_steel",role="cover-screw",segments=6),panel)
    bezel = _seat(m,_lathe("ball.bezel",np.zeros(3),aim@Z,
        [(.016,.006),(.016,.0067),(.021,.0067),(.021,.0074),(.022,.0074),(.022,.0046),(.018,.0046),(.018,.006),(.016,.006)],
        "black_anodize",role="objective-bezel"),ball)
    if zoom is None and insert is None:
        _seat(m,_lathe("ball.gold",np.zeros(3),aim@Z,[(.022,.0061),(.022,.0074),(.0225,.0071),(.0225,.0061),(.022,.0061)],
                       "brass",role="retaining-ring"),bezel)
    else:
        from drone_zoom import clamp
        clamp(m,bezel,aim)
    shoe = _seat(m,_box("ball.shoe",aim@(.010*Y+.009*Z),(.004,.0027,.0005),aim.T,
                         "copper",role="diode-spreader"),ball)
    if guide_ir:
        from drone_laser_wheel import module
        _,source = module(3)
        source.update(direction=(aim@Z).tolist(),face_center_m=(aim@(.010*Y+.0107*Z)).tolist())
        emitter = _seat(m,_box("ball.range850",aim@(.010*Y+.0101*Z),(.0015,.0015,.0006),aim.T,
                        "black-nylon",role="range-source",emitter=source,calibrated=False),shoe)
    else:
        emitter = _seat(m,_box("ball.rgb",aim@(.010*Y+.0101*Z),(.0035,.0023,.0006),aim.T,
                        "black-nylon",role="rgb-package-envelope",calibrated=False),shoe)
    spec = plano_convex(.005,.0019,edge_thickness_m=.0005)
    r = spec["radius_of_curvature_m"]
    profile = [(r-np.sqrt(r*r-h*h),h) for h in np.linspace(0.,.00095,12)]
    profile.extend([(spec["center_thickness_m"],.00095),(spec["center_thickness_m"],0.)])
    for i in emitters:
        center = aim@(.010*Y+.0022*(i-1)*X)
        _seat(m,_lathe(f"ball.lens{i}",center+.0157*(aim@Z),-(aim@Z),profile,"N-BK7",
                       role="collimator-envelope",optic={**spec,"vertex_m":(center+.0157*(aim@Z)).tolist(),
                       "axis":(aim@Z).tolist()}),emitter)
        _seat(m,_lathe(f"ball.stop{i}",center,aim@Z,[(.0107,.00096),(.0107,.00106),(.020,.00106),
                    (.020,.00096),(.0107,.00096)],"black_anodize",role="beam-barrel"),emitter)
    if dot_pair:
        from drone_coincidence import fit_guide
        fit_guide(m,panel,aim,distance_mm=mark_mm)
    tail = None if core_only else stationary_tail(m,flange,socket,aim,x_sync)
    if guide_ir:
        from drone_guide_lamp import fit
        fit(m,case,aim,emitter,tail)
        if scatter:
            from drone_guide_scatter import mount
            mount(m,panel,aim)
    if insert is not None:
        from drone_zoom import check_insert
        check_insert(insert,bezel)
        rx = Placement("receiver",insert,tuple(np.zeros(3)),tuple(map(tuple,aim)))
    elif zoom is None:
        rx = Placement("receiver",receiver(fiber=False),tuple(aim@((FRONT_Z-FRONT)*Z)),
                       tuple(map(tuple,aim@np.array(yaw(-np.pi/2)))))
    else:
        from drone_zoom import cartridge
        rx = Placement("receiver",cartridge(zoom,focus_m),tuple(np.zeros(3)),tuple(map(tuple,aim)))
    doc = compose([Placement("body",m,(0.,0.,0.)),rx])
    if zoom is not None or insert is not None:
        from drone_zoom import seat
        seat(doc)
    doc.update(identity="scatter-ball",aim_axis=(aim@Z).tolist(),pitch_deg=pitch,yaw_deg=yaw_deg,
               ball_diameter_m=2*RADIUS,seat_clearance_m=GAP,calibrated=False)
    if guide_ir:
        doc["guide_core"] = "guide-850"
        for part in doc["nodes"]:
            if part.get("placement")=="receiver":
                part["guide_receiver"] = True
        if core_only:
            doc.update(identity="guide-850",label="IR guide cartridge",diameter_m=2*cover)
            del doc["ball_diameter_m"],doc["seat_clearance_m"]
    return AssembledMachine(doc["identity"],doc.get("label",m.label),m.note,doc)
