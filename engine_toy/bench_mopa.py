"""Bench-only JPT YDFLP-E2-20-M7-S-R package, with captive output head.

Envelope and nameplate: https://en.jptoe.com/products/lasers/mopa-fiber-lasers/m7-20-100w
https://jpt.astron-japan.co.jp/pdf/E2_M7_20W-100W.pdf
Armour, power supply and output beam: JPT, How to Set Up a 20W Fiber Laser
Marking Machine for the First Time. Sheet layout and head details estimated
from JPT's product image, not a fabrication drawing of the OEM internals.
"""
import numpy as np
from connector_bin import _box,_lathe,_tube,dsub
from light_table_parts import _machine,_port,_contact
from scatter_cluster import _seat,X,Y,Z
from hardware_construction import route_length_m

MODEL = "YDFLP-E2-20-M7-S-R"
ENVELOPE_M = (.188,.110,.0855)  # length, width, height
RATING = dict(model=MODEL,case_lwh_m=ENVELOPE_M,net_mass_kg=1.86,
    voltage_v=24.,minimum_supply_w=120.,nominal_output_w=20.,center_nm=1064.,
    beam_diameter_m=.007,beam_diameter_tolerance_m=.001,
    pulse_ns=(2.,500.),frequency_khz=(1.,4000.),armored_length_m=2.,
    cooling="air",output_kind="captive-isolator",polarization="random",
    operating_c=(0.,40.),switch_qualified=False)


def _service_loop(start):
    """Two full turns on a service cradle, measured along the actual polygon."""
    a = np.linspace(0.,4*np.pi,321)
    travel = .018
    pitch = travel/(len(a)-1)
    arc = (RATING["armored_length_m"]-.26)/(len(a)-1)
    r = np.sqrt(arc**2-pitch**2)/(2*np.sin(a[1]/2))
    helix = start+.13*Z+np.outer(r*(1-np.cos(a)),X)+np.outer(travel*a/a[-1],Y)+np.outer(r*np.sin(a),Z)
    path = np.vstack((start,helix,helix[-1]+.13*Z))
    if r<.075 or not np.isclose(route_length_m(path),RATING["armored_length_m"],atol=1e-12,rtol=0):
        raise ValueError("Armour route does not fit the service cradle")
    return path


