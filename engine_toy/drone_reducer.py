"""Reversed Galilean telescope on the common X axis of the five-can indexer."""
from dataclasses import dataclass
import numpy as np

from camera_designer import compound_optics as co, volume_march as vm, wave_t4_calibrations as wave
from camera_software.complex_optical_operators import dielectric_interface, optical_phase
from light_table_parts import plano_convex, kit, _machine
from connector_bin import _lathe
from scatter_cluster import X, _seat
from drone_relief import Relief, CLEAR, POCKET, THICKNESS, GAP, GLASS, UM, through_carrier, through_relief

GREEN = 532e-9
DESIGN_N = float(vm.glass("N-BK7").index(np.array([GREEN]))[0])


@dataclass(frozen=True)
class Reducer:
    focal_m: float = .014
    ocular_m: float = .00035
    ocular_vertex_m: float = -.00245
    ocular_thickness_m: float = .00020

    # Signed changes to the two curvatures of each lens, in propagation order.
    bend: tuple = (0.,0.,0.,0.)
    relief: Relief | None = None

    def __post_init__(self):
        if self.relief is not None and not isinstance(self.relief,Relief):
            raise ValueError("Fit a silica relief drawing")

    def glass(self):
        first = plano_convex(self.focal_m,.004,DESIGN_N,edge_thickness_m=.0004,aspheric=True)
        # Same conic section turned as a concave entrance, flattening the
        # converging beam by reciprocity. The edge is thicker than the axis.
        last = plano_convex(self.ocular_m,.00028,DESIGN_N,edge_thickness_m=0.,aspheric=True)
        last.update(form="plano-concave",edge_thickness_m=self.ocular_thickness_m+last["center_thickness_m"],
                    center_thickness_m=self.ocular_thickness_m,focal_length_m=-self.ocular_m)
        for i,g in enumerate((first,last)):
            original = -1/g["radius_of_curvature_m"]
            base = (0.,original) if i==0 else (original,0.)
            k = g["conic_constant"]
            g["curvatures_per_m"] = [float(base[j]+self.bend[2*i+j]) for j in range(2)]
            g["conics"] = [0.,k] if i==0 else [k,0.]
            if any(self.bend[2*i:2*i+2]):
                g.update(form="two-face-asphere",nominal_focal_length_m=g.pop("focal_length_m"))
                g.pop("radius_of_curvature_m")
                g.pop("conic_constant")
                _,a,b = self.section(i,g)
                g["edge_thickness_m"] = float(b[-1]-a[-1])
        return first,last

    def section(self,i,g):
        from camera_designer.light_bake_export import _sag
        y = np.linspace(0,g["diameter_m"]/2,65 if i==0 else 25)
        t = g["center_thickness_m"]
        c = g["curvatures_per_m"]
        k = g["conics"]
        with np.errstate(invalid="raise"):
            a,b = [_sag(1/cj if cj else np.inf,kj,y) for cj,kj in zip(c,k)]
        a,b = (a-t,b) if i==0 else (a,b+t)
        lo,hi = (-t-.00012,.00010) if i==0 else (-.00010,t+.00010)
        if not (np.all(a<b) and min(a)>=lo and max(b)<=hi):
            raise ValueError("Lens faces cross or leave the retaining cell")
        return y,a,b

    def spacing(self,wavelength_m):
        """First lens is shifted axially for each line. The two polished shapes stay fixed."""
        n = float(vm.glass("N-BK7").index(np.array([wavelength_m]))[0])
        return (self.focal_m-self.ocular_m)*(DESIGN_N-1)/(n-1)

    def prescription(self,lam,spacing_m):
        g,h = self.glass()
        n = float(vm.glass("N-BK7").index(np.array([lam]))[0])
        x2 = self.ocular_vertex_m
        x1 = x2-spacing_m
        result = co.CompoundLens()
        for glass,x in ((g,x1-g["center_thickness_m"]),(h,x2)):
            for j,(c,k) in enumerate(zip(glass["curvatures_per_m"],glass["conics"])):
                ni,nt = (n,1.) if j else (1.,n)
                r = glass["diameter_m"]/2
                result.add(co.ConicSurface(x,1/c,ni,nt,r,k) if c else co.FlatSurface(x,ni,nt,r))
                x += glass["center_thickness_m"]
        return result

    def snoot(self,spec):
        """Between the lip of the negative cell and the launch foil, along +X."""
        start = self.ocular_vertex_m+self.ocular_thickness_m+.00010
        end = -spec.input_at
        if start>=end or not 2*spec.stop<=spec.snoot_bore_m<self.glass()[1]["diameter_m"]:
            raise ValueError("The snoot must clear the foil opening and fit inside the ocular cell")
        if self.relief is not None and (spec.snoot_bore_m!=2*CLEAR*UM or end-start<=(THICKNESS+GAP)*UM):
            raise ValueError("The silica insert fits the 120 µm bore only")
        return start,end,.5*spec.snoot_bore_m

    def hardware(self,spacing_m,*,spec=None):
        m = _machine("laser-reducer","Beam reducer","Two crown aspheres on the common injection axis.")
        g,h = self.glass()
        x = self.ocular_vertex_m-spacing_m
        shell = _seat(m,_lathe("reducer.shell",np.zeros(3),X,[(-.019,.00245),(-.019,.0028),
            (-.0042,.0028),(-.0042,.00245),(-.019,.00245)],"black_anodize",role="reducer-barrel"))
        # Integral field baffle and tapered socket around the recollimator.
        _seat(m,_lathe("reducer.throat",np.zeros(3),X,
            [(-.0042,.00042),(-.0042,.0028),(-.00375,.0028),(-.00255,.00070),
             (-.00255,.00016),(-.0042,.00042)],"black_anodize",role="field-baffle"),shell)
        for i,(glass,centre,outer) in enumerate(((g,x,.00245),(h,self.ocular_vertex_m,.00070))):
            r = glass["diameter_m"]/2
            radial,a,b = self.section(i,glass)
            t = glass["center_thickness_m"]
            ca,cb = glass["curvatures_per_m"]
            section = [*(zip(a,radial) if ca else [(a[0],0),(a[-1],r)]),
                       *(zip(b[::-1],radial[::-1]) if cb else [(b[-1],r),(b[0],0)])]
            lo,hi = (-t-.00012,.00010) if i==0 else (-.00010,t+.00010)
            rim = _seat(m,_lathe("reducer.cell"+str(i),centre*X,X,
                [(lo,r),(lo,outer),(hi,outer),(hi,r),(lo,r)],"black_anodize",
                role="reducer-cell",segments=96),shell)
            _seat(m,_lathe("reducer.glass"+str(i),centre*X,X,section,"N-BK7",
                role="reducer-lens",segments=96,optic=dict(glass,vertex_m=(centre*X).tolist(),
                axis=X.tolist())),rim)
        if self.relief is not None and (spec is None or not spec.snoot_bore_m):
            raise ValueError("The insert needs a snoot")
        if spec is not None and spec.snoot_bore_m:
            a,b,bore = self.snoot(spec)
            inside = [(b,bore)]
            if self.relief is not None:
                back = b-GAP*UM
                front = back-THICKNESS*UM
                inside = [(b,POCKET*UM),(front,POCKET*UM),(front,bore)]
            tube = _seat(m,_lathe("reducer.snoot",np.zeros(3),X,
                [(a,bore),(a,.00070),(a+.00008,.00070),(a+.00016,.00028),
                 (b,.00028),*inside,(a,bore)],"black_anodize",role="exit-snoot",
                segments=96,aperture_m=bore,thickness_m=b-a),rim)
            if self.relief is not None:
                center = back*X+np.array([0.,*self.relief.shift_um])*UM
                _seat(m,_lathe("reducer.corrector",center,X,self.relief.section(),GLASS,
                    role="phase-corrector",segments=96,optic=self.relief.drawing()),tube)
                _seat(m,_lathe("reducer.retainer",back*X,X,
                    [(0,bore),(0,POCKET*UM),(GAP*UM,POCKET*UM),(GAP*UM,bore),(0,bore)],
                    "black_anodize",role="corrector-retainer",segments=96),tube)
        return m


