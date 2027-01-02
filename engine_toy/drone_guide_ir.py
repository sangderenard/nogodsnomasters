"""Near-IR visibility test on the actual outbound transit guide, using the right zoom seat.

The diagnostic images are *incident* energy at a first interface. A separate
specular test checks the path back to the aperture. No invented wall albedo.
"""
from contextlib import closing
from pathlib import Path
import json
import numpy as np
from drone_passage import Passage
from drone_flood_test import beams
from drone_field_test import qualify
from drone_lights import program,installed,exposure
from drone_scan import scene_buffers,T1Scanner
import drone_zoom as z


def guide():
    import engine_mesh
    section = Passage()
    axis = np.zeros((4,3))
    axis[:,2]=np.array([-7.,-6.,6.,7.])/section.scale
    doc=section.guides(axis,np.array([0.,1.,0.]),tracking=False).build_graph()
    doc["nodes"]=[n for n in doc["nodes"] if n["identity"]=="transit.outbound"]
    doc["edges"]=[]
    mesh=engine_mesh.merge_engine_meshes(engine_mesh.build_engine_mesh(doc))
    return mesh.tri_vertices()+[section.lane_x_m,-section.lane_y_m,0.]


def camera(doc,rows,head="right"):
    def mounted(role):
        found=[n for n in doc["nodes"] if n.get("placement")==head and n.get("part_role")==role]
        node,=([n for n in found if n.get("guide_receiver")] or found)
        return node
    lens=mounted("receiver-objective")["optic"]
    chip=mounted("optical-detector")["sensor"]
    pole=np.asarray(lens["vertex_m"])-[0,doc["hull_height_m"],0]
    forward=np.asarray(lens["axis"])
    across=-np.array(chip["tangent"])
    up=np.cross(forward,across)
    site=z.IMAGE*((np.arange(z.SIDE)+.5)*2/z.SIDE-1.)
    u,v=np.meshgrid(site,-site)
    radius=np.hypot(u,v)
    active=radius<=rows[-1,1]
    theta=np.radians(np.interp(radius[active],rows[:,1],rows[:,0]))
    offset=-np.interp(radius[active],rows[:,1],rows[:,5])
    tangent=(u[active,None]*across+v[active,None]*up)/radius[active,None]
    rays=np.cos(theta[:,None])*forward+np.sin(theta[:,None])*tangent
    return active,pole,forward,pole+offset[:,None]*tangent,rays


def pc_index(wavelength_nm):
    # Sultanova et al., fit at https://refractiveindex.info/?shelf=organic&book=polycarbonate&page=Sultanova
    from camera_designer.optical_material import sellmeier_n
    return sellmeier_n((1.4182,0.,0.),(.021304,0.,0.),wavelength_nm*1.e-3)


def reflected(direction,normal,wavelength_nm):
    from camera_designer.studio_specular_laws import smooth_dielectric
    normal=normal if direction@normal<=0 else -normal
    back,_,transmitted,F=smooth_dielectric(direction,normal,1.,pc_index(wavelength_nm),0.)
    if transmitted:
        raise ValueError("Expected the reflected part of the first interface")
    return back,F


def glints(tri,normals,eye,lamp,axis,na,half,worker,wl):
    """Single specular bounce from the LED centre to the pupil centre on finite facets."""
    from camera_designer.emitter_profile import AngularDistribution,DirectionalModel
    cone=AngularDistribution(model=DirectionalModel.ETENDUE_LIMITED,numerical_aperture=na)
    hits=[]
    for face,n in zip(tri,normals):
        a,b,c=face
        virtual=lamp-2*((lamp-a)@n)*n
        ray=virtual-eye
        if ray@n==0:continue
        t=((a-eye)@n)/(ray@n)
        if not 0<t<1:continue
        p=eye+t*ray
        if min(np.cross(v-u,p-u)@n for u,v in ((a,b),(b,c),(c,a)))<0:continue
        to_wall=(p-lamp)/np.linalg.norm(p-lamp)
        gaze=(p-eye)/np.linalg.norm(p-eye)
        if gaze@axis<np.cos(np.deg2rad(half)) or to_wall@axis<=0 or cone.radiance_weight(to_wall@axis)<=0:continue
        origins=np.stack([eye,lamp])
        lengths,index=beams(worker,origins,np.stack([gaze,to_wall]))
        if (index<0).any() or not np.allclose(lengths,np.linalg.norm(origins-p,axis=1),rtol=2e-6,atol=0.):continue
        back,F=reflected(to_wall,n,wl)
        np.testing.assert_allclose(back,-gaze,atol=1.e-10,rtol=0.)
        hits.append(dict(at_m=p.tolist(),reflectance=F,arrival_deg=float(np.degrees(np.arccos(gaze@axis)))))
    return hits


