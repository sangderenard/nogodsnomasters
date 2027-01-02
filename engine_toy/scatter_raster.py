"""One two-axis flat per offset emitter. Camera-authored or table-timed packet batches."""
from types import SimpleNamespace

import numpy as np

from connector_bin import _lathe
from drone_scan import SIDE
from drone_thruster_pack import _turn
from light_table_parts import _contact, _port
from scatter_mirror import Calibration, FOLD, X, Y, Z, _unit


ROLES = ("power-positive","power-negative","data-a","data-b")


def patch_controls(placements,floor):
    """Fit a clock selector to the programmer and route its four-wire gimbal outlet."""
    from dataclasses import replace
    from light_table_scene import compose, Placement
    from light_table_cabling import pose_control_lead
    from light_table_parts import bench_supply
    box, = (p.machine for p in placements if p.name=="programmer")
    from camera_dt import fit_input
    case = box.parts[0]
    fit_input(box)
    # The two gimbal knobs trim the fast and slow scan ranges.
    for part in box.parts:
        if part.attributes.get("control_role") in ("gimbal-yaw","gimbal-pitch"):
            part.attributes["scan_fraction"] = 1.
    switch = bench_supply().parts[1]
    control = replace(switch,identity=case.identity+".clock",position=(.11,2*case.half_extent_m[1]+.003,0.),
        attributes=dict(switch.attributes,control_role="scan-clock",setting="scan_clock",
                        control_label="Time source • Table / Camera",face_normal=Y.tolist(),scan_clock=1))
    box.parts.append(control)
    box.lines.append(_contact(control.identity+".seat",case.identity,control.identity))
    base = compose([p for p in placements if p.name in ("programmer","mosaic")])
    src,dst = contacts(base)
    cable = pose_control_lead("scan-lead",src,dst,floor_y=floor)
    placements.append(Placement("scan-lead",cable,(0.,0.,0.)))


def contacts(doc):
    ports = {(n.get("placement"),p.get("port_role")):p for n in doc["nodes"] for p in n.get("ports",())}
    return tuple({role:ports[(place,prefix+role)] for role in ROLES}
                 for place,prefix in (("programmer","pose-gimbal-"),("mosaic","control-")))


def settings(doc,clock=None):
    """Read the fitted programmer. A missing lead or unpowered box cannot author mirror poses."""
    src,dst = contacts(doc)
    mates = {p.get("connected_to") for n in doc["nodes"] if n.get("placement")=="scan-lead"
             for p in n.get("ports",())}
    connected = all(port["identity"] in mates for end in (src,dst) for port in end.values())
    supply, = (n for n in doc["nodes"] if n["placement"]=="supply" and "supply_volts" in n)
    if not connected or not supply["output_enabled"] or not any(
            e["identity"]=="scan-lead/scan-lead.run" and e.get("transport_domain")=="electrical"
            for e in doc["edges"]):
        raise ValueError("The scan mount needs the programmer's powered data lead")
    controls = {n["control_role"]:n for n in doc["nodes"] if n["placement"]=="programmer" and "control_role" in n}
    selector = controls["scan-clock"]
    if clock is not None:
        selector["scan_clock"] = ("table","camera").index(clock)
    ranges = np.array([controls[name]["scan_fraction"] for name in ("gimbal-yaw","gimbal-pitch")])
    if not np.all((ranges>=0.) & (ranges<=1.)):
        raise ValueError("Invalid scan extent")
    return ("table","camera")[selector["scan_clock"]],ranges


def fit_mirrors(mount,plate,offsets,face,register_m,reflectance):
    """Replace fixed relief with independently tipped circular flats on the same mounting face."""
    scan_ports(plate,face)
    for k,(y,z) in enumerate(offsets):
        centre = np.array([np.sqrt(2)*z,y,.0008])
        normal = _unit(_unit(register_m*Z-FOLD@centre)-X)
        local = FOLD.T@normal
        fit_flat(mount,plate,face+centre,local,reflectance,k)


def scan_ports(plate,face):
    for i,role in enumerate(ROLES):
        _port(plate,"scan_"+role,"electrical-contact",face-.008*Z+(i-1.5)*.003*X,-Z,.0007,
              mating=False,role="control-"+role)


