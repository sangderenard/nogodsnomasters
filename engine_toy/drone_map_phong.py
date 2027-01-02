"""Studio Phong photographs of the measured map. Append private sensor materials.

The camera's R,G,B line responses are the diffuse colour, in that order.
UV and NIR stay in the material record. No classification or palette reduction.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shutil
import numpy as np


def sensor_asset(survey, assets, field="response", gain=1.):
    waves = survey["bands_nm"]
    slots = [int(np.flatnonzero(waves==w).item()) for w in (632.8,532.,450.)]
    readings = survey[field]
    vertices = survey["points_m"][survey["triangles"]]
    if any(a.dtype!=np.float64 for a in (waves,readings,vertices)):
        raise TypeError("Keep sensor values and the reconstructed mesh in binary64")
    valid = np.isfinite(readings).all(1)
    # Use exact identity, including nonvisible bands. Never approximate two readings
    # as the same colour. Unknown material still has geometry in the survey file.
    material, ids = np.unique(readings[valid],axis=0,return_inverse=True)
    colour = material[:,slots]*gain
    ids = ids.ravel()
    np.testing.assert_array_equal(colour[ids],readings[valid][:,slots]*gain)
    tables = assets["materials"]
    ref = assets["material_index"]["reference_gray18_matte"]
    start = tables["pbr"]["records"]
    labels = [f"sensor_{start+i}" for i in range(len(material))]
    for i,label in enumerate(labels):
        assets["material_index"][label] = start+i
    for key,table in tables.items():
        stride = table["floats_per_record"]
        # The reference supplies only unmeasured finish parameters (plain diffuse).
        # Each named row has its own full-precision base colour.
        rows = np.tile(np.asarray(table["data"][ref*stride:(ref+1)*stride],np.float64),(len(colour),1))
        if key=="pbr":
            rows[:,:3] = colour
            rows[:,12:16] = 0.  # no inherited fitted spectral curve
            pbr = rows.ravel().tolist()
        if key=="phong":
            rows[:,4:7] = colour
        table["data"].extend(rows.ravel().tolist())
        table["records"] += len(rows)
    mesh = vertices[valid]
    def box(v):
        a = v.reshape(-1,3)
        return dict(min=a.min(0).tolist(),max=a.max(0).tolist())
    frame = dict(obj_bounds_m=box(mesh),bounds_m=box(vertices))
    geo = dict(vertices=mesh.ravel().tolist(),material_names=labels,material_ids=ids.tolist(),pbr=pbr)
    digest = hashlib.sha256(json.dumps(geo,separators=(",",":")).encode()).hexdigest()
    asset = dict(name="measured-surfaces",digest=digest,source_sha256=digest,geometry=geo)
    record = dict(bands_nm=waves,spectral_response=material,rgb=colour,face_id=np.flatnonzero(valid),
                  material_id=ids,studio_first_row=start,gain=gain)
    return asset,frame,record


def render(host, stage, settings, meta, prepared, view, eye, target, fov, exposure):
    asset,frame,record = prepared
    width = 6.
    settings["scene"] = dict(placement="replace",material_mode="studio-catalogue",
                             width=width,source_asset=asset["digest"],frame=frame)
    lo,hi = (np.array(frame["bounds_m"][k]) for k in ("min","max"))
    reference = (lo+hi)/2
    reference[1] = lo[1]
    scale = meta["unitM"]*width/(hi[0]-lo[0])
    base = np.array(meta["objectCenter"])+[0,meta["replaceY"]*meta["unitM"],0]
    def place(v):
        return (base+scale*(np.array(v)-reference)).tolist()
    focus = scale*float(np.linalg.norm(np.subtract(eye,target)))
    focal = 12/np.tan(np.radians(fov/2))
    settings["camera"] = dict(eye_m=place(eye),target_m=place(target),fov_degrees=fov,
        aperture_radius_m=focal/22000,focus_distance_m=focus,
        photographic=dict(lens="custom",focal_mm=focal,f_number=11,focus_mm=1000*focus,back=dict(key="full_frame")))
    request = dict(schema="turing.studio-agent-request.v1",operation="phong",settings=settings,
        objAssets=[asset],phong=dict(width=1440,height=1000,reference_lights=True,exposure_stops=exposure))
    photo = host.render(request)
    (stage/(view+"-phong.png")).write_bytes(base64.b64decode(photo["blob"]))
    print(view,len(record["face_id"]),"triangles",len(record["rgb"]),"sensor materials",flush=True)


def main():
    from meowdoku.studio_phong import StudioPhongSettingsHost
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",type=Path)
    parser.add_argument("turing",type=Path)
    parser.add_argument("defaults",type=Path)
    parser.add_argument("--chrome",required=True)
    args = parser.parse_args()
    stage = args.stage
    source = args.turing/"build/meowdoku/web"
    assets = json.loads((source/"assets.json").read_bytes())
    settings = json.loads((stage/"product-request.json").read_bytes())["settings"]
    meta = json.loads((stage/"stage.json").read_bytes())
    if settings["scene"]["source_asset"]!=meta["shot"]:
        raise ValueError("Mismatched product shot")
    jobs = {}
    for mesh in ("coarse","nine","integrated"):
        with np.load(stage/(mesh+".npz"),allow_pickle=False) as survey:
            jobs[mesh] = sensor_asset(survey,assets)
            if mesh=="integrated":
                # Alternate direct detector view, one common exposure factor for
                # every channel and triangle. No correction for range or tilt.
                jobs["receiver"] = sensor_asset(survey,assets,"return_fraction",
                                                1./np.nanmax(survey["return_fraction"][:,:3]))
    runtime = stage/"sensor-studio"
    (runtime/"shaders").mkdir(parents=True,exist_ok=True)
    for shader in ("base_material.webgl.studio.vert.glsl","base_material.webgl.shadow.frag.glsl"):
        shutil.copyfile(source/"shaders"/shader,runtime/"shaders"/shader)
    private = runtime/"assets.json"
    private.write_text(json.dumps(assets,allow_nan=False,separators=(",",":")),encoding="utf-8")
    # Validate exact numeric round trip through the same asset given to the host.
    pbr = np.array(json.loads(private.read_bytes())["materials"]["pbr"]["data"]).reshape(-1,16)
    for key,(_,_,record) in jobs.items():
        first = record["studio_first_row"]
        np.testing.assert_array_equal(pbr[first:first+len(record["rgb"]),:3],record["rgb"])
        np.savez_compressed(stage/(key+"-materials.npz"),**record)
    host = StudioPhongSettingsHost(chrome=args.chrome,assets=str(private),defaults=str(args.defaults.resolve()),
        timeout=180,modules=str(args.turing/"examples/meowdoku/web"))
    try:
        for mesh in ("integrated","coarse","nine","receiver"):
            for label,eye,target,fov,exposure in (
                ("survey",[13,19,19],[0,.5,0],37,.45),("forward",[0,0,0],[0,.9,8],65,1.65)):
                render(host,stage,settings,meta,jobs[mesh],mesh+"-"+label,eye,target,fov,
                       exposure+((6.0 if label=="forward" else 4.6) if mesh=="receiver" else 0.))
    finally:
        host.close()


if __name__=="__main__":
    main()

