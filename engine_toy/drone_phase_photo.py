"""Macro perspective in the Dark Studio. Develop the measured paths as a haze film.

The chamber uses the same beam job, camera, depth raster, deposits, exposure
and development as the photo server. No tracer is run a second time to
invent paths for an optic the generic catalogue cannot yet dispatch.
"""
from dataclasses import replace
import json
from pathlib import Path
import numpy as np
from camera_designer.light_bake import LightBake
from camera_designer.beam_diagram import PerspectiveView
from camera_designer.light_bake_picture import exposures,drawn
from dark_studio_beams import table_beam_job, _studio_surface_row
from drone_interferometer import fixture, Design, WHEEL_HEAD, UM
from scatter_return import _mesh


def setup(out,*,section=True,opal=False,reducer=False,spec=Design(),product=False,spacing_m=None,design=None):
    """Couple the external, wired laser to the cartridge, in splitter-local coordinates."""
    from dark_studio_bench import dark_studio_bench_placements
    from drone_reducer import Reducer, GREEN
    if spacing_m is not None and not reducer:
        raise ValueError("Adjust axial separation on the sectioned receiver bench")
    if reducer and spacing_m is None:
        spacing_m = Reducer().spacing(GREEN)
    doc = fixture(spec,metrology=False,reducer_spacing_m=spacing_m,reducer_design=design)
    source = dict(doc,nodes=[n for n in doc["nodes"] if n["placement"] not in ("receiver","witness","post","reducer","lens_post")])
    source["edges"] = [e for e in doc["edges"] if not e["identity"].startswith(("receiver/","witness/","post/","reducer/","lens_post/"))]
    arrays,config,_ = table_beam_job(dark_studio_bench_placements()[0],source,{},broadband_lanes=3)
    fix = config["fixtures"]
    # The rest of the table is outside this macro view. Keep the actual
    # laser's front faces and materials in the job for source identity.
    verts = np.array(fix["vertices"]).reshape(-1,3,3)-doc["calibration_origin_m"]
    mat = np.array(fix["material_ids"])
    laser = np.isin(mat,[r["material"] for r in fix["emitter_profiles"]["records"]])
    mesh = [verts[laser]]
    ids = [mat[laser]]
    pbr = list(np.asarray(fix["pbr"]).reshape(-1,16))
    bodies,hidden,parts = [],[],[]
    objects = [(doc,n) for n in doc["nodes"] if n["placement"] in
               ("receiver","witness","post","reducer","lens_post")]
    if product:
        from drone_laser_wheel import optical_assembly
        if not reducer or section:
            raise ValueError("Fit the entire five-source assembly for a product view")
        # The powered emitting disc is already in the job. Register the rest of the
        # free assembly on its face. Leave the bench posts out of the product view.
        whole = optical_assembly(1,design=design,spec=spec,spacing_m=spacing_m).document
        green, = (n for n in whole["nodes"] if n.get("emitter",{}).get("coherence_id")==2)
        active, = (n["emitter"] for n in source["nodes"] if "emitter" in n)
        np.testing.assert_allclose(active["direction"],green["emitter"]["direction"],atol=1e-12)
        whole["calibration_origin_m"] = (np.asarray(green["emitter"]["face_center_m"])-
            (np.asarray(active["face_center_m"])-doc["calibration_origin_m"])).tolist()
        objects = [(whole,n) for n in whole["nodes"] if n is not green]
    for owner,n in objects:
        role = n["part_role"]
        if section and (role.endswith(("-cell","-collar")) or role=="reducer-barrel"):
            hidden.append(n["identity"])
            continue
        vertices = _mesh(owner,n)
        points = vertices.reshape(-1,3)
        parts.append(dict(id=n["identity"],role=role,material=n["material"],
                          min_m=points.min(0).tolist(),max_m=points.max(0).tolist()))
        if n["material"] in ("N-BK7","FUSED-SILICA"):
            bodies.append(dict(part=n["identity"],start=sum(map(len,mesh)),count=len(vertices),
                               medium=(dict(material="opal_glass") if opal and role=="sample-flat"
                                       else dict(glass=n["material"]))))
            material = _studio_surface_row("black_anodize")
        else:
            material = _studio_surface_row(n["material"])
        mesh.append(vertices)
        ids.append(np.full(len(vertices),len(pbr)))
        pbr.append(material)
    fix.update(vertices=np.vstack(mesh).ravel().tolist(),material_ids=np.concatenate(ids).tolist(),
               pbr=np.array(pbr).ravel().tolist(),volume_bodies=bodies)
    config["max_bounces"] = 16
    return LightBake.create(out,arrays,config,notes=dict(section=hidden,source="drone_phase_bench",
        parts=parts,spacing_m=spacing_m,plate_m=spec.plate,snoot_bore_m=spec.snoot_bore_m,
        sample="none" if product else ("opal_glass" if opal else "N-BK7"),product=product,
        purpose="macro development of captured flights",origin_m=doc["calibration_origin_m"]))


