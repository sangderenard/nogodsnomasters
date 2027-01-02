"""One removable rotary mirror block on the protected five-colour barrel.

Dimensions of machined parts here are in millimetres. One 45-degree pickoff
moves across the incident beam. The through arm retains its full fold in
either state. Both exit mirrors scan after the split, on the same exposure.
"""
from functools import lru_cache
import numpy as np
from connector_bin import _box,_lathe,_tube
from light_table_parts import _contact,_machine
from light_table_scene import _placed
from drone_accessory_ring import (REGISTER,SKIN,SS,GLASS,PLATE,MM,WALL,turner,
                                  wheels as fit_wheels,validate)
from drone_optical_pod import housing_plate,circle,BRASS
from drone_thruster_pack import _turn
from drone_slip import _land,_wire
from plate_splitter import Plate,NORMAL
from scatter_cluster import _seat,X,Y,Z
from scatter_raster import scan_ports,mirror_basis,fit_flat

# The paired journals and all wheel poses are half-turn images of one another.
EYES=(("pickoff",1),("through",-1))
BAND=9.
CAM=7.5*(Y+Z)
MID=40.4
BACK,FRONT=MID-1.38,MID+1.38
BED,PANE,GLAZED,FACE=42.75,43.15,43.85,44.65
IR_TIP=BED+2.
PICK=21.8
FOLD=26.4
TRAVEL=6.1
SPLITTER=Plate(thickness_m=.0003,half_width_m=.00325,half_height_m=.00255)
# Alternate witness plate. Geometric area division, not a 50% Jones film.
# The aluminium lands and clear intervals occupy the same incident pupil.
RULING = dict(periods=34,fill=.47,thickness_m=1.e-6)


def ir(m,host):
    """The same wide 850 nm cartridge used on the other axes, on the shaft."""
    from drone_zoom import cartridge,FRONT as pole
    from drone_guide_lamp import FOCUS_M
    insert=cartridge(0.,FOCUS_M)
    rot=np.column_stack((-Z,Y,X))
    shift=(IR_TIP*MM-pole)*X
    for part in insert.parts:
        part.position=tuple(rot@part.position+shift)
        part.attributes=_placed(part.attributes,rot,shift)
        if part.attributes.get("box_axes") is not None:
            part.attributes["box_axes"]=(np.asarray(part.attributes["box_axes"])@rot.T).tolist()
        for port in part.ports:
            port.position=rot@port.position+shift
            port.direction=rot@port.direction
        if "sensor" in part.attributes:
            part.attributes["sensor"].update(band_nm=850,mode="passive",on_axis=True)
        m.parts.append(part)
    m.lines.extend(insert.lines)
    m.lines.append(_contact("guide.seat",host.identity,"zoom.shoulder"))


