"""Fixed work plane. Optical surface edits are actual turned meridians in the head.

Controls are cubic Bezier departures in squared radius. The two inner ordinates
are in micrometres. Axis and rim stay seated. All measures use direct light
at the stock card, with unchanged launches for each prescription.
"""
import numpy as np
from camera_designer.lens_design import damped_fit
from diagram_fit import tensor_solve
from drone_mining_head import LABELS,WORK

ELEMENTS=tuple(LABELS[k] for k in WORK)+("objective",)
FACES=tuple(key+"."+side for key in ELEMENTS for side in ("in","out"))
NAMES=tuple(key+".collimator.lens" for key in ELEMENTS[:-1])+("objective.shared",)


def controls(values):
    if not isinstance(values,dict) or not set(values).issubset(FACES):
        raise ValueError("Unknown work glass face")
    result={}
    for face in FACES:
        pair=np.array(values.get(face,[0.,0.]),float)
        if pair.shape!=(2,) or not np.isfinite(pair).all() or abs(pair).max()>100:
            raise ValueError("Use two finite control heights per face within ±100 µm")
        result[face]=pair.tolist()
    return result


def departure(x,pair):
    from src.common.tensors.youngman.piecewise import SimplexBezierPatch,simplex_multi_indices
    idx=simplex_multi_indices(1,3)
    ordinates=np.array([0.,*pair,0.])*1.e-6
    patch=SimplexBezierPatch(0,np.array([[0.],[1.]]),3,ordinates[idx[:,1],None],idx)
    return patch.evaluate(x[:,None])[:,0]


def shape(doc,values):
    """Return a fitted optical drawing, preserving stock nodes and every seated rim."""
    knobs=controls(values)
    nodes=list(doc["nodes"])
    for i,(key,name) in enumerate(zip(ELEMENTS,NAMES,strict=True)):
        front,back=(knobs[key+"."+side] for side in ("in","out"))
        if not any(front+back):
            continue
        j,=(j for j,n in enumerate(nodes) if n["identity"].endswith("ring/"+name))
        item=nodes[j]
        if item["optic"]["form"]!="plano-convex":
            raise ValueError("Use a smooth, unmodified blank for the Bezier prescription")
        raw=np.array(item["lathe_profile_m"])
        first=int(raw[:,1].argmax())
        radius=raw[first,1]
        a,b=raw[:first+1],raw[first+1:][::-1]
        r=(a if len(a)>len(b) else b)[:,1]
        z0=np.interp(r,a[:,1],a[:,0])+departure((r/radius)**2,front)
        z1=np.interp(r,b[:,1],b[:,0])+departure((r/radius)**2,back)
        if np.any(z0>=z1):
            raise ValueError("Glass faces cross")
        if i==3:
            if np.any(z1[r>=.00375]>0):
                raise ValueError("Common lens strikes its retaining lip")
        else:
            # The tube lip sits at z=0 and extends inwards to radius 1.35 mm.
            if np.any(z0[r>=.00135]<0) or z1.max()+item["reference_position"][2] >= doc["calibration_origin_m"][2]-.0125:
                raise ValueError("Collimator intersects the sleeve or common mask")
        face_a=list(zip(z0,r)) if any(front) else a.tolist()
        face_b=list(zip(z1[::-1],r[::-1])) if any(back) else b[::-1].tolist()
        profile=np.asarray(face_a+face_b)
        optic=dict(item["optic"],form="bezier-departure",departure_um=[front,back],
                   variable="normalized squared radius",base_form=item["optic"]["form"])
        optic["nominal_focal_length_m"]=optic.pop("focal_length_m")
        updated=dict(item,optic=optic,lathe_profile_m=profile.tolist())
        if "volume_m3" in item:
            volume=np.pi*np.trapezoid(z1-z0,r*r)
            updated.update(volume_m3=float(volume),mass_kg=float(volume*item["mass_kg"]/item["volume_m3"]))
        nodes[j]=updated
    return dict(doc,nodes=nodes,work_prescription_um=knobs)


def objective(row,weight):
    """Area-equivalent radius and per-feed centering, penalizing lost launch fraction."""
    eta=row["equal_input_fraction"]
    if not eta>0:
        raise ValueError("No direct arrivals")
    radii=np.array([b["r80_mm"] for b in row["channels"].values()])
    gaps=np.array(row["centres_xy_mm"]).ravel()
    return np.r_[row["diameter80_mm"]/2,radii/np.sqrt(3),gaps/np.sqrt(3)]/eta**(.5*weight)


def fit(doc,free,initial,*,weight=1.,iterations=4,report=None,power=11):
    from drone_mining_bench import trace,reading,card,fitted_bodies
    if not isinstance(free,(tuple,list)) or not free or len(set(free))!=len(free) or not set(free).issubset(FACES):
        raise ValueError("Choose the individual faces to free")
    if not 0<=weight<=4 or type(iterations)!=int or not 1<=iterations<=12:
        raise ValueError("Use an efficiency weight from zero to four and 1–12 iterations")
    sensor=card(doc)
    start=controls(initial)
    x0=np.array([start[face] for face in free]).ravel()
    counter=0
    # Retain one parent per identical pair of surface drawings for the native BVH.
    glass={}
    def merit(x):
        nonlocal counter
        counter+=1
        knobs={**start,**{face:pair.tolist() for face,pair in zip(free,x.reshape(-1,2),strict=True)}}
        try:
            drawing=shape(doc,knobs)
        except ValueError:
            return None,None
        for j,n in enumerate(drawing["nodes"]):
            if "departure_um" in n.get("optic",{}):
                key=n["identity"],tuple(map(tuple,n["optic"]["departure_um"]))
                drawing["nodes"][j]=glass.setdefault(key,n)
        packet=trace(drawing,power=power)
        row=reading(sensor,packet,150.)[0]
        residual=objective(row,weight)
        result=dict(values=knobs,reading=row,loss=float(residual@residual))
        if report:
            report(counter,False,result)
        return residual,result
    def accepted(i,trial):
        if report:
            report(counter,True,dict(trial,iteration=i))
    def local_step(matrix,rhs):
        # The sampled D80 Jacobian describes local motion only. Keep the
        # tensor solution's direction within one sampled perturbation.
        delta=tensor_solve(matrix,rhs)
        return delta/max(1.,float(np.max(np.abs(delta))))
    with fitted_bodies():
        return damped_fit(x0,merit,lambda x,j:1. if x[j]<99 else -1.,iterations=iterations,
                          solve=local_step,key="mining",accepted=accepted)
