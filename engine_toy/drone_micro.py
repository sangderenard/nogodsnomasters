"""One millimetre N-BK7 microscope cartridge. Detector dimensions use the OV9281 product brief."""
from contextlib import closing
import json
from pathlib import Path
import numpy as np

from connector_bin import _box
from light_table_parts import _machine,_port
from scatter_cluster import _seat,Z,X
from drone_optical_bench import setup,disc,focus_plane,vm,_mesh,z,axial

PITCH = 3.e-6
ACTIVE = np.array([1296,816])
READOUT = np.array([1280,800])
BALL = .0005
WAVE = 532e-9
STOPS = np.array([35.,55.,80.,110.,145.])*1.e-6


def ball_profile(metrology=False):
    """Meridian from the exposed pole to the rear pole, in metres."""
    t = np.linspace(-1.,1.,513 if metrology else 81)
    alpha = np.pi/2*(1+np.sin(t*np.pi/2))
    return np.column_stack([BALL*(1-np.cos(alpha)),BALL*np.sin(alpha)])


def microscope(focus_m=.0078,aperture_m=.000055,*,metrology=False):
    if not .004<=focus_m<=.014 or not 0<aperture_m<BALL:
        raise ValueError("Outside microscope slide or pupil travel")
    m = _machine("micro-1","Ball objective","Close focus cartridge with a moving monochrome detector.")
    tube,turned = z.housing(m,metrology,.00414)
    # A lathe meridian from the front pole to the back pole. Concentrate
    # the metrology samples near both poles without replacing the surfaces.
    profile = ball_profile(metrology)
    lens = turned("ball",0.,profile,"N-BK7","receiver-objective",tube,
        optic=dict(vertex_m=(z.FRONT*Z).tolist(),axis=Z.tolist(),clear_m=BALL,
                   radius_front_m=BALL,radius_back_m=-BALL,thickness_m=2*BALL))
    turned("jewel",BALL,[(0,BALL),(0,.00415),(.0004,.00415),(.0004,BALL),(0,BALL)],
        "black_anodize","objective-carrier",tube)
    turned("foil",0.,[(-.000015,aperture_m),(-.000015,.00415),(0.,.00415),
        (0.,aperture_m),(-.000015,aperture_m)],"blackened_steel","receiver-stop",lens,
        aperture_m=aperture_m)
    sensor = _seat(m,_box("micro.sensor",(z.FRONT-focus_m-.00010)*Z,(*(.5*PITCH*ACTIVE),.00010),
        np.eye(3),"blackened_steel",role="optical-detector",image_distance_m=focus_m,
        sensor=dict(face_normal=Z.tolist(),tangent=(-X).tolist(),array=ACTIVE.tolist(),
                    readout=READOUT.tolist(),pitch_m=PITCH)),tube)
    _port(sensor,"face","optical-sensor",(z.FRONT-focus_m)*Z,Z,float(PITCH*ACTIVE[1]/2),
          mating=False,role="sensor-face")
    turned("carriage",focus_m+.0002,[(0,0),(0,.00355),(.0005,.00355),(.0005,0)],
           "fr4-laminate","focus-carriage",sensor,travel_m=.010)
    return m


def table(distance,focus,stop,*,metrology=True):
    doc = setup(distance,insert=microscope(focus,stop,metrology=metrology))
    card, = (n for n in doc["nodes"] if n["placement"]=="sensor_card" and "sensor" in n)
    face, = (p for p in card["ports"] if p["port_role"]=="sensor-face")
    point = np.asarray(face["position"])-doc["calibration_origin_m"]
    np.testing.assert_allclose(point,[0.,0.,distance],atol=1e-12)
    return doc,point


def land(body,source,uv,stop,seed):
    # Uniform point-source pupil quadrature on the front of a 15 micron
    # foil, clipped again at its back. The glass itself is native Dark Table.
    face = np.column_stack([uv,np.full(len(uv),15.e-6)])
    ray = face-source
    back = face-ray*(face[:,2]/ray[:,2])[:,None]
    unblocked = np.linalg.norm(back[:,:2],axis=1)<=stop
    record = vm.march(body,vm.glass("N-BK7"),source,ray,WAVE,seed=seed)
    ok = unblocked&(record["ending"]==vm.LEFT)&(record["faces"]==2)&(record["direction"][:,2]<0)
    return ok,record["position_m"][ok],record["direction"][ok],record["power"][ok]


def project(p,d,focus):
    return p[:,:2]-(focus+p[:,2:3])*d[:,:2]/d[:,2:3]


def run(out):
    out.mkdir(exist_ok=True,parents=True)
    rows = []
    for gap in (.00030,.00032,.00036):
        doc,point = table(gap,.0078,STOPS[-1])
        print("table",gap,flush=True)
        with closing(vm.Body(_mesh(doc,z.part(doc,"receiver-objective")))) as body:
            uv = disc(16384,STOPS[-1])
            ok,p,d,w = land(body,np.tile(point,(len(uv),1)),uv,STOPS[-1],97)
            r = np.linalg.norm(uv[ok],axis=1)
            for stop in STOPS:
                use = r<=stop
                focal = focus_plane(p[use],d[use])
                xy = project(p[use],d[use],focal)
                rms = np.linalg.norm(xy-xy.mean(0),axis=1)
                na = np.linalg.norm(d[use,:2],axis=1).max()
                rows.append(dict(working_um=gap*1e6,pupil_um=2*stop*1e6,focus_mm=focal*1000,
                    rms_um=float(np.sqrt(np.mean(rms*rms))*1e6),airy_radius_um=.61*WAVE/na*1e6,
                    count=int(use.sum())))
                print(rows[-1],flush=True)
        (out/"apertures.json").write_text(json.dumps(rows,indent=2))
    return rows


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
