"""Simultaneous five-line Dark Studio experiment, viewed down the laser bank.

One reducer, corrector, splitter, reference and sensor per source. The five
sample objectives look inward. A two-conic relay images each ball's first
focus onto the same point on the bank axis. No sample or phase readout is
assumed at the crossing. All dimensions are metres unless explicitly labelled.
"""
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np

from camera_designer import compound_optics as co, volume_march as vm
from camera_designer.light_bake_export import _sag
from connector_bin import _lathe
from drone_interferometer import BALL, X, Y, Z, cartridge as reader, z
from drone_laser_wheel import RADIUS, NAMES, mount
from drone_optical_loadout import wavelength
from drone_optical_pod import GREEN_DRAWING, fitted_cartridge
from light_table_parts import _machine, plano_convex
from light_table_scene import Placement, compose_programmed_lasers
from scatter_cluster import _seat

MM = 1.e-3
LINE = 1  # orientation on the fixed bench carrier, green uppermost
INJECTION = .022


@dataclass(frozen=True)
class Relay:
    n: float
    poles: tuple
    radii: tuple
    conic: float
    aperture: float
    object_m: float

    @classmethod
    def fit(cls, spec, wave):
        # Trace the actual ball at this wavelength and find its least-squares
        # axial crossing. Keep the as-cut reducer and original sample stop.
        n = float(vm.glass("N-BK7").index(np.array([wave]))[0])
        ball = cls.ball(spec,n)
        heights = np.linspace(0, spec.stop, 65)[1:]
        paths = [ball.trace_detailed([0.,h,0.],X) for h in heights]
        if any(p.reason != co.TerminationReason.PASSED for p in paths):
            raise ValueError("Clipped sample objective")
        slope = np.array([p.direction[1]/p.direction[0] for p in paths])
        base = np.array([p.origin[1]-p.origin[0]*s for s,p in zip(slope,paths)])
        focus = -float((slope*base*heights).sum()/(slope*slope*heights).sum())
        # Reversed collimator and forward focuser share the glass between
        # their curved faces. The two hyperbolas need no plane air interface.
        centre = (RADIUS+focus)/2
        a,b = centre-.30*MM,centre+.30*MM
        diameter = 2.4*MM
        near,far = (plano_convex(f,diameter,n,edge_thickness_m=0.,aspheric=True)
                    for f in (a-focus,RADIUS-b))
        return cls(n,(a,b),(near["radius_of_curvature_m"],-far["radius_of_curvature_m"]),
                   near["conic_constant"],diameter/2,focus)

    @staticmethod
    def ball(spec,n):
        p = co.CompoundLens()
        p.add(co.ConicSurface(spec.arm-2*BALL,BALL,1.,n,BALL,0.))
        p.add(co.ConicSurface(spec.arm,-BALL,n,1.,BALL,0.))
        return p

    def prescription(self,spec):
        lens = self.ball(spec,self.n)
        for i,(vertex,r) in enumerate(zip(self.poles,self.radii)):
            ni,nt = (self.n,1.) if i else (1.,self.n)
            lens.add(co.ConicSurface(vertex,r,ni,nt,self.aperture,self.conic))
        return lens

    def hardware(self):
        m = _machine("relay","Sample relay","Opposed N-BK7 hyperbolas")
        radius = np.linspace(0.,self.aperture,81)
        a,b = [x+_sag(r,self.conic,radius) for x,r in zip(self.poles,self.radii)]
        if np.min(b-a)<=0:
            raise ValueError("Negative relay edge thickness")
        profile = [*zip(a,radius),*zip(b[::-1],radius[::-1])]
        rim = _seat(m,_lathe("relay.rim",np.zeros(3),Z,
            [(a[-1],self.aperture),(a[-1],.00141),(b[-1],.00141),
             (b[-1],self.aperture),(a[-1],self.aperture)],"black_anodize",role="relay-cell",segments=96))
        _seat(m,_lathe("relay.lens",np.zeros(3),Z,profile,"N-BK7",role="sample-relay",segments=96,
              optic=dict(form="two-face-asphere",glass="N-BK7",diameter_m=2*self.aperture,
              vertex_m=(self.poles[0]*Z).tolist(),axis=Z.tolist(),center_thickness_m=self.poles[1]-self.poles[0],
              curvatures_per_m=[1/r for r in self.radii],conics=[self.conic]*2)),rim)
        return m


