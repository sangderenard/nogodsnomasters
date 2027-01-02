from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
import hashlib
import json
import math
import numpy as np

import light_table_layout as table
from light_table_parts import sensor_card
from light_table_scene import Placement, compose, port_landing, yaw
from dark_studio_beams import table_beam_job
from camera_designer.light_bake import LightBake
from camera_designer.studio_beam_preview_worker import BeamBursts

def measure(scene_path: Path, folder: Path):
    scene = table.load(scene_path)
    folder.mkdir(exist_ok=True, parents=True)
    receptor_distance_m=.120
    rows=[]
    for angle in (45,55,65,75,90,105,120):
        s=table.set_joint(scene,'fold','bend',angle)
        placements=table.lower(s)
        doc=table.document(s)
        out, = (p for n in doc['nodes'] if n['placement']=='fold' for p in n.get('ports',[])
                if p['port_role']=='outlet-beam')
        axis=np.asarray(out['direction'])
        target=np.asarray(out['position']) + receptor_distance_m*axis
        rotation=yaw(math.atan2(axis[0],axis[2]))
        card=sensor_card(sensor_height_m=s['beam_height_m'],sensor_half_m=(.025,.025))
        witness=Placement('receptor',card,port_landing(card,'sensor-face',target,rotation),rotation)
        receiver=compose([witness])
        for key in ('nodes','edges'):
            doc[key].extend(receiver[key])
        keys={'fold':'optical-fold-joint','green':'laser-module/laser_532nm_green','receptor':'sensor-card'}
        full=[*placements,witness]
        omit=tuple(p.name for p in full if p.name not in {'fold','green','receptor'})
        arrays,cfg,summary=table_beam_job(full,doc,keys,
           broadband_lanes=0,ray_budget=800,max_bounces=5,omit=omit,camera=dict(table.OVERHEAD_CAMERA))
        cfg['camera_visible']=False
        cfg['triangle_budget']=len(cfg['fixtures']['material_ids'])+32
        path=folder/f'bend-{angle}.lightbake'
        digest = hashlib.sha256(json.dumps(cfg, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        if (path/'bake.json').is_file():
            bake = LightBake(path)
            if bake.meta['notes'].get('fixture_digest') != digest:
                raise ValueError(f'{path} was made with a different fixture. Choose a fresh output directory.')
        else:
            bake = LightBake.create(path, arrays, cfg, notes={'bend_deg':angle,
                'distance_from_outlet_m':receptor_distance_m, 'summary':summary, 'fixture_digest':digest})
        masses=[]; local=[]; phase=[]; lanes=[]; launched=0.; roots=0; bounces=0
        u=np.asarray(rotation)[:,0]
        with closing(BeamBursts(path/'job/subject.npz',path/'job/config.json',gpu=False)) as worker:
            for seed in range(4):
                k,r=bake.burst(worker,seed,800)
                roots+=k
                if not r:continue
                launched+=r['power'][r['bounce']==0].sum(dtype=float)
                bounces+=int(np.sum(r['bounce']>0))
                end=r['end_m'].astype(float)
                delta=end-target
                coordinates=np.stack((delta@u,delta[:,1]),axis=1)
                hit=(r['bounce']>0)&(r['hit_triangle']>=0)&(np.abs(delta@axis)<4e-6)&(
                    np.max(np.abs(coordinates),axis=1)<=.025)&((end-r['start_m'])@axis>0)
                masses.extend(r['power'][hit]);local.extend(coordinates[hit]);phase.extend(r['phase_rad'][hit]);lanes.extend(r['lane'][hit])
        w=np.asarray(masses,dtype=float)
        x=np.array(local,dtype=float).reshape(-1,2)
        phi=np.asarray(phase,dtype=float)
        # These are the native returned ray phasors, binned on their own wavelength.
        # The bench has no physical reference arm, so absolute phase is not qualified.
        complex_samples=np.sqrt(w)*np.exp(1j*phi)
        np.savez(folder/f'card-{angle:03}.npz', xy_m=x,power=w,phase_rad=phi,
                 phasor=complex_samples,lane=np.asarray(lanes),lanes_um=bake.meta['lanes_um'])
        center=np.average(x,weights=w,axis=0) if len(w) else None
        row=dict(bend_deg=angle,mirror_turn_deg=(angle-90.)/2, roots=roots,reflected_segments=bounces,
                 arrivals=len(w),received_to_launched=float(w.sum()/launched) if launched else None,
                 centroid_mm=(1000*center).tolist() if center is not None else None,
                 rms_radius_mm=float(1000*np.sqrt(np.average(np.sum((x-center)**2,axis=1),weights=w))) if len(w) else None)
        rows.append(row)
        (folder/'results.json').write_text(json.dumps({'distance_from_outlet_m':receptor_distance_m,
            'wavelength':'stock wired green channel','results':rows},indent=2),encoding='utf-8')
        print(row,flush=True)



if __name__ == "__main__":
    parser = ArgumentParser(description="Measure the folded green beam on a following witness card.")
    parser.add_argument("scene", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    measure(args.scene, args.output)
