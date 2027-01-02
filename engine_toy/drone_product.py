"""Studio Phong product pictures from the fitted survey instrument and its real shutter."""
from copy import deepcopy
import json
import numpy as np

from build_bench_page import machine_photo
from drone_lights import installed, exposure, program, illuminate
from machine_obj import part_regions
from studio_parts import studio_part


def photograph(machine, host, turing, out, name, *, angle=-40, oblique=.14,
               enabled=True, pattern=None, record=False):
    fixture = deepcopy(machine)
    bench = installed(fixture.document)
    trace,t,keys = exposure(bench,program() if pattern is None else pattern,enabled=enabled)
    illuminate(fixture.document,trace[1])
    product_view(fixture,host,turing,out,name,angle=angle,oblique=oblique,record=record)
    np.savez_compressed(out/(name+"-exposure.npz"),trace=trace,t=t,keys=keys)


def product_view(fixture,host,turing,out,name,*,angle,oblique,record=False,macro=False):
    """Use the same fitted scale and region mapping for spacecraft and loose bench parts."""
    entry = studio_part(fixture.identity,fixture)
    # The Studio catalogue resolves materials by name. Keep every face
    # from the reference, in the same order, with its original body ID.
    from drone_thruster_pack import _turn
    tri = entry["triangles"]
    owner = np.asarray(tri["body"])
    xyz = np.asarray(tri["vertices_m"]).reshape(-1,3,3)
    marks = {i:b["print"] for i,b in enumerate(entry["bodies"]) if b.get("print")}
    if marks:
        import print_labels
        keep = ~np.isin(owner,list(marks))
        faces,owners = [xyz[keep]],[owner[keep]]
        for i,mark in marks.items():
            u,v = np.asarray(mark["u"]),np.asarray(mark["v"])
            points = print_labels.ink_triangles(mark)@np.stack((u,v,np.cross(u,v)))+mark["centre"]
            faces.append(points.reshape(-1,3,3))
            owners.append(np.full(len(faces[-1]),i))
        xyz,owner = np.concatenate(faces),np.concatenate(owners)
    xyz = xyz.reshape(-1,3)@_turn(np.array([0.,1.,0.]),angle).T
    names = list(dict.fromkeys(b["studio_material"] for b in entry["bodies"]))
    own = np.array([names.index(b["studio_material"]) for b in entry["bodies"]])
    catalog = json.loads(host.assets)
    table = catalog["materials"]["pbr"]
    pbr = np.array(table["data"]).reshape(-1,table["floats_per_record"])
    materials = pbr[[catalog["material_index"][m] for m in names]]
    geometry = dict(vertices=xyz.ravel().tolist(),material_ids=own[owner].tolist(),
                    material_names=names,pbr=materials.ravel().tolist())
    # Use the placement-qualified names used by the Studio OBJ importer.
    groups = {}
    lights = np.full(len(entry["bodies"]), -1, dtype=np.int32)
    for i,body in enumerate(entry["bodies"]):
        if body.get("light_group"):
            parent,slash,_ = body["identity"].rpartition("/")
            name = parent+slash+body["light_group"]
            lights[i] = groups.setdefault(name,len(groups))
    if groups:
        geometry.update(light_groups=lights[owner].tolist(),light_group_names=list(groups))
    bounds = {"min":xyz.min(0).tolist(),"max":xyz.max(0).tolist()}
    mapped = {"regions":part_regions(entry,angle),"obj_bounds_m":bounds}
    count = len(xyz)//3
    del entry
    page = dict(width=1450,height=1440,oblique=oblique,
                exposure_stops=-.7,reference_lights=True)
    if macro:
        page.update(width=1480,height=1200,exposure_stops=.8,f_number=64,focal_mm=85)
    del catalog,xyz,tri,owner
    image,mapping = machine_photo(turing,host,fixture.identity,None,None,page,mapped=mapped,
        geometry=geometry,request_file=out/"product-request.json" if record else None)
    mapping["reference_triangles"] = count
    mapping["submitted_triangles"] = len(geometry["material_ids"])
    if mapping["submitted_triangles"]!=count or mapping.get("product_triangles", count)!=count:
        raise ValueError("Product shot dropped reference faces")
    image.save(out/(name+"-phong.png"))
    (out/(name+"-photo-map.json")).write_text(json.dumps(mapping,indent=2))