def fit_flat(mount,plate,centre,local,reflectance,k):
    """One 6.6 mm two-axis scan flat, with its pivot on the optical surface."""
    flat = _lathe(f"{plate.identity}.scanner{k}",centre,local,
        [(-.00025,0.),(-.00025,.0033),(0.,.0033),(0.,0.)],"aluminum_mirror",
        role="scan-flat",channel=k,reflectance=reflectance,face_normal=local.tolist(),
        clear_radius_m=.0033,axes_deg=[1.,1.4],control_inputs=["mod:1","mod:2"])
    mount.parts.append(flat)
    mount.lines.append(_contact(flat.identity+".seat",plate.identity,flat.identity))
    return flat


def exposure_step(coordinator, *, clock, table_s=None, sync=None):
    """Take one step on the suite's scene coordinator. The caller owns the camera program."""
    if coordinator.camera_scheduler.active_frame is not None:
        raise RuntimeError("A camera exposure is still outstanding")
    burst = coordinator.scene_provider.current_scene.camera_light_burst
    if clock=="camera":
        from camera_dt import transfer
        seconds = transfer(sync,burst.exposure_time_s)
    elif clock=="table":
        seconds = table_s
    else:
        raise ValueError("Select camera or table")
    if seconds is None or not np.isfinite(seconds) or seconds<=0:
        raise ValueError("The selected clock must supply a positive interval")
    if clock=="camera" and coordinator.scene_time_s!=coordinator.camera_scheduler.scene_time_s:
        raise ValueError("Align the camera and scene before switching clocks")
    # This is a temporary exposure setting, not a new controller or a second clock.
    initial = burst.exposure_time_s
    try:
        burst.exposure_time_s = seconds
        return coordinator.begin_step(seconds)
    finally:
        burst.exposure_time_s = initial


def program(duration,phase_deg=0.):
    """Sixteen full resonant cycles give 32 alternating sweeps. The slow mirror rises continuously."""
    def generator(key,kind,hz,phase):
        return dict(key=key,enabled=True,kind=kind,frequency_hz=hz,phase_deg=phase,tension=0.,
                    attack_ms=0.,decay_ms=0.,sustain=1.,hold_ms=duration*1000.,release_ms=0.,
                    repeat_count=1,repeat_interval_ms=1.,level=1.)
    return (generator("mod:1","sine",SIDE/(2*duration),phase_deg),generator("mod:2","ramp_up",0.,0.))


def mirror_basis(normal,fast,slow):
    u = _unit(np.cross(Y,normal))
    v = np.cross(normal,u)
    return _turn(v,fast)@_turn(u,slow)@np.column_stack((u,v,normal))


