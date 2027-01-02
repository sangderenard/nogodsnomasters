"""Camera journal metrology. Work only from calibrated exits and encoder readings."""
import numpy as np

from drone_camera_drum import RADIUS, HEIGHT
from drone_survey_head import IN_SOCKET
from drone_thruster_pack import _pose, _turn, Y


def horizontal_window(cal, distance_m, exposure_s=None, *, guard_sites=1, eye_offset_m=0.):
    """Common horizontal acceptance of every row and wavelength.

    A stationary target is distance_m forward of the socket at closest
    approach. Bound its bearing about the SHAFT, not the optical centre.
    The entry bearing is deliberately led to the positive edge for +Y spin.
    No claim of seeing a point at every vertical sample.
    """
    dt = float(cal["exposure_s"] if exposure_s is None else exposure_s)
    if not np.isfinite(dt) or dt<=0 or not np.isfinite(distance_m) or distance_m<=0:
        raise ValueError("Supply a positive target standoff and camera duration")
    if guard_sites<0 or not isinstance(guard_sites,int):
        raise ValueError("Specify a nonnegative number of reserved sites")
    origin = cal["exit_m"]@IN_SOCKET.T + [eye_offset_m,HEIGHT,RADIUS]
    ray = cal["direction"]@IN_SOCKET.T
    valid = (cal["throughput"]>0) & np.isfinite(origin).all(axis=-1) & np.isfinite(ray).all(axis=-1)
    if np.any(valid.sum(axis=-1) < 2*guard_sites+2):
        raise ValueError("No common raster with those margins")
    if np.any(np.linalg.norm(origin[valid][:,[0,2]],axis=-1)>=RADIUS+distance_m):
        raise ValueError("Standoff must be outside the rotating pupil")
    x,z = ray[...,0],ray[...,2]
    offset = (origin[...,0]*z-origin[...,2]*x)/np.hypot(x,z)
    bearing = np.arctan2(x,z)+np.arcsin(offset/(RADIUS+distance_m))
    lo = np.partition(np.where(valid,bearing,np.inf),guard_sites,axis=-1)[...,guard_sites].max()
    hi = np.partition(np.where(valid,bearing,-np.inf),-1-guard_sites,axis=-1)[...,-1-guard_sites].min()
    if not hi>lo:
        raise ValueError("The registered bands do not share an angular window")
    from scatter_raster import program
    return dict(standoff_m=distance_m,exposure_s=dt,guard_sites=guard_sites,
                entry_deg=float(np.degrees(hi)),exit_deg=float(np.degrees(lo)),
                sweep_deg=float(np.degrees(hi-lo)),rpm=float(np.degrees(hi-lo)/(6.*dt)),
                mirror_hz=program(dt)[0]["frequency_hz"],dwell_s=dt/cal["slice_id"].size,
                exposure_fraction=dt/float(cal["exposure_s"]))


def measured_pose(cal, encoder_s, unwrapped_deg, frame_start_s, *, slice_times_s=None,
                  pitch=0.,pan=0.,eye_offset_m=0.):
    """Locate each sample in the stationary journal frame using measured shaft phase.

    slice_times_s is in firing order on the camera clock, relative to the
    shutter. Supply the scheduler's times when changing shutter duration.
    The calibrated raster has already reversed alternate strokes spatially.
    The motor setpoint is deliberately not an input.
    """
    t = np.asarray(encoder_s,float)
    a = np.asarray(unwrapped_deg,float)
    if t.ndim!=1 or t.size<2 or a.shape!=t.shape or not np.isfinite([t,a]).all() or np.any(np.diff(t)<=0):
        raise ValueError("Require ordered encoder samples on the camera clock")
    if slice_times_s is None:
        offsets = np.asarray(cal["time_s"],float)
    else:
        times = np.asarray(slice_times_s,float)
        if times.shape!=(cal["slice_id"].size,) or np.any(np.diff(times)<=0):
            raise ValueError("Supply the timestamps of all mirror strobes in order")
        offsets = times[cal["slice_id"]]
    times = frame_start_s+offsets
    if not np.isfinite(times).all() or times.min()<t[0] or times.max()>t[-1]:
        raise ValueError("Encoder coverage incomplete, cannot extrapolate")
    angle = np.interp(times,t,a)
    tilt,turn = _pose(pitch,pan)
    basis = tilt@turn@IN_SOCKET
    rotation = np.stack([_turn(Y,x) for x in angle.ravel()]).reshape(*angle.shape,3,3)
    return tuple(np.einsum("...ij,b...j->b...i",rotation,q) for q in
                 (cal["exit_m"]@basis.T+[eye_offset_m,HEIGHT,RADIUS],cal["direction"]@basis.T))


