"""Fit a physical, periodic aluminium pattern to the incoming ray footprints.

The inexpensive fit is a geometric estimate at the two folds. Only a refit
on the bench measures the projected card. No powers in the trace are edited.
"""
import numpy as np
from drone_mirror_block import SPLITTER, PICK, BAND, FOLD, MM, RULING
from plate_splitter import NORMAL


def sample(rays):
    """Incident footprints on the nominal plate and outgoing fold crossings.

    Columns: station (0 incoming, +1 pickoff, -1 through), source, lane,
    lateral coordinate (m), raw ray power. Keep even the rays lost before
    either final pupil. Do not infer arm identity from the spot on the card.
    """
    p,q=rays["start_m"],rays["end_m"]
    rows=[]
    def collect(k,idx,y):
        rows.append(np.column_stack((np.full(len(idx),k),rays["source"][idx],
                    rays["lane"][idx],y,rays["power"][idx])))
    # At an aluminium land the first hit is one film thickness upstream.
    # A clear carriage can have no hit at this datum at all.
    front=PICK*MM
    u=p[:,0]-p[:,2]-front
    v=q[:,0]-q[:,2]-front
    idx=np.flatnonzero((u < -SPLITTER.half_width_m)&
             (v >= -np.sqrt(2)*RULING["thickness_m"]-1.e-8)&(q[:,0]>p[:,0]))
    at=p[idx]+(q[idx]-p[idx])*(u[idx]/(u[idx]-v[idx]))[:,None]
    within=(np.abs(at[:,1])<=SPLITTER.half_height_m)&(np.abs(at[:,2])*np.sqrt(2)<=SPLITTER.half_width_m)
    collect(0,idx[within],at[within,1])
    for k,x in ((1,PICK),(-1,FOLD)):
        z=k*BAND*MM/2
        idx=np.flatnonzero((k*p[:,2]<k*z)&(k*q[:,2]>=k*z))
        d=q[idx]-p[idx]
        at=p[idx]+d*((z-p[idx,2])/d[:,2])[:,None]
        within=np.hypot(at[:,0]-x*MM,at[:,1])<=SPLITTER.half_width_m
        collect(k,idx[within],at[within,1])
    return np.vstack(rows)


def texture(periods,width_um):
    if type(periods) is not int or not 1<=periods<=128:
        raise ValueError("Choose between 1 and 128 stripes")
    pitch=2*SPLITTER.half_height_m*1.e6/periods
    if type(width_um) not in (int,float) or not 0<width_um<pitch:
        raise ValueError("Stripe width must be positive and smaller than the pitch")
    return dict(periods=periods,width_um=float(width_um))


