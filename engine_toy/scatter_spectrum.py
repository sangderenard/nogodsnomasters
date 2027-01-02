"""Two fitted stage programmers, five probe wavelengths and one registered card."""
from dataclasses import replace
from contextlib import closing

import numpy as np

import light_table_parts as ltp
from light_table_scene import (Placement, compose_programmed_lasers, programmed_steady_gains,
                               sync_programmed_emitters)
from modular_assembly import AssembledMachine
from scatter_cluster import CircularFill, placements as head_placements

RING = CircularFill(count=5,pitch_m=.017)
PROFILES = ("laser_633nm_HeNe","laser_532nm_green","laser_450nm_blue",
            "studio_calibration_nir850","led_uv_365nm")


def mount_banks(placements,named,fold,stage,capped,**optics):
    """Keep each programmer within its actual channel count. Auxiliaries are line probes
    at the centres of two catalogued distributions. No broadband LED is traced as a laser.
    """
    from camera_designer.emitter_profile import EMITTER_CATALOG
    from camera_designer.studio_named_emitters import named_emitter
    nir, = named_emitter(PROFILES[3])[0]["definition"]["spectrum"]["peaks"]
    centres = (nir["nm"],EMITTER_CATALOG[PROFILES[4]].spectral.center_um*1000.)
    names = ["laser_"+name for name in ("red","green","blue","nir","uv")]
    modules = [(name,ltp.laser_module(profile=profile,gain=0.))
               for name,profile in zip(names,PROFILES,strict=True)]
    parts = head_placements(RING,fold,modules,capped=capped,**optics)
    for k,(_,unit) in enumerate(modules):
        for part in unit.parts:
            part.attributes.update(drive_bank=int(k>=3),drive_channel=k if k<3 else k-3)
            if k>=3 and "emitter" in part.attributes:
                part.attributes["emitter"].update(probe_nm=centres[k-3],probe_model="collimated-centre-line")
    return wire_banks(placements,named,stage,names,parts)


def wire_banks(placements,named,stage,names,parts):
    """The same two installed drive circuits serve both the fold and the indexer."""
    pots = dict(enumerate(("pot_red","pot_green","pot_cyan")))
    placements.extend(named[name] for name in pots.values())
    placements.extend(parts[:-2])
    supply,programmer = named["supply"],named["programmer"]
    aux = dict(enumerate(names[3:]))
    # Place the second bank along the outside of the first, away from the card.
    bank = compose_programmed_lasers([
        replace(supply,at_m=tuple(np.asarray(supply.at_m)-[.32,0.,0.]),machine=ltp.bench_supply()),
        replace(programmer,at_m=tuple(np.asarray(programmer.at_m)-[.40,0.,0.]),machine=ltp.stage_programmer(2)),
        *parts[-2:]],aux,floor_y_m=stage+.002,slack_fraction=.10)
    placements.append(Placement("aux",AssembledMachine("aux-drive","NIR / UV","Auxiliary drive",bank),(0.,0.,0.)))
    return dict(enumerate(names[:3])),pots,aux


def banks(doc):
    """View the installed copper and switches in their programmer's local namespace."""
    yield doc
    prefix = "aux/"
    yield dict(programmed_lasers=doc["aux_lasers"],programmed_pots={},
        nodes=[dict(n,placement=n["identity"].split("/")[1]) for n in doc["nodes"] if n["placement"]=="aux"],
        edges=[dict(e,identity=e["identity"][len(prefix):]) for e in doc["edges"] if e["identity"].startswith(prefix)])


def solve_banks(doc,settings):
    if "delivery" in doc:
        from light_table_delivery import drive
        return drive(doc,settings)
    return solve_programmers(doc,settings)


