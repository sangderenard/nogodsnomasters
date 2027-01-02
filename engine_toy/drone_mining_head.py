"""Fixed survey-collar option. No roll motor, reference pickoffs or phase acquisition.

Bench fit drawing. The five service cases are removable supply envelopes, not
miniature versions of the JPT source. A seated fiber does not confer a power
rating. Aperture tests receive explicitly supplied, incoherent radiant weights.
"""
import numpy as np
from connector_bin import _lathe,_box,_tube
from drone_laser_wheel import module
from drone_optical_pod import circle,housing_plate,SKIN,SS,BRASS,AL
from drone_thruster_pack import _turn
from drone_zoom import cartridge,FRONT
from light_table_parts import _machine,_port,_contact,plano_convex
from light_table_delivery import KIND,CABLE,FERRULE,terminator,_end
from light_table_scene import compose,Placement
from modular_assembly import AssembledMachine
from scatter_cluster import X,Y,Z,_seat
from hardware_construction import route_length_m

MM=.001
REAR=.0752
FOCUS=.2943
VERTEX=.1443
WORK=(0,1,2)
PORTS=((-8.,0.),(0.,0.),(8.,0.),(-27.,29.),(27.,29.))
LABELS=("work.a","work.b","work.c","uv","ir")
PUPIL_R=.00135
PUPILS=np.array([_turn(Z,a)@Y for a in (0.,120.,240.)])*.00193
# Axial minima of mean-square spot radius through the mounted two-group
# cartridge on the 149.3 mm green card, measured with drone_optical_bench.
WORK_FOCUS_M=(.010052078491824726,.0072941690680271105)
FOCUS_TRAVEL_MM=4.


def _annulus(m,name,base,at,a,b,inside,outside,material,role,**kw):
    return _seat(m,_lathe(name,at,Z,[(a,inside),(a,outside),(b,outside),(b,inside),(a,inside)],
                         material,role=role,segments=96,**kw),base)


def _box_at(m,name,base,at,half,material,role):
    return _seat(m,_box(name,at,half,np.eye(3),material,role=role),base)


def _fresnel(m,barrel,lens,shift_mm,wave):
    """Swappable stepped positive group in the existing 8 mm bore.

    Each zone retains the parent asphere's local slope. The valleys are
    physical radial walls, not corrections applied to outgoing rays.
    """
    from camera_designer.light_bake_export import _sag
    from optical_bench_parts import _slide
    if not np.isfinite(shift_mm) or abs(shift_mm)>FOCUS_TRAVEL_MM:
        raise ValueError("Work focus outside the physical stops")
    stroke=FOCUS_TRAVEL_MM*MM
    shift=shift_mm*MM
    vertex=(VERTEX+shift)*Z
    joint=_slide(Z,-stroke,stroke,"work_focus",value_m=shift,parent=barrel.identity)
    holder=_annulus(m,"objective.slide",barrel,vertex,-.00085,.00025,.0038,.00397,
                    BRASS,"focus-cell",joint=joint)
    for label,a,b in (("rear",-.00085,-.0006),("front",0.,.00025)):
        _annulus(m,"objective."+label,holder,vertex,a,b,.0036,.0038,SKIN,"objective-keeper")
    for label,at in (("near",VERTEX-stroke-.0011),("far",VERTEX+stroke+.00025)):
        _annulus(m,"objective.stop."+label,barrel,np.zeros(3),at,at+.00025,.00365,.004,SS,"focus-limit")
    zone=np.linspace(0.,.0036,17)
    profile=[(-.0006,0.),(-.0006,.0038),(0.,.0038),(0.,zone[-1])]
    for i in reversed(range(len(zone)-1)):
        r=np.linspace(zone[i+1],zone[i],9)
        z=_sag(-lens["radius_of_curvature_m"],lens["conic_constant"],r)
        profile.extend(zip(z-z[-1],r))
    drawing=dict(form="refractive-fresnel",glass="FUSED-SILICA",vertex_m=vertex.tolist(),
                 axis=Z.tolist(),diameter_m=.0076,center_thickness_m=.0006,zone_edges_m=zone.tolist(),
                 parent_radius_m=lens["radius_of_curvature_m"],parent_conic=lens["conic_constant"])
    _seat(m,_lathe("objective.shared",vertex,Z,profile,"FUSED-SILICA",role="common-objective",
              segments=160,optic=drawing,design_wave_m=wave,work_plane_m=FOCUS),holder)