def solve(record,*,fixed_periods=None,fixed_width=None):
    """Minimise the worst band imbalance, including half a machining step of variation.

    Independent lines. Use the measured hits, unpolarised chief-ray Fresnel
    powers and the Studio mirror material. The rear fold is also aluminium.
    Keep ghost power separate from the primary ray. This estimate ignores
    spatial interference, diffraction and subsequent stops.
    """
    from studio_materials import transport_row
    metal=float(transport_row("aluminum_mirror")["albedo"][0])
    rows=np.asarray(record["plate_samples"])
    rows=rows[rows[:,0]==0]
    sources=list(record["sources"])
    lines=[]
    for i,source in enumerate(sources):
        hits=rows[rows[:,1]==i]
        if len(hits)<2 or hits[:,4].sum()<=0:
            raise ValueError("Wait for more splitter arrivals on "+source)
        lane,=np.unique(hits[:,2].astype(int))
        glass=SPLITTER.measure(record["lanes_m"][lane])
        r=np.mean(glass["primary_sp"])
        t=np.mean(glass["through_sp"])
        lines.append((hits[:,3]*1e6,hits[:,4]/hits[:,4].sum(),r,t))
    best=None
    for periods in ([fixed_periods] if fixed_periods is not None else range(16,65)):
        pitch=2.e6*SPLITTER.half_height_m/periods
        # One-micron fabrication grid. Keep both the land and gap >= 20 µm.
        widths=np.array([fixed_width]) if fixed_width is not None else np.arange(20.,pitch-20.+1.e-9)
        widths=widths[(widths>=20.)&(widths<=pitch-20.+1.e-9)]
        if len(widths)==0:
            continue
        trial=widths[:,None]+np.array([-.5,0.,.5])
        ratios=[]
        for y,w,r,t in lines:
            edge=2*np.abs((y+SPLITTER.half_height_m*1e6)%pitch-pitch/2)
            order=np.argsort(edge)
            cover=np.r_[0.,np.cumsum(w[order])][np.searchsorted(edge[order],trial)]
            reflected=metal*cover+r*(1-cover)
            transmitted=t*(1-cover)*metal
            ratios.append(reflected/(reflected+transmitted))
        error=np.abs(np.asarray(ratios)-.5)
        # Do not choose a narrow winning interval between a few isolated
        # ray hits. Also test illumination uniform over a complete period.
        fill=trial/pitch
        shelf=np.array([(metal*fill+r*(1-fill))/(metal*fill+(r+t*metal)*(1-fill))
                        for _,_,r,t in lines])
        worst=np.maximum(error.max(axis=(0,2)),np.abs(shelf-.5).max(axis=(0,2)))
        mean=error.mean(axis=(0,2))
        j=np.lexsort((mean,worst))[0]
        score=(worst[j],mean[j])
        if best is None or score<best[0]:
            best=(score,dict(splitter=texture(periods,widths[j].item()),pitch_um=pitch,
                predicted_pickoff={name:float(a[j,1]) for name,a in zip(sources,ratios)},
                max_error=float(score[0]),incident=len(rows),roots=record["roots"]))
    if best is None:
        raise ValueError("No fit leaves a 20 µm land and a 20 µm gap with these locks")
    return best[1]


DOF={"common_um":"Both slides","spacing_um":"Separation",
     "p_fast":"Pickoff fast","p_slow":"Pickoff slow",
     "t_fast":"Through fast","t_slow":"Through slow",
     "periods":"Stripe count","width_um":"Stripe width"}
AXES=tuple(DOF)[2:6]


