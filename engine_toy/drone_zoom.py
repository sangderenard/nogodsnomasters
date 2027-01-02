"""Two-group retrofocus receiver for the 52 mm ball. Dimensions in metres.

The negative window stays put. A moving cell carries the positive group and
its stop. The detector rides a separate axial focus slide behind the cell.
"""
import numpy as np
from connector_bin import _lathe, _box
from light_table_parts import _machine, _port
from scatter_cluster import _seat, X, Y, Z

FRONT = .024
WIDE = .0048
CLEAR = .00414
LONG = .0016
GAP = .0005
THICK = .0011
STOP = .000215
IMAGE = .0025
SIDE = 32


def prescription(zoom=0., focus_m=None, *, wide=WIDE):
    if not np.isfinite(zoom) or not 0<=zoom<=1:
        raise ValueError("Zoom drive outside its stops")
    gap = wide+(LONG-wide)*zoom
    # The rear cell is recessed into the front negative cup at the long end.
    # The cup at the outside of the sliding cell must leave axial clearance.
    rear = gap+GAP
    # Wide and long mechanical detents measured on the 420 mm card.
    focus = ((1-zoom)*.010008488946404633+zoom*.007233867048996865
             if focus_m is None else float(focus_m))
    if not rear+THICK+.0025<=focus<=rear+THICK+.0055:
        raise ValueError("Focus slide outside travel")
    return gap,rear,focus


def housing(m,metrology,clear):
    def turned(name,x,profile,mat,role,base,**attrs):
        return _seat(m,_lathe("zoom."+name,(FRONT-x)*Z,-Z,profile,mat,role=role,
                              segments=192 if metrology else 64,**attrs),base)
    shell = turned("barrel",0.,[(0,clear+.00001),(0,.00448),(.016,.00448),(.016,clear+.00001),(0,clear+.00001)],
                   "black_anodize","receiver-barrel",None)
    # A keyed shoulder bears on the original 9.20 mm seat. The receiver
    # can withdraw toward the scene when the clamp has been removed.
    lip = turned("shoulder",.00155,[(0.,.00448),(0.,.00642),(.00045,.00642),(.00045,.00448),(0.,.00448)],
        "stainless-steel","cartridge-flange",shell)
    _port(lip,"seat","structural-mount",.022*Z,-Z,.00642,role="cartridge-seat")
    _seat(m,_box("zoom.key",(.0053,0.,.02265),(.00065,.00032,.0002),np.eye(3),
        "stainless-steel",role="cartridge-key",mass_kg=.00001),lip)
    return shell,turned


def cartridge(zoom=0., focus_m=None, *, metrology=False, wide=WIDE,clear=CLEAR,work_imager=False):
    gap,rear,focus = prescription(zoom,focus_m,wide=wide)
    m = _machine("survey-zoom","Survey receiver","Negative entrance cup, movable positive cell and detector.")
    shell,turned = housing(m,metrology,clear)
    def sag(r,h):
        return r-np.sqrt(r*r-h*h)
    n = 128 if metrology else 36
    h = np.linspace(0.,clear,n+1)
    front = turned("negative",0.,[(0.,0.),(0.,h[-1]),*zip(.0006+sag(.00425,h[::-1]),h[::-1])],
        "N-BK7","receiver-objective",shell,optic=dict(vertex_m=(FRONT*Z).tolist(),axis=Z.tolist(),
        radius_back_m=.00425,thickness_m=.0006,clear_m=clear))
    cell = turned("cell",gap,[(0.,.00150),(0.,.00190),(.00195,.00190),(.00195,.00150),(0.,.00150)],
                  "blackened_steel","zoom-cell",shell,travel_m=wide-LONG,position_m=wide-gap,zoom=zoom)
    if gap <= .0006+sag(.00425,.00190):
        raise ValueError("Cell contacts negative group")
    turned("stop",gap,[(0.,STOP),(0.,.00150),(.00008,.00150),(.00008,STOP),(0.,STOP)],
           "blackened_steel","receiver-stop",cell,aperture_m=STOP)
    h = np.linspace(0.,.0015,n+1)
    r = sag(.003,h)
    turned("positive",rear,[*zip(r,h),*zip(THICK-r[::-1],h[::-1])],"N-BK7","receiver-positive",cell,
           optic=dict(vertex_m=((FRONT-rear)*Z).tolist(),axis=Z.tolist(),radius_front_m=.003,
                      radius_back_m=-.003,thickness_m=THICK,clear_m=.0015))
    face=(FRONT-focus)*Z
    if work_imager:
        # Use the existing monochrome microscope die dimensions and readout.
        # The rectangular die and its carrier must fit the round image bay.
        from drone_micro import PITCH,ACTIVE,READOUT
        half=.5*PITCH*ACTIVE
        if np.linalg.norm(half)>IMAGE:
            raise ValueError("Work imager overhangs the receiver seat")
        sensor=_seat(m,_box("zoom.array",face-.000325*Z,(*half,.000325),np.eye(3),
            "blackened_steel",role="optical-detector",image_distance_m=focus,
            sensor=dict(face_normal=Z.tolist(),tangent=(-X).tolist(),array=ACTIVE.tolist(),
                        readout=READOUT.tolist(),pitch_m=PITCH,cfa="MONO")),shell)
    else:
        sensor = turned("array",focus,[(0.,0.),(0.,IMAGE),(.00065,IMAGE),(.00065,0.)],
            "blackened_steel","optical-detector",shell,sensor=dict(face_normal=Z.tolist(),tangent=(-X).tolist(),
                      radius_m=IMAGE,side=SIDE),image_distance_m=focus)
    _port(sensor,"face","optical-sensor",face,Z,IMAGE,mating=False,role="sensor-face")
    for i,key in enumerate(("VCC","GND","TRIGGER","DATA","CLK","STB")):
        _port(sensor,key,"electrical-contact",face-.00065*Z+(i-2.5)*.00065*X,
              -Z,.00018,mating=False,role="detector-"+key)
    turned("carrier",focus+.00065,[(0,0),(0,.00355),(.0005,.00355),(.0005,0)],
        "fr4-laminate","focus-carriage",sensor,travel_m=.006)
    # Two separate drive windings. The moving sleeve and sensor are keyed to opposite ways.
    for i,(name,base,at) in enumerate((("zoom",cell,gap+.001),("focus",sensor,focus+.0009))):
        radius = .00205 if i==0 else .0036
        turned(name+"-coil",at-.0003,[(0,radius-.0001),(0,radius+.0001),(.0006,radius+.0001),
            (.0006,radius-.0001),(0,radius-.0001)],"copper","linear-winding",base,drive=name)
    return m


