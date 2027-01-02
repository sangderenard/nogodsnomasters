"""Conservative full-revolution clearance bounds for one deployed grasper pose."""
import numpy as np
from vehicle_mesh import _node_solid_geometry


def _envelope(triangles):
    # Every point of a triangle projects at least as far as its least
    # projected vertex. Use one radial supporting direction per triangle.
    xz = triangles[:,:,[0,2]]
    direction = xz.mean(axis=1)
    direction /= np.linalg.norm(direction,axis=1)[:,None]
    return np.sum(xz*direction[:,None],axis=-1)


def _outside_in_slab(triangles,low,high):
    # Convex radius reaches a maximum at a clipped vertex. Include edge
    # crossings of both slab boundaries even on very long leg cylinders.
    p = triangles.reshape(-1,3)
    q = np.roll(triangles,1,axis=1).reshape(-1,3)
    candidates = [p[(p[:,1]>=low)&(p[:,1]<=high)]]
    for y in (low,high):
        hit = (p[:,1]<y)&(q[:,1]>y) | (p[:,1]>y)&(q[:,1]<y)
        a,b = p[hit],q[hit]
        candidates.append(a+(b-a)*((y-a[:,1])/(b[:,1]-a[:,1]))[:,None])
    points = np.vstack(candidates)
    return np.linalg.norm(points[:,[0,2]],axis=1).max(initial=-np.inf)


def _common_slabs(y,radius,fixed):
    """Bound both parts at the SAME heights, including long inclined links.

    Radius here is a linear supporting projection on each moving triangle.
    Its minimum after a horizontal cut is attained at a clipped vertex.
    Every slab is covered, including both boundaries. No clearance allowance.
    """
    p = np.stack([y,radius],axis=2).reshape(-1,2)
    q = np.roll(np.stack([y,radius],axis=2),1,axis=1).reshape(-1,2)
    bounds = np.linspace(y.min(),y.max(),17)
    gap = np.inf
    for low,high in zip(bounds[:-1],bounds[1:]):
        outer = _outside_in_slab(fixed,low,high)
        if not np.isfinite(outer):
            continue
        inner = p[(p[:,0]>=low)&(p[:,0]<=high),1].min(initial=np.inf)
        for h in (low,high):
            hit = (p[:,0]<h)&(q[:,0]>h) | (p[:,0]>h)&(q[:,0]<h)
            a,b = p[hit],q[hit]
            edge = a[:,1]+(b[:,1]-a[:,1])*(h-a[:,0])/(b[:,0]-a[:,0])
            inner = min(inner,edge.min(initial=np.inf))
        gap = min(gap,inner-outer)
    return float(gap)


def survey(doc,*,witnesses=None):
    nodes = doc["nodes"]
    ring, = (p for p in nodes if p.get("part_role")=="grasper-carrier")
    hub = np.asarray(ring["reference_position"])
    def mesh(p):
        return _node_solid_geometry(p)[0].astype(np.float64).reshape(-1,3,3)-hub
    arms = [p for p in nodes if ".grasper_" in p["identity"]]
    track = [ring]+[p for p in nodes if p.get("part_role")=="bearing-index"]
    lift = [p for p in nodes if p.get("part_role") in ("lift-yoke","lift-boss","lift-saddle")
            or p.get("thruster_id","").startswith("lift_")]
    if len(arms)!=24 or len(lift)!=16 or len(track)!=25:
        raise ValueError("Survey needs the full set of carriers, arms and lift mounts")
    fixed = {"lift":lift,"bells":[p for p in lift if p.get("thruster_id")],
             "gear":[p for p in nodes if ".leg_" in p["identity"] and p["placement"]=="craft"],
             "stand":[p for p in nodes if p["identity"].startswith("craft/stand.")],
             "dock":[p for p in nodes if not p.get("feedback_assembly") and
                     (".dock_" in p["identity"] or ".socket_" in p["identity"])]}
    arms.extend(p for p in nodes if p.get("feedback_assembly")=="arms")
    track.extend(p for p in nodes if p.get("feedback_assembly")=="rim")
    for group in ("gear","lift","dock"):
        fixed[group].extend(p for p in nodes if p.get("feedback_assembly")==group)
    fixed["train"] = [p for p in nodes if ".pod" in p["identity"] and p.get("part_role")=="cargo-cylinder"]
    fixed_mesh = {key:np.vstack([mesh(p) for p in items]) for key,items in fixed.items() if items}
    bounds = {}
    for group,moving in (("track",track),("arms",arms)):
        for p in moving:
            tri = mesh(p)
            y = tri[:,:,1]
            radius = _envelope(tri)
            for other,f in fixed_mesh.items():
                r = _outside_in_slab(f,y.min(),y.max())
                if np.isfinite(r):
                    key = group+"_"+other
                    gap = float(radius.min()-r)
                    if gap<=0 or (other=="gear" and p.get("part_role")=="actuator-harness"):
                        gap = _common_slabs(y,radius,f)
                    if witnesses is not None and gap < bounds.get(key,np.inf):
                        witnesses[key] = (p["identity"],max(fixed[other],key=lambda q:
                            _outside_in_slab(mesh(q),y.min(),y.max()))["identity"])
                    bounds[key] = min(bounds.get(key,np.inf),gap)
            for bell in fixed["bells"]:
                # Continue the outer flare line past the lip as a geometric
                # screening cone. No claim about actual gas dispersion.
                (_,r0),(t1,r1),(t2,r2) = bell["lathe_profile_m"][:3]
                axis = np.array(bell["lathe_axis"])
                lip = np.asarray(bell["reference_position"])-hub+t2*axis
                cant = np.arccos(-axis[1])
                spread = np.arctan2(r2-r1,t2-t1)
                top = lip[1]+r2*np.sin(cant)
                if y.min()>top: continue
                outer = np.linalg.norm(lip[[0,2]])+r2+(top-y)*np.tan(cant+spread)
                gap = float((radius-outer).min())
                bounds["flare_to_arms"] = min(bounds.get("flare_to_arms",np.inf),gap)
    if not all(v>0 for v in bounds.values()):
        raise ValueError(f"Insufficient full-rotation separation in metres: {bounds}")
    return {k:round(v*1000,3) for k,v in bounds.items()}

