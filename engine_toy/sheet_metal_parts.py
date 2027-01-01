"""The lab's sheet cutter and folding brake, with their pickup trays."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from pathlib import Path
from struct import calcsize
from typing import TYPE_CHECKING

import numpy as np

from fabricator import _gantry, own_job
from light_table_parts import _machine
from print_labels import decal
from room_parts import _box

if TYPE_CHECKING:
    from sheet_metal import CutPanel, _MotionPhase


@dataclass(frozen=True)
class PanelCut:
    slot: str
    label: str
    workpiece: CutPanel
    phases: tuple[_MotionPhase, ...]


def _station(identity, title, half_width, half_depth):
    from lab_instrument import push_button

    machine = _machine(identity,title,title)
    body = _box(f"{identity}.cabinet",(-half_width,0,-half_depth),
                (half_width,.84,half_depth),"black_matte_paint",house_item=identity)
    face_z = half_depth+.008
    face = _box(f"{identity}.front",(-half_width+.025,.62,half_depth),
                (half_width-.025,.80,face_z),"galvanized-steel",front_control_face=True)
    machine.parts.extend((body,face,decal(f"{identity}.badge",title,(0,.74,half_depth+.0082),
                                         (1,0,0),(0,0,1),.016,ink="pad-black")))
    for pin,label,x in (("start","CUT" if identity == "sheet-cutter" else "FOLD",-.26),
                        ("pause","HOLD / RESUME",.26)):
        machine.parts.extend((push_button(identity,pin,x,.731,face_z,{"setting":pin,"label":label},
                                         half=(.031,.017,.003)),
                              decal(f"{identity}.{pin}_legend",label,(x,.693,face_z+.0002),
                                    (1,0,0),(0,0,1),.009,ink="pad-black")))
    return machine


def _motion_card(machine, axes, origin):
    from board_layout import board_mesh
    from fab_chips import sheet_motion_machine

    design = sheet_motion_machine(machine.identity,axes,panel=True)
    layout = own_job(machine.identity,"motion",machine=design)
    board = board_mesh(layout,f"{machine.identity}.motion_board",origin,(1.,0.,0.),(0.,0.,-1.))
    board[0].attributes["pcb_machine"] = asdict(design)
    machine.parts.extend(board)


def cutting_station(panel_cuts=None):
    """A stock bed with the Fabricator's two-axis gantry and a tool head."""
    name = "sheet-cutter"
    machine = _station(name,"Sheet cutter",.42,.39)
    from lab_instrument import push_button

    machine.parts.extend((
        push_button(name,"select",0.,.731,.398,{"setting":"select","label":"JOB"},half=(.031,.017,.003)),
        decal(f"{name}.select_legend","JOB",(0.,.693,.3982),(1,0,0),(0,0,1),.009,ink="pad-black"),
    ))
    machine.parts.append(_box(f"{name}.bed",(-.326,.84,-.326),(.326,.861,.326),"steel-plate"))
    for side in (-1,1):
        x = side*.36
        machine.parts.append(_box(f"{name}.rail_mount_{side}",(x-.018,.84,-.35),
                                  (x+.018,.99,.35),"galvanized-steel"))
    tip = np.asarray(_gantry(machine,name,-.38,.38,-.34,.34,.99,(.14,-.04)))
    machine.parts.extend((
        _box(f"{name}.spindle",tip+[-.023,-.033,-.020],tip+[.023,.015,.020],"stainless-sheet"),
        _box(f"{name}.laser_head",tip+[.040,-.025,-.014],tip+[.067,.012,.014],"black_anodize"),
        _box(f"{name}.stock_shelf",(-.33,.49,.39),(.33,.514,.49),"steel-plate"),
        _box(f"{name}.pickup",(-.32,.568,.40),(.32,.58,.68),"steel-plate",
             output_pickup="Sheet cutter pickup"),
    ))
    cuts = tone_panel_cuts() if panel_cuts is None else panel_cuts
    for cut,z in zip(cuts,(.48,.61),strict=True):
        _seat_output(machine,cut.workpiece,(0.,.58,z),cut.label,cut.slot,flat=True)
    _motion_card(machine,4,(-.28,.53,.26))
    return machine


