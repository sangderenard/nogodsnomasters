"""Direct-detection work camera on the mining head. SI units, float64.

A packet carries the fraction of an indexed pen's initial light that reached
the work plane. The witness is a Lambertian card with specified reflectance.
Only actual arrivals at the active die are counted. No phase or scene colors.
"""
from contextlib import ExitStack, closing

import numpy as np

from drone_optical_bench import bodies, trace, disc, vm, z, _mesh
from drone_rgb_registration import TARGET_M, STOP_RADIUS_M


def image(doc, packets, *, diffuse, seed=1234):
    """One monochrome exposure per detent. Also bin the same rays at survey pitch."""
    origin=np.array(z.part(doc,"receiver-objective")["reference_position"])
    plane=doc["work_plane_m"]
    if plane!=TARGET_M[2] or plane<=origin[2]:
        raise ValueError("The projector and the contact plane disagree")
    doc=dict(doc,calibration_origin_m=origin)
    sensor=z.part(doc,"optical-detector")
    spec=sensor["sensor"]
    width,height=spec["readout"]
    pitch=spec["pitch_m"]
    face,=(p for p in sensor["ports"] if p["port_role"]=="sensor-face")
    depth=face["position"][2]-origin[2]
    if not np.isfinite(diffuse) or not 0<=diffuse<=1:
        raise ValueError("Card reflectance outside [0,1]")
    clip={"contact-strut","surface-feeler","work-standoff","accessory-register",
          "objective-keeper","work-barrel","rgb-projector-sleeve"}
    mask=[_mesh(doc,n) for n in doc["nodes"] if n["part_role"] in clip]
    rng=np.random.default_rng(seed)
    with ExitStack() as stack:
        blocker=stack.enter_context(closing(vm.Body(np.concatenate(mask),closed=False)))
        glasses=bodies(doc,stack)
        radius=z.part(doc,"receiver-objective")["optic"]["clear_m"]
        # Sample the apparent entrance pupil efficiently. Find its centre from
        # a pilot fan through the actual cup. A full-pupil mixture keeps every
        # possible entry point in support, including aberrated edge rays.
        pilot=disc(16384,radius)
        ref=TARGET_M-origin
        ids,*_=trace(doc,glasses,ref,pilot,532.e-9,seed)
        if len(ids)<3:
            raise ValueError("No usable pupil at the work plane")
        scale=pilot[ids,0].mean()/ref[0]
        window=z.part(doc,"receiver-stop")["aperture_m"]
        for k,packet in enumerate(packets):
            wave=packet["wavelength_nm"]*1.e-9
            samples=packet["hits_m"]
            card=np.column_stack((samples,np.full(len(samples),plane)))-origin
            start=packet["exit_m"]-origin
            step=card-start
            distance=np.linalg.norm(step,axis=1)
            clear=blocker.nearest(start,step/distance[:,None])[1]>distance
            centres=scale*card[:,:2]
            full=rng.random(len(card))<.05
            r=np.sqrt(rng.random(len(card)))*np.where(full,radius,window)
            angle=rng.uniform(0,2*np.pi,len(card))
            aim=r[:,None]*np.column_stack((np.cos(angle),np.sin(angle)))
            aim[~full]+=centres[~full]
            near=np.linalg.norm(aim-centres,axis=1)<=window
            inv_area=.05/radius**2+.95*near/window**2
            step=np.column_stack((aim,np.zeros(len(aim))))-card
            distance=np.linalg.norm(step,axis=1)
            visible=blocker.nearest(card,step/distance[:,None])[1]>distance
            valid=np.flatnonzero(clear & visible & (np.linalg.norm(aim,axis=1)<radius))
            if len(valid):
                ray,pos,d,power=trace(doc,glasses,card[valid],aim[valid],wave,seed+1+k)
                t=(depth-pos[:,2])/d[:,2]
                keep=(t>0)&np.isfinite(t)
                landing=pos[keep,:2]+t[keep,None]*d[keep,:2]
                i=valid[ray[keep]]
                # Lambert cosine and pupil foreshortening, with the pi in
                # the radiance cancelling the pi in the disk sampling PDF.
                weight=(packet["fraction"][i]*diffuse*power[keep]*card[i,2]**2
                        /(distance[i]**4*inv_area[i]))
            else:
                landing,weight=np.empty((0,2)),np.empty(0)
            def readout(nx,ny,step,round_chip=False):
                # Physical image inversion. Display with the workpiece upright.
                rc=np.floor(landing[:,[1,0]]*[1.,-1.]/step+[ny/2,nx/2]).astype(int)
                use=((rc>=0)&(rc<[ny,nx])).all(axis=1)&(weight>0.)
                if round_chip:
                    use &= np.linalg.norm(landing,axis=1)<=z.IMAGE
                film=np.zeros((ny,nx))
                np.add.at(film,tuple(rc[use].T),weight[use])
                return film,int(use.sum())
            film,count=readout(width,height,pitch)
            survey,_=readout(z.SIDE,z.SIDE,2*z.IMAGE/z.SIDE,True)
            yield dict(color=packet["color"],wavelength_nm=packet["wavelength_nm"],
                       card=len(card),outbound_blocked=int((~clear).sum()),
                       return_blocked=int((clear & ~visible).sum()),detected=count,
                       relative_signal=float(film.sum()),film=film,survey=survey)


