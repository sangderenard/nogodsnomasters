"""Front colour finder. Sensor envelope and pitch from the OV6948 brief.
https://www.ovt.com/wp-content/uploads/2023/02/OV6948-PB-v1.7-WEB.pdf

This is a custom objective and the camera suite's generic Bayer response.
No vendor lens, read noise, spectral efficiency or video rate is inferred.
"""
from contextlib import closing
import numpy as np
from camera_software.base import CFAPattern
from camera_designer import volume_march as vm
from connector_bin import _box,_lathe
from drone_micro import BALL,ball_profile
from drone_thruster_pack import _turn
from light_table_parts import _port
from scatter_cluster import _seat,X,Y,Z
from scatter_return import _mesh

PITCH = 1.75e-6
SIDE = 200
POLE = .0274*X+.0035*Z
VIEW = _turn(Y,-10.)@X
RIGHT = np.cross(VIEW,Y)
PUPIL = .000063
BACK = .00124


def mount(m,rail):
    """The front rim of the scanner accepts a removable single-ball camera."""
    def turn(label,profile,material,role,parent,**attrs):
        return _seat(m,_lathe("finder."+label,POLE,-VIEW,profile,material,role=role,segments=64,
                               **attrs),parent)
    arm = _seat(m,_box("finder.tab",POLE-.00062*VIEW-.00228*Y,
        (.00043,.00159,.00039),[VIEW,Y,RIGHT],"black_anodize",role="finder-bracket"),rail)
    tube = turn("sleeve",[(0,.00052),(0,.00069),(.00163,.00069),(.00163,.00052),(0,.00052)],
                "black_anodize","finder-sleeve",arm)
    turn("seat",[(BALL,BALL),(BALL,.00052),(.00061,.00052),(.00061,BALL),(BALL,BALL)],
         "brass","finder-seat",tube)
    turn("foil",[(-.000015,PUPIL),(-.000015,.00069),(0.,.00069),(0.,PUPIL),(-.000015,PUPIL)],
         "blackened_steel","finder-iris",tube,aperture_m=PUPIL)
    turn("objective",ball_profile(),"N-BK7","finder-objective",tube,optic=dict(
        vertex_m=POLE.tolist(),axis=VIEW.tolist(),clear_m=BALL,thickness_m=2*BALL,
        radius_front_m=BALL,radius_back_m=-BALL))
    face = POLE-BACK*VIEW
    board = turn("pcb",[(BACK+.000232,0),(BACK+.000232,.00052),(.00163,.00052),(.00163,0)],
                 "fr4-laminate","finder-board",tube)
    pattern = CFAPattern.BAYER_RGGB()
    sensor = _seat(m,_box("finder.chip",face-.000116*VIEW,(.000116,.0002875,.0002875),
         [VIEW,Y,RIGHT],"blackened_steel",role="optical-detector",
         sensor=dict(array=[SIDE,SIDE],pitch_m=PITCH,face_normal=VIEW.tolist(),tangent=RIGHT.tolist(),
                     cfa=pattern.layout,model="OV6948 envelope",response="CFAPattern.BAYER_RGGB"),
         image_distance_m=BACK),board)
    _port(sensor,"face","optical-sensor",face,VIEW,.5*PITCH*SIDE,mating=False,role="sensor-face")
    for i,role in enumerate(("power-positive","power-negative","clock","video-out")):
        at = POLE-.00163*VIEW+(i-1.5)*.00019*RIGHT
        _port(board,role,"electrical-contact",at,-VIEW,.00006,mating=False,role=role)


def check_field(doc,points,waves):
    """Send light from each target position through the actual stop and solid glass.

    Points are measured from the collector. Return image coordinates at the
    physical chip and a geometric spot radius for each object point.
    """
    objective, = (n for n in doc["nodes"] if n.get("part_role")=="finder-objective")
    stop, = (n for n in doc["nodes"] if n.get("part_role")=="finder-iris")
    chip, = (n for n in doc["nodes"] if n.get("sensor",{}).get("cfa")=="RGGB")
    cfg = chip["sensor"]
    centre = np.asarray(doc["calibration_origin_m"])
    pole = np.asarray(stop["reference_position"])-centre
    face = np.asarray(next(p["position"] for p in chip["ports"] if p["port_role"]=="sensor-face"))-centre
    axis = np.asarray(cfg["face_normal"])
    right = np.asarray(cfg["tangent"])
    transverse = np.stack([right,np.cross(right,axis)])
    r = stop["aperture_m"]
    grid = np.mgrid[-6:7,-6:7].reshape(2,-1).T/6
    aperture = grid[np.linalg.norm(grid,axis=1)<1.]*r
    targets = np.asarray(points,float)
    if targets.shape!=(len(waves),3) or not np.all((targets-pole)@axis>0):
        raise ValueError("Use a visible target ahead of the objective")
    start = np.repeat(targets,len(aperture),axis=0)
    direction = (pole+aperture@transverse-targets[:,None,:]).reshape(-1,3)
    valid = np.ones(len(start),bool)
    for x,_ in stop["lathe_profile_m"]:
        offset = start-pole+x*axis
        q = offset-direction*((offset@axis)/(direction@axis))[:,None]
        valid &= np.linalg.norm(q,axis=1)<=r
    with closing(vm.Body(_mesh(doc,objective))) as body:
        result = vm.march(body,vm.glass(objective["material"]),start,direction,
                          np.repeat(waves,len(aperture)),seed=867)
    p,d = result["position_m"]-face,result["direction"]
    valid &= (result["ending"]==vm.LEFT)&(result["entries"]==1)&(result["faces"]==2)&(d@axis<0.)
    t = np.divide(-(p@axis),d@axis,out=np.zeros(len(p)),where=(d@axis)!=0)
    valid &= t>0
    uv = (p+t[:,None]*d)@transverse.T/cfg["pitch_m"]
    uv = uv.reshape(len(waves),len(aperture),2)
    w = (valid*result["power"]).reshape(len(waves),-1)
    if np.any(w.sum(1)<=0):
        raise ValueError("One or more targets are vignetted")
    centres = (uv*w[:,:,None]).sum(1)/w.sum(1)[:,None]
    radii = np.sqrt((((uv-centres[:,None,:])**2).sum(2)*w).sum(1)/w.sum(1))
    size = np.asarray(cfg["array"])
    inside = (np.abs(uv)<size/2).all(axis=2)
    return dict(pixel=centres+size/2,rms_px=radii,on_chip=(inside*w).sum(1)/w.sum(1))