def brake_station(cover):
    """A folding apron above the pickup location of the completed workpiece."""
    name = "sheet-brake"
    machine = _station(name,"Sheet brake",.42,.33)
    machine.parts.append(_box(f"{name}.beam",(-.387,1.105,-.306),(.387,1.16,-.112),"steel-plate"))
    for side in (-1,1):
        x = side*.37
        machine.parts.append(_box(f"{name}.upright_{side}",(x-.025,.84,-.3),
                                  (x+.025,1.16,-.09),"galvanized-steel",house_item=name))
    machine.parts.extend((
        _box(f"{name}.clamp",(-.339,.979,-.194),(.339,1.12,-.142),"stainless-sheet"),
        _box(f"{name}.apron",(-.343,.876,-.164),(.343,.933,-.016),"galvanized-steel"),
        _box(f"{name}.pickup",(-.31,.846,-.015),(.31,.856,.316),"steel-plate",
             output_pickup="Sheet brake pickup"),
    ))
    case = cover.blank.pattern.part.removesuffix(".wrapper").replace("-"," ").capitalize()
    _seat_output(machine,cover,(0.,.856,.1505),f"{case} cover","fold")
    _seat_cracked_outputs(machine,cover,case)
    _motion_card(machine,5,(-.28,.53,.20))
    return machine


def _seat_cracked_outputs(machine, cover, case):
    """Lay the possible broken pieces of the supplied job. Only a unit receipt releases one.

    One heat supplies the sheet's ductility. As the die wears the tightest bends
    still fail first, with equal-radius stations ordered by stroke. This gives
    one more possible split per susceptible line, without sampling during export.
    """
    from material_physics import bend_crack_probability
    import sheet_metal as sheet

    pattern = cover.blank.pattern
    patterns, *_ = _tone_cover_recipe()
    if pattern != patterns.cover:
        return
    susceptible = sorted((b.inside_radius_m,i) for i,b in enumerate(pattern.bends)
                         if bend_crack_probability(pattern.material,pattern.thickness_m,b.inside_radius_m) > 0.)
    failed = []
    for _,station in susceptible:
        failed.append(station)
        lines = tuple(sorted(failed))
        recipe = "fold/crack-" + "-".join(str(i+1) for i in lines)
        pieces = sheet.cracked_cover(patterns,cover.blank,lines)
        # Keep each fragment's developed coordinates relative to the other pieces.
        # Separate the broken edges a sheet thickness so the cut can be seen.
        centre = .5*(np.min(pattern.outline_m,axis=0)+np.max(pattern.outline_m,axis=0))
        for n,part in enumerate(pieces,1):
            key = f"{recipe}/{n}"
            identity = f"{machine.identity}/{key}"
            part.identity = f"{identity}/sheet"
            corners = part.attributes["panel_corners_m"]
            mid = .5*(np.min(corners,axis=0)+np.max(corners,axis=0))
            dx,dz = mid[:2]-centre
            gap = pattern.thickness_m if n < len(pieces) else 0.
            revision = sha256((pattern.svg()+key).encode("utf-8")).hexdigest()
            piece = sheet.CutPanel(identity,cover.stock_key,cover.blank,(part,),revision)
            _seat_output(machine,piece,(dx,.856,.1505-dz-gap),
                         f"{case} cracked sheet {n}/{len(pieces)}",key,flat=True,fragment=True)


