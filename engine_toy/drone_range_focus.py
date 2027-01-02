"""Distance calibration of the movable negative cell on recorded Dark Studio flights.

All distances along +X are measured from the collector datum. Ray heights
are measured from the optical axis, so a channel with a displaced spot is
penalised. These are geometric, power-weighted footprints, not phase accuracy.
"""
from contextlib import closing
import json
from pathlib import Path
import numpy as np
from camera_designer.light_bake import LightBake
from drone_five_projector import Projector,MM,vm,X
from scatter_return import _mesh

DISTANCES = (20,25,35,50,75,100,150,250,500,1000)


def outgoing(bake):
    """Collect observed flights from the positive glass surface before the extra cell."""
    bake.verify()
    part = Projector(**bake.meta["notes"]["drawing"])
    if part!=Projector(focal_mm=part.focal_mm):
        raise ValueError("Calibrate from the centred stock output before installing the negative group")
    rows = []
    for _,_,path in bake.chunks():
        with np.load(path) as c:
            p,q = c["start_m"].astype(float),c["end_m"].astype(float)
            reach = q[:,0]-p[:,0]
            a = p-part.vertex
            ok = ((a[:,0]>-part.lens["center_thickness_m"])&(a[:,0]<=1.e-6)&
                  (np.linalg.norm(a[:,1:],axis=1)<=part.lens["diameter_m"]/2)&(reach>.002))
            rows.append(np.column_stack([p[ok],(q-p)[ok],c["power"][ok],c["lane"][ok],c["source"][ok]]))
    rows = np.vstack(rows)
    if len(np.unique(rows[:,8]))!=5:
        raise ValueError("Need direct rays from every laser")
    return rows


def radius(r,p,fraction=.8):
    order = np.argsort(r)
    if not len(order) or p.sum()<=0:
        raise ValueError("No transmitted light")
    return float(r[order[np.searchsorted(np.cumsum(p[order]),fraction*p.sum())]])


def stops(at,power,arms,names,footprint):
    """Test removable circular stops against the same flights, including the bevel."""
    readings = []
    for diameter in (None,4.8,4.,3.,2.,1.5,1.,.75,.5,.35,.25,.15,.1):
        passed = np.ones(len(arms),bool)
        if diameter:
            for x,extra in ((11.1,0.),(11.13,0.),(11.35,.16)):
                passed &= at((5+x)*MM)<=(diameter/2+extra)*MM
        rows = {}
        for k,name in enumerate(names):
            own = arms==k
            ok = own&passed&(power>0)
            rows[name] = dict(count=int(ok.sum()),relative_power=float(power[ok].sum()/power[own].sum()),
                              r80_mm=radius(footprint[ok],power[ok]) if ok.any() else None)
        readings.append(dict(diameter_mm=diameter,channels=rows))
    return readings


def card_flights(bake):
    """Count only flights from the planar last surface to the front of the installed card."""
    bake.verify()
    notes = bake.meta["notes"]
    p = Projector(**notes["drawing"])
    if not notes["witness"] or p.focus_mm is None:
        raise ValueError("Need a complete focusing assembly with the witness installed")
    x = (p.vertex_mm+p.focus_mm+.42)*MM
    rows = []
    for _,_,path in bake.chunks():
        with np.load(path) as c:
            start,end = c["start_m"].astype(float),c["end_m"].astype(float)
            hit = ((abs(start[:,0]-x)<1.e-6)&(abs(end[:,0]-p.card_mm*MM)<1.e-7)&
                   (np.linalg.norm(start[:,1:]-p.vertex[1:],axis=1)<=.0024))
            rows.append(np.column_stack([start[hit],end[hit],c["power"][hit],c["source"][hit]]))
    a = np.vstack(rows)
    return a[:,:3],a[:,3:6],a[:,6],a[:,7].astype(int)


