"""Front scientific finder. Sensor envelope and pitch from the OV6948 brief.
https://www.ovt.com/wp-content/uploads/2023/02/OV6948-PB-v1.7-WEB.pdf

This is a custom objective and unfiltered chip with separate virtual film channels.
No vendor lens, read noise, spectral efficiency or video rate is inferred.
"""
from contextlib import closing
import numpy as np
from pathlib import Path
from functools import lru_cache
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
ACTIVE = 10.e-6  # design depth, not a vendor specification
SIGMA = .04      # Studio narrow-band film sigma in octaves


def mount(m,rail,*,pole=POLE,view=VIEW,lateral=Y,branch=""):
    """The front rim of the scanner accepts a removable single-ball camera."""
    first=len(m.parts)
    right=np.cross(view,lateral)
    def turn(label,profile,material,role,parent,**attrs):
        return _seat(m,_lathe("finder."+branch+label,pole,-view,profile,material,role=role,segments=64,
                               **attrs),parent)
    arm = _seat(m,_box("finder."+branch+"tab",pole-.00062*view-.00228*lateral,
        (.00043,.00159,.00039),[view,lateral,right],"black_anodize",role="finder-bracket"),rail)
    tube = turn("sleeve",[(0,.00052),(0,.00069),(.00163,.00069),(.00163,.00052),(0,.00052)],
                "black_anodize","finder-sleeve",arm)
    turn("seat",[(BALL,BALL),(BALL,.00052),(.00061,.00052),(.00061,BALL),(BALL,BALL)],
         "brass","finder-seat",tube)
    turn("foil",[(-.000015,PUPIL),(-.000015,.00069),(0.,.00069),(0.,PUPIL),(-.000015,PUPIL)],
         "blackened_steel","finder-iris",tube,aperture_m=PUPIL)
    turn("objective",ball_profile(),"N-BK7","finder-objective",tube,optic=dict(
        vertex_m=pole.tolist(),axis=view.tolist(),clear_m=BALL,thickness_m=2*BALL,
        radius_front_m=BALL,radius_back_m=-BALL))
    face = pole-BACK*view
    board = turn("pcb",[(BACK+.000232,0),(BACK+.000232,.00052),(.00163,.00052),(.00163,0)],
                 "fr4-laminate","finder-board",tube)
    sensor = _seat(m,_box("finder."+branch+"chip",face-.000116*view,(.000116,.0002875,.0002875),
         [view,lateral,right],"blackened_steel",role="optical-detector",
         sensor=dict(array=[SIDE,SIDE],pitch_m=PITCH,face_normal=view.tolist(),tangent=right.tolist(),
                     cfa="MONO",model="OV6948 envelope",response="scientific-film",
                     coating=None,active_depth_m=ACTIVE,transport="fixed:8",sigma_oct=SIGMA),
         image_distance_m=BACK),board)
    _port(sensor,"face","optical-sensor",face,view,.5*PITCH*SIDE,mating=False,role="sensor-face")
    for i,role in enumerate(("power-positive","power-negative","clock","video-out")):
        at = pole-.00163*view+(i-1.5)*.00019*right
        _port(board,role,"electrical-contact",at,-view,.00006,mating=False,role=role)


    if branch:
        for part in m.parts[first:]:
            part.attributes["eye"]=branch[:-1]