def _seat_output(machine, workpiece, anchor, label, recipe, *, flat=False, fragment=False):
    """Seat the manufactured mesh on the machine's shelf using its solid bounds."""
    from light_table_scene import _placed
    from vehicle_mesh import _node_solid_geometry

    parts = deepcopy(workpiece.parts)
    if flat:
        rotation = np.array(((1.,0.,0.),(0.,0.,1.),(0.,-1.,0.)))
        for part in parts:
            part.attributes = _placed(part.attributes,rotation,np.zeros(3))
            part.position = tuple(rotation @ part.position)
            part.half_extent_m = tuple(np.abs(rotation) @ part.half_extent_m)
    vertices = np.concatenate([_node_solid_geometry({**part.attributes,"reference_position":part.position})[0]
                               for part in parts])
    low, high = vertices.min(axis=0), vertices.max(axis=0)
    offset = np.asarray(anchor) - .5*(high+low)
    offset[1] = anchor[1]-low[1]
    for part in parts:
        part.position = tuple(np.asarray(part.position)+offset)
        part.attributes["pickup_workpiece"] = workpiece.identity
        machine.parts.append(part)
    revision = workpiece.fabrication_key if flat else sha256(workpiece.blank.pattern.svg().encode("utf-8")).hexdigest()
    parts[0].attributes.update(pickup_label=label,pickup_node=f"{machine.identity}.pickup",
                               pickup_producer=f"{machine.identity}.motion_board",pickup_recipe=recipe,
                               pickup_fabrication_key=revision,
                               pickup_height=float(high[1]-low[1]))
    if fragment:
        parts[0].attributes["pickup_fragment"] = True
    elif flat:
        parts[0].attributes.update(panel_mesh_reservation(parts[0].attributes,rotation))
    else:
        parts[0].attributes["pickup_case_part"] = workpiece.blank.pattern.part


def panel_mesh_reservation(attributes, frame):
    rings = (attributes["panel_corners_m"],*attributes["panel_holes_m"])
    boundaries = sum(map(len,rings))
    axis = np.subtract(rings[0][1],rings[0][0])
    crossings = 0
    for ring in rings:
        projected = np.asarray(ring) @ axis
        edges = tuple(zip(projected,np.roll(projected,-1)))
        crossings += max(sum(min(a,b) <= point < max(a,b) for a,b in edges) for point in projected)
    # Two faces with at most two triangles per interval in each slab, plus
    # the cut walls. Moving a fitting preserves its contour edge count.
    return {"sheet_mesh_capacity":int(6*boundaries*(crossings+1)),
            **{f"sheet_mesh_{axis}":frame[:,index].tolist() for index,axis in enumerate("uvn")}}


#: the brake's folding geometry: the clamp's nose bar radius (the bend's inside radius, the recipe's return radius), the
#: bending leaf's arm from the nose to where it bears on the sheet, and the clamp's length (the longest bend)
BRAKE_NOSE_RADIUS_M = .0004
BRAKE_LEAF_ARM_M = .020
BRAKE_LENGTH_M = .678


def brake_wear_law(stock_material="steel-plate", thickness_m=None, *, nose_material="stainless-sheet",
                   nose_radius_m=BRAKE_NOSE_RADIUS_M, leaf_arm_m=BRAKE_LEAF_ARM_M, length_m=BRAKE_LENGTH_M,
                   bends=()):
    """The brake's wear law from its materials (material_physics), for the brake_wear row: (wear_per_stroke, metres the
    nose radius grows on a right-angle bend; shortfall_deg_per_wear, degrees a 90-degree bend falls short per metre of it).

    A fold bends the sheet fully plastic: its moment is the plastic moment sigma_y L t^2 / 4, which the leaf puts on the
    nose bar as a force over the leaf's arm. The sheet's outer fibre slides round the nose by the arc it wraps,
    r pi/2 + t pi/4 (a right angle). Archard: the nose loses V = K F s / H, H its Brinell hardness in Pa, spread over the
    nose's contact (L by the wrapped arc): its radius grows by V over that area.

    The nose's radius is the bend's inside radius, and springback grows with it (Gardiner: R_i/R_f = 4x^3 - 3x + 1,
    x = R_i sigma_y / (E t)); the neutral fibre keeps its length, so the bend opens to alpha_f = alpha_i (R_i + t/2) /
    (R_f + t/2). The shortfall per metre of wear is how fast that falls with R_i at a right angle, the brake overbending to
    the new nose's springback no more than it did when new (the tape is the same)."""
    import math
    import lab_instrument as lab
    import material_physics as mp

    t = float(lab.SHEET if thickness_m is None else thickness_m)
    sheet = mp.substance(mp.PHYSICS[stock_material][0])
    nose = mp.substance(mp.PHYSICS[nose_material][0])
    moment = sheet.yield_pa * length_m * t * t / 4.
    force = moment / leaf_arm_m
    slide = nose_radius_m * math.pi / 2 + t * math.pi / 4
    hardness = nose.hardness_hb * 9.80665e6 if nose.hardness_hb > 0 else 3 * nose.yield_pa
    volume = nose.wear_k * force * slide / hardness
    wear_per_stroke = volume / (length_m * nose_radius_m * math.pi / 2)

    def delivered(r):
        x = r * sheet.yield_pa / (sheet.youngs_pa * t)
        final = r / (4 * x ** 3 - 3 * x + 1)
        return 90. * (r + t / 2) / (final + t / 2)

    h = nose_radius_m * 1e-3
    shortfall = (delivered(nose_radius_m) - delivered(nose_radius_m + h)) / h
    elongation, spread = mp.bend_ductility(stock_material)
    stations = [(*((np.asarray(bend.line_m[0])+bend.line_m[1])*.5).tolist(),bend.inside_radius_m)
                for bend in bends]
    return {"wear_per_stroke": wear_per_stroke, "shortfall_deg_per_wear": shortfall, "force_n": force,
            "slide_m": slide, "stock": stock_material, "nose": nose_material, "thickness_m": t,
            "elongation": elongation,"elongation_spread":spread,"nose_radius_m":nose_radius_m,
            "bend_stations":stations}


