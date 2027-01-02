"""Dark Studio, fixed head, movable stock sensor card. Optical units are SI.

No rated work emitters have been installed. These are equal relative inputs
at the three patch faces, sampled over core area and projected solid angle.
No pickup, coherence, phase acquisition, material response or wattage.
"""
from contextlib import closing, contextmanager, nullcontext
from contextvars import ContextVar
from collections import OrderedDict
from dataclasses import replace
import json
import numpy as np
from scipy.stats import qmc

from camera_designer import volume_march as vm
from camera_designer.parametric_surfaces import FlatSurface
from dark_studio_bench import dark_studio_bench_placements
from delivery_phase import guide
from diagram_emission import measure
from drone_mining_head import head, LABELS, WORK, VERTEX, FOCUS, Z, MM
from light_table_delivery import KIND
from light_table_scene import Placement, compose, port_landing
from scatter_mirror import card_geometry
from scatter_return import _mesh


_solids=ContextVar("work_glass_cache",default=None)


@contextmanager
def fitted_bodies():
    """One fit owns its native BVHs. Reuse unchanged surfaces only within that fit."""
    cache=OrderedDict()
    token=_solids.set(cache)
    try:
        yield
    finally:
        _solids.reset(token)
        for _,body in cache.values():
            body.close()


def _body(doc,parts,closed):
    cache=_solids.get()
    key=tuple(id(n) for n in parts),closed
    if cache is not None and key in cache:
        cache.move_to_end(key)
        return nullcontext(cache[key][1])
    body=vm.Body(np.concatenate([_mesh(doc,n) for n in parts]),closed=closed)
    if cache is None:
        return closing(body)
    # Retain node references so an identity cannot be recycled.
    cache[key]=(parts,body)
    if len(cache)>15:
        cache.popitem(last=False)[1][1].close()
    return nullcontext(body)


def setup(*, cap=False,fresnel_mm=None):
    """Place one head and one stock BA1 card. Unscrew the feelers for an axial sweep."""
    stock,_,deck,height=dark_studio_bench_placements()
    named={p.name:p for p in stock}
    bx,_,bz=named["breadboard"].at_m
    origin=np.array([bx,height,bz-.10])
    card=named["sensor_card"]
    pose=port_landing(card.machine,"sensor-face",origin+(FOCUS-VERTEX)*Z)
    if not np.isclose(pose[1],deck):
        raise ValueError("The sensor base is off the deck")
    doc=compose([named["product_stage"],named["breadboard"],
                 Placement("miner",head(cap=cap,fresnel_mm=fresnel_mm),tuple(origin-VERTEX*Z)),
                 replace(card,at_m=pose,rotation=None)])
    doc["calibration_origin_m"]=origin.tolist()
    lens,=(n for n in doc["nodes"] if n["part_role"]=="common-objective")
    # Keep the card and datum fixed to the head when translating the lens.
    np.testing.assert_allclose(lens["reference_position"],origin+(fresnel_mm or 0)*MM*Z,atol=1.e-12,rtol=0.)
    return doc


def _disk(uv):
    a=2*np.pi*uv[:,1]
    return np.sqrt(uv[:,:1])*np.column_stack((np.cos(a),np.sin(a)))


def _glass(doc,node,p,d,seed,blockers):
    # Clip only the segment up to the first glass face. Continuing the
    # incident line through the curved glass would falsely reject rim rays.
    with _body(doc,[node],True) as solid:
        entry=solid.nearest(p,d)[1]
        clear=_clear(doc,blockers,p,d,entry)
        hit=vm.march(solid,vm.glass(node["material"]),p[clear],d[clear],
                     node.get("wavelength_m",node.get("design_wave_m")),seed=seed)
    if np.isin(hit["ending"],[vm.UNFINISHED,vm.LOST]).any():
        raise ValueError(f"Unresolved path through {node['identity']}")
    ok=((hit["ending"]==vm.LEFT)&(hit["faces"]==2)&(hit["entries"]==1)
        &(hit["direction"][:,2]>0.)&(hit["power"]>0.))
    return hit["position_m"][ok],hit["direction"][ok],hit["power"][ok],np.flatnonzero(clear)[ok],int(clear.sum())


def _clear(doc,parts,p,d,limit=np.inf):
    with _body(doc,parts,False) as wall:
        return wall.nearest(p,d)[1]>=limit


