"""A closed enclosure for a map's shared equipment."""

from dataclasses import asdict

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
RACK_UNITS = 23
MINIMUM_RACK_UNITS = 26
UNION_RACK_UNITS = 34
UPS_MODEL = "ups-1000-lfp"
PACK_MODEL = "pack-51-lfp"
PACK_COUNT = 12
HALF_WIDTH = 0.30
FRONT = 0.10
REAR = -0.86
HEIGHT = rack_height(RACK_UNITS) + 0.015
WIRED_HEIGHT = rack_height(MINIMUM_RACK_UNITS) + 0.015
UNION_HEIGHT = rack_height(UNION_RACK_UNITS) + 0.015
SHEET = 0.002
MAP_POSITION = (-4.8, 0., 1.8)


def _object_interface(*, library):
    """Matched optical ports on the store and the map server's narrator."""
    import pcb
    from blueprint_machine import interior_design_chip
    from house_compute import CONNECTOR

    owner = "object-library" if library else "house-map-server"
    chip = (interior_design_chip() if library else
            pcb.Chip("narrator", "nodus", (), source="text_adventure_io"))
    pins = (pcb.Pin("instance_query", "in" if library else "out",
                    pcb.Signal("i64", rate_hz=60., meaning="instance query ticket")),
            pcb.Pin("instance_reply", "out" if library else "in", pcb.TENSOR_HANDLE))
    chip.pins += pins
    connectors = [pcb.Connector(pin.name, f"{chip.name}.{pin.name}",
                                f"{owner}.{pin.name}.flange", CONNECTOR) for pin in pins]
    return pcb.Machine(owner if library else "narrator", [pcb.Board("main", [chip])], connectors)


def _install_object_interface(machine, *, library):
    """Fit the routed board on its own chassis and the LC pair in its back."""
    import board_from_pcb
    import board_layout
    from house_compute import _socket

    design = _object_interface(library=library)
    job = board_from_pcb.lay_out(design, "main")
    if job.unrouted:
        raise ValueError(f"{design.name}: unrouted Object Library interface")
    panel = next(p for p in machine.parts if p.attributes.get("hull") == "back-panel")
    pan = next(p for p in machine.parts if p.attributes.get("hull") == "bottom-pan")
    rear = panel.position[2] - panel.half_extent_m[2]
    y = panel.position[1] + (0 if library else .039)
    x = -.12 if library else -.015
    identity = "interior_design" if library else machine.identity + ".narrator"
    parts = board_layout.board_mesh(job, identity, (x-.012, y-.011, rear+.026+job.design.height*.001),
                                    (1,0,0), (0,0,-1))
    parts[0].part_role = "circuit-board"
    parts[0].attributes.update(pcb_machine=asdict(design),
                                fabrication_key=board_layout.fabrication_key(board_layout.fabrication_files(job)))
    machine.parts.extend(parts)
    machine.lines.append(_contact(identity + ".mounted", pan.identity, identity))
    for k, connector in enumerate(design.connectors):
        _socket(machine, connector.name, (x+k*.035, y, rear))
        socket, = (part for part in machine.parts if part.attributes.get("compute_fiber_port") == connector.name)
        socket.attributes["compute_fiber_owner"] = design.name
        machine.lines.append(_contact(socket.identity + ".mounted", panel.identity, socket.identity))
    return design


def object_library():
    """One powered rack unit for the object directory and its per-class storage."""
    import print_labels
    from synth_rack_parts import rack_chassis

    machine, (_, y), face = rack_chassis("object-library", "Object Library",
        "Instance directory and object class memory.", units=1, depth=.19, full=True)
    machine.parts.append(print_labels.decal(machine.identity + ".legend", "OBJECT LIBRARY",
                         (-.15, y, face+.002), (1,0,0), (0,0,1), .004, ink="pad-white"))
    _install_object_interface(machine, library=True)
    return machine