def pupil(lam,spec,design=Reducer(),*,spacing=None,n=512,dx=.75e-6,prepare_relief=False):
    """Reconstruct the exit pupil from the exact traced wavefront and annular flux.
    Use T4 from the exit plane through both faces of the actual launch stop.
    """
    if (prepare_relief or design.relief is not None) and (not spec.snoot_bore_m or design.relief is None):
        raise ValueError("Install the silica carrier in the 120 µm snoot")
    spacing = design.spacing(lam) if spacing is None else spacing
    lens = design.prescription(lam,spacing)
    entrance = .5*kit("cps_beam_d")
    r = np.linspace(0.,entrance,257)
    rows = [lens.trace_detailed([-.022,y,0.],X) for y in r]
    if any(row.reason!=co.TerminationReason.PASSED for row in rows):
        raise ValueError("Beam leaves the clear aperture before the launch stop")
    # Intersect all rays with a common plane beyond the last curved face.
    end_x = max(float(row.origin[0]) for row in rows)
    run = np.array([(end_x-row.origin[0])/row.direction[0] for row in rows])
    y = np.array([row.origin[1]+d*row.direction[1] for d,row in zip(run,rows)])
    if not np.all(np.diff(y)>0):
        raise ValueError("Caustic inside the reducer")
    slope = np.array([row.direction[1] for row in rows])
    path = np.array([row.opl for row in rows])+run
    transmit = []
    for row in rows:
        throughput = 1.
        for e in row.events:
            face = dielectric_interface(e.dir_in,e.normal,e.n_before,e.n_after)
            throughput *= np.mean(np.abs(face.transmission.matrix.diagonal())**2)
        transmit.append(throughput)
    # Each annulus carries the same flux as its preimage less the four Fresnel reflections.
    jac = np.gradient(r*r,y*y)
    u,v = wave.grid(n,dx)
    rho = np.hypot(u,v)
    intensity = np.interp(rho,y,jac*transmit,right=0.)/(np.pi*entrance**2)
    phase = np.angle([optical_phase(wave.C_LIGHT/lam,op,reference_optical_path_m=path[0]) for op in path])
    # Interpolate local phase without losing the carrier from the shared launch plane.
    anchor = optical_phase(wave.C_LIGHT/lam,path[0])
    field = anchor*np.sqrt(intensity)*np.exp(1j*np.interp(rho,y,np.unwrap(phase)))
    distance = -spec.input_at-end_x
    if distance<=0:
        raise ValueError("No gap before launch foil")
    # Edge diffraction at the two circular faces. The native volume scene
    # separately includes the machined walls and their surface responses.
    if spec.snoot_bore_m:
        start,end,bore = design.snoot(spec)
        opening = wave.area_mask(lambda x,y: np.hypot(x,y)<=bore,n,dx)
        if start<=end_x:
            raise ValueError("Rear lens intersects the snoot")
        into = wave.propagate(field,dx,start-end_x,[lam])[0]
        if design.relief is None:
            at = wave.propagate(into*opening,dx,end-start,[lam])[0]*opening
        else:
            incident = wave.propagate(into*opening,dx,end-start-(THICKNESS+GAP)*UM,[lam])[0]
            if sum(t for _,t in design.relief.front)*1e-9>=end-start-(THICKNESS+GAP)*UM:
                raise ValueError("The entrance coating is longer than the snoot")
            carrier,films = through_carrier(incident*opening,lam,dx,design.relief)
            carrier *= opening
    else:
        at = wave.propagate(field,dx,distance,[lam])[0]
    hole = wave.area_mask(lambda x,y: np.hypot(x,y)<=spec.stop,n,dx)
    # During a surface fit the lens trace, aperture masks and carrier stay fixed.
    def finish(at):
        after = wave.propagate(at*hole,dx,spec.foil,[lam])[0]*hole
        split = wave.propagate(after,dx,spec.input_at-spec.foil,[lam])[0]
        def energy(a):
            return float(np.sum(np.abs(a)**2)*dx*dx)
        return dict(wave_m=lam,source_plane_x_m=-.022,exit_plane_x_m=end_x,chief_exit_opl_m=float(path[0]),
            chief_exit_phasor=[anchor.real,anchor.imag],spacing_um=spacing*1e6,exit_diameter_um=2*y[-1]*1e6,
            max_slope_mrad=max(abs(slope))*1000,opl_span_nm=np.ptp(path)*1e9,
            glass_power=energy(field),snoot_bore_um=spec.snoot_bore_m*1e6,
            outside_stop=energy(np.where(rho>spec.stop,at,0.)),admitted=energy(after),at_plate=energy(split),
            edge_power=energy(np.where(rho>n*dx*.45,split,0.))),dict(axis_m=u[0],exit=field,front=at,back=after,
                splitter=split,dx=dx,chief_exit_opl_m=path[0],source_plane_x_m=-.022,radial_m=r,intercepts_m=np.array([[q.p1 for q in row.events] for row in rows]))
    if design.relief is None:
        return finish(at)
    def evaluate(plate):
        if (plate.front,plate.rear)!=(design.relief.front,design.relief.rear):
            raise ValueError("A different film stack needs its own carrier field")
        dy,dz = plate.shift_um
        local_r = np.hypot(u-dy*UM,v-dz*UM) if dy or dz else rho
        reading,planes = finish(through_relief(plate,carrier,local_r,lam,dx)*opening)
        reading["films"] = films
        reading["corrector"] = plate.drawing()
        return reading,planes
    return evaluate if prepare_relief else evaluate(design.relief)