def face(m,shell,slots,protected,mode="qr",mark_mm=500.,closed=(),*,fixed_selectors=None):
    """Common bearing plates on one register. No eye has its own housing."""
    from drone_front_index import AXES,AUX_RADIUS,PLATE_RADIUS,auxiliary,shutter
    from drone_rgb_finder import mount
    def hole(r,at=0.):
        return circle(Y,Z,r,80)+at
    def panel(name,a,b,role,parent,holes,mat=SKIN):
        return housing_plate(m,name,(a+b)*X/2,circle(Y,Z,PLATE_RADIUS,144),holes+extra,b-a,mat,role,parent)
    from drone_coincidence import install,ARM
    extra=[hole(AUX_RADIUS+.01,BAND*d) for _,d,_ in AXES]
    cross=[hole(1.97,k*ARM*Y) for _,k in EYES]
    holes=[hole(4.54)]+cross
    for eye,k in EYES:
        holes.extend((hole(2.61,k*BAND*Z),hole(1.08,k*CAM),
                      hole(.635,k*(BAND+4.05)*Z),hole(.325,k*(CAM+1.72*Y))))
    rear=panel("ring.carrier",BACK-WALL/2,BACK+WALL/2,"wheel-carrier",shell,holes)
    rear.attributes.update(finder_radius_m=.00108)
    cover=panel("ring.cover",FRONT-WALL/2,FRONT+WALL/2,"wheel-cover",shell,holes)
    cover.attributes.update(finder_radius_m=.00108)
    for eye,k in EYES:
        # Each bracket sits on its own foot on the back of the common plate.
        at=(MID-2.2)*X+k*CAM
        foot=_seat(m,_box("finder."+eye+".foot",MM*(at-.01*X-k*4.10*Y),
                MM*np.array([.61,.23,.42]),np.eye(3),SKIN,role="finder-foot",eye=eye),rear)
        mount(m,foot,pole=at*MM,view=X,lateral=k*Y,branch=eye+".")
        setting=slots if fixed_selectors is None else (fixed_selectors[eye],"open")
        fit_wheels(m,rear,setting,MID,(k*BAND*Z,k*CAM),side=k,branch=eye+".",
                   beam_only=fixed_selectors is not None)
    ports=[(eye,role,k*at,r,c) for eye,k in EYES
           for role,at,r,c in (("projector",BAND*Z,2.285,2.17),("finder",CAM,1.265,1.14))]
    openings=cross+[hole(c,at) for _,_,at,r,c in ports]
    seat=panel("guard.seat",BED,PANE,"cowl-seat",shell,[hole(6.5)]+openings)
    # Shoulder is recessed by 0.45 mm. A full land surrounds the IR barrel.
    panel("guard.land",FRONT+WALL/2+.55,BED,"receiver-land",shell,
          [hole(4.54)]+openings)
    auxiliary(m,rear,BAND)
    if fixed_selectors is None:
        ir(m,seat)
    # Put the guides between the auxiliary and finder pupils. At 0 degrees
    # the parked IR leaves overlap the diagonal lenses by 0.25 mm.
    if fixed_selectors is None:
        shutter(m,shell,"ir",45.51*X,_turn(X,8.)@Y,4.57,closed,split=True)
    for eye,k in EYES:
        shutter(m,shell,"finder_"+eye,45.72*X+k*CAM,k*Y,1.17,closed)
    for part in m.parts:
        if "sensor" in part.attributes:
            eye=part.attributes.get("eye")
            channel="finder_"+eye if eye else "ir"
            part.attributes["sensor"]["shutter_closed"]=channel in closed
    if fixed_selectors is None:
        install(m,rear,mode=mode,distance_mm=mark_mm)
    if protected:
        divider=panel("guard.divider",PANE,GLAZED,"window-divider",shell,
                [hole(6.5)]+cross+[hole(r+.025,at) for _,_,at,r,c in ports])
        front=panel("guard.face",GLAZED,FACE,"cowl-face",shell,[hole(6.5)]+openings,PLATE)
        for eye,role,at,r,c in ports:
            glass=turner(m)(eye+"."+role+".pane",at,PANE,GLAZED,0.,r,GLASS,role+"-window",
                  divider,eye=eye,optic=dict(form="plane-parallel",glass=GLASS,axis=X.tolist(),
                  thickness_m=(GLAZED-PANE)*MM,diameter_m=2*r*MM,clear_m=c*MM,
                  center_m=(MM*((PANE+GLAZED)*.5*X+at)).tolist()))
            m.lines.append(_contact(glass.identity+".keeper",front.identity,glass.identity))
        # Each guard has a recessed inner lip and a chamfer away from the
        # accepted cone. The central ring bears on the receiver shoulder.
        def bezel(key,centre,points,base,material):
            return _seat(m,_lathe("rim."+key,MM*centre,X,MM*np.array(points),
                           material,segments=96,role="window-bezel"),base)
        bezel("ir",np.zeros(3),[(43.20,5.99),(43.20,6.49),(44.65,6.49),
            (45.18,5.96),(45.18,4.86),(44.76,4.51),(43.80,4.51),(43.80,5.99),
            (43.20,5.99)],front,SKIN)
        for eye,role,at,r,c in ports:
            outer=2.47 if role=="projector" else 2.10
            bezel(eye+"."+role,at,[(FACE,c),(FACE,outer),(45.08,outer),(45.24,outer-.16),
                (45.24,c+.10),(44.96,c),(FACE,c)],front,SKIN)
            if role=="finder":
                bezel(eye+".lock",at,[(45.24,1.46),(45.24,1.83),(45.31,1.76),
                    (45.31,1.46),(45.24,1.46)],front,BRASS)
        for eye,k in EYES:
            bezel(eye+".mark",k*ARM*Y,[(FACE,1.98),(FACE,2.84),(45.05,2.84),
                  (45.30,2.59),(45.30,2.10),(45.06,1.98),(FACE,1.98)],front,SKIN)
        # Recess the translating leaves under a single dust shield. This is
        # attached to the indexing cassette and stays behind the cap gasket.
        sockets=[("ir",np.zeros(3),4.56)]
        sockets.extend((eye+"."+role,at,c) for eye,role,at,r,c in ports)
        sockets.extend((eye+".mark",k*ARM*Y,1.97) for eye,k in EYES)
        sockets.extend((name,BAND*d,1.91) for name,d,_ in AXES)
        studs=[hole(.71,17.45*(_turn(X,22.5+i*45.)@Y)) for i in range(8)]
        shield=housing_plate(m,"guard.shield",46.02*X,circle(Y,Z,19.85,160),
                 [hole(radius,at) for _,at,radius in sockets]+studs,.24,SKIN,"shutter-shield",front)
        for name,at,r in sockets:
            bezel("shield."+name,at,[(46.14,r),(46.14,r+.51),(46.23,r+.51),
                  (46.32,r+.42),(46.32,r+.10),(46.22,r),(46.14,r)],shield,SKIN)
        for i in range(8):
            # The recessed locking studs are paired across the roll axis.
            a=22.5+i*45.
            v=_turn(X,a)@Y
            bezel("seat"+str(i),17.45*v,[(FACE,.71),(FACE,1.42),(44.88,1.42),
                 (45.07,1.23),(45.07,.71),(FACE,.71)],front,SKIN)
            bezel("spacer"+str(i),17.45*v,[(45.07,.71),(45.07,1.02),(45.90,1.02),
                   (45.90,.71),(45.07,.71)],front,SS)
            at=46.14*X+17.45*v
            _seat(m,_lathe(f"guard.bolt{i}",at*MM,X,[(-.00149,0.),(-.00149,.00064),
                (0.,.00064),(0.,.00094),(.00010,.00094),(.00019,.00079),(.00019,.00031),
                (.00005,.00031),(.00005,0.)],SS,segments=12,role="cowl-fastener"),shield)
    return rear


