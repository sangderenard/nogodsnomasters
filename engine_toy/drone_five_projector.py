"""Clip-in five-facet collector for the five-focus diagram rig.

The original free-space crossing is the common focus of the five off-axis
paraboloid sectors. The facets intercept the incoming cones before they
cross. The shared lens sits in an XY slide perpendicular to the X launch
axis (mechanical offsets are named for the table's Y and Z).
"""
from dataclasses import dataclass, asdict
import json
from pathlib import Path

import numpy as np

from camera_designer.light_bake import LightBake
from camera_designer.light_bake_export import _sag
from connector_bin import _lathe, _box
from drone_five_focus import MM, X, Y, Z, NAMES, co, vm, wavelength
from light_table_parts import _machine, plano_convex
from light_table_scene import Placement, compose
from scatter_cluster import _seat


@dataclass(frozen=True)
class Projector:
    y_um: float = 0.
    z_um: float = 0.
    # Position of the curved lens vertex. The card stays put during a sweep.
    vertex_mm: float = 5.
    intercept_mm: float = 1.50
    focal_mm: float = 12.
    card_mm: float = 17.
    focus_mm: float | None = None  # concave vertex measured from positive vertex

    cased: bool = False
    exit_mm: float | None = None  # diameter, measured at both edges of the stop

    def __post_init__(self):
        if (self.exit_mm is not None and not .1<=self.exit_mm<=4.8) or (
                self.focus_mm is None and (self.cased or self.exit_mm is not None)):
            raise ValueError("Fit the adjustable barrel before the case or exit stop")
        if not (all(np.isfinite(v) for v in asdict(self).values() if v is not None) and
                np.hypot(self.y_um,self.z_um)<=300 and 4<=self.vertex_mm<=7 and
                1.40<=self.intercept_mm<=1.65 and 10<=self.focal_mm<=18 and self.card_mm>=10):
            raise ValueError("Outside the projector cell travel")

        if self.focus_mm is not None and not (3.1<=self.focus_mm<=10.2 and self.card_mm>self.vertex_mm+11.6):
            raise ValueError("Focus slide or witness outside its travel")

    @property
    def lens(self):
        n = float(vm.glass("N-BK7").index(np.array([wavelength(1)]))[0])
        return plano_convex(self.focal_mm*MM,5.6*MM,n,edge_thickness_m=.35*MM,aspheric=True)

    @property
    def mirror(self):
        d = self.intercept_mm*MM
        return co.ConicMirror(d/2,-d,2.12*MM,-1.,inner_r=.88*MM)

    @property
    def vertex(self):
        return self.vertex_mm*MM*X+(self.y_um*Y+self.z_um*Z)*1.e-6

    @property
    def negative(self):
        n = float(vm.glass("N-BK7").index(np.array([wavelength(1)]))[0])
        return plano_convex(.008,.0048,n,edge_thickness_m=0.,aspheric=True)

    def hardware(self,bank):
        m = _machine("projector","Five-facet forward optic","Common pupil for launch and return")
        def turn(label,at,profile,mat,role,parent,segments=96,**attrs):
            return _seat(m,_lathe("projector."+label,at,X,profile,mat,role=role,segments=segments,**attrs),parent)
        origin = np.zeros(3)
        stem = turn("post",origin,[(-.014,0.),(-.014,.00074),(-.0011,.00074),(-.0011,0.)],
                    "black_anodize","mirror-post",None)
        carrier = turn("blank",origin,[(-.0011,0.),(-.0011,.00212),(-.001,.00212),(-.001,0.)],
                       "black_anodize","mirror-blank",stem)
        mirror = self.mirror
        r = np.linspace(mirror.inner_r,mirror.aperture_r,97)
        x = mirror.x_pos+_sag(mirror.R_curvature,mirror.conic_k,r)
        if x.min()<=-.001:
            raise ValueError("Facet breaks through the blank")
        section = [(-.001,r[0]),(-.001,r[-1]),*zip(x[::-1],r[::-1]),(-.001,r[0])]
        for node in bank["nodes"]:
            if "emitter" not in node:
                continue
            e = node["emitter"]
            k = e["coherence_id"]-1
            radial = np.asarray(e["face_center_m"])-bank["calibration_origin_m"]
            radial -= (radial@X)*X
            radial /= np.linalg.norm(radial)
            facet = turn("facet"+str(k),origin,section,"aluminum_mirror","collector-facet",
                         carrier,segments=112,lathe_arc_deg=48.,lathe_phase_deg=-24.,channel=k,
                         reflector=dict(form="paraboloid",vertex_m=(mirror.x_pos*X).tolist(),
                            radius_m=mirror.R_curvature,conic=-1.,axis=X.tolist()))
            facet.attributes["lathe_u"] = radial.tolist()
        lens = self.lens
        r = np.linspace(0.,lens["diameter_m"]/2,101)
        x = _sag(-lens["radius_of_curvature_m"],lens["conic_constant"],r)
        t = lens["center_thickness_m"]
        seat = turn("slide",self.vertex,[(-t,.0028),(-t,.00316),(.00012,.00316),
                    (.00012,.0028),(-t,.0028)],"black_anodize","aiming-lens-cell",None)
        turn("aim",self.vertex,[(-t,0.),(-t,r[-1]),*zip(x[::-1],r[::-1])],
             "N-BK7","aiming-lens",seat,segments=192,
             optic=dict(lens,vertex_m=self.vertex.tolist(),axis=X.tolist()))
        if self.focus_mm is not None:
            self.focus_cell(turn,seat)
            if self.cased:
                self.enclose(m,bank,seat,stem)
        return m

    def focus_cell(self,turn,seat):
        """Negative group on the same keyed guide as the positive asphere."""
        from optical_bench_parts import _slide
        lens = self.negative
        h = np.linspace(0.,.0024,81)
        a = _sag(-lens["radius_of_curvature_m"],lens["conic_constant"],h)
        t = .00042
        at = self.vertex+self.focus_mm*MM*X
        tube = turn("guide",self.vertex,[(.00012,.00284),(.00012,.00316),(.0116,.00316),
                    (.0116,.00284),(.00012,.00284)],"black_anodize","focus-barrel",seat)
        cell = turn("cell",at,[(a[-1],.00240),(a[-1],.00282),(t,.00282),(t,.00240),
                    (a[-1],.00240)],"brass","focus-cell",tube,
                    joint=_slide(X,.0031,.0102,"projector_focus",value_m=self.focus_mm*MM))
        turn("cell.negative",at,[*zip(a,h),(t,h[-1]),(t,0.)],"N-BK7","focus-negative",cell,segments=128,
             optic=dict(form="plano-concave",glass="N-BK7",vertex_m=at.tolist(),axis=X.tolist(),
                        diameter_m=.0048,center_thickness_m=t,curvatures_per_m=[-1/lens["radius_of_curvature_m"],0.],
                        conics=[lens["conic_constant"],0.]))
        for label,d in (("near",.0031+a[-1]),("far",.0102+t)):
            lo,hi = (d-.00018,d) if label=="near" else (d,d+.00018)
            turn("stop-"+label,self.vertex,[(lo,.00243),(lo,.00284),(hi,.00284),(hi,.00243),
                 (lo,.00243)],"blackened_steel","focus-limit",tube)

        if self.exit_mm is not None:
            r = self.exit_mm*MM/2
            turn("diaphragm",self.vertex,[(.01110,r),(.01110,.00284),(.01135,.00284),
                 (.01135,r+.00016),(.01113,r),(.01110,r)],"blackened_steel","exit-stop",tube,
                 aperture_m=r,thickness_m=.00025)

    def enclose(self,m,bank,seat,stem):
        """Removable head between the bench journal and focus sleeve. Drawing in mm."""
        from drone_optical_pod import housing_plate, circle, AL, SKIN, SS
        from light_table_parts import _contact
        from drone_thruster_pack import _turn
        def ring(label,a,b,inside,outside,mat,role,base,at=np.zeros(3)):
            profile = np.array([(a,inside),(a,outside),(b,outside),(b,inside),(a,inside)])*MM
            return _seat(m,_lathe("hood."+label,at,X,profile,mat,role=role,segments=120),base)
        # The post supporting the bench carrier ends at X=-14. The rear
        # bulkhead passes the five existing reducer barrels and the mirror stud.
        axes = []
        for node in bank["nodes"]:
            if "emitter" in node:
                p = np.asarray(node["emitter"]["face_center_m"])-bank["calibration_origin_m"]
                axes.append((p-X*(p@X))/MM)
        if len(axes)!=5:
            raise ValueError("Expected the five working emitter centres")
        rear = housing_plate(m,"hood.bulkhead",-13.25*X,circle(Y,Z,18.5,120),
              [circle(Y,Z,.75)]+[axis+circle(Y,Z,2.84) for axis in axes],.9,SKIN,"reducer-bulkhead",stem)
        body = ring("body",-12.8,3.6,17.45,18.5,SKIN,"reader-jacket",rear)
        ring("lining",-12.8,3.6,17.1,17.45,"black_felt","flocking",body)
        # Radial, opaque partitions end outside the common collector. The
        # two faces of each blade are lined independently, away from the chips.
        for k,axis in enumerate(axes):
            u = _turn(X,36.)@(axis/np.linalg.norm(axis))
            v = np.cross(X,u)
            def blade(label,offset,half,material,role,parent):
                return _seat(m,_box(f"hood.bay{k}."+label,(-4.6*X+10.52*u+offset*v)*MM,
                    np.array([8.2,6.52,half])*MM,[X,u,v],material,role=role),parent)
            web = blade("blade",0.,.15,SKIN,"bay-divider",rear)
            for side in (-1,1):
                blade(str(side),side*.225,.075,"black_felt","flocking",web)
        cap = ring("cover",3.6,4.5,3.58,18.5,AL,"reader-cover",body)
        # Moving pilot on a flat landing. Its aperture travels with the
        # barrel. The outer lip overlaps the fixed opening even at full trim.
        land = ring("land",4.5,max(4.92,self.vertex_mm-.5),3.16,4.25,SKIN,"slide-land",cap,
                    self.vertex-self.vertex[0]*X)
        m.lines.append(_contact("hood.land.pilot",land.identity,seat.identity))
        ring("trap",1.75,3.6,3.48,3.95,SKIN,"collector-hood",cap)
        ring("liner",1.75,2.95,3.26,3.48,"black_felt","flocking",cap)
        ring("knife",1.62,1.75,2.52,3.95,"blackened_steel","collector-stop",cap)
        for k,axis in enumerate(axes):
            u = _turn(X,36.)@(axis/np.linalg.norm(axis))
            _seat(m,_lathe(f"hood.fastener{k}",(.0045*X+.01795*u),X,
                [(0,0),(0,.00048),(.00033,.00048),(.0004,.00039),(.0004,0)],
                SS,role="retainer-screw",segments=6),cap)

    def place(self,bank,*,witness=True,scan_deg=None,finder=False,wheels=None,protected=False,driven=False,stereo=True,marks="qr",mark_mm=500.,cap="bare",sample="paper",stretch=2.5,index="standard",route=None,closed=(),splitter="bare",common_um=0.,spacing_um=0.,trim_deg=(0.,0.,0.,0.)):
        centre = np.asarray(bank["calibration_origin_m"])
        items = [Placement("forward",self.hardware(bank),tuple(centre))]
        target = centre+self.card_mm*MM*X
        if (finder or wheels is not None or protected or driven) and scan_deg is None:
            raise ValueError("The finder needs the steering head")
        if scan_deg is not None:
            from drone_scan_head import scanner,OFFSET
            if driven and (not self.cased or not finder or wheels is None):
                raise ValueError("The actuator collar requires a case, finder and two wheels")
            head = scanner(self,scan_deg,finder=finder,wheels=wheels,protected=protected,driven=driven,stereo=stereo,marks=marks,mark_mm=mark_mm,cap=cap,index=index,route=route,closed=closed,splitter=splitter,common_um=common_um,spacing_um=spacing_um,trim_deg=trim_deg)
            items.append(Placement("mosaic",head,tuple(centre)))
            if driven:
                from drone_mirror_block import BAND,FACE
                if witness and self.card_mm-BAND<=FACE+.8:
                    raise ValueError("The integrated nose needs at least 75 mm of unfolded bench distance")
                target -= BAND*MM*X
            else:
                target += OFFSET-np.linalg.norm(OFFSET)*X
        if witness:
            size = max(.004,.12*self.card_mm*MM)+(BAND*MM if driven else 0.)
            from studio_witness import mount as mount_sample,sensor_placement
            if sample=="sensor":
                items.append(sensor_placement(target,size))
            else:
                m = _machine("aim-card","Axial test card","Removable diffuse screen")
                mount_sample(m,sample,size,stretch)
                items.append(Placement("witness",m,tuple(target)))
        doc = compose(items)
        doc["calibration_origin_m"] = centre.tolist()
        if driven:
            from light_table_parts import _contact
            mount=_machine("collar","End support","Fixed armored stock on the collector flange.")
            mount.lines.append(_contact("jacket.sleeve","forward/hood.cover","mosaic/armor.stock"))
            doc["edges"].extend(mount.build_graph()["edges"])
        return doc

    def fit(self,base,folder,*,witness=True,scan_deg=None,finder=False,wheels=None,protected=False,driven=False,stereo=True,marks="qr",mark_mm=500.,cap="bare",sample="paper",stretch=2.5,index="standard",route=None,closed=(),splitter="bare",common_um=0.,spacing_um=0.,trim_deg=(0.,0.,0.,0.)):
        """Seat the accessory on an existing five-source bake, retaining all original triangles."""
        from dark_studio_beams import _studio_surface_row
        from scatter_return import _mesh
        from machine_object_export import json_graph
        base.verify()
        if base.meta["notes"]["source"]!="five-focus":
            raise ValueError("The projector fits a five-arm bench")
        records = json.loads((base.folder/"experiment.json").read_text())
        nose = self.place(records["bank"],witness=witness,sample=sample,stretch=stretch,scan_deg=scan_deg,finder=finder,wheels=wheels,protected=protected,driven=driven,stereo=stereo,marks=marks,mark_mm=mark_mm,cap=cap,index=index,route=route,closed=closed,splitter=splitter,common_um=common_um,spacing_um=spacing_um,trim_deg=trim_deg)
        records["projector"] = json_graph(nose)
        folder = Path(folder)
        folder.mkdir(exist_ok=True,parents=True)
        cfg = json.loads((base.folder/"job/config.json").read_text())
        fix = cfg["fixtures"]
        pieces = []
        for part in nose["nodes"]:
            tri = _mesh(nose,part)
            row = dict(part=part["identity"],start=len(fix["material_ids"]),count=len(tri))
            pieces.append(dict(row,role=part["part_role"],material=part["material"]))
            if part["material"] in ("N-BK7","FUSED-SILICA"):
                fix["volume_bodies"].append(dict(**row,medium={"glass":part["material"]}))
                material = "black_anodize"
            else:
                material = part["material"]
            fix["vertices"].extend(tri.ravel().tolist())
            fix["material_ids"].extend([len(fix["pbr"])//16]*len(tri))
            fix["pbr"].extend(_studio_surface_row(material).tolist())
        # Keep every reference face from both the bank and the installed head.
        if cfg.get("triangle_budget") is not None:
            cfg["triangle_budget"]+=sum(p["count"] for p in pieces)
        (folder/"experiment.json").write_text(json.dumps(records))
        with np.load(base.folder/"job/subject.npz") as saved:
            return LightBake.create(folder,dict(saved),cfg,notes=dict(source="five-projector",
                parent=base.meta["sha256"],drawing=asdict(self),witness=witness,parts=pieces,scan_deg=scan_deg,finder=finder,
                wheels=wheels,protected=protected,driven=driven,stereo=stereo if driven else None,marks=marks,mark_mm=mark_mm,cap=cap,sample=sample,stretch=stretch,index=index,route=route,closed=list(closed),splitter=splitter,common_um=common_um,spacing_um=spacing_um,trim_deg=list(trim_deg),origin_m=nose["calibration_origin_m"]))


    def ray_check(self,records):
        """Trace reciprocal chief rays through the drawing to the installed field stop and chip.

        The reverse test starts at the nominal image of each channel. It
        checks geometry only. A diffuse target requires a radiometric return.
        """
        from drone_five_focus import train, RADIUS, axis_frame
        from plate_splitter import Plate,NORMAL
        bank = records["bank"]
        centre = np.asarray(bank["calibration_origin_m"])
        out = {}
        def trace(lens,at,d):
            path = lens.trace_detailed(at,d)
            if path.reason!=co.TerminationReason.PASSED:
                raise ValueError(f"Clipped optical path: {path.reason}")
            return path.intercepts[-1],path.direction

        def fold(at,d,u):
            p,v,_,status = self.mirror.refract(at,d,0.)
            if status!=co.TerminationReason.PASSED or abs(np.arctan2(p@np.cross(X,u),p@u))>np.deg2rad(24.):
                raise ValueError(f"Missed collector sector {at}, {d}, {p}, {u}, {status}")
            return p,v

        for n in bank["nodes"]:
            if "emitter" not in n:
                continue
            e = n["emitter"]
            k = e["coherence_id"]-1
            name = NAMES[k]
            spec,_,_,relay = train(k)
            radial = np.asarray(e["face_center_m"])-centre
            radial -= X*(X@radial)
            u = radial/np.linalg.norm(radial)
            rot = axis_frame(u)
            pole = centre+RADIUS*u
            def part(role):
                node, = (m for m in records["optics"]["nodes"]
                         if m["part_role"]==role and m["placement"]==name+"-reader")
                return node,rot.T@(np.asarray(node["reference_position"])-pole)
            g = self.lens
            lens = co.CompoundLens()
            lens.add(co.FlatSurface(-g["center_thickness_m"],1.,relay.n,g["diameter_m"]/2))
            lens.add(co.ConicSurface(0.,-g["radius_of_curvature_m"],relay.n,1.,
                                    g["diameter_m"]/2,g["conic_constant"]))
            if self.focus_mm is not None:
                ng = self.negative
                x = self.focus_mm*MM
                lens.add(co.ConicSurface(x,-ng["radius_of_curvature_m"],1.,relay.n,
                                         ng["diameter_m"]/2,ng["conic_constant"]))
                lens.add(co.FlatSurface(x+.00042,relay.n,1.,ng["diameter_m"]/2))
            train_lens = relay.prescription(spec)
            # The arm prescription's X is the placed reader's local +Z.
            arm_frame = rot[:,[2,0,1]]
            p,d = trace(train_lens,np.zeros(3),X)
            p,d = fold(pole-centre+arm_frame@p,arm_frame@d,u)
            p,d = trace(lens,p-self.vertex,d)
            p += self.vertex
            at = p+d*((self.card_mm*MM-p[0])/d[0])
            p,d = trace(lens,at-self.vertex,-d)
            p,d = fold(p+self.vertex,d,u)
            p,d = trace(train_lens,arm_frame.T@(p+centre-pole),arm_frame.T@d)
            p,d = p[[1,2,0]],d[[1,2,0]]
            stop,where = part("sample-baffle")
            def reach(p,d,axis,value):
                t = (value-p@axis)/(d@axis)
                if t<0:
                    raise ValueError(f"Return crossed a surface out of order {p=} {d=} {t=} {value=}")
                return p+t*d
            def clear(p,d,stop,where):
                for face in (where[2],where[2]+stop["thickness_m"]):
                    if np.linalg.norm((reach(p,d,Z,face)-where)[:2])>stop["aperture_m"]:
                        raise ValueError("Return clipped by "+stop["identity"])
            # The stop's upper surface seats directly on the ball's rear
            # vertex. Test the coincident entrance at exit, then the far face.
            if np.linalg.norm((p-where)[:2])>stop["aperture_m"] or np.linalg.norm(
                    (reach(p,d,Z,where[2])-where)[:2])>stop["aperture_m"]:
                raise ValueError("Clipped sample baffle")
            p = reach(p,d,NORMAL,0.)
            _,face,rear,chord = Plate(spec.plate).surfaces(wavelength(k),d)
            p,d = p+chord*face.transmitted_direction,rear.transmitted_direction
            stop,where = part("field-stop")
            clear(p,d,stop,where)
            chip,position = part("optical-detector")
            sensor, = (a for a in chip["ports"] if a["port_role"]=="sensor-face")
            face = rot.T@(np.asarray(sensor["position"])-pole)
            hit = reach(p,d,Z,face[2])
            offset = (hit-face)[:2]
            if np.any(abs(offset)>.5*np.asarray(chip["sensor"]["array"])*chip["sensor"]["pitch_m"]):
                raise ValueError("Return misses the detector")
            out[name] = dict(chip=chip["identity"],card_yz_um=(at[1:]*1e6).tolist(),
                             sensor_offset_um=(offset*1e6).tolist(),sensor_face_m=(pole-centre+rot@face).tolist())
        return out
