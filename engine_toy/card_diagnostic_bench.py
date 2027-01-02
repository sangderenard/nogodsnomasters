"""Fabricate the tone panel and fit it to an open diagnostic workbench."""

import json
import math
from pathlib import Path
import shlex
import shutil
import subprocess

import board_layout
import front_panel
from fab_process import FabBus, workpiece_mesh
from light_table_parts import _machine
from light_table_scene import Placement
from room_parts import _box
from tone_generator_parts import tone_generator

FINISHED_LEAD_M = .40
FABRICATOR = "Diagnostic Fabricator"
FABRICATOR_OUTLET = "Diagnostic Fabricator floor outlet"
CRIMPER = "Coax crimper"
PATCH_CAPACITY = 9


def diagnostic_fabricator():
    from fabricator import fabricator_rack
    import network
    import rest_chip
    from server_os import Server

    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    manifests = rest_chip.fabricator_manifests({
        name: {"nodes": [node for node in nodes if node["identity"].startswith(name + "/")]}
        for name, _, _ in network.FABRICATOR
    })
    return Server(manifests, FabBus())


def program_cable_projection(server, slots, jobs_dir, contract_id, *, port=None, matrix=False,
                             runtime_size=False):
    """Burn the packed link law from the diagnostic winder through its programmer."""
    from inspect import getsource
    from cable_bake import cable_projection
    from chip_programmer import NODUS_ROOT, TURING_ROOT
    from hot_light_rows import write_row_request
    import pcb

    if type(slots) is not int or slots < 1:
        raise ValueError("Use the full packed edge count including disabled boundaries")
    if matrix:
        shapes = {"delta": [slots, 3], "rest": [slots, 1], "enabled": [slots, 1],
                  "mobility": [slots, 1], "axes": [3, 1], "correction": [slots, 3]}
        name = cable_projection.__name__
        outputs = ("correction",)
        authored = getsource(cable_projection)
        origin = f"cable_bake:{name}"
    else:
        from symbolic_parts import compile_cable_projection_ssa
        from src.compiler.vehicle_python_compilation import symbolic_abstract_tensor_source
        law = compile_cable_projection_ssa()
        name = law.function.name
        outputs = tuple(law.function.metadata["output_names"])
        shapes = {key: [slots] for key in (*law.function.metadata["argument_names"], *outputs)}
        authored = symbolic_abstract_tensor_source(law, name)
        origin = f"symbolic_parts:{name}"
    pins = tuple(pcb.Pin(key, "out" if key in outputs else "in",
                         pcb.TENSOR_HANDLE if runtime_size and key != "axes" else
                         pcb.Signal("f64", math.prod(shape), rate_hz=60., meaning=key))
                 for key, shape in shapes.items())
    chip = pcb.Chip(name, "python", pins, source=origin, batch=slots)
    board = pcb.Board("Cable relaxer", [chip])
    machine = pcb.Machine("winder", [board])
    folder = Path(jobs_dir) / f"{contract_id}.notebook"
    folder.mkdir()
    path = write_row_request(name, authored,
                             [p.name for p in pins if p.direction == "in"], outputs,
                             slots, folder, shapes=shapes, turing_root=TURING_ROOT)
    request = json.loads(path.read_text(encoding="utf-8"))
    if runtime_size:
        import yaml
        contract_path = Path(request["extraction_contract"])
        contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
        for value in contract["program_abi"]["values"]:
            if value["parameter"] != "axes":
                value.pop("shape")
        contract_path.write_text(yaml.safe_dump(contract), encoding="utf-8")
        for col in request["columns"]:
            key = col["name"]
            if key == "axes":
                continue
            col.update(shape=None, rank=len(shapes[key]))
            if col["role"] == "output" or (not matrix and key != "dx"):
                col["shape_from"] = "delta" if matrix else "dx"
            elif matrix and key in ("enabled", "mobility"):
                col["shape_from"] = "rest"
        path.write_text(json.dumps(request, indent=1), encoding="utf-8")
    notebook = f"/chips/{machine.name}/{name}/{contract_id}"
    server.store.put(f"{notebook}/source.py", request.pop("source_text"))
    contract = Path(request.pop("extraction_contract"))
    server.store.put(f"{notebook}/extraction-contract.yaml", contract.read_text(encoding="utf-8"))
    request.pop("output_dir")
    server.store.put(f"{notebook}/request.json", json.dumps(request))
    return server.program(machine, board.name, name, notebook, jobs_dir=jobs_dir,
                          nodus_root=NODUS_ROOT, contract_id=contract_id, port=port)