def slide(m,shell,route,splitter="bare"):
    """An opposed carriage counters the translating glass, including both clips."""
    from optical_bench_parts import _slide
    from drone_balance import properties,density
    shift={"both":0.,"through":TRAVEL,"pickoff":-TRAVEL}[route]
    # Keep both guides outside the incident and reflected bundles.
    for k in (-1,1):
        at=PICK*X+3.*Y+k*2.68*(X+Z)
        _seat(m,_box(f"slide.way{k}",at*MM,MM*np.array([.20,13.8,.20]),
                     np.eye(3),SS,role="splitter-guide"),shell)
    sled=_seat(m,_box("slide",MM*(PICK*X+(shift+2.83)*Y),
            np.array([2.6,.28,.28])*MM,np.eye(3),SKIN,role="splitter-carriage",
            joint=_slide(Y,-TRAVEL*MM,TRAVEL*MM,"drop_splitter",value_m=shift*MM,parent=shell.identity)),shell)
    # Plate.mount names its children from their owning mechanism.
    sub=_machine("slide","Pickoff","Retractable plate")
    plate=SPLITTER.mount(sub,MM*(PICK*X+shift*Y),sled)
    plate.attributes.update(inserted=route=="both",through="through",reflected="pickoff")
    # A second position on the carriage presents a first-surface flat at
    # the same 45 degree pole. The empty position feeds the rear fold.
    from plate_splitter import ALONG
    if splitter!="bare":
        periods=RULING["periods"] if splitter=="ruled" else splitter[0]
        pitch=2*SPLITTER.half_height_m/periods
        width=pitch*RULING["fill"] if splitter=="ruled" else splitter[1]*1.e-6
        depth=RULING["thickness_m"]
        plate.attributes["optic"].update(coating="aluminium-stripes",
             ruling=dict(periods=periods,width_m=width,pitch_m=pitch,thickness_m=depth))
        for j in range(periods):
            y=(j+.5)*pitch-SPLITTER.half_height_m
            pole=MM*(PICK*X+shift*Y)+y*Y-.5*depth*NORMAL
            _seat(sub,_box("slide.stripe"+str(j),pole,
                 (SPLITTER.half_width_m,width/2,depth/2),
                 [-ALONG,Y,NORMAL],"aluminum_mirror",role="splitter-stripe",
                 face_normal=(-NORMAL).tolist()),plate)
    mirror=MM*(PICK*X+(shift+TRAVEL)*Y+.15*NORMAL)
    _seat(sub,_box("slide.reflector",mirror,MM*np.array([3.25,2.55,.15]),
          [-ALONG,Y,NORMAL],"aluminum_mirror",role="route-mirror",inserted=route=="pickoff",
          face_normal=(-NORMAL).tolist()),sled)
    for k in (-1,1):
        _seat(sub,_box("slide.frame"+str(k),mirror+k*.00335*ALONG,
              MM*np.array([.10,2.99,.19]),[-ALONG,Y,NORMAL],SS,role="route-clip"),sled)
    m.parts.extend(sub.parts)
    m.lines.extend(sub.lines)
    bodies=[properties(p) for p in [sled,*sub.parts]]
    mass=sum(a for a,q in bodies)
    x=sum(a*q[0] for a,q in bodies)/mass
    # Two equal brass shoes straddle the optical axis. Their travel is
    # opposed 1:1. Both corrections stay in the glass's own axial plane.
    half=mass/(2*density(BRASS)*.0014*.0016*2)
    for k in (-1,1):
        at=x*X-shift*MM*Y+k*.013*Z
        _seat(m,_box(f"trim{k}",at,(.0007,half,.0008),np.eye(3),BRASS,
             role="slide-counterweight",paired_with=sled.identity,
             joint=_slide(-Y,-TRAVEL*MM,TRAVEL*MM,"counter_slide",value_m=shift*MM,parent=shell.identity)),shell)
    return plate


