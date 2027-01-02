"""Fit one singlet or the full reducer at the foil, retaining the common optical phase."""
from dataclasses import replace
import base64
from io import BytesIO
import numpy as np
from scipy.interpolate import RegularGridInterpolator

from camera_designer.beam_diagram import lane_colours
from camera_designer.light_bake_picture import srgb
from camera_designer.lens_design import damped_fit,fit_systems
from drone_reducer import GREEN,DESIGN_N,pupil
from drone_relief import Relief,COUNT,SITE,MOVABLE_SITES
from drone_interferometer import UM

TRAVEL_UM = 20


def sample(fields,name,zy):
    # The splitter pupil in drone_phase_bench.arm uses (Z,Y), in that order.
    return RegularGridInterpolator((fields["axis_m"],)*2,fields[name])(zy)


def compare(line,reference,inside):
    power = abs(line)**2
    err = line-np.where(inside,reference,0.)
    cross = line[inside]*reference[inside].conj()
    return dict(line_spill=float(power[~inside].sum()/np.vdot(reference,reference).real),
                line_inside=float(power[inside].sum()/np.vdot(reference,reference).real),
                loss=float(np.vdot(err,err).real/np.vdot(reference,reference).real),
                phase_rms_rad=float(np.sqrt(np.average(np.angle(cross)**2,weights=abs(cross)))))


def uniform_target(reference):
    """One piston for the entire fit, chosen on the original pupil only."""
    moment = np.sum(abs(reference)*reference)
    if abs(moment)==0:
        raise ValueError("The selected pupil has no coherent phase reference")
    return abs(reference)*(moment/abs(moment))


def uniform_metrics(field,reference,target):
    energy = np.vdot(reference,reference).real
    phase = np.angle(field*target.conj())
    weights = abs(reference)**2
    return dict(phase_rms_rad=float(np.sqrt(np.average(phase**2,weights=weights))),
                relative_power=float(np.vdot(field,field).real/energy),
                amplitude_error=float(np.linalg.norm(abs(field)-abs(reference))/np.sqrt(energy)),
                loss=float(np.linalg.norm(field-target)**2/energy))


def tensor_solve(matrix,rhs):
    from src.common.tensors import AbstractTensor
    x = AbstractTensor.linalg.solve(AbstractTensor.tensor(matrix.tolist(),dtype="float64"),
                                    AbstractTensor.tensor(rhs.tolist(),dtype="float64"))
    return np.asarray(x.tolist(),np.float64).reshape(rhs.shape)


