"""Triangle preview for the fixed head's two rear input rows."""
import base64
import json
import sys
import zlib
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import numpy as np

from bench_mopa import source
from connector_bin import _box, _lathe, _tube
from drone_coatings import index as coating_index
from drone_fixed_array import FORWARD, double_hardware, front, place, ring
from drone_five_projector import Projector
from drone_interferometer import cartridge as phase_reader, z as phase_frame
from drone_laser_wheel import RADIUS, assembly as wheel_mount, module
from drone_mining_head import VERTEX, _objective
from drone_optical_loadout import wavelength
from drone_optical_pod import AL, MM, SKIN, SS, circle, fitted_cartridge, housing_plate
from light_table_parts import _machine, kit
from light_table_scene import compose
from machine_object_export import json_graph
from scatter_cluster import X, Y, Z, _seat
from drone_thruster_pack import _turn
from vehicle_mesh import _node_solid_geometry


def stock(machine, name, center, half, parent, role):
    return _seat(machine,_box(name,MM*np.asarray(center),MM*np.asarray(half),
                              np.eye(3),AL,role=role),parent)


def geometry():
    placements = front("open", "open", "qr")
    housing = _machine("fixed-housing", "Fixed head housing", "Triangle preview")
    shell = ring(housing, "rear-shell", 0*X, -119, 27.3, 42, 45, None, "housing", SKIN)
    columns = (-26.5, 0., 26.5)
    fibers = [-13*Y + z*Z for z in columns]
    lasers = [16*Y + z*Z for z in columns]
    product = source()
    output = {p.identity: p for p in product.parts}
    tip = np.asarray(output["m7.output"].position)
    armor_radius = output["m7.armour"].attributes["sweep_radius_m"]
    product.parts[:] = [output[k] for k in ("m7.isolator", "m7.output", "m7.window")]
    product.lines.clear()
    pen_radius = kit("cps_housing_d") / (2*MM)
    holes = [circle(Y,Z,10.1)+at for at in fibers]
    holes += [circle(Y,Z,pen_radius+.3)+at for at in lasers]
    rear_plate = housing_plate(housing,"rear-plate",-117*X,circle(Y,Z,43.,96),holes,3.,AL,"rear-panel",shell)
    # The JPT output is captive. This removable bracket carries the housings
    # and supports the cable jackets without creating a new optical connection.
    strain_station = -196.
    brace = stock(housing,"feed.crossbar",strain_station*X-20*Y,(4.,2.,34.),
                  rear_plate,"feed-bracket")
    for sign in (-1,1):
        stock(housing,f"feed.rail.{sign}",-157*X-20*Y+sign*33*Z,(40.,2.,2.5),
              rear_plate,"feed-bracket")
    for i,at in enumerate(fibers):
        seat = at-117*X
        placements.append(place(f"jp20-{i}",product,seat-FORWARD@tip/MM,FORWARD))
        rear = seat-67*X
        _seat(housing,_tube(f"armor.{i}",MM*np.array([rear-26*X,rear]),armor_radius,
                            "cable-band-yellow",role="jp20-armor",sides=16),shell)
        inner = armor_radius/MM+.25
        outer = inner+1.65
        profile = MM*np.array([[-4.,inner],[-4.,outer],[4.,outer],[4.,inner],[-4.,inner]])
        for half,angle in (("saddle",180.),("cap",0.)):
            _seat(housing,_lathe(f"feed.{i}.{half}",MM*(at+strain_station*X),X,
                  profile,SS,role="strain-relief",segments=32,lathe_u=Z.tolist(),
                  lathe_arc_deg=180.,lathe_phase_deg=angle),brace)
        stock(housing,f"feed.{i}.foot",strain_station*X-18.8*Y+at[2]*Z,
              (4.,1.6,5.),brace,"feed-bracket")
    original_mount, _ = wheel_mount(0)
    for i,at in enumerate(lasers):
        pen, emitter = module(i)
        face = at-103*X
        center = face-FORWARD@emitter["face_center_m"]/MM
        placements.append(place(("red","green","blue")[i],pen,center,FORWARD))
        # Transfer the original wheel parts from the emitter datum to the
        # same datum on the straight rear row. Keep every machined profile.
        shift = face*MM-RADIUS*(_turn(X,i*72)@Y)
        rail = stock(housing,f"pen.{i}.rail",at-139*X-7.5*Y,(33.,1.,3.2),
                     rear_plate,"pen-holder")
        for original in original_mount.parts:
            if not (original.identity.startswith(f"wheel.{i}.")
                    and original.part_role in {"laser-clamp","bezel-retainer","line-id"}):
                continue
            part = deepcopy(original)
            part.position = tuple(np.asarray(part.position)+shift)
            for port in part.ports:
                port.position = np.asarray(port.position)+shift
            if part.part_role=="laser-clamp":
                stock(housing,part.identity+".foot",np.asarray(part.position)/MM-6.7*Y,
                      (1.5,1.1,3.1),rail,"pen-holder")
            _seat(housing,part,rail)
        spec, reducer, spacing, _ = fitted_cartridge(i)
        ref_at = at-79*X
        reader = phase_reader(spec,open_bench=True)
        placements.append(place(f"phase-{i}",reader,ref_at-(phase_frame.FRONT-spec.arm)*Z/MM))
        # One proposed AR layer on the flat incident face of each silica
        # corrector. The etched exit face and bare phase pickoff stay bare.
        lam = wavelength(i)
        thickness_nm = float(lam*1e9/(4*coating_index("MgF2",lam).real))
        relief = replace(reducer.relief,front=(("MgF2",thickness_nm),),serial="")
        reducer = replace(reducer,relief=relief)
        placements.append(place(f"reducer-{i}",reducer.hardware(spacing,spec=spec),ref_at))
        stock(housing,f"phase.{i}.saddle",ref_at-2.0*Y,(6.,1.,5.),rear_plate,"reference-mount")
    stock(housing,"reference.deck",-79*X+13*Y,(7.,.95,35.),rear_plate,"reference-mount")
    tube_holes = [circle(Y,Z,5.55)+18*Y,circle(Y,Z,8.05)]
    for x in (-15,47):
        housing_plate(housing,f"tube.bulkhead.{x}",x*X,circle(Y,Z,42.,72),
                      tube_holes,2.,AL,"tube-bulkhead",shell)
    for name,at,inner,outer in (("rgb",18*Y,3.6,5.5),("center",0*Y,6.5,8.)):
        ring(housing,name+".tube",at,-18,54,inner,outer,shell,"focus-tube",SS)
        ring(housing,name+".cell",at,8,16,outer,outer+1.1,shell,"focus-cell",AL)
    ring(housing,"center.exit",0*Y,76,91,4.5,9.,shell,"center-exit",SS)
    for name,at,scale in (("rgb-glass",18*Y,1),("center-glass",0*Y,2)):
        tube_optics = Projector(focus_mm=5.5,exit_mm=4.8).hardware(dict(nodes=[]))
        tube_optics.parts[:] = [p for p in tube_optics.parts if p.material in ("N-BK7","FUSED-SILICA")]
        tube_optics.lines.clear()
        if scale==2:
            double_hardware(tube_optics)
        placements.append(place(name,tube_optics,at))
    exit_glass = _machine("center-glass","Center objective","Common window")
    _objective(exit_glass,None,None)
    exit_glass.parts[:] = [p for p in exit_glass.parts if p.part_role=="common-objective"]
    exit_glass.lines.clear()
    placements.append(place("center-objective",exit_glass,(90.-VERTEX/MM)*X,FORWARD))
    placements.append(place("housing",housing,0*X))
    return json_graph(compose(placements))