def _object_links(graph):
    """Use the fitted PCBs to plan the two individual FIFO strands."""
    import pcb
    from house_compute import _rack_fiber_cords

    boards = [pcb.machine_from_record(node["pcb_machine"]) for node in graph["nodes"]
              if node.get("pcb_machine", {}).get("name") in ("object-library", "narrator")]
    plan = pcb.plan(pcb.Bench(boards, [
        pcb.Cable("narrator.instance_query", "object-library.instance_query", slots=4),
        pcb.Cable("object-library.instance_reply", "narrator.instance_reply", slots=4)]))
    harness = _rack_fiber_cords(graph, plan.fifos, identity="object-links",
                                title="Object Library links", contract="object_fifo")
    wires = (p.attributes["object_fifo"] for p in harness.machine.parts if "object_fifo" in p.attributes)
    for wire, fifo in zip(wires, plan.fifos, strict=True):
        wire["wire"] = "abstract-tensor" if fifo.signal == pcb.TENSOR_HANDLE else fifo.signal.element
    return harness


def fitted_object_library(graph):
    """Resolve the powered store and both plugged strands, from the installed graph."""
    import pcb
    import rack_power

    nodes = {node["identity"]: node for node in graph["nodes"]}
    plugs = rack_power.plugged(graph)

    def board(name):
        found, = (n for n in nodes.values() if n.get("pcb_machine", {}).get("name") == name)
        base = found["identity"].rsplit("/", 1)[0]
        if base not in plugs or not any(n.get("power_latch") for key, n in nodes.items()
                                        if key.rpartition("/")[0] == base):
            raise ValueError(f"{base}: Object Library interface has no power connection")
        circuit = pcb.machine_from_record(found["pcb_machine"])
        expected = _object_interface(library=name == "object-library")
        if (not found.get("fabrication_key") or circuit.connectors != expected.connectors
                or circuit.chips().keys() != expected.chips().keys()):
            raise ValueError(f"{base}: missing Object Library interface")
        for key, chip in expected.chips().items():
            actual = circuit.chips()[key]
            if (actual.kind, actual.source, actual.pins) != (chip.kind, chip.source, chip.pins):
                raise ValueError(f"{base}: Object Library circuit and fitted chip disagree")
        return found

    library, narrator = board("object-library"), board("narrator")
    chip, = library["pcb_machine"]["boards"][0]["chips"]
    links = []
    for node in nodes.values():
        if not (wire := node.get("object_fifo")):
            continue
        cable = node["identity"]
        root = cable.rsplit("/", 2)[0]
        ends = [wire[k] if wire[k] in nodes else root + "/" + wire[k] for k in ("from", "to")]
        if any(sum(n.get("connected_to") == end and n.get("service_connector") == "lc-plug"
                   for key, n in nodes.items() if key.startswith(cable + ".")) != 1 for end in ends):
            raise ValueError(f"{cable}: Object Library fiber disconnected")
        links.append({**wire, "cable": cable, "from": ends[0], "to": ends[1]})
    if len(links) != 2:
        raise ValueError("Object Library needs exactly two connected strands")

    def endpoint(board, pin):
        owner = board["identity"].rsplit("/", 1)[0]
        connector, = (c for c in board["pcb_machine"]["connectors"] if c["name"] == pin)
        socket = nodes[owner + "/" + connector["part"]]
        if socket.get("compute_fiber_port") != pin:
            raise ValueError(f"Object Library socket does not match {pin}")
        return socket["identity"]

    for pin, source, sink, kind in (("instance_query", narrator, library, "i64"),
                                    ("instance_reply", library, narrator, "abstract-tensor")):
        route = endpoint(source, pin), endpoint(sink, pin), kind, 4, 0
        if sum((link["from"], link["to"], link["wire"], link["slots"], link["keep"]) == route
               for link in links) != 1:
            raise ValueError(f"Object Library needs its {pin} connection")
    return library, chip, links


