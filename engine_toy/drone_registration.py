"""Repeated cartridge seating on the powered Michelson bench. Nominal dimensions in µm."""
from dataclasses import replace
import numpy as np
from scipy.interpolate import RegularGridInterpolator
from drone_phase_bench import (arm,field_at_chip,fringe_pixels,read_sensor,fringe_stack,
                               phase_steps,displacement,disc,kit,fixture,z)
from drone_laser_wheel import drive
from drone_relief import TRAVEL,MOVABLE_SITES
from diagram_fit import tensor_solve


def fabricate(nominal,seed,figure_nm):
    """One die. The draw stays in the drawing when removed, packed and reseated."""
    if not np.isfinite(figure_nm) or figure_nm<0:
        raise ValueError("Specify a nonnegative knot error in nm")
    if nominal.serial or nominal.form!="smooth":
        raise ValueError("Fabrication needs a continuous master")
    rng = np.random.default_rng(seed)
    h = np.asarray(nominal.heights_nm,float)
    # Site errors on the patterned portion only. Do not roughen the mechanical seat.
    active = np.flatnonzero(h)
    if len(active) and active[-1]>=MOVABLE_SITES:
        raise ValueError("Keep the outer seating land flat before fabrication")
    actual = h.copy()
    if len(active):
        actual[:active[-1]+1] += rng.normal(0,figure_nm,active[-1]+1)
    return replace(nominal,heights_nm=tuple(actual.tolist()),serial=str(seed),shift_um=(0.,0.))


def reseat(plate,seed,radius_um):
    """Independent draw, uniform in the radial clearance. Half the travel is left for trim."""
    if not 0<=radius_um<=TRAVEL/2:
        raise ValueError("Leave half the available counterbore travel for alignment")
    r,a = np.random.default_rng(seed).random(2)
    return replace(plate,shift_um=tuple(radius_um*np.sqrt(r)*np.array([np.cos(2*np.pi*a),np.sin(2*np.pi*a)])))


class Reader:
    """Cache only the parts of arm() independent of the illumination at the splitter.

    This is valid for the bench's fixed chief directions. A change in wavelength,
    return geometry, coupon position or source power requires a new trace.
    """
    def __init__(self,spec,design,index,spacing,*,count=16384,setting=.02,exposure_s=10e-6):
        self.spec = spec
        self.doc = doc = fixture(spec,source_index=index,reducer_spacing_m=spacing,reducer_design=design)
        _,self.lam,gain,_ = drive(doc,setting)
        self.exposure_s = exposure_s
        radius = min(z.part(doc,k+"-baffle")["aperture_m"] for k in ("sample","reference"))
        self.uv = disc(count,radius)
        self.scale = np.sqrt(np.pi*radius**2)
        self.paths = []
        for reference in (False,True):
            path = arm(doc,spec,self.lam,self.uv,kit("cps_power_w")*gain,reference,
                       illumination_field=np.ones(count,complex))
            path.pop("flights")
            self.paths.append(path)
        _,_,self.steps = phase_steps(doc,self.lam)

    def expose(self,planes):
        axis = planes["axis_m"]
        illumination = RegularGridInterpolator((axis,axis),planes["splitter"])(self.uv)*self.scale
        fields = []
        for path in self.paths:
            light = illumination[path["pupil_index"]]
            phase = np.divide(light,abs(light),out=np.zeros_like(light),where=abs(light)>0)
            lit = dict(path,watts=path["watts"]*abs(light)**2,phasor=path["phasor"]*phase)
            fields.append(field_at_chip(lit,self.doc,self.lam,self.spec))
        return fringe_stack(*fields,self.steps)

    def read(self,frames):
        chip,_,adu,mask = read_sensor(frames,self.lam,self.exposure_s)
        return dict(**fringe_pixels(adu,chip.black_level_adu,self.steps,mask),clipped=int(mask.sum()))


def signature(measured):
    """Measured fringe modulation only. Ignore common phase and available power."""
    vec = abs(measured["estimate"]).ravel()
    norm = np.linalg.norm(vec)
    if measured.get("clipped") or not np.isfinite(norm) or norm==0:
        raise ValueError("Alignment requires an unclipped fringe signal")
    return vec/norm


def calibrate(measure,step_um=.5):
    """Read a centered witness, then move it by known increments along Y and Z."""
    origin = signature(measure(np.zeros(2)))
    slopes = np.column_stack([(signature(measure(d))-signature(measure(-d)))/(2*step_um)
                              for d in np.eye(2)*step_um])
    if np.linalg.matrix_rank(slopes)<2:
        raise ValueError("The witness cannot distinguish both trim axes")
    return origin,slopes