def tone_cover_for_pickup():
    """The nominal sound cover mesh for the supplied cover job's pickup template."""
    import sheet_metal as sheet
    import fab_kpath

    patterns, passes, spec, cutting, folding = _tone_cover_recipe()
    blank = sheet.cut_sheet(patterns.cover,spindle_passes=passes,stock_size_m=spec.size_m,
                           stock_material=spec.material,stock_thickness_m=spec.thickness_m,**cutting)
    identity = "sheet-brake/cover/1"
    parts = sheet.bent_cover(patterns,blank)
    for part in parts:
        part.identity = f"{identity}/{part.identity}"
    return sheet.FormedCover(identity,"case-steel",blank,fab_kpath.duration(sheet.brake_tape(patterns.cover,**folding)),parts)


def _tone_cover_recipe():
    import lab_instrument as lab
    import sheet_metal as sheet
    from tone_generator_parts import tone_generator

    patterns = sheet.case_patterns(tone_generator({}),k_factor=.4,return_radius_m=.0004,
                                   vents=[sheet.Vent("top",(.065,.080),(.04,.012))])
    passes = [sheet.SpindlePass(i,1,"drill",.002,.004) for i in range(len(patterns.cover.drills))]
    passes.append(sheet.SpindlePass(0,2,"bevel",.00025,.003))
    stock = sheet.SheetStock("steel-plate",lab.SHEET,(.6,.6))
    return (patterns, passes, stock, dict(speed=.03,acceleration=.12,power=.5),
            dict(feed_m_s=.03,accel_m_s2=.12,angular_rad_s=.5,angular_accel_rad_s2=2.))


def panel_cuts(patterns, label):
    """Prepare the matching solid and controller tapes from each workbench face."""
    import sheet_metal as sheet

    for index,(name,pattern) in enumerate((("front",patterns.front),("rear",patterns.back)),1):
        size = sheet.SheetStock(pattern.material,pattern.thickness_m,(.6,.6))
        blank, phases = sheet.plan_flat_panel(pattern,size,speed=.03,acceleration=.12,power=.5)
        identity = f"sheet-cutter/panel/{index}"
        work = sheet.CutPanel(identity,name,blank,(sheet._panel_part(identity,blank),))
        yield PanelCut(name,f"{label} {name} panel",work,tuple(phases))


def tone_panel_cuts():
    patterns, _, _, _, _ = _tone_cover_recipe()
    return tuple(panel_cuts(patterns,"Tone generator"))


def _write_recipe(folder, destination, recipe, label, program, count):
    import fab_kpath

    phases = []
    for phase in program:
        tape = folder / f"{recipe}-{phase.name}.f64"
        data = np.asarray(phase.tape,dtype="<f8")
        data.tofile(tape)
        phases.append({"name":phase.name,"file":tape.relative_to(destination).as_posix(),
                       "origin":phase.origin,"duration":fab_kpath.duration(data)})
    return {"name":recipe,"label":label,"stock":count,"phases":phases}


def _workpiece_graph(cut):
    machine = _machine(cut.workpiece.identity,cut.label,"")
    machine.parts.extend(cut.workpiece.parts)
    return machine.build_graph()