def cabinet_shell(*, hinged=False, units=None):
    """The six opaque exterior panels, in the normal rack coordinate frame."""
    from fasteners import fastener, hex_washer_flats
    from house_edit_tools import SMALL_SPANNER, _small_spanner

    shell = _machine(IDENTITY, LABEL, "An opaque steel enclosure for map equipment.")
    height = rack_height(units) + 0.015 if units is not None else (WIRED_HEIGHT if hinged else HEIGHT)
    z = (FRONT + REAR) / 2
    half_depth = (FRONT - REAR) / 2

    def panel(name, centre, half_extent, material="black_matte_paint", *, door=None):
        part = MachinePart(f"{IDENTITY}.{name}", "structural-member", centre, half_extent,
                           mass_kg=_box_mass(tuple(2 * value for value in half_extent), 7850.0),
                           material=material, part_role="door-leaf" if door else "structure",
                           attributes={"map_cabinet_door": door} if door else {})
        shell.parts.append(part)
        if len(shell.parts) > 1 and name != "front":
            shell.lines.append(_contact(f"{IDENTITY}.mount_{name}", shell.parts[0].identity, part.identity))
        return part

    panel("base", (0, SHEET / 2, z), (HALF_WIDTH, SHEET / 2, half_depth))
    panel("top", (0, height - SHEET / 2, z), (HALF_WIDTH, SHEET / 2, half_depth))
    for name, side in (("left", -1), ("right", 1)):
        panel(name, (side * (HALF_WIDTH - SHEET / 2), height / 2, z),
              (SHEET / 2, height / 2 - SHEET, half_depth))
    if hinged:
        panel("front", (0, height / 2, FRONT - SHEET / 2),
              (HALF_WIDTH - SHEET, height / 2 - SHEET, SHEET / 2), "black_anodize", door="front")
        panel("rear", (0, height / 2, REAR + SHEET / 2),
              (HALF_WIDTH - SHEET, height / 2 - SHEET, SHEET / 2), door="rear")
        panel("pull", (HALF_WIDTH - .060, height / 2 + .045, FRONT + .012), (.010, .030, .012),
              "black_anodize", door="front")
        shell.parts.append(fastener(f"{IDENTITY}.lock", (HALF_WIDTH - .060, height / 2 - .014, FRONT),
                                    (0, 0, 1), thread="1/4-20", head="binding", drive="slot",
                                    attributes={"map_cabinet_door": "front"}))
        panel("rear_pull", (-HALF_WIDTH + .060, height / 2 + .045, REAR - .012), (.010, .030, .012),
              "black_anodize", door="rear")
        shell.parts.append(fastener(f"{IDENTITY}.rear_lock", (-HALF_WIDTH + .060, height / 2 - .014, REAR),
                                    (0, 0, -1), thread="1/4-20", head="binding", drive="slot",
                                    attributes={"map_cabinet_door": "rear"}))
        return shell

    cover = panel("front", (0, height / 2, FRONT - SHEET / 2),
                  (HALF_WIDTH - SHEET, height / 2 - SHEET, SHEET / 2), "black_anodize")
    cover.attributes.update(hull="service-cover", control_label="Front cover",
                            tool_revision=SMALL_SPANNER.revision,
                            service_remove_words=["remove", "take off", "lift off", "open"],
                            service_install_words=["install", "put back", "replace", "close"])
    panel("rear", (0, height / 2, REAR + SHEET / 2),
          (HALF_WIDTH - SHEET, height / 2 - SHEET, SHEET / 2))
    # Bolt the cover to the front returns on the two sides. The open jaw
    # bears on the external hex, never on a drive recess in the head.
    thread, depth, width = "M4", .010, .024
    jaw = _small_spanner().attributes
    rails = {}
    for side, sign in (("left", -1), ("right", 1)):
        x = sign * (HALF_WIDTH - SHEET - width / 2)
        rail = panel("rail_" + side, (x, height / 2, FRONT - SHEET - depth / 2),
                     (width / 2, height / 2 - SHEET, depth / 2))
        rail.attributes.update(hull="shell-rail", tapped=thread)
        rails[side] = rail
    # Quarter points on each full-length rail leave room to swing a wrench
    # and put both rows within reach from the standing service position.
    for level, y in (("top", .75 * height), ("bottom", .25 * height)):
        for side, rail in rails.items():
            name = f"front_bolt_{level}_{side}"
            bolt = fastener(f"{IDENTITY}.{name}", (rail.position[0], y, FRONT), (0., 0., 1.),
                            thread=thread, head="hex-washer", drive=None, material="steel-plate",
                            shank_m=SHEET+depth-.001,
                            attributes={"hull": "shell-screw", "service_fastener": "cover",
                                        "into": rail.identity, "tapped_depth_m": depth, "engaged_m": depth-.001,
                                        "control_label": f"{level.title()} {side} bolt",
                                        "service_remove_words": ["loosen", "undo", "unbolt", "remove", "unscrew"],
                                        "service_install_words": ["tighten", "fasten", "install", "replace", "screw in"],
                                        "service_tool_label": jaw["control_label"],
                                        "tool_drive": "hex-washer", "across_flats_m": hex_washer_flats(thread)})
            shell.parts.append(bolt)
            shell.lines.extend((_contact(bolt.identity + ".seat", cover.identity, bolt.identity),
                                _contact(bolt.identity + ".thread", bolt.identity, rail.identity)))
    return shell