def check_field(doc,points,waves,*,samples=False,eye=None):
    """Send light from each target position through the actual stop and solid glass.

    Points are measured from the collector. Return image coordinates at the
    physical chip and a geometric spot radius for each object point.
    """
    if eye is not None:
        doc=dict(doc,nodes=[n for n in doc["nodes"] if n.get("eye",eye)==eye])
    objective, = (n for n in doc["nodes"] if n.get("part_role")=="finder-objective")
    stop, = (n for n in doc["nodes"] if n.get("part_role")=="finder-iris")
    chip, = (n for n in doc["nodes"] if n.get("part_role")=="optical-detector" and n.get("sensor",{}).get("model")=="OV6948 envelope")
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
    throughput = np.ones(len(start))
    nodes = {n["part_role"]:n for n in doc["nodes"]}
    def clip(at,r,x0,x1):
        for depth in (x0,x1):
            q = start+direction*((depth-start[:,0])/direction[:,0])[:,None]
            valid[:] &= np.linalg.norm(q[:,1:]-at[1:],axis=1)<=r
    window = nodes.get("finder-window")
    if window:
        from drone_accessory_ring import GUARD_END,MM
        bed=31.95*MM
        if eye is not None:
            from drone_mirror_block import BED,FACE
            bed,GUARD_END=BED*MM,FACE
        at = np.array(window["optic"]["center_m"])-centre
        wanted = start+direction
        target = wanted.copy()
        # Aim through the actual parallel plate. Correct lateral displacement
        # at the entrance pupil instead of assuming the window has no effect.
        with closing(vm.Body(_mesh(doc,window))) as body:
            for _ in range(4):
                direction = target-start
                glass = vm.march(body,vm.glass(window["material"]),start,direction,
                                 np.repeat(waves,len(aperture)),seed=633)
                p,d = glass["position_m"],glass["direction"]
                good = (glass["ending"]==vm.LEFT)&(glass["entries"]==1)&(glass["faces"]==2)&(d[:,0]<0)
                target[good] += (wanted[good]-p[good])-d[good]*(
                    (wanted[good,0]-p[good,0])/d[good,0])[:,None]
        valid &= good
        clip(at,window["optic"]["clear_m"],GUARD_END*MM,at[0]+window["optic"]["thickness_m"]/2)
        throughput *= glass["power"]
        start[good],direction[good] = p[good],d[good]
        clip(at,window["optic"]["clear_m"],at[0]-window["optic"]["thickness_m"]/2,bed)
    for key in ("wheel-cover","finder-wheel","wheel-carrier"):
        if key not in nodes:
            continue
        node = nodes[key]
        at = np.array(node["reference_position"])-centre
        if eye is not None:
            wheel=nodes["finder-wheel"]
            at[1:]=(np.asarray(wheel["reference_position"])-centre+wheel["aperture_offset_m"])[1:]
        else:
            at[2] += node["offset_m"] if key=="finder-wheel" else node["finder_offset_m"]
        radius = node["aperture_m"] if key=="finder-wheel" else node["finder_radius_m"]
        h = node["panel_thickness_m"]/2
        clip(at,radius,at[0]-h,at[0]+h)
        valid &= radius>0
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
    w = (valid*throughput*result["power"]).reshape(len(waves),-1)
    if samples:
        return uv+np.asarray(cfg["array"])/2,w/len(aperture)
    if np.any(w.sum(1)<=0):
        raise ValueError("One or more targets are vignetted")
    centres = (uv*w[:,:,None]).sum(1)/w.sum(1)[:,None]
    radii = np.sqrt((((uv-centres[:,None,:])**2).sum(2)*w).sum(1)/w.sum(1))
    size = np.asarray(cfg["array"])
    inside = (np.abs(uv)<size/2).all(axis=2)
    return dict(pixel=centres+size/2,rms_px=radii,on_chip=(inside*w).sum(1)/w.sum(1))

@lru_cache(maxsize=1)
def constants():
    return np.loadtxt(Path(__file__).with_name("drone_silicon_nk.txt"),encoding="utf8").T


def absorption(waves,depth=ACTIVE):
    """First pass through bare Si at normal incidence. An absorption ceiling, not measured QE."""
    lam = np.asarray(waves,dtype=np.float64)
    w,n,k = constants()
    if not np.all((lam>=w[0]*1e-6)&(lam<=w[-1]*1e-6)) or not 0<depth<=.000232:
        raise ValueError("Outside the silicon data or die thickness")
    index = np.interp(lam*1e6,w,n)+1j*np.interp(lam*1e6,w,k)
    entered = 1.-abs((1.-index)/(1.+index))**2
    return entered*(-np.expm1(-4*np.pi*index.imag*depth/lam))