def inspection_limit(wave_m,range_m):
    """Ideal first Airy minimum on axis, with a filled, unobstructed aperture."""
    if not np.isfinite([wave_m,range_m]).all() or min(wave_m,range_m)<=0:
        raise ValueError("Expected positive wavelength and working distance")
    return .61*wave_m/np.sin(np.arctan2(STOP_RADIUS_M,range_m))


def work_camera(zoom, diffuse, *, side=512, mask="qr"):
    """Dark Table work-plane trial. Return three registered monochrome frames."""
    import base64
    from io import BytesIO
    from PIL import Image
    from drone_mining_head import head
    from drone_rgb_registration import capture
    from drone_range_focus import radius
    from drone_contact_cap import contacts
    if type(zoom) is not int or zoom not in (0,1):
        raise ValueError("Choose the wide or long detent")
    if type(diffuse) not in (float,int) or not 0<=diffuse<=1:
        raise ValueError("Expected the card's diffuse reflectance from 0 to 1")
    doc=head(zoom=zoom,mask=mask).build_graph()
    trial=contacts(doc)
    packets=list(capture(side=side,mask=mask))
    bands=list(image(doc,packets,diffuse=diffuse))
    for band,packet in zip(bands,packets,strict=True):
        xy,w=packet["hits_m"],packet["fraction"]
        centre=np.average(xy,axis=0,weights=w)
        radii=np.linalg.norm(xy-centre,axis=1)
        band.update(card_centre_m=centre.tolist(),card_r80_m=radius(radii,w))
    film=np.stack([b.pop("film") for b in bands])
    survey=np.stack([b.pop("survey") for b in bands])
    raw=BytesIO()
    np.savez_compressed(raw,film=film,survey=survey,
                        wavelength_nm=[b["wavelength_nm"] for b in bands],
                        diffuse=diffuse,zoom=zoom,mask=mask)
    # One common display gain. No per-channel white balancing, smoothing,
    # upsampling or addition of the outbound reticle to a return frame.
    mono=film.sum(axis=0)
    rows,cols=np.nonzero(mono)
    window=None
    if len(rows):
        window=[int(cols.min()),int(rows.min()),int(cols.max()-cols.min()+1),int(rows.max()-rows.min()+1)]
    high=float(np.percentile(mono[mono>0.],99.8)) if mono.any() else 1.
    def preview(plane):
        buf=BytesIO()
        Image.fromarray(np.uint8(255*np.sqrt(np.clip(plane/high,0.,1.)))).save(buf,format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii")
    return dict(schema="mining-work-camera-v1",zoom=zoom,diffuse=diffuse,mask=mask,
                supported=trial["supported"],bands=bands,window=window,
                preview=[preview(mono),*map(preview,film)],
                focus_m=z.part(doc,"optical-detector")["image_distance_m"],
                readout=z.part(doc,"optical-detector")["sensor"]["readout"],
                raw=base64.b64encode(raw.getvalue()).decode("ascii"))