def cabinet_service_parts(graph, holder, *, wrench=None):
    """Read the installed enclosure's service targets in their placed frame."""
    import numpy as np
    from studio_property import _inventory_parts

    prefix = f"{holder}/{IDENTITY}."
    nodes = {node["identity"]: node for node in graph["nodes"] if node["identity"].startswith(prefix)}
    base, cover = nodes[prefix + "base"], nodes[prefix + "front"]
    bolts = _inventory_parts(nodes)
    if wrench is None:
        from house_edit_tools import SMALL_SPANNER, _small_spanner
        wrench = {**_small_spanner().attributes, "fabrication_key": SMALL_SPANNER.revision}
    if (len(bolts) != 4 or not wrench.get("fabrication_key")
            or cover.get("tool_revision") != wrench["fabrication_key"]
            or any(not bolt["requires_tool"] or any(bolt.get(key) != wrench[key]
                    for key in ("tool_drive", "across_flats_m")) for bolt in bolts)):
        raise ValueError("Cabinet cover requires its four bolts and matching wrench")
    for bolt in bolts:
        bolt["bench_parent"] = base["identity"]
    normal = np.asarray(cover.get("box_axes", np.eye(3))[2])
    up = np.asarray(base.get("box_axes", np.eye(3))[1])
    origin = np.asarray(base["reference_position"]) - up * base["body_half_extent_m"][1]
    grip = np.asarray(cover["reference_position"]) + normal * cover["body_half_extent_m"][2]
    chassis = {"part": base["identity"], "label": LABEL, "chassis": True, "tool": False,
               "requires_tool": False, "members": [key for key in nodes if key != cover["identity"]
                                                   and not nodes[key].get("service_fastener")],
               "position": base["reference_position"], "normal": normal.tolist(), "radius": .16,
               "release": [], "rest_origin": origin.tolist(), "target_half": cover["body_half_extent_m"][:2]}
    lid = {"part": cover["identity"], "label": cover["control_label"], "tool": False,
           "requires_tool": False, "bench_parent": base["identity"], "cover": True,
           "members": [cover["identity"]], "release": [bolt["part"] for bolt in bolts],
           "position": grip.tolist(), "normal": normal.tolist(), "radius": .08,
           "tool_revision": cover["tool_revision"]}
    return [chassis, *bolts, lid]


def cabinet_collision():
    """The installed cabinet's box in the map's identity pose."""
    x, y, z = MAP_POSITION
    return (x, y + HEIGHT / 2, z + (FRONT + REAR) / 2), (HALF_WIDTH, HEIGHT / 2, (FRONT - REAR) / 2)


def cabinet_collision_records(*, units=None):
    """Collision on the fixed cabinet panels. The walker supplies the moving leaf."""
    for part in cabinet_shell(hinged=True, units=units).parts:
        if part.attributes.get("map_cabinet_door"):
            continue
        centre = [a + b for a, b in zip(MAP_POSITION, part.position, strict=True)]
        bounds = " ".join(f"{value:.9g}" for value in (*centre, *part.half_extent_m))
        yield f"box 0 0 {bounds} 1 0 0 0 1 0 0 0 1 1 0"


def cabinet_door_records(pose, *, units=None):
    x, y, z = MAP_POSITION
    height = rack_height(units) + 0.015 if units is not None else WIRED_HEIGHT
    width = 2 * (HALF_WIDTH - SHEET)
    centre_y = y + height / 2
    face_z = z + FRONT - SHEET / 2
    yield f'door "service cabinet" {x:.9g} {centre_y:.9g} {face_z:.9g} {width:.9g} 0 105 0'
    yield f"hinge {pose} 0 -1 0 {x - width / 2:.9g} {centre_y:.9g} {face_z:.9g}"
    yield f"cabinet_leaf 1 0 0 0 1 0 0 0 1 {height - 2 * SHEET:.9g} 0"
    rear_z = z + REAR + SHEET / 2
    yield f'door "service cabinet rear" {x:.9g} {centre_y:.9g} {rear_z:.9g} {width:.9g} 0 105 0'
    yield f"hinge {pose + 1} 0 -1 0 {x + width / 2:.9g} {centre_y:.9g} {rear_z:.9g}"
    yield f"cabinet_leaf -1 0 0 0 1 0 0 0 -1 {height - 2 * SHEET:.9g} 0"


