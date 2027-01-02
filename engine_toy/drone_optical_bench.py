"""Dark Table optical test of the flight receiver. Uses the actual two machined lens
meshes, volume_march tensor laws, stock card and a powered bench laser."""
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
import numpy as np
import drone_zoom as z
from light_table_scene import Placement,compose_programmed_lasers
from light_table_parts import _machine, optical_block, kit
from connector_bin import _lathe
from scatter_mirror import illumination,solve_drive
from scatter_return import _mesh
from camera_designer import volume_march as vm

def setup(distance=.100,zoom=0.,focus_m=None,target_x=None,*,insert=None,**design):
    from dark_studio_bench import dark_studio_bench_placements
    stock,floor,deck,height = dark_studio_bench_placements()
    named = {p.name:p for p in stock}
    bx,_,bz = named["breadboard"].at_m
    vertex = np.array([bx,height,bz-.15])
    plate = vertex+np.array([-.018,0.,0.])
    if target_x is not None:
        plate = vertex+float(target_x)*z.X
    laser = named["laser_green"]
    source, = (p.attributes["emitter"] for p in laser.machine.parts if "emitter" in p.attributes)
    card = named["sensor_card"]
    face, = (p for p in card.machine.parts if "sensor" in p.attributes)
    mask = _machine("diffraction-plate","Nine aperture target","Three by three coherent micro-apertures.")
    mask.parts.append(_lathe("mask.foil",np.zeros(3),z.Z,[(-.0001,0.),(-.0001,.006),(0.,.006),(0.,0.)],
           "blackened_steel",role="diffracting-mask",apertures=dict(pitch_m=4.5e-6,width_m=1.4e-6,side=3)))
    placements = [named[k] for k in ("product_stage","breadboard","supply","programmer","pot_green")]
    placements.extend([
        replace(laser,at_m=tuple(plate-.025*z.Z-np.array(source["face_center_m"])),rotation=None),
        Placement("mask",mask,tuple(plate)),
        Placement("mask_post",optical_block(.011,height-deck-.006,.005),(plate[0],deck,plate[2])),
        Placement("receiver",insert if insert is not None else z.cartridge(zoom,focus_m,metrology=True,**design),tuple(vertex-z.FRONT*z.Z)),
        Placement("receiver_post",optical_block(.010,height-deck-.00448,.012),(bx,deck,vertex[2]-.008)),
        replace(card,at_m=(bx,deck,vertex[2]+distance+face.half_extent_m[2]),rotation=None)])
    if target_x is not None:
        placements = [p for p in placements if p.name not in ("mask","mask_post")]
        card_at = np.asarray(placements[-1].at_m)+float(target_x)*z.X
        placements[-1]=replace(placements[-1],at_m=tuple(card_at))
    doc=compose_programmed_lasers(placements,{0:"laser_green"},pot_channels={0:"pot_green"},
                                 floor_y_m=floor+.002,slack_fraction=.10)
    doc["calibration_origin_m"]=vertex.tolist()
    return doc


def axial(doc,role):
    return float(doc["calibration_origin_m"][2]-z.part(doc,role)["reference_position"][2])


def trace(doc,body,source,xy,wave,seed):
    """Target samples travelling from card to negative cup, then through the real stop."""
    from camera_designer.parametric_surfaces import SensorSurface
    aperture = z.part(doc,"receiver-stop")["aperture_m"]
    start = np.broadcast_to(source,(len(xy),3))
    direction = np.column_stack([xy,np.zeros(len(xy))])-start
    first = vm.march(body[0],vm.glass("N-BK7"),start,direction,wave,seed=seed)
    p,d = first["position_m"],first["direction"]
    stop = SensorSurface(z_pos=-axial(doc,"receiver-stop"),r_max=aperture)
    t,hit,_ = stop.intersect_batch(p,d)
    passed = (first["ending"]==vm.LEFT)&(first["faces"]==2)&(d[:,2]<0)&(t>0)&np.isfinite(t)
    passed &= np.linalg.norm(hit[:,:2],axis=1)<=aperture
    ids = np.flatnonzero(passed)
    if not len(ids):return ids,p[:0],d[:0],np.empty(0)
    last = vm.march(body[1],vm.glass("N-BK7"),hit[ids],d[ids],wave,seed=seed+1)
    ok = (last["ending"]==vm.LEFT)&(last["faces"]==2)&(last["direction"][:,2]<0)
    return ids[ok],last["position_m"][ok],last["direction"][ok],first["power"][ids[ok]]*last["power"][ok]


def bodies(doc,stack):
    from contextlib import closing
    return [stack.enter_context(closing(vm.Body(_mesh(doc,z.part(doc,role)))))
            for role in ("receiver-objective","receiver-positive")]


def disc(n,r):
    i = np.arange(n)
    theta = i*np.pi*(3-np.sqrt(5))
    return r*np.sqrt((i[:,None]+.5)/n)*np.column_stack([np.cos(theta),np.sin(theta)])


def focus_plane(p,d):
    slope = d[:,:2]/d[:,2:3]
    base = p[:,:2]-p[:,2:3]*slope
    return float((slope*base).sum()/(slope*slope).sum())


def field_grid(clear):
    return np.linspace(-clear+1e-6,.00032,360),np.linspace(-.00024,.00024,17)


def field(doc,body,distance,wave):
    angles = np.arange(0,90,2)
    x,y = field_grid(z.part(doc,"receiver-objective")["optic"]["clear_m"])
    u,v = np.meshgrid(x,y)
    sample = np.column_stack([u.ravel(),v.ravel()])
    theta = np.repeat(angles,len(sample))
    a = np.radians(theta)
    source = distance*np.column_stack([-np.sin(a),np.zeros(len(a)),np.cos(a)])
    ids,p,d,power = trace(doc,body,source,np.tile(sample,(len(angles),1)),wave,11)
    central = (theta[ids]==0) & (np.linalg.norm(sample[ids%len(sample)],axis=1)<=z.STOP)
    best = focus_plane(p[central],d[central])
    z.prescription(z.part(doc,"zoom-cell")["zoom"],best,wide=z.part(doc,"zoom-cell")["travel_m"]+z.LONG)
    xy = p[:,:2]+(-best-p[:,2:3])*d[:,:2]/d[:,2:3]
    result = []
    for ang in angles:
        sel = (theta[ids]==ang)
        if not sel.any():continue
        hit = xy[sel]
        centre = hit.mean(0)
        rms = np.mean(np.sum((hit-centre)**2,axis=1))**.5
        result.append([ang,centre[0],rms,np.mean(np.linalg.norm(hit,axis=1)<z.IMAGE),len(hit),
                       np.mean(sample[ids[sel]%len(sample),0])])
    return best,np.array(result)


if __name__=="__main__":
    import sys
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=True)
    for zoom in (0.,1.):
        doc=setup(zoom=zoom)
        print("assembled",len(doc["nodes"]),flush=True)
        with ExitStack() as stack:
            optics=bodies(doc,stack)
            print("bodies",list(map(lambda b:len(b.triangles_m),optics)),flush=True)
            for distance in (.10,.28,.42):
                focus,rows=field(doc,optics,distance,532e-9)
                print(zoom,distance,focus,rows[::10,:5].round(6).tolist(),flush=True)
                np.savez(out/f"field-{zoom}-{distance}.npz",focus_m=focus,rows=rows)