def register(measure,calibration,iterations=3):
    """A bounded XY command from four intensities per pixel. No geometry or die error input."""
    target,J = calibration
    command = np.zeros(2)
    best = measure(command)
    error = signature(best)-target
    history = [float(np.linalg.norm(error))]
    for _ in range(iterations):
        trial = command+tensor_solve(J.T@J,-J.T@error)
        norm = np.linalg.norm(trial)
        if norm>TRAVEL/2:
            trial = trial*(TRAVEL/2)/norm
        reading = measure(trial)
        residual = signature(reading)-target
        if np.linalg.norm(residual)>=history[-1]:
            break
        command,error = trial,residual
        history.append(float(np.linalg.norm(residual)))
    return command,history


def repeat(first,second,planes,*,repeats=8):
    """Independently expose the two fixed target positions, then repeat read noise."""
    a,b = first.expose(planes),second.expose(planes)
    motion,sites,clipped = [],[],0
    for _ in range(repeats):
        x,y = first.read(a),second.read(b)
        delta,shared = displacement(x,y,first.lam)
        motion.append(1e9*delta)
        sites.append(int(shared))
        clipped += x["clipped"]+y["clipped"]
    return dict(mean_nm=float(np.mean(motion)),std_nm=float(np.std(motion,ddof=1)),
                shared=float(np.mean(sites)),clipped=clipped)


class AlignmentBench:
    """A centered master and its measured response to known transverse commands.

    Each new test uses the same splitter, detector and fixed coupon as calibration.
    Only the exposure callback has access to the seated part. The fabrication and
    seating errors are never supplied to register().
    """
    def __init__(self,spec,design,index,spacing,*,check_range=False):
        from drone_reducer import pupil
        if not design.relief or design.relief.serial or any(design.relief.shift_um):
            raise ValueError("Calibrate against a centered master drawing")
        self.master = design.relief
        self.first = Reader(replace(spec,sample_step=0.),design,index,spacing)
        self.second = Reader(spec,design,index,spacing) if check_range else None
        self.evaluate = pupil(self.first.lam,spec,design,spacing=spacing,prepare_relief=True)
        self.calibration = calibrate(lambda command:self.measure(self.master,command))

    def measure(self,part,command):
        _,planes = self.evaluate(self.moved(part,command))
        return self.first.read(self.first.expose(planes))

    @staticmethod
    def moved(part,command):
        return replace(part,shift_um=tuple(np.asarray(part.shift_um)+command))

    def align(self,part):
        if not part.serial or np.hypot(*part.shift_um)>TRAVEL/2:
            raise ValueError("Reseat a fabricated die before aligning it")
        cmd,history = register(lambda v:self.measure(part,v),self.calibration)
        return self.moved(part,cmd),dict(command=cmd.tolist(),history=history)

    def trials(self,*,diameter_m,articles=4,figures_nm=(2.,10.),radii_um=(.25,1.,2.),
               seed=200,seat_seed=400,repeats=8,fixed_part=None):
        """Pair the same draws at each tolerance. Diagnostic fields never drive the fit."""
        from diagram_fit import uniform_target,uniform_metrics
        from drone_relief import Relief
        if fixed_part is not None and not fixed_part.serial:
            raise ValueError("Repeat seating requires a fabricated part")
        if self.second is None:
            raise ValueError("Enable the second coupon position for range checks")
        _,planes = self.evaluate(replace(self.master,heights_nm=Relief().heights_nm))
        axis = planes["axis_m"]
        disk = np.hypot(axis[:,None],axis[None,:])<=diameter_m/2
        ref = planes["front"][disk]
        target = uniform_target(ref)
        def record(part):
            info,fields = self.evaluate(part)
            phase = uniform_metrics(fields["front"][disk],ref,target)["phase_rms_rad"]
            return dict(offset_um=float(np.linalg.norm(part.shift_um)),transmission=info["admitted"],
                        mrad=1e3*phase,**repeat(self.first,self.second,fields,repeats=repeats))
        for j in range(articles):
            for radius in radii_um:
                for figure in figures_nm if fixed_part is None else (None,):
                    die = fabricate(self.master,seed+j,figure) if fixed_part is None else fixed_part
                    part = reseat(die,seat_seed+j,radius)
                    adjusted,receipt = self.align(part)
                    yield dict(serial=die.serial,assembly=seat_seed+j,tolerance_um=radius,figure_nm=figure,
                               **receipt,before=record(part),after=record(adjusted))
