"""Dark Studio five-band coupon registration and optional timed raster."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path

import numpy as np

import dark_photo_server as photo
import drone_scan
from scatter_experiment import expose,deliver
from scatter_focus import focus_test
from scatter_mirror import dark_lab,faces,illumination,Calibration
from scatter_return import receive
from scatter_spectrum import bake_coupon,register


def registration(out,worker,bvh,doc,scan=None):
    white,drive = expose(doc,worker,bvh,out,dict.fromkeys(range(5),1.),wave=scan is None,scan=scan)
    calibration = Calibration.read(out/"geometry.npz")
    with np.load(out/"measurements.npz",allow_pickle=False) as m:
        points,gains,rho = m["points"],m["gains"],m["rho"]
    waves = calibration.wavelengths
    # Common random numbers for sample and white suppress pupil Monte Carlo noise.
    transmission = bake_coupon(waves)
    sample = receive(doc,calibration,points,gains,rho*transmission.prod(0)[:,None,None])
    dark = receive(doc,calibration,points,np.zeros_like(gains),rho)
    maps,curve = register(sample,white,dark)
    np.savez_compressed(out/"registration.npz",wavelengths_m=waves,passes=transmission,
                        white=white.watts,sample=sample.watts,dark=dark.watts,
                        response=maps,band_response=curve)
    disk = out/"server"
    os.environ["DARK_PHOTO_DISK"] = str(disk)
    record = deliver(doc,sample,1)
    (disk/"orders").mkdir()
    jobs = [photo.submit(disk,{"raster":record["raster"],"band":band}) for band in ["composite",*range(5)]]
    photo.work(disk)
    orders = photo.read_orders(disk)
    for job in jobs:
        if orders[job]["state"]!="done":
            raise RuntimeError(orders[job])
    centroid = np.array([np.average(p[w>0,:2],axis=0,weights=w[w>0])
                         for p,w in zip(points.reshape(5,-1,3),calibration.fraction.reshape(5,-1))
                         if w.sum()>0 and np.isfinite(p[w>0]).all()])
    def values(row):
        return [float(v) if np.isfinite(v) else None for v in row]
    result = dict(wavelengths_nm=(waves*1e9).tolist(),supply_w=drive["supply_w"],
        white_nw=(white.watts.sum((1,2))*1e9).tolist(),sample_nw=(sample.watts.sum((1,2))*1e9).tolist(),
        centroid_mm=(centroid*1000.).tolist(),response=values(curve),server=record,
        prints=[orders[job]["picture"] for job in jobs])
    if scan is not None:
        result["clock"] = scan.save(out)
    return result


def main():
    import pygame
    from camera_designer import volume_march
    from demo_pluck_gl import _build_gpu_bvh
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out",type=Path)
    ap.add_argument("--raster",action="store_true")
    ap.add_argument("--clock",choices=("camera","table"),default="camera")
    ap.add_argument("--table-ms",type=float,default=100.)
    ap.add_argument("--diameter-mm",type=float,default=8.4)
    args = ap.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    from decimal import Decimal
    radius = float(Decimal(str(args.diameter_mm))/2000)
    doc = dark_lab(five=True,photo_server=True,aperture_m=radius,raster=args.raster).build_graph()
    _,wave,_ = illumination(doc)
    test = {name:focus_test(wave,doc["card_distance_m"],doublet=doublet,radius_m=r)
            for name,doublet,r in (("singlet",False,radius),("stopped",False,radius/2),("doublet",True,radius))}
    (out/"focus.json").write_text(json.dumps(test,indent=2))
    doc = dark_lab(five=True,photo_server=True,aperture_m=radius,raster=args.raster,
                   image_distance_m=test["singlet"]["plane_mm"]*.001).build_graph()
    scan = None
    if args.raster:
        from scatter_raster import Raster
        scan = Raster(doc,clock=args.clock,table_s=args.table_ms*.001)
    root = Path(volume_march.__file__).resolve().parents[1]
    pygame.display.init()
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        from scatter_mirror import card_geometry
        scene = drone_scan.scene_buffers(card_geometry(doc),_build_gpu_bvh)
        with closing(drone_scan.T1Scanner(root,scene)) as worker:
            report = registration(out,worker,_build_gpu_bvh,doc,scan)
    finally:
        pygame.display.quit()
    (out/"reading.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print(json.dumps(report))


if __name__=="__main__":
    main()
