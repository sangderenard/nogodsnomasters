"""Opt-in Phong finder and simultaneous keyed film for the held bench pose.

The Phong preview is a chief-ray view of the card. The overlay is a separate
measurement through the real pupil. Neither is substituted for the other.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from drone_rgb_finder import (scientific_film,witness_return,keyed_exposure,
                              SIDE,PITCH,BALL,POLE,VIEW,vm)
from scatter_return import _mesh


def pose_request(config,head,eye_name=None):
    from dark_studio_beams import _studio_surface_row
    from studio_materials import entry
    from studio_witness import witness_node
    card=witness_node(head)
    # +X looking out of the head is -Z in Studio. Keep Y up.
    change = np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
    tri = _mesh(head,card)@change.T
    lo = tri.min(axis=(0,1))
    hi = tri.max(axis=(0,1))
    mat = card["material"]
    geo = dict(vertices=tri.ravel().tolist(),material_ids=[0]*len(tri),
               material_names=[entry(mat)["studio"]],pbr=_studio_surface_row(mat).tolist())
    digest = hashlib.sha256(json.dumps(geo,separators=(",",":")).encode()).hexdigest()
    asset = dict(digest=digest,source_sha256=digest,name="finder-witness",geometry=geo)
    settings = deepcopy(config["settings"])
    settings["scene"] = dict(placement="replace",source_asset=digest,width=3.,material_mode="studio-catalogue")
    unit = config["unitM"]
    scale = unit*settings["scene"]["width"]/(hi[0]-lo[0])
    origin = np.asarray(config["objectCenter"])+[0,unit*config["replaceY"],0]
    ref = (lo+hi)/2
    ref[1] = lo[1]
    pole,axis=POLE,VIEW
    if eye_name is not None:
        optic,=(n["optic"] for n in head["nodes"] if n.get("part_role")=="finder-objective" and n.get("eye")==eye_name)
        pole=np.asarray(optic["vertex_m"])-head["calibration_origin_m"]
        axis=np.asarray(optic["axis"])
    raw_eye = change@pole
    eye = origin+scale*(raw_eye-ref)
    direction = change@axis
    focus = scale*(hi[2]-raw_eye[2])/direction[2]
    # First-order field of the stock ball at the reference wavelength.
    index = vm.glass("N-BK7").index(np.array([532e-9]))[0]
    efl = index*BALL/(2*(index-1))
    fov = 2*np.arctan(.5*SIDE*PITCH/efl)
    focal = 12/np.tan(fov/2)
    settings["camera"] = dict(eye_m=eye.tolist(),target_m=(eye+focus*direction).tolist(),
        fov_degrees=float(np.degrees(fov)),aperture_radius_m=focal/22000,focus_distance_m=focus,
        photographic=dict(lens="custom",focal_mm=focal,f_number=11,focus_mm=1000*focus,back=dict(key="full_frame")))
    return dict(schema="turing.studio-agent-request.v1",operation="phong",settings=settings,
        objAssets=[asset],phong=dict(width=96,height=96,reference_lights=True,exposure_stops=0.))


def capture(head,record,*,eye=None):
    """Build once per pose. Preserve individual unit-input images and exact lane labels."""
    film,response = scientific_film(record["lanes_m"])
    images,bands = witness_return(head,record,eye=eye)
    return images,bands,response


def readout(captured,powers,*,ambient=0.,duration=.08):
    from camera_software.exposure_timing import CameraExposureScheduler
    from thick_lens_focus_lab import CameraLightBurstConfig,ImagePlateConfig
    images,bands,response = captured
    source = np.zeros((SIDE,SIDE,len(response)))
    for image,band,level in zip(images,bands,powers,strict=True):
        if band>=0:
            source[:,:,band] += image*level
    burst = CameraLightBurstConfig(stages=2,exposure_time_s=duration,duty_cycle=.5,energy_scale=1.)
    scene = SimpleNamespace(camera_light_burst=burst,image_plate=ImagePlateConfig(),subject_time_s=0.)
    frame = CameraExposureScheduler(camera_id="finder").begin_frame(scene)
    return keyed_exposure(source,ambient,frame,response)


class Finder:
    """Lazy, single-flight Studio context. The browser requests at most one frame at a time."""
    def __init__(self,path):
        from meowdoku.studio_phong import StudioPhongSettingsHost
        self.config = json.loads(Path(path).read_bytes())
        self.host = StudioPhongSettingsHost(**{k:self.config[k] for k in ("chrome","assets","modules","defaults")})
        self.key = self.captured = None

    def view(self,key,head,record,levels):
        if key!=self.key:
            eyes=[n.get("eye") for n in head["nodes"] if n.get("part_role")=="finder-objective"]
            self.captured={eye:capture(head,record,eye=eye) for eye in eyes}
            self.key = key
        views={eye:self.image(head,record,levels,eye) for eye in self.captured}
        if None in views:
            return views[None]
        return dict(views["through"],eyes=views)

    def image(self,head,record,levels,eye):
        film = readout(self.captured[eye],levels)
        # The film tracks the laser. Render only the low-resolution context
        # on the slower request path. Closed finder is dark on both outputs.
        dark = record["wheels"][1]=="dark" or any(
            n.get("part_role")=="microshutter" and n.get("channel")=="finder_"+str(eye)
            and n.get("closed") for n in head["nodes"])
        if dark:
            film=np.zeros_like(film)
        rgb = None if dark else self.host.render(pose_request(self.config,head,eye))["blob"]
        return dict(rgb=rgb,lanes_nm=(record["lanes_m"]*1e9).tolist(),
            signal=film.sum((0,1)).tolist(),gain=self.captured[eye][2].tolist(),
            keyed=film.sum(2)[::-1,::-1].tolist())