def collimated(doc,*,power=15,seed=611,launch="filled"):
    """Trace each fitted guide and its collimator up to the common barrel."""
    if launch not in ("filled","central","point-tip"):
        raise ValueError("Unknown input distribution")
    if not 8<=power<=19:
        raise ValueError("Use 256 to 524288 samples per source")
    nodes={n["identity"]:n for n in doc["nodes"]}
    ports={p["identity"]:p for n in nodes.values() for p in n.get("ports",())}
    contacts=[e for e in doc["edges"] if e.get("transport_domain")==KIND]
    objective,=(n for n in nodes.values() if n["part_role"]=="common-objective")
    beam=[]
    audit=[]
    for k in WORK:
        key="miner/ring/"+LABELS[k]+"."
        cable=nodes[key+"feed"]
        lead=nodes[key+"internal"]
        cell=nodes[key+"collimator.socket"]
        lens=nodes[key+"collimator.lens"]
        for part in ("plug0","plug1","collimator.socket"):
            mate,=(e for e in contacts if key+part in (e["a"],e["b"]))
            a,b=ports[mate["a_port"]],ports[mate["b_port"]]
            if a["kind"]!=KIND or b["kind"]!=KIND:
                raise ValueError("Optical port type mismatch")
            np.testing.assert_allclose(a["position"],b["position"],atol=1e-12,rtol=0.)
            np.testing.assert_allclose(a["direction"],-np.array(b["direction"]),atol=1e-12,rtol=0.)
        spec=cable["cable_spec"]
        r,na=spec["core_radius_m"],spec["numerical_aperture"]
        length=cable["length_m"]+lead["length_m"]
        wave=lens["wavelength_m"]
        if wave!=objective["design_wave_m"]:
            raise ValueError("Feed and objective wavelengths differ")
        index=float(vm.glass(lens["material"]).index(np.array([wave]))[0])
        sample=qmc.Sobol(4,scramble=True,seed=seed+k).random_base2(power)
        angles=na*_disk(sample[:,2:])
        if launch=="point-tip":
            # Diagnostic limit only. Removes finite source area at the output.
            uv=np.zeros_like(angles)
        else:
            launch_radius=r if launch=="filled" else .1*r
            uv,angles,*_=guide(launch_radius*_disk(sample[:,:2]),angles,length,r,index,na,phase=False)
        tip,=cell["ports"]
        axis=-np.array(tip["direction"])
        u=np.array(lens["lathe_u"])
        basis=np.stack((u,np.cross(axis,u)))
        p=tip["position"]-np.array(doc["calibration_origin_m"])+uv@basis
        d=angles@basis+np.sqrt(1.-np.sum(angles**2,axis=1,keepdims=True))*axis
        starts=p
        p,d,w,ind,unblocked=_glass(doc,lens,p,d,seed+100+k,[cell])
        audit.append(dict(line=LABELS[k],guide_m=length,core_radius_m=r,na=na,wavelength_m=wave,
                          launched=len(sample),clear_socket=unblocked,through_collimator=len(p)))
        beam.append((p,d,w/len(sample),np.full(len(p),k,dtype=int),starts[ind]))
    p,d,w,src,tip=(np.concatenate(field) for field in zip(*beam))
    return dict(origin_m=p,direction=d,fraction=w,source=src,roots=3*2**power,
                audit=audit,launch=launch,seed=seed,datum=doc["calibration_origin_m"],tip_m=tip)


def trace(doc,*,power=15,seed=611,launch="filled"):
    return refocus(doc,collimated(doc,power=power,seed=seed,launch=launch))


def refocus(doc,packet):
    """Replay identical upstream flights for each downstream lens pose."""
    np.testing.assert_allclose(packet["datum"],doc["calibration_origin_m"],atol=1.e-12,rtol=0.)
    nodes={n["identity"]:n for n in doc["nodes"]}
    objective,=(n for n in nodes.values() if n["part_role"]=="common-objective")
    p,d,w,src=(packet[k] for k in ("origin_m","direction","fraction","source"))
    audit=[dict(item) for item in packet["audit"]]
    seed=packet["seed"]
    walls=[n for n in nodes.values() if n["part_role"] in
           ("work-stop","objective-keeper","work-barrel","work-standoff","accessory-register",
            "surface-feeler","contact-strut","focus-limit","focus-cell")]
    p,d,t,transmit,_=_glass(doc,objective,p,d,seed+200,walls)
    w,src=w[transmit]*t,src[transmit]
    clear=_clear(doc,[n for n in walls if n["part_role"]!="work-stop"],p,d)
    p,d,w,src=p[clear],d[clear],w[clear],src[clear]
    for k,row in enumerate(audit):
        row.update(direct=int((src==k).sum()),fraction=float(w[src==k].sum()))
        if not row["direct"]:
            raise ValueError(f"No direct flights from {row['line']}")
    index=transmit[clear]
    return dict(origin_m=p,direction=d,fraction=w,source=src,roots=packet["roots"],
                tip_m=packet["tip_m"][index],collimator_m=packet["origin_m"][index],
                audit=audit,launch=packet["launch"],seed=seed)


def card(doc):
    mesh=card_geometry(doc)
    low,high=mesh.min((0,1)),mesh.max((0,1))
    face,=(p for n in doc["nodes"] if n["placement"]=="sensor_card"
           for p in n.get("ports",()) if p["port_role"]=="sensor-face")
    centre=face["position"]-np.array(doc["calibration_origin_m"])
    np.testing.assert_allclose(centre,[0.,0.,low[2]],atol=1e-12,rtol=0)
    np.testing.assert_allclose(face["direction"],-Z,atol=1e-12)
    return mesh,low,high


