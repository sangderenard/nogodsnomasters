"""Clip-on two-reflection steering head for the five-arm projector.

The first flat carries the camera raster. The second restores the forward
boresight. Distances on the tuner use the unfolded optical path in air.
"""
import numpy as np
from camera_designer.parametric_surfaces import MirrorSurface
from connector_bin import _box, _lathe
from light_table_parts import _machine
from light_table_scene import Placement, compose
from scatter_cluster import _seat
from scatter_mirror import X,Y,Z,_unit
from scatter_raster import fit_flat, scan_ports, mirror_basis, patch_controls, Raster

PIVOT = .022*X
OFFSET = .008*Z
NORMAL = _unit(Z-X)


def scanner(projector,angles=(0.,0.),*,finder=False,wheels=None,protected=False,driven=False,stereo=True,marks="qr",mark_mm=500.,cap="bare",index="standard",route=None,closed=(),splitter="bare",common_um=0.,spacing_um=0.,trim_deg=(0.,0.,0.,0.)):
    """Fit the standard scan flat at the conjugate of the fixed folding flat."""
    from optical_bench_parts import kinematic_mirror_mount
    if projector.focus_mm is None or projector.card_mm<35:
        raise ValueError("Select an adjustable working distance of at least 35 mm for the scan head")
    if driven:
        from drone_mirror_block import build
        if not (projector.cased and finder and wheels and projector.card_mm>=50):
            raise ValueError("The mirror block needs the cased train, both eyes and their wheels")
        return build(angles,wheels,protected,stereo,marks,mark_mm,cap,index,route,closed,splitter,common_um,spacing_um,trim_deg=trim_deg)
    m = _machine("scan-head","Shared steering head","Two folds on the focusing barrel")
    guide = projector.vertex
    bore = .00316
    clamp = _seat(m,_lathe("scan.shoe",guide,X,[(.009,bore),(.009,.00385),
        (.0114,.00385),(.0114,bore),(.009,bore)],"black_anodize",role="scanner-clamp"))
    # Keep the rails outside both clear apertures. Power and data enter from -Z.
    shoe = guide+.0102*X
    rail_end = .027
    rails = []
    for side in (-1,1):
        rail = _seat(m,_box("scan.rail"+str(side),.5*(rail_end+shoe[0])*X+side*.00423*Y+.003*Z,
            (.5*(rail_end-shoe[0]),.00036,.007),np.eye(3),"black_anodize",role="scanner-cheek"),clamp)
        rails.append(rail)
        if finder and side==-1:
            from drone_rgb_finder import mount
            mount(m,rail)
    if protected and wheels is None:
        raise ValueError("The cowl seats on the wheel housing")
    if wheels is not None:
        from drone_accessory_ring import mount
        if not finder or projector.card_mm<50:
            raise ValueError("Fit both optical paths before the accessory ring")
        mount(m,rails,wheels,protected,driven=driven)
    plate = _seat(m,_box("scan.base",PIVOT-.0038*Z,(.005,.00387,.00036),np.eye(3),
                         "black_anodize",role="scan-bridge"),clamp)
    scan_ports(plate,PIVOT+(.008-.00416)*Z)
    stock, = (p for p in kinematic_mirror_mount().parts if p.part_role=="optic")
    reflectance = stock.attributes["optic"]["reflectance"]
    flat = fit_flat(m,plate,PIVOT,NORMAL,reflectance,0)
    if np.asarray(angles).shape!=(2,) or not np.all(np.abs(angles)<=flat.attributes["axes_deg"]):
        raise ValueError("Scan command exceeds the two mechanical limits")
    basis = mirror_basis(NORMAL,*angles)
    flat.attributes.update(face_normal=basis[:,2].tolist(),lathe_axis=basis[:,2].tolist(),
                           lathe_u=basis[:,0].tolist(),pose_deg=list(angles))
    # A fixed, slightly larger clear aperture accepts the beam walk between flats.
    second = _seat(m,_lathe("scan.fold",PIVOT+OFFSET,-NORMAL,[(-.00036,0.),(-.00036,.00365),
        (0.,.00365),(0.,0.)],"aluminum_mirror",role="exit-fold",clear_radius_m=.00365,
        face_normal=(-NORMAL).tolist(),reflectance=reflectance),plate)
    for i,(at,n,inner,outer,back,part) in enumerate(((PIVOT,NORMAL,.00338,.00379,.00055,flat),
            (PIVOT+OFFSET,-NORMAL,.00365,.00379,.00036,second))):
        _seat(m,_lathe("scan.rim"+str(i),at,n,[(-back,inner),(-back,outer),(0.,outer),(0.,inner),
              (-back,inner)],"blackened_steel",role="scanner-rim"),plate)
        for side in (-1,1):
            r = (.0033,.00365)[i]
            _seat(m,_lathe(f"scan.pivot{i}.{side}",at-.00016*n,side*Y,
                 [(r,0.),(r,.00009),(.00387,.00009),(.00387,0.)],"brass",role="mirror-pivot"),part)
    return m