def run(out, *, name="chamber", width=1536, brightness=10., section=True):
    from PIL import Image
    measurement = json.loads((out/"reading.json").read_text())
    spec = replace(Design(),plate=measurement.get("plate_um",300.)*UM,
                   sample_step=measurement.get("step_m",Design().sample_step))
    if measurement["source"]!="laser_532nm_green":
        raise ValueError("The macro haze fixture uses the green laser")
    reducer = (out/"reducer.json").is_file()
    if reducer and "plate_um" not in measurement:
        raise ValueError("Repeat the capture to record its splitter thickness before developing this view")
    folder = out/(name+".lightbake")
    bake = LightBake(folder) if (folder/"bake.json").exists() else setup(
        folder,section=section,reducer=reducer,spec=spec)
    print("bake",bake.meta["sources"],bake.meta["lanes_um"],flush=True)
    paths = np.load(out/"rays.npz")
    wavelength = float(paths["wave_m"])
    lane, = np.flatnonzero(np.isclose(bake.meta["lanes_um"],wavelength*1e6))
    camera = PerspectiveView((-.006,.026,.009),(.00010,0.,-.00082),21.5,width,int(width*.84),up=(0.,0.,1.))
    name = f"face-{width}"
    bake.add_view(name,camera)
    power = paths["power"]
    kind = paths["kind"]
    # Stratify by individual straight flight (every cohort has the same
    # inclusion probability). The archived wattage arrays remain unthinned.
    rows = np.arange(1,len(power),32)
    one = np.ones(len(rows),dtype=int)
    rays = dict(start_m=paths["start_m"][rows],end_m=paths["end_m"][rows],
        power=power[rows]*32,lane=one*lane,source=one*0,hit_triangle=-one)
    film = dict(roots=int(np.count_nonzero(kind=="injection")))
    print("deposit",len(rows),flush=True)
    # Deposit small batches to bound the number of haze samples in memory.
    for i in range(0,len(rows),384):
        chunk = {k:v[i:i+384] for k,v in rays.items()}
        for key,index,light in bake.deposits(name,chunk):
            if key not in film:
                film[key] = np.zeros((camera.height,width),np.float32)
            np.add.at(film[key].ravel(),index,light)
    target = folder/"pictures"/name
    target.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(target/"haze.npz",**film)
    gains = exposures(bake,film,{bake.meta["sources"][0]:brightness})
    image = drawn(bake,name,film,gains,fill=.34,bloom=.21)
    Image.fromarray(image).save(target/"volumetric.png")
    (target/"exposure.json").write_text(json.dumps(dict(gains=gains,width=width,paths=len(power),
            one_in=32,source_wavelength_m=wavelength,view=name,section=section),indent=2))
    print(target,flush=True)


def accumulated(out, *, width=1120, history=32, count=48, budget=256, section=False, reducer=False, spec=Design()):
    """A fresh Dark Studio feed on the actual opal witness, including all bounce orders."""
    from camera_designer.light_window import LiveLight
    from PIL import Image
    folder = out/(f"{spec.plate*1e6:g}um-"+("reducer-" if reducer else "")+("scatter-section.lightbake" if section else "scatter.live.lightbake"))
    bake = LightBake(folder) if (folder/"bake.json").is_file() else setup(folder,section=section,opal=True,reducer=reducer,spec=spec)
    name = "over-"+str(width)
    bake.add_view(name,PerspectiveView((-.002,.029,.006),(.0001,0.,-.0006),19.,width,
                  int(.83*width),up=(0.,0.,1.)))
    live = LiveLight(bake,name,history=history,ray_budget=budget,gpu=False)
    try:
        for i in range(count):
            roots,rays = live.trace()
            live.window.add(rays,roots)
            if i%8==7:
                print("casts",i+1,flush=True)
        film = live.window.film()
    finally:
        live.close()
    path = folder/"pictures"
    path.mkdir(exist_ok=True)
    np.savez_compressed(path/"integrated.npz",**film)
    for gain in (.3,4.,64.):
        gains = exposures(bake,film,{bake.meta["sources"][0]:gain})
        image = drawn(bake,name,film,gains,fill=.18,bloom=.12)
        Image.fromarray(image).save(path/("cast-%g.png"%gain))
    (path/"feed.json").write_text(json.dumps(dict(history=history,bursts=count,budget=budget,view=name)))


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("--live",action="store_true",help="Accumulate green light on the opal witness")
    parser.add_argument("--section",action="store_true",help="Open the lens cells for the live view")
    parser.add_argument("--count",type=int,default=48)
    parser.add_argument("--plate-um",type=float,default=WHEEL_HEAD.plate/UM)
    args = parser.parse_args()
    if args.live:
        accumulated(args.out,spec=replace(WHEEL_HEAD,plate=args.plate_um*UM),
                    reducer=True,section=args.section,count=args.count)
    else:
        run(args.out)