def _objective(m,parent,fresnel_mm):
    """Three separate pupils use one common working plane. No coherent addition."""
    from camera_designer.volume_march import glass
    from camera_designer.light_bake_export import _sag
    wave=1.064e-6
    n=float(glass("FUSED-SILICA").index(np.array([wave]))[0])
    lens=plano_convex(FOCUS-VERTEX,.008,n,edge_thickness_m=.001,aspheric=True)
    lens.update(glass="FUSED-SILICA",axis=Z.tolist(),vertex_m=(VERTEX*Z).tolist())
    r=np.linspace(.004,0,81)
    z=_sag(-lens["radius_of_curvature_m"],lens["conic_constant"],r)
    t=lens["center_thickness_m"]
    cell=_annulus(m,"objective.barrel",parent,np.zeros(3),.120,.146 if fresnel_mm is None else .149,
                  .004,.0056,SKIN,"work-barrel")
    if fresnel_mm is None:
        _seat(m,_lathe("objective.shared",VERTEX*Z,Z,[(-t,0.),(-t,.004),*zip(z,r)],"FUSED-SILICA",
            role="common-objective",segments=160,optic=lens,design_wave_m=wave,work_plane_m=FOCUS),cell)
        _annulus(m,"objective.lock",cell,np.zeros(3),VERTEX,.1455,.00375,.004,BRASS,"objective-keeper")
    else:
        _fresnel(m,cell,lens,fresnel_mm,wave)
    housing_plate(m,"objective.mask",132.*Z,circle(X,Y,4.),
        [circle(X,Y,PUPIL_R/MM)+p/MM for p in PUPILS],.4,SKIN,"work-stop",cell)
    return cell


def _case(m,body,index,at):
    name=LABELS[index]
    # Paired insulated terminal and optical outlet. The shell can be withdrawn
    # forward after opening the bail, independently of the other four cases.
    top=at+.112*Y
    hw=.00365 if index<3 else .009
    case=_box_at(m,name+".can",body,top+.033*Z,(hw,.014,.033),SKIN,"source-canister")
    case.attributes.update(service_line=name,installed_rating_w=None,requires_source=True)
    for z in (.004,.060):
        _box_at(m,name+f".band{z}",case,top+z*Z,(hw+.00021,.0144,.001),
                "brass" if index<3 else "aluminium","case-band")
    for j in (-1,1):
        p=top+.066*Z+j*hw*.52*X
        _port(case,"lv"+str(j),"electrical-contact",p,Z,.0008,mating=False,
              role="supply-positive" if j>0 else "supply-return")
        _annulus(m,name+".jack"+str(j),case,p,0,.002,.0008,.0013,"brass","power-jack")
    _box_at(m,name+".catch",case,top+.035*Z+.015*Y,(hw*.7,.001,.006),SS,"case-catch")
    _port(case,"delivery",KIND,top,-Z,FERRULE,role="dedicated-output")
    return case,top


def _feed(m,plate,i,case,top,at):
    name=LABELS[i]
    # A formed return arc in each lead's own plane. The 56 mm radius is
    # larger than the 50 mm static minimum of this patch specification.
    a=np.linspace(0,np.pi,81)
    r=(top[1]-at[1])/2
    if r<CABLE["min_bend_m"]:
        raise ValueError("Installed service fiber violates the bend envelope")
    path=top-.008*Z-np.outer(r*(1.-np.cos(a)),Y)-np.outer(r*np.sin(a),Z)
    if i in WORK:
        sock=_annulus(m,name+".receptacle",plate,at,0,.004,FERRULE,.0031,SS,"dedicated-socket")
        _port(sock,"input",KIND,at,-Z,FERRULE,role="dedicated-input")
    else:
        # The passive CPS cartridge carries its own socket at the rear datum.
        sock=_annulus(m,name+".collar",plate,at,0,.004,.0055,.006,SS,"insert-collar")
    wire=_seat(m,_tube(name+".feed",path,CABLE["jacket_radius_m"],"cable-band-yellow",sides=18,
        role="mining-guide",length_m=route_length_m(path)+.016,bend_radius_m=r,
        cable_spec=CABLE.copy(),service_line=name),sock)
    for j,(point,port) in enumerate(((top,case.ports[-1]),(at,sock.ports[-1] if i in WORK else None))):
        tip=_seat(m,_lathe(name+".plug"+str(j),point,-Z,
            [(0,0),(0,FERRULE),(.002,FERRULE),(.002,.0024),(.005,.0024),
             (.007,.0015),(.008,.001),( .008,0)],SS,role="delivery-ferrule"),wire)
        _port(tip,"tip",KIND,point,Z,FERRULE,role="delivery-tip")
        if port is None:
            continue  # Mated to the actual cartridge after composition.
        edge=_contact(tip.identity+".mate",port.part,tip.identity)
        edge.attributes.update(a_port=port.identity,b_port=tip.ports[-1].identity,
                               transport_domain=KIND,removable=True)
        m.lines.append(edge)
    return sock


