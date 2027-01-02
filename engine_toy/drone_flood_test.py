"""Test the real mounted geometry on the exported Studio shot.

The 532 nm Dark Table field calibration applies to the detector sites.
The five flood channels report incident energy at the first visible surface.
They are not estimates of unknown surface spectra or of detector response.
"""
import json
from pathlib import Path
from contextlib import closing
import numpy as np
from scipy.spatial.transform import Rotation

from drone_field_test import qualify
from drone_lights import installed,exposure,program,illuminate,drive,ROWS,COLS
from drone_scan import T1Scanner,scene_buffers,tag_batch,INTENT_WORDS,HEADS
from scatter_experiment import measure_batch
import drone_zoom as z


def beams(worker,origins,directions):
    packet = np.zeros((1,1,len(directions),INTENT_WORDS),np.float32)
    packet[0,0,:,:3] = origins
    packet[0,0,:,3:6] = directions
    result = measure_batch(worker,tag_batch(packet))
    return result.range_m.ravel().astype(np.float64),result.triangle.ravel()


def run(machine,stage,calibration,*,angle=-40.):
    import pygame
    from demo_pluck_gl import _build_gpu_bvh
    from camera_designer import volume_march
    from camera_designer.emitter_profile import AngularDistribution,DirectionalModel
    doc = machine.document
    test = installed(doc)
    traces = {}
    for key,params in (("open",{}),("closed",dict(shutter=False)),("off",dict(enabled=False)),
                       ("quarter",dict(duty=.25))):
        traces[key],_,_ = exposure(test,program(),**params)
    assert not traces["closed"].any() and not traces["off"].any()
    assert traces["open"].sum()==4*traces["quarter"].sum()>0
    unplugged = installed(dict(doc,edges=[e for e in doc["edges"] if e["identity"]!="flightlight.sync"]))
    assert not drive(unplugged,True,True,program()).any()
    rainbow = np.linspace(0.,1.,3*ROWS*COLS).reshape(ROWS,COLS,3)
    pattern = program(rainbow,rainbow[::-1],uv=0,nir=0)
    np.testing.assert_array_equal(drive(test,True,True,pattern),pattern)
    illuminate(doc,traces["open"][1])
    meta = json.loads((stage/"stage.json").read_text())
    tri = np.fromfile(stage/"stage.f64","<f8").reshape(-1,3,3)
    if len(tri)!=meta["faces"] or not np.isclose(meta["scale"],1.,rtol=1e-9):
        raise ValueError("Export the full-scale shot")
    local = Rotation.from_euler("y",angle,degrees=True).as_matrix()
    centre = np.array(meta["origin"])
    first = meta["faces"]-meta["subjectFaces"]
    np.testing.assert_allclose(tri[first:].min((0,1)),centre+meta["box"]["min"],atol=2e-6)
    with np.load(calibration) as f:
        rows = f["rows"]
        half = qualify(rows)["half_deg"]
        rows = rows[rows[:,0]<=half]
        if not np.isclose(f["gap_m"],z.WIDE):
            raise ValueError("Use the fitted wide stop")
    n = 32768
    i = np.arange(n)+.5
    y = 1.-2.*i/n
    a = i*np.pi*(3.-np.sqrt(5.))
    r = np.sqrt(1-y*y)
    sphere = np.column_stack([r*np.cos(a),y,r*np.sin(a)])
    available = np.zeros(n,int)
    seen = np.zeros(n,int)
    site = z.IMAGE*((np.arange(z.SIDE)+.5)*2/z.SIDE-1.)
    u,v = np.meshgrid(site,-site)
    rho = np.hypot(u,v)
    active = rho<=rows[-1,1]
    radial = np.deg2rad(np.interp(rho[active],rows[:,1],rows[:,0]))
    offsets = -np.interp(rho[active],rows[:,1],rows[:,5])
    stats = {"field_deg":2*half,"tested_directions":n,"active_sites":int(active.sum()),"self_hits":{}}
    ranges = np.full((6,z.SIDE,z.SIDE),np.nan)
    pygame.display.init()
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        buffers = scene_buffers(tri,_build_gpu_bvh)
        root = Path(volume_march.__file__).resolve().parents[1]
        with closing(T1Scanner(root,buffers)) as worker:
            for k,head in enumerate(HEADS):
                def mounted(role):
                    part, = (p for p in doc["nodes"] if p["placement"]==head and p.get("part_role")==role)
                    return part
                eye = mounted("receiver-objective")["optic"]
                sensor = mounted("optical-detector")["sensor"]
                axis = local@eye["axis"]
                pole = centre+local@eye["vertex_m"]
                across = -local@np.asarray(sensor["tangent"])
                up = np.cross(axis,across)
                tangent = (u[active,None]*across+v[active,None]*up)/rho[active,None]
                d = np.cos(radial[:,None])*axis+np.sin(radial[:,None])*tangent
                p = pole+offsets[:,None]*tangent+2.e-6*d
                depth,hit = beams(worker,p,d)
                ranges[k,active] = depth
                stats["self_hits"][head] = int((hit>=first).sum())
                if k==0:
                    valid = (hit>=0)&(hit<first)
                    targets = p[valid]+depth[valid,None]*d[valid]
                    faces = tri[hit[valid]]
                cos = sphere@axis
                use = cos>=np.cos(np.deg2rad(half))
                tangent = sphere[use]-cos[use,None]*axis
                tangent /= np.linalg.norm(tangent,axis=1)[:,None]
                entrance = -np.interp(np.rad2deg(np.arccos(cos[use])),rows[:,0],rows[:,5])
                start = pole+entrance[:,None]*tangent+2.e-6*sphere[use]
                _,index = beams(worker,start,sphere[use])
                available[use] += 1
                seen[use] += index<first
            normals = np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
            normals /= np.linalg.norm(normals,axis=1)[:,None]
            channels = ("red","green","blue","nir","uv")
            dose = np.zeros((len(targets),5))
            dies = [p for p in doc["nodes"] if p.get("part_role")=="flood-die"]
            from pcb_studio import STEP_HZ
            for part in dies:
                e = part["emitter"]
                eye = centre+local@e["face_center_m"]
                axis = local@e["direction"]
                direction = targets-eye
                dist = np.linalg.norm(direction,axis=1)
                direction /= dist[:,None]
                na = e["numerical_aperture"]
                cone = AngularDistribution(model=DirectionalModel.ETENDUE_LIMITED,numerical_aperture=na)
                cos = direction@axis
                mask = np.array([c>0 and cone.radiance_weight(c)>0 for c in cos])
                if not mask.any(): continue
                delta = 2e-6
                path,idx = beams(worker,eye+direction[mask]*delta,direction[mask])
                clear = (idx<0)|(path+delta>=dist[mask]-1.e-5)
                incident = abs((direction[mask]*normals[mask]).sum(1))
                seconds = traces["open"][:,part["drive_lane"]].sum()/STEP_HZ
                band = channels.index(part["led"]["colour"])
                dose[mask,band] += (clear*seconds*e["radiant_w"]*cos[mask]*incident/
                                   (np.pi*na**2*dist[mask]**2))
    finally:
        pygame.display.quit()
    stats.update(blind_directions=int((seen==0).sum()),outside_optical_field=int((available==0).sum()),
                 front_room_sites=int(len(targets)),lit_sites=dict(zip(channels,(dose>0).sum(0).tolist())),
                 peak_incident_j_m2=dict(zip(channels,dose.max(0).tolist())))
    np.savez_compressed(stage/"flood.npz",ranges_m=ranges,active=active,sphere=sphere,seen=seen,
                        available=available,incident_j_m2=dose,channels=channels,**traces)
    (stage/"flood.json").write_text(json.dumps(stats,indent=2))
    return stats

