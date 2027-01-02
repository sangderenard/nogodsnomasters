"""Independent front cassette, indexed with respect to the two scanner feeds.

Dimensions in mm. The -45 and 135 degree detents exchange the two auxiliary
prescriptions. The scanner, five arm collector and bearing stock stay put.
"""
import numpy as np
from connector_bin import _box,_lathe
from drone_optical_pod import MM,SKIN,SS
from drone_thruster_pack import _joint,_turn
from optical_bench_parts import _slide
from light_table_scene import _placed
from scatter_cluster import _seat,X,Y,Z

DETENTS={"standard":0.,"near_far":-45.,"far_near":135.}
SHUTTERS=("pickoff","through","ir","finder_pickoff","finder_through")
ROUTES=("both","through","pickoff")
PLATE_RADIUS=20.30
AUX_RADIUS=2.20
CLEAR=1.91
# Diametrically opposite axis pair. Positive Z is the pickoff exit.
AXES=(("near",(Z-Y)/np.sqrt(2.),8.),("far",(Y-Z)/np.sqrt(2.),1000.))


def check(index,route,closed):
    if index not in DETENTS or route not in ROUTES:
        raise ValueError("Unknown front detent or mirror route")
    if not isinstance(closed,(list,tuple)) or set(closed)-set(SHUTTERS) or len(set(closed))!=len(closed):
        raise ValueError("Select each shutter at most once")


def auxiliary(m,parent,band):
    from camera_designer import volume_march as vm
    from camera_designer.light_bake_export import _sag
    from light_table_parts import plano_convex
    n=float(vm.glass("N-BK7").index(np.array([532.e-9]))[0])
    for key,d,focal in AXES:
        at=band*d
        spec=plano_convex(focal*MM,3.96*MM,n,edge_thickness_m=.45*MM,aspheric=True)
        r=np.linspace(.00198,0.,81)
        sag=_sag(-spec["radius_of_curvature_m"],spec["conic_constant"],r)
        t=spec["center_thickness_m"]
        pole=MM*(43.9*X+at)
        barrel=_seat(m,_lathe("extreme."+key,at*MM,X,MM*np.array([
            (38.80,1.91),(38.80,AUX_RADIUS),(45.26,AUX_RADIUS),(45.26,1.91),
            (44.20,1.91),(44.20,1.98),(43.90-t/MM,1.98),(43.90-t/MM,1.91),(38.80,1.91)]),
            SKIN,segments=104,role="auxiliary-barrel",prescription=key),parent)
        _seat(m,_lathe("extreme."+key+".glass",pole,X,
              [(-t,0.),(-t,r[0]),*zip(sag,r)],spec["glass"],role="auxiliary-objective",
              segments=112,prescription=key,nominal_focal_mm=focal,
              optic=dict(spec,axis=X.tolist(),vertex_m=pole.tolist(),clear_m=CLEAR*MM)),barrel)
        _seat(m,_lathe("extreme."+key+".keeper",at*MM,X,MM*np.array([
              (44.35-t/MM,1.91),(44.35-t/MM,1.98),(44.2,1.98),(44.2,1.91),(44.35-t/MM,1.91)]),SS,role="auxiliary-lock",segments=80),barrel)


def shutter(m,host,key,centre,direction,r,closed,*,split=False):
    """A thin opaque gate translating in guides, with opposed leaves for the central eye."""
    tangent=np.cross(X,direction)
    for side in ((1,-1) if split else (1,)):
        d=side*direction
        half=r/2 if split else r
        stroke=2*half+.15
        shift=0. if key in closed else stroke
        at=centre+d*((half if split else 0.)+shift)
        stem="gate."+key+("." + str(side) if split else "")
        for i in (-1,1):
            _seat(m,_box("rail."+stem+str(i),MM*(centre+d*(half+stroke/2 if split else stroke/2)+i*tangent*(r+.065)),
                  MM*np.array([.08,half+stroke/2,.065]),[X,d,np.cross(X,d)],SS,role="shutter-rail"),host)
        blade=_seat(m,_box(stem,MM*at,MM*np.array([.032,half,r]),[X,d,np.cross(X,d)],
              "blackened_steel",role="microshutter",channel=key,closed=key in closed,
              joint=_slide(d,0.,stroke*MM,"shutter_"+key,value_m=shift*MM,parent=host.identity)),host)
        blade.attributes["clear_radius_m"]=r*MM


def bearing(m,shell,index):
    def turn(key,inner,outer,role,parent):
        section=MM*np.array([(38.8,inner),(38.8,outer),(44.65,outer),(44.65,inner),(38.8,inner)])
        return _seat(m,_lathe(key,np.zeros(3),X,section,SS,role=role,segments=160),parent)
    fixed=turn("index.race",20.90,21.25,"index-bearing",shell)
    deck=turn("index.rotor",PLATE_RADIUS,20.88,"index-carrier",fixed)
    _joint(deck,np.zeros(3),X,"front_index",parent=shell.identity)
    deck.attributes["joint"].update(type="continuous",continuous_rotation=True,
          limit_deg=[-180.,180.],value_deg=DETENTS[index])
    deck.attributes.update(detent=index,detents_deg=DETENTS,radial_clearance_m=.00002)
    m.lines[-1].constraint="revolute"
    m.lines[-1].attributes.update(axis=X.tolist(),continuous_rotation=True)
    return deck


def pose(m,first,deck,index):
    r=_turn(X,DETENTS[index])
    for p in m.parts[first:]:
        p.attributes.setdefault("carrier",deck.identity)
        if "joint" in p.attributes:
            p.attributes["joint"].setdefault("parent",deck.identity)
        if index=="standard":
            continue
        p.position=tuple(r@p.position)
        p.attributes=_placed(p.attributes,r,np.zeros(3))
        if "box_axes" in p.attributes:
            p.attributes["box_axes"]=(np.asarray(p.attributes["box_axes"])@r.T).tolist()
        for port in p.ports:
            port.position=r@port.position
            port.direction=r@port.direction
            if port.joint_axis is not None:
                port.joint_axis=r@port.joint_axis