EYE_M = .044


def pair_window(cal,distance_m,*,guard_sites=1):
    bounds = [horizontal_window(cal,distance_m,guard_sites=guard_sites,eye_offset_m=x)
              for x in (-EYE_M,EYE_M)]
    high = min(v["entry_deg"] for v in bounds)
    low = max(v["exit_deg"] for v in bounds)
    return dict(entry_deg=high,exit_deg=low,sweep_deg=max(0.,high-low),
                rpm=max(0.,high-low)/(6*float(cal["exposure_s"])))


def card_scene():
    from light_table_parts import sensor_card
    from light_table_scene import Placement,compose
    from vehicle_mesh import _node_solid_geometry
    # Front faces at measured standoffs. Card edges, including the gap
    # between them, must be resolved by the samples and not by triangle ID.
    layout = [("near",-.092,.055,3.),("mid",.098,.061,4.),("back",0.,.90,5.)]
    rig = compose([Placement(name,sensor_card(.35,(width,.29)),(x,HEIGHT-.35,RADIUS+depth+.0005))
                   for name,x,width,depth in layout])
    return np.vstack([_node_solid_geometry(n)[0].reshape(-1,3,3)
                       for n in rig["nodes"] if "sensor" in n])


def burst(reader,cal,worker,table,rpm,*,hz=4000.,span_deg=12.,setting=.25):
    """One real camera clock edge per shot at a physically parked, calibrated flat.

    This cold bench supplies an ideal encoder ramp, not a motor prediction.
    Both heads share the shutter. There is no trigger-generator oscillation.
    """
    from camera_software.exposure_timing import CameraTimeline,ExposureBarrier
    from drone_scan_head import station,Raster
    from drone_five_projector import Projector
    from scatter_raster import exposure_step
    from drone_dock_survey import cast
    from drone_reader_card import DOCK,selection
    from drone_thruster_pack import _turn
    if not reader.controls["logic"] & DOCK or not 0<rpm or not 0<hz:
        raise ValueError("A docked receiver and positive rates are required")
    projector = Projector(card_mm=50,focus_mm=5.5,cased=True,exit_mm=4.8)
    parked = selection("open","open","clear",round(projector.focus_mm*1000))
    timing = Raster(station(projector),
                    clock="camera",camera_s=1./hz)
    if timing.clock!="camera":
        raise ValueError("No receiver sync connection")
    timing.coordinator.scene_provider.current_scene.camera_light_burst.stages = 1
    # Hold an actual calibrated mirror pose. Divide out the raster's original
    # per-site exposure weight for this one-site, full-frame shutter.
    good = (cal["throughput"]>0).all(axis=0)
    norm = np.linalg.norm(cal["angle_deg"],axis=-1)
    i,j = np.unravel_index(np.argmin(np.where(good,norm,np.inf)),norm.shape)
    angle = cal["angle_deg"][i,j]
    if not good[i,j] or np.any(abs(angle)>timing.mirrors[0]["axes_deg"]):
        raise ValueError("Cannot dock at this aperture")
    origin,ray = cal["exit_m"][:,i,j],cal["direction"][:,i,j]
    transmission = cal["throughput"][:,i,j]*cal["slice_id"].size
    # Every branch follows the same copper when its gate stays unchanged.
    # Re-use the unchanged settled operating point, never a fabricated range.
    loads = {}
    t,phases,origins,dirs,power,events,launch = [],[],[],[],[],[],[]
    for _ in range(1+int(span_deg*hz/(6.*rpm))):
        frame = exposure_step(timing.coordinator,clock="camera",sync=timing.sync).exposure_frame
        s, = frame.slices
        barrier = ExposureBarrier(CameraTimeline.from_exposure_frame(frame))
        timing.barriers.append(barrier)
        shaft = -span_deg/2 + s.t0*6.*rpm
        command = reader.pulse(frame,s,shaft,feedback=(parked,parked))
        mask = command["laser_a"],command["laser_b"]
        if mask not in loads:
            loads[mask] = reader.supply(table,command,[setting]*5)
        emitted = np.array(loads[mask]["emitted_w"])*transmission
        barrier.record_emission_work_dispatched(s.slice_id,int((emitted>0).sum()))
        rotation = _turn(Y,shaft)
        oo,dd = [],[]
        for eye,x in zip(("a","b"),(-EYE_M,EYE_M)):
            basis = _pose(0.,command["pan_"+eye])[1]@IN_SOCKET
            oo.append((origin@basis.T+[x,HEIGHT,RADIUS])@rotation.T)
            dd.append(ray@basis.T@rotation.T)
        origins.append(oo)
        dirs.append(dd)
        power.append(emitted)
        launch.append(loads[mask]["emitted_w"])
        events.append((s.frame_id,s.causality_id,command["dwell"]))
        phases.append(shaft)
        t.append(s.t0)
        timing.coordinator.finish_frame()
    o,d,power = map(np.array,(origins,dirs,power))
    r,h = cast(worker,o,d,power>0)
    timing.materialized()
    timing.finish()
    z = np.where(h>=0,o[...,2]+r*d[...,2]-RADIUS,np.nan)
    return dict(time_s=t,encoder_deg=phases,event=events,launch_w=launch,origin_m=o,direction=d,exit_w=power,
                range_m=r,standoff_m=z,mirror_deg=angle,clock=timing.clock,
                dt_s=timing.coordinator.scene_time_s,loads=list(loads.values()))


