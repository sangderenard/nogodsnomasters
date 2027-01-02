"""Project a coherent micro-aperture array onto the card, then expose the receiver."""
from contextlib import ExitStack
import json
from pathlib import Path
import numpy as np
from drone_optical_bench import setup, bodies, trace, axial, z, solve_drive, illumination, kit
from scatter_fiber import packet, unpack
from scatter_return import Exposure
from studio_materials import transport_row


def project(doc,n=320):
    from camera_designer.wave_t4_calibrations import rs_quadrature
    solve_drive(doc,{0:1.})
    _,wavelengths,gains = illumination(doc)
    source, = (node["emitter"] for node in doc["nodes"] if node["placement"]=="laser_green" and "emitter" in node)
    card, = (node for node in doc["nodes"] if node["placement"]=="sensor_card" and "sensor" in node)
    port, = (p for p in card["ports"] if p["port_role"]=="sensor-face")
    plate, = (node for node in doc["nodes"] if node.get("part_role")=="diffracting-mask")
    centre = np.asarray(port["position"])-doc["calibration_origin_m"]
    mask = np.asarray(plate["reference_position"])-doc["calibration_origin_m"]
    np.testing.assert_allclose(np.asarray(source["face_center_m"])[:2]-doc["calibration_origin_m"][:2],
                               mask[:2],atol=1e-12)
    area_side = 2*port["radius_m"]
    axis = ((np.arange(n)+.5)/n-.5)*area_side
    xy = np.stack(np.meshgrid(axis,axis),-1).reshape(-1,2)+centre[:2]
    apertures = plate["apertures"]
    width,pitch,count = (apertures[k] for k in ("width_m","pitch_m","side"))
    line = pitch*(np.arange(count)-(count-1)/2)
    holes = np.stack(np.meshgrid(line,line),-1).reshape(-1,2)
    nodes,weight = np.polynomial.legendre.leggauss(4)
    q = np.stack(np.meshgrid(nodes,nodes),-1).reshape(-1,2)*width/2
    samples = (holes[:,None,:]+q).reshape(-1,2)
    weights = np.tile(np.outer(weight,weight).ravel()*width**2/4,len(holes))
    field = rs_quadrature(xy-mask[:2],samples,weights,centre[2]-mask[2],wavelengths[0])
    irradiance = kit("cps_power_w")*gains[0]/(np.pi*(source["beam_diameter_m"]/2)**2)
    image = (np.abs(field)**2*irradiance*(area_side/n)**2).reshape(n,n)
    if not 0<image.sum()<=irradiance*weights.sum():
        raise ValueError("Power imbalance at the receiving card")
    rho = transport_row(card["material"])["albedo"][1]
    return image,xy,centre,wavelengths,float(rho),area_side,float(irradiance*weights.sum())


def shoot(doc,body,card,lookup,seed):
    image,xy,centre,waves,rho,size,passed = card
    from camera_designer.parametric_surfaces import SensorSurface
    rng = np.random.default_rng(seed)
    n = 131072
    locations = rng.choice(len(xy),n,p=image.ravel()/image.sum())
    samples = xy[locations]+(rng.random((n,2))-.5)*size/len(image)
    source = np.column_stack([samples,np.full(n,centre[2])])
    # Importance sample the measured entrance pupil. A full stop-width margin
    # admits the off-axis bundle. The actual stop clips each refracted path.
    radial = np.linalg.norm(samples,axis=1)
    theta = np.degrees(np.arctan2(radial,centre[2]))
    aimed = np.interp(theta,lookup[:,0],lookup[:,5])
    pupil = -samples/radial[:,None]*aimed[:,None]
    phi = rng.uniform(0.,2*np.pi,n)
    radius = .00043
    front = pupil+radius*np.sqrt(rng.random((n,1)))*np.column_stack([np.cos(phi),np.sin(phi)])
    ids,p,d,power = trace(doc,body,source,front,waves[0],seed)
    screen = SensorSurface(z_pos=-axial(doc,"optical-detector"),r_max=z.IMAGE)
    t,hit,_ = screen.intersect_batch(p,d)
    ok = np.isfinite(t)&(t>0.)&(np.linalg.norm(hit[:,:2],axis=1)<z.IMAGE)
    travel2 = centre[2]**2+((samples-front)**2).sum(1)
    incidence2 = centre[2]**2/travel2
    flux = image.sum()/n*rho*incidence2*radius**2/travel2
    # Invert the native sensor coordinates once, as a photographic back does.
    uv = hit[ok,:2]*[-1,1]
    pos = np.floor((uv/z.IMAGE+1)*.5*z.SIDE).astype(int)
    watts = np.zeros((1,z.SIDE,z.SIDE))
    counts = np.zeros_like(watts,dtype=np.int32)
    np.add.at(watts[0],(pos[:,1],pos[:,0]),power[ok]*flux[ids[ok]])
    np.add.at(counts[0],(pos[:,1],pos[:,0]),1)
    return Exposure(waves,watts,counts,image[None],n,len(ids))


def run(out):
    result = []
    for order,zoom in enumerate((0.,1.)):
        with np.load(out/f"field-{zoom}-0.1.npz") as f:
            focus,rows = float(f["focus_m"]),f["rows"]
        doc=setup(.1,zoom,focus)
        card=project(doc)
        print("card",card[0].sum(),card[-1],flush=True)
        with ExitStack() as stack:
            exposure = shoot(doc,bodies(doc,stack),card,rows,112+order)
        record = unpack(packet(exposure,order+1))
        np.testing.assert_array_equal(exposure.watts,record["watts"])
        np.savez_compressed(out/f"image-{order}.npz",**record,card_w=card[0],focus_m=focus,field=rows)
        result.append(dict(zoom=zoom,detector_mm=focus*1e3,card_m=float(card[2][2]),
            behind_mask_w=card[-1],incident_w=float(card[0].sum()),received_w=float(exposure.watts.sum()),
            received_samples=int(exposure.samples.sum()),active_pixels=int((exposure.samples>0).sum())))
        print(result[-1],flush=True)
    (out/"diffraction.json").write_text(json.dumps(result,indent=2))


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