def spacing_trial(out,*,offsets_um=(-20.,-10.,-5.,0.,5.,10.,20.)):
    """Test axial positioning error without moving the recollimator or the launch foil."""
    from pathlib import Path
    import json
    from drone_interferometer import WHEEL_HEAD
    out = Path(out)
    design = Reducer()
    data = []
    for row in json.loads((out/"readings.json").read_text()):
        lam = row["plate"]["wavelength_nm"]*1e-9
        centre = design.spacing(lam)
        for offset in offsets_um:
            info,_ = pupil(lam,WHEEL_HEAD,design,spacing=centre+offset*1e-6)
            data.append(dict(offset_um=offset,**info))
    (out/"spacing-trial.json").write_text(json.dumps(data,indent=2))
    return data

def snoot_trial(out,bores_um=(0,120,140,160)):
    """Measure forward spill at the foil and throughput separately at each fitted spacing."""
    import json
    from dataclasses import replace
    from pathlib import Path
    from drone_interferometer import WHEEL_HEAD,UM
    out = Path(out)
    results = []
    for line in json.loads((out/"readings.json").read_text()):
        lam = line["plate"]["wavelength_nm"]*1e-9
        for bore in bores_um:
            info,_ = pupil(lam,replace(WHEEL_HEAD,snoot_bore_m=bore*UM))
            results.append(info)
    (out/"snoot-trial.json").write_text(json.dumps(results,indent=2))
    return results