MAP_SERVER = "Service cabinet/Render rack/Map Server"
AUTOMATOR = "Service cabinet/Render rack/Automator"
UPS = "Service cabinet/Render rack/UPS"
FLOOR_OUTLET = "Service cabinet/floor-outlet"
VIDEO_RACK = "Service cabinet/Render rack"
GAME_IO = f"{VIDEO_RACK}/Game IO"
JOYSTICK = f"{VIDEO_RACK}/Joystick Reader"
PLAYER_SEATS = f"{VIDEO_RACK}/Player"
SAFE = f"{VIDEO_RACK}/Safe"
OBJECT_LIBRARY = f"{VIDEO_RACK}/Object Library"
GEOMETRY_FILTER = f"{VIDEO_RACK}/Geometry Filter"


def minimum_rack_placements(*, union_true_blank=False, ledger_path=None, avatars=()):
    """The installed machines behind the service cabinet doors in Blank (and Blank U True Blank)."""
    from automator_parts import automator
    from crt_bench import stack_chain
    from game_io_parts import blank_player_machine, joystick_reader, wired_game_io
    from house_resident import geometry_filter, map_server
    from light_table_scene import Placement, compose
    from rack_parts import equipment_rack, slot
    from safe_parts import safe_machine
    from token_ring_parts import ibm_8228

    x, y, z = MAP_POSITION
    # The rack rail sits just behind the cabinet leaf. The back of each chassis faces the rear wall.
    origin = (x, y, z + FRONT - .065)
    rack_name = VIDEO_RACK
    rack_units = UNION_RACK_UNITS if union_true_blank else MINIMUM_RACK_UNITS
    frame = equipment_rack(rack_units, style="open")
    yield Placement(f"{rack_name}/Frame", frame, origin)
    unit = 0
    # Fit separate rear outputs for every controlled machine below, plus the routed hand ribbons to Game I/O.
    controller = automator(outputs=7 if union_true_blank else 5, remote_panel=True)
    io, hand_design, hand_jobs = wired_game_io(controller)
    supply = ups(UPS_MODEL, equipment_cards=True)
    button = next(part for part in supply.parts if part.part_role == "control-button"
                  and part.attributes.get("control_role") == "power"
                  and part.attributes.get("setting") == "power"
                  and not part.attributes.get("power_switch"))
    button.attributes["blank_ups_button"] = True
    server_unit = map_server(video=True, graph_board=True)
    if union_true_blank:
        _install_object_interface(server_unit, library=False)
    equipment = [(UPS, supply), *_video_units(),
                 (GAME_IO, io), (JOYSTICK, joystick_reader(wired_head=True)),
                 (MAP_SERVER, server_unit), (AUTOMATOR, controller)]
    if union_true_blank:
        equipment.extend((
            (PLAYER_SEATS, blank_player_machine(avatars)),
            (SAFE, safe_machine(ledger_path=ledger_path)),
            (OBJECT_LIBRARY, object_library()),
            (GEOMETRY_FILTER, geometry_filter(with_los_selector=True)),
        ))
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
    local.extend(_minimum_rack_power(local, rack_units=rack_units, union_true_blank=union_true_blank))
    fitted = [Placement(placement.name, placement.machine,
                        tuple(base + offset for base, offset in zip(origin, placement.at_m, strict=True)))
              for placement in local]
    hand = _hand_ribbons(fitted, hand_design, hand_jobs)
    yield from fitted
    yield hand
    yield _video_rack_cords(fitted)
    if union_true_blank:
        from safe_parts import patch

        fitted_doc = compose(fitted)
        yield _object_links(fitted_doc)
        yield patch(fitted_doc, server=MAP_SERVER, safe=SAFE)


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


