"""Dark Studio beam fixture for the fixed, twin-tube survey derivative."""
import json
from pathlib import Path
import numpy as np

# Suppress the removable skins only in the orthographic hardware pass.
CUTAWAY = frozenset(("fixed-jacket","heat-fin","mirror-block","fixed-register",
    "cowl-seat","wheel-cover","shutter-shield","reducer-bulkhead",
    "reducer-barrel","receiver-barrel","work-baffle","objective-cell","focus-barrel"))

def bake_head(folder,doc,*,expected_sources=6,transport="fixed:4"):
    from dark_studio_beams import _studio_surface_row,_studio_emission_row
    from camera_designer.light_bake import LightBake
    from camera_designer.studio_named_emitters import named_emitter
    from scatter_return import _mesh
    mesh,ids,pbr,records,sources,volumes,parts=[],[],[],[],[],[],[]
    surfaces={}
    profiles={}
    offset=0
    for n in doc["nodes"]:
        tri=_mesh(doc,n)
        part=dict(part=n['identity'],start=offset,count=len(tri))
        parts.append(dict(**part,role=n['part_role'],material=n['material']))
        mat=n['material']
        if mat in ('FUSED-SILICA','N-BK7'):
            volumes.append(dict(**part,medium=dict(glass=mat)))
            mat='black_anodize'
        ident=np.full(len(tri),len(pbr),np.int32)
        if mat not in surfaces:
            surfaces[mat]=_studio_surface_row(mat)
        pbr.append(surfaces[mat])
        e=n.get('emitter')
        if e and e.get('gain',0.)>0:
            if e['profile'] not in profiles:
                profiles[e['profile']]=named_emitter(e['profile'])[0]
            definition=profiles[e['profile']]
            normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            on=normals@np.asarray(e['direction'])>.999*np.linalg.norm(normals,axis=1)
            if not np.any(on):
                raise ValueError(n['identity'])
            ident[on]=len(pbr)
            records.append(dict(material=len(pbr),profile=e['profile'],revision=definition['revision'],gain=e['gain'],filter=None))
            placement = e.get('source_placement',n['identity'].split('/')[0])
            sources.append(dict(material=len(pbr),receiver="laser:"+placement.replace('_','-'),frame_gain=True))
            pbr.append(_studio_emission_row(definition['preview_chromaticity'],e['gain']))
        mesh.append(tri)
        ids.append(ident)
        offset+=len(tri)
    print("Geometry",offset,"triangles",len(volumes),"glass volumes",len(sources),"sources",flush=True)
    if len(sources)!=expected_sources:
        raise ValueError(sources)
    fixtures=dict(vertices=np.concatenate(mesh).ravel().tolist(),material_ids=np.concatenate(ids).tolist(),
                  pbr=np.array(pbr).ravel().tolist(),volume_bodies=volumes,
                  emitter_profiles=dict(version=1,records=records),optics_receiver_candidates=sources,optical_elements=[])
    config=dict(transport=transport,max_bounces=16,camera_visible=False,triangle_budget=offset+32,
                optical_outside_policy="error",beam_bands=dict(broadband_lanes=0),fixtures=fixtures,
                emitter_sampling=dict(version=1,seed=42,ray_budget=4096,refresh_each_sweep=False))
    arrays=dict(vertices=np.zeros((0,3,3),np.float32),material_ids=np.zeros(0,np.int32),pbr=np.zeros((0,16),np.float32))
    out=Path(folder)
    out.mkdir(exist_ok=True,parents=True)
    (out/"experiment.json").write_text(json.dumps(doc))
    return LightBake.create(out,arrays,config,notes=dict(source="fixed-array",parts=parts,origin_m=doc['calibration_origin_m']))

if __name__=="__main__":
    import sys
    p=Path(sys.argv[1])
    from drone_fixed_array import array
    from machine_object_export import json_graph
    doc=json_graph(array())
    (p/"six.json").write_text(json.dumps(doc))
    b=bake_head(p/"fixed.lightbake",doc)
    print(b.meta['sources'],b.meta['lanes_um'],flush=True)
    b.trace(rays=24576,ray_budget=2048,chunk_bursts=3,gpu=False)
    print("saved",b.rays_traced(),flush=True)
