import argparse
import json, hashlib
from pathlib import Path
import numpy as np
from camera_designer.light_bake import LightBake
from camera_designer.volume_march import _check_closed
from dark_studio_beams import _studio_surface_row, _studio_emission_row
from camera_designer.studio_named_emitters import named_emitter
from drone_five_projector import Projector
from drone_survey_head import seated,package,IN_SOCKET
from drone_thruster_pack import _turn
from diagram_pose_schedule import compile_schedule, positions, pose_key
from drone_telemetry_sources import jacket
from drone_telemetry_rack import (CANISTER_SETBACK_M, CARTRIDGE_DATUM_M,
                                  cap_spindle, focus_rack, front_roll, head_coupling,
                                  sampler_neck, source_roll)
from light_table_fold_joint import frames,part,light_shield
from light_table_scene import Placement,compose,_placed
from vehicle_mesh import _node_solid_geometry

parser = argparse.ArgumentParser()
parser.add_argument('studio', type=Path, help='Published raised-ring Studio evidence root')
parser.add_argument('--empty-neck', action='store_true', help='Leave the sampler and collector on the bench')
parser.add_argument('--max-bounces', type=int, default=96, help='Native transport bounce limit')
parser.add_argument('--pose-program', type=Path, help='Pose dictionary with a compiled dt schedule')
parser.add_argument('--pose-sample', type=int, default=0, help='Zero-based schedule sample to bake')
parser.add_argument('--capture-pose', action='store_true', help='Integrate and save a cutaway frame without changing the live fixture')
args = parser.parse_args()
command = positions({})
if args.pose_program:
    samples = compile_schedule(json.loads(args.pose_program.read_text(encoding='utf-8-sig')))['samples']
    if not 0 <= args.pose_sample < len(samples):
        parser.error('Pose sample is outside the schedule')
    command = samples[args.pose_sample]['positions_deg']
if args.pose_program and not args.capture_pose:
    parser.error('Use --capture-pose for a scheduled pose')
if not 1 <= args.max_bounces <= 200:
    parser.error('--max-bounces must be between 1 and 200')
root = args.studio
dock=root/'dock-survey'
pub=dock/'spin/share'
previous=pub/'telemetry-side-return-upright'
disk=root/'micro/diagrams'
key = pose_key(command)
if args.capture_pose:
    captured = disk/'telemetry-pose-frames'/(key+'.jpg')
    if captured.is_file():
        print(captured, flush=True)
        raise SystemExit(0)
fit=json.loads((previous/'position.json').read_bytes())
donor=json.loads((pub.parent/'snub/telemetry-drone-installed.json').read_bytes())
datum=np.asarray(donor['telemetry_sources']['datum_m'])
pivot=np.asarray(fit['pivot_m'])
_,out,_=frames(fit['bend'])
R=_turn(np.array([0.,0.,1.]),fit['clock'])@out.T
height_shift=np.array([0.,.100,.030+fit['extension_mm']/1000.])
centroid=np.array([0.,.178,.264])
project_frame=IN_SOCKET
forward = np.array([0.,0.,1.])
roll_axis = R@forward
source_turn = _turn(roll_axis,command['source-roll']%360.)
head_turn = _turn(forward,command['head_coupling_roll']%360.)
front_turn = _turn(forward,command['front-roll']%360.)
head_axis_point = pivot
stage=Path((dock/'feedback/stage-folder.txt').read_text().strip())
recipe=json.loads((dock/'feedback/stage-settings.json').read_bytes())
records=json.loads((stage/'experiment.json').read_bytes())
drawing=Projector(**json.loads((stage/'bake.json').read_bytes())['notes']['drawing'])
keys=('wheels','protected','cap','index','route','closed','splitter','common_um','spacing_um','mark_mm','marks')
head=seated(package(records['bank'],records['optics'],projector=drawing,**{k:recipe[k] for k in keys}))
meta_rows=json.loads((pub/'geometry/forward.json').read_bytes())
socket=next(n['at'] for n in meta_rows if n['role']=='ball-socket')
head_graph=compose([Placement('forward',head,tuple(np.array(socket)+height_shift))])
prescriptions={n['identity']:n for n in head_graph['nodes']}
print('Prescription graph',len(prescriptions), 'Archived mesh bodies',len(meta_rows),flush=True)
assert all(n['id'] in prescriptions for n in meta_rows if n['role'] in ('reader-jacket','reducer-lens','focus-negative','aiming-lens'))

