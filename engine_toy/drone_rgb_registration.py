"""One stock-pen input, one S1 reticle, three sequential visible exposures."""
import argparse
from contextlib import ExitStack, closing
import json
from pathlib import Path

import numpy as np

from connector_bin import _box, _lathe
from drone_coincidence import PITCH, DOT_RADIUS_MM, scrim
from drone_optical_pod import MM, SKIN, circle, housing_plate
from light_table_parts import _machine, _port, kit, plano_convex
from scatter_cluster import X, Y, Z, _seat


LENGTH_M = .012
RADIUS_M = .5 * kit("cps_housing_d")
INPUT_OFFSET_M = .015
TARGET_M = np.array([0., 0., .29430])
FOCAL_M = .0075
OBJECTIVE_DIAMETER_M = .003
STOP_RADIUS_M = .00130
WINDOW_Z_M = LENGTH_M - .35 * MM


def placement(range_mm=150.):
    """Pen-face datum and optical basis for the common source position."""
    distance = LENGTH_M + _range_m(range_mm)
    forward_z = np.sqrt(distance**2 - INPUT_OFFSET_M**2)
    origin = TARGET_M + INPUT_OFFSET_M * X - forward_z * Z
    axis = (TARGET_M - origin) / distance
    return origin, np.column_stack((np.cross(Y, axis), Y, axis))


def _range_m(range_mm):
    distance = float(range_mm) * MM
    if not np.isfinite(distance) or distance <= FOCAL_M + INPUT_OFFSET_M:
        raise ValueError("Expected a work-surface range clear of the entrance aperture")
    return distance


def projector(range_mm=150., *, mask="qr"):
    """Physical attachment with its seat at z=0 and front face at z=12 mm."""
    from camera_designer import volume_march as vm
    from camera_designer.light_bake_export import _sag
    from drone_optical_loadout import wavelength

    if mask not in ("qr","dot"):
        raise ValueError("Fit an S1 or round-stop plate")
    work = _range_m(range_mm)
    machine = _machine("common-rgb-"+mask, "Common RGB projector", "One keyed plate for three indexed pens")
    # Use the actual green line to select a single fixed objective. Red and
    # blue use this same geometry and their own Sellmeier index in the trace.
    glass = vm.glass("N-BK7")
    n = float(glass.index(np.array([wavelength(1)]))[0])
    spec = plano_convex(FOCAL_M, OBJECTIVE_DIAMETER_M, n, edge_thickness_m=.32*MM, aspheric=True)
    thickness = spec["center_thickness_m"]
    conjugate = FOCAL_M + FOCAL_M**2 / (work + LENGTH_M - WINDOW_Z_M + thickness/n - FOCAL_M)
    mask_z = WINDOW_Z_M - thickness - conjugate
    if not .1*MM < mask_z < WINDOW_Z_M:
        raise ValueError("The selected conjugate does not fit the common sleeve")
    latch = _seat(machine, _lathe("rgb.sleeve", np.zeros(3), Z,
                  [(0., 2.1*MM), (0., RADIUS_M), (.6*MM, RADIUS_M), (.9*MM, 4.9*MM),
                   (LENGTH_M, 4.9*MM), (LENGTH_M, 2.1*MM), (0., 2.1*MM)],
                  SKIN, role="rgb-projector-sleeve", segments=96, channel_count=3, symbol="S1" if mask=="qr" else "dot",
                  work_range_m=work, body_length_m=LENGTH_M, outside_radius_m=RADIUS_M))
    _port(latch, "seat", "structural-mount", (0., 0., 0.), -Z, RADIUS_M,
          role="projector-pen-seat")
    _port(latch, "axis_in", "optical-aperture", (0., 0., 0.), -Z, 2.1*MM, mating=False, role="beam-back")
    _port(latch, "axis_out", "optical-aperture", (0., 0., LENGTH_M), Z, STOP_RADIUS_M,
          mating=False, role="beam-front")

    bits = scrim()
    half = .5 * len(bits) * PITCH
    square = np.array([x*half*X + y*half*Y for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))])
    # Service exchange of the entire plate. The 2.45 mm moving slide of
    # the opposed projector pair would strike this sleeve at full travel.
    hole=square if mask=="qr" else circle(X,Y,DOT_RADIUS_MM,72)
    gate = housing_plate(machine, "rgb.scrim", mask_z/MM*Z, circle(X,Y,2.1),
                         [hole], .040, SKIN, "rgb-scrim", latch)
    gate.attributes.update(selected=mask,service_removable=True)
    if mask=="qr":
        gate.attributes.update(symbol="S1", module_m=PITCH*MM, clear_width_m=2*half*MM)
    else:
        gate.attributes.update(dot_radius_m=DOT_RADIUS_MM*MM)
    for i, row in enumerate(bits[::-1, ::-1] if mask=="qr" else ()):
        runs = np.flatnonzero(np.diff(np.r_[False, row, False].astype(int)))
        for a,b in runs.reshape(-1, 2):
            at = mask_z*Z + ((.5*(a+b)*PITCH-half)*X + ((i+.5)*PITCH-half)*Y)*MM
            _seat(machine, _box(f"rgb.mask{i}_{a}", at, MM*np.array([.5*(b-a)*PITCH, .5*PITCH, .001]),
                               np.eye(3), "blackened_steel", role="reticle-print"), gate)
    _seat(machine, _box("rgb.scrim-glass", (mask_z-.031*MM)*Z, MM*np.array([half,half,.03]),
                        np.eye(3), "N-BK7", role="scrim-substrate"), gate)
    radius = np.linspace(OBJECTIVE_DIAMETER_M/2, 0., 97)
    profile = [(-thickness, 0.), (-thickness, radius[0]),
               *zip(_sag(-spec["radius_of_curvature_m"],spec["conic_constant"],radius), radius)]
    vertex = (WINDOW_Z_M-thickness)*Z
    _seat(machine, _lathe("rgb.objective", vertex, -Z, profile, "N-BK7", segments=192,
                         role="rgb-objective", optic=dict(spec, vertex_m=vertex.tolist(), axis=(-Z).tolist())), latch)
    _seat(machine, _lathe("rgb.aperture", WINDOW_Z_M*Z, Z,
                          [(0., STOP_RADIUS_M), (0., 2.1*MM), (.35*MM, 2.1*MM),
                           (.35*MM, STOP_RADIUS_M), (0., STOP_RADIUS_M)], "blackened_steel", segments=96,
                          role="rgb-aperture", aperture_m=STOP_RADIUS_M), latch)
    return machine