def reading(sensor,paths,mm,*,verify=False):
    """Move the same face along the axis. The flat intersection is tested against
    the sensor's triangles at selected stations. All three beams share a frame."""
    mesh,low,high=sensor
    if not np.isfinite(mm) or mm<=0:
        raise ValueError("Card must be in front of the objective")
    p,d=paths["origin_m"],paths["direction"]
    plane=FlatSurface(z_pos=mm*MM,r_max=np.linalg.norm(np.maximum(abs(low[:2]),abs(high[:2]))))
    t,point,_=plane.intersect_batch(p,d)
    xy=point[:,:2]
    hit=np.isfinite(t)&(t>0)&((xy>=low[:2])&(xy<=high[:2])).all(axis=1)
    if verify:
        with closing(vm.Body(mesh+(mm*MM-low[2])*Z,closed=False)) as stock:
            face,distance=stock.nearest(p,d)
        np.testing.assert_array_equal(face>=0,hit)
        np.testing.assert_allclose(distance[hit],t[hit],atol=1e-12,rtol=0.)
    # Diagram readout orders card coordinates vertical then horizontal.
    result=measure(dict(sources=LABELS[:3],roots=paths["roots"],scan_deg=[],
                   drawing=json.dumps(dict(distance_mm=mm)),hit=hit,card_yz_m=xy[:,::-1],
                   source=paths["source"],fraction=paths["fraction"]))
    if not all(b["count"] for b in result["channels"].values()):
        raise ValueError("At least one beam missed the stock card")
    c=np.array([b["centroid_mm"][::-1] for b in result["channels"].values()])
    gap=float(np.linalg.norm(c[:,None]-c[None,:],axis=2).max())
    result.update(distance_mm=float(mm),centres_xy_mm=c.tolist(),max_pair_mm=gap,
                  missed=int((~hit).sum()))
    return result,xy,hit


def sweep(sensor,paths,stations_mm):
    """Common-axis diagram D80, individual D80s and centre separation on one card."""
    stations=np.asarray(stations_mm,float)
    if (stations.ndim!=1 or len(stations)<3 or not np.isfinite(stations).all()
            or stations[0]<=0 or not (np.diff(stations)>0).all()):
        raise ValueError("Use increasing positive card distances")
    rows=[]
    for distance in stations:
        result=reading(sensor,paths,float(distance))[0]
        if result["missed"]:
            raise ValueError("Truncated card would bias the encircled energy")
        rows.append(dict(distance_mm=float(distance),d80_mm=result["diameter80_mm"],
                         max_pair_mm=result["max_pair_mm"],centres_xy_mm=result["centres_xy_mm"],
                         channel_d80_mm=[2*b["r80_mm"] for b in result["channels"].values()]))
    width=np.array([r["d80_mm"] for r in rows])
    best=int(width.argmin())
    threshold=1.10*width[best]
    # Contiguous measured interval. An unobserved boundary stays unreported.
    lo=hi=best
    while lo>0 and width[lo-1]<=threshold:
        lo-=1
    while hi+1<len(rows) and width[hi+1]<=threshold:
        hi+=1
    return dict(tightest=rows[best],aligned=min(rows,key=lambda r:r["max_pair_mm"]),
                limit_mm=threshold,first_mm=rows[lo]["distance_mm"] if lo>0 else None,
                last_mm=rows[hi]["distance_mm"] if hi<len(rows)-1 else None,rows=rows)


def stations():
    """Wide bracketing pass and fine sampling across the nominal contact stroke."""
    return np.unique(np.r_[np.arange(20.,231.,1.),np.arange(145.,155.01,.25),
                           np.arange(2980,3021)*.05])


def card_image(paths,xy,hit,*,pixels=100,span_mm=10.):
    """Three separate channels of relative incident light on the same card."""
    span=.5*span_mm*MM
    limits=[(-span,span)]*2
    frames=[]
    for k in WORK:
        take=hit & (paths["source"]==k)
        frames.append(np.histogram2d(-xy[take,1],xy[take,0],bins=pixels,
                                     range=limits,weights=paths["fraction"][take])[0])
    return np.stack(frames)


class WorkBench:
    """The source pose stays fixed. Changing the insert retraces the objective."""
    def __init__(self):
        self.upstream=None
        self.paths=None
        self.shift=None

    def expose(self,*,distance_mm,fresnel_mm):
        from drone_mining_head import FOCUS_TRAVEL_MM
        if type(distance_mm) not in (int,float) or not 20<=distance_mm<=230:
            raise ValueError("Card travel is 20 to 230 mm")
        if fresnel_mm is not None and (type(fresnel_mm) not in (int,float)
                                       or not abs(fresnel_mm)<=FOCUS_TRAVEL_MM):
            raise ValueError("Fresnel slide outside travel")
        if self.paths is None or fresnel_mm!=self.shift:
            doc=setup(fresnel_mm=fresnel_mm)
            if self.upstream is None:
                self.upstream=collimated(doc,power=16)
            flights=refocus(doc,self.upstream)
            self.sensor=card(doc)
            self.paths=flights
            self.shift=fresnel_mm
        row,xy,hit=reading(self.sensor,self.paths,distance_mm)
        panel=card_image(self.paths,xy,hit)
        return dict(schema="mining-card-v1",shift_mm=fresnel_mm,reading=row,
                    span_mm=10.,frames=panel.tolist())
