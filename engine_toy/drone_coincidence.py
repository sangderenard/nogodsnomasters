"""Opposed 850 nm focusing marks. Millimetres in the optical drawing.

A common axial stroke moves both sources. Opposing straight cam slots
translate the masks outboard to converge the images at the conjugate.
The two dot-only inserts use the same law with a shorter baseline.
"""
from functools import lru_cache
import numpy as np
from connector_bin import _box,_lathe
from light_table_scene import _placed
from light_table_parts import _machine,_contact,plano_convex,_port
from optical_bench_parts import _slide
from drone_optical_pod import MM,SKIN,SS,housing_plate,circle
from scatter_cluster import _seat,X,Y,Z

ARM,SMALL=13.,10.15
FOCAL=7.5
POLE=44.30
DOT_POLE=21.68
STROKE=2.45
DOT_RADIUS_MM=.055
PITCH=.052
MINIMUM=150.
WAVE=850.e-9
STOP=.72


@lru_cache(maxsize=1)
def scrim():
    """One version-1 symbol with a four-module clear margin on each edge."""
    from reportlab.graphics.barcode.qrencoder import QRCode,QRErrorCorrectLevel
    qr=QRCode(1,QRErrorCorrectLevel.L)
    qr.addData("S1")
    qr.make()
    return np.pad(np.asarray(qr.modules,bool),4)


@lru_cache(maxsize=2)
def lens(small):
    from camera_designer.volume_march import glass
    from camera_designer.light_bake_export import _sag
    n=float(glass("N-BK7").index(np.array([WAVE]))[0])
    d=2.18 if small else 3.
    spec=plano_convex(FOCAL*MM,d*MM,n,edge_thickness_m=.32*MM,aspheric=True)
    r=np.linspace(d*.5*MM,0.,97)
    t=spec["center_thickness_m"]
    profile=[(-t,0.),(-t,r[0]),*zip(_sag(-spec["radius_of_curvature_m"],spec["conic_constant"],r),r)]
    return spec,profile,t/MM/n


def conjugate(distance_mm,small=False,*,arm_mm=None):
    """First-order conjugates at the powered face, including the glass path."""
    if not np.isfinite(distance_mm) or distance_mm<MINIMUM:
        raise ValueError("Focus marks need a finite range of at least 150 mm")
    b,x=(SMALL,DOT_POLE) if small else (ARM,POLE)
    if arm_mm is not None:
        b=arm_mm
    spec,_,reduced=lens(small)
    stroke=FOCAL**2/(distance_mm+reduced-FOCAL)
    return x-spec["center_thickness_m"]/MM-FOCAL-stroke,b*stroke/FOCAL,stroke


def rectangle(w,h):
    return np.array([a*w*Y+b*h*Z for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))])


def reticle(m,key,k,origin,base,mode):
    # The same physical gate carries the contact mask and an independent
    # round stop. In dot mode the entire QR, including its border, is parked.
    v=k*Z
    pos=0. if mode=="qr" else STROKE
    centre=origin-pos*v
    hole=.5*len(scrim())*PITCH
    panel=housing_plate(m,key,centre,rectangle(.94,.94+STROKE/2)+STROKE/2*v,
                         [rectangle(hole,hole),circle(Y,Z,DOT_RADIUS_MM,36)+STROKE*v],
                         .040,SKIN,"projector-scrim",base)
    panel.attributes.update(joint=_slide(-v,0.,STROKE*MM,"scrim",value_m=pos*MM,
                            parent=base.identity),selected=mode,dot_radius_m=DOT_RADIUS_MM*MM,
                            module_m=PITCH*MM,symbol="S1",clear_width_m=2*hole*MM)
    # Both transparencies have the same orientation in the image, even
    # though their slides withdraw in opposite directions. One box per run.
    for i,row in enumerate(scrim()[::-1,::-1]):
        edges=np.flatnonzero(np.diff(np.r_[False,row,False].astype(int)))
        for a,b in edges.reshape(-1,2):
            at=centre+((i+.5)*PITCH-hole)*Z+((a+b)*.5*PITCH-hole)*Y
            _seat(m,_box(f"{key}.mask{i}_{a}",at*MM,MM*np.array([.001,(b-a)*PITCH/2,PITCH/2]),
                 np.eye(3),"blackened_steel",role="reticle-print"),panel)
    _seat(m,_box(key+".substrate",MM*(centre-.031*X),MM*np.array([.03,hole,hole]),
         np.eye(3),"N-BK7",role="scrim-substrate"),panel)
    return panel


