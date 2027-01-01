"""Two independently indexed service wheels behind the scan head's last cover.

Dimensions in mm in the local scanner frame. The gratings are cut from the
Light Table slide. Its microscopic relief is a phase prescription, never a
set of painted lines on the substrate.
"""
import numpy as np
from connector_bin import _lathe
from drone_optical_pod import housing_plate, circle, SKIN, BRASS, SS, MM, DENSITY
from drone_rgb_finder import POLE, VIEW
from drone_thruster_pack import _turn
from optical_bench_parts import phase_grating
from light_table_parts import _contact,plano_convex
from scatter_cluster import X,Y,Z,_seat

MID = 29.6
BACK, FRONT = 28.22,30.98
WALL = .44
BEAM = ("open","grating","focus","dark")
CAMERA = ("open","stop","dark")
BAND = 8.
RING = 11.65
DIE = 2.54


def sight(x):
    return (POLE[2]/MM+(x-POLE[0]/MM)*VIEW[2]/VIEW[0])


def prescription():
    slide, = (p for p in phase_grating().parts if p.part_role=="optic")
    return dict(slide.attributes["optic"],ruled_axis=Z.tolist(),diameter_m=2*DIE*MM,
                clear_width_m=2*DIE*MM,clear_height_m=2*DIE*MM,axis=X.tolist())


def validate(slots):
    if (not isinstance(slots,(tuple,list)) or len(slots)!=2 or
            slots[0] not in BEAM or slots[1] not in CAMERA):
        raise ValueError("Choose one beam and one finder detent")
    return list(slots)


def focus_lens(focal_mm=9.1):
    from camera_designer import volume_march as vm
    from camera_designer.light_bake_export import _sag
    n = float(vm.glass("N-BK7").index(np.array([532.e-9]))[0])
    spec = plano_convex(focal_mm*MM,2*DIE*MM,n,edge_thickness_m=.45*MM,aspheric=True)
    r = np.linspace(DIE*MM,0,49)
    sag = _sag(-spec["radius_of_curvature_m"],spec["conic_constant"],r)
    t = spec["center_thickness_m"]
    if t>2*MM:
        raise ValueError("Focusing optic exceeds the wheel thickness")
    return spec,[(-t,0.),(-t,r[0]),*zip(sag,r)]


def mount(m,rails,slots,protected=False):
    beam,camera = validate(slots)
    def turn(label,at,a,b,r,R,material,role,parent,**attrs):
        profile = [(a,r),(a,R),(b,R),(b,r)]
        if r:
            profile.append((a,r))
        rho = 2510. if material=="N-BK7" else DENSITY[material]
        return _seat(m,_lathe("ring."+label,MM*at,X,np.asarray(profile)*MM,material,role=role,
            segments=80,mass_kg=np.pi*(R*R-r*r)*(b-a)*MM**3*rho,**attrs),parent)
    def disc(r):
        return circle(Y,Z,r,64)
    def panel(label,x,parent,role):
        centre = x*X+BAND*Z
        apertures = [disc(2.61),disc(1.08)+(sight(x)-BAND)*Z]
        for pivot,shaft in journals:
            apertures.append(disc(shaft+.035)+(pivot-BAND)*Z)
        p = housing_plate(m,"ring."+label,centre,disc(RING),apertures,WALL,SKIN,role,parent)
        p.attributes.update(finder_radius_m=.00108,finder_offset_m=(sight(x)-BAND)*MM)
        return p

    # Both swept envelopes lie inside the ring, with space between them even
    # during rotation. Bosses use the ends of the two existing cheek rails.
    journals = ((BAND+4.05,.60),(sight(MID)-1.72,.29))
    bosses = []
    for side,rail in zip((-1,1),rails,strict=True):
        boss = turn("standoff"+str(side),27*X+side*4.23*Y+6*Z,0,BACK-WALL/2-27,
                    .12,.35,SS,"ring-standoff",rail)
        bosses.append(boss)
    rear = panel("carrier",BACK,bosses[0],"wheel-carrier")
    m.lines.append(_contact("ring.second-seat",bosses[1].identity,rear.identity))
    rim = turn("rim",MID*X+BAND*Z,BACK+WALL/2-MID,FRONT-WALL/2-MID,
               RING-.56,RING,SKIN,"wheel-housing",rear)
    cover = panel("cover",FRONT,rim,"wheel-cover")
    if protected:
        cowl(m,cover)
    for label,selected,choices,offset,radius,holes,(z,shaft) in (
            ("beam",beam,BEAM,-4.05,6.85,(2.56,2.56,2.56,0.),journals[0]),
            ("finder",camera,CAMERA,1.72,2.90,(1.07,.44,0.),journals[1])):
        angle = 360./len(choices)
        index = choices.index(selected)
        pivot = MID*X+z*Z
        vectors = [_turn(X,angle*(i-index))@(offset*Z) for i in range(len(choices))]
        spindle = turn(label+".axle",pivot,-1.60,1.60,0,shaft,SS,"wheel-axle",rear)
        knob = turn(label+".dial",pivot,1.60,2.10,0,shaft*1.8,BRASS,"wheel-dial",spindle)
        turn(label+".index",pivot+.23*vectors[0],2.10,2.14,0,shaft*.21,SKIN,"dial-mark",knob)
        cuts = [disc(shaft)]+[disc(r)+v for v,r in zip(vectors,holes) if r]
        wheel = housing_plate(m,"ring."+label,pivot,disc(radius),cuts,2.,SKIN,
                              label+"-wheel",spindle)
        wheel.attributes.update(detents=list(choices),selected=selected,axis=X.tolist(),
            pose_deg=-index*angle,pitch_radius_m=abs(offset)*MM,sweep_radius_m=radius*MM,
            aperture_m=holes[index]*MM,offset_m=offset*MM)
        if label=="beam":
            k = choices.index("grating")
            spec = prescription()
            spec["center_m"] = (MM*(pivot+vectors[k])).tolist()
            spec["ruled_axis"] = (_turn(X,angle*(k-index))@Z).tolist()
            half = .5*spec["thickness_m"]/MM
            turn("relief",pivot+vectors[k],-half,half,0,DIE,spec["glass"],
                 "phase-insert",wheel,optic=spec,engaged=selected=="grating")
            lens,profile = focus_lens()
            t = lens["center_thickness_m"]
            at = (pivot+vectors[choices.index("focus")])*MM+X*t/2
            x,r = np.array(profile).T
            mass = 2510.*np.pi/3*np.sum(np.diff(x)*(r[:-1]**2+r[:-1]*r[1:]+r[1:]**2))
            _seat(m,_lathe("ring.focus",at,X,profile,lens["glass"],segments=80,
                role="focus-insert",mass_kg=mass,engaged=selected=="focus",
                optic=dict(lens,vertex_m=at.tolist(),axis=X.tolist())),wheel)