def train(k):
    spec,design,spacing,_ = fitted_cartridge(k,drawing=GREEN_DRAWING if k==1 else None)
    return spec,design,spacing,Relay.fit(spec,wavelength(k))


def axis_frame(direction):
    """From the actual source radius. Local X is launch, Z is the inward sample arm."""
    return np.column_stack([X,np.cross(-direction,X),-direction])


def bench(*,metrology=False,fiber=False,switch_index=0,driver=None):
    if driver is not None and not fiber:
        raise ValueError("Fit the remote source before connecting a delivery card")
    if switch_index and not fiber:
        raise ValueError("Only the remote optical source has a fiber switch")
    from dark_studio_bench import dark_studio_bench_placements
    stock,floor,deck,height = dark_studio_bench_placements()
    named = {p.name:p for p in stock}
    bx,_,bz = named["breadboard"].at_m
    centre = np.array([bx,height-RADIUS,bz-.15])
    parts = [named[k] for k in ("product_stage","breadboard")]
    lasers,pots,aux = mount(parts,named,floor,deck,centre+RADIUS*Y,LINE,fiber=fiber)
    # Derive each orientation from the actual clamped emitter face in the bench graph.
    doc = compose_programmed_lasers(parts,lasers,pot_channels=pots,floor_y_m=floor+.002,slack_fraction=.10)
    doc.update(aux_lasers=aux,calibration_origin_m=centre.tolist())
    if fiber:
        from light_table_delivery import connect
        connect(doc,deck,switch_index)
        if driver is not None:
            from light_table_delivery import fit_driver
            fit_driver(doc,driver)
    from light_table_scene import compose
    optical = []
    for node in doc["nodes"]:
        if "emitter" not in node:
            continue
        e = node["emitter"]
        k = e["coherence_id"]-1
        spec,design,spacing,relay = train(k)
        at = np.asarray(e["face_center_m"])+INJECTION*np.asarray(e["direction"])
        radial = (at-centre)/RADIUS
        np.testing.assert_allclose(np.linalg.norm(radial),1.,atol=1e-12,rtol=0)
        rot = axis_frame(radial)
        T = tuple(map(tuple,rot))
        name = NAMES[k]
        optical.extend([Placement(name+"-reducer",design.hardware(spacing,spec=spec),tuple(at),T),
            Placement(name+"-reader",reader(spec,open_bench=True,metrology=metrology,reducer_seat=True),
                      tuple(at-(z.FRONT-spec.arm)*rot[:,2]),T),
            Placement(name+"-relay",relay.hardware(),tuple(at),T)])
    if len(optical)!=15:
        raise ValueError("Expected five complete arms")
    return doc,compose(optical)