def solve(spec,lens,spacing,which,points,span,*,iterations=None,log=None,web=False,goal="gap",face="front",
          seed=None,n=512,dx=.75e-6,wavelength_m=GREEN):
    """A and B delimit the kept segment of a scan through the front face.
    Measure from one edge of the displayed square to the other at the wave pitch.
    Keep both complex quadratures inside the gap. Suppress both outside it.
    """
    if goal not in ("gap","flat") or face not in ("front","back"):
        raise ValueError("Select a line gap or flat phase and a foil face")
    if which not in (0,1,"train","relief"):
        raise ValueError("Select a singlet or the entire reducer")
    train = which=="train"
    relief = which=="relief"
    if relief:
        if goal!="flat":
            raise ValueError("Fit the radial surface to a uniform phase disk")
        lens = replace(lens,relief=Relief(front=lens.relief.front,rear=lens.relief.rear) if lens.relief else Relief())
    if iterations is None:
        iterations = 24 if train else 8
    points = np.asarray(points,float)
    if points.shape!=(2,3) or not np.isfinite(points).all():
        raise ValueError("Select two finite caliper positions")
    a,b = points[:,[2,1]]
    length = np.linalg.norm(b-a)
    if not length or np.abs((a,b)).max()>span/2:
        raise ValueError("Set two distinct ends inside the foil square")
    direction = (b-a)/length
    if relief:
        evaluate = pupil(wavelength_m,spec,lens,spacing=spacing,n=n,dx=dx,prepare_relief=True)
        info,fields = evaluate(lens.relief)
    else:
        if wavelength_m!=GREEN:
            raise ValueError("The curvature stage is calibrated at 532 nm")
        info,fields = pupil(GREEN,spec,lens,spacing=spacing,n=n,dx=dx)
    step = fields["dx"]
    ticks = np.arange(-np.ceil(span*1.5/step),np.ceil(span*1.5/step)+1)*step
    xy = (a+b)/2+ticks[:,None]*direction
    on = (abs(xy)<=span/2).all(axis=1)
    inside = abs(ticks[on])<=length/2
    if goal=="flat":
        axis = fields["axis_m"]
        centre = (a+b)/2
        if max(abs(centre))+length/2>span/2:
            raise ValueError("Keep the full circular target in the square")
        disk = np.hypot(axis[:,None]-centre[0],axis[None,:]-centre[1])<=length/2
        def observe(values):
            return values[face][disk]
        ref = observe(fields)
        target = uniform_target(ref)
        def metrics(values):
            return uniform_metrics(values,ref,target)
    else:
        if inside.all() or not inside.any():
            raise ValueError("Leave room on the line to measure spill")
        def observe(values):
            return sample(values,face,xy[on])
        ref = observe(fields)
        if not np.any(abs(ref[inside])):
            raise ValueError("This gap has no reference light")
        target = np.where(inside,ref,0.)
        def metrics(values):
            return compare(values,ref,inside)
    initial = metrics(ref)
    nominal = lens.spacing(wavelength_m)
    trim_um = (spacing-nominal)/UM
    # Signed curvature changes in 1/m. Use micrometres for the actuator coordinate.
    # Size every derivative for ~1/100 wave of OPL at the clear edge.
    radii = np.array([g["diameter_m"]/2 for g in lens.glass()])
    h = 2*GREEN/(100*(DESIGN_N-1)*radii**2)
    if relief:
        # Outside the target, leave a flat seating land. Near-dark rings otherwise
        # run up against the blank limits almost without changing the objective.
        last = int(np.ceil((np.linalg.norm(centre)+length/2)/(SITE*UM)))
        start = np.zeros(min(MOVABLE_SITES,last+1))
        increments = np.full(len(start),1.)  # finite differences in nm of glass height
    elif train:
        selected = slice(0,4)
        start = np.array([*lens.bend,trim_um],float)
        cosine = lens.focal_m/np.hypot(lens.focal_m,radii[0])
        increments = np.r_[h.repeat(2),GREEN/(100*(1-cosine)*UM)]
    else:
        selected = slice(2*which,2*which+2)
        start = np.asarray(lens.bend[selected],float)
        increments = np.full(2,h[which])
    if seed is not None:
        # An alternative starting prescription must not redefine the target field.
        start = np.asarray(seed,float)
        if not train or start.shape!=(5,) or not np.isfinite(start).all():
            raise ValueError("Expected four curvature changes and a spacing trim in micrometres")
    if web:
        # A diameter trace is a diagnostic. The objective still sees the full disk.
        trace_zy = np.linspace(a,b,161) if goal=="flat" else xy[on]
        def profile(planes):
            values = sample(planes,face,trace_zy)
            if goal=="flat":
                return (1000*np.angle(values*np.exp(-1j*meta["target_phase_rad"]))).tolist()
            return (abs(values)**2/np.max(abs(ref)**2)).tolist()
        def accepted(i,form):
            meta["progress"] = dict(iteration=i,after=form["after"],spacing_m=form["spacing_m"],
                                    trace=form["trace"],original=original_trace)
    def merit(x):
        if not np.isfinite(x).all():
            return None,None
        bend = list(lens.bend)
        if not relief:
            bend[selected] = x[:4].tolist()
        travel = float(x[4]) if train else trim_um
        if train and abs(travel)>TRAVEL_UM:
            return None,None
        separation = nominal+travel*UM if train else spacing
        design = replace(lens,bend=tuple(bend))
        try:
            if relief:
                heights = tuple(x.tolist())+(0.,)*(COUNT-len(x))
                reading,planes = evaluate(replace(lens.relief,heights_nm=heights)) if x.any() else (info,fields)
            else:
                reading,planes = ((info,fields) if design==lens and separation==spacing else
                                  pupil(GREEN,spec,design,spacing=separation,n=n,dx=dx))
            line = observe(planes)
            stats = metrics(line)
        except (ValueError,FloatingPointError,ZeroDivisionError):
            return None,None
        residual = (line-target)/np.linalg.norm(ref)
        glass = design.glass()
        result = dict(bend=bend,after=stats,metrics=reading,
            trim_um=travel,spacing_m=separation,prescription=glass if train or relief else glass[which])
        if relief:
            result["relief"] = reading["corrector"]
        if web:
            result["trace"] = profile(planes)
        return np.r_[residual.real,residual.imag],result
    args = (start,merit,lambda x,j:increments[j] if not train or j!=4 or x[j]+increments[j]<=TRAVEL_UM
            else -increments[j])
    options = dict(iterations=iterations,log=log,key="foil")
    meta = dict(before=initial,lens=which,gap_m=float(length),gap_zy_m=[a.tolist(),b.tolist()],
                plane_x_m=-spec.input_at+(spec.foil if face=="back" else 0.),
                pitch_m=step,baseline=info,samples=len(ref),goal=goal,face=face,wavelength_m=wavelength_m,
                target="fixed phase on AB disk, original amplitude" if goal=="flat" else
                       "original complex field inside AB, zero outside")
    if goal=="flat":
        meta["target_phase_rad"] = float(np.angle(target[np.argmax(abs(target))]))
    if web:
        original_trace = profile(fields)
        return fit_systems(*args,accepted=accepted,**options),meta
    return dict(damped_fit(*args,solve=tensor_solve,**options),**meta)


def wave_picture(fields,view,face,phase):
    """Display a face-on T4 section on the diagram's physical pixel grid."""
    from PIL import Image
    from matplotlib.colors import hsv_to_rgb
    if face not in ("front","back") or view.side not in ("left","right"):
        raise ValueError("A foil section needs an axial view")
    def samples(limits,n):
        return limits[0]+(np.arange(n)+.5)*(limits[1]-limits[0])/n
    x,y = np.meshgrid(samples(view.x_m,view.width),samples(view.z_m,view.height))
    zy = np.stack((x*view.basis[0,2],y*view.basis[2,1]),-1)
    wave = sample(fields,face,zy)
    peak = max(float(abs(fields[k]).max()) for k in ("front","back"))
    v = np.clip(abs(wave)/peak,0,1)
    if phase:
        rgb = hsv_to_rgb(np.stack([(np.angle(wave)/(2*np.pi)+.55)%1.,np.full(v.shape,.7),v**.8],-1))
    else:
        rgb = srgb((v**2)[...,None]*lane_colours([GREEN*1e6])[0])
    stream = BytesIO()
    Image.fromarray((rgb*255+.5).astype(np.uint8)).save(stream,format="PNG")
    return base64.b64encode(stream.getvalue()).decode()