def write_panel_cuts(destination, cuts):
    """Record the cutter inputs and corresponding Machine Sim solids for a saved order."""
    import json

    destination.mkdir()
    jobs = []
    for cut in cuts:
        job = _write_recipe(destination,destination,cut.slot,cut.label,cut.phases,1)
        pattern = cut.workpiece.blank.pattern
        workpiece = destination / f"{cut.slot}.machine.json"
        workpiece.write_text(json.dumps(_workpiece_graph(cut),separators=(",",":")),encoding="utf-8")
        drawing = destination / f"{cut.slot}.svg"
        drawing.write_text(pattern.svg(),encoding="utf-8")
        job.update(workpiece=workpiece.name,drawing=drawing.name,
                   material=pattern.material,thickness_m=pattern.thickness_m)
        jobs.append(job)
    (destination / "jobs.json").write_text(json.dumps(jobs,indent=2)+"\n",encoding="utf-8")


def read_panel_order(order, *, faces=("front","rear"), allow_nocase=False):
    """Load the saved cutter packets and verify their workpieces against the authored draft."""
    import json

    from workbench import load_panel_draft

    if not faces or set(faces)-{"front","rear"}:
        raise ValueError("Select the front or rear face from the saved order")
    label,draft = load_panel_draft(order / "draft.json")
    if draft.nocase:
        if not allow_nocase:
            raise ValueError("This order has no case to cut")
        return draft, ()
    folder = order / "sheet"
    manifest = json.loads((folder / "jobs.json").read_bytes())
    cuts = tuple(_read_panel_cut(folder,manifest,cut) for cut in panel_cuts(draft.patterns,label)
                 if cut.slot in faces)
    return draft,cuts


def _read_panel_cut(folder, manifest, cut):
    from hashlib import sha256
    import json

    import fab_kpath

    face = cut.slot
    [job] = [job for job in manifest if job["name"] == face]
    pattern = cut.workpiece.blank.pattern
    if (job["material"],job["thickness_m"],job["stock"]) != (pattern.material,pattern.thickness_m,1):
        raise ValueError(f"{face}: the saved stock differs from the draft")
    model = f"{face}.machine.json"
    model_bytes = (folder / model).read_bytes()
    if job["workpiece"] != model or model_bytes != json.dumps(
            _workpiece_graph(cut),separators=(",",":")).encode():
        raise ValueError(f"{face}: the saved workpiece differs from the draft")
    digest = sha256(face.encode() + model_bytes)
    phases = []
    for record,phase in zip(job["phases"],cut.phases,strict=True):
        filename = f"{face}-{phase.name}.f64"
        if (record["name"],record["file"],tuple(record["origin"]),record["duration"]) != (
                phase.name,filename,phase.origin,fab_kpath.duration(phase.tape)):
            raise ValueError(f"{face}: the saved phase differs from the draft")
        data = (folder / filename).read_bytes()
        if data != np.asarray(phase.tape,dtype="<f8").tobytes():
            raise ValueError(f"{face}: the saved {phase.name} tape differs from the draft")
        digest.update(data)
        phases.append(replace(phase,tape=np.frombuffer(data,dtype="<f8")))
    return replace(cut,phases=tuple(phases),workpiece=replace(cut.workpiece,fabrication_key=digest.hexdigest()))