TRIM_MM=.50


def translations(common_um=0.,spacing_um=0.):
    """Spacing changes the full baseline. Positive common moves both toward +Z."""
    result={eye:common_um*.001+k*spacing_um*.0005 for eye,k in EYES}
    if not all(abs(q)<=TRIM_MM for q in result.values()):
        raise ValueError("Each mirror has ±500 µm of travel. Reduce offset or separation.")
    return result


def mirror_poses(angles,common_um=0.,spacing_um=0.,target_mm=None,trim_deg=(0.,0.,0.,0.)):
    """Invert mirror_basis for each pivot. The nominal collimated rays
    approach along opposite Z axes. Glass and clipping stay in the trace."""
    offsets=translations(common_um,spacing_um)
    poses={}
    for eye,k in EYES:
        fast,slow=angles[0],k*angles[1]
        if target_mm is not None:
            pivot=(PICK if k==1 else FOLD)*X+(k*BAND+offsets[eye])*Z
            out=np.asarray(target_mm)-pivot
            if out.shape!=(3,) or not np.isfinite(out).all() or target_mm[0]<=FACE:
                raise ValueError("Aim beyond the front cover")
            # In the scanner frame R_v(fast) R_u(slow) maps the normal
            # to [sin(fast)cos(slow), -sin(slow), cos(fast)cos(slow)].
            bisector=out/np.linalg.norm(out)-k*Z
            normal=(X-k*Z)/np.sqrt(2.)
            u,v,n=mirror_basis(normal,0.,0.).T@(bisector/np.linalg.norm(bisector))
            fast+=float(np.rad2deg(np.arctan2(u,n)))
            slow+=float(np.rad2deg(np.arctan2(-v,np.hypot(u,n))))
        off=0 if k==1 else 2
        poses[eye]=(fast+trim_deg[off],slow+trim_deg[off+1])
    return poses