def test(out):
    import pygame,pcb_studio
    from demo_pluck_gl import _build_gpu_bvh
    from camera_designer import volume_march
    from camera_designer.emitter_profile import AngularDistribution,DirectionalModel
    root=Path(volume_march.__file__).resolve().parents[1]
    from drone_guide_lamp import lamp_exposure
    doc=json.loads((out/"pilot.json").read_bytes())
    pilot,=(n["emitter"] for n in doc["nodes"] if n.get("placement")=="right" and n.get("part_role")=="guide-ir-die")
    wl=pilot["probe_nm"]
    lit,*_=lamp_exposure(doc,"right",enabled=True)
    unlit,*_=lamp_exposure(doc,"right")
    assert not unlit.any()
    with np.load(out/"side850.npz") as c:
        rows=c["rows"]
        opt=qualify(rows)
        rows=rows[rows[:,0]<=opt["half_deg"]]
        focus=float(c["focus_m"])
    active,pole,axis,o,d=camera(doc,rows)
    tri=guide()
    bench=installed(doc)
    dies=[n for n in doc["nodes"] if n.get("part_role")=="flood-die" and n["led"]["colour"]=="nir"]
    trace,_,_=exposure(bench,program((0,0,0),(0,0,0),0,1))
    seconds=trace[:,dies[0]["drive_lane"]].sum()/pcb_studio.STEP_HZ
    assert seconds>0
    print(len(tri),len(dies),seconds,len(d),flush=True)
    pygame.display.init()
    try:
        pygame.display.set_mode((8,8),pygame.OPENGL|pygame.HIDDEN)
        with closing(T1Scanner(root,scene_buffers(tri,_build_gpu_bvh))) as worker:
            distance,index=beams(worker,o,d)
            assert (index>=0).all()
            targets=o+distance[:,None]*d
            normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            normals/=np.linalg.norm(normals,axis=1)[:,None]
            n=normals[index]
            # A separate axial beam on each of the five existing nonforward seats.
            probes=[v for v in doc["nodes"] if v.get("part_role")=="receiver-objective"
                     and v.get("placement") in ("left","right","high","low","rear")]
            receivers=np.array([v["optic"]["vertex_m"] for v in probes])-[0,doc["hull_height_m"],0]
            emitters={n["placement"]:n["emitter"] for n in doc["nodes"] if n.get("part_role")=="range-source"}
            pv=np.array([emitters[v["placement"]]["face_center_m"] for v in probes])-[0,doc["hull_height_m"],0]
            dv=np.array([emitters[v["placement"]]["direction"] for v in probes])
            np.testing.assert_allclose(dv,[v["optic"]["axis"] for v in probes],atol=1.e-12,rtol=0.)
            lengths,face=beams(worker,pv,dv)
            feet={}
            for part,p,v,r,j,receiver in zip(probes,pv,dv,lengths,face,receivers):
                record=dict(geometric_hit_m=float(r) if j>=0 else None)
                if j>=0:
                    back,F=reflected(v,normals[j],wl)
                    record["reflectance"]=F
                    impact=p+r*v
                    if back@v<0:
                        on_plane=impact+back*((receiver-impact)@v/(back@v))
                        record["reflected_miss_mm"]=float(1000*np.linalg.norm(on_plane-receiver))
                        record["within_stop"]=bool(record["reflected_miss_mm"]<z.STOP*1000)
                    else:
                        record["within_stop"]=False
                feet[part["placement"]]=record
            # No surface beyond the interface is used as evidence of this wall.
            def dose(eye,direction,e,fraction):
                u=targets-eye
                r=np.linalg.norm(u,axis=1)
                u/=r[:,None]
                na=e["numerical_aperture"]
                cone=AngularDistribution(model=DirectionalModel.ETENDUE_LIMITED,numerical_aperture=na)
                cosine=u@direction
                mask=np.array([c>0 and cone.radiance_weight(c)>0 for c in cosine])
                w=np.zeros(len(u))
                if mask.any():
                    path,hit=beams(worker,eye+2.e-6*u[mask],u[mask])
                    clear=(hit<0)|(path+2.e-6>=r[mask]-1.e-5)
                    w[mask]=(clear*fraction*seconds*e["radiant_w"]*cosine[mask]*
                             np.abs(np.sum(u[mask]*n[mask],axis=1))/(np.pi*na**2*r[mask]**2))
                return w
            front=np.zeros(len(o))
            for die in dies:
                e=die["emitter"]
                lamp=np.asarray(e["face_center_m"])-[0,doc["hull_height_m"],0]
                front+=dose(lamp,np.array(e["direction"]),e,1.)
            pos=np.asarray(pilot["face_center_m"])-[0,doc["hull_height_m"],0]
            direction=np.array(pilot["direction"])
            np.testing.assert_allclose(axis,direction)
            gain=lit.sum()/(pcb_studio.STEP_HZ*seconds)
            small=dose(pos,direction,pilot,gain)
            specular=glints(tri,normals,pole,pos,direction,pilot["numerical_aperture"],opt["half_deg"],worker,wl)
            # Sample a small footprint to distinguish a true miss from an axis exactly on a mesh seam.
            for probe,v,p in zip(probes,dv,pv):
                tangent=np.asarray([1.,0.,0.]) if abs(v[0])<.9 else np.array([0.,1.,0.])
                shifted=p+np.linspace(-z.STOP,z.STOP,17)[:,None]*tangent
                depth,idx=beams(worker,shifted,np.tile(v,(len(shifted),1)))
                h=feet[probe["placement"]]
                h["aperture_hits"]=int((idx>=0).sum())
                if h["aperture_hits"]:h["median_contact_m"]=float(np.median(depth[idx>=0]))
    finally:
        pygame.display.quit()
    summary=dict(guide_diameter_m=2*Passage().guide_radius_m,focus_m=focus,field=opt,
                 sites=int(active.sum()),exposure_s=float(seconds),axial=feet,specular=specular,pc_index=pc_index(wl))
    images={}
    for name,w,power in (("dark",np.zeros_like(front),0.),("forward",front,len(dies)*e["current_a"]*e["voltage_v"]),
                         ("side",small,pilot["current_a"]*pilot["voltage_v"]*gain)):
        img=np.full(active.shape,np.nan)
        img[active]=w
        images[name]=img
        summary[name]=dict(illuminated=int((w>0).sum()),electrical_w=power,peak_incident_j_m2=float(w.max()))
    np.savez(out/"guide-incident.npz",**images,active=active)
    (out/"guide-ir.json").write_text(json.dumps(summary,indent=2))
    print(summary,flush=True)


if __name__=="__main__":
    import sys
    test(Path(sys.argv[1]))
