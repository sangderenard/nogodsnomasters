"""A closed enclosure for a map's shared equipment."""

from battery_cells import BATTERIES
from battery_harness import pack_cables
from battery_pack import battery_pack
from crt_bench import racked_bench
from fasteners import fastener
from light_table_parts import _box_mass, _contact, _machine
from machines import MachinePart
from modular_assembly import AssembledMachine
from rack_parts import rack_height
from ups_parts import ratings, ups


IDENTITY = "map-service-cabinet"
LABEL = "Map service cabinet"
RACK_UNITS = 20
MINIMUM_RACK_UNITS = 26
UPS_MODEL = "ups-1000-lfp"
PACK_MODEL = "pack-51-lfp"
PACK_COUNT = 12
HALF_WIDTH = 0.30
FRONT = 0.10
REAR = -0.86
HEIGHT = rack_height(MINIMUM_RACK_UNITS) + 0.015
SHEET = 0.002
MAP_POSITION = (-4.8, 0., 1.8)


def cabinet_shell():
    """The six opaque exterior panels, in the normal rack coordinate frame."""
    shell = _machine(IDENTITY, LABEL, "An opaque steel enclosure for map equipment.")
    z = (FRONT + REAR) / 2
    half_depth = (FRONT - REAR) / 2

    def panel(name, centre, half_extent, material="black_matte_paint", *, door=None):
        part = MachinePart(f"{IDENTITY}.{name}", "structural-member", centre, half_extent,
                           mass_kg=_box_mass(tuple(2 * value for value in half_extent), 7850.0),
                           material=material, part_role="door-leaf" if door else "structure",
                           attributes={"map_cabinet_door": door} if door else {})
        shell.parts.append(part)
        if len(shell.parts) > 1:
            shell.lines.append(_contact(f"{IDENTITY}.mount_{name}", shell.parts[0].identity, part.identity))

    panel("base", (0, SHEET / 2, z), (HALF_WIDTH, SHEET / 2, half_depth))
    panel("top", (0, HEIGHT - SHEET / 2, z), (HALF_WIDTH, SHEET / 2, half_depth))
    for name, side in (("left", -1), ("right", 1)):
        panel(name, (side * (HALF_WIDTH - SHEET / 2), HEIGHT / 2, z),
              (SHEET / 2, HEIGHT / 2 - SHEET, half_depth))
    panel("front", (0, HEIGHT / 2, FRONT - SHEET / 2),
          (HALF_WIDTH - SHEET, HEIGHT / 2 - SHEET, SHEET / 2), "black_anodize", door="front")
    panel("rear", (0, HEIGHT / 2, REAR + SHEET / 2),
          (HALF_WIDTH - SHEET, HEIGHT / 2 - SHEET, SHEET / 2), door="rear")
    panel("pull", (HALF_WIDTH - .060, HEIGHT / 2 + .045, FRONT + .012), (.010, .030, .012),
          "black_anodize", door="front")
    shell.parts.append(fastener(f"{IDENTITY}.lock", (HALF_WIDTH - .060, HEIGHT / 2 - .014, FRONT),
                                (0, 0, 1), thread="1/4-20", head="binding", drive="slot",
                                attributes={"map_cabinet_door": "front"}))
    panel("rear_pull", (-HALF_WIDTH + .060, HEIGHT / 2 + .045, REAR - .012), (.010, .030, .012),
          "black_anodize", door="rear")
    shell.parts.append(fastener(f"{IDENTITY}.rear_lock", (-HALF_WIDTH + .060, HEIGHT / 2 - .014, REAR),
                                (0, 0, -1), thread="1/4-20", head="binding", drive="slot",
                                attributes={"map_cabinet_door": "rear"}))
    return shell


