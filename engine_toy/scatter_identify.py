"""Identify a scanned sample using only five reference-normalized optical returns.

Keep the simulated apparatus, identification and blind evaluation separate.
The registration and test sets never share coupon photon draws.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from scatter_spectrum import bake_coupon


def identify(library, response):
    """Nearest mean five-band response. No coordinates, names or class priors."""
    if (library.ndim!=3 or library.shape[-1]!=5 or not library.shape[1] or response.shape[-1]!=5 or
            not np.isfinite(response).all() or not np.isfinite(library).all()):
        raise ValueError("Each signature needs five valid responses")
    distance = np.linalg.norm(response[...,None,:]-np.mean(library,axis=1),axis=-1)
    return np.argmin(distance,axis=-1)


def blind_test(train,held):
    """Rows are true material, columns are predictions. Confidence is held-out precision."""
    from scipy.stats import binomtest
    # The classifier sees a shuffled batch, with no grouping by sample.
    n,repeats,_ = held.shape
    shuffled = np.random.default_rng(913).permutation(n*repeats)
    predictions = identify(train,held.reshape(-1,5)[shuffled])
    result = np.empty_like(predictions)
    result[shuffled] = predictions
    matrix = np.zeros((n,n),int)
    np.add.at(matrix,(np.repeat(np.arange(n),repeats),result),1)
    stats = []
    for i,row in enumerate(matrix):
        k,m = int(row[i]),int(matrix[:,i].sum())
        ci = binomtest(k,m).proportion_ci(method="wilson") if m else None
        stats.append(dict(correct=k,called=m,precision=k/m if m else None,recall=k/repeats,
                          interval95=[ci.low,ci.high] if m else None))
    return matrix,stats,result.reshape(n,repeats)


def reference(folder):
    """Replay the detector with a packet tap before the final detector-pixel reduction."""
    from scatter_mirror import Calibration,dark_lab
    from scatter_return import receive
    focus = json.loads((folder/"focus.json").read_text())
    recipe = json.loads((folder/"reading.json").read_text())
    cal = Calibration.read(folder/"geometry.npz")
    with np.load(folder/"timing.npz") as timing:
        if not recipe["clock"]["complete"] or timing["emission_s"].shape!=(5,1024):
            raise ValueError("Use a completed five-colour time raster")
    doc = dark_lab(five=True,raster=True,aperture_m=recipe.get("pupil_radius_m",.0042),
                   image_distance_m=focus["singlet"]["plane_mm"]*.001).build_graph()
    with np.load(folder/"measurements.npz") as m:
        watts = np.zeros_like(cal.fraction)
        back = np.zeros_like(cal.directions)
        replay = receive(doc,cal,m["points"],m["gains"],m["rho"],packet_w=watts,return_dir=back)
        xy = m["points"][...,:2].copy()
        np.testing.assert_array_equal(replay.watts,m["watts"])
        np.testing.assert_allclose(watts.sum((1,2)),replay.watts.sum((1,2)),rtol=1e-12,atol=0)
    if (watts.sum((1,2))<=0).any():
        raise ValueError("Missing white return")
    # Dead sites carry no weight. Keep them in position to preserve the packet order.
    inactive = watts<=0
    xy[inactive] = 0.
    cal.directions[inactive] = (0.,0.,1.)
    back[inactive] = (0.,0.,-1.)
    return cal.wavelengths,watts,tuple(p.reshape(len(watts),-1,p.shape[-1]) for p in (xy,cal.directions,back))


def scans(wavelengths,white,paths,material,repeats,seed):
    """Re-use the calibrated optical path. Send fresh packets through the coupon in each direction."""
    readings = []
    for start in range(0,repeats,16):
        n = min(16,repeats-start)
        passes = bake_coupon(wavelengths,material=material,rays=n*1024,seed=seed+10*start,
                             packet_samples=True,paths=paths)
        result = passes.prod(0).reshape(5,n,32,32).transpose(1,0,2,3)*white
        readings.append(result)
    raw = np.concatenate(readings)
    # Reverse the alternating sweeps only for display. No filling dead sites.
    image = raw.copy()
    image[:,:,::2] = raw[:,:,::2,::-1]
    return raw.sum((2,3))/white.sum((1,2)),image


def run(folder,out):
    labels = ["FUSED-SILICA","N-BK7","SF5","opal_glass"]
    wavelengths,white,paths = reference(folder)
    out.mkdir(parents=True,exist_ok=False)
    train,held,images = [],[],[]
    for k,label in enumerate(labels):
        print("Scanning",label,flush=True)
        calibration,_ = scans(wavelengths,white,paths,label,24,10000+1000*k)
        test,frames = scans(wavelengths,white,paths,label,64,50000+1000*k)
        train.append(calibration)
        held.append(test)
        images.append(frames)
    train,held = np.array(train),np.array(held)
    matrix,stats,predictions = blind_test(train,held)
    np.savez_compressed(out/"scans.npz",wavelengths_m=wavelengths,white=white,train=train,held=held,
                        watts=images,predictions=predictions,labels=labels)
    result = dict(materials=labels,reference_scans=24,held_out_scans=64,confusion=matrix.tolist(),
                  scores=stats,overall=float(np.trace(matrix)/matrix.sum()),reference=train.mean(1).tolist())
    (out/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print(result)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raster",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    run(args.raster,args.output)
