"""Indexed five-source light-table fixture for the twin-objective cartridge.

Five CPS envelopes on a common shaft, one stationary output stop. Only the
aligned detent may be powered. Settings are static assembly poses.
"""
from dataclasses import replace
import numpy as np

from connector_bin import _lathe, _box
from light_table_parts import _machine, _port, laser_module, kit, _annulus_mass, ALUMINIUM_KG_M3
from light_table_scene import Placement, yaw
from scatter_cluster import _seat, X, Y, Z
from scatter_spectrum import wire_banks, PROFILES
from drone_thruster_pack import _turn

RADIUS = .012
BAND = ("red","green","blue","orange","violet")  # orange identifies the invisible IR source
NAMES = ["laser_"+k for k in ("red","green","blue","nir","uv")]


def module(index):
    """The two nonvisible lines are proposed narrow-line sources, never an LED under a laser name."""
    from camera_designer.emitter_profile import EMITTER_CATALOG
    profile = PROFILES[index] if index<3 else ("laser_850nm_design" if index==3 else "laser_365nm_design")
    unit = laser_module(profile=profile,gain=0.)
    for part in unit.parts:
        part.attributes.update(drive_bank=int(index>=3),drive_channel=index if index<3 else index-3,
                               wheel_position=index)
    e, = (p.attributes["emitter"] for p in unit.parts if "emitter" in p.attributes)
    if index>=3:
        centre = .850 if index==3 else .365
        diode = EMITTER_CATALOG["laser_450nm_blue"]
        # Use the native emitter schema for a proposed, line-selected module.
        # 1 pm sigma and 10 mm coherence length are design targets.
        beam = replace(diode,name=profile,label=f"{centre*1000:g} nm interferometer source",
              spectral=replace(diode.spectral,center_um=centre,sigma_um=1.e-6),
              directional=replace(diode.directional,center_wavelength_um=centre),
              phase=replace(diode.phase,coherence_length_um=10_000.),
              notes="Proposed narrow line for bench calibration. No measured diode power or linewidth.")
        e["inline_profile"] = beam.to_dict()
    e["coherence_id"] = index+1
    return unit,e


def assembly(index):
    if type(index) is not int or index not in range(5):
        raise ValueError("Select a seated source")
    r = .5*kit("cps_housing_d")
    sleeve = r+.00065
    if RADIUS*np.sin(np.pi/5)<=sleeve:
        raise ValueError("Adjacent clamps intersect")
    hub = _machine("five-line-wheel","Five-line laser turret",
                   "Five light-table laser cans index to the common launch aperture.")
    length = kit("cps_housing_length")
    shaft = _seat(hub,_lathe("wheel.spindle",np.zeros(3),X,
        [(-length-.004,0),(-length-.004,.0025),(.008,.0025),(.008,0)],
        "stainless-steel",role="index-spindle"))
    rotor = _seat(hub,_lathe("wheel.hub",np.zeros(3),X,
        [(-length,.00255),(-length,.0045),(0,.0045),(0,.00255),(-length,.00255)],
        "brass",role="index-bush",index=index,detents_deg=[k*72 for k in range(5)]),shaft)
    parts = []
    for k,name in enumerate(NAMES):
        roll = _turn(X,(k-index)*72)
        axis = roll@Y
        centre = RADIUS*axis
        unit,e = module(k)
        turn = roll@np.asarray(yaw(np.pi/2))
        parts.append(Placement(name,unit,tuple(centre-turn@e["face_center_m"]),tuple(map(tuple,turn))))
        for end,axial in enumerate((-.005,-length+.006)):
            key = f"wheel.{k}.{end}"
            spoke = _seat(hub,_box(key+".web",axial*X+.5*(RADIUS-sleeve+.0045)*axis,
                (.0015,.5*(RADIUS-sleeve-.0045),.0011),roll.T,"aluminium",role="spoke"),rotor)
            clamp = _seat(hub,_lathe(key+".clamp",centre+axial*X,X,
                [(-.0015,r),(-.0015,sleeve-.0002),(-.0013,sleeve),(.0013,sleeve),
                 (.0015,sleeve-.0002),(.0015,r),(-.0015,r)],
                "aluminium",role="laser-clamp",segments=64,retains=name,
                mass_kg=_annulus_mass(sleeve,r,.003,ALUMINIUM_KG_M3)),spoke)
            # Identification rings sit against the inside shoulders of both
            # clamps so either side is legible when all five sources are dark.
            sign = 2*end-1
            _seat(hub,_lathe(key+".band",centre+(axial+sign*.0015)*X,sign*X,
                [(0,r),(0,r+.00012),(.002,r+.00012),(.002,r),(0,r)],
                "cable-band-"+BAND[k],role="line-id",segments=64,retains=name,
                mass_kg=_annulus_mass(r+.00012,r,.002,1200.)),clamp)
            if not end:
                # The 1 mm front bezel seats against an integral shoulder.
                # Its lip stays clear of the whole 4 mm optical opening.
                _seat(hub,_lathe(key+".retainer",centre,X,
                    [(-.0035,r),(-.0035,r+.00025),(.0003,r+.00025),
                     (.0003,r+.0005),(.0012,r+.0005),(.0015,r+.0002),
                     (.0015,r-.0005),(.001,r-.0005),(.001,r),(-.0035,r)],
                    "brass",role="bezel-retainer",segments=64,retains=name,
                    mass_kg=_annulus_mass(r+.00025,r,.0045,8500.)+
                            _annulus_mass(r+.0005,r-.0005,.0005,8500.)),clamp)
            _port(clamp,"can","structural-mount",centre+axial*X,-axis,r,role="can-seat")
    return hub,parts