def cabinet_collision_records():
    """Collision on the fixed cabinet panels. The walker supplies the moving leaf."""
    for part in cabinet_shell().parts:
        if part.attributes.get("map_cabinet_door"):
            continue
        centre = [a + b for a, b in zip(MAP_POSITION, part.position, strict=True)]
        bounds = " ".join(f"{value:.9g}" for value in (*centre, *part.half_extent_m))
        yield f"box 0 0 {bounds} 1 0 0 0 1 0 0 0 1 1 0"


def cabinet_door_records(pose):
    x, y, z = MAP_POSITION
    width = 2 * (HALF_WIDTH - SHEET)
    centre_y = y + HEIGHT / 2
    face_z = z + FRONT - SHEET / 2
    yield f'door "service cabinet" {x:.9g} {centre_y:.9g} {face_z:.9g} {width:.9g} 0 105 0'
    yield f"hinge {pose} 0 -1 0 {x - width / 2:.9g} {centre_y:.9g} {face_z:.9g}"
    yield f"cabinet_leaf 1 0 0 0 1 0 0 0 1 {HEIGHT - 2 * SHEET:.9g} 0"
    rear_z = z + REAR + SHEET / 2
    yield f'door "service cabinet rear" {x:.9g} {centre_y:.9g} {rear_z:.9g} {width:.9g} 0 105 0'
    yield f"hinge {pose + 1} 0 -1 0 {x + width / 2:.9g} {centre_y:.9g} {rear_z:.9g}"
    yield f"cabinet_leaf -1 0 0 0 1 0 0 0 -1 {HEIGHT - 2 * SHEET:.9g} 0"


MAP_SERVER = "Service cabinet/Render rack/Map Server"
AUTOMATOR = "Service cabinet/Render rack/Automator"
UPS = "Service cabinet/Render rack/UPS"
FLOOR_OUTLET = "Service cabinet/floor-outlet"
VIDEO_RACK = "Service cabinet/Render rack"
GAME_IO = f"{VIDEO_RACK}/Game IO"
JOYSTICK = f"{VIDEO_RACK}/Joystick Reader"


def minimum_rack_placements():
    """The installed machines behind the service cabinet doors in Blank."""
    from automator_parts import automator
    from crt_bench import stack_chain
    from game_io_parts import joystick_reader, wired_game_io
    from house_resident import map_server
    from light_table_scene import Placement, compose
    from rack_parts import equipment_rack, slot
    from token_ring_parts import ibm_8228

    x, y, z = MAP_POSITION
    # The rack rail sits just behind the cabinet leaf. The back of each chassis faces the rear wall.
    origin = (x, y, z + FRONT - .065)
    rack_name = VIDEO_RACK
    frame = equipment_rack(MINIMUM_RACK_UNITS, style="open")
    yield Placement(f"{rack_name}/Frame", frame, origin)
    unit = 0
    controller = automator(outputs=3, remote_panel=True)
    io, hand_design, hand_jobs = wired_game_io(controller)
    supply = ups(UPS_MODEL, equipment_cards=True)
    button = next(part for part in supply.parts if part.part_role == "control-button"
                  and part.attributes.get("control_role") == "power"
                  and part.attributes.get("setting") == "power"
                  and not part.attributes.get("power_switch"))
    button.attributes["blank_ups_button"] = True
    equipment = ((UPS, supply), *_video_units(),
                 (GAME_IO, io), (JOYSTICK, joystick_reader(wired_head=True)),
                 (MAP_SERVER, map_server(graph_board=True)), (AUTOMATOR, controller))
    local = []
    for name, model in equipment:
        front = next(part for part in model.parts if part.attributes.get("hull") == "front-panel")
        mount = front.attributes["rack"]
        at = tuple(target - source for target, source in zip(slot(unit), mount["origin_m"], strict=True))
        local.append(Placement(name, model, at))
        unit += mount["units"]
    hub, lobes = ibm_8228("minimum-rack-8228", unit)
    stations = [placement for placement in local if placement.name in (MAP_SERVER, UPS)]
    stack = stack_chain(compose(stations), [MAP_SERVER, UPS], rack_name, lobes)
    local.extend((Placement(f"{rack_name}/IBM 8228", hub, (0., 0., 0.)),
                  Placement(f"{rack_name}/ibm-stack", stack.machine, stack.at_m)))
    local.extend(_minimum_rack_power(local))
    fitted = [Placement(placement.name, placement.machine,
                        tuple(base + offset for base, offset in zip(origin, placement.at_m, strict=True)))
              for placement in local]
    hand = _hand_ribbons(fitted, hand_design, hand_jobs)
    yield from fitted
    yield hand
    yield _video_rack_cords(fitted)