def _minimum_rack_power(equipment, *, rack_units=MINIMUM_RACK_UNITS, union_true_blank=False):
    import connector_bin as cbin
    from light_table_scene import Placement, compose
    import rack_power

    strip_height = rack_height(rack_units) - .12
    strip = rack_power.power_strip(strip_height, x=.250, z=-.68, bottom=.055, identity="rack-pdu")
    strip_placement = Placement("rack-pdu", strip, (0., 0., 0.))
    strips = [strip_placement]
    aux_loads = None
    if union_true_blank:
        aux = rack_power.power_strip(strip_height, x=-.250, z=-.68, bottom=.055,
                                     identity="aux_strip_1", law=False, side="aux-output")
        strips.append(Placement("aux_strip_1", aux, (0., 0., 0.)))
        aux_loads = {f"{VIDEO_RACK}/{name}": 1 for name in ("Worker", "Tensor Library", "Phong", "Video")}
    nodes = compose([*equipment, *strips])
    ups_nodes = [node for node in nodes["nodes"] if node["identity"].startswith(UPS + "/")]
    backed_outlets = [outlet for outlet in rack_power.ups_outlets(nodes)
                      if outlet[0]["identity"].startswith(UPS + "/") and outlet[2]]
    strip.parts.extend(rack_power.strip_feed(
        [node for node in nodes["nodes"] if node["identity"].startswith("rack-pdu/")], backed_outlets[0], prefix="rack-pdu"))
    if union_true_blank:
        aux.parts.extend(rack_power.strip_feed(
            [node for node in nodes["nodes"] if node["identity"].startswith("aux_strip_1/")],
            backed_outlets[1], prefix="aux_strip_1"))
    yield from strips
    def cord_name(name):
        return name.replace("/", "-").replace(" ", "-")

    for name, cord in rack_power.power_cords(nodes, aux_loads=aux_loads, cord_name=cord_name):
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


def cabinet_faceplates(graph, holder=None):
    """Extract physical control regions and their board bindings once per export."""
    import numpy as np
    from pcb import placed_panel_controls
    from studio_property import _face_controls, _panel_role, build_engine_mesh_instances

    nodes = [node for node in graph["nodes"] if holder is None or node["placement"] == holder]
    # Same local mesh and placed frame used by studio_property, with no
    # photograph, rendering process or live device state required.
    names = {"node_" + node["identity"].replace("/", "_").replace(".", "_"): node["identity"]
             for node in nodes if _panel_role(node)}
    meshes = {names[part.name]: np.asarray(part.geometry[0]).reshape(-1, 3) @ part.frame + part.translation
              for part in build_engine_mesh_instances(graph) if part.name in names}
    bindings = placed_panel_controls(nodes, orphaned=[])
    return _face_controls(nodes, meshes, board_controls=bindings), bindings


