"""Run one offline Dark Studio instrument exposure, with a fresh photo-server disk.

This is a bench entry point. It owns a temporary GL context, never a Nodus
instance or a graph clock. Put Spectral, Turing, Electrofluid and Meowdoku on
the usual lab import path and supply the directory for this experiment.
"""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import time

import numpy as np

import dark_photo_server as photo
import drone_scan
import pcb
import scatter_fiber as fiber
import scatter_mirror as mirror
from scatter_return import receive


def measure_batch(worker, rays):
    """Offline optical bench only. Await this batch's GPU fence."""
    if not worker.submit(rays):
        raise RuntimeError("Scanner is busy")
    deadline = time.monotonic()+30.
    while time.monotonic()<deadline:
        measured = worker.poll()
        if measured is not None:
            return measured
        time.sleep(.001)
    raise TimeoutError("The GPU fence did not signal")


def expose(document,worker,bvh_builder,output,settings,*,wave=False,scan=None):
    """Run the electrical, T1, optional facet T4, and return measurements in bench order."""
    from scatter_vectors import VectorDispenser
    from studio_materials import transport_row


    drive = mirror.solve_drive(document,settings)
    incident,wavelengths,gains = mirror.illumination(document)
    # Survey at unit launch, including the sectors currently switched off.
    if scan is None:
        triangles,nodes = mirror.faces(document)
        worker.upload(drone_scan.scene_buffers(triangles,bvh_builder))
        calibration = mirror.calibrate(incident,wavelengths,measure_batch(worker,incident),nodes)
    else:
        if wave:
            raise ValueError("The mosaic T4 bake does not describe a moving scan mirror")
        calibration = scan.reflect(document,incident,wavelengths)
    calibration.write(output/"geometry.npz")
    native = VectorDispenser(calibration.origins,calibration.directions,output/"vectors")
    posed = native.emit(np.eye(3),np.zeros(3))
    card = mirror.card_geometry(document)
    target, = (n for n in document["nodes"] if n.get("placement")=="sensor_card" and "sensor" in n)
    worker.upload(drone_scan.scene_buffers(card,bvh_builder))
    seen = measure_batch(worker,calibration.intents(posed,gains))
    points = posed[...,:3]+posed[...,3:]*seen.range_m[...,None]
    material = transport_row(target["material"])
    if "aux_lasers" in document:
        # The bench's neutral reference card is a design standard across all five
        # bands. Never use visible RGB upsampling to invent UV/NIR measurements.
        if target["material"]!="card-stock" or len(set(material["albedo"]))!=1:
            raise ValueError("Fit the neutral reference card before a spectral registration")
        response = np.where(seen.valid,material["albedo"][0],np.nan)
    else:
        response = mirror.response(calibration,seen,[material]*len(card))
    if wave:
        from scatter_facet import bake, wave_landings
        table = bake(nodes[len(nodes)//2],wavelengths,document["card_distance_m"])
        table.write(output/"facet.npz")
        points = wave_landings(document,calibration,nodes,points,table)
    if scan is not None:
        scan.materialized()
        response = np.where(scan.integrating,response,0.)
    exposure = receive(document,calibration,points,gains,response)
    if scan is not None:
        scan.finish()
    np.savez_compressed(output/"measurements.npz",points=points,gains=gains,rho=response,**vars(exposure))
    return exposure,drive


def deliver(document,exposure,sequence,previous=None):
    """Exercise the two placed chip entries through the fitted PCB plan on the offline bench."""
    bench = fiber.installed(document)
    fifos = pcb.plan(bench).fifos
    if not fifos:
        return None
    fifo, = fifos
    sender,source,_ = pcb._connector(bench,fifo.writer)
    server,destination,_ = pcb._connector(bench,fifo.reader)
    values = pcb.unpack(fiber.packet(exposure,sequence),fifo.signal.element)
    fields = pcb.tick(sender,{},{"readout.exposure":values},{})
    chip,pin = destination.pin.split(".")
    result = pcb.run_python_chip(server.chips()[chip],
        {pin:fields[source.pin],"published":previous or bytes(fiber.STATUS.stride)})
    return json.loads(bytes(result["published"]).rstrip(b"\0"))


def main():
    import pygame
    from demo_pluck_gl import _build_gpu_bvh
    from camera_designer import volume_march

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path,help="new directory for the measurements and private photo disk")
    parser.add_argument("--mm",type=int,default=280)
    parser.add_argument("--capped",action="store_true")
    parser.add_argument("--unplugged",action="store_true")
    parser.add_argument("--wave",action="store_true")
    parser.add_argument("--drive",nargs=3,type=float,default=(1.,1.,1.),metavar=("GREEN","RED","CYAN"))
    args = parser.parse_args()
    if not all(0<=d<=1 for d in args.drive):
        parser.error("pot settings must be in [0,1]")
    doc = mirror.dark_lab(distance=args.mm*.001,capped=args.capped,
                          photo_server=True,plugged=not args.unplugged).build_graph()
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    root = Path(volume_march.__file__).resolve().parents[1]
    pygame.display.init()
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        scene = drone_scan.scene_buffers(mirror.faces(doc)[0],_build_gpu_bvh)
        with closing(drone_scan.T1Scanner(root,scene)) as worker:
            exposure,drive = expose(doc,worker,_build_gpu_bvh,out,dict(enumerate(args.drive)),wave=args.wave)
    finally:
        pygame.display.quit()
    disk = out/"server"
    os.environ["DARK_PHOTO_DISK"] = str(disk)
    record = deliver(doc,exposure,1)
    if record is not None:
        (disk/"orders").mkdir()
        order = photo.submit(disk,{"raster":record["raster"]})
        photo.work(disk)
        result = photo.read_orders(disk)[order]
        if result["state"]!="done":
            raise RuntimeError(result)
        record.update(picture=result["picture"])
    report = dict(drive=drive,card_mm=args.mm,capped=args.capped,facet_wave=args.wave,
                  received_w=exposure.watts.sum((1,2)).tolist(),paths=exposure.samples.sum((1,2)).tolist(),
                  server=record)
    (out/"reading.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report))


if __name__=="__main__":
    main()