vertices=[]; labels=[]; pbr=[]; mats={}; volumes=[]; parts=[]; emitters=[]; candidates=[]; prescriptions_out=[]; welds=[]
offset=0
def add(n,t):
 global offset
 if not len(t):return
 wire=dict(part=n['identity'],start=offset,count=len(t))
 material=n.get('material','black_anodize')
 if material in ('N-BK7','FUSED-SILICA'):
    orig=t
    try: _check_closed(t.astype(np.float32).astype(float))
    except ValueError:
       t=np.round(t,11)
       try: _check_closed(t.astype(np.float32).astype(float))
       except ValueError:
          raise ValueError(n['identity']+' has an open refracting mesh')
       welds.append({'part':n['identity'],'max_m':float(np.linalg.norm(t-orig,axis=-1).max())})
    volumes.append(dict(wire,medium=dict(glass=material)))
    mat='black_anodize'
 else: mat=n.get('surface_coat',material)
 if mat not in mats:
    mats[mat]=len(pbr)
    pbr.append(_studio_surface_row(mat).tolist())
 ids=np.full(len(t),mats[mat],np.int32)
 if e:=n.get('tuner_source'):
    definition,_=named_emitter(e['profile'])
    flat=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    front=flat@e['direction']>.999*np.linalg.norm(flat,axis=1)
    assert np.any(front), n['identity']
    gain=.1
    native=len(pbr)
    pbr.append(_studio_emission_row(definition['preview_chromaticity'],gain).tolist())
    ids[front]=native
    emitters.append(dict(material=native,profile=e['profile'],revision=definition['revision'],gain=gain,filter=None))
    candidates.append(dict(material=native,receiver='laser:'+e['key'],frame_gain=True))
 vertices.append(t);labels.append(ids)
 parts.append(dict(wire,role=n.get('part_role',''),material=material))
 offset+=len(t)
 if n.get('optic'):
    prescriptions_out.append(dict(id=n['identity'],role=n['part_role'],lens=n['optic']))
# The mirror box and forward mosaic are the head. The archived positions
# below are measured from the stock front collector datum in the same mesh.
collector_at = np.asarray(next(n["at"] for n in meta_rows if n["role"]=="collector-facet")) + height_shift
collector_to_neck = R @ np.array([0.,0.,CARTRIDGE_DATUM_M]) + pivot
coupling_back = pivot + np.array([0.,0.,.078])
rail_base = pivot + np.array([0.,0.,.045])
focus_at = rail_base + np.array([0.,0.,.018])
focus_saved = np.asarray(next(n["at"] for n in meta_rows if n["role"]=="aiming-lens")) + height_shift
focus_roles = {"aiming-lens", "aiming-lens-cell", "focus-barrel", "focus-cell",
               "focus-negative", "focus-limit", "exit-stop"}
with np.load(pub/'geometry/forward.npz') as data:
    xyz=data['xyz']
    index=data['body']
    box_index=next(i for i,row in enumerate(meta_rows) if row['role']=="mirror-block")
    box_back_z=float(xyz[index==box_index,:,2].min())+height_shift[2]
    front_index=next(i for i,row in enumerate(meta_rows) if row['role']=="index-carrier")
    front_station = float(xyz[index==front_index,:,2].max())+height_shift[2]
    for i,row in enumerate(meta_rows):
        ident = row["id"]
        role = row["role"]
        if not row.get("triangles") or ident not in prescriptions:
            continue
        n=prescriptions[ident]
        rotation=np.eye(3)
        shift=np.zeros(3)
        if "/survey/reader/" in ident or "/survey/head/forward/" in ident:
            if role in focus_roles:
                shift = focus_at-focus_saved
            elif args.empty_neck:
                continue
            else:
                rotation = source_turn@R
                shift = collector_to_neck-rotation@collector_at
        if role in focus_roles or '/survey/head/mosaic/' in ident:
            turn = head_turn
            if (n.get('carrier','').split('/')[-1]=='index.rotor' or ident.endswith('/index.rotor')):
                turn = head_turn@front_turn
            rotation = turn@rotation
            shift = head_axis_point+turn@(shift-head_axis_point)
        transform = project_frame.T@rotation
        drawing_offset = project_frame.T@(shift-centroid)
        mesh = xyz[index==i].astype(float)+height_shift
        add(_placed(n,transform,drawing_offset),mesh@transform.T+drawing_offset)


def make(nodes, rotate, shift, tag, enable=False):
 for old in nodes:
    if old['identity']=='post':continue
    raw=_node_solid_geometry(old)[0].reshape(-1,3,3)
    if not len(raw):continue
    turn, hinge = np.eye(3), pivot
    identity = old['identity']
    if tag=='bank' or identity in ('canister.rotor','cap.spindle'):
        turn = source_turn
    elif tag=='focus-rack' or identity in ('coupling.collar','front.stator','front.race'):
        turn = head_turn
    elif identity=='front.rotor':
        turn = head_turn@front_turn
    part_rotation = turn@rotate
    part_offset = hinge+turn@(shift-hinge)
    trans=project_frame.T@part_rotation
    posed=_placed(old,trans,(part_offset-centroid)@project_frame)
    posed['identity']=tag+'/'+old['identity']
    if enable and old.get('emitter'):
       k=old['placement'].split('telemetry-source-')[-1].replace('_','-')
       posed['tuner_source']=dict(posed['emitter'],key=k)
    add(posed,((raw@part_rotation.T+part_offset)-centroid)@project_frame)
