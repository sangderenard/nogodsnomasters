"""Compile the electrical behavior of a workbench PCB from its placed parts."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, replace
import json
from math import isfinite
import os
from pathlib import Path
from typing import TYPE_CHECKING

from stock import key_of

if TYPE_CHECKING:
    from board_layout import Job
    from machines import Machine, MachinePart
    from sheet_metal import CasePatterns


@dataclass(frozen=True)
class PanelDraft:
    patterns: CasePatterns
    front_boards: tuple[Job, ...]
    rear_board: Job | None
    machine: Machine
    moves_mm: dict
    catalogue_key: str = ""
    internal_boards: tuple[Job, ...] = ()
    nocase: bool = False

    @property
    def order_layouts(self):
        rear = (self.rear_board,) if self.rear_board is not None else ()
        return self.front_boards + rear + self.internal_boards


@dataclass(frozen=True)
class FittedPanelBoard:
    identity: str
    revision: str
    parts: tuple[MachinePart, ...]


def fitted_panel_boards(draft, *, rear):
    """Fit the authored boards using the same layout and mounting rules as the instrument."""
    import back_panel
    import front_panel
    from board_layout import fabrication_files, fabrication_key

    layouts = ((draft.rear_board,) if draft.rear_board is not None else ()) if rear else draft.front_boards
    if not layouts:
        return ()
    role = "back-board" if rear else "panel-board"
    instrument = deepcopy(draft.machine)
    previous = tuple(part.identity for part in instrument.parts if part.part_role == role)
    instrument.parts = [part for part in instrument.parts if not any(
        part.identity == name or part.identity.startswith(name+".") for name in previous)]
    jobs = (back_panel.fit(instrument),) if rear else tuple(front_panel.fit(instrument))
    revisions = tuple(fabrication_key(fabrication_files(layout)) for layout in layouts)
    if any(job is None for job in jobs) or tuple(fabrication_key(fabrication_files(job)) for job in jobs) != revisions:
        raise ValueError("The fitted PCBs do not match the board jobs in the draft")
    bodies = [part for part in instrument.parts if part.part_role == role]
    return tuple(FittedPanelBoard(body.identity,revision,tuple(part for part in instrument.parts
                                  if part.identity == body.identity or part.identity.startswith(body.identity+".")))
                 for body,revision in zip(bodies,revisions,strict=True))


MOVABLE_FITTINGS = {"control-knob", "control-button", "indicator", "bnc-jack", "rca-jack", "fader-slot",
                   "automation-port", "link-port"}


def panel_draft(machine, *, k_factor, return_radius_m, vents=(), front_cutouts=(), back_cutouts=(), moves_mm=None):
    """Prepare the metal patterns and fabrication-ready PCB layouts from one machine draft."""
    import back_panel
    import front_panel
    from sheet_metal import case_patterns

    if moves_mm:
        machine = deepcopy(machine)
        parts = {part.identity:part for part in machine.parts}
        for name, offset in moves_mm.items():
            part = parts.get(name)
            if part is None or not part.attributes.get("panel_mount") or part.part_role not in MOVABLE_FITTINGS:
                raise ValueError(f"{name}: no movable panel fitting")
            if (not isinstance(offset,(list,tuple)) or len(offset) != 2 or
                    not all(type(value) in (int,float) and isfinite(value) for value in offset)):
                raise ValueError(f"{name}: enter two finite offsets in millimetres")
            moving = [part]
            if part.part_role == "fader-slot":
                owner, _, control = name.rpartition(".fader_slot_")
                moving.append(parts[f"{owner}.fader_{control}"])
            for fitting in moving:
                x,y,z = fitting.position
                fitting.position = x+offset[0]*.001, y+offset[1]*.001, z
    patterns = case_patterns(machine,k_factor=k_factor,return_radius_m=return_radius_m,vents=vents,
                             front_cutouts=front_cutouts,back_cutouts=back_cutouts)
    front = tuple(job for job,_,_ in front_panel.panel_layouts(machine))
    rear = back_panel.panel_layout(machine)
    back = rear[1][0] if rear else None
    for board in front + ((back,) if back is not None else ()):
        if board.unrouted:
            raise ValueError(f"{board.design.name}: {len(board.unrouted)} connections are still unrouted")
    return PanelDraft(patterns,front,back,machine,dict(moves_mm or {}))


def load_panel_draft(path: Path):
    """Open a saved workbench draft against the source machine in the catalogue."""
    return parse_panel_draft(json.loads(path.read_text(encoding="utf-8")))


def parse_panel_draft(source, *, fabricator_order=False):
    from machines import Machine
    from studio_parts import instrument_builders
    from tone_generator_parts import tone_generator

    if not isinstance(source,dict) or not isinstance(source.get("machine"),str):
        raise ValueError("Select the source machine for the panel draft")
    nocase = source.get("nocase", False)
    if type(nocase) is not bool:
        raise ValueError("The nocase option must be true or false")
    key = source["machine"]
    if key == "acme-safe":
        from safe_parts import safe_machine, SLOTS
        machine = safe_machine(installed=source.get("installed", SLOTS), enabled=source.get("enabled"))
    elif key == "tone-generator-waveform":
        from tone_waveform_board import waveform_generator

        machine = waveform_generator()
    elif key == "tone-generator":
        machine = tone_generator({})
    else:
        builder = instrument_builders().get(key)
        if builder is None:
            raise ValueError(f"{key}: no machine in the instrument catalogue")
        machine = builder()
    hull = {"wrapper", "bottom-pan", "front-panel", "back-panel"}
    if not isinstance(machine,Machine) or not hull <= {part.attributes.get("hull") for part in machine.parts}:
        raise ValueError(f"{key}: no developable machine case")
    moves = source.get("moves_mm",{})
    if not isinstance(moves,dict):
        raise ValueError("Give panel offsets by fitting identity")
    draft = panel_draft(machine,k_factor=.4,return_radius_m=.0004,moves_mm=moves)
    if fabricator_order or source.get("include_internal_boards") is True:
        import pcb
        from board_from_pcb import lay_out

        layouts = []
        for part in draft.machine.parts:
            board = part.attributes.get("workbench_order_board")
            if board is None:
                continue
            layout = lay_out(pcb.machine_from_record(part.attributes["pcb_machine"]), board)
            if layout.unrouted:
                raise ValueError(f"{layout.design.name}: {len(layout.unrouted)} connections are still unrouted")
            layouts.append(layout)
        draft = replace(draft, internal_boards=tuple(layouts))
    if key == "acme-safe":
        # the Safe's boards are its own authored layouts, ordered with its case
        from safe_parts import layouts as safe_layouts
        jobs = safe_layouts()
        draft = replace(draft, internal_boards=tuple(jobs[p.attributes["safe_board"]] for p in machine.parts
                                                     if "safe_board" in p.attributes))
    return machine.label,replace(draft,catalogue_key=key,nocase=nocase)


def panel_orders_directory(disk: Path):
    """Preserve full revision IDs on the Fabricator drive, including under an embedded Windows host."""
    root = disk.resolve()
    if os.name == "nt":
        absolute = str(root)
        if not absolute.startswith("\\\\?\\"):
            if absolute.startswith("\\\\"):
                root = Path("\\\\?\\UNC\\"+absolute[2:])
            else:
                root = Path("\\\\?\\"+absolute)
    return root / "workbench" / "board-orders"


def design_simulation_card(machine, host, name, bindings, socket, implementation, *, library_row=None):
    """Negotiate the object interface, then lay out both halves of the card edge."""
    from board_from_pcb import lay_out

    interface = socket.negotiate(implementation)
    fitted = socket.connect(machine,host,name,bindings,library_row=library_row)
    carrier,card = (lay_out(fitted,board) for board in (host,name))
    if carrier.unrouted or card.unrouted:
        raise ValueError("The simulation card and carrier need a complete PCB layout")
    return interface,carrier,card


MATH_NOTEBOOK = """# chip: gain
# input: samples f64 4
# input: gain_factor f64 4
# output: scaled f64 4