def mount(parts,named,floor,deck,origin,index,*,fiber=False):
    hub,modules = assembly(index)
    at = origin-.022*X-RADIUS*Y
    at_world = [replace(p,at_m=tuple(np.asarray(p.at_m)+at)) for p in modules]
    # Journal in front of the wheel. Clear every can and the active beam.
    h = at[1]-deck
    if h<=RADIUS+.007:
        raise ValueError("Cans do not clear the breadboard")
    journal = _seat(hub,_lathe("wheel.journal",.004*X,X,[(0,.0025),(0,.0055),
        (.004,.0055),(.004,.0025),(0,.0025)],"black_anodize",role="index-bearing"),hub.parts[0])
    foot = _seat(hub,_box("wheel.post",.006*X-.5*(h+.0055)*Y,
        (.002,.5*(h-.0055),.0035),np.eye(3),"black_anodize",role="wheel-post"),journal)
    _port(foot,"ground","structural-mount",.006*X-h*Y,-Y,.002,role="ground-anchor")
    parts.append(Placement("turret",hub,tuple(at)))
    if fiber:
        from light_table_delivery import remote_bank
        at_world = remote_bank(parts,at_world,at,deck)
    parts += [named["supply"],named["programmer"]]
    return wire_banks(parts,named,floor,NAMES,at_world)


def drive(doc,setting=1.):
    from scatter_mirror import solve_drive,illumination
    index = doc["source_index"]
    control = solve_drive(doc,{k:(setting if k==index else 0.) for k in range(5)})
    rays,waves,gains = illumination(doc)
    live = np.flatnonzero(gains>0.)
    if not np.array_equal(live,[index]):
        raise ValueError(f"Unexpected emitting channels {live}")
    emitters = [n["emitter"] for n in doc["nodes"] if "emitter" in n]
    source, = (e for e in emitters if e["coherence_id"]==index+1)
    offset = np.asarray(source["face_center_m"])-doc["calibration_origin_m"]
    np.testing.assert_allclose(offset,[-.022,0.,0.],atol=1e-12)
    np.testing.assert_allclose(source["direction"],X,atol=1e-12)
    return control,waves[index],gains[index],source


def optical_assembly(index,*,design=None,spec=None,spacing_m=None,reducer_seat=False):
    """Free optical subassembly for the Studio, with bench posts and wiring removed."""
    from light_table_scene import compose
    from modular_assembly import AssembledMachine
    from drone_reducer import Reducer
    from drone_interferometer import cartridge,WHEEL_HEAD,z
    from camera_designer.studio_named_emitters import named_emitter
    wheel,parts = assembly(index)
    e, = (p.attributes["emitter"] for p in parts[index].machine.parts if "emitter" in p.attributes)
    definition = e["inline_profile"] if "inline_profile" in e else named_emitter(e["profile"])[0]["definition"]
    optics = design or Reducer()
    spec = spec or WHEEL_HEAD
    nominal = optics.spacing(definition["spectral"]["center_um"]*1.e-6)
    lens = optics.hardware(nominal if spacing_m is None else spacing_m,spec=spec)
    at = .022*X+RADIUS*Y
    parts.extend([Placement("hub",wheel,(0.,0.,0.)),Placement("reducer",lens,tuple(at)),
                  Placement("reader",cartridge(spec,open_bench=True,reducer_seat=reducer_seat),tuple(at-(z.FRONT-spec.arm)*Z))])
    return AssembledMachine("line-wheel","Five-line optical head","",compose(parts))