def panel_order_geometry(order, routes=None):
    """Lower verified cut solids to the desktop's existing float vertex layout."""
    from tempfile import TemporaryDirectory
    from hashlib import sha256
    import json

    import fab_kpath
    from crt_bench import route_rear_patch
    from light_table_scene import Placement, compose
    from studio_property import cable_grip, mounted_surfaces, panel_pcb_geometry
    from vehicle_mesh import _node_solid_geometry
    from workbench import fitted_panel_boards

    def store_mesh(path, vertices):
        if not path.is_file():
            with TemporaryDirectory(dir=path.parent) as staging:
                target = Path(staging) / path.name
                vertices.tofile(target)
                target.replace(path)

    draft,cuts = read_panel_order(order, allow_nocase=True)
    receipts = []
    pcb_receipts = []
    for cut in cuts:
        node, = _workpiece_graph(cut)["nodes"]
        points,normals = _node_solid_geometry(node)
        vertices = np.column_stack((points,normals)).astype("<f4")
        mesh = order / "sheet" / f"{cut.workpiece.fabrication_key}.f32"
        store_mesh(mesh,vertices)
        bounds = np.concatenate((points.min(axis=0),points.max(axis=0)))
        phases = " ".join(" ".join((phase.name,str(fab_kpath.duration(phase.tape)),
                                     *(str(value) for value in phase.origin))) for phase in cut.phases)
        receipts.append(" ".join((cut.slot,cut.workpiece.fabrication_key,str(len(vertices)),
                                  *(str(value) for value in bounds),str(len(cut.phases)),phases)))
        for board in fitted_panel_boards(draft,rear=cut.slot=="rear"):
            for material,variants in panel_pcb_geometry(board).items():
                for detail,geometry in enumerate(variants):
                    vertices = np.column_stack(geometry).astype("<f4")
                    mesh = order / "sheet" / f"{board.revision}-{material}-{detail}.f32"
                    store_mesh(mesh,vertices)
                    pcb_receipts.append(" ".join((cut.slot,board.identity,board.revision,material,
                                                  str(detail),str(len(vertices)))))
    harness_receipts = []
    if routes:
        (order / "sheet").mkdir(exist_ok=True)
    for model,recipe in (routes or {}).items():
        layout = route_rear_patch(recipe,draft.moves_mm)
        layout.lines.clear()
        world = compose([Placement("lead",layout,tuple(recipe["origin"]),np.asarray(recipe["axes"]).T)])
        key = sha256(json.dumps((recipe,draft.moves_mm),sort_keys=True,separators=(",",":")).encode()).hexdigest()
        for node in world["nodes"]:
            if node.get("connected_to") and (grip := cable_grip(node)):
                harness_receipts.append(" ".join(("grip",json.dumps(model),
                    *(str(value) for value in (*grip["position"],*grip["normal"],grip["radius"])))))
        for material,variants in mounted_surfaces(world).items():
            for detail,geometry in enumerate(variants):
                vertices = np.column_stack(geometry).astype("<f4")
                store_mesh(order / "sheet" / f"{key}-{material}-{detail}.f32",vertices)
                harness_receipts.append(" ".join(("mesh",json.dumps(model),key,material,
                                                   str(detail),str(len(vertices)))))
    return "\n".join(receipts),"\n".join(pcb_receipts),"\n".join(harness_receipts)