def fit_settings(record,settings,free,goal="card",offset_mm=(0.,0.)):
    """Fit only enabled mechanical variables. Hold the receiver, wheel
    prescriptions and all incoming illumination fixed. Return a proposal."""
    from drone_mirror_block import TRIM_MM,EYES,mirror_poses,translations,FACE,X,Z
    from drone_coincidence import POLE
    from drone_scan_head import MirrorSurface,bounce,mirror_basis
    from scipy.optimize import minimize
    if (not isinstance(free,list) or not free or not all(isinstance(k,str) and k in DOF for k in free)
            or len(set(free))!=len(free)):
        raise ValueError("Unlock one or more distinct mirror controls")
    if settings["route"]!="both" or not settings["wheels"] or not settings["cased"]:
        raise ValueError("Seat the dual plate and paired mirror block first")
    if goal not in ("card","marks") or not isinstance(offset_mm,(tuple,list)) or len(offset_mm)!=2 or not all(
            type(x) in (int,float) and np.isfinite(x) for x in offset_mm):
        raise ValueError("Choose the card or mark plane and two finite offsets")
    changes={}
    result=dict(free=free,changes=changes)
    if "width_um" in free or "periods" in free:
        existing=settings["splitter"]
        if existing=="bare" and not {"width_um","periods"}<=set(free):
            raise ValueError("The bare plate has no stripes. Unlock both texture controls for the first fit.")
        if existing=="ruled":
            count=RULING["periods"]
            existing=dict(periods=count,width_um=RULING["fill"]*2*SPLITTER.half_height_m*1e6/count)
        fitted=solve(record,fixed_periods=None if "periods" in free else existing["periods"],
                        fixed_width=None if "width_um" in free else existing["width_um"])
        changes["splitter"]=fitted["splitter"]
        result["texture"]=fitted
    # Use the same optical pivots, local axes and finite mirror surfaces as
    # the installed scanner. Fit convergence and clearance, never spot size.
    move=[k for k in free if k not in ("periods","width_um")]
    if not move:
        return result
    x=record["target_x_m"]/MM if goal=="card" else POLE+settings["mark_mm"]
    target=np.array(offset_mm,dtype=float)
    angles=(settings["fast_deg"],settings["slow_deg"])
    base=mirror_poses(angles)
    state=dict(zip(AXES,settings["trim_deg"]))
    state.update(common_um=settings["common_um"],spacing_um=settings["spacing_um"])
    travel=TRIM_MM*1000
    limits={"common_um":(-travel,travel),"spacing_um":(-2*travel,2*travel)}
    for name,axis,limit in zip(AXES,(*base["pickoff"],*base["through"]),(1.,1.4,1.,1.4)):
        limits[name]=(-limit-axis,limit-axis)
    scale=np.array([limits[key][1]-limits[key][0] for key in move])
    def config(v):
        return {**state,**dict(zip(move,v*scale))}
    def room(v):
        a=config(v)
        return np.array([travel-abs(a["common_um"]+k*.5*a["spacing_um"]) for _,k in EYES])/travel
    surface=MirrorSurface(r_max=.0033)
    def cast(a):
        poses=mirror_poses(angles,trim_deg=[a[key] for key in AXES])
        hits=[]
        for eye,k in EYES:
            z=k*BAND+(a["common_um"]+k*.5*a["spacing_um"])*.001
            ox=PICK if k==1 else FOLD
            pivot=MM*(ox*X+z*Z)
            basis=mirror_basis((X-k*Z)/np.sqrt(2),*poses[eye])
            p,d,_=bounce(surface,basis,pivot,ox*MM*X,k*Z)
            def cross(t):
                return (p/MM+d*(t-ox)/d[0])[1:]
            hits.append([cross(x)-target,cross(FACE)-[0.,k*BAND]])
        return np.array(hits)
    v0=np.array([state[key] for key in move])/scale
    bounds=[np.array(limits[key])/q for key,q in zip(move,scale)]
    from drone_front_index import CLEAR
    clear=CLEAR if settings.get("index","standard")!="standard" else 2.61
    def cost(v):
        # A chief ray anywhere inside the bore is legal. Pulling it back
        # to the mechanical centre biases even a reachable convergence.
        return float((cast(config(v))[:,0]**2).sum())
    def clearance(v):
        return clear**2-(cast(config(v))[:,1]**2).sum(axis=1)
    optimum=minimize(cost,v0,method="SLSQP",bounds=bounds,
        constraints=[{"type":"ineq","fun":room},{"type":"ineq","fun":clearance}],
        options=dict(ftol=1.e-12,maxiter=150))
    if not optimum.success or cost(optimum.x)>cost(v0):
        raise ValueError("No improving mechanical fit within the unlocked travel")
    fitted=config(optimum.x)
    for key in move:
        if key not in AXES:
            changes[key]=float(fitted[key])
    if set(AXES)&set(move):
        changes["trim_deg"]=[float(fitted[k]) for k in AXES]
    translations(fitted["common_um"],fitted["spacing_um"])
    before,after=cast(state),cast(fitted)
    result.update(target_mm=[float(x),*target.tolist()],
        initial_miss_mm=np.linalg.norm(before[:,0],axis=1).tolist(),
        final_miss_mm=np.linalg.norm(after[:,0],axis=1).tolist(),
        front_offset_mm=np.linalg.norm(after[:,1],axis=1).tolist(),
        chief_separation_mm=float(np.linalg.norm(after[0,0]-after[1,0])))
    return result
