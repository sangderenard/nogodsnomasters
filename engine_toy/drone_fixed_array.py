"""Fixed six-input derivative of the survey head, in the projector's +X frame.
The native diagram starts at the emitting faces, including the three polished
fiber ends. No guide, phase or combining efficiency is assigned to those faces.
"""
from pathlib import Path
import json
import numpy as np
from connector_bin import _box,_lathe,_tube
from drone_optical_pod import circle,housing_plate,SKIN,SS,AL,BRASS,MM
from drone_five_projector import Projector
from drone_five_focus import train,reader,axis_frame,z
from drone_thruster_pack import _turn
from drone_laser_wheel import module,NAMES,RADIUS
from drone_mirror_block import face,BAND,MID
from drone_roll import SHELL_RX
from drone_coincidence import install,ARM,POLE
from drone_zoom import cartridge,FRONT
from drone_guide_lamp import FOCUS_M
from light_table_parts import _machine,_port,_contact,kit
from light_table_delivery import CABLE,KIND,FERRULE
from light_table_scene import compose,Placement,yaw
from scatter_cluster import X,Y,Z,_seat
from modular_assembly import AssembledMachine

RGB=18.*Y
SLOT=2*BAND*Z
FOOT=241.
QR=2*POLE
LENS=90.
ID=np.eye(3)
FORWARD=np.asarray(yaw(np.pi/2))

def place(name,unit,at,rot=ID):
    return Placement(name,unit,tuple(MM*at),tuple(map(tuple,rot)))

def turn(m,key,axis,at,points,material,role,parent,**kw):
    return _seat(m,_lathe(key,MM*at,axis,MM*np.asarray(points),material,
                  role=role,segments=96,**kw),parent)

def ring(m,name,at,lo,hi,r,R,base,role,material=SKIN):
    return turn(m,name,X,at,[(lo,r),(lo,R),(hi,R),(hi,r),(lo,r)],material,role,base)

def double_hardware(machine):
    # The front casting, slides and filter wheels share the original datum.
    def dimensions(a):
        for k,v in a.items():
            if isinstance(v,dict):
                dimensions(v)
            elif v is not None and (k.endswith('_m') or k=='position') and k not in ('wavelength_m','curvatures_per_m'):
                a[k]=(np.asarray(v)*2.).tolist()
            elif k=='curvatures_per_m':
                a[k]=(np.asarray(v)/2.).tolist()
    for p in machine.parts:
        p.position=tuple(2*np.asarray(p.position))
        p.half_extent_m=tuple(2*np.asarray(p.half_extent_m))
        p.mass_kg*=8
        dimensions(p.attributes)
        for port in p.ports:
            port.position=2*np.asarray(port.position)
            port.radius_m*=2
    for e in machine.lines:
        e.radius*=2
        dimensions(e.attributes)

def front(rgb,wide,mode):
    m=_machine("fixed-front","Fixed twin-selector front","Independent optical wheels")
    shell=turn(m,"armor.shell",X,0*X,SHELL_RX,SKIN,"mirror-block",None,stationary=True)
    deck=ring(m,"index.lock",0*X,38.8,44.65,20.30,21.25,shell,"fixed-register",SS)
    rear=face(m,deck,("open","open"),True,fixed_selectors={"pickoff":rgb,"through":wide})
    double_hardware(m)
    for p in m.parts:
        if p.part_role=="beam-wheel":
            p.attributes["service"]="rgb" if "pickoff" in p.identity else "wide"
        if p.part_role=="phase-insert" and "through" in p.identity:
            optic=p.attributes['optic']
            p.attributes['optic']=dict(form='plane-parallel',glass=p.material,
                     axis=X.tolist(),center_m=optic['center_m'],thickness_m=optic['thickness_m'])
            p.part_role="filter-insert"
    for k in (-1,1):
        ring(m,"qr.bush"+str(k),2*k*ARM*Y,77.7,89.2,1.96,3.92,rear,"mark-seat",BRASS)
    marks=_machine("marks","Conjugate pair","Original size lenses and movable masks")
    install(marks,marks.parts[0] if marks.parts else None,mode=mode,distance_mm=FOOT-QR,arm_mm=2*ARM)
    # Axial magazine sits behind the through wheel. The shoulder never enters its swept volume.
    receiver=cartridge(0.,FOCUS_M,work_imager=True)
    ring(m,"receiver.lock",-SLOT,61,73.6,4.49,6.41,rear,"receiver-land",SS)
    ring(m,"receiver.land",-SLOT,74.1,77.6,4.49,6.41,rear,"receiver-land",SS)
    return [place("block",m,0*X),place("qr",marks,(QR-POLE)*X),
            place("wide",receiver,(75.65-FRONT/MM)*X-SLOT,FORWARD)]

def flat(m,parent,key,at,d_in,d_out,r):
    normal=d_out-d_in
    normal/=np.linalg.norm(normal)
    return turn(m,key,normal,at,[(-.34,0.),(-.34,r),(0.,r),(0.,0.)],
             "aluminum_mirror","fixed-fold",parent,face_normal=normal.tolist())

def dogleg(m,parent,key,start,end,r):
    d=end-start
    d=d/np.linalg.norm(d)
    flat(m,parent,key+".in",start,X,d,r)
    flat(m,parent,key+".out",end,d,X,r)