# Replaceable front cassette. The two seats share no glass. Axles and their
# index marks sit behind the removable cap, with no load path through a dial.
PLATE = "steel-plate"
GLASS = "N-BK7"
SEATS = (("projector",8.32,2.285,2.17),("finder",4.65,1.265,1.14))
PANE_BACK,PANE_FRONT,GUARD_END = 32.35,33.05,33.85


def cowl(m,rim):
    from material_physics import substance,profile
    def spun(label,points,material,role,parent,z=BAND,**attrs):
        x,r = np.array(points).T*MM
        rho = substance(profile(material)["substance"]).density_kg_m3
        mass = rho*np.pi/3*abs(np.sum(np.diff(x)*(r[:-1]**2+r[:-1]*r[1:]+r[1:]**2)))
        return _seat(m,_lathe("guard."+label,z*MM*Z,X,list(zip(x,r)),material,
            role=role,segments=96,mass_kg=mass,**attrs),parent)
    shoulder = FRONT+WALL/2
    nose = spun("shoulder",[(shoulder,9.55),(shoulder,11.65),(32.25,11.65),
        (33.45,10.95),(34.4,9.7),(34.65,9.05),(34.65,8.55),(33.85,8.55),
        (33.85,9.55),(shoulder,9.55)],SKIN,"cowl-shoulder",rim)
    def circle_at(z,r):
        return (z-BAND)*Z+circle(Y,Z,r)
    def guard(label,x0,x1,base,material,role,clear=True):
        holes = [circle_at(z,ap if clear else r+.025) for _,z,r,ap in SEATS]
        return housing_plate(m,"guard."+label,(x0+x1)*X/2+BAND*Z,circle(Y,Z,9.55,96),
                             holes,x1-x0,material,role,base)
    bed = guard("seat",31.95,PANE_BACK,nose,SKIN,"cowl-seat")
    divider = guard("divider",PANE_BACK,PANE_FRONT,bed,SKIN,"window-divider",False)
    face = guard("face",PANE_FRONT,GUARD_END,divider,PLATE,"cowl-face")
    for label,z,r,ap in SEATS:
        pane = spun(label,[(PANE_BACK,0),(PANE_BACK,r),(PANE_FRONT,r),(PANE_FRONT,0)],
                     GLASS,label+"-window",bed,z,optic=dict(form="plane-parallel",glass=GLASS,
                     thickness_m=(PANE_FRONT-PANE_BACK)*MM,axis=X.tolist(),diameter_m=2*r*MM,
                     center_m=((PANE_FRONT+PANE_BACK)*MM/2*X+z*MM*Z).tolist(),clear_m=ap*MM))
        m.lines.append(_contact("guard."+label+".retainer",face.identity,pane.identity))
    for i in range(4):
        at = GUARD_END*X+BAND*Z+7.2*(_turn(X,45.+90*i)@Z)
        _seat(m,_lathe("guard.bolt"+str(i),at*MM,X,[(0.,0.),(0.,.00064),(.00019,.00064),
            (.00027,.00051),(.00027,.00024),(.00012,.00024),(.00012,0.)],SS,segments=12,
            role="cowl-fastener",mass_kg=2.1e-6),face)