def original_geometry(path):
    saved = json.loads(path.read_text(encoding="utf-8"))
    bank, optics = saved["bank"],saved["optics"]
    roots = ("turret/","laser_red/","laser_green/","laser_blue/",
             "aux/laser_nir/","aux/laser_uv/")
    nodes = [n for n in bank["nodes"] if n["identity"].startswith(roots)]
    return dict(nodes=nodes+optics["nodes"],calibration_origin_m=bank["calibration_origin_m"])


def asset(document):
    colors = {"red":(186,74,66),"green":(92,166,112),"blue":(82,130,203)}
    rows = []
    origin = document.get("calibration_origin_m",[0.,0.,0.])
    for node in document["nodes"]:
        name = node["identity"].split("/")[0]
        role = node["part_role"]
        if role in {"reticle-print","window-bezel","cowl-fastener"}:
            continue
        tint = colors.get(name,(120,142,156))
        if name.startswith("jp20-") or role=="jp20-armor":
            tint = (193,148,75)
        if name.startswith("phase-") or role=="reference-mount":
            tint = (157,112,184)
        if role in ("pen-holder","laser-clamp","spoke","bezel-retainer"):
            tint = (185,196,201)
        if node["material"] in ("FUSED-SILICA","N-BK7"):
            tint = (113,202,209)
        if role in {"mirror-block","housing","wheel-cover","tube-bulkhead","rear-panel",
                    "cowl-face","window-divider","focus-tube","focus-cell","reducer-barrel",
                    "reducer-cell","exit-snoot","receiver-barrel"}:
            tint = (-1,120,145)
        if "lathe_segments" in node:
            node["lathe_segments"] = min(node["lathe_segments"],32)
        profile = node.get("lathe_profile_m", ())
        if len(profile)>40:
            node["lathe_profile_m"] = profile[:-1:4]+[profile[-1]]
        xyz = _node_solid_geometry(node)[0]-origin
        packed = np.empty((len(xyz),6),dtype="<i2")
        packed[:,:3] = np.rint(xyz*100000)
        packed[:,3:] = tint
        if role=="phase-corrector" and node.get("optic",{}).get("front"):
            axial = xyz@np.asarray(node["lathe_axis"])
            incident = np.isclose(axial.reshape(-1,3),axial.min(),rtol=0,atol=1e-9).all(axis=1)
            packed[np.repeat(incident,3),3:] = (245,189,83)
        rows.append(packed)
    return base64.b64encode(zlib.compress(np.concatenate(rows).tobytes(),6)).decode()


if __name__=="__main__":
    page = Path(__file__).with_name("diagram_tuner.html")
    html = page.read_text(encoding="utf-8")
    original = len(sys.argv)>1
    element = "originalTriangles" if original else "housingTriangles"
    document = original_geometry(Path(sys.argv[1])) if original else geometry()
    marker = f'<script id="{element}" type="application/octet-stream">'
    left,rest = html.split(marker,1)
    _,right = rest.split("</script>",1)
    if not original:
        films = [p["optic"]["front"][0][1] for p in document["nodes"]
                 if p["part_role"]=="phase-corrector" and p.get("optic",{}).get("front")]
        caption = "Incident corrector faces, MgF₂ (nm)   "+ " · ".join(
            f"{channel} {thickness:.1f}" for channel,thickness in zip(("R","G","B"),films))
        film_id = 'id="housingFilms">'
        before, film_tail = left.split(film_id,1)
        _, after = film_tail.split('</p>',1)
        left = before+film_id+caption+'</p>'+after
    page.write_text(left+marker+asset(document)+"</script>"+right,encoding="utf-8")