def install(m,host,*,mode="qr",distance_mm=500.,small=False,arm_mm=None):
    """Matched lamps. Low resolution hardware omits the entire slide and mask."""
    from drone_lights import DIE
    if mode not in ("qr","dot") or (small and mode!="dot"):
        raise ValueError("Only the front projector pair carries scrims")
    spec,shape,_=lens(small)
    x,walk,stroke=conjugate(distance_mm,small,arm_mm=arm_mm)
    b,tip,r,wall=(SMALL,DOT_POLE,1.09,1.34) if small else (ARM,POLE,1.50,1.94)
    if arm_mm is not None:
        b=arm_mm
    maxstroke=conjugate(MINIMUM,small)[2]
    for k in (-1,1):
        name="mark"+str(k)
        at=tip*X+k*b*Y
        tube=_seat(m,_lathe("fixed."+name+".cup",MM*at,X,MM*np.array([(-5.56,r),(-5.56,wall),
             (.16,wall),(.35,wall-.15),(.35,r),(-5.56,r)]),SKIN,
             role="mark-projector",segments=64,mode=mode,side=k,range_mm=distance_mm,
             dot_only=small,baseline_m=2*b*MM),host)
        # Reverse the collimated-input prescription. Its curved face sees
        # the conjugate point and the plane face looks out of the barrel.
        vertex=MM*at-spec["center_thickness_m"]*X
        _seat(m,_lathe("fixed."+name+".lens",vertex,-X,shape,"N-BK7",segments=192,role="mark-objective",
             optic=dict(spec,vertex_m=vertex.tolist(),axis=(-X).tolist())),tube)
        _seat(m,_lathe("fixed."+name+".pupil",MM*at,X,MM*np.array([(0.,STOP),(0.,r),
             (.1,r),(.1,STOP),(0.,STOP)]),"blackened_steel",role="mark-pupil",segments=96,
             aperture_m=STOP*MM),tube)
        # A 1:1 yoke stroke with a mirrored slope b/f on the two followers.
        origin=x*X+k*(b+walk)*Y
        travel=-X+k*(b/FOCAL)*Y
        length=np.linalg.norm(travel)
        base=_seat(m,_box(name,MM*(origin-1.31*X),MM*np.array([.16,.92,.92]),np.eye(3),
           "fr4-laminate",role="mark-follower",cam_slope=k*b/FOCAL,stroke_m=stroke*MM,
           joint=_slide(travel/length,0.,maxstroke*length*MM,"mark_focus",
                        value_m=stroke*length*MM)),host)
        # The back of the sleeve carries the inclined guide.
        normal=np.cross(Z,travel/length)
        track=origin-stroke*travel+.5*maxstroke*travel-1.31*X
        _seat(m,_box("cam."+name,MM*(track-1.04*k*Z),MM*np.array([.80,.95,.12]),
            [travel/length,normal,Z],SS,role="focus-cam"),host)
        current,volts,eff,wl=DIE["nir"]
        die_at=(origin-.8*X)*MM
        source=_seat(m,_box(name+".nir",die_at,MM*np.array([.35,.80,.80]),np.eye(3),
            "blackened_steel",role="mark-illuminator",led=dict(form="spectral-die",colour="nir"),
            emitter=dict(profile="studio_calibration_nir850",probe_nm=wl,gain=0.,
              direction=X.tolist(),face_center_m=(die_at+.00035*X).tolist(),numerical_aperture=.5,
              rated_current_a=current,voltage_v=volts,radiant_efficiency=eff)),base)
        for j,net in enumerate(("LED+","LED-","SYNC")):
            _port(base,net,"electrical-contact",MM*(origin-1.47*X+(j-1)*.45*Y),-X,.00012,
                  mating=False,role="mark-"+net)
        if small:
            stop=housing_plate(m,name+".dot",origin,circle(Y,Z,.94),[circle(Y,Z,.055)],
                               .04,SKIN,"projector-dot-stop",base)
            stop.attributes.update(dot_radius_m=.055*MM)
        else:
            reticle(m,name+".gate",k,origin,base,mode)


def fit_guide(m,panel,aim,*,distance_mm=500.):
    """Seat the matched plain-dot inserts in the two guide cover bores."""
    pair=_machine("marks","Dot pair","Opposed range marks")
    install(pair,panel,mode="dot",small=True,distance_mm=distance_mm)
    r=aim@np.column_stack((Z,X,Y))
    for p in pair.parts:
        p.position=tuple(r@p.position)
        p.attributes=_placed(p.attributes,r,np.zeros(3))
        if "box_axes" in p.attributes:
            p.attributes["box_axes"]=(np.asarray(p.attributes["box_axes"])@r.T).tolist()
        for port in p.ports:
            port.position=r@port.position
            port.direction=r@port.direction
        m.parts.append(p)
    m.lines.extend(pair.lines)