def mirrors(m,shell,angles,common_um=0.,spacing_um=0.,target_mm=None,trim_deg=(0.,0.,0.,0.)):
    from optical_bench_parts import kinematic_mirror_mount
    from optical_bench_parts import _slide
    offsets=translations(common_um,spacing_um)
    poses=mirror_poses(angles,common_um,spacing_um,target_mm,trim_deg)
    stock,=(p for p in kinematic_mirror_mount().parts if p.part_role=="optic")
    reflectance=stock.attributes["optic"]["reflectance"]
    n=-(X+Z)/np.sqrt(2.)
    _seat(m,_lathe("fold.through",FOLD*MM*X,n,[(-.00028,0.),(-.00028,.0027),
        (0.,.0027),(0.,0.)],"aluminum_mirror",role="through-fold",clear_radius_m=.0027,
        face_normal=n.tolist(),reflectance=reflectance),shell)
    for i,(eye,k) in enumerate(EYES):
        datum=MM*((PICK if k==1 else FOLD)*X+k*BAND*Z)
        at=datum+MM*offsets[eye]*Z
        # Paired guide blocks carry a single yoke. The inner faces of the
        # end stops match the prismatic travel. The shoes slide along Z.
        stem="scan."+eye
        for side in (1,-1):
            fixed=datum+side*.016*Y
            pos=at+side*.016*Y
            for sign in (-1,1):
                _seat(m,_box(stem+f".way{side}.{sign}",fixed+sign*.000545*X,
                       MM*np.array([.125,.48,1.10]),np.eye(3),SS,role="mirror-guide"),shell)
                _seat(m,_box(stem+f".limit{side}.{sign}",fixed+sign*.001*Z,
                       MM*np.array([.42,.48,.1]),np.eye(3),SS,role="mirror-stop"),shell)
            attrs=(dict(joint=_slide(Z,-TRIM_MM*MM,TRIM_MM*MM,"trim_"+eye,
                     value_m=MM*offsets[eye],parent=shell.identity)) if side==1 else
                     dict(carrier=yoke.identity))
            shoe=_seat(m,_box(stem+f".shoe{side}",pos,MM*np.array([.4,.47,.4]),
                       np.eye(3),BRASS,role="mirror-shoe",eye=eye,**attrs),shell)
            if side==1:
                yoke=shoe
            # A bracket reaches the shell bore from the fixed guide.
            reach=np.sqrt(21.25**2-(BAND+1.1)**2)
            _seat(m,_box(stem+f".anchor{side}",fixed+side*MM*(.48+(reach-16.48)/2)*Y,
                  MM*np.array([.67,(reach-16.48)/2,1.10]),np.eye(3),SKIN,role="mirror-bracket"),shell)
        normal=(X-k*Z)/np.sqrt(2.)
        flat=fit_flat(m,shell,at,normal,reflectance,i)
        pose=poses[eye]
        if np.shape(angles)!=(2,) or not np.all(np.abs(pose)<=flat.attributes["axes_deg"]):
            raise ValueError("Scan command exceeds the two mechanical limits")
        basis=mirror_basis(normal,*pose)
        flat.attributes.update(eye=eye,carrier=yoke.identity,face_normal=basis[:,2].tolist(),pose_deg=list(pose),
            lathe_axis=basis[:,2].tolist(),lathe_u=basis[:,0].tolist())
        rim=_seat(m,_lathe("scan."+eye+".rim",at,basis[:,2],[(-.0003,.00331),
            (-.0003,.00362),(0.,.00362),(0.,.00331),(-.0003,.00331)],SKIN,role="scanner-rim"),shell)
        rim.attributes["carrier"]=yoke.identity
        for side in (-1,1):
            _seat(m,_lathe(f"scan.{eye}.pivot{side}",at,side*Y,
                  [(.00362,0.),(.00362,.00013),(.01553,.00013),(.01553,0.)],
                  SS,role="mirror-pivot",carrier=yoke.identity),rim)
    scan_ports(shell,.031*X-.012*Z)