def cabinet_object_details(graph, holder, room, items, *, panels=None, bindings=None):
    """The placed assembly's inspection rows for the native text adventure.

    Reuse the House faceplate extraction and the Dungeon Master's observation
    filter. The result describes hardware. It grants no permission to use it.
    """
    from collections import defaultdict

    from examples.meowdoku.dm_machine_sim import observation_options
    from text_adventure_details import panel_details

    nodes = [node for node in graph["nodes"] if node["placement"] == holder]
    mounts = sorted((node for node in nodes if "rack" in node),
                    key=lambda node: -node["reference_position"][1])
    by_model = defaultdict(list)
    for panel in mounts:
        owner = panel["identity"].rsplit("/", 1)[0]
        rack = panel["rack"]
        by_model[rack["label"], rack["units"]].append(owner)

    if panels is None or bindings is None:
        panels, bindings = cabinet_faceplates(graph, holder)
    rows = {}

    def describe(owner, kind, detail):
        fields = room, owner, kind, detail
        if not all(field and field.isprintable() for field in fields):
            raise ValueError("Invalid cabinet inspection field")
        rows[fields] = None

    for node in nodes:
        if node.get("hull") == "service-cover":
            describe(holder, "cover", node["control_label"])
        elif node.get("service_fastener") == "cover" and node.get("tool_drive") == "hex-washer":
            af = 1000 * node["across_flats_m"]
            describe(holder, "cover fastener",
                     f'{node["control_label"]} ({node["fastener"]["thread"]}, {af:g} mm hex)')
            describe(node["control_label"], "required tool", node["service_tool_label"])
        else:
            continue
        for key, operation in (("service_remove_words", "remove"), ("service_install_words", "install")):
            describe(node["control_label"], operation, ", ".join(node[key]))

    names_by_owner = {}
    for (model, units), owners in by_model.items():
        name = owners[0].rsplit("/", 1)[1] if len(owners) == 1 else model
        if name == "ups":
            name = "UPS"
        names_by_owner.update(dict.fromkeys(owners, name))
        count = f"{len(owners)} x " if len(owners) > 1 else ""
        describe(holder, "machine", f"{count}{name} ({units}U)")
        describe(name, "mounted in", holder)
        describe(name, "front panel", f"{count}{model} ({units}U)")
        shared = []
        for owner in owners:
            regions = panels.get(owner, [])
            # Match each actual placement first. A repeated model reports
            # only the features fitted on every member of the group.
            label = owner.rsplit("/", 1)[1]
            facts = {(kind, value) for _, _, kind, value in
                     panel_details({room: ("", "", [label])}, {owner: regions})}
            controls = [region for region in regions if region.get("machine") and region.get("action")]
            for option in observation_options({"kind": "machine",
                    "extensions": {"machine-sim": {"controls": controls}}}):
                facts.add((option["gesture"] + " control", option["label"]))
            # DIP banks and annunciators carry their own printed legends.
            # They are outside the mesh picker's push/drag set.
            for node in nodes:
                if node["identity"].rsplit("/", 1)[0] != owner or not node.get("control_label"):
                    continue
                role = node.get("part_role")
                if role == "control-dip" and node["identity"] in bindings:
                    facts.add(("DIP switch", node["control_label"]))
                elif role in ("indicator", "display-digit"):
                    facts.add(("indicator" if role == "indicator" else "display", node["control_label"]))
            shared.append(facts)
        for kind, label in sorted(set.intersection(*shared)):
            describe(name, kind, label)

    plugged = {node["identity"] for node in nodes if node.get("stack_plugged")}
    leads = defaultdict(list)
    for node in nodes:
        key = node["identity"]
        if cable := node.get("stack_cable"):
            if key + ".a" in plugged and key + ".b" in plugged:
                leads[key] = [holder + "/" + cable[end] for end in ("from", "to")]
        if node.get("service_cable") and node.get("connected_to"):
            lead = key.rsplit("/", 1)[0]
            if node.get("service_connector") == "lc-plug":
                lead += "/" + node["service_cable"]
            leads[lead].append(node["connected_to"].rsplit("/", 1)[0])
    for lead, ends in leads.items():
        if len(ends) != 2 or not all(end in names_by_owner for end in ends):
            continue
        left, right = map(names_by_owner.get, ends)
        if left == right:
            continue
        kind = "stack lead" if lead + ".a" in plugged else lead.rsplit("/", 1)[1]
        if wire := next((n["object_fifo"] for n in nodes if n["identity"] == lead and "object_fifo" in n), None):
            kind = wire["from"].rsplit(".", 2)[-2].replace("_", " ") + " fiber"
        describe(left, kind, right)
        describe(right, kind, left)
    for item in items:
        describe(holder, "portable tool", item["label"])
    return "".join("\t".join(row) + "\n" for row in rows)


def map_service_cabinet(*, equipment=(), cabled=True, ledger_path=None):
    """Build the full rack, with the regular UPS, battery packs and harness behind its panels."""
    library = any(machine.identity == "object-library" for _, machine in equipment)
    if library:
        server, = (machine for _, machine in equipment if machine.identity == "house-map-server")
        _install_object_interface(server, library=False)
    packs = [[(f"pack_{index}", battery_pack(PACK_MODEL))] for index in range(PACK_COUNT)]
    pack = BATTERIES[PACK_MODEL]
    nominal_wh = ratings(UPS_MODEL)["nominal_wh"] + PACK_COUNT * pack.nominal_v * pack.capacity_ah
    note = "An opaque map equipment rack with rack-mounted battery backup."
    def harness(doc):
        leads = pack_cables(doc, PACK_COUNT)
        if library:
            leads = [*leads, _object_links(doc)]
        if any(name == "Safe" and machine.identity == "acme-safe" for name, machine in equipment):
            from safe_parts import patch
            return [*leads, patch(doc)]
        return leads
    rack = racked_bench(IDENTITY, LABEL, note, RACK_UNITS, [[item] for item in equipment], [], cabled=cabled,
                        floor_rows=[*packs, [("ups", ups(UPS_MODEL))]],
                        extras=harness,
                        remote_wall=True, binder=False, mau=False, ledger_path=ledger_path)
    document = rack.build_graph()
    shell = cabinet_shell().build_graph()
    document["nodes"].extend(shell["nodes"])
    document["edges"].extend(shell["edges"])
    document["setup"]["nominal_battery_wh"] = nominal_wh
    return AssembledMachine(IDENTITY, LABEL, note, document)