def _frame(fresnel_mm=None):
    m=_machine("mine-ring","Mining optical ring","Fixed, direct-feed instrument")
    root=_annulus(m,"mount",None,np.zeros(3),0,.005,.050,.056,AL,"mining-seat")
    _port(root,"seat","structural-mount",np.zeros(3),-Z,.056,role="head-seat")
    # Rear is open for the harness. Four struts pass the shoulder load.
    for i,angle in enumerate((45,135,225,315)):
        v=_turn(Z,angle)@X
        _seat(m,_lathe(f"mount.post{i}",.053*v,Z,[(.005,0),(.005,.0028),(.075,.0028),(.075,0)],
                      SS,role="load-post"),root)
    stock=_annulus(m,"stock",root,np.zeros(3),.075,.143,.049,.052,SKIN,"fixed-jacket")
    for i,z in enumerate(np.linspace(.076,.140,15)):
        _annulus(m,f"fin{i}",stock,np.zeros(3),z,z+.0012,.052,.056,
                 AL if i%5==0 else SKIN,"heat-fin")
    # Front has independent optical bores. The old ball and its on-axis
    # receiver are absent. Only the two sensor prescriptions carry over.
    holes=[(0,0,5.61),(-15,0,6.51),(14.,0,5.98),(-27,29,5.53),(27,29,5.53),
           (-10,-15,1.15),(10,-15,1.15)]
    for i in range(12):
        v=_turn(Z,30*i+15)@X
        holes.append((46*v[0],46*v[1],1.53))
    plate=housing_plate(m,"face",142.*Z,circle(X,Y,49.,192),
        [circle(X,Y,r)+u*X+v*Y for u,v,r in holes],2.,AL,"mining-face",stock)
    for i,(x,y,_) in enumerate(holes[7:]):
        _seat(m,_lathe(f"lock{i}",MM*(x*X+y*Y+143*Z),Z,
            [(-.004,0),(-.004,.0015),(0,.0015),(0,.0024),(.001,.0024),(.0015,.002),
             (.0015,.0009),(.0005,.0009),(.0005,0)],SS,segments=12,role="face-bolt"),plate)
    _objective(m,plate,fresnel_mm)
    from drone_rgb_finder import mount
    for k,name in ((-1,"pickoff"),(1,"through")):
        p=.010*k*X-.015*Y+.143*Z
        _annulus(m,"finder.rim."+name,plate,p,-.002,.0006,.00072,.00114,BRASS,"finder-bezel")
        mount(m,plate,pole=p,view=Z,lateral=Y,branch=name+".")
    # Three work guides and two inspection inserts, with a separate power
    # rail and one replaceable cassette per line.
    for s in (-1,1):
        _box_at(m,f"rack.cheek{s}",stock,s*.041*X+.067*Y+.107*Z,(.002,.026,.016),AL,"cassette-bracket")
    rail=_box_at(m,"rack.shelf",stock,.0953*Y+.1082*Z,(.043,.0023,.033),AL,"cassette-guide")
    for i,((x,y),name) in enumerate(zip(PORTS,LABELS)):
        at=MM*(x*X+y*Y)+REAR*Z
        base=rail
        if i not in WORK:
            base=_box_at(m,name+".riser",rail,x*MM*X+.1121*Y+.1082*Z,
                         (.007,.0145,.033),AL,"cassette-riser")
        case,top=_case(m,base,i,at)
        socket=_feed(m,plate,i,case,top,at)
        if i<3:
            end=PUPILS[i]+.1245*Z
            f=np.linspace(0.,1.,49)[:,None]
            start=at+.004*Z
            path=start+(end-start)*f**2*(3-2*f)+((f-f**2*(3-2*f))*(end[2]-start[2]))*Z
            guide=_seat(m,_tube(name+".internal",path,.00048,"black_anodize",role="internal-guide",
                length_m=route_length_m(path),sides=14),socket)
            cell=_end(m,i,guide,end,Z,False,wavelength_m=1.064e-6,bore_m=.00159,
                      pupil_m=PUPIL_R,glass_radius_m=.00145,prefix=name+".")
            cell.attributes.update(channel=i,clear_m=PUPIL_R)
            _port(guide,"tip",KIND,end,Z,FERRULE,role="internal-tip")
            edge,=(e for e in m.lines if (e.a,e.b)==(guide.identity,cell.identity))
            edge.attributes.update(a_port=guide.ports[-1].identity,b_port=cell.ports[0].identity,
                                   transport_domain=KIND,removable=False)
    return m