def export_motion_boards(nodes, destination, *, flat_cuts=None):
    """Lower the placed cards' named pins and the supplied sheet jobs."""
    import fab_chips
    import pcb
    import sheet_metal as sheet
    from printed_parts import PARTS
    from stock import bench_printer_stock

    placed = [(node["identity"],pcb.machine_from_record(node["pcb_machine"]))
              for node in nodes if node.get("pcb_machine",{}).get("name") in
              {"sheet-cutter","sheet-brake","filament-printer"}]
    if not placed:
        return []
    patterns, passes, stock, cutting, folding = _tone_cover_recipe()
    _, cut = sheet._cut_plan(patterns.cover,spindle_passes=passes,spindle_clearance_m=.005,
                             stock_size_m=stock.size_m,stock_material=stock.material,
                             stock_thickness_m=stock.thickness_m,**cutting)
    fold = sheet.brake_tape(patterns.cover,**folding)
    recipes = {"sheet-cutter":[("cover","Tone generator cover",cut,1)],
               "sheet-brake":[("fold","Fold cover",[sheet._MotionPhase("fold",fold,(0.,)*5)],0)]}
    cuts = panel_cuts(patterns,"Tone generator") if flat_cuts is None else flat_cuts
    recipes["sheet-cutter"].extend((cut.slot,cut.label,cut.phases,1) for cut in cuts)
    if tuple(recipe for recipe,_,_,_ in recipes["sheet-cutter"]) != fab_chips.SHEET_JOBS:
        raise ValueError("The cutter's prepared jobs differ from the slots on its board")
    filament = {}
    if any(machine.name == "filament-printer" for _,machine in placed):
        recipes["filament-printer"] = []
        for key in fab_chips.NETWORK_PRINT_JOBS:
            preset = PARTS["bracket" if key == "custom" else key]
            tape,cost = preset.prepare()
            recipes["filament-printer"].append((key,"Custom mesh" if key == "custom" else preset.label,
                                               [sheet._MotionPhase("extrude",tape,(0.,)*3)],0))
            filament[key] = cost
    cutters = {board.rpartition("/")[0].rpartition("/")[0]:board
               for board,machine in placed if machine.name == "sheet-cutter"}
    result = []
    for index,(board,machine) in enumerate(placed):
        folder = destination / "sheet-motion" / str(index)
        descriptor = next(path for path in pcb.write_python_rows(machine,folder) if path.name.endswith(".motion.pyrow"))
        chips = machine.chips()
        chip = chips["motion"]
        capacity = chips["jobmem"].settings["capacity_bytes"]
        programs = recipes[machine.name]
        tape_size = max(program[0].tape.nbytes for _,_,program,_ in programs)
        if machine.name == "filament-printer":
            tape_size = fab_chips.TAPE.stride*8
        next_size = max(program[1].tape.nbytes if len(program)>1 else 8 for _,_,program,_ in programs)
        if tape_size + next_size > capacity:
            raise ValueError(f"{board}: prepared tapes exceed job memory")
        pins = {pin.name:pin.signal for pin in chip.pins}
        inputs, outputs = pcb.python_ports(chip)
        fields = {}
        for pin,kind in (*inputs,*outputs):
            signal = pins[pin]
            if kind == "Bytes":
                count = signal.lanes * signal.frame * calcsize(pcb.PACK[signal.element])
                fields[pin] = ("uint8",{"tape":tape_size,"next_tape":next_size}.get(pin,count))
            else:
                fields[pin] = (kind.lower(),1)
        if machine.name == "filament-printer":
            fields["picked"] = ("uint8",8*len(programs))
        class_path = folder / "motion.class.txt"
        lines = [f"nodus.table-class.v1\nclass {machine.name}"]
        lines.extend(f"field {pin} {storage} {count}" for pin,(storage,count) in fields.items())
        class_path.write_text("\n".join(lines)+"\n",encoding="utf-8")
        jobs = [_write_recipe(folder,destination,*program) for program in programs]
        room = board.rpartition("/")[0].rpartition("/")[0]
        source = cutters[room] if machine.name == "sheet-brake" else ""
        result.append({"board":board,"source":source,"stock":int(not source),
                       "class":class_path.relative_to(destination).as_posix(),
                       "descriptor":descriptor.relative_to(destination).as_posix(),"phases":jobs[0]["phases"],
                       "jobs":jobs})
        if machine.name == "filament-printer":
            result[-1]["filament"] = bench_printer_stock().items["filament"].count
            for job in jobs:
                job["filament"] = filament[job["name"]]
    return result

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

# the machines themselves, and what they make: a cut blank, and a folded case from it
manufacture.declare_catalogue("sheet-machine", ("sheet-cutter", "sheet-brake"), make="Studio", version="1",
                              lot="chassis-sheet-1", batch="0", made_by=manufacture.FABRICATOR["assembler"])
manufacture.declare("sheet/cut-blank", make="Studio", model="sheet-blank", version="1", lot="aluminium-sheet-1",
                    batch="0", made_by=manufacture.FABRICATOR["cutter"])
manufacture.declare("sheet/cover-blank", make="Studio", model="cover-blank", version="1", lot="chassis-sheet-1",
                    batch="0", made_by=manufacture.FABRICATOR["cutter"])
manufacture.declare("sheet/folded-case", make="Studio", model="folded-case", version="1", lot="chassis-sheet-1",
                    batch="0", made_by=manufacture.FABRICATOR["brake"])
manufacture.declare("sheet/cracked-blank", make="Studio", model="cracked-blank", version="1", lot="chassis-sheet-1",
                    batch="0", made_by=manufacture.FABRICATOR["brake"],revision="cracked-blank-1")
# the two-piece shaped iron strap the brake forms around component profiles (fabrication.emit_shaped_iron_strap)
manufacture.declare("strap/shaped-iron", make="Studio", model="shaped-iron-strap", version="1", lot="iron-bar-1",
                    batch="0", made_by=manufacture.FABRICATOR["brake"])
