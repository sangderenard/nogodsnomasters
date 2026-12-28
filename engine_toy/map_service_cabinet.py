"""A closed enclosure for a map's shared equipment."""

from dataclasses import asdict

from battery_cells import BATTERIES
from battery_harness import pack_cables
from battery_pack import battery_pack
from crt_bench import racked_bench
from light_table_parts import _box_mass, _contact, _machine
from machines import MachinePart
from modular_assembly import AssembledMachine
from rack_parts import rack_height
from ups_parts import ratings, ups


IDENTITY = "map-service-cabinet"
LABEL = "Map service cabinet"
RACK_UNITS = 23
UPS_MODEL = "ups-1000-lfp"
PACK_MODEL = "pack-51-lfp"
PACK_COUNT = 12
HALF_WIDTH = 0.30
FRONT = 0.10
REAR = -0.86
HEIGHT = rack_height(RACK_UNITS) + 0.015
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
        ends = [root + "/" + wire[k] for k in ("from", "to")]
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


def cabinet_shell():
    """The six opaque exterior panels, in the normal rack coordinate frame."""
    from fasteners import fastener, hex_washer_flats
    from house_edit_tools import SMALL_SPANNER, _small_spanner

    shell = _machine(IDENTITY, LABEL, "An opaque steel enclosure for map equipment.")
    z = (FRONT + REAR) / 2
    half_depth = (FRONT - REAR) / 2

    def panel(name, centre, half_extent, material="black_matte_paint"):
        part = MachinePart(f"{IDENTITY}.{name}", "structural-member", centre, half_extent,
                           mass_kg=_box_mass(tuple(2 * value for value in half_extent), 7850.0),
                           material=material, part_role="structure")
        shell.parts.append(part)
        if len(shell.parts) > 1 and name != "front":
            shell.lines.append(_contact(f"{IDENTITY}.mount_{name}", shell.parts[0].identity, part.identity))
        return part

    panel("base", (0, SHEET / 2, z), (HALF_WIDTH, SHEET / 2, half_depth))
    panel("top", (0, HEIGHT - SHEET / 2, z), (HALF_WIDTH, SHEET / 2, half_depth))
    for name, side in (("left", -1), ("right", 1)):
        panel(name, (side * (HALF_WIDTH - SHEET / 2), HEIGHT / 2, z),
              (SHEET / 2, HEIGHT / 2 - SHEET, half_depth))
    cover = panel("front", (0, HEIGHT / 2, FRONT - SHEET / 2),
                  (HALF_WIDTH - SHEET, HEIGHT / 2 - SHEET, SHEET / 2), "black_anodize")
    cover.attributes.update(hull="service-cover", control_label="Front cover",
                            tool_revision=SMALL_SPANNER.revision,
                            service_remove_words=["remove", "take off", "lift off", "open"],
                            service_install_words=["install", "put back", "replace", "close"])
    panel("rear", (0, HEIGHT / 2, REAR + SHEET / 2),
          (HALF_WIDTH - SHEET, HEIGHT / 2 - SHEET, SHEET / 2))
    # Bolt the cover to the front returns on the two sides. The open jaw
    # bears on the external hex, never on a drive recess in the head.
    thread, depth, width = "M4", .010, .024
    jaw = _small_spanner().attributes
    rails = {}
    for side, sign in (("left", -1), ("right", 1)):
        x = sign * (HALF_WIDTH - SHEET - width / 2)
        rail = panel("rail_" + side, (x, HEIGHT / 2, FRONT - SHEET - depth / 2),
                     (width / 2, HEIGHT / 2 - SHEET, depth / 2))
        rail.attributes.update(hull="shell-rail", tapped=thread)
        rails[side] = rail
    # Quarter points on each full-length rail leave room to swing a wrench
    # and put both rows within reach from the standing service position.
    for level, y in (("top", .75 * HEIGHT), ("bottom", .25 * HEIGHT)):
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