make(part(fit['bend']).build_graph()['nodes'],R,pivot,'fold')
make(light_shield(fit['bend']).build_graph()['nodes'],R,pivot,'shield')
make(sampler_neck().build_graph()['nodes'],R,pivot,'cartridge-seat')
make(focus_rack(box_back_z-rail_base[2], .018).build_graph()['nodes'],np.eye(3),rail_base,'focus-rack')
make(head_coupling(box_back_z-coupling_back[2]).build_graph()['nodes'],np.eye(3),coupling_back,'head-coupling')
canister_at = pivot+R@np.array([0.,0.,-.036-CANISTER_SETBACK_M])
case = jacket().build_graph()['nodes']
lid = next(n for n in case if n['identity']=='jacket.screw-lid')
cap_station = max(z for z, _ in lid['lathe_profile_m'])+.002
front_at = np.array([0.,height_shift[1],front_station])
make(case,R,canister_at,'cowl')
make(source_roll().build_graph()['nodes'],R,pivot,'source-roll')
make(cap_spindle(cap_station).build_graph()['nodes'],R,canister_at,'cap-spindle')
make(front_roll().build_graph()['nodes'],np.eye(3),front_at,'front-roll')
make([n for n in donor['nodes'] if n['identity'].startswith('telemetry-source-')],
     R,canister_at-R@datum,'bank',True)
assert len(emitters)==5
settings=dict(transport='fixed:8',max_bounces=args.max_bounces,camera_visible=False,
 camera=dict(eye_m=[0.,.6,0.],target_m=[0.,0.,0.]),triangle_budget=offset+32,
 beam_bands=dict(broadband_lanes=0),emitter_sampling=dict(version=1,seed=42,ray_budget=800,refresh_each_sweep=False),
 fixtures=dict(vertices=np.concatenate(vertices).ravel().tolist(),material_ids=np.concatenate(labels).tolist(),
 pbr=np.array(pbr).ravel().tolist(),volume_bodies=volumes,
 emitter_profiles=dict(version=1,records=emitters),optics_receiver_candidates=candidates,optical_elements=[]))
arrays=dict(vertices=np.zeros((0,3,3),np.float32),material_ids=np.zeros(0,np.int32),pbr=np.zeros((0,16),np.float32))
suffix = '-empty' if args.empty_neck else ''
pose_suffix = f'-pose-{key[:16]}' if args.capture_pose else ''
folder=disk/(f'telemetry-fold-roll-drive{suffix}-b{args.max_bounces}{pose_suffix}.lightbake')
notes=dict(source='telemetry-fold',parts=parts,origin_m=[0.,0.,0.],sampler_installed=not args.empty_neck,max_bounces=args.max_bounces,positions_deg=command,
 inputs='Telemetry packaging preview. The switchable neck holds the saved sampler and collector. Optical delivery, cooling and mechanical clearance are unqualified.',
 prescriptions=prescriptions_out,mesh_rounding=welds,publication_mesh_sha256=hashlib.file_digest((pub/'geometry/forward.npz').open('rb'),'sha256').hexdigest())
print('Bake',offset,len(volumes),'lenses',len(prescriptions_out),'sources',len(emitters),flush=True)
bake = LightBake(folder) if args.capture_pose and (folder/'bake.json').exists() else LightBake.create(
    folder,arrays,settings,notes=notes)
if args.capture_pose:
    from camera_designer.light_bake_picture import drawn, exposures
    from camera_designer.light_window import LiveLight
    from diagram_tuner import checked, field_view, jpeg

    view = checked(dict(field='telemetry_fold',side='front',parts=8,cased=False))
    name = 'pose-front-cutaway'
    bake.add_view(name,field_view(view))
    bake.surfaces(name,omit_roles=('fold-shield-panel','coolant-jacket-shell','coolant-jacket-cap',
        'coolant-jacket-liner','radiator-fin','reader-jacket','spherical-shell','mirror-block','cowl-face'))
    live = LiveLight(bake,name,history=24,ray_budget=800,gpu=False,seed=42)
    try:
        live.step(4)
        film = live.window.film()
        scale = exposures(bake,film,{source:1. for source in bake.meta['sources']})
        frame = drawn(bake,name,film,{source:3.*value for source,value in scale.items()},
                      parts=8,bloom=.035,outlines=.72)
    finally:
        live.close()
    frames = disk/'telemetry-pose-frames'
    frames.mkdir(exist_ok=True)
    target = frames/(key+'.jpg')
    temporary = target.with_suffix('.jpg.next')
    temporary.write_bytes(jpeg(frame,quality=94))
    temporary.replace(target)
    print(target,flush=True)
else:
    manifest = disk/'telemetry-fold.json'
    staged = manifest.with_suffix('.json.next')
    staged.write_text(json.dumps({'bake':folder.name}),encoding='utf-8')
    staged.replace(manifest)
    (pub/('Telemetry-fold-rack-lens-inventory'+suffix+'.json')).write_text(json.dumps({
        'origin_world_m':centroid.tolist(),'world_to_diagram':project_frame.T.tolist(),
        'lenses':prescriptions_out},indent=2),encoding='utf-8')
print(folder,bake.meta['sources'],flush=True)