def _hand_ribbons(fitted, design, jobs):
    """Mate the routed device and admitted-sample ribbons through the rack rear."""
    import numpy as np
    import connector_bin
    from light_table_scene import Placement

    owners = {p.name: p for p in fitted}
    cases = {
        "controllers": (owners[GAME_IO], "game-io.board"),
        "aim": (owners[AUTOMATOR], "automator.aim_board"),
    }
    harness = _machine(f"{VIDEO_RACK}/hand-leads", "Automator hand leads", "Device and admitted input.")
    for number, link in enumerate(design.ribbons, 1):
        ref = f"J{number}"
        ends = []
        pin_maps = []
        for board in (link.a, link.b):
            placement, part = cases[board]
            pins = {pin: net for net, contacts in jobs[board].design.nets.items()
                    for component, pin in contacts if component == ref}
            pin_maps.append(pins)
            connector = next(p for p in placement.machine.parts if p.identity == f"{part}.{ref}")
            rear = next(p for p in placement.machine.parts if p.attributes.get("hull") == "back-panel")
            basis = np.asarray(connector.attributes["box_axes"])
            mouth = np.asarray(connector.position) + connector.half_extent_m[2] * basis[2]
            # Slots are to the left of the rear power entry, one per ribbon.
            slot_x = -.156 + (number - 1) * .042
            lift = .007
            slot_y = mouth[1] + lift
            _hand_ribbon_slot(rear, slot_x, slot_y, link.pins)
            rear_z = rear.position[2] - rear.half_extent_m[2]
            throat = np.array((slot_x, slot_y, rear_z))
            ends.append((placement, connector, basis, mouth, throat))
        if pin_maps[0] != pin_maps[1]:
            raise ValueError(f"{link.name} ribbon has different conductor maps at its fitted ends")
        origin_a, origin_b = (np.asarray(end[0].at_m) for end in ends)
        a, b = (ends[i][3] + origin for i, origin in enumerate((origin_a, origin_b)))
        slot_a, slot_b = (ends[i][4] + origin for i, origin in enumerate((origin_a, origin_b)))
        outside = min(slot_a[2], slot_b[2]) - .028 - .012 * number
        inside_a = slot_a + (0., 0., .013)
        inside_b = slot_b + (0., 0., .013)
        rear_a, rear_b = slot_a.copy(), slot_b.copy()
        rear_a[2] = rear_b[2] = outside
        parts = connector_bin.ribbon_cable(link.name, a, b, ends[0][2][0], pins=link.pins, lift=lift,
                                           via=(inside_a, rear_a, rear_b, inside_b),
                                           end_axes=(ends[0][2], ends[1][2]))
        sockets = []
        for plug, (placement, jack, _, _, _) in zip(parts[:2], ends, strict=True):
            endpoint = f"{placement.name}/{jack.identity}"
            plug.attributes["connected_to"] = endpoint
            sockets.append(endpoint)
        parts[-1].attributes["ribbon_route"] = {"from": sockets[0], "to": sockets[1],
                                               "pins": link.pins, "conductors": pin_maps[0]}
        parts[-1].attributes["native_hand_lead"] = link.name
        harness.parts.extend(parts)
    return Placement(harness.identity, harness, (0., 0., 0.))