def array(*,rgb='open',wide='open',mode='qr'):
    parts=front(rgb,wide,mode)
    m=_machine("back","Two-bank harness","Three work feeds and three referenced color channels")
    mount=ring(m,"mount",0*X,-124,-119,38.,45.,None,"mining-seat",AL)
    _port(mount,"seat","structural-mount",-124*MM*X,-X,.045,role="head-seat")
    stock=ring(m,"jacket",0*X,-119,27.3,34.6,36.9,mount,"fixed-jacket")
    for j in range(12):
        ring(m,"fin"+str(j),0*X,-110+11*j,-108.8+11*j,36.9,42.,stock,"heat-fin",AL)
    bank=dict(nodes=[],calibration_origin_m=[0.,0.,0.])
    row=[]
    pens=[]
    for i,angle in enumerate((0.,120.,240.)):
        u=_turn(X,angle)@Y
        pos=RGB+u*(RADIUS/MM)
        rot=axis_frame(u)
        key=NAMES[i]
        source,em=module(i)
        em.update(gain=1.,source_placement=key)
        line=19*Y+(0.,13.,-13.)[i]*Z
        pens.append(line)
        pole=line-43*X
        parts.append(place(key,source,pole-FORWARD@em["face_center_m"]/MM,FORWARD))
        dogleg(m,stock,key,-31*X+line,-31*X+pos,2.2)
        spec,design,spacing,relay=train(i)
        parts.extend([place(key+"-reducer",design.hardware(spacing,spec=spec),pos,rot),
          place(key+"-reader",reader(spec,open_bench=True,reducer_seat=True),
             pos-(z.FRONT-spec.arm)*rot[:,2]/MM,rot),
          place(key+"-relay",relay.hardware(),pos,rot)])
        bank['nodes'].append(dict(emitter=dict(face_center_m=MM*(pos-RGB-22*X),coherence_id=i+1)))
    # Three collector sectors use the same radial registration as their respective readers.
    part=Projector(focus_mm=5.5,exit_mm=4.8)
    parts.append(place("rgb",part.hardware(bank),RGB))
    work=part.hardware(dict(nodes=[]))
    work.parts[:]=[p for p in work.parts if p.part_role not in ("mirror-post","mirror-blank")]
    kept={p.identity for p in work.parts}
    work.lines[:]=[e for e in work.lines if e.a in kept and e.b in kept]
    double_hardware(work)
    parts.append(place("work",work,0*X))
    dogleg(m,stock,"rgb.fold",48*X+RGB,48*X+SLOT,4.5)
    # Separate jacketed fibers terminate in a single, three-core ferrule.
    for i,k in enumerate((-1,0,1)):
        key="fiber."+str(i)
        a=-12*Y+k*12*Z
        row.append(a)
        socket=ring(m,key+".jack",a,-119,-111,FERRULE/MM,4.75,mount,"dedicated-socket",SS)
        _port(socket,"input",KIND,MM*(a-119*X),-X,FERRULE,role="dedicated-input")
        r=1.22*(_turn(X,120*i)@Y)
        v=np.linspace(0.,1.,97)[:,None]
        route=(-111+103*v)*X+a+(r-a)*(v*v*(3-2*v))
        rho=103**2/(6*np.linalg.norm(r-a))
        if rho*MM<CABLE['min_bend_m']:
            raise ValueError("Bend limit")
        guide=_seat(m,_tube(key+".guide",route*MM,CABLE["jacket_radius_m"],"cable-band-yellow",
                 role="mining-guide",sides=18,cable_spec=CABLE.copy(),bend_radius_m=rho*MM),socket)
        ring(m,key+".tip",r,-8.,-4.,.1,.96,guide,"delivery-ferrule",SS)
        turn(m,key+".face",X,r,[(-4.1,0.),(-4.1,.1),(-4.,.1),(-4.,0.)],
             "black_anodize","fiber-face",guide,emitter=dict(profile="laser_1064nm_YAG",gain=1.,
             face_center_m=((r-4*X)*MM).tolist(),direction=X.tolist(),source_placement=key))
    ring(m,"bundle",0*X,-8,-4,2.19,3.65,stock,"common-ferrule",BRASS)
    for i,(x,holes) in enumerate(((-116,[(v,4.76) for v in row]+[(v,kit("cps_housing_d")/MM/2+.1) for v in pens]),
            (21.,[(0*X,6.35),(RGB,3.18)]))):
        housing_plate(m,"bulkhead"+str(i),x*X,circle(Y,Z,34.6,144),
                 [circle(Y,Z,r)+p for p,r in holes],1.4,SKIN,"reducer-bulkhead",stock)
    ring(m,"axial",0*X,33.4,75.,6.51,7.45,stock,"work-baffle")
    for i in range(3):
        at=36*(_turn(X,120*i+60)@Y)
        turn(m,"probe"+str(i),X,at,[(92.7,0.),(92.7,1.8),(FOOT-3,1.8),(FOOT-3,0.)],
             SS,"contact-strut",stock)
        foot=turn(m,"pad"+str(i),X,at,[(FOOT-3,0.),(FOOT-3,2.6),(FOOT,2.6),(FOOT,0.)],
             BRASS,"surface-feeler",stock)
        _port(foot,"contact","structural-mount",MM*(FOOT*X+at),X,.0026,mating=False,role="work-contact")
    parts.append(place("harness",m,0*X))
    from drone_mining_head import _objective
    cell=_machine("center","Center objective","Common work window")
    # Use the original stock glass with a fixed lip. The two powered
    # upstream groups remain on their respective focus slides.
    from drone_mining_head import VERTEX
    _objective(cell,None,None)
    cell.parts[:]=[p for p in cell.parts if p.part_role not in ("work-stop","work-barrel")]
    cell.lines[:]=[e for e in cell.lines if e.a in {p.identity for p in cell.parts} and e.b in {p.identity for p in cell.parts}]
    ring(m,"objective.seat",0*X,75.,91.5,4.,8.99,stock,"objective-cell",BRASS)
    parts.append(place("center",cell,(LENS-VERTEX/MM)*X,FORWARD))
    doc=compose(parts)
    doc["calibration_origin_m"]=[0.,0.,0.]
    return doc