def _optical_bodies(stack, unit):
    from camera_designer import volume_march as vm
    from vehicle_mesh import _node_solid_geometry

    nodes = unit.build_graph()["nodes"]
    mesh = lambda part: _node_solid_geometry(part)[0].reshape(-1,3,3)
    def body(role):
        node, = (p for p in nodes if p["part_role"] == role)
        return stack.enter_context(closing(vm.Body(mesh(node))))
    stops = [p for p in nodes if p["part_role"] in ("rgb-scrim", "reticle-print")]
    ink = stack.enter_context(closing(vm.Body(np.concatenate([mesh(p) for p in stops]), closed=False)))
    return ink, body("scrim-substrate"), body("rgb-objective")


def _direct(solid, origin, direction, wavelength, seed):
    from camera_designer import volume_march as vm
    result = vm.march(solid, vm.glass("N-BK7"), origin, direction,
                      np.full(len(origin), wavelength), seed=seed)
    take = ((result["ending"] == vm.LEFT) & (result["entries"] == 1)
            & (result["faces"] == 2) & (result["direction"][:,2] > 0.))
    return result["position_m"][take], result["direction"][take], result["power"][take], take


def capture(range_mm=150., *, side=160, mask="qr"):
    """Measure the three pen shots through the same native optical geometry.

    The returned film records relative fluence incident on the work surface.
    It is a geometric, first-flight exposure. Diffraction, card reflection,
    camera sampling and decoder stages lie beyond this surface.
    """
    from drone_laser_wheel import module
    from light_table_scene import Placement, compose
    from scatter_mirror import illumination

    if type(side) is not int or side < 8:
        raise ValueError("Use at least eight samples per source axis")
    unit = projector(range_mm,mask=mask)
    place, basis = placement(range_mm)
    offset = -.5*kit("cps_housing_d")*Y - .5*kit("cps_housing_length")*Z
    with ExitStack() as stack:
        ink, substrate, lens = _optical_bodies(stack, unit)
        for k, color in enumerate(("red", "green", "blue")):
            pen, emitter = module(k)
            emitter["gain"] = 1.
            page = compose([Placement("active-pen", pen, tuple(offset))])
            page.update(programmed_lasers={0:"active-pen"}, calibration_origin_m=np.zeros(3))
            signal, waves, _ = illumination(page, side=side)
            rays = signal.reshape(side**2, -1).astype(float)
            origin, direction = rays[:,:3], rays[:,3:6]
            wave = float(waves[0])
            opaque, _ = ink.nearest(origin, direction)
            clear = opaque < 0
            p, d, weight, _ = _direct(substrate, origin[clear], direction[clear], wave, 551)
            p, d, transmission, take = _direct(lens, p, d, wave, 552)
            weight = weight[take] * transmission
            take = np.abs(p[:,2] - WINDOW_Z_M) < 2.e-7
            at_front = p[:,:2] + ((LENGTH_M-p[:,2])/d[:,2])[:,None]*d[:,:2]
            take &= (np.linalg.norm(p[:,:2],axis=1) <= STOP_RADIUS_M)
            take &= (np.linalg.norm(at_front,axis=1) <= STOP_RADIUS_M)
            p, d, weight = p[take] @ basis.T + place, d[take] @ basis.T, weight[take]
            t = (TARGET_M[2]-p[:,2])/d[:,2]
            valid = (t > 0.) & (weight > 0.)
            if not valid.any():
                raise ValueError(f"The common QR train transmitted no {color} light to the work plane")
            landed = (p + t[:,None]*d)[valid,:2]
            yield dict(color=color, wavelength_nm=wave*1.e9, launched=len(rays), clear_print=int(clear.sum()),
                       hits_m=landed, exit_m=p[valid], fraction=weight[valid]/len(rays))