def _hand_ribbon_slot(panel, x, y, pins):
    """Cut the rear panel where the fitted ribbon passes through it."""
    hx, hy, hz = panel.half_extent_m
    cx, cy, _ = panel.position
    dx, dy = x - cx, y - cy
    half_width, half_height = .000635 * pins + .002, .0018
    if abs(dx) + half_width >= hx or abs(dy) + half_height >= hy:
        raise ValueError(f"Hand ribbon slot exceeds {panel.identity}")
    panel.attributes.update(shape="panel", keyed_axis=[0., 0., 1.], keyed_u=[1., 0., 0.],
                            panel_corners_m=[(-hx, -hy, 0.), (hx, -hy, 0.), (hx, hy, 0.), (-hx, hy, 0.)],
                            panel_thickness_m=2 * hz)
    holes = panel.attributes.setdefault("panel_holes_m", [])
    holes.append([(dx + sx * half_width, dy + sy * half_height, 0.)
                  for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def _video_rack_cords(fitted):
    from dataclasses import replace
    from house_compute import _rack_fiber_cords
    from light_table_scene import compose
    import pcb

    phong, library, worker = (f"{VIDEO_RACK}/{name}" for name in ("Phong", "Tensor Library", "Worker"))
    boards = []
    rack = [p for p in fitted if p.name in (phong, library, worker)]
    for placement in rack:
        record, = (part.attributes["pcb_machine"] for part in placement.machine.parts
                   if "pcb_machine" in part.attributes and any(
                       chip["settings"].get("canvas") in ("compute", "phong")
                       for board in part.attributes["pcb_machine"]["boards"] for chip in board["chips"]))
        boards.append(replace(pcb.machine_from_record(record), name=placement.name))
    links = [pcb.Cable(f"{phong}.gpu_work", f"{library}.order_0", slots=4),
             pcb.Cable(f"{library}.gpu_0_work", f"{worker}.work", slots=4),
             pcb.Cable(f"{worker}.completed", f"{library}.gpu_0_completed", slots=4)]
    return _rack_fiber_cords(compose(rack), pcb.plan(pcb.Bench(boards, links)).fifos,
                             identity=f"{VIDEO_RACK}/optical-links", title="Blank render work fibers",
                             contract="blank_compute_fifo")


def video_rack_link_records(graph):
    import json

    ports = {node["identity"]: node for node in graph["nodes"] if node.get("compute_fiber_port")}
    for node in graph["nodes"]:
        if wire := node.get("blank_compute_fifo"):
            source, sink = (ports[wire[end]] for end in ("from", "to"))
            yield "map_compute_fiber " + " ".join(map(json.dumps, (
                source["placement"], sink["placement"], wire["slots"],
                source["compute_fiber_port"], sink["compute_fiber_port"], node["identity"],
            )))


def _minimum_rack_power(equipment):
    import connector_bin as cbin
    from light_table_scene import Placement, compose
    import rack_power

    strip = rack_power.power_strip(rack_height(MINIMUM_RACK_UNITS) - .12,
                                   x=.250, z=-.68, bottom=.055, identity="rack-pdu")
    strip_placement = Placement("rack-pdu", strip, (0., 0., 0.))
    nodes = compose([*equipment, strip_placement])
    ups_nodes = [node for node in nodes["nodes"] if node["identity"].startswith(UPS + "/")]
    fed = next(outlet for outlet in rack_power.ups_outlets(nodes)
               if outlet[0]["identity"].startswith(UPS + "/") and outlet[2])
    strip.parts.extend(rack_power.strip_feed(
        [node for node in nodes["nodes"] if node["identity"].startswith("rack-pdu/")], fed, prefix="rack-pdu"))
    yield strip_placement
    def cord_name(name):
        return name.replace("/", "-").replace(" ", "-")

    for name, cord in rack_power.power_cords(nodes, cord_name=cord_name):
        yield Placement("mains-" + name, cord, (0., 0., 0.))

    line = _machine("floor-supply", "15 A Floor Outlet", "The map's sole utility connection.")
    cord = rack_power.ups_wall_cord(ups_nodes)
    plug = next(part for part in cord if part.attributes.get("connector") == "NEMA-5-15P")
    px, py, pz = plug.position
    socket = cbin.nema_receptacle("floor-supply.socket", (px, py, pz - .008), (0., 0., 1.), amps=15)
    line.parts.extend(socket)
    cord[-1].attributes["fed_from"] = socket[0].identity
    line.parts.append(MachinePart("floor-supply.case", "structural-member", (px, .022, pz - .035),
                                  (.052, .022, .027), mass_kg=.20, material="black-nylon"))
    line.parts.extend(cord)
    yield Placement(FLOOR_OUTLET, line, (0., 0., 0.))


def rack_automation(graph, equipment):
    """Cable the installed receiving ports and report every uncontrolled front panel."""
    from automation import automated
    from synth_bench import automation_link

    nodes = graph["nodes"]
    outputs = [node for node in nodes if node["identity"].startswith(AUTOMATOR + "/")
               and node.get("part_role") == "automation-port" and node.get("flow") == "out"]
    report, cables = [], []
    for placement in equipment:
        parts = [node for node in nodes if node["identity"].startswith(placement.name + "/")]
        controls = [node["identity"] for node in parts if automated(node.get("part_role"), node)]
        if not controls:
            continue
        receiver = next((node for node in parts if node.get("part_role") == "automation-port"
                         and node.get("flow") == "in"), None)
        if receiver is None:
            report.append({"machine": placement.name, "finding": "missing automation input", "controls": controls})
        elif placement.name == AUTOMATOR:
            continue
        elif not outputs:
            report.append({"machine": placement.name, "finding": "automation input has no cable", "controls": controls})
        else:
            sender = outputs.pop(0)
            cables.append(automation_link(f"automation_cable_{len(cables) + 1}", sender, receiver))
    return cables, report


def _video_units():
    """The physical counterparts of the four video units declared by Blank Play."""
    from house_compute import _unit, phong_renderer, video_mixer

    worker, _ = _unit("gpu_worker_0", "GPU WORKER", "nodus.volunteer.work",
                      (("work", "in"), ("completed", "out")), ("work", "completed"),
                      watts=240., units=4, device=0)
    library_pins = (("control", "in"), ("payload", "in"), ("result", "out"),
                    ("gpu_0_work", "out"), ("gpu_0_completed", "in"), ("order_0", "in"))
    library, _ = _unit("tensor_library", "STATE TENSOR LIBRARY", "nodus.volunteer.library",
                       library_pins, tuple(pin for pin, _ in library_pins[3:]), watts=65., units=3,
                       printed_mount=True)
    phong, _ = phong_renderer()
    for name, model in (("Worker", worker), ("Tensor Library", library), ("Phong", phong),
                        ("Video", video_mixer(wired_head=True))):
        yield f"{VIDEO_RACK}/{name}", model


def map_service_cabinet():
    """Build the full rack, with the regular UPS, battery packs and harness behind its panels."""
    packs = [[(f"pack_{index}", battery_pack(PACK_MODEL))] for index in range(PACK_COUNT)]
    pack = BATTERIES[PACK_MODEL]
    nominal_wh = ratings(UPS_MODEL)["nominal_wh"] + PACK_COUNT * pack.nominal_v * pack.capacity_ah
    note = "An opaque map equipment rack with rack-mounted battery backup."
    rack = racked_bench(IDENTITY, LABEL, note, RACK_UNITS, [], [],
                        floor_rows=[*packs, [("ups", ups(UPS_MODEL))]],
                        extras=lambda doc: pack_cables(doc, PACK_COUNT),
                        remote_wall=True, binder=False, mau=False)
    document = rack.build_graph()
    shell = cabinet_shell().build_graph()
    document["nodes"].extend(shell["nodes"])
    document["edges"].extend(shell["edges"])
    document["setup"]["nominal_battery_wh"] = nominal_wh
    return AssembledMachine(IDENTITY, LABEL, note, document)