def edge_stereo(data,band=1):
    """Triangulate the vertical edges in order, with no target locations or hit IDs.

    Use only the jumps to match azimuths. Each edge is bracketed by its two
    nearest beams. Reject ambiguous ordering and negative intersections.
    """
    rays = []
    for eye in range(2):
        r = data["range_m"][:,eye,band]
        steps = np.diff(r)
        idx = np.flatnonzero(abs(steps)>.25)
        sign = np.sign(steps[idx])
        if len(idx)!=4 or not np.array_equal(sign,[-1,1,-1,1]):
            return []
        rays.append([(v[idx]+v[idx+1])[:,[0,2]]/2
                     for v in (data["origin_m"][:,eye,band],data["direction"][:,eye,band])])
    (a,u),(b,v) = rays
    result = []
    for x,y,d,e in zip(a,b,u,v,strict=True):
        m = np.column_stack((d,-e))
        if abs(np.linalg.det(m))<1.e-10:
            return []
        t,s = np.linalg.solve(m,y-x)
        if min(t,s)<=0:
            return []
        result.append(float((x+t*d)[1]-RADIUS))
    return result


def pose_set(data,label):
    """Export each pulse in the stationary shaft frame, plus the local optical pose."""
    from light_table_parts import kit
    records = []
    for i,t in enumerate(data["time_s"]):
        eyes = []
        for k in range(2):
            r = data["range_m"][i,k]
            valid = (data["exit_w"][i,k]>0)&np.isfinite(data["standoff_m"][i,k])
            positions = data["origin_m"][i,k]+r[:,None]*data["direction"][i,k]
            eyes.append(dict(drive=(np.array(data["launch_w"][i][k])/kit("cps_power_w")).tolist(),
                       origin_m=data["origin_m"][i,k].tolist(),
                       hit_m=[xyz.tolist() if ok else None for ok,xyz in zip(valid,positions,strict=True)]))
        records.append(dict(t_s=float(t),shaft_deg=float(data["encoder_deg"][i]),
                       pulse=int(data["event"][i][1]),mirror_deg=list(data["mirror_deg"]),eyes=eyes))
    return dict(label=label,poses=records,settings=dict(field="scanner",scanner=True,finder=True,
        cased=True,protected=True,wheels=["open","open"],range_mm=50,focus_trim_um=0.,
        aim_y=0.,aim_z=0.,vertex=5.,exit_mm=4.8),edge_depths_m=edge_stereo(data))