def setup(folder,*,setting=.1):
    """Put the two live banks and five glass trains in the same T5 job."""
    from dark_studio_bench import dark_studio_bench_placements
    from dark_studio_beams import table_beam_job, _studio_surface_row
    from camera_designer.light_bake import LightBake
    from scatter_return import _mesh
    from machine_object_export import json_graph
    from scatter_mirror import illumination
    doc,optics = bench()
    arrays,config,info = table_beam_job(dark_studio_bench_placements()[0],doc,{},
        broadband_lanes=0,max_bounces=16,bank_settings=dict.fromkeys(range(5),setting))
    config.update(transport="fixed:8",optical_outside_policy="error")
    _,waves,gains = illumination(doc,side=8)
    if len(set(info["sources"]))!=5 or not (gains>0.).all():
        raise ValueError(f"Missing source {info}")
    print("Five active sources",info["sources"],gains,flush=True)
    # Retain the live emissive discs from the Studio. Move all other glass
    # and metal to the same local datum before conversion to native float.
    fix = config["fixtures"]
    origin = np.asarray(doc["calibration_origin_m"])
    mat = np.array(fix["material_ids"])
    active = np.isin(mat,[r["material"] for r in fix["emitter_profiles"]["records"]])
    mesh = [np.asarray(fix["vertices"]).reshape(-1,3,3)[active]-origin]
    ids = [mat[active]]
    pbr = list(np.asarray(fix["pbr"]).reshape(-1,16))
    bodies,parts = [],[]
    optics["calibration_origin_m"] = origin.tolist()
    bank = [n for n in doc["nodes"] if (n["placement"]=="turret" or
            n["placement"] in NAMES or n["identity"].startswith("aux/laser_")) and "emitter" not in n]
    offset = len(mesh[0])
    for n in bank+optics["nodes"]:
        tri = _mesh(doc,n)
        part = dict(part=n["identity"],start=offset,count=len(tri))
        parts.append(dict(**part,role=n["part_role"],material=n["material"]))
        if n["material"] in ("N-BK7","FUSED-SILICA"):
            bodies.append(dict(**part,medium=dict(glass=n["material"])))
            material = _studio_surface_row("black_anodize")
        else:
            material = _studio_surface_row(n["material"])
        mesh.append(tri)
        ids.append(np.full(len(tri),len(pbr)))
        pbr.append(material)
        offset += len(tri)
    fix.update(vertices=np.vstack(mesh).ravel().tolist(),material_ids=np.concatenate(ids).tolist(),
               pbr=np.array(pbr).ravel().tolist(),volume_bodies=bodies)
    print("triangles",offset,"volumes",len(bodies),flush=True)
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    config.update(camera_visible=False,triangle_budget=1_000_000)
    (folder/"experiment.json").write_text(json.dumps(dict(bank=json_graph(doc),optics=json_graph(optics))))
    return LightBake.create(folder,arrays,config,notes=dict(source="five-focus",setting=setting,parts=parts,
        table=info,origin_m=origin.tolist(),waves_m=waves.tolist(),gains=gains.tolist(),
        purpose="simultaneous five-colour launch to a common sample point"))


def diagram_colours(bake):
    from camera_designer.beam_diagram import lane_colours
    colours = lane_colours(bake.meta["lanes_um"])
    for i,wave in enumerate(bake.meta["lanes_um"]):
        if wave == 1.064:
            colours[i] = [1.,.46,.04]  # Work lane, display only
        if wave == .850:
            colours[i] = [1.,.38,.012]  # IR identifier
        if wave == .365:
            colours[i] = [.66,.015,1.]  # UV identifier
    return colours


def diagram(bake,name,camera,*,parts=1.,outlines=.5,levels=(1.,),history=24.):
    """Develop the same accumulated flight history from another diagram camera."""
    from PIL import Image
    from camera_designer.light_window import LightWindow
    from camera_designer.light_bake import DRAWN_FIELDS
    from camera_designer.light_bake_picture import drawn,exposures
    bake.add_view(name,camera)
    window = LightWindow(bake,name,history)
    count = 0
    terminal = None
    if (bake.meta["notes"].get("wheels") or [None])[0]=="grating":
        from diagram_emission import Terminal
        terminal = Terminal(bake)
    for _,bursts,path in bake.chunks():
        with np.load(path) as chunk:
            rays = {key:chunk[key] for key in DRAWN_FIELDS}
            window.add(terminal.disperse(rays) if terminal else rays,int(chunk["roots"]),bursts)
            count += int(chunk["roots"])
    film = window.film()
    colours = diagram_colours(bake)
    folder = bake.folder/"pictures"/name
    folder.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(folder/"integrated.npz",**film)
    base = exposures(bake,film,dict.fromkeys(bake.meta["sources"],1.))
    if len(base)!=5:
        raise ValueError(f"Only these channels reached the selected field: {base}")
    for level in levels:
        gains = {s:v*level for s,v in base.items()}
        image = drawn(bake,name,film,gains,parts=parts,outlines=outlines,bloom=.16,lane_rgb=colours)
        Image.fromarray(image).save(folder/f"cast-{level:g}.png")
    (folder/"exposure.json").write_text(json.dumps(dict(roots=count,history=history,
        bursts=window.bursts,levels=list(levels),unit_exposure=base,lanes_um=bake.meta["lanes_um"],
        display_linear_rgb=colours.tolist()),indent=2))
    print(name,window.bursts,count,base,flush=True)