def source():
    """Closed air-cooled module and a fixed, unspliced output pigtail."""
    from printed_parts import _circle
    m = _machine("bench-mopa-20",MODEL,"Independent 24 V bench supply and captive 1064 nm isolator")
    l,w,h = ENVELOPE_M
    def body(key,at,half,mat,role,parent=None,**kw):
        return _seat(m,_box(key,at,half,np.eye(3),mat,role=role,**kw),parent)
    base = body("m7.base",.0015*Y,(w/2,.0015,l/2),"aluminium","source-base",nameplate=RATING.copy())
    red = "cable-band-red"
    for sign in (-1,1):
        body(f"m7.side{sign}",sign*(w/2-.0008)*X+(h+.003)/2*Y,
             (.0008,(h-.003)/2,l/2),red,"powder-coated-case",base)
    lid = body("m7.top",(h-.0008)*Y,(w/2-.0016,.0008,l/2),red,"powder-coated-case",base)
    back = body("m7.rear",.04345*Y-(l/2-.001)*Z,(.0534,.04045,.001),"aluminium","rear-panel",base)
    _port(back,"mount","structural-mount",np.zeros(3),-Y,.003,role="ground-anchor")
    # Open cooling slots and connector cutouts in the front sheet.
    cy = .04345
    def polygon(x,y,dx,dy):
        return [[x+s*dx,y+q*dy-cy,0.] for s,q in ((-1,-1),(1,-1),(1,1),(-1,1))]
    holes = [polygon(x,.046,.0014,.0108) for x in np.linspace(-.045,.045,27)]
    holes += [polygon(-.023,.021,.0205,.0058),polygon(.027,.012,.011,.005)]
    for x,y,r in [(-.031,.062,.0036),(.036,.026,.0048)]:
        holes.append([[a,b,0.] for a,b in _circle(x,y-cy,r,32)])
    front = body("m7.panel",cy*Y+.093*Z,(.0534,.04045,.001),"aluminium","front-panel",base,
        shape="panel",panel_thickness_m=.002,panel_corners_m=polygon(0,cy,.0534,.04045),
        panel_holes_m=holes)
    body("m7.plenum",.046*Y+.084*Z,(.049,.013,.003),"black_anodize","air-plenum",front)
    for j,x in enumerate((-.049,.049)):
        for i,y in enumerate((.032,.060)):
            _seat(m,_lathe(f"m7.screw{j}{i}",[x,y,.094],Z,
                [(0,0),(0,.0024),(.0005,.0024),(.001,.002),(.001,.0009),(.0003,.0009),(.0003,0)],
                "stainless-steel",role="panel-screw"),front)
    for part in dsub("m7.command",[-.023,.021,.094],Z,Y,shell="B",gender="female",mount="panel"):
        _seat(m,part,front)
    power = body("m7.supply",[.027,.012,.089],(.0109,.0049,.005),
        "black_anodize","dc-inlet",front,required_supply_v=24.,minimum_supply_w=120.)
    for j,name in enumerate(("main+","main-","control+","control-","pe")):
        centre = np.array([.027+(j-2)*.0038,.012,.094])
        _seat(m,_lathe("m7."+name,centre,Z,[(0,.0005),(0,.00125),(.0005,.00125),
              (.0005,.0005),(0,.0005)],"brass",role="dc-contact"),power)
        _port(power,name,"electrical-contact",centre,Z,.0005,mating=False,role=name)
    _seat(m,_lathe("m7.serial",[.036,.026,.094],Z,[(-.003,0),(-.003,.0048),
        (.001,.0048),(.001,.0038),(0,.0038),(0,0)],"black_anodize",role="service-socket"),front)
    path = _service_loop(np.array([-.031,.062,.094]))
    cable = _seat(m,_tube("m7.armour",path,.0032,"cable-band-yellow",sides=20,
        role="armored-fiber",removable=False,transport_domain="captive-optical-feed",
        length_m=route_length_m(path)),front)
    tail = path[-1]
    cell = body("m7.isolator",tail+.018*Z,(.013,.012,.018),"black_anodize","output-isolator",cable)
    for j,x in enumerate(np.linspace(-.011,.011,10)):
        body(f"m7.fin{j}",tail+.018*Z+x*X+.013*Y,(.0007,.001,.018),
             "black_anodize","isolator-fin",cell)
    tip = tail+.067*Z
    tube = _seat(m,_lathe("m7.output",tip,Z,[(-.031,.0045),(-.031,.0095),(-.002,.0095),
        (-.002,.0098),(0,.0098),(0,.0045),(-.031,.0045)],
        "black_anodize",role="collimated-output",segments=80),cell)
    _port(tube,"output","optical-aperture",tip,Z,.0045,mating=False,role="beam-front")
    _seat(m,_lathe("m7.window",tip,Z,[(-.003,0),(-.003,.0045),(-.001,.0045),(-.001,0)],
        "FUSED-SILICA",role="isolator-window",segments=80,output_spec=RATING.copy()),tube)
    # Net shipping datum is an assembly mass, not a density estimate per sheet.
    base.mass_kg = RATING["net_mass_kg"]-sum(p.mass_kg for p in m.parts if p is not base)
    if base.mass_kg<=0:
        raise ValueError("Accessory mass exceeds the source specification")
    return m


def qualify(*,voltage_v,supply_capacity_w,ambient_c,airflow,output="captive-isolator"):
    """Nameplate compatibility only. No imaginary CW or arbitrary pulse train."""
    if not all(np.isfinite(x) for x in (voltage_v,supply_capacity_w,ambient_c)):
        raise ValueError("Missing source conditions")
    return dict(supply=voltage_v==RATING["voltage_v"] and supply_capacity_w>=RATING["minimum_supply_w"],
                cooling=bool(airflow) and RATING["operating_c"][0]<=ambient_c<=RATING["operating_c"][1],
                optics=output==RATING["output_kind"])