def scientific_film(waves,*,sigma_oct=SIGMA):
    """One actual Studio virtual film layer per lane. Bare pixels alone cannot label colours."""
    from demo_pluck_gl import FilmLayer,FilmStack
    from camera_designer.spectral_sensor_basis import response_matrix
    lam = np.asarray(waves,float)
    if lam.shape!=(8,) or len(np.unique(lam))!=8 or not .01<=sigma_oct<=1.:
        raise ValueError("Use eight unique transport lines and a valid film width")
    film = FilmStack()
    film.transport_wavelengths_nm = tuple(lam*1e9)
    for i,wave in enumerate(lam):
        film.add(FilmLayer(f"band{i}", "em",response_center_hz=299792458./wave,
                           response_width_oct=sigma_oct))
    return film,response_matrix(film.layer_specs(),film.transport_wavelengths_nm)*absorption(lam)[None,:]


def witness_return(doc,record,*,eye=None):
    """Spatial transfer for a unit diffuse witness. The detector only receives rays through its pupil."""
    from diagram_emission import CENTRE
    take = np.asarray(record["hit"])
    yz = record["card_yz_m"][take]+(CENTRE if eye is None else 0.)
    x=record["card_x_m"][take] if "card_x_m" in record else np.full(len(yz),record["target_x_m"])
    points = np.column_stack((x,yz))
    lam = record["wave_m"][take]
    lanes = record["lanes_m"]
    image = np.zeros((len(record["sources"]),SIDE,SIDE))
    band = np.full(len(image),-1,int)
    if not len(points):
        return image,band
    uv,transmission = check_field(doc,points,lam,samples=True,eye=eye)
    pole,view=POLE,VIEW
    if eye is not None:
        lens,=(n["optic"] for n in doc["nodes"] if n.get("eye")==eye and n.get("part_role")=="finder-objective")
        pole=np.asarray(lens["vertex_m"])-doc["calibration_origin_m"]
        view=np.asarray(lens["axis"])
    ray = points-pole
    d = np.linalg.norm(ray,axis=1)
    # Unit Lambertian response, projected receiving area and projected source.
    coupling = PUPIL**2*(ray@view)*ray[:,0]/d**4
    weights = transmission*(record["fraction"][take]*coupling)[:,None]
    uv = np.floor(uv).astype(int)
    valid = ((uv>=0)&(uv<SIDE)).all(2)&(weights>0)
    src = record["source"][take]
    for i in np.unique(src):
        wavelength, = np.unique(lam[src==i])
        band[i], = np.flatnonzero(lanes==wavelength)
    row,col = np.nonzero(valid)
    np.add.at(image,(src[row],uv[row,col,1],uv[row,col,0]),weights[row,col])
    return image,band


def keyed_exposure(signal,ambient,frame,response):
    """Synchronous detection with signed light-minus-dark output in film power units.

    Inputs end in the physical transport dimension. Ambient may vary by
    exposure slice. The readout sees only integrated film data and the key.
    """
    signal,ambient = np.asarray(signal,float),np.asarray(ambient,float)
    if signal.shape[-1]!=response.shape[1] or not np.isfinite(signal).all() or np.any(signal<0):
        raise ValueError("Invalid signal spectrum")
    background = np.broadcast_to(ambient,(len(frame.slices),*signal.shape))
    if not np.isfinite(background).all() or np.any(background<0):
        raise ValueError("Invalid background spectrum")
    sums = np.zeros((2,*signal.shape[:-1],len(response)))
    times = np.zeros(2)
    key = 0.
    for i,s in enumerate(frame.slices):
        mode = int(s.flash_active)
        sums[mode] += ((background[i]+signal*s.flash_weight)@response.T)*s.dt
        times[mode] += s.dt
        key += s.dt*s.flash_weight
    if min(times)<=0 or key<=0:
        raise ValueError("Laser key needs illuminated and dark samples in the same frame")
    return (sums[1]-sums[0]*(times[1]/times[0]))/key