def solve_programmers(doc,settings):
    if set(settings)!=set(range(5)) or not all(0<=v<=1 for v in settings.values()):
        raise ValueError("Five drive fractions from zero to one required")
    amps,gains,power = {},{},0.
    for bank in banks(doc):
        base = len(amps)
        drive = {k:settings[k+base] for k in bank["programmed_lasers"]}
        pots = {k:1. for k in drive} if bank.get("programmed_pots") else drive
        current,gain = programmed_steady_gains(bank,pots,drive if bank.get("programmed_pots") else None)
        sync_programmed_emitters(bank,gain)
        volts, = (n["supply_volts"] for n in bank["nodes"] if n["placement"]=="supply" and "supply_volts" in n)
        power += volts*sum(current.values())
        amps.update({k+base:v for k,v in current.items()})
        gains.update({k+base:v for k,v in gain.items()})
    return dict(amps=amps,gains=gains,supply_w=power)


def bake_coupon(wavelengths_m,*,thickness_m=.003,material="opal_glass",rays=16384,seed=491,
                packet_samples=False, paths=None):
    """Ballistic transmission of a coupon over a card, normal incidence.
    Each pass uses independent face-event draws. Scattered light is rejected.
    """
    from camera_designer import volume_march as vm
    from connector_bin import _box
    from vehicle_mesh import _node_solid_geometry
    from light_table_scene import compose
    waves = np.asarray(wavelengths_m,dtype=float)
    if (waves.ndim!=1 or not len(waves) or not np.isfinite(waves).all() or (waves<=0).any()
            or not 0<thickness_m<.05 or not isinstance(rays,int) or rays<=0):
        raise ValueError("Positive wavelength samples, coupon thickness and packet count required")
    part = ltp._machine("glass-coupon","Glass coupon","Normal incidence sample on the light table")
    part.parts.append(_box("sample",(0.,0.,.5*thickness_m),(.020,.020,.5*thickness_m),np.eye(3),
                           material,role="sample-coupon"))
    node, = compose([Placement("sample",part,(0.,0.,0.))])["nodes"]
    medium = (vm.library_medium(node["material"]) if node["material"]=="opal_glass"
              else vm.glass(node["material"]))
    vertices = _node_solid_geometry(node)[0].reshape(-1,3,3)
    wave = np.repeat(waves,rays)
    result = []
    with closing(vm.Body(vertices)) as slab:
        for sign in (1,-1):
            start = np.zeros((len(wave),3))
            start[:,2] = -.001 if sign==1 else thickness_m+.001
            direction = np.zeros_like(start)
            direction[:,2] = sign
            if paths is not None:
                # The white reference holds detector acceptance fixed. March the slab
                # along each accepted packet's launch and reciprocal pupil directions.
                xy,forward,backward = paths
                copies = rays//xy.shape[1]
                if copies*xy.shape[1]!=rays:
                    raise ValueError("Complete rasters required")
                direction = np.tile(forward if sign==1 else backward,(1,copies,1)).reshape(-1,3)
                start[:,:2] = np.tile(xy,(1,copies,1)).reshape(-1,2)
                start[:,:2] += (start[:,2:]-thickness_m)*direction[:,:2]/direction[:,2:]
            trace = vm.march(slab,medium,start,direction,wave,seed=seed+sign,to_first_scattering=True)
            if np.any(np.isin(trace["ending"],(vm.LOST,vm.UNFINISHED,vm.MISSED))):
                raise RuntimeError("Coupon march did not resolve all incident rays")
            passed = (trace["ending"]==vm.LEFT) & (trace["direction"][:,2]*sign>0)
            products = (trace["power"]*passed).reshape(len(waves),rays)
            result.append(products if packet_samples else products.mean(1))
    return np.array(result)


def register(sample,white,dark):
    """Two-point calibration, preserving dead or unilluminated pixels as unknown."""
    if not all(np.array_equal(frame.wavelengths_m,white.wavelengths_m) and
               frame.watts.shape==white.watts.shape for frame in (sample,dark)):
        raise ValueError("Use matching band and sensor layouts")
    def ratio(s,w,d):
        return np.divide(s-d,w-d,out=np.full(w.shape,np.nan),where=w>d)
    return (ratio(sample.watts,white.watts,dark.watts),
            ratio(*(e.watts.sum((1,2)) for e in (sample,white,dark))))