def crossing(bake):
    """Intersect only recorded flights from a relay's exit with its transverse centre plane.

    The result is a geometrical footprint, not a diffraction limit. No flight is
    extended, and no aim point is assigned to a ray that did not cross.
    """
    graph = json.loads((bake.folder/"experiment.json").read_text())["bank"]
    axes = {}
    for n in graph["nodes"]:
        if "emitter" in n:
            e = n["emitter"]
            k = e["coherence_id"]-1
            r = np.asarray(e["face_center_m"])-graph["calibration_origin_m"]
            r -= X*(X@r)
            axes[NAMES[k].replace("_","-")] = (k,r/np.linalg.norm(r))
    result = {}
    for i,name in enumerate(bake.meta["sources"]):
        k,u = axes[name]
        _,_,_,relay = train(k)
        from_axis = RADIUS-relay.poles[1]
        points,weights = [],[]
        for _,_,path in bake.chunks():
            with np.load(path) as data:
                own = data["source"]==i
                a,b = (data[key][own].astype(float) for key in ("start_m","end_m"))
                r,s = a@u,b@u
                transverse = np.linalg.norm(a-r[:,None]*u,axis=1)
                # Reject stray light coming from the other side of the bank.
                from_glass = ((transverse<relay.aperture)&(r>=from_axis-1e-6)&
                              (r<=from_axis+(relay.poles[1]-relay.poles[0])/2+1e-6))
                take = from_glass & (s<=0)
                h = r[take]/(r[take]-s[take])
                points.append(a[take]+(b[take]-a[take])*h[:,None])
                weights.append(data["power"][own][take])
        xy = np.vstack(points)*1.e6
        power = np.concatenate(weights).astype(float)
        if not len(xy):
            raise ValueError(f"No measured relay crossing from {name}")
        radial = np.linalg.norm(xy,axis=1)
        order = np.argsort(radial)
        cdf = np.cumsum(power[order])/np.sum(power)
        result[name] = dict(wavelength_nm=wavelength(k)*1.e9,crossings=len(xy),
            centroid_um=np.average(xy,weights=power,axis=0).tolist(),
            radius50_um=float(radial[order[np.searchsorted(cdf,.50)]]),
            radius80_um=float(radial[order[np.searchsorted(cdf,.80)]]))
    (bake.folder/"crossing.json").write_text(json.dumps(result,indent=2))
    return result


def expose(folder,*,rays=160000,setting=.1):
    """Fresh or resumed bench exposure. Develop all views from the same flight archive."""
    from camera_designer.light_bake import LightBake
    from camera_designer.beam_diagram import OverheadPlane
    folder = Path(folder)
    if (folder/"bake.json").is_file():
        bake = LightBake(folder)
        bake.verify()
        if bake.meta["notes"].get("source")!="five-focus":
            raise ValueError("Select a five-focus bake")
        if bake.meta["notes"].get("setting")!=setting:
            raise ValueError("A different drive setting needs a fresh exposure")
    else:
        bake = setup(folder,setting=setting)
    remaining = rays-bake.rays_traced()
    if remaining>0:
        bake.trace(rays=remaining,ray_budget=6144,chunk_bursts=3,gpu=False,
                   report=lambda roots,seed: print("stored",roots,seed,flush=True))
    summary = crossing(bake)
    for name,view,parts,outlines,levels,history in (
        ("convergence",OverheadPlane.square("right",(0,0,0),.034,1440),.30,.68,(5.,18.,38.),80.),
        ("spot850",OverheadPlane.square("right",(0,0,0),.001,850),0.,0.,(.85,6.,36.),24.),
        ("full1320",OverheadPlane((-.10,.013),(-.027,.025),1320,"top"),2.5,1.,(.85,6.,36.),24.)):
        diagram(bake,name,view,parts=parts,outlines=outlines,levels=levels,history=history)
    return summary


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--rays",type=int,default=160000)
    parser.add_argument("--setting",type=float,default=.1)
    print(json.dumps(expose(**vars(parser.parse_args())),indent=2))