def station(projector,*,sync=True):
    """Fit the table's existing exposure board, clock lead, scan programmer and supply."""
    from dark_studio_bench import dark_studio_bench_placements
    from scatter_fiber import fit_readout,SOURCE
    import camera_dt
    stock,floor,deck,height = dark_studio_bench_placements()
    named = {p.name:p for p in stock}
    bx,_,bz = named["breadboard"].at_m
    from drone_five_focus import RADIUS
    centre = np.array([bx,height-RADIUS,bz-.15])
    readout = _machine(SOURCE,"Camera timing board","Readout and dt output on the bench")
    fit_readout(readout)
    parts = [named[k] for k in ("supply","programmer")]
    parts.extend([Placement("mosaic",scanner(projector),tuple(centre)),
                  Placement("receiver",readout,tuple(centre))])
    patch_controls(parts,floor+.002)
    if sync:
        parts.append(camera_dt.patch(compose(parts),floor+.002))
    doc = compose(parts)
    doc["calibration_origin_m"] = centre.tolist()
    return doc


def bounce(surface,basis,pivot,origin,d):
    t,p,n = surface.intersect(basis.T@(origin-pivot),basis.T@d)
    if not np.isfinite(t) or not np.any(n):
        return None
    return pivot+basis@p,surface.reflect(d,basis@n),float(np.linalg.norm(p))