class Raster:
    """Offline shutter transaction. One scheduled frame per colour, with the same phase restart."""
    def __init__(self,doc,*,clock=None,table_s=.1,camera_s=.08,phase_deg=0.,coordinator=None):
        from camera_software.exposure_timing import (CameraExposureScheduler,MutableSceneFrameProvider,
                                                    SceneCameraCoordinator)
        from thick_lens_focus_lab import CameraLightBurstConfig,ImagePlateConfig
        if coordinator is None:
            scene = SimpleNamespace(camera_light_burst=CameraLightBurstConfig(
                stages=SIDE**2,exposure_time_s=camera_s,energy_scale=1.,rays_per_emitter=SIDE**2),
                image_plate=ImagePlateConfig(),subject_time_s=0.)
            coordinator = SceneCameraCoordinator(MutableSceneFrameProvider(scene),
                                                CameraExposureScheduler(camera_id="scatter-receiver"))
        self.coordinator = coordinator
        from camera_dt import installed
        self.sync = installed(doc)
        self.clock,self.ranges = settings(doc,clock)
        if not self.sync.cables:
            self.clock = "table"
        self.table_s,self.phase_deg = table_s,phase_deg
        self.mirrors = sorted((n for n in doc["nodes"] if n.get("part_role")=="scan-flat"),
                              key=lambda n:n["channel"])
        if not self.mirrors:
            raise ValueError("Install the scan mirrors before arming the raster")
        self.times,self.angles,self.keys,self.barriers = [],[],[],[]

    def schedule(self,node):
        """One camera frame of mirror angles. All beams on the same flat share the slices."""
        from camera_software.trigger_generators import camera_generator_signals
        from camera_software.exposure_timing import CameraTimeline,ExposureBarrier
        step = exposure_step(self.coordinator,clock=self.clock,table_s=self.table_s,sync=self.sync)
        frame = step.exposure_frame
        if len(frame.slices)!=SIDE**2 or frame.t0!=step.t0 or frame.t1!=step.t1:
            raise ValueError("The scanner needs one camera slice per packet on the table interval")
        barrier = ExposureBarrier(CameraTimeline.from_exposure_frame(frame))
        self.barriers.append(barrier)
        signals = camera_generator_signals(frame,program(step.scene_dt,self.phase_deg))
        angles = np.stack([signals[channel] for channel in node["control_inputs"]],axis=1)
        angles = (2.*angles-1.)*node["axes_deg"]*self.ranges
        self.angles.append(angles)
        self.times.append([s.t0 for s in frame.slices])
        self.keys.append([s.causality_id for s in frame.slices])
        return frame,angles,barrier

    def reflect(self,doc,incident,wavelengths):
        from camera_designer.parametric_surfaces import MirrorSurface
        if self.barriers or len(incident)!=len(self.mirrors) or incident.shape[1:3]!=(SIDE,SIDE):
            raise ValueError("One fresh raster and one installed mirror per band are required")
        origins = np.zeros_like(incident[...,:3],dtype=float)
        directions = np.zeros_like(origins)
        power = np.zeros(origins.shape[:-1])
        self.integrating = np.zeros_like(power,dtype=bool)
        facets = np.full_like(power,-1,dtype=int)
        for k,node in enumerate(self.mirrors):
            frame,angles,barrier = self.schedule(node)
            pivot = np.asarray(node["reference_position"])-doc["calibration_origin_m"]
            normal = _unit(np.asarray(node["face_normal"]))
            surface = MirrorSurface(r_max=node["clear_radius_m"])
            for s,(fast,slow) in zip(frame.slices,angles,strict=True):
                i = (k,*divmod(s.slice_id,SIDE))
                self.integrating[i] = s.sensor_integrating
                ro,rd = incident[i][:3].astype(float),incident[i][3:6].astype(float)
                basis = mirror_basis(normal,fast,slow)
                t,hit,n = surface.intersect(basis.T@(ro-pivot),basis.T@rd)
                admitted = np.isfinite(t) and t>0 and np.any(n) and s.flash_active
                barrier.record_emission_work_dispatched(s.slice_id,int(admitted))
                if admitted:
                    origins[i] = pivot+basis@hit
                    directions[i] = surface.reflect(rd,basis@n)
                    power[i] = node["reflectance"]*s.flash_weight
                    facets[i] = k
            # Author the next exposure on the camera timeline. Optical results remain
            # outstanding behind their original barriers until the batch returns.
            self.coordinator.finish_frame()
        return Calibration(origins,directions,power,wavelengths,facets)

    def materialized(self):
        for barrier in self.barriers:
            for s in barrier.timeline.slices:
                barrier.confirm_transport_products_materialized(s.slice_id)
                if s.sensor_integrating:
                    barrier.record_sensor_probe_work_dispatched(s.slice_id)

    def finish(self):
        for barrier in self.barriers:
            for s in barrier.timeline.slices:
                barrier.confirm_reception_closed(s.slice_id)
                if s.sensor_integrating:
                    barrier.confirm_detector_integration_committed(s.slice_id)
            if not barrier.exposure_complete:
                raise RuntimeError("Detector did not commit the camera frame")

    def save(self,out):
        np.savez_compressed(out/"timing.npz",emission_s=self.times,angles_deg=self.angles,
                            causality_id=self.keys,integrating=self.integrating)
        return dict(source=self.clock,frames=len(self.times),slices_per_frame=SIDE**2,
                    end_s=self.coordinator.scene_time_s,complete=all(b.exposure_complete for b in self.barriers))