def films(packets, *, side=112, half_m=.020):
    """Bin only measured work-plane arrivals into a shared coordinate frame."""
    bounds = [(-half_m, half_m)]*2
    return np.stack([np.histogram2d(-p["hits_m"][:,1], p["hits_m"][:,0], bins=side,
                                   range=bounds, weights=p["fraction"])[0] for p in packets])


def main():
    from PIL import Image
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--range-mm", type=float, default=150.)
    parser.add_argument("--samples", type=int, default=192, help="samples per source axis")
    args = parser.parse_args()
    packets = list(capture(args.range_mm, side=args.samples))
    raw = films(packets)
    recent = raw.reshape(3, -1)
    registration = np.corrcoef(recent).tolist()
    args.output.mkdir(parents=True, exist_ok=True)
    np.save(args.output / "rgb-film.npy", raw)
    for packet, frame in zip(packets, raw, strict=True):
        # Display normalization only. The uncompensated fluence stays in NPY.
        level = np.percentile(frame[frame>0], 98.) if frame.any() else 1.
        Image.fromarray((np.clip(frame/level,0.,1.)*255).astype(np.uint8)).save(args.output / f"{packet['color']}.png")
    rgb = np.zeros((*raw.shape[1:], 3))
    for k, frame in enumerate(raw):
        level = np.percentile(frame[frame>0.], 98.) if frame.any() else 1.
        rgb[:,:,k] = np.clip(frame/level,0.,1.)
    Image.fromarray((255*rgb).astype(np.uint8)).save(args.output / "rgb-qr.png")
    report = []
    for packet in packets:
        at = packet["hits_m"]
        w = packet["fraction"]
        report.append(dict(color=packet["color"], wavelength_nm=packet["wavelength_nm"],
                           launched=packet["launched"], through_print=packet["clear_print"],
                           work_samples=len(at), relative_fluence=float(w.sum()),
                           centroid_mm=(1000*np.average(at,axis=0,weights=w)).tolist(),
                           footprint_mm=(1000*np.ptp(at,axis=0)).tolist()))
    origin, frame = placement(args.range_mm)
    (args.output/"rgb-qr.json").write_text(json.dumps(dict(range_mm=args.range_mm, pen_face_m=origin.tolist(),
        axis=frame[:,2].tolist(), target_m=TARGET_M.tolist(), films=report, raw_pixel_correlation=registration),indent=2))


if __name__ == "__main__":
    main()