def survey(bake,*,phase_deg=0.,clock="camera"):
    """Pass the same recorded five-colour bundle through every actual exposure pose.

    This measures field, pupil clipping and reciprocal access. It does not
    synthesize detector values or claim a completed ranging exposure.
    """
    from drone_five_projector import Projector
    from drone_range_focus import card_flights
    proj = Projector(**bake.meta["notes"]["drawing"])
    doc = station(proj)
    raster = Raster(doc,clock=clock,phase_deg=phase_deg)
    first, = raster.mirrors
    second, = (n for n in doc["nodes"] if n.get("part_role")=="exit-fold")
    def flat(node):
        surface = MirrorSurface(r_max=node["clear_radius_m"])
        at = np.asarray(node["reference_position"])-doc["calibration_origin_m"]
        return surface,at,np.asarray(node["face_normal"])
    a,pa,na = flat(first)
    b,pb,nb = flat(second)
    basis_b = mirror_basis(nb,0.,0.)
    starts,ends,power,channel = card_flights(bake)
    directions = _unit(ends-starts)
    frame,angles,barrier = raster.schedule(first)
    aims = np.full((len(frame.slices),len(starts),2),np.nan)
    radii = np.full_like(aims,np.nan)
    residual = np.full(aims.shape[:2],np.nan)
    for i,(s,tilt) in enumerate(zip(frame.slices,angles,strict=True)):
        basis_a = mirror_basis(na,*tilt)
        if not s.flash_active:
            continue
        for j,(p,d) in enumerate(zip(starts,directions,strict=True)):
            r1 = bounce(a,basis_a,pa,p,d)
            if r1 is None:
                continue
            q,v,radii[i,j,0] = r1
            r2 = bounce(b,basis_b,pb,q,v)
            if r2 is None:
                continue
            h,w,radii[i,j,1] = r2
            t = (proj.card_mm*.001-OFFSET[2]-h[0])/w[0]
            if t<=0:
                continue
            card = h+t*w
            aims[i,j] = (card-OFFSET)[1:]
            # Check both finite pupils on a geometrically reciprocal return.
            # Only the extreme poses and neutral crossing need the repeat trace.
            if i in (0,len(frame.slices)-1,len(frame.slices)//2) or i%32 in (7,23):
                r = bounce(b,basis_b,pb,card,-w)
                if r is None:
                    raise ValueError("Reverse path missed the fixed fold")
                r = bounce(a,basis_a,pa,*r[:2])
                if r is None:
                    raise ValueError("Reverse path missed the moving flat")
                pos,ray,_ = r
                residual[i,j] = np.linalg.norm(pos+ray*((p[0]-pos[0])/ray[0])-p)
    raster.coordinator.finish_frame()
    names = bake.meta["sources"]
    measurements = {}
    for k,name in enumerate(names):
        own = channel==k
        good = np.isfinite(aims[:,own,0])
        weights = good*power[own]
        total = weights.sum(1)
        if np.any(total<=0):
            raise ValueError("Entire channel is missing for a scan interval")
        centre = np.nansum(aims[:,own]*weights[:,:,None],1)/total[:,None]
        measurements[name] = dict(input_rays=int(own.sum()),min_pass=int(good.sum(1).min()),
            min_fraction=float(total.min()/power[own].sum()),span_mm=(np.ptp(centre,axis=0)*1000).tolist())
    stats = dict(clock=raster.clock,slices=len(angles),duration_s=frame.t1-frame.t0,
        max_footprint_mm=(np.nanmax(radii,axis=(0,1))*1000).tolist(),
        clear_radii_mm=[a.r_max*1000,b.r_max*1000],channels=measurements,
        max_retrace_error_m=float(np.nanmax(residual)),retrace_count=int(np.isfinite(residual).sum()))
    return stats,dict(angles_deg=angles,times_s=raster.times[0],aims_m=aims,power=power,
                      channel=channel,pupil_radii_m=radii,retrace_error_m=residual)


def scan_card(bake):
    """Actual Dark Studio flights from the second flat to the shifted witness."""
    from drone_range_focus import radius
    bake.verify()
    notes = bake.meta["notes"]
    if notes.get("scan_deg") is None or not notes["witness"]:
        raise ValueError("Fit both steering flats and the witness")
    target = (notes["drawing"]["card_mm"]*.001-np.linalg.norm(OFFSET))*X+OFFSET
    rows = []
    for _,_,path in bake.chunks():
        with np.load(path) as rays:
            p = rays["start_m"].astype(float)-PIVOT-OFFSET
            q = rays["end_m"].astype(float)-target
            # Reflected flight origins are advanced off the face by the
            # native tracer. Recover the actual boundary from the ray line.
            d = rays["end_m"].astype(float)-rays["start_m"].astype(float)
            d = np.divide(d,np.linalg.norm(d,axis=1)[:,None],out=np.zeros_like(d),where=np.any(d,axis=1)[:,None])
            step = np.divide(p@NORMAL,d@NORMAL,out=np.full(len(p),np.inf),where=(d@NORMAL)!=0)
            along = (np.abs(q[:,0])<1.e-7)&(d[:,0]>0)&(step>=0)&(step<.00036)
            hit = along.copy()
            hit[along] = np.linalg.norm(p[along]-step[along,None]*d[along],axis=1)<.00365
            rows.append(np.column_stack([q[hit,1:]*1000,rays["power"][hit],rays["source"][hit]]))
    data = np.vstack(rows)
    result = {}
    for k,name in enumerate(bake.meta["sources"]):
        seen = data[data[:,3]==k]
        if not len(seen):
            raise ValueError("No direct card hits from "+name)
        centre = np.average(seen[:,:2],axis=0,weights=seen[:,2])
        result[name] = dict(count=len(seen),centroid_mm=centre.tolist(),
                        r80_mm=radius(np.linalg.norm(seen[:,:2]-centre,axis=1),seen[:,2]))
    return dict(roots=bake.rays_traced(),channels=result,scan_deg=notes["scan_deg"],
                drawing=notes["drawing"],target_m=target.tolist(),datum="each channel centroid")