def gain(samples, gain_factor):
    return samples * gain_factor
"""


def math_expansion(name, request, binding):
    """Build a card and mating footprint from one declared tensor pinout."""
    import pcb
    from simulation_override import OverridePort, SimulationOverride, TensorMessage

    ports = tuple(OverridePort(column["name"],"in" if column["role"] == "input" else "out",
                  (TensorMessage(column["name"],column["dtype"],tuple(column["shape"])),))
                  for column in request["columns"])
    socket = SimulationOverride("math-expansion",ports,binding["tool"],connector_profile="expansion-20")
    host = [pcb.Chip(f"host_{direction}","nodus",tuple(pcb.Pin(port.name,other,pcb.TENSOR_HANDLE)
            for port in ports if port.direction == direction),source="Nodus canvas tensor ports")
            for direction,other in (("in","out"),("out","in"))]
    carrier = pcb.Machine(name,[pcb.Board("carrier",host)])
    pins = {port.name:f"host_{port.direction}.{port.name}" for port in ports}
    contract = socket.contract()
    fitted = socket.connect(carrier,"carrier",name,pins)
    chip = fitted.chips()[name]
    chip.settings.update(part=name,simulation_override=contract,llvm_binding=binding)
    return fitted,contract


def math_chip(source):
    """Translate the editable notebook header to the existing Python-chip contract."""
    import ast
    from math import prod
    import re
    import shlex

    import pcb

    lines = source.splitlines()
    header = re.fullmatch(r"# chip: ([a-zA-Z_][a-zA-Z_0-9]{0,31})",lines[0] if lines else "")
    if not header:
        raise ValueError("Start the notebook with '# chip: name'")
    name = header[1]
    native_types = {"f64":"float64", "i32":"int32", "i64":"int64", "u8":"uint8"}
    elements = {storage:element for element,storage in pcb.STORAGE.items() if element != "c128"}
    columns, pins = [], []
    for line in lines[1:]:
        if not line.startswith(("# input:","# output:")):
            break
        role, declaration = line[2:].split(":",1)
        fields = shlex.split(declaration)
        if len(fields) != 3 or not re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]{0,31}",fields[0]):
            raise ValueError("Use '# input: name f64 4' or '# output: name f64 4'")
        pin, dtype, shape_text = fields
        if dtype not in native_types or not re.fullmatch(r"[1-9][0-9]*(x[1-9][0-9]*){0,3}",shape_text):
            raise ValueError("Use f64, i32, i64 or u8 and a shape such as 4 or 2x3")
        shape = [int(extent) for extent in shape_text.split("x")]
        if prod(shape) > 65536 or len(columns) == 16:
            raise ValueError("A chip supports up to 16 ports of at most 65536 elements")
        columns.append({"name":pin,"role":role,"dtype":dtype,"shape":shape})
        pins.append(pcb.Pin(pin,"in" if role == "input" else "out",pcb.Signal(elements[dtype],prod(shape))))
    inputs = [column for column in columns if column["role"] == "input"]
    outputs = [column for column in columns if column["role"] == "output"]
    if not inputs or not outputs or inputs+outputs != columns or max(len(inputs),len(outputs)) > 8:
        raise ValueError("Declare one to eight inputs first, then one to eight outputs")
    module = ast.parse(source)
    entry = next((node for node in module.body if isinstance(node,ast.FunctionDef) and node.name == name),None)
    if entry is None or [arg.arg for arg in entry.args.posonlyargs+entry.args.args] != [c["name"] for c in inputs]:
        raise ValueError("The chip function's arguments must match the input declarations in order")
    chip = pcb.Chip(name,"python",tuple(pins),source=f"source.py:{name}")
    request = {"row_entry":name,"columns":columns,"backend":"llvm","allow_uncompiled":False}
    values = [{"function":name,"parameter":c["name"],"storage":"span","dtype":native_types[c["dtype"]],
               "rank":len(c["shape"]),"shape":c["shape"],"python_type":"src.common.tensors.abstraction.AbstractTensor"}
              for c in inputs]
    return chip,request,values


def put_panel_order(disk, machine, manifests, *, nocase=False):
    """Publish the saved fitting revision, executable PCB jobs and sheet programs on the drive."""
    from hashlib import sha256
    from tempfile import TemporaryDirectory
    import re

    from fab_process import FabBus
    from server_os import Server
    from sheet_metal_parts import panel_cuts, write_panel_cuts

    if not re.fullmatch(r"[A-Za-z0-9_-]+",machine):
        raise ValueError("Select the saved machine draft")
    draft_path = disk / "workbench" / "panel-drafts" / f"{machine}.json"
    missing_draft = None
    try:
        source = draft_path.read_bytes()
        definition = json.loads(source)
    except FileNotFoundError as error:
        missing_draft = error
        definition = {"machine": machine}
    if nocase:
        definition["nocase"] = True
        source = json.dumps(definition, sort_keys=True).encode("utf-8")
    label,draft = parse_panel_draft(definition, fabricator_order=True)
    if missing_draft is not None and not draft.internal_boards:
        raise missing_draft
    if draft.internal_boards:
        # The stored draft tells the acceptance path to replay the full order.
        # Older stored panel-only orders still replay their original boards.
        definition["include_internal_boards"] = True
        source = json.dumps(definition, sort_keys=True).encode("utf-8")
    if draft.catalogue_key != machine:
        raise ValueError("The draft belongs to a different machine")
    layouts = draft.order_layouts
    if not layouts:
        raise ValueError("The saved draft has no panel boards")
    server = Server(manifests,FabBus())
    files = {}
    boards = []
    for layout in layouts:
        job,_ = server.fabricate(layout)
        board_path = job.steps[0].value
        job_path = f"/jobs/{job.name}.job"
        files[job_path] = server.store.get(job_path)
        files.update((path,text) for path,text in server.store.files.items() if path.startswith(board_path+"/"))
        boards.append({"name":job.name,"board":board_path,"job":job_path})
    # The order identifies the authored draft and its exact manufacturing products.
    revision = sha256(source+json.dumps(files,sort_keys=True).encode()).hexdigest()
    orders = panel_orders_directory(disk)
    order = orders / revision
    orders.mkdir(parents=True,exist_ok=True)
    if not order.is_dir():
        with TemporaryDirectory(dir=orders) as staging:
            bundle = Path(staging) / "order"
            for name,text in files.items():
                file = bundle / name.removeprefix("/")
                file.parent.mkdir(parents=True,exist_ok=True)
                file.write_bytes(text.encode("utf-8"))
            (bundle / "draft.json").write_bytes(source)
            (bundle / "order.json").write_text(json.dumps({"machine":machine,"boards":boards},indent=2)+"\n",
                                               encoding="utf-8")
            if not draft.nocase:
                write_panel_cuts(bundle / "sheet",panel_cuts(draft.patterns,label))
            try:
                bundle.rename(order)
            except OSError:
                if not order.is_dir():
                    raise
    if not draft.nocase and not (order / "sheet").is_dir():
        # Earlier orders already have the same revision identity and immutable draft.
        if (order / "draft.json").read_bytes() != source:
            raise ValueError("The saved order has a different panel draft")
        with TemporaryDirectory(dir=orders) as staging:
            sheet = Path(staging) / "sheet"
            write_panel_cuts(sheet,panel_cuts(draft.patterns,label))
            try:
                sheet.rename(order / "sheet")
            except OSError:
                if not (order / "sheet").is_dir():
                    raise
    return order,len(boards)


def panel_editor(draft):
    """Develop the drawable faces from the same openings sent to the cutter."""
    machine = draft.machine
    parts = {part.identity:part for part in machine.parts}
    faces = []
    for name,pattern,face in (("Front",draft.patterns.front,"front"),("Rear",draft.patterns.back,"back")):
        stock = parts[pattern.part]
        rack = stock.attributes.get("rack") if face == "front" else None
        origin = rack["case_front_m"][:2] if rack else stock.position[:2]
        cuts = list(pattern.cutouts_m)
        holes = {hole.source:hole for hole in pattern.drills}
        fittings = []
        for part in machine.parts:
            mount = part.attributes.get("panel_mount",{})
            if mount.get("face") != face or part.part_role not in MOVABLE_FITTINGS:
                continue
            offset = draft.moves_mm.get(part.identity,(0.,0.))
            if hole := holes.pop(part.identity,None):
                center = hole.center_m
                half = (hole.diameter_m*.5,)*2
                round_hole = True
            elif half := mount.get("window_half_m"):
                center = tuple(part.position[i]-origin[i] for i in range(2))
                window = next((contour for contour in cuts if len(contour) == 4 and all(
                    abs(min(point[i] for point in contour)-(center[i]-half[i])) < 1e-9 and
                    abs(max(point[i] for point in contour)-(center[i]+half[i])) < 1e-9 for i in range(2))),None)
                if window is None:
                    continue
                cuts.remove(window)
                round_hole = False
            else:
                continue
            fittings.append({"id":part.identity,"label":part.attributes.get("control_label") or
                             part.identity.rsplit(".",1)[-1].replace("_"," "),
                             "center":[center[i]*1000-offset[i] for i in range(2)],
                             "half":[value*1000 for value in half],"round":round_hole})
        faces.append({"name":name,"outline":[[x*1000,y*1000] for x,y in pattern.outline_m],
                      "windows":[[[x*1000,y*1000] for x,y in contour] for contour in cuts],
                      "holes":[[hole.center_m[0]*1000,hole.center_m[1]*1000,hole.diameter_m*500]
                               for hole in holes.values()],"fittings":fittings})
    return {"machine":draft.catalogue_key or machine.identity,"label":machine.label,"faces":faces,
            "offsets":draft.moves_mm}


def circuit_parts():
    """The board footprints with existing Electrofluid models or connector semantics."""
    from board_layout import FOOTPRINTS

    return {"R":("Resistor","resistor","1000",FOOTPRINTS["axial"]()),
            "C":("Ceramic capacitor","capacitor","1e-7",FOOTPRINTS["disc"]()),
            "E":("Electrolytic capacitor","capacitor","1e-5",FOOTPRINTS["radial"]()),
            "J":("IDC header","header","",FOOTPRINTS["idc"](6))}


CIRCUIT_DRAFT_SCHEMA = "machine-sim.circuit-draft.v1"


def circuit_editor():
    """Export the same footprints the router will use and a playable starter circuit."""
    types = []
    for key,(label,_,value,footprint) in circuit_parts().items():
        types.append({"key":key,"label":label,"value":value,"size":footprint.body,
                      "pads":[[pad.number,pad.x,pad.y] for pad in footprint.pads]})
    source = "\n".join((CIRCUIT_DRAFT_SCHEMA,'board "bench-rc" 60 45 48000',
        'part "J1" "J" "" 10 12 0','part "R1" "R" "1000" 25 12 0','part "C1" "C" "1e-7" 40 23 0',
        'pin "J1" "1" "IN"','pin "R1" "1" "IN"','pin "R1" "2" "OUT"','pin "C1" "1" "OUT"',
        'pin "J1" "2" "OUT"','pin "J1" "3" "GND"','pin "C1" "2" "GND"',
        'input "vin" "IN"','output "vout" "OUT"',""))
    return {"types":types,"source":source}


def parse_circuit_draft(source):
    """Read a bench circuit as the same Design the Fabricator routes and assembles."""
    import re
    from shlex import split

    from board_layout import Component, Design, _pad_xy

    lines = source.splitlines()
    if not lines or lines[0] != CIRCUIT_DRAFT_SCHEMA:
        raise ValueError("Unsupported workbench circuit draft")
    parts = circuit_parts()
    components,nets,inputs,outputs,pins = {},{},{},{},set()
    board = None
    for line in lines[1:]:
        fields = split(line)
        if not fields:
            continue
        record,*values = fields
        if record == "board" and board is None and len(values) == 4:
            name,width,height,rate = values
            width,height,rate = (float(width),float(height),float(rate))
            if (not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*",name) or not 0 < width <= 230
                or not 0 < height <= 160 or not isfinite(rate) or rate <= 0):
                raise ValueError("Use a board name, a positive rate and a size that fits 230 x 160 mm stock")
            board = name,width,height,rate
        elif record == "part" and len(values) == 6:
            ref,key,value,x,y,rotation = values
            if ref in components or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",ref) or key not in parts:
                raise ValueError(f"{ref}: invalid or duplicate board part")
            _,kind,_,footprint = parts[key]
            coords = float(x),float(y),float(rotation)
            if not all(isfinite(number) for number in coords):
                raise ValueError(f"{ref}: placement must be finite")
            components[ref] = Component(ref,footprint,value,coords[:2],coords[2],kind)
        elif record == "pin" and len(values) == 3:
            ref,pad,net = values
            if (ref,pad) in pins or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*",net):
                raise ValueError(f"{ref}.{pad}: connect each pad to one named net")
            nets.setdefault(net,[]).append((ref,pad))
            pins.add((ref,pad))
        elif record in {"input","output"} and len(values) == 2:
            column,net = values
            mapping = inputs if record == "input" else outputs
            if column in mapping:
                raise ValueError(f"{column}: duplicate interface column")
            mapping[column] = net
        else:
            raise ValueError(f"Invalid circuit draft record: {record}")
    if board is None or not components:
        raise ValueError("Place at least one component on the board")
    name,width,height,rate = board
    for component in components.values():
        for pad in component.footprint.pads:
            x,y = _pad_xy(component,pad)
            radius = pad.size*.5
            if not radius <= x <= width-radius or not radius <= y <= height-radius:
                raise ValueError(f"{component.ref}.{pad.number} is off the board")
    for ref,pad in pins:
        part = components.get(ref)
        if part is None or pad not in {item.number for item in part.footprint.pads}:
            raise ValueError(f"{ref}.{pad} is not a placed pad")
    return Design(name,width,height,list(components.values()),nets),rate,inputs,outputs


def circuit_model(design, *, rate, inputs, outputs):
    """Place the routed design's electrical components on an Electrofluid board.

    Inputs map law columns to nets with an applied voltage relative to GND.
    Outputs map law columns to measured nets. Component values are in SI.
    Connectors define physical access to nets and carry no companion state.
    """
    from pcb_sim.pcb_sim import C, PCB, R, VSource

    if not isfinite(rate) or rate <= 0:
        raise ValueError("A board law needs a positive sample rate")
    if not inputs or not outputs:
        raise ValueError("Name the board's voltage inputs and outputs")
    if inputs.keys() & outputs.keys() or any(not name.isidentifier() for name in (*inputs,*outputs)):
        raise ValueError("Use distinct identifiers for the board's input and output columns")
    if len(set(inputs.values())) != len(inputs) or "GND" in inputs.values():
        raise ValueError("Drive each signal net at most once, relative to GND")
    if not design.nets.get("GND"):
        raise ValueError("The copper design has no GND net")
    for column, name in (*inputs.items(),*outputs.items()):
        if not design.nets.get(name):
            raise ValueError(f"{column}: {name} is not wired on this board")

    parts = {part.ref:part for part in design.components}
    if len(parts) != len(design.components):
        raise ValueError("Each placed component needs its own reference")
    pads = {ref:{pad.number for pad in part.footprint.pads} for ref,part in parts.items()}
    board = PCB()
    nets = {name:board.net(name) for name in design.nets}
    connections = {}
    for name, members in design.nets.items():
        for ref, number in members:
            pin = ref, str(number)
            if pin[1] not in pads.get(ref, ()):
                raise ValueError(f"{name}: no placed pad {ref}.{number}")
            if pin in connections:
                raise ValueError(f"{ref}.{number} is assigned more than once")
            connections[pin] = nets[name]

    passive_models = {"resistor-axial":R, "capacitor-disc":C, "capacitor-radial":C}
    for part in design.components:
        if part.kind == "mount-hole" or part.edge:
            continue
        key = key_of(part.footprint.name)
        if key in {"bnc-vertical","header-idc","header-idc-127-30"}:
            continue
        if key not in passive_models:
            raise ValueError(f"{part.ref}: no linear workbench model for {part.footprint.name}")
        try:
            value = float(part.value)
        except (TypeError,ValueError):
            raise ValueError(f"{part.ref}: enter its electrical value in SI units") from None
        if not isfinite(value) or value <= 0:
            raise ValueError(f"{part.ref}: its electrical value must be positive and finite")
        if (part.ref,"1") not in connections or (part.ref,"2") not in connections:
            raise ValueError(f"{part.ref}: wire both pads before compiling")
        passive_models[key](board,connections[part.ref,"1"],connections[part.ref,"2"],value,name=part.ref)

    sources = {column:VSource(board,nets[net],nets["GND"])
               for column,net in inputs.items()}
    return board,sources,{column:nets[name] for column,name in outputs.items()}


def circuit_law(design, *, rate, inputs, outputs):
    """Return Electrofluid's equations for the same circuit the bench can measure."""
    from sympy import Symbol

    board,sources,measure = circuit_model(design,rate=rate,inputs=inputs,outputs=outputs)
    return board.sympy_law(rate,measure,inputs={source:Symbol(column,real=True) for column,source in sources.items()})


def compile_circuit(design, directory: Path, *, rate, inputs, outputs):
    """Build the existing Nodus CPU law product for the routed workbench design."""
    from tools.build_law_nodus_row import build

    equations, state = circuit_law(design,rate=rate,inputs=inputs,outputs=outputs)
    name = design.name.replace("-","_")
    if not name.isidentifier():
        raise ValueError("Use an identifier for the circuit's native law name")
    return build(name,equations,state,tuple(inputs),dict.fromkeys(state,0.),directory)