def fabricate_panel(output):
    job, = front_panel.fit(tone_generator({}, live_lcd=True))
    server = diagnostic_fabricator()
    bus = server.bus
    order, stock = server.fabricate(job)
    if stock:
        raise RuntimeError(f"Tone panel stock shortfall: {stock}")
    for _ in range(600):
        server.tick(15.)
        if order.state in ("done", "failed"):
            break
    if order.state != "done" or len(bus.finished_outputs) != 1:
        raise RuntimeError(f"Tone panel fabrication ended in {order.state}")
    board, = bus.finished_outputs.values()
    revision = board_layout.fabrication_key(board_layout.fabrication_files(job))
    expected = {part.ref for part in job.design.components if part.requires_placement}
    if board.fabrication_key != revision or set(board.soldered) != expected:
        raise RuntimeError("Tone panel has a revision or assembly mismatch")

    output = Path(output)
    board_layout.write(job, output)
    for filename, circuit in front_panel.circuit_file(job).items():
        (output / filename).write_text(circuit, encoding="utf-8")
    nets = {tuple(pin): net for net, members in job.design.nets.items() for pin in members}
    contacts = [
        {"part": part.ref, "pad": pad.number, "net": nets.get((part.ref, pad.number)),
         "xy_mm": [float(axis) for axis in board_layout._pad_xy(part, pad)]}
        for part in job.design.components if part.ref in board.soldered
        for pad in part.footprint.pads
    ]
    pinout = {"fabrication_key": revision, "size_mm": [job.design.width, job.design.height],
              "contacts": contacts}
    (output / "probe-contacts.json").write_text(json.dumps(pinout, indent=2) + "\n", encoding="utf-8")
    receipt = {"fabrication_key": revision, "soldered": sorted(board.soldered),
               "holes": len(board.holes), "vias": len(board.riveted)}
    (output / "fabrication-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return job, board


def instrument_stack(*, live_cabling=False):
    from crt_bench import stacked_bench
    from oscilloscope_parts import oscilloscope
    from synth_rack_parts import triple_oscillator

    return stacked_bench(
        "diagnostic-instruments", "Diagnostic instruments", "Triple generator over the oscilloscope.",
        [("scope", oscilloscope()), ("three-tone", triple_oscillator(rack=False, live_lcd=True))], (
            ("scope-calibration", "three-tone/matrix/matrix-cell.output_1.centre",
             "scope/drive/scope_amplifier.ch1_jack.centre", .35),
        ), cabled=not live_cabling,
    )


def instrument_records(output, bench_table, routes):
    """Fit the compiled tube shader and the instrument's authored controls."""
    from signal_cabinet import scene

    bench_table = bench_table.resolve(strict=True)
    records = scene(output, name="diagnostic-instruments", bench=bench_table.as_posix())
    compiler = shutil.which("glslangValidator")
    if not compiler:
        raise RuntimeError("The diagnostic scope needs glslangValidator to compile its tensor shader")
    subprocess.run([compiler, "-V", str(output / "scope-tensor.comp"), "-o", str(output / "scope-tensor.spv")],
                   check=True)
    records[1] += ' "scope-tensor.spv"'
    scope = "diagnostic-instruments/scope"
    chassis = f"{scope}/chassis"
    records.append(f'map_face_photo "{chassis}" "front" "{scope}/tube/electrostatic_tube.faceplate"')
    records.append('map_rack_photo "diagnostic-instruments"')
    records.extend(routes)
    return records


def fitted_scalar_controls(bench, bench_table, graph):
    """Match each fitted scalar actuator to its owning compiled machine's setting."""
    machine_fields = {}
    text = bench_table.read_text(encoding="utf-8").splitlines()
    for line in text:
        if line.startswith("machine "):
            placement, _, table = line.removeprefix("machine ").split(maxsplit=2)
            path = bench_table.parent / table.strip('"')
            table_records = path.read_text(encoding="utf-8").splitlines()
            class_path, = (row.removeprefix("class ").strip('"') for row in table_records if row.startswith("class "))
            fields = (path.parent / class_path).read_text(encoding="utf-8").splitlines()
            machine_fields[placement] = {words[1] for row in fields if (words := row.split()) and
                                         words[0] == "field" and words[2:] == ["float64", "1"]}

    prefix = bench + "/"
    for part in graph["nodes"]:
        identity = part["identity"]
        if not identity.startswith(prefix) or not part.get("control_role"):
            continue
        placement = identity[len(prefix):].split("/", 1)[0]
        field = part.get("setting") or part.get("law_column")
        positions = part.get("control_positions", ())
        step = part.get("control_step")
        if field not in machine_fields.get(placement, ()) or (step is None and len(positions) < 2):
            continue
        kind = part.get("control_detent", "switch" if len(positions) > 1 else
                        "scale" if part.get("control_multiplicative") else "add")
        amount = len(positions) if kind == "switch" else step
        names = " ".join(map(json.dumps, (prefix + placement, identity, field)))
        yield f"map_bench_scalar {names} {amount:g} {kind}"


def bench_control_records(scene, rendered):
    """Give the Automator the same control geometry used by the rack photo."""
    declared = {shlex.split(line)[2] for line in scene if line.startswith("map_bench_scalar ")}
    return [line for line in rendered if line.startswith("face_control ") and shlex.split(line)[2] in declared]


def wire_factory_placements():
    """The regular Fabricator rack, fitted floor receptacle, and a tool in its wire tray."""
    from connector_bin import nema_receptacle
    from fabricator import placeable_fabricator_rack
    from light_table_scene import compose

    rack = Placement(FABRICATOR, placeable_fabricator_rack(), (1.80, 0., -.42))
    nodes = compose([rack])["nodes"]
    plug = next(node for node in nodes if node["identity"].startswith(FABRICATOR + "/ups_supply/")
                and node.get("connector") == "NEMA-5-15P")
    x, y, z = plug["reference_position"]
    floor = _machine("floor-supply", "15 A floor outlet", "The Fabricator's utility connection.")
    floor.parts.extend(nema_receptacle("floor-supply.socket", (x, y, z - .008), (0., 0., 1.), amps=15))
    floor.parts.append(_box("floor-supply.case", (x-.052, 0., z-.062), (x+.052, .044, z-.008), "black-nylon"))
    tray = next(node for node in nodes if node["identity"] == f"{FABRICATOR}/winder/winder.tray")
    x, y, z = tray["reference_position"]
    tool = _machine("coax-crimper", CRIMPER, "Ratchet crimper with a die for RG-58 and its BNC ferrules.")
    for side in (-1, 1):
        dz = side * .012
        tool.parts.append(_box(f"coax-crimper.handle{side}", (-.084, 0., dz-.005),
                               (.023, .010, dz+.005), "cable-band-blue"))
        tool.parts.append(_box(f"coax-crimper.die{side}", (.021, .002, dz-.007),
                               (.071, .014, dz+.007), "steel-plate"))
    return rack, Placement(FABRICATOR_OUTLET, floor, (0., 0., 0.)), Placement(CRIMPER, tool, (x, y+.004, z))


def cable_jackets():
    from cable_bake import CABLES
    from connector_bin import _tube

    coax = CABLES["RG-58"]
    # Each installed lead has one independently writable vertex range. The
    # unused ranges are inside the tabletop until the factory emits a mesh.
    for slot in range(PATCH_CAPACITY):
        name = f"patch-jacket-{slot}"
        part = _machine(name, "Patch lead jacket", "The cable factory updates this lead's centreline.")
        points = [(-.43 + (.001 + .00001 * slot) * j, .93 - .0002 * slot, .22) for j in range(40)]
        part.parts.append(_tube(f"{name}.jacket", points, coax["radius"], coax["material"], sides=10))
        yield Placement(name, part, (0., 0., 0.))


def cable_factory_records(package, rendered):
    """Resolve the jacket mesh ranges through the same object register as the renderer."""
    import numpy as np

    instances = [shlex.split(line) for line in rendered if line.startswith("instance ")]
    objects = {fields[3]: (int(fields[1]), int(fields[2])) for line in rendered
               if line.startswith("map_object ") for fields in (shlex.split(line),)}
    seen = set()
    for slot in range(PATCH_CAPACITY):
        index, column = objects[f"patch-jacket-{slot}"]
        instance = int(np.fromfile(package / "objects" / f"{index}.i32", dtype="<i4")[column])
        fields = instances[instance]
        first, count = map(int, fields[1:3])
        if count != (40 - 1) * 10 * 6 or first in seen:
            raise ValueError("The live patch lead's mesh reservation is the wrong size")
        seen.add(first)
        yield f"map_bnc_mesh {first} {count} " + " ".join(fields[9:12])


def cable_relax_descriptor(folder):
    source = Path(__file__).with_name("bench_cable_relax_chip.py").resolve()
    descriptor = folder / "cable-relax.pyrow"
    descriptor.write_text(f'''NODUSPYROW 2
MODE INTERPRETED
TOOL_ID "bench_cable_relax_chip"
TOOL_NAME "Wire factory cable relaxer"
SOURCE {json.dumps(source.as_posix())}
MODULE "bench_cable_relax_chip"
CALLABLE "settle"
INPUT "cable_work" bytes
OUTPUT "cable_receipt" bytes
''', encoding="utf-8")
    return descriptor


def scope_screen(graph):
    face, = (node for node in graph["nodes"]
             if node["identity"].startswith("diagnostic-instruments/scope/") and node.get("screen"))
    port, = (port for port in face["ports"] if port["port_role"] == "screen-face")
    center = list(port["position"])
    center[2] += .0001
    half = face["screen"]["span_m"] / 2
    return {"identity": face["identity"], "center": center, "right": [1., 0., 0.],
            "up": [0., 1., 0.], "half": [half, half], "pixels": [512, 512],
            "shows": "@diagnostic-instruments/scope screen.phosphor_screen:picture"}


def scope_spawn(records):
    """Start in the front aisle, with the fitted scope in reach."""
    for line in records:
        if line.startswith('photo_subject "diagnostic-instruments/scope/chassis" "chassis" "front" '):
            words = shlex.split(line)
            yaw, x, y, z = map(float, words[4:8])
            front = math.radians(yaw)
            # Begin within reach of both the scope face and the loose lead tray.
            distance = .65
            return f"camera {x + distance * math.sin(front):.9g} 1.64 {z + distance * math.cos(front):.9g} {x:.9g} {y:.9g} {z:.9g} 58 1.64"
    raise RuntimeError("The diagnostic scope has no front photograph")


def placements(output, *, live_cabling=False):
    from house_program import utility_workbench
    from ic_parts import breadboard

    job, board = fabricate_panel(output)
    fixture = _machine("open-panel-fixture", "Tone panel fixture", "Fabricated panel on an insulated carrier.")
    length, depth = job.design.width / 1000., job.design.height / 1000.
    fixture.parts.append(_box("open-panel-fixture.carrier",
                              (-.015, 0., -depth - .015), (length + .015, .012, .015), "black-nylon"))
    fixture.parts.extend(probeable_panel(job, board))
    strips = _machine("terminal-breadboard", "Terminal breadboard", "Solderless tie strips for the bench.")
    strips.parts, _ = breadboard("terminal-breadboard.body", (0., 0., 0.), n=(0., 1., 0.))
    return (
        Placement("diagnostic-workbench", utility_workbench(machine_service=True), (0., 0., 0.)),
        Placement("diagnostic-instruments", instrument_stack(live_cabling=live_cabling), (-.48, .935, -.06)),
        Placement("open-tone-panel", fixture, (-.13, .935, .14)),
        Placement("terminal-breadboard", strips, (-.17, .935, -.22)),
        Placement("diagnostic-thruster", diagnostic_thruster(), (-.23, .935 + THRUSTER_STAND_HEIGHT, .25)),
    )


def disassembly_table():
    """An empty service surface beside the instrument bench."""
    from house_program import utility_workbench

    table = utility_workbench()
    table.identity = "disassembly-table"
    table.label = "Disassembly table"
    table.note = "Open surface for inspecting inventory workpieces."
    return Placement(table.identity, table, (-2.15, 0., 0.))


THRUSTER_STAND_HEIGHT = .055


def probeable_panel(job, board):
    """Expose the fitted PCB's routed, soldered pad metal in the fixture."""
    import numpy as np
    from light_table_parts import _port

    board_name = "tone-panel"
    parts = workpiece_mesh(job, board, board_name, (0., .028, 0.), (1., 0., 0.), (0., 0., -1.))
    return expose_card_pads(parts,job,board,board_name,(1.,0.,0.),(0.,1.,0.))


def expose_card_pads(parts,job,board,board_name,across_axis,normal):
    """Land probes in the real routed pickup's own frame, including a rotated card."""
    import numpy as np
    from light_table_parts import _port

    by_id = {part.identity: part for part in parts}
    for ref, number, x, y, size, drill, _, net in job.pads:
        if ref not in board.soldered or net is None:
            continue
        pad = by_id.get(f"{board_name}.pad_{ref}_{number}_f")
        if pad is None:
            continue
        # For a plated hole, land between its rim and the outer edge of the pad.
        surface = board_layout.surface(job, ref, number)
        across = 0. if surface else (size + drill) * .00025
        radius = (min(surface[1:3]) if surface else size - drill) * .00025
        touch = np.asarray(pad.position) + across*np.asarray(across_axis) + .00002*np.asarray(normal)
        pad.attributes["probe_pin"] = {"group": board_name, "part": ref, "pin": number, "net": net,
                                       "diagram_mm": [x, y]}
        if (component := f"{board_name}.{ref}") in by_id:
            pad.attributes["probe_pin"]["component"] = component
        _port(pad, "contact", "electrical-contact", touch, normal, radius,
              mating=False, role="probe-pin")
    return parts


def diagnostic_thruster():
    """Bench mount the two-axis pack and terminate both motor pairs on one Micro-Fit."""
    import numpy as np
    import connector_bin as connector
    from drone_thruster_pack import AXES, pack
    from light_table_parts import _contact, _port
    from machines import MachineLine

    identity = "diagnostic-thruster"
    motor_roles = ("drive-plus", "drive-return")
    signals = [(axis.name, role) for axis in AXES for role in motor_roles]
    body = pack(identity)
    stand = _box(f"{identity}.stand", (-.047, -THRUSTER_STAND_HEIGHT, -.034),
                 (.054, -.049, .048), "black_anodize")
    upright = _box(f"{identity}.upright", (-.029, -.049, -.034), (.029, -.011, -.022),
                   "black_anodize")
    socket_mount = _box(f"{identity}.socket_mount", (.033, -.049, .035), (.045, -.035, .046),
                        "black_anodize")
    body.lines.extend((_contact(f"{upright.identity}.seat", stand.identity, upright.identity),
                       _contact(f"{socket_mount.identity}.seat", stand.identity, socket_mount.identity),
                       _contact(f"{identity}.mounted", upright.identity, body.parts[0].identity)))
    body.parts.extend((stand, upright, socket_mount))

    header_name = f"{identity}.motor_socket"
    header = connector.molex(
        header_name, (.039, -.031, .046), (0., 0., -1.), (0., 1., 0.),
        family="Micro-Fit-3.0", rows=2, cols=2, gender="female", side="board",
        pinout=[{"label": f"{axis} {'+' if role == 'drive-plus' else '−'}"}
                for axis, role in signals],
    )
    housing = header[0]
    body.lines.append(_contact(f"{housing.identity}.seat", socket_mount.identity, housing.identity))
    for part in header:
        if part is not housing:
            body.lines.append(_contact(f"{part.identity}.seat", housing.identity, part.identity))
    body.parts.extend(header)
    motors = {part.actuator.identity.removesuffix("-motor"): part for part in body.parts
              if part.part_role == "servo-motor" and part.actuator is not None}
    for number, (axis, role) in enumerate(signals, 1):
        terminal, = (port for port in motors[axis].ports if port.role == role)
        socket, = (part for part in header if part.identity == f"{header_name}.socket_{number}")
        _port(socket, "seat", "electrical-contact", socket.position, (0., 0., 1.), .0004,
              mating=False, role="probe-pin")
        socket.attributes["probe_pin"] = {
            "group": header_name, "part": header_name, "pin": str(number),
            "component": housing.identity,
            "net": f"{axis}-{role}", "label": housing.attributes["pinout"][number - 1]["label"],
            "diagram_mm": [1000. * (socket.position[0] - housing.position[0]),
                           1000. * (socket.position[1] - housing.position[1])],
        }
        p = np.asarray(terminal.position)
        q = np.asarray(socket.position)
        lead = connector._tube(f"{identity}.motor_lead_{number}",
                               (p, p + (.0, -.007, -.006), (q[0], q[1], q[2] - .014), q),
                               .0006, "black-nylon" if role == "drive-return" else "cable-band-blue",
                               role="motor-lead")
        body.parts.append(lead)
        body.lines.append(MachineLine(f"{lead.identity}.circuit", motors[axis].identity, socket.identity,
                                      constraint="electrical", radius=.0006,
                                      circuit_identity=f"{axis}-{role}", material="copper",
                                      attributes={"a_port": terminal.identity, "b_port": socket.ports[0].identity,
                                                  "in_view": False}))
    return body


def probes():
    """BNC-backed probes with separate tip and reference contacts."""
    import connector_bin as connector
    from lab_instrument import BNC_LENGTH, BNC_SLEEVE_R
    from light_table_parts import _contact, _port
    from machines import MachineLine

    for index, material in enumerate(("cable-band-red", "cable-band-blue"), start=1):
        identity = f"scope-probe-{index}"
        probe = _machine(identity, f"Scope probe {index}", "Passive oscilloscope probe.")
        grip = _box(f"{identity}.grip", (-.043, .0, -.008), (.038, .017, .008), material)
        tip = connector._lathe(f"{identity}.tip", (.038, .008, 0.), (1., 0., 0.),
                               [(0., .0016), (.024, .0016), (.032, .00022), (.032, 0.)],
                               "steel-plate", role="probe-tip")
        _port(tip, "contact", "electrical-contact", (.070, .008, 0.), (1., 0., 0.), .00022,
              mating=False, role="probe-tip")
        bnc = connector.bnc_panel_jack(f"{identity}.rear_bnc", (-.043, .010, .0), (-1., 0., 0.))
        _port(bnc[0], "centre", "signal-contact", (-.043 - BNC_LENGTH, .010, 0.), (-1., 0., 0.),
              .0005, mating=False, role="bnc-centre")
        _port(bnc[0], "shield", "electrical-contact", (-.043 - BNC_LENGTH, .010 + BNC_SLEEVE_R, 0.),
              (-1., 0., 0.), .0005, mating=False, role="bnc-shield")
        reference = connector._lathe(f"{identity}.reference", (-.028, .009, .008), (0., 0., 1.),
                                     [(0., .0018), (.0015, .0018)], "nickel-plate", role="probe-reference")
        _port(reference, "contact", "electrical-contact", (-.028, .009, .0095), (0., 0., 1.),
              .0007, mating=False, role="probe-reference")
        probe.parts.extend((grip, tip, reference, *bnc))
        for part in (tip, reference, *bnc):
            probe.lines.append(_contact(f"{part.identity}.seat", grip.identity, part.identity))
        centre, shield = bnc[0].ports
        probe.lines.append(MachineLine(f"{identity}.signal", tip.identity, bnc[0].identity,
                                       constraint="electrical", radius=.00022, circuit_identity="probe-signal",
                                       material="copper",
                                       attributes={"a_port": tip.ports[0].identity, "b_port": centre.identity,
                                                   "in_view": False}))
        probe.lines.append(MachineLine(f"{identity}.reference_path", reference.identity, bnc[0].identity,
                                       constraint="electrical", radius=.0007, circuit_identity="probe-reference",
                                       material="copper",
                                       attributes={"a_port": reference.ports[0].identity, "b_port": shield.identity,
                                                   "in_view": False}))
        yield Placement(identity, probe, (.09, .935, -.185 + .07 * index))


def probe_targets(graph):
    """Use one authored contact for the close-up target and the world attachment point."""
    targets = []
    for part in graph["nodes"]:
        pin = part.get("probe_pin")
        if pin is None:
            continue
        contact, = (port for port in part["ports"] if port.get("port_role") == "probe-pin")
        placement = part["placement"]
        target = {**pin, "placement": placement, "group": f"{placement}/{pin['group']}",
                  "contact": contact["identity"], "position_m": contact["position"], "normal": contact["direction"]}
        if "component" in pin:
            target["component"] = f"{placement}/{pin['component']}"
        targets.append(target)
    return targets


def probe_bounds(graph, placement):
    """Bounds follow the rendered tip and BNC lugs as well as the grip."""
    import numpy as np
    from vehicle_mesh import _node_solid_geometry

    points = np.concatenate([_node_solid_geometry(node)[0] for node in graph["nodes"]
                             if node["placement"] == placement])
    return (*points.min(axis=0), *points.max(axis=0))


def bnc_stock():
    """Three identical BNC-to-BNC leads in the bench's portable cable tray."""
    from cable_bake import bnc_plug_parts
    from connector_bin import _tube
    from math import cos, sin, tau

    name = "bnc-patch-stock"
    rack = _machine(name, "BNC to BNC", "Three identical coax patch leads in a cable tray.")
    rack.parts.append(_box(f"{name}.tray", (-.08, 0., -.068), (.08, .008, .068), "black-nylon"))
    for index in range(3):
        lead = f"{name}.lead_{index}"
        y = .015 + index * .016
        radius = .043
        coil = [(radius * cos(FINISHED_LEAD_M * i / (44 * radius)), y,
                 radius * sin(FINISHED_LEAD_M * i / (44 * radius))) for i in range(45)]
        rack.parts.append(_tube(f"{lead}.coax", coil, .0025, "black-nylon"))
        for end, at, axis in (("first", coil[0], (0., 0., -1.)), ("second", coil[-1], (0., 0., 1.))):
            rack.parts.extend(bnc_plug_parts(f"{lead}.{end}", at, axis, .0025, connected_to=None, band="blue"))
    return Placement(name, rack, (.22, .935, .062))


def bnc_faces(graph):
    """Bind each visible front BNC centre to the matching compiled socket."""
    prefix = "diagnostic-instruments/"
    for node in graph["nodes"]:
        name = node["identity"]
        if not name.startswith(prefix) or node.get("connector") != "BNC" or not node.get("carries"):
            continue
        placement, socket = name[len(prefix):].split("/", 1)
        for contact in node.get("ports", ()):
            if contact.get("port_role") == "bnc-centre" and contact["direction"][2] > .9:
                yield placement, socket, node["connector_flow"], name, contact


def bnc_dress(graph):
    """Fit the same physical crimps used on the tray leads at each socket."""
    from cable_bake import CABLES, bnc_plug_parts

    for index, (_, _, _, name, contact) in enumerate(bnc_faces(graph)):
        label = f"bench-bnc-plug-{index}"
        plug = _machine(label, "BNC plug", "The fitted patch lead's plug and strain relief.")
        plug.parts.extend(bnc_plug_parts(label, contact["position"], contact["direction"],
                                        CABLES["RG-58"]["radius"], connected_to=name, band="blue"))
        yield Placement(label, plug, (0., 0., 0.))


def bnc_records(graph, dress_poses):
    import json

    for index, (placement, socket, flow, name, contact) in enumerate(bnc_faces(graph)):
        quoted = " ".join(json.dumps(s) for s in ("diagnostic-instruments", placement, socket, flow))
        pose = (*contact["position"], *contact["direction"])
        yield f"map_bnc_jack {quoted} " + " ".join(f"{value:.10g}" for value in pose) + f" {dress_poses[index]}"
        strings = (f"diagnostic-instruments/{placement}/chassis", name,
                   "BNC " + socket.rsplit(".", 1)[-1].replace("_", " "), "bench_cable_stock", str(index))
        dx, _, dz = contact["direction"]
        geometry = (*contact["position"], dz, 0, -dx, 0, 1, 0, *contact["direction"], .009, .009)
        yield ("face_control " + " ".join(map(json.dumps, strings)) + " 0 " +
               " ".join(f"{value:.10g}" for value in geometry) + " 0")


def power_leads(graph):
    """Mate both tabletop inlets to available outlets on Blank's UPS-backed PDU."""
    from rack_power import inlets, outlets, power_cords

    used = {node.get("connected_to") for node in graph["nodes"]
            if node.get("service_connector") == "power-outlet"}
    free = [contacts for _, contacts in outlets(graph)
            if contacts["line"]["identity"].startswith("rack-pdu/")
            and contacts["line"]["identity"] not in used]
    prefix = "diagnostic-instruments/"
    loads = {identity.removeprefix(prefix).partition("/")[0]: contacts
             for identity, contacts in inlets(graph).items()
             if identity.startswith(prefix)}
    if set(loads) != {"scope", "three-tone"} or len(free) < len(loads):
        raise ValueError("The bench needs two fitted inlets and two unused rack PDU outlets")
    patches = []
    for instrument, inlet in loads.items():
        outlet = min(free, key=lambda ports: abs(ports["line"]["position"][1] - inlet["line"]["position"][1]))
        free.remove(outlet)
        patches.append((f"{instrument}-mains", outlet, inlet))
    return [Placement(name, cord, (0., 0., 0.)) for name, cord in power_cords(graph, patches=patches)]