def read_card(bake):
    _,end,power,source = card_flights(bake)
    a = np.column_stack([end[:,1:]/MM,power,source])
    notes = bake.meta["notes"]
    measured = {}
    for k,name in enumerate(bake.meta["sources"]):
        channel = a[a[:,3]==k]
        r = np.linalg.norm(channel[:,:2],axis=1)
        power = channel[:,2]
        measured[name] = dict(count=len(r),r80_mm=radius(r,power),power=float(power.sum()),
                              centroid_mm=np.average(channel[:,:2],weights=power,axis=0).tolist())
    return dict(drawing=notes["drawing"],roots=bake.rays_traced(),channels=measured)


def calibrate(bake,distances=DISTANCES):
    bank = json.loads((bake.folder/"experiment.json").read_text())["bank"]
    rows = outgoing(bake)
    arms = rows[:,8].astype(int)
    wavelengths = np.asarray(bake.meta["lanes_um"])[rows[:,7].astype(int)]*1.e-6
    stops_um = np.arange(3100,10201,25)
    shifts = stops_um*1.e-6
    p = Projector(focal_mm=bake.meta["notes"]["drawing"]["focal_mm"],card_mm=max(distances),focus_mm=int(stops_um[0])/1000)
    doc = p.place(bank,witness=False)
    node, = (n for n in doc["nodes"] if n["part_role"]=="focus-negative")
    # Translate measured rays into the moving cell's frame. The Bvh remains fixed.
    mesh = _mesh(doc,node)
    offset = (shifts-shifts[0])[:,None,None]*X
    start = rows[None,:,:3]-offset
    shape = start.shape
    direction = np.broadcast_to(rows[None,:,3:6],shape)
    waves = np.broadcast_to(wavelengths,shape[:2])
    with closing(vm.Body(mesh)) as body:
        shot = vm.march(body,vm.glass(node["material"]),start.reshape(-1,3),direction.reshape(-1,3),
                        waves.ravel(),seed=215)
    exit = shot["position_m"].reshape(shape)+offset
    v = shot["direction"].reshape(shape)
    direct = ((shot["ending"]==vm.LEFT)&(shot["faces"]==2)&(shot["entries"]==1)).reshape(shape[:2])&(v[:,:,0]>0.)
    power = np.where(direct,shot["power"].reshape(shape[:2])*rows[None,:,6],0.)
    # Reject mechanical clipping at the far retaining ring and barrel mouth.
    slope = np.divide(v[:,:,1:],v[:,:,:1],out=np.zeros_like(v[:,:,1:]),where=v[:,:,:1]!=0)
    def at(x):
        return np.linalg.norm(exit[:,:,1:]+(x-exit[:,:,:1])*slope,axis=2)
    for plane,limit in ((.01062,.00243),(.01080,.00243),(.01160,.00284)):
        power[at(p.vertex[0]+plane)>limit] = 0.
    names = bake.meta["sources"]
    readings = []
    for distance in distances:
        r = at(distance*MM)/MM
        # Common carriage position that minimises the worst of the five
        # 80%-power radii. Report the transmitted count separately.
        widths = np.empty((len(shifts),5))
        for k in range(5):
            own = arms==k
            for j in range(len(shifts)):
                widths[j,k] = radius(r[j,own],power[j,own])
        worst = widths.max(1)
        j = int(worst.argmin())
        current = dict(distance_mm=distance,focus_mm=round(float(shifts[j]/MM),3),
                r80_mm=dict(zip(names,widths[j].tolist())),worst_mm=float(worst[j]),
                at_stop=j in (0,len(shifts)-1),
                passed={name:int(np.count_nonzero(power[j,arms==k])) for k,name in enumerate(names)})
        current["exit_stops"] = stops(lambda x:at(x)[j],power[j],arms,names,r[j])
        readings.append(current)
        print(distance,current["focus_mm"],current["worst_mm"],flush=True)
    return dict(source=bake.meta["sha256"],input_flights=len(rows),step_um=25,
                slide_mm=[3.1,10.2],origin="collector",settings=readings)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("disk",type=Path)
    a=parser.parse_args()
    data=calibrate(LightBake(a.disk/"forward.lightbake"))
    (a.disk/"range-focus.json").write_text(json.dumps(data,indent=2,allow_nan=False))