def part(doc,role):
    one, = (n for n in doc["nodes"] if n["part_role"]==role and n["placement"]=="receiver")
    return one




def clamp(m,bezel,aim):
    """Retainer overlaps the flange, with two stops inside its clear aperture."""
    _port(bezel,"zoom","structural-mount",aim@(.022*Z),aim@Z,.00642,role="cartridge-socket")
    _seat(m,_lathe("ball.gold",np.zeros(3),aim@Z,[(.021,.0074),(.021,.00795),(.0229,.00795),
        (.0231,.0077),(.0231,.0061),(.02245,.0061),(.02245,.0074),(.021,.0074)],
        "brass",role="retaining-ring",mount="threaded",thread_pitch_m=.0004,thread_diameter_m=.0148),bezel)
    for s in (-1,1):
        _seat(m,_box("ball.guide"+str(s),aim@np.array([.00525,s*.00057,.02272]),
            (.0006,.0002,.00027),aim.T,"brass",role="clocking-stop",mass_kg=.00001),bezel)


def seat(doc):
    def socket(role):
        return next((n,p) for n in doc["nodes"] for p in n.get("ports",()) if p.get("port_role")==role)
    a,p = socket("cartridge-socket")
    b,q = socket("cartridge-seat")
    np.testing.assert_allclose(p["position"],q["position"],atol=1e-12)
    np.testing.assert_allclose(p["direction"],-np.array(q["direction"]),atol=1e-12)
    p["connected_to"],q["connected_to"]=q["identity"],p["identity"]
    ring, = (n for n in doc["nodes"] if n.get("part_role")=="retaining-ring")
    doc["edges"].append(dict(identity="receiver.lock",a=a["identity"],b=b["identity"],
        a_port=p["identity"],b_port=q["identity"],constraint="contact",in_view=False,radius=.0,
        retainer=ring["identity"]))


def check_insert(insert,bezel):
    """Check the axial envelope in the cartridge's own datum frame."""
    from vehicle_mesh import _node_solid_geometry
    data = insert.build_graph()
    bore = min(r for _,r in bezel.attributes["lathe_profile_m"])
    for role in ("receiver-barrel","cartridge-flange","cartridge-key","optical-detector","receiver-objective"):
        if sum(p.get("part_role")==role for p in data["nodes"])!=1:
            raise ValueError(f"Insert requires one {role}")
    for n in data["nodes"]:
        points = _node_solid_geometry(n)[0]
        radius = np.linalg.norm(points[:,:2],axis=1)
        if (radius[points[:,2]<.022].max(initial=0)>=bore or points[:,2].min()<.0079
                or radius.max()>.00643 or points[:,2].max()>FRONT+.0001):
            raise ValueError(f"Insert outside the socket envelope at {n['identity']}")