def drives(m,shell):
    """Opposed flex boards feed both pairs of piezo detents behind the carrier."""
    for eye,k in EYES:
        for label,offset in (("beam",(BAND+4.05)*Z),("finder",CAM+1.72*Y)):
            key=eye+"."+label
            motor,=(p for p in m.parts if p.identity=="ring."+key+".drive")
            u=offset/np.linalg.norm(offset)*k
            lateral=np.cross(X,u)
            at=MM*((MID-3.2)*X+k*offset)
            driver=_seat(m,_box("drive."+key,at,(.0005,.00049,.00066),[X,u,lateral],
                       "black-nylon",role="actuator-driver",controlled_axis=key),shell)
            for j,name in enumerate(("ACT+","ACT-","cmd","index")):
                net=key+"-"+name
                pad=at+.0005*X+(j-1.5)*.00031*lateral
                port=_land(driver,name,pad,X,net)
                dst,=(p for p in motor.ports if p.role==net)
                _wire(m,"drive."+key+".wire"+str(j),port,dst,net)
                _seat(m,_tube(f"drive.{key}.lead{j}",[pad,np.array(dst.position)],.000041,"copper",
                      role="actuator-wire"),driver)


def untrimmed(angles,slots,protected,stereo,mode="qr",mark_mm=500.,index="standard",route=None,closed=(),splitter="bare",common_um=0.,spacing_um=0.,target_mm=None,trim_deg=(0.,0.,0.,0.)):
    from drone_roll import armor
    if type(stereo) is not bool:
        raise ValueError("Splitter must be inserted or parked")
    validate(slots)
    m=_machine("scan-head","Rotating mirror block","One IR receiver, two cameras, two laser exits.")
    shell=armor(m)
    from drone_front_index import check,bearing,shutter,pose
    route=route or ("both" if stereo else "through")
    check(index,route,closed)
    slide(m,shell,route,splitter)
    mirrors(m,shell,angles,common_um,spacing_um,target_mm,trim_deg)
    for eye,k in EYES:
        shutter(m,shell,eye,30.6*X+k*BAND*Z,k*Z,2.66,closed)
    deck=bearing(m,shell,index)
    first=len(m.parts)
    face(m,deck,slots,protected,mode,mark_mm,closed)
    drives(m,deck)
    pose(m,first,deck,index)
    shell.attributes.update(route=route,front_index=index,closed_shutters=list(closed))
    return m,shell


@lru_cache(maxsize=6)
def factory_trim(protected,cap,splitter="bare"):
    from drone_balance import cuts,weigh
    from drone_optical_cap import mount
    # Cut once at the neutral detent. Changing modes never resizes the brass.
    m,shell=untrimmed((0.,0.),("open","open"),protected,True,splitter=splitter)
    mount(m,shell,cap)
    return cuts(weigh(m))


def build(angles,slots,protected,stereo,mode="qr",mark_mm=500.,cap="bare",index="standard",route=None,closed=(),splitter="bare",common_um=0.,spacing_um=0.,target_mm=None,trim_deg=(0.,0.,0.,0.)):
    from drone_balance import weigh,fit
    from drone_optical_cap import mount
    if isinstance(splitter,dict):
        from drone_mirror_texture import texture
        spec=texture(**splitter)
        splitter=(spec["periods"],spec["width_um"])
    elif splitter not in ("bare","ruled"):
        raise ValueError("Unknown mirror surface")
    m,shell=untrimmed(angles,slots,protected,stereo,mode,mark_mm,index,route,closed,splitter,common_um,spacing_um,target_mm,trim_deg)
    mount(m,shell,cap)
    before=weigh(m)
    after=fit(m,shell,factory_trim(protected,cap,splitter))
    shell.attributes.update(untrimmed=before,balanced=after,splitter_inserted=shell.attributes["route"]=="both")
    for p in m.parts:
        if p is shell or p.attributes.get("stationary"):
            continue
        if "joint" in p.attributes:
            p.attributes["joint"].setdefault("parent",shell.identity)
        p.attributes.setdefault("carrier",shell.identity)
    return m