def witness(nodes,*,distance_mm,tilt_deg=0.,samples=25):
    """Trace both installed reticles through their solid glass onto a test plane.

    Returns geometric intercepts in the target frame, before surface return,
    receiver sampling or noise. Uses the stopped centre and eight field
    positions for QR. No range is inferred from the known plane.
    """
    from contextlib import closing
    from camera_designer import volume_march as vm
    from vehicle_mesh import _node_solid_geometry
    cups=[n for n in nodes if n.get("part_role")=="mark-projector"]
    if len(cups)!=2 or not np.isfinite(distance_mm) or distance_mm<=0 or abs(tilt_deg)>=80:
        raise ValueError("Select one projected pair and a valid witness")
    poles=np.asarray([n["reference_position"] for n in cups])
    forward=np.asarray(cups[0]["lathe_axis"])
    across=poles[1]-poles[0]
    across/=np.linalg.norm(across)
    up=np.cross(forward,across)
    centre=poles.mean(0)+MM*distance_mm*forward
    normal=forward-np.tan(np.deg2rad(tilt_deg))*across
    # Measure the actual active positions of the two physical stops.
    grid=np.mgrid[-1:2,-1:2].reshape(2,-1).T*10*PITCH if cups[0]["mode"]=="qr" else np.zeros((1,2))
    # Equal-area sunflower sampling avoids launching a full row of rays
    # down the same tessellation seam on every rotationally symmetric lens.
    i=np.arange(samples*samples,dtype=float)+.5
    angle=i*np.pi*(3.-np.sqrt(5.))
    uv=np.sqrt(i/len(i))[:,None]*np.column_stack([np.cos(angle),np.sin(angle)])
    branches=[]
    for cup,pole in zip(cups,poles):
        def sibling(role):
            group=cup["identity"].rsplit("fixed.",1)[0]
            stem=group+"mark"+str(cup["side"])
            node,=(p for p in nodes if p.get("part_role")==role and
                (p["identity"].startswith(stem+".") or p["identity"].startswith(group+"fixed.mark"+str(cup["side"])+".") ))
            return node
        lens_node=sibling("mark-objective")
        if cup["dot_only"]:
            mark=np.array(sibling("projector-dot-stop")["reference_position"])
        else:
            mask=sibling("projector-scrim")
            mark=np.array(mask["reference_position"])
            if mask["selected"]=="dot":
                mark-=np.array(mask["joint"]["axis"])*STROKE*MM
        # Work about the lens vertex to preserve precision on a placed drone.
        tri=_node_solid_geometry(lens_node)[0].reshape(-1,3,3)-pole
        glass=lens_node["optic"]
        stop=sibling("mark-pupil")
        pupil=-glass["center_thickness_m"]*forward+stop["aperture_m"]*uv@np.stack([across,up])
        origins=mark-pole+grid*MM@np.stack([across,up])
        start=np.repeat(origins,len(pupil),axis=0)
        d=np.tile(pupil,(len(grid),1))-start
        with closing(vm.Body(tri)) as solid:
            result=vm.march(solid,vm.glass(glass["glass"]),start,d,np.full(len(start),WAVE),seed=531)
        p=result["position_m"]+pole
        v=result["direction"]
        valid=(result["ending"]==vm.LEFT)&(result["entries"]==1)&(result["faces"]==2)&((v@normal)>0.)
        # A direct projection must leave at the flat front face. Rays leaving
        # the back or the barrel are not a transmitted pupil sample.
        at_plane=np.abs((p-pole)@forward)<=solid.radius_m*2e-7
        wrong_face=int(np.count_nonzero(valid&~at_plane))
        valid &= at_plane
        for depth,_ in stop["lathe_profile_m"]:
            u=p-pole
            dt=np.divide(depth-u@forward,v@forward,out=np.zeros(len(u)),where=valid)
            valid &= np.linalg.norm((u+dt[:,None]*v)@np.stack([across,up]).T,axis=1)<=stop["aperture_m"]
        t=np.divide((centre-p)@normal,v@normal,out=np.zeros(len(p)),where=valid)
        hit=(p-centre+t[:,None]*v)@np.stack([across,up]).T/MM
        points=hit.reshape(len(grid),-1,2)
        good=(valid&(t>0.)).reshape(len(grid),-1)
        if not good.any(1).all():
            raise ValueError("A projected field point never crossed the glass")
        c=np.array([a[b].mean(0) for a,b in zip(points,good)])
        rms=[np.sqrt(np.mean(np.sum((a[b]-q)**2,axis=1))) for a,b,q in zip(points,good,c)]
        branches.append(dict(centres_mm=c.tolist(),rms_mm=np.array(rms).tolist(),passed=good.sum(1).tolist(),
                             per_point=len(uv),wrong_face=wrong_face))
    left,right=[np.array(b["centres_mm"]) for b in branches]
    return dict(distance_mm=distance_mm,tilt_deg=tilt_deg,field_mm=grid.tolist(),branches=branches,
                disparity_mm=(right-left).tolist(),width_mm=float(np.ptp((right+left)[:,0]/2)))