def _registration(k,mask):
    from drone_rgb_registration import projector,placement
    if type(k) is not int or k not in range(3):
        raise ValueError("Select one seated pen")
    p,R=placement()
    axis=R[:,2]
    v=-R[:,0]
    radius=.0127
    pivot=p-radius*v
    wheel=_machine("pen-drum","RGB registration","One common S1 mask, three selectable emitters")
    shaft=_seat(wheel,_lathe("shaft",pivot,axis,[(-.075,0),(-.075,.004),(-.002,.004),(-.002,0)],
        SS,role="pen-index",selected=k,detents_deg=[0.,120.,240.]))
    placements=[]
    for i in range(3):
        delta=_turn(axis,(i-k)*120.)@v
        at=pivot+radius*delta
        unit,emitter=module(i)
        emitter.update(gain=0.,purpose="qr-registration",selected=i==k)
        placements.append(Placement("pen"+str(i),unit,tuple(at-R@emitter["face_center_m"]),tuple(map(tuple,R))))
        for j,z in enumerate((-.066,-.007)):
            seat=_seat(wheel,_lathe(f"pen.{i}.{j}",at+z*axis,axis,
                [(-.002,.006),(-.002,.007),(.002,.007),(.002,.006),(-.002,.006)],
                AL,role="pen-seat"),shaft)
            _seat(wheel,_lathe(f"shim.{i}.{j}",at+z*axis,axis,
                [(-.002,.0055),(-.002,.006),(.002,.006),(.002,.0055),(-.002,.0055)],
                "cable-band-"+("red","green","blue")[i],role="pen-shim",thickness_m=.0005),seat)
            lo,hi=.004,radius-.007
            _seat(wheel,_box(f"spoke.{i}.{j}",pivot+z*axis+(.5*(lo+hi))*delta,
                (.5*(hi-lo),.001,.0014),[delta,np.cross(axis,delta),axis],AL,role="pen-spoke"),shaft)
    placements.extend([Placement("index",wheel,(0.,0.,0.)),
                       Placement("registration",projector(range_mm=150.,mask=mask),tuple(p),tuple(map(tuple,R)))])
    return placements


def head(*,rgb=0,cap=True,zoom=0.,focus_m=None,metrology=True,mask="qr",fresnel_mm=None):
    """Static service pose. No selector or rotating coupling on any of the five fibers."""
    m=_frame(fresnel_mm)
    if cap:
        from drone_contact_cap import install
        install(m,next(p for p in m.parts if p.identity=="face"),FOCUS)
    placements=[Placement("ring",m,(0.,0.,0.)),*_registration(rgb,mask)]
    if focus_m is None and zoom in (0.,1.):
        focus_m=WORK_FOCUS_M[int(zoom)]
    wide=cartridge(zoom,focus_m,metrology=metrology,work_imager=True)
    placements.append(Placement("receiver",wide,tuple(-.015*X+(.145-FRONT)*Z)))
    for k in (3,4):
        unit,e=terminator(k)
        x,y=PORTS[4 if k==3 else 3]
        at=MM*(x*X+y*Y)+.148*Z
        placements.append(Placement("inspection"+str(k),unit,tuple(at-e["face_center_m"]-.001*Z)))
    doc=compose(placements)
    nodes={n["identity"]:n for n in doc["nodes"]}
    for k,name in ((3,"ir"),(4,"uv")):
        tip,=nodes["ring/"+name+".plug1"]["ports"]
        socket,=nodes[f"inspection{k}/collimator.socket"]["ports"]
        np.testing.assert_allclose(tip["position"],socket["position"],rtol=0,atol=1e-12)
        np.testing.assert_allclose(tip["direction"],-np.array(socket["direction"]),rtol=0,atol=1e-12)
        tip["connected_to"],socket["connected_to"]=socket["identity"],tip["identity"]
        doc["edges"].append(dict(identity="ring/"+name+".plug1.mate",a=socket["part"],b=tip["part"],
            a_port=socket["identity"],b_port=tip["identity"],transport_domain=KIND,
            removable=True,constraint="rigid-distance",in_view=False,radius=0.))
    doc.update(work_plane_m=FOCUS,registration=rgb,phase_collection=False,switched=False)
    return AssembledMachine("mining-head","Fixed mining head","Rear-entry direct fibers and RGB index",doc)
