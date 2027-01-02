"""Export the enclosed Machine Sim property into the Studio geometry and walk lanes."""
from argparse import ArgumentParser
from pathlib import Path
import json
import zlib

import re

import numpy as np

from building_parts import studio_house, studio_units
from engine_mesh import build_engine_mesh_instances
from house_compute import installed_compute
from house_blueprint import console_blueprint
from house_walk import house_walk
from house_resident import human_form
from lab_instrument import COVER_HULLS
from machine_obj import CONTROL_ROLES, control_region
from netplan import REST_SERVICE_PORT
from studio_materials import entry
from vehicle_mesh import _GeometryPool, high_detail_solid


def initial_execution_modes(document):
    """Run modes assigned to the actual placed tables in the saved house assembly."""
    modes = []
    if view := document.get("view_rack"):
        desk = document["blueprint_machine"]["board"].rsplit("/", 1)[0]
        modes.extend((
            {"owner": desk, "table": "Blueprint geometry index", "mode": "free"},
            {"owner": view["geometry-filter"], "table": "", "mode": "free"},
        ))
    return modes


def rest_routes(graph):
    """Pair each placed REST chip with its own network board's address."""
    ports = {node["identity"].removesuffix("_board"): node["net"]
             for node in graph["nodes"] if "net" in node and node["identity"].endswith("_board")}
    routes, endpoints = [], set()
    for node in graph["nodes"]:
        contract = node.get("chip_contract") or {}
        if contract.get("kind") != "rest" or not node["identity"].endswith("_rest"):
            continue
        port = ports.get(node["identity"].removesuffix("_rest"))
        if port is None:
            continue
        manifest = contract["manifest"]
        if (port["ip"], port["port"]) != (manifest["address"], manifest["port"]):
            raise ValueError(f"{node['identity']}: REST chip does not match its network board")
        if port["loopback"] in endpoints:
            raise ValueError(f"{node['identity']}: duplicate REST loopback {port['loopback']}")
        endpoints.add(port["loopback"])
        routes.append({"chip": node["identity"], "game_port": REST_SERVICE_PORT,
                       "interface": port, "manifest": manifest})
    return routes


def living_map(graph, walk):
    """Project the house rooms and named crossings into Living Data's layout layer."""
    return {"schema": "abstract-ui-div-map-v0",
            "identity": graph["identity"], "kind": "map", "name": graph["label"],
            "regions": [{"identity": room, "kind": "room", "name": room.replace("_", " "), "buildings": [],
                         **({"parent": parent} if (parent := walk["room_contracts"][room]["parent"]) in walk["floor_surfaces"] else {})}
                        for room in walk["floor_surfaces"]],
            "tracks": [{"source": link["from"], "target": link["to"], "relationship": link["id"]}
                       for link in walk["connections"]]}


def write_house_traversal(model, destination):
    """Write the placed map machine's traversal origin from the exported house."""
    from bench_canvas import bench_canvas
    from src.compiler.machine_product import write_machine_origin

    instances = {room["identity"]:"house-place" for room in model["regions"]}
    sockets, cables = {}, []
    for route in model["tracks"]:
        source, target, relationship = (route[key] for key in ("source","target","relationship"))
        depart, arrive = f"{source}/{relationship}.depart", f"{target}/{relationship}.arrive"
        sockets[depart] = {"flow":"out","column":None,"placement":source}
        sockets[arrive] = {"flow":"in","column":None,"placement":target}
        cables.append({"from":depart,"to":arrive})
    canvas, contacts, modules = bench_canvas({"instances":instances,"sockets":sockets,"steps":[]},cables)
    write_machine_origin(destination,identity=model["identity"],label=model["name"],frame=1,
                         canvas=canvas,contacts=contacts,modules=modules,
                         kinds={"house-place":{"stages":[],"sockets":{}}},laws={},instances=instances,
                         settings={},model=model,views=[])


def _display_pose(node):
    right, up, normal = np.asarray(node.get("box_axes",np.eye(3)))
    center = np.asarray(node["reference_position"])
    half = np.asarray(node["body_half_extent_m"])
    return {"center": (center + normal*half[2]).tolist(), "right": (right/(2*half[0])).tolist(),
            "up": (up/(2*half[1])).tolist(), "normal": normal.tolist(), "pixels": node["display"]["pixels"]}


def _panel_role(node):
    role = node.get("part_role")
    if role in CONTROL_ROLES:
        return "control"
    if node.get("media"):
        return "media"
    if role in ("door","door-handle") and node.get("setting"):
        return role
    if node.get("connector"):
        return "jack" if role == "signal-jack" else "connector"
    return None


def studio_lamps(nodes):
    """The photographic lamps that shine (studio_room_parts.fixture_source): each one's light group and profile, its light
    at the top of its dial, the level it starts at and that dial: the lamp's own dimmer, or its flash head's POWER knob."""
    knobs = {}
    for node in nodes:
        scope = node["identity"].rpartition("/")[0]
        if node.get("control_role") == "dimmer":
            knobs[scope] = node["identity"]
        elif node.get("law_column") == "power_stops":
            # "<fixture>/head" beside "<fixture>/modifier", or "<fixture>_head" beside "<fixture>_modifier"
            knobs[scope.removesuffix("head") + "modifier"] = node["identity"]
    lamps = []
    for node in nodes:
        if dial := node.get("studio_dial"):
            group = node["identity"].rpartition("/")[0]
            lamps.append({"group": group, "profile": node["emitter"]["profile"], **dial, "control": knobs[group]})
    return lamps


def studio_lasers(nodes):
    """Each placed laser's beam, from its emitting face's own declaration: its light group, the room it stands in, its
    named profile and gain, and where the beam leaves, which way, how wide."""
    return [{"group": node["identity"].rpartition("/")[0], "room": node["identity"].partition("/")[0],
             "profile": beam["profile"], "gain": beam["gain"], "face_m": beam["face_center_m"],
             "direction": beam["direction"], "diameter_m": beam["beam_diameter_m"]}
            for node in nodes if (beam := node.get("emitter")) and beam.get("coherent")]


def optical_media(nodes):
    """{material: catalogue glass} of the drawn parts whose material is a glass with a known dispersion: the light bake
    marches the light through them (spectral-analyzer docs/VOLUME_MARCH.md)."""
    from studio_materials import transport_row

    media = {}
    for material in {node["material"] for node in nodes if node.get("material") and not node.get("drawn_by")}:
        try:
            glass = transport_row(material)["glass"]
        except KeyError:        # a material with physics but no look
            continue
        if glass:
            media[material] = glass
    return media


def player_seat_boards(nodes):
    """Read the fitted switch positions through the controller's declared PCB contacts."""
    from pcb import placed_panel_controls

    boards = {node["identity"]: {"board": node["identity"]} for node in nodes.values()
              if node.get("game_io_ai_board") and "player_seats" in node}
    if not boards:
        return []
    pins = {"reserved_seats": "reserved", "public_seats": "public"}
    for part, binding in placed_panel_controls(nodes.values(), orphaned=[]).items():
        board = boards.get(binding["placement"])
        bank = pins.get(binding["pin"])
        if board is None or bank is None:
            continue
        bits = nodes[part].get("control_bits", ())
        if bank in board or len(bits) != 8 or any(type(bit) is not int or bit not in (0, 1) for bit in bits):
            raise ValueError(f"Invalid player seat switch bank at {part}")
        board[bank] = sum(bit << index for index, bit in enumerate(bits))
    if any(set(board) != {"board", "reserved", "public"} for board in boards.values()):
        raise ValueError("Each player board needs its two fitted seat switch banks")
    return list(boards.values())


def _face_controls(nodes, meshes, *, board_controls=None):
    from pcb import placed_panel_controls
    from src.compiler.abstract_ui_machine_page import machine_region_interaction

    faces = {}
    if board_controls is None:
        board_controls = placed_panel_controls(nodes)
    lamps = {lamp["control"]: lamp["group"] for lamp in studio_lamps(nodes)}
    from photo_rack import FRESNELS
    fresnel_faders = {f"ch_{k}_level": f"photo_studio/{name}" for k, name in enumerate(FRESNELS, start=1)}
    for node in nodes:
        display = node.get("display", {}).get("source")
        owner = node["identity"].rpartition("/")[0]
        origin = np.asarray(node["reference_position"])
        if node.get("front_control_face") or display in ("blueprint-projection", "house-blueprint"):
            if "lathe_axis" in node:
                normal, up = np.asarray(node["lathe_axis"]), np.asarray(node["lathe_u"])
                explicit = np.array((np.cross(up, normal), up, normal))
            else:
                explicit = np.asarray(node.get("box_axes", np.eye(3)))
            _, origin, size = faces.get(owner, (explicit, origin, node["body_half_extent_m"]))
            faces[owner] = explicit, origin, size
        elif node.get("hull") == "front-panel":
            origin = np.asarray(node.get("face_center_m",origin))
            if "loft_normal" in node:
                right, normal = np.asarray(node["loft_u"]), np.asarray(node["loft_normal"])
                axes = np.array((right, np.cross(normal, right), normal))
            else:
                axes = np.asarray(node.get("box_axes", np.eye(3)))
            faces.setdefault(owner, (axes, origin, node.get("loft_half_m", node["body_half_extent_m"])))
    controls = {owner:[] for owner in faces}
    for node in nodes:
        role = _panel_role(node)
        if not role or node["identity"] not in meshes:
            continue
        identity = node["identity"]
        owner = identity.rpartition("/")[0]
        # A control that is not on its machine's panel says so, and faces the way its own box does.
        face = None if node.get("own_face") else faces.get(owner)
        if face:
            axes, origin, half = face
        else:
            axes = np.asarray(node.get("box_axes", np.eye(3)))
            origin, half = node["reference_position"], node["body_half_extent_m"]
        rear = bool(face and np.dot(np.asarray(node["reference_position"])-origin, axes[2]) < -.115)
        if rear:
            axes = axes * np.array([[-1], [1], [-1]])
        right, up, normal = axes
        points = meshes[identity] @ axes.T
        low, high = points.min(axis=0), points.max(axis=0)
        corners = np.array([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1])
                            for z in (low[2], high[2])]) @ axes
        control = control_region(node, corners.tolist())
        control.update(center=(((low+high)*.5 + [0, 0, (high[2]-low[2])*.5]) @ axes).tolist(),
                       right=right.tolist(), up=up.tolist(), normal=normal.tolist(),
                       half=((high-low)*.5)[:2].tolist(), drag=node["part_role"] != "control-button",
                       rear=rear, face_center=np.asarray(origin).tolist(), face_half=list(half[:2]))
        control["role"] = role
        if role == "media":
            control.update(node["media"])
        if role == "control":
            # Momentary and older mechanical controls may identify the actuation
            # by the part itself, with no separate settings column.
            control["setting"] = node.get("setting") or node.get("law_column") or identity.rsplit("/",1)[-1]
        control["interaction"] = machine_region_interaction(control,owner)
        for key in ("map_control", "blueprint_control", "light_control", "geometry_control", "phong_control",
                    "hdr_control", "clock_control", "divider_control", "joystick_control", "game_control",
                    "photo_rack_control", "creature_view_control", "ups_control"):
            if key in node:
                control.update(machine=key.removesuffix("_control"), action=node[key])
        if node.get("power_switch"):
            # A rear rocker is on its machine's power board (the latch's switch): its action is the position it
            # starts in, "on" or "off".
            control.update(machine="power", action=str(node.get("control_position", "ON")).lower())
        if binding := board_controls.get(identity):
            control.update(machine=binding["firmware"],action=binding["pin"],board_control=binding)
        if unit := lamps.get(identity):
            control.update(machine="studio_lights", action=unit)
        if owner == "photo_studio/photo_rack/dimmer" and (unit := fresnel_faders.get(node.get("law_column"))):
            control.update(machine="studio_lights", action=unit)
        if action := node.get("photo_desk_control"):
            # wired to its card like the rest, and named for the desk, whose row takes its orders
            control.update(machine="photo_desk", action=action)
        if pointer := node.get("control_pointer"):
            control["pointer"] = f"{owner}/{pointer}"
        controls.setdefault(owner, []).append(control)
    return controls


def rack_inspection(rack, nodes, faceplates, bindings, orphaned):
    """Describe incomplete assemblies from the placed geometry and PCB declarations."""
    prefix = rack + "/"
    regions = {region["id"] for owner, regions in faceplates.items() if owner.startswith(prefix)
               for region in regions}
    findings = []
    for node in nodes:
        identity = node["identity"]
        if not identity.startswith(prefix):
            continue
        owner, _, part = identity[len(prefix):].rpartition("/")
        role = node.get("part_role")
        if role in CONTROL_ROLES | {"control-dip", "control-trimmer"} and not node.get("power_switch"):
            issues = []
            if identity not in bindings:
                issues.append("No PCB contact declared")
            if identity not in regions:
                issues.append("No 3D hit region")
            if issues:
                findings.append({"owner": owner, "part": node.get("control_label") or part,
                                 "issue": " / ".join(issues)})
        # The rack's wired mains strip and copper bus also carry circuit laws.
        elif role == "circuit-board" and node.get("law") and not node.get("pcb_machine") and (
            node["law"]["module"] not in ("power_strip_law", "ground_law")
        ):
            findings.append({"owner": owner, "part": part, "issue": "PCB design missing"})
    for contact in orphaned:
        if contact["placement"].startswith(prefix):
            owner = contact["placement"][len(prefix):].rsplit("/",1)[0]
            findings.append({"owner": owner, "part": f"{contact['chip']}.{contact['pin']}",
                             "issue": "PCB contact has no panel part"})
    return sorted(findings, key=lambda row: (row["owner"],row["part"],row["issue"]))


def ring_findings(owner, by_name):
    """What a racked machine still lacks to be on its rack's IBM ring (token_ring_parts, crt_bench.stack_chain): the
    rack's stack enters and leaves each machine through its stack card, a PCB behind a cover cut on its left side with
    two IBM Data Connectors in its case, and every board header inside it carries the ring: an address circuit (its
    row's hardware address) and the data lines through it. A machine not converted yet still runs; it is faulted."""
    prefix = owner + "/"
    mine = [node for name, node in by_name.items() if name.startswith(prefix)]
    findings = []
    stack_cards = [node["pcb_machine"] for node in mine if node.get("stack_card") and node.get("pcb_machine")]
    if not stack_cards:
        findings.append({"part": "stack card", "issue": "Ring: no stack card PCB"})
    elif (any(node.get("fabricated") for node in mine)
          and not any(board.get("chips") and "traces" in board for card in stack_cards for board in card.get("boards", ()))):
        findings.append({"part": "stack card", "issue": "Ring: stack card has no circuit declaration"})
    ports = {node.get("stack_port") for node in mine if node.get("part_role") == "ibm-data-connector"}
    if not {"in", "out"} <= ports:
        findings.append({"part": "stack ports", "issue": "Ring: no IBM Data Connectors in its case"})
    if not any(node.get("stack_cut") for node in mine):
        findings.append({"part": "case", "issue": "Ring: no cover cut for the stack ports"})
    for node in mine:
        for board in (node.get("pcb_machine") or {}).get("boards", ()):
            header = board.get("ring_header") or {}
            if not (header.get("address") and header.get("data")):
                findings.append({"part": board.get("name") or node["identity"].rpartition("/")[2],
                                 "issue": "Ring: its header has no address and data circuit"})
    return findings


#: A chip's source names what it becomes: a catalogue row (`file_write`, `nodus.studio.geometry.camera`) or a law or
#: Python module's entry (`timing_card:equations`). Free text describing a circuit names nothing.
CHIP_SOURCE = re.compile(r"[A-Za-z0-9_.\-]+(:[A-Za-z0-9_.]+)?")


def standard_findings(owner, mine, chips):
    """What a machine lacks of the standard machine description (2026-12-19): every board powered through a power
    board, a BIOS chip, a timing card, every panel control on a servo, and every chip naming the row or law it
    becomes. A machine short of it is faulted, like a machine short of its ring."""
    findings = []
    if not any(node["identity"].endswith(".power_board") for node in mine):
        findings.append({"part": "power board", "issue": "Standard: no power board"})
    if not any(kind == "bios" for kind, _ in chips):
        findings.append({"part": "BIOS", "issue": "Standard: no BIOS chip"})
    if not any(source == "timing_card:equations" for _, source in chips):
        findings.append({"part": "timing card", "issue": "Standard: no timing card"})
    from automation import CONTROL_ROLES as SERVOED

    servoed = {node["identity"].rpartition(".servo_")[0] for node in mine if node.get("automation_channel") is not None}
    for node in mine:
        if node.get("part_role") in SERVOED and node["identity"] not in servoed and not node.get("power_switch"):
            findings.append({"part": node.get("control_label") or node["identity"].rpartition("/")[2],
                             "issue": "Standard: control has no servo"})
    for kind, source in sorted(chips):
        if not CHIP_SOURCE.fullmatch(source):
            findings.append({"part": f"{kind} chip", "issue": f"Standard: source names no row or law: {source[:60]}"})
    return findings


def machine_health(nodes, faceplates, bindings, orphaned):
    """Every machine with a board: its parts, the firmware its chips run, and what its assembly is missing.

    A machine is the rack unit holding the board (the scope of its front panel) or, outside a rack, the board's dotted
    parent in its scope: garden.pond.float.switch belongs to garden.pond.float, with every part named under it. Its
    findings are the rack inspection's, plus unrouted connections on its boards. The packager adds the firmware fault
    from the sources listed here and tints a faulted machine red."""
    by_name = {node["identity"]: node for node in nodes}
    fronts = {name.rpartition("/")[0] for name, node in by_name.items()
              if node.get("hull") == "front-panel" and "origin_m" in node.get("rack", {})}
    regions = {region["id"] for regions in faceplates.values() for region in regions}

    def rack_unit(name):
        owner = name.rpartition("/")[0]
        while owner and owner not in fronts:
            owner = owner.rpartition("/")[0]
        return owner

    machines = {}
    devices = {}   # outside a rack: scope -> the dotted names of its machines
    for name, node in by_name.items():
        design = node.get("pcb_machine")
        if not design and not (node.get("part_role") == "circuit-board" and node.get("law") and
                               node["law"]["module"] not in ("power_strip_law", "ground_law")):
            continue
        owner = rack_unit(name)
        if not owner:
            scope, _, part = name.rpartition("/")
            device = part.rpartition(".")[0] or part
            devices.setdefault(scope, set()).add(device)
            owner = f"{scope}/{device}" if scope else device
        machine = machines.setdefault(owner, {"firmware": set(), "chips": set(), "findings": [], "parts": []})
        for board in (design or {}).get("boards", ()):
            for chip in board.get("chips", ()):
                if chip.get("source"):
                    machine["chips"].add((chip.get("kind", ""), chip["source"]))
                if chip.get("kind") == "nodus" and chip.get("source"):
                    machine["firmware"].add(chip["source"])
    def machine_of(name):
        if owner := rack_unit(name):
            return owner
        scope = name
        while scope:
            scope, _, part = scope.rpartition("/")
            for device in devices.get(scope, ()):
                if part == device or part.startswith(device + "."):
                    return f"{scope}/{device}" if scope else device
        return None

    for name, node in by_name.items():
        machine = machines.get(machine_of(name))
        if machine is None:
            continue
        machine["parts"].append(name)
        part = name.rpartition("/")[2]
        role = node.get("part_role")
        if role in CONTROL_ROLES | {"control-dip", "control-trimmer"} and not node.get("power_switch"):
            issues = [issue for issue, missing in (("No PCB contact declared", name not in bindings),
                                                   ("No 3D hit region", name not in regions)) if missing]
            if issues:
                machine["findings"].append({"part": node.get("control_label") or part, "issue": " / ".join(issues)})
        elif role == "circuit-board" and node.get("law") and not node.get("pcb_machine") and (
            node["law"]["module"] not in ("power_strip_law", "ground_law")
        ):
            machine["findings"].append({"part": part, "issue": "PCB design missing"})
        if node.get("unrouted"):
            machine["findings"].append({"part": part, "issue": f"{node['unrouted']} connections unrouted"})
    for contact in orphaned:
        if (machine := machines.get(machine_of(contact["placement"]))) is not None:
            machine["findings"].append({"part": f"{contact['chip']}.{contact['pin']}",
                                        "issue": "PCB contact has no panel part"})
    for owner, machine in machines.items():
        if owner in fronts:
            machine["findings"] += ring_findings(owner, by_name)
        machine["findings"] += standard_findings(owner, [by_name[name] for name in machine["parts"]], machine["chips"])
    return [{"machine": owner, "firmware": sorted(machine["firmware"]), "chips": sorted(machine["chips"]),
             "parts": sorted(machine["parts"]),
             "findings": sorted(machine["findings"], key=lambda row: (row["part"], row["issue"]))}
            for owner, machine in sorted(machines.items())]


def fabricated_boards(nodes, health, installed):
    """Record the Fabricator workpieces and the inspection status of their assemblies."""
    workpieces = {node["identity"]: node for node in nodes if node.get("fabricated")}
    inspected = {part: not machine["findings"] for machine in health for part in machine["parts"]}
    if missing := workpieces.keys() - (inspected.keys() & installed.keys()):
        raise ValueError(f"Fabricated boards missing from the rendered assembly or inspection: {sorted(missing)}")
    return {installed[identity]: {"key": node["fab_revision"], "soldered": node["pcb"]["soldered"],
                                 "inspection_passed": inspected[identity]}
            for identity, node in workpieces.items()}


def _printed_geometry(pool, node):
    from print_labels import ink_triangles

    mark = node["print"]
    key = ("print",mark["text"],*mark["half"])
    if key not in pool.recipes:
        vertices = ink_triangles(mark)
        if not len(vertices):
            return None
        pool.recipes[key] = pool.intern(vertices,np.broadcast_to([0.,0.,1.],vertices.shape))
    return pool.recipes[key]

def _studio_mesh_detail(pool, node, part):
    standard = part.geometry
    if node.get("print"):
        standard = _printed_geometry(pool,node) or standard
    detail = high_detail_solid(pool,node,part)
    if standard is part.geometry and node.get("shape") == "lathe" and node.get("lathe_lobes"):
        smooth = {**node,"lathe_lobes":None,"lathe_segments":max(6,int(node.get("lathe_segments",48))//2)}
        standard = pool.node(smooth,part.thermal_group,part.name,part.declared_material).geometry
        detail = part.geometry
    return standard,detail


def panel_pcb_geometry(board):
    """The fitted board's Studio surfaces in instrument coordinates."""
    from light_table_parts import _machine

    machine = _machine(board.identity,board.identity,"")
    machine.parts.extend(board.parts)
    return mounted_surfaces(machine.build_graph())


def mounted_surfaces(graph):
    nodes = {"node_"+node["identity"].replace("/","_").replace(".","_"):node for node in graph["nodes"]}
    pool = _GeometryPool()
    materials = {}
    for part in build_engine_mesh_instances(graph):
        node = nodes[part.name]
        name = entry(node["material"])["studio"]
        low,high = _studio_mesh_detail(pool,node,part)
        variants = materials.setdefault(name,([],[]))
        for parts,(vertices,normals) in zip(variants,(low,high or low),strict=True):
            parts.append((vertices @ part.frame + part.translation,normals @ part.frame))
    return {name:tuple(tuple(np.concatenate(columns) for columns in zip(*parts,strict=True))
                       for parts in variants) for name,variants in materials.items()}


def cable_grip(node):
    normal = node.get("direction",node.get("drum_axis"))
    if normal is None:
        return None
    connection = node.get("service_connector","signal")
    radius = {"lc-plug":.008,"rj45-plug":.013}.get(connection,.025)
    center = np.asarray(node.get("service_point_m",node["reference_position"]))
    if "service_point_m" not in node and node.get("shape") is None and (half := node.get("body_half_extent_m")):
        axes = np.asarray(node.get("box_axes",np.eye(3)))
        center = center+np.asarray(normal)*(np.abs(axes@normal)@half+.002)
    return {"position":center.tolist(),"normal":normal,"radius":radius}


def _inventory_parts(nodes):
    """Service targets from the rack mounts, fasteners and seated cable ends."""
    from fasteners import hex_washer_flats
    parts = []
    groups, fronts, cables = {}, {}, {}
    for name,node in nodes.items():
        owner = name.rpartition("/")[0]
        groups.setdefault(owner,[]).append(name)
        if cable := node.get("service_cable"):
            cables.setdefault((owner,cable),[]).append(name)
        if node.get("hull") == "front-panel" and "origin_m" in node.get("rack", {}):
            fronts[owner] = node
    rack_release = {owner: [] for owner in fronts}
    cover_fasteners = {owner: [] for owner in fronts}
    rack_contacts, rack_members = {}, {owner: [] for owner in fronts}
    for scope,keys in groups.items():
        owner = scope
        while owner and owner not in fronts:
            owner = owner.rpartition("/")[0]
        if owner in fronts:
            rack_members[owner].extend(keys)
            for key in keys:
                rack_contacts[key] = owner
                rack_contacts.update((port["identity"],owner) for port in nodes[key].get("ports", ()))
    serviced_leads, rear_routes = {}, {}
    for name, node in nodes.items():
        scope = name.rpartition("/")[0]
        owner = rack_contacts.get(name)
        if socket := node.get("exposed_chip_socket"):
            chip=f"{scope}/{socket['chip']}"
            body=nodes[chip]
            normal=np.asarray(body["box_axes"][2])
            grip=np.asarray(body["reference_position"])+normal*(body["body_half_extent_m"][2]+.014)
            parts.append({"part":name,"label":socket["label"],"tool":False,"requires_tool":False,
                          "chip_board":f"{scope}/{socket['board']}","machine_owner":scope,
                          "members":[key for key in groups[scope] if key==chip or key.startswith(chip+".")],
                          "position":grip.tolist(),"normal":normal.tolist(),"radius":.045})
            continue
        service = node.get("service_fastener")
        if owner in fronts and node.get("hull") in {"wrapper-screw", "shell-screw"}:
            service = "cover"
        if harness := node.get("rear_harness"):
            variants = rear_routes.setdefault(harness["lead"],{})
            variant = variants.setdefault(scope,{"plates":harness["plates"],"revised":harness["revised"],
                                               "members":[],"grips":[],"model":scope})
            variant["members"].append(name)
            if harness["grip"] and (grip := cable_grip(node)):
                variant["grips"].append(grip)
        elif slot := node.get("nn_slot") or node.get("nn_card"):
            seat = "nn_slot" in node
            card = nodes[name.replace(".seat_",".card_")] if seat else node
            at = node["reference_position"]
            item = {"part":name,"label":node["nn_label"],"tool":False,"requires_tool":False,
                    "members":[key for key in groups[scope] if key==name or key.startswith(name+".")],
                    "position":at,"normal":[0,0,0],"radius":.039,"override_interface":"nn."+slot}
            if seat:
                item["override_socket"]={"card_offset_m":(np.asarray(at)-card["reference_position"]
                                                           +.005*np.asarray(node["box_axes"][2])).tolist()}
            else:
                item.update(override_card=True, fabrication_key=node["nn_revision"])
            parts.append(item)
        elif socket := node.get("override_socket"):
            parts.append({"part":name,"label":socket.get("label","Fabric card socket"),"tool":False,"requires_tool":False,
                          "members":[name],"position":socket["center_m"],"normal":[0,0,-1],"radius":.067,
                          "override_socket":socket,"override_interface":socket["interface"]})
        elif card := node.get("override_card"):
            parts.append({"part":name,"label":card.get("label","Spring fabric card"),"tool":False,"requires_tool":False,
                          "members":[key for key in groups[scope] if key==name or key.startswith(name+".")],
                          "position":node["reference_position"],"normal":[0,0,-1],"radius":.050,
                          "fabrication_key":card["revision"],"override_interface":card["interface"],
                          "override_card":True})
        elif node.get("freight_lift_key"):
            center = np.asarray(node["reference_position"])
            members=[key for key in groups[scope] if key==name or key.startswith(name+".")]
            low = np.min([np.asarray(nodes[key]["reference_position"])-nodes[key]["body_half_extent_m"]
                          for key in members],axis=0)
            high = np.max([np.asarray(nodes[key]["reference_position"])+nodes[key]["body_half_extent_m"]
                           for key in members],axis=0)
            parts.append({"part":name,"label":"Freight lift key","tool":False,"requires_tool":False,
                          "members":members,"position":center.tolist(),"normal":[0,0,0],"radius":.095,
                          "portable_bounds":[low.tolist(),high.tolist()]})
        elif node.get("handheld_camera"):
            parts.append({"part": name, "label": "Spectral camera", "tool": True, "requires_tool": False,
                          "members": groups[scope], "position": node["reference_position"],
                          "normal": [0, 0, 0], "radius": .12, "handheld_camera": True})
        elif label := node.get("portable_label"):
            rest, = (port["position"] for key in groups[scope] for port in nodes[key].get("ports", ())
                     if port["port_role"] == "portable-rest")
            wall=next((port["direction"] for key in groups[scope] for port in nodes[key].get("ports", ())
                       if port["port_role"]=="portable-wall"),None)
            extent = [(np.asarray(nodes[key]["reference_position"]),
                       np.asarray(nodes[key]["body_half_extent_m"]) @ np.abs(nodes[key].get("box_axes",np.eye(3))))
                      for key in groups[scope] if "body_half_extent_m" in nodes[key]]
            lower = np.min([center-half for center,half in extent],axis=0)
            upper = np.max([center+half for center,half in extent],axis=0)
            parts.append({"part":name,"label":label,"tool":False,"requires_tool":False,"workpiece":True,
                          "members":groups[scope],"position":node["reference_position"],"normal":[0,0,0],
                          "rest_origin":rest,"radius":.16,"portable_bounds":[lower.tolist(),upper.tolist()],
                          "interaction_tool":node.get("interaction_tool",""),
                          **({"game_item":node["game_item"]} if node.get("game_item") else {}),
                          **({"portable_wall":wall} if wall is not None else {})})
        elif node.get("tool_drive") == "phillips" and node.get("pickable"):
            group = name.rpartition("/")[0] + "/"
            parts.append({"part": name, "label": "Phillips driver", "tool": True,
                          "members": [key for key in nodes if key.startswith(group)],
                          "position": node["reference_position"], "normal": [0, 0, 0], "radius": .036})
        elif service and (node.get("fastener", {}).get("drive") == "phillips" or
                          (service == "cover" and node.get("tool_drive") == "hex-washer"
                           and node.get("fastener", {}).get("head") == "hex-washer"
                           and node["fastener"]["drive"] is None
                           and node.get("across_flats_m") == hex_washer_flats(node["fastener"]["thread"]))):
            axis = np.asarray(node["drum_axis"])
            head = np.asarray(node["reference_position"]) + axis*node["drum_length_m"]*.5
            part = {"part": name, "label": f"{service.title()} screw", "tool": False,
                          "requires_tool": True,
                          "members": [name, *(key for key in nodes if key.startswith(name + "."))],
                          "position": head.tolist(), "normal": node["drum_axis"],
                          "radius": max(.012, node["drum_radius_m"])}
            if node["fastener"]["head"] == "hex-washer" and node["fastener"]["drive"] is None:
                part.update(label=node["control_label"], tool_drive=node["tool_drive"],
                            across_flats_m=node["across_flats_m"])
            if service == "cover" and owner in cover_fasteners:
                cover_fasteners[owner].append(part)
            else:
                parts.append(part)
            if service == "rack" and owner in rack_release:
                rack_release[owner].append(name)
        elif contact := node.get("connected_to"):
            rack = scope.rpartition("/")[0]
            target = rack_contacts.get(contact) or rack_contacts.get(f"{rack}/{contact}")
            connection = node.get("service_connector", "signal")
            grip = cable_grip(node)
            if grip is None:
                continue
            cable = node.get("service_cable")
            lead = f"{scope}/{cable}" if cable else scope
            record = serviced_leads.get(lead)
            if record is None:
                members = cables[scope,cable] if cable else groups[scope]
                record = {"part": name, "label": {"power": "Power cord", "power-outlet": "Power cord",
                              "earth": "Earth strap",
                              "rj45-plug": "Ethernet cable", "lc-plug": "Optical fiber",
                              "db25-plug":"DB-25 harness","dvi-plug": "DVI-D cable"}.get(connection,"Signal lead"),
                          "tool": False, "requires_tool": connection == "earth", "lead": True,
                          "members": members, "grips": [], "targets": set(), **grip}
                serviced_leads[lead] = record
            else:
                record["grips"].append(grip)
            if target:
                record["targets"].add(target)
                if connection == "power":
                    record["power_target"] = target

    for lead,record in serviced_leads.items():
        for target in record["targets"]:
            rack_release[target].append(record["part"])
        if record.pop("targets"):
            if routes := rear_routes.get(lead):
                record["harness_variants"] = list(routes.values())
            parts.append(record)

    for owner, prerequisites in sorted(rack_release.items()):
        members = rack_members[owner]
        front = fronts[owner]
        pan = next((nodes[key] for key in members if nodes[key].get("hull") == "bottom-pan"), None)
        center = np.asarray(front["reference_position"])
        normal = np.asarray(front["loft_normal"])
        if pan:
            origin = np.asarray(pan["reference_position"])
            origin[1] -= pan["body_half_extent_m"][1]
        else:
            # A feed-through panel has no bottom pan. Its installed rail seat
            # is the bottom of the complete face, even if the face has openings.
            if seat := front.get("face_center_m"):
                center = np.asarray(seat)
            origin = center - np.asarray([0.,front["loft_half_m"][1],0.])
        parts.append({"part": front["identity"], "label": front["rack"].get(
                          "label", owner.rsplit("/",1)[-1].replace("_"," ").replace("-"," ").title()), "tool": False,
                      "requires_tool": False, "chassis": True, "members": members,
                      "release": sorted(set(prerequisites)), "rest_origin": origin.tolist(),
                      "position": (center+normal*.012).tolist(), "normal": normal.tolist(),
                      "target_half": front["loft_half_m"], "radius": .16,
                      "output_bin": bool(front.get("fabricator_output")),
                      "open_schedule":owner if front.get("caseless") else ""})
        cover_nodes = [key for key in members
                       if nodes[key].get("hull") in COVER_HULLS
                       and nodes[key].get("hull") not in {"wrapper-screw","shell-screw"}]
        wrapper = next((nodes[key] for key in cover_nodes if nodes[key].get("hull") == "wrapper"), None)
        if wrapper is None:
            continue
        fasteners = cover_fasteners[owner]
        for screw in fasteners:
            screw["bench_parent"] = front["identity"]
        parts.extend(fasteners)
        cover_names = set(cover_nodes)
        cover_names.update(key for key in members if any(key.startswith(part + ".") for part in cover_nodes))
        normal = np.asarray(wrapper["sheet_v"])
        height = max(y for _,y in wrapper["sheet_path_m"])
        top = np.asarray(wrapper["reference_position"]) + normal*(height+.010)
        parts.append({"part": wrapper["identity"], "label": "Case cover", "tool": False,
                      "requires_tool": False, "bench_parent": front["identity"], "cover": True,
                      "members": sorted(cover_names), "release": [screw["part"] for screw in fasteners],
                      "position": top.tolist(), "normal": normal.tolist(), "radius": .08})
        for key in members:
            board = nodes[key]
            if socket := board.get("service_chip_socket"):
                scope = key.rpartition("/")[0]
                chip = f"{scope}/{socket['chip']}"
                body = nodes[chip]
                normal = np.asarray(body["box_axes"][2])
                grip = np.asarray(body["reference_position"]) + normal*(body["body_half_extent_m"][2]+.009)
                parts.append({"part":key,"label":socket.get("label","Dimmer firmware socket"),"tool":False,"requires_tool":False,
                              "bench_parent":front["identity"],"panel_cover":wrapper["identity"],
                              "chip_board":f"{scope}/{socket['board']}","machine_owner":owner,
                              "members":[name for name in members if name == chip or name.startswith(chip+".")],
                              "position":grip.tolist(),"normal":normal.tolist(),"radius":.024})
            role = board.get("part_role")
            if role not in {"panel-board", "back-board"} or not board.get("fabrication_key") or board.get("unrouted"):
                continue
            rear = role == "back-board"
            seat = np.asarray(board["reference_position"])+[0,board["body_half_extent_m"][1]+.012,0]
            parts.append({"part":key,"label":"Rear PCB" if rear else "Front PCB","tool":False,"requires_tool":False,
                          "bench_parent":front["identity"],"panel_cover":wrapper["identity"],
                          "fabrication_key":board["fabrication_key"],"machine_owner":owner,"rear_board":rear,
                          "members":[name for name in members if name == key or name.startswith(key+".")],
                          "position":seat.tolist(),"normal":[0,1,0],"radius":.045})
    return parts


def _garden_play(nodes, walk, inventory, edges):
    from garden_services import SOIL_PROFILES, irrigation_page_contract

    face = nodes.get("garden_shed/programmer/sprinkler-programmer.face")
    if face is None:
        return None
    shovel, = (item for item in inventory if item["part"].startswith("garden_shed/shovel/"))
    front, = (link for link in walk["connections"] if link["id"] == "garden_shed_front")
    x, y, z = front["threshold_m"]
    slots = sorted(
        ({"number": node["irrigation_card_slot"], "part": name, "installed": node["irrigation_installed"]}
         for name, node in nodes.items() if "irrigation_card_slot" in node), key=lambda slot: slot["number"])
    terrain = {name: node["irrigation_zone"] for name, node in nodes.items() if "irrigation_zone" in node}
    heads = {node["garden_bed"]:node["identity"] for node in nodes.values() if node.get("garden_bed")}
    regions = {number: {"identity": f"garden/bed/{number}",
                        "tiles": [tile for tile,zone in terrain.items() if zone==number],
                        "sprinkler":heads[number],
                        "nozzle_l_s_at_100_kpa": .044+.004*((number-1)%5)}
               for number in sorted(set(terrain.values()))}
    barrow, = (node for node in nodes.values() if node.get("garden_control")=="soil")
    load, = (node for node in nodes.values() if node.get("garden_load"))
    meter, = (node for node in nodes.values() if node.get("garden_control")=="water-meter")
    pipe, = (edge for edge in edges if edge["b"]==meter["identity"] and edge.get("fluid")=="water")
    return {
        "programmer": face["reference_position"],
        "shovel": shovel,
        "slots": slots,
        "terrain": terrain, "regions": regions,
        "water_meter": irrigation_page_contract(meter, pipe, [row["identity"] for row in regions.values()]),
        "wheelbarrow": {"part":barrow["identity"],"position":barrow["reference_position"],
                        "slots":barrow["card_slots"],"capacity_l":barrow["capacity_l"],"initial_l":barrow["initial_l"],
                        "load":load["identity"],"load_base_y":load["reference_position"][1],
                        "boards":{node["soil_profile_slot"]:name for name,node in nodes.items()
                                  if "soil_profile_slot" in node},
                        "profiles":SOIL_PROFILES,"regions":[row["identity"] for row in regions.values()]},
        "visit": {"eye": [x, y+1.65, z+.86], "heading": [0, 0, -1]},
    }


def _rated_sun_sine():
    from building_parts import HOUSE_SUN
    direction = np.asarray(HOUSE_SUN["direction"], dtype=float)
    return float(-direction[1] / np.linalg.norm(direction))


def _property_services(nodes, bays):
    from garden_services import WEATHER_CARDS, generator_control

    result = {}
    if roof := next((node for node in nodes.values() if node.get("garden_control")=="weather"),None):
        result["weather"] = {
            "part":roof["identity"],"position":roof["reference_position"],"slots":roof["card_slots"],
            "boards":{node["weather_socket"]:node["identity"] for node in nodes.values()
                      if node.get("weather_socket")},
            "region":"property/sky","cards":WEATHER_CARDS,
            # The heavens over the property: its place on Earth (the weather vane's settings; these starting values
            # stand until the vane is set) and the sine of the sun elevation the solar array was rated under.
            "heavens": {"heading_deg": 0., "latitude_deg": 40., "longitude_deg": -75.,
                        "rated_sun_sine": _rated_sun_sine(),
                        "vane_face": next((node["vane_face"] for node in nodes.values() if node.get("weather_vane")),
                                          None),
                        # the cross and arrow turn about the mast with the heading, built at vane_heading_deg
                        "vane": next(({"pivot": node["vane_pivot"], "heading_deg": node["vane_heading_deg"],
                                       "members": [n["identity"] for n in nodes.values() if n.get("vane_member")]}
                                      for node in nodes.values() if node.get("weather_vane")), None)},
            "access": {
                "bottom":roof["climb_target"],"from":roof["climb_from"],"to":roof["climb_to"],
                "top":[roof["climb_target"][0],roof["climb_to"][1]-.78,roof["climb_target"][2]],
            },
        }
    if switch := next((node for node in nodes.values() if node.get("control_role")=="gen_mode"),None):
        result["generator"] = generator_control(switch)
        if bay := next((node for node in bays if node["identity"].endswith("/generator.engine")), None):
            result["generator"]["bake"] = bay["identity"]
            result["generator"]["engine"] = bay["engine_bay"]["engine"]
            result["generator"]["shaft_at"] = bay["reference_position"]
            result["generator"]["crank_axis"] = bay.get("box_axes",np.eye(3).tolist())[0]
            result["generator"]["flywheel"] = f"{bay['identity']}/flywheel"
    stations = [{**node["engine_shop_station"], "position": node["reference_position"]}
                for node in nodes.values() if node.get("engine_shop_station")]
    if stations:
        outputs = sorted((node for node in bays if node.get("engine_shop_output")),
                         key=lambda node: node["engine_shop_order"])
        recipes = [{"engine": bay["engine_bay"]["engine"], "label": bay["engine_shop_recipe"],
                    "output": bay["engine_shop_output"], "bay": bay["identity"]} for bay in outputs]
        result["engine_shop"] = {"stations": stations, "recipes": recipes}
    return result


def _workpiece_inventory(nodes):
    """Pickup targets and placed geometry for finished shop workpieces."""
    bins, pieces = [], []
    grouped = {}
    mailbox = next((part for part in nodes.values() if part.get("parts_mailbox")),None)
    for name,node in nodes.items():
        if node.get("office_mail"):
            # Keep the delivery inventory identity so existing parcels move with it.
            target = mailbox or node
            axis = 2 if mailbox else 1
            normal = np.asarray(target["box_axes"][axis])
            grip = np.asarray(target["reference_position"])+normal*(target["body_half_extent_m"][axis]+.01)
            bins.append({"part":name,"label":"Street mailbox" if mailbox else "Office parts mail",
                         "tool":False,"requires_tool":False,"output_bin":True,"members":[],
                         "position":grip.tolist(),"normal":normal.tolist(),"radius":.13})
        if label := node.get("output_pickup"):
            normal = np.asarray(node["box_axes"][2])
            front = np.asarray(node["reference_position"]) + normal*(node["body_half_extent_m"][2]+.01)
            rise = .018 if node.get("stock_location") == "drawer:PRINTED" else .065
            bins.append({"part":name,"label":label,"tool":False,"requires_tool":False,"output_bin":True,
                         "members":[],"position":(front+[0,rise,0]).tolist(),"normal":normal.tolist(),"radius":.14})
        if preset := node.get("print_preset"):
            owner,separator,_ = name.rpartition("/")
            scope = owner+separator
            grouped[name] = [name]
            pieces.append({"part":name,"label":node["print_label"],"tool":False,"requires_tool":False,
                           "output_item":True,"pickup_bin":scope+node["print_tray"],
                           "fabrication_key":node["print_revision"],
                           "output_producer":scope+"filament-printer.motion_board","output_recipe":preset,
                           "print_template":True,"position":node["reference_position"],"normal":[0,1,0],"radius":.025})
            if preset == "custom":
                pieces[-1]["sheet_mesh"] = {"part":name,"axes":node.get("box_axes",np.eye(3).tolist()),"capacity":49152}
        if target := node.get("programmer_target"):
            owner = name.rpartition("/")[0]
            socket = f"{owner}/{target['socket']}"
            normal = np.asarray(node["box_axes"][2])
            grip = (np.asarray(node["reference_position"]) + normal*.007).tolist()
            bins.append({"part":socket,"label":f"Programmer target {target['site']}","tool":False,
                         "requires_tool":False,"output_bin":True,"members":[],"position":grip,
                         "normal":normal.tolist(),"radius":.018,"programmer_socket":target["site"]})
            grouped[name] = [key for key,part in nodes.items() if key == name or key.startswith(name+".") or
                             (key.rpartition("/")[0] == owner and
                              part.get("programmer_result_mesh") == name.rsplit("/",1)[-1])]
            pieces.append({"part":name,"label":"Programmed row chip","tool":False,"requires_tool":False,
                           "output_item":True,"pickup_bin":socket,"fabrication_key":"",
                           "programmer_socket":target["site"],"position":grip,"normal":normal.tolist(),"radius":.018})
        if group := node.get("pickup_workpiece"):
            identity = name.rpartition("/")[0]
            grouped.setdefault(identity,[]).append(name)
            if label := node.get("pickup_label"):
                scope = identity.removesuffix(group)
                bin_key = scope+node["pickup_node"]
                tray = nodes[bin_key]
                origin = np.asarray(tray["reference_position"])+[0,tray["body_half_extent_m"][1],0]
                pieces.append({"part":identity,"label":label,"tool":False,"requires_tool":False,"workpiece":True,
                               "output_item":True,"pickup_bin":bin_key,
                               "fabrication_key":node.get("pickup_fabrication_key",""),
                               "output_producer":scope+node["pickup_producer"] if node.get("pickup_producer") else "",
                               "output_recipe":node.get("pickup_recipe", ""),
                               "rest_origin":origin.tolist(),"position":(origin+[0,node["pickup_height"]+.018,0]).tolist(),
                               "normal":[0,1,0],"radius":.12})
                if node.get("pickup_fragment") or node.get("sheet_mesh_capacity"):
                    corners = np.asarray(node["panel_corners_m"])
                    low,high = corners.min(axis=0),corners.max(axis=0)
                    centre = np.asarray(node["reference_position"])+.5*(low+high)
                    pieces[-1]["position"] = (centre+[0,node["pickup_height"]*.5,0]).tolist()
                    pieces[-1]["radius"] = min(.12,.5*float(np.linalg.norm(high-low)))
                if case_part := node.get("pickup_case_part"):
                    pieces[-1]["formed_wrapper"] = {"node":name,"case_part":case_part}
                if capacity := node.get("sheet_mesh_capacity"):
                    pieces[-1]["sheet_mesh"] = {
                        "capacity":capacity,
                        "axes":[node[f"sheet_mesh_{axis}"] for axis in "uvn"],
                        "part":name,
                    }
    for piece in pieces:
        piece["members"] = grouped[piece["part"]]
    return [*bins,*pieces]


def _cover_inventory(graph,nodes,inventory):
    """Give matching cases a mounted view of the exact folded output from the brake."""
    from light_table_scene import _placed

    covers = [part for part in inventory if part.get("cover")]
    axes = ("sheet_u","sheet_v","sheet_axis")
    dimensions = ("sheet_path_m","sheet_half_length_m","sheet_thickness_m")
    for output in inventory:
        if not (formed := output.get("formed_wrapper")):
            continue
        wrapper = nodes[formed["node"]]
        for seat in covers:
            if seat["part"].rsplit("/",1)[-1] != formed["case_part"]:
                continue
            stock = nodes[seat["part"]]
            if any(np.shape(wrapper[key]) != np.shape(stock[key]) or
                   not np.allclose(wrapper[key],stock[key],rtol=0.,atol=1e-8) for key in dimensions):
                continue
            rotation = np.column_stack([stock[key] for key in axes]) @ np.asarray([wrapper[key] for key in axes])
            offset = np.asarray(stock["reference_position"])-rotation @ wrapper["reference_position"]
            mounted = []
            for name in output["members"]:
                source = nodes[name]
                node = _placed({key:value for key,value in source.items() if not key.startswith("pickup_")},rotation,offset)
                node["identity"] = f"{seat['part']}/formed/{name.rsplit('/',1)[-1]}"
                node["placement"] = stock["placement"]
                node["reference_position"] = (rotation @ source["reference_position"]+offset).tolist()
                mounted.append(node)
            graph["nodes"].extend(mounted)
            seat["mount_variant"] = {"plate":output["part"],"key":output["fabrication_key"],
                                     "members":[node["identity"] for node in mounted]}


def _cover_booklets(graph,nodes,inventory):
    """Attach the service booklet to the underside of each removable wrapper."""
    from light_table_parts import _machine
    from print_labels import decal
    from rack_cabinet import _turned

    booklets = _machine("case-booklets", "Case booklets", "Table schedules taped inside removable covers.")
    for cover in inventory:
        if not cover.get("cover"):
            continue
        stock = nodes[cover["part"]]
        u,v,axis = (np.asarray(stock[key]) for key in ("sheet_u","sheet_v","sheet_axis"))
        top = np.asarray(stock["reference_position"]) + v*max(y for _,y in stock["sheet_path_m"])
        pivot = top-axis*stock["sheet_half_length_m"]
        center = top+axis*(stock["sheet_half_length_m"]*.32)-v*(stock["sheet_thickness_m"]+.0013)
        base = cover["part"]+".table-booklet"
        face = center-v*.0013
        half = (.055,.038,.0012)
        parts = [
            _turned(base,center,half,(u,axis,-v),material="white-enamel",mass_kg=.012),
            decal(base+".title","TABLE MODES",face+axis*.006,u,-v,.008,ink="pad-black"),
        ]
        for tag,sign in (("near",-1),("far",1)):
            parts.append(_turned(f"{base}.tape-{tag}",center+u*(sign*.049)-v*.0014,
                                 (.009,.031,.0002),(u,axis,-v),material="beige-wrinkle-paint",mass_kg=.001))
        booklets.parts.extend(parts)
        cover["booklet"] = {"machine":cover["bench_parent"].rpartition("/")[0],
                             "members":[part.identity for part in parts],"position":face.tolist(),
                             "pivot":pivot.tolist(),"right":u.tolist(),"up":axis.tolist(),
                             "normal":(-v).tolist(),"half":list(half[:2])}
    added = booklets.build_graph()["nodes"]
    for node in added:
        stock = nodes[node["identity"].split(".table-booklet",1)[0]]
        for key in ("placement","room_id"):
            if key in stock:
                node[key] = stock[key]
    graph["nodes"].extend(added)
    nodes.update((node["identity"],node) for node in added)


def _knob_inventory(graph,nodes,inventory):
    """Expose a shaft only where the installed PCB layout names that control."""
    from light_table_parts import _machine
    from panel_controls import DEFAULT_POT, POTS, knob_frame, pot_shaft
    from printed_parts import KNOB_SEAT_M, KNOB_SHAFT_DIAMETER, KNOB_SHAFT_KIND, PARTS

    profile = PARTS["knob"]
    chassis = {item["part"].rpartition("/")[0]:item for item in inventory if item.get("chassis")}
    boards = {}
    for item in inventory:
        if item.get("panel_cover") and not item.get("rear_board") and not item.get("plate_mount"):
            owner = item["machine_owner"]
            ribbons = [*nodes[item["part"]].get("ribbons",{}).values(), *item.get("revised_ribbons",{}).values()]
            for lines in ribbons:
                for line in lines:
                    if line.startswith("W_knob_"):
                        boards[owner,line.removeprefix("W_")] = item
    knobs = []
    shaft_machine = _machine("workbench-shafts","Serviceable potentiometer shafts","")
    for name,node in nodes.items():
        owner,_,fitting = name.rpartition("/")
        board = boards.get((owner,fitting.split(".",1)[-1]))
        if not board or node.get("part_role") != "control-knob" or node.get("shape") != "drum":
            continue
        if POTS.get(node.get("pot",DEFAULT_POT),())[:2] != (KNOB_SHAFT_DIAMETER,KNOB_SHAFT_KIND):
            continue
        height = float(node["drum_length_m"])
        if height != profile.height or abs(node["drum_radius_m"]-max(x for x,z in profile.outline)) > 1e-6:
            continue
        face,normal,along,pointer = knob_frame(graph,node)
        axis = -np.cross(normal,along)
        shaft = pot_shaft(name+".service_shaft",face,normal,axis,height,KNOB_SHAFT_DIAMETER,KNOB_SHAFT_KIND)
        shaft.attributes["in_view"] = True
        shaft_machine.parts.append(shaft)
        cap = name+".fitted_print"
        knobs.append({"part":name,"label":node.get("control_label",fitting)+" knob","tool":False,
                      "requires_tool":False,"bench_parent":chassis[owner]["part"],"members":[name],
                      "position":(face+normal*(height+.003)).tolist(),"normal":normal.tolist(),"radius":.012,
                      "knob_mount":{"board":board["part"],"plate":board.get("pcb_plate"),
                                    "shaft":shaft.identity,"print":cap,"pointer":pointer["identity"] if pointer else None,
                                    "requires_revised_plate":bool(node.get("panel_added_with")),
                                    "revision":profile.revision,"seat_depth":KNOB_SEAT_M,
                                    "mesh_frame":[axis.tolist(),normal.tolist(),np.cross(axis,normal).tolist()],
                                    "mesh_center":(face+normal*(KNOB_SEAT_M+profile.height*.5)).tolist()}})
    shafts = shaft_machine.build_graph()["nodes"]
    graph["nodes"].extend(shafts)
    nodes.update((node["identity"],node) for node in shafts)
    inventory.extend(knobs)
    return knobs


def _add_fabricator_outputs(parts, manifest):
    if manifest["schema"] != "machine-sim.fabricator-outputs.v1":
        raise ValueError("Unsupported Fabricator output manifest")
    identities = {part["part"] for part in parts}
    bins = {part["part"] for part in parts if part.get("output_bin") and part.get("chassis")}
    output_bin = manifest.get("pickup_bin") or (next(iter(bins)) if len(bins) == 1 else None)
    if output_bin not in bins:
        raise ValueError("The Fabricator output must identify its installed pickup bin")
    for item in manifest["items"]:
        identity,key = item["identity"],item["fabrication_key"]
        if (not identity.startswith("fabricator/output/") or identity in identities or
                len(key) != 64 or any(ch not in "0123456789abcdef" for ch in key)):
            raise ValueError(f"Invalid Fabricator output {identity!r}")
        identities.add(identity)
        parts.append({"part":identity,"label":item["name"],"tool":False,"requires_tool":False,
                      "output_item":True,"pickup_bin":output_bin,"fabrication_key":key,"members":[],
                      "position":[0,0,0],"normal":[0,0,0],"radius":.01})


def _add_revised_panel_seats(graph, nodes, inventory, draft, panel, mounted_boards):
    """Place the workpiece, its routed PCBs and fitting locations in the chassis frame."""
    from copy import deepcopy
    from light_table_parts import _machine
    from light_table_scene import Placement, compose
    from sheet_metal import rack_bracket_parts
    from sheet_metal_parts import panel_mesh_reservation
    from workbench import MOVABLE_FITTINGS, fitted_panel_boards

    rear = panel.slot == "rear"
    fitted = fitted_panel_boards(draft,rear=rear)
    blank = next((part for part in inventory if part.get("output_recipe") == panel.slot),None)
    if not fitted or blank is None:
        return
    face = "back" if rear else "front"
    side = panel.slot.title()
    panel_part = next(part for part in draft.machine.parts if part.identity == panel.workpiece.blank.pattern.part)
    board_parts = [board.identity for board in fitted]
    board_surfaces = {board.identity:panel_pcb_geometry(board) for board in fitted}
    board_mesh = _machine("replacement-boards",f"Replacement {side.lower()} PCBs","")
    board_mesh.parts = [part for board in fitted for part in board.parts]
    plate_mesh = _machine("replacement-plate",f"Replacement {side.lower()} plate","")
    plate_mesh.parts = deepcopy(list(panel.workpiece.parts))
    face_center = np.asarray(panel_part.position).copy()
    if not rear:
        rack = panel_part.attributes.get("rack")
        if not rack or not draft.patterns.rack_brackets:
            return
        face_center[:2] = rack["case_front_m"][:2]
        by_name = {part.identity:part for part in draft.machine.parts}
        fascias = [by_name[part.identity.removesuffix("_bevel")] for part in draft.machine.parts
                   if part.attributes.get("hull") == "control-bevel" and part.identity.removesuffix("_bevel") in by_name]
        if fascias:
            surface = max(part.position[2]+part.half_extent_m[2] for part in fascias)
            face_center[2] = surface-panel.workpiece.blank.pattern.thickness_m*.5
            for part in plate_mesh.parts:
                part.material = fascias[0].material
    for part in plate_mesh.parts:
        part.position = tuple(face_center)
        part.attributes.update(panel_mesh_reservation(part.attributes,np.eye(3)))
    if not rear:
        plate_mesh.parts.extend(rack_bracket_parts(panel_part,draft.patterns))

    owners = {}
    for pcb in inventory:
        if pcb.get("panel_cover") and pcb.get("rear_board") is rear:
            owners.setdefault(pcb["machine_owner"],[]).append(pcb)
    fitting_roles = {"control-scale","control-pointer","control-fader","fader-stem","fader-slot","fader-index"}
    for owner,boards in owners.items():
        named = {pcb["part"].rsplit("/",1)[-1]:pcb for pcb in boards}
        if named.keys() != set(board_parts):
            continue
        stock_id = f"{owner}/{panel_part.identity}"
        stock = nodes.get(stock_id)
        if stock is None or not np.allclose(stock["body_half_extent_m"],panel_part.half_extent_m,atol=1e-6):
            continue
        if rear:
            axes = np.asarray(stock.get("box_axes",np.eye(3))).T
        else:
            normal,right = np.asarray(stock["loft_normal"]),np.asarray(stock["loft_u"])
            axes = np.column_stack((right,np.cross(normal,right),normal))
        center = np.asarray(stock["reference_position"])
        at = center-axes@np.asarray(panel_part.position)
        normal = axes[:,2]*(-1 if rear else 1)
        plate_prefix, board_prefix = f"{owner}/cut-{panel.slot}", f"{owner}/routed-{panel.slot}"
        rendered = compose([Placement(plate_prefix,plate_mesh,tuple(at),axes),
                            Placement(board_prefix,board_mesh,tuple(at),axes)])
        graph["nodes"].extend(rendered["nodes"])
        rendered_names = [node["identity"] for node in rendered["nodes"]]
        fittings = []
        for fitting in draft.machine.parts:
            if fitting.part_role not in MOVABLE_FITTINGS:
                continue
            name = fitting.identity
            move = draft.moves_mm.get(name,(0.,0.))
            key = f"{owner}/{name}"
            if nodes.get(key,{}).get("panel_mount",{}).get("face") != face:
                continue
            attached = {key}
            if not rear:
                work = [key]
                while work:
                    current = work.pop()
                    for edge in graph["edges"]:
                        a,b = edge.get("a",""),edge.get("b","")
                        peer = b if a == current else a if b == current else ""
                        if (peer.startswith(owner+"/") and peer not in attached and
                                nodes.get(peer,{}).get("part_role") in fitting_roles):
                            attached.add(peer)
                            work.append(peer)
            members = [member for member in nodes if any(member == fitting or member.startswith(fitting+".")
                                                         for fitting in attached)]
            new_fitting = nodes[key].get("panel_added_with") == name
            if new_fitting:
                members.extend(member for member in nodes if member.startswith(owner+"/") and member not in members
                               and nodes[member].get("panel_added_with") == name)
            fittings.append({"name":name,"members":members,"offset":(axes@np.asarray([*move,0.])*.001).tolist(),
                             "requires_revised_plate":new_fitting})
        plate_id = stock_id
        members = [stock_id]
        grip = center+normal*(panel_part.half_extent_m[2]+.012)
        if not rear:
            plate_id = f"{owner}/front-faceplate"
            for part in fascias:
                members.extend(key for key in (f"{owner}/{part.identity}",f"{owner}/{part.identity}_bevel")
                               if key in nodes)
            # Grab the plate above the rack screws, away from the populated control row.
            grip = at+axes@face_center+normal*.010+axes[:,1]*.62*rack["case_front_m"][3]
        face_node = next(node for node in rendered["nodes"] if node["identity"].startswith(plate_prefix+"/") and
                         node.get("sheet_mesh_capacity"))
        inventory.append({"part":plate_id,"label":f"{side} faceplate","tool":False,"requires_tool":False,
                          "members":members,"bench_parent":boards[0]["bench_parent"],
                          "panel_cover":boards[0]["panel_cover"],"machine_owner":owner,"fabrication_key":"",
                          "plate_mount":True,"position":grip.tolist(),"normal":normal.tolist(),
                          "radius":.11 if rear else .035,"fittings":fittings,
                          "sheet_mesh":{"part":face_node["identity"],"capacity":face_node["sheet_mesh_capacity"],
                                        "axes":[face_node[f"sheet_mesh_{axis}"] for axis in "uvn"]},
                          "mount_variant":{"plate":blank["part"],"key":blank["fabrication_key"],
                              "members":[name for name in rendered_names if name.startswith(plate_prefix+"/")]}})
        for board in fitted:
            pcb = named[board.identity]
            model = f"{board_prefix}/{board.identity}"
            pcb["pcb_plate"] = plate_id
            pcb["revised_ribbons"] = board.parts[0].attributes.get("ribbons",{})
            pcb["mount_variant"] = {"plate":blank["part"],"key":board.revision,
                                    "members":[node for node in rendered_names
                                               if node == model or node.startswith(model+".")]}
            mounted_boards[model] = (pcb["mount_variant"]["members"],board_surfaces[board.identity],axes,at)


def export_property(destination, *, cable_paths=None, native_physics=False, fabricator_outputs=None,
                    programmer_nodus=None, programmer_turing=None, workbench_draft=None, plan=None, authoring_inputs=None,
                    existing_programmer_canvas=None, existing_tone_table=None, rack_photo_source=None,
                    rack_photos=False, assembler_station=False,
                    camera_media=False, cable_products=()):
    """Write one topology and instanced scene, retaining Machine Sim part identities."""
    destination=Path(destination)
    destination.mkdir(parents=True,exist_ok=True)
    from sheet_metal_parts import export_motion_boards, panel_cuts, read_panel_order
    from house_config import HousePlan
    from workbench import load_panel_draft, panel_draft, panel_editor
    from tone_generator_parts import tone_generator

    if workbench_draft is None:
        draft = panel_draft(tone_generator({}),k_factor=.4,return_radius_m=.0004)
        flat_cuts = tuple(panel_cuts(draft.patterns,draft.machine.label))
    else:
        from board_layout import fabrication_files, fabrication_key, write

        if workbench_draft.name == "draft.json" and (workbench_draft.parent / "sheet").is_dir():
            draft,flat_cuts = read_panel_order(workbench_draft.parent)
        else:
            label,draft = load_panel_draft(workbench_draft)
            flat_cuts = tuple(panel_cuts(draft.patterns,f"{label} draft"))
        board_dir = destination / "workbench"
        boards = {"front":draft.front_boards,"rear":(draft.rear_board,) if draft.rear_board else ()}
        for panel in flat_cuts:
            face_dir = board_dir / panel.slot
            face_dir.mkdir(parents=True,exist_ok=True)
            (face_dir / "panel.svg").write_text(panel.workpiece.blank.pattern.svg(),encoding="utf-8")
            for board in boards[panel.slot]:
                revision = fabrication_key(fabrication_files(board))
                write(board,face_dir/revision)
    plan = plan or HousePlan()
    graph=studio_house(cable_paths=cable_paths,sheet_panels=flat_cuts,rear_draft=draft,plan=plan,
                       assembler_station=assembler_station,camera_media=camera_media,
                       cable_products=cable_products).build_graph()
    from print_contrast import legible_inks

    legible_inks(graph["nodes"])
    from aquarium_parts import POND_SECTION_ID, append_aquarium_walk, install_pond_aquarium, pond_aquarium_survey

    aquarium_layout=None
    if any(node.get("part_role")=="pond-floor" for node in graph["nodes"]):
        aquarium_layout=pond_aquarium_survey(graph)
    if plan.pond_aquarium:
        aquarium_layout=install_pond_aquarium(graph,plan.pond_aquarium)
    walk=house_walk(graph)
    if plan.pond_aquarium:
        append_aquarium_walk(graph,walk,POND_SECTION_ID,approach_zone="east_courtyard")
    avatar=human_form().build_graph()
    poses={name for link in walk["connections"] if (door:=link.get("door"))
           for name in (door["part"],*door.get("members",()),*(n for panel in door.get("panels",()) for n in panel))}
    poses.update(node["identity"] for node in graph["nodes"]
                 if node.get("part_role") in {"pond-water","pond-jet","pond-float-ball","pond-floor"})
    poses.update(node["identity"] for node in graph["nodes"] if node.get("memory_bay") or node.get("ai_receiver"))
    poses.update(node["identity"] for node in graph["nodes"]
                 if node["identity"].startswith("freight_elevator/car/")
                 or node["identity"].endswith(("freight-elevator-doors.leaf_w", "freight-elevator-doors.leaf_e")))
    # Exposed ground keeps its identity so the runtime can subdivide just the hit surface.
    poses.update(node["identity"] for node in graph["nodes"]
                 if node.get("part_role") in {"yard-grade","yard-soil"})
    cabinet_doors = []
    nodes = {node["identity"]:node for node in graph["nodes"]}
    stack_data=None
    if aquarium_layout and (not plan.pond_aquarium or aquarium_layout["section"]["stack"]):
        from aquarium_parts import AquariumStack, AquariumSection
        from dataclasses import asdict
        spec=AquariumSection(radius_m=aquarium_layout["section"]["radius_m"],height_m=aquarium_layout["section"]["height_m"])
        stack=AquariumStack(radius=max(2.30,spec.radius_m+.45))
        stack_data={**asdict(stack),"grate":stack.grate,"collar":spec.collar_depth_m,"motion":{},"controls":{},"ports":{}}
        for node in nodes.values():
            if not node["identity"].startswith(POND_SECTION_ID+"/"):
                continue
            if tag:=node.get("aquarium_motion"):
                stack_data["motion"][tag]=node["identity"]
                poses.add(node["identity"])
            if tag:=node.get("displacer_action"):
                stack_data["controls"][tag]=node["reference_position"]
            if tag:=node.get("port_lid"):
                members=[n["identity"] for n in nodes.values() if n.get("port_member")==tag]
                hinge=next(n for n in nodes.values() if n.get("port_pivot")==tag)
                cabinet_doors.append({"name":node["identity"],"members":members,
                    "width_m":2*stack.aperture,"height_m":2*stack.aperture,"initial_deg":0.,"open_deg":92.,
                    "center":node["reference_position"],"axes":node["box_axes"],"hinge":hinge["reference_position"]})
                stack_data["ports"][tag]=node["identity"]
                poses.update(members)
    from house_wall_geometry import runtime_press, wall_controls
    press_controls = wall_controls(graph,plan)
    for control in press_controls:
        control["runtime"]=runtime_press(plan,control)
        poses.update((*control["members"],*control["slabs"],*control["terrain"]))
    from house_excavation import excavation_sites

    excavations=excavation_sites(press_controls,walk)
    antenna = next((node for node in nodes.values() if node.get("printer_wifi_antenna")),None)
    if antenna:
        poses.add(antenna["identity"])
    from construction_sheet import stock_inventory

    inventory_parts = _inventory_parts(nodes)+_workpiece_inventory(nodes)+stock_inventory(nodes)
    garden = _garden_play(nodes, walk, inventory_parts, graph["edges"])
    bays = [node for node in nodes.values() if node.get("engine_bay")]
    services = _property_services(nodes, bays)
    from plant_objects import plantings

    plants = plantings(graph["nodes"])
    poses.update(name for planting in plants for plant in planting["plants"] for segment in plant for body in ("stem","leaf") for name in segment[body])
    if garden:
        poses.update(garden["terrain"])
        poses.update(slot["part"] for slot in garden["slots"])
        poses.add(garden["wheelbarrow"]["load"])
    _cover_inventory(graph,nodes,inventory_parts)
    _cover_booklets(graph,nodes,inventory_parts)
    mounted_boards = {}
    for panel in flat_cuts:
        _add_revised_panel_seats(graph,nodes,inventory_parts,draft,panel,mounted_boards)
    knob_seats = _knob_inventory(graph,nodes,inventory_parts)
    plates = {part["part"] for part in inventory_parts if part.get("plate_mount")}
    harnesses = {route["model"]:route["members"] for part in inventory_parts
                 for route in part.get("harness_variants",())}
    if any(plate not in plates for part in inventory_parts for route in part.get("harness_variants",())
           for plate in route["plates"]):
        raise ValueError("A revised rear harness is missing its installed plate seat")
    if fabricator_outputs is not None:
        _add_fabricator_outputs(inventory_parts,fabricator_outputs)
    for item in inventory_parts:
        poses.update(item["members"])
        if booklet := item.get("booklet"):
            poses.update(booklet["members"])
        if knob := item.get("knob_mount"):
            poses.add(knob["shaft"])
            if knob["pointer"]:
                poses.add(knob["pointer"])
        if option := item.get("mount_variant"):
            poses.update(option["members"])
        for fitting in item.get("fittings",()):
            poses.update(fitting["members"])
        for route in item.get("harness_variants",()):
            poses.update(route["members"])
    for glass in graph["nodes"]:
        if not (door := glass.get("cabinet_door")):
            continue
        prefix = glass["identity"].removesuffix("door_glass")
        members = [name for name in nodes if name.startswith(prefix+"door_")]
        cabinet_doors.append({**door,"name":glass["identity"],"members":members,
            "paper_service":bool(glass.get("paper_service_door")),
            "center":glass["reference_position"],"axes":glass["box_axes"],
            "hinge":nodes[prefix+"hinge_0"]["reference_position"]})
        poses.update(members)
    knob_parts = [n["identity"] for n in graph["nodes"] if n.get("panel_spin")]
    poses.update(knob_parts)
    tone_segments = [node for node in graph["nodes"] if node.get("tone_segment")]
    poses.update(node["identity"] for node in tone_segments)
    poses.update(f"{node['identity'].rpartition('/')[0]}/{node['control_pointer']}"
                 for node in graph["nodes"] if node.get("control_pointer"))
    # The bright studio's movable equipment keeps its part identities, so each unit can be posed.
    units = studio_units(graph)
    poses.update(name for unit in units for name in unit["members"])
    # and the two floor links a row re-poses between the mains strip and each stand's foot
    cords = graph.get("studio_cords", [])
    poses.update(name for cord in cords for link in cord["links"] for name in link)
    shapes={}
    detail_pool = _GeometryPool()
    placements=[]
    control_meshes={}
    from mesh_primitives import panel_mesh
    from printed_parts import PARTS
    from fitted_cable_skin import settle

    render_graph, cable_takeover = settle(graph, floor_y=None)
    render_nodes = {node["identity"]: node for node in render_graph["nodes"]}
    knob_mesh = PARTS["knob"].mesh("printed-knob",(0.,0.,0.)).attributes
    printed_knob = panel_mesh((0.,0.,0.),knob_mesh["panel_corners_m"],knob_mesh["panel_thickness_m"],
                              knob_mesh["panel_holes_m"])
    mounted_models = {**mounted_boards,**{
        model:(members,mounted_surfaces({"nodes":[render_nodes[name] for name in members],"edges":[]}),np.eye(3),np.zeros(3))
        for model,members in harnesses.items()}}
    mounted_members = {name for members,_,_,_ in mounted_models.values() for name in members}
    offset=0
    print_parts = {}
    preview_members = {member for item in inventory_parts if not item.get("output_bin") for member in item["members"]}
    preview_meshes = {}
    group_rooms = {}
    with (destination/"studio-property.f32").open("wb") as geometry:
        def write_shape(mesh):
            nonlocal offset
            key = id(mesh)
            if key not in shapes:
                points,normals = mesh
                count = int(np.size(points))
                shapes[key] = (offset,count,mesh)
                geometry.write(np.asarray(points,dtype="<f4").tobytes())
                geometry.write(np.asarray(normals,dtype="<f4").tobytes())
                offset += count*2
            return shapes[key][:2]

        import office_store
        bought_finishes = office_store.finishes()
        for scene, moving in ((render_graph, False), (avatar, True)):
            sources={f"{prefix}_{row['identity'].replace('/', '_').replace('.', '_')}":row
                     for prefix,rows in (("node",scene["nodes"]),("edge",scene["edges"])) for row in rows}
            for part in build_engine_mesh_instances(scene):
                authored=sources[part.name]
                if authored.get("rest_work") or authored.get("curtain_pose_member"):
                    continue
                identity = authored["identity"]
                if not moving and authored["identity"] in mounted_members:
                    continue
                if not moving and _panel_role(authored):
                    control_meshes[authored["identity"]] = (
                        np.asarray(part.geometry[0]).reshape(-1, 3) @ part.frame + part.translation)
                standard,detail = (part.geometry,None) if moving else _studio_mesh_detail(detail_pool,authored,part)
                made_of = (office_store.finish_for(identity, bought_finishes) if not moving else None) or \
                          authored.get("material") or "steel-plate"
                material=entry(made_of)["studio"]
                physical_material=authored.get("physical_material",made_of) if moving else made_of
                # Keep the paired blades and grip addressable even though the
                # cabinet itself is fixed in the generator room.
                owned=identity if identity in poses or "cable_meter_segment" in authored or authored.get("part_role") in {
                    "transfer-handle","switch-blade"} else None
                architecture = (authored.get("room_finish") in {"walls","floor","ceiling"} or
                                authored.get("part_role") in {"room-wall","exterior-wall","roof-panel",
                                                             "garden-wall","lab-structural-deck"})
                # Unshaped architecture uses the same solid cuboid factory as
                # the rendered mesh. Covers, doors, glazing and curved skins
                # are outside this set even when they have collision bounds.
                occluder = (architecture and owned is None and not moving and
                            authored.get("shape") is None and "body_half_extent_m" in authored and
                            standard is part.geometry and detail is None)
                frame = part.frame.tolist()
                if authored.get("print_preset") == "knob":
                    u,n = authored["keyed_u"],authored["keyed_axis"]
                    standard,detail,frame = printed_knob,None,[u,n,np.cross(u,n).tolist()]
                scope = identity.rpartition("/")[0]
                cable = authored.get("service_cable")
                cable_role = (authored.get("constraint") == "flexible-cable" or
                              "cable_length_m" in authored or authored.get("part_role") in {
                    "cable-jacket","cable-band","cable-end","connector-wire","wire-run","wire-end",
                    "in-wall-signal","in-wall-nm","battery-lead",
                })
                group = (f"{scope}/{cable}" if scope and cable else cable or
                         (identity if cable_role else scope or identity))
                if not moving and (home := authored.get("room_id")):
                    group_rooms.setdefault(group, set()).add(home)
                placement = [*write_shape(standard),material,"@resident" if moving else owned,
                                   frame,part.translation.tolist(),authored.get("phong_segment",-1),
                                   authored.get("light_surface", 0), write_shape(detail) if detail else None,
                                   scope if not moving else None, occluder,
                                   "@resident" if moving else group,
                                   ["cable"] if cable or cable_role else [],
                                   (authored.get("emitter") or {}).get("profile") or
                                   (authored.get("studio_exposure") or {}).get("profile") or
                                   authored.get("material"),
                                   identity,  # the part this mesh is, posed or not
                                   physical_material]  # actual material physics, independent of avatar presentation
                placements.append(placement)
                if not moving and identity in preview_members:
                    preview_meshes[identity] = placement
                if not moving and scope and not architecture and not cable and not cable_role and not authored.get("print_preset"):
                    chosen = detail if detail else standard
                    if 9 <= np.size(chosen[0]) <= 147456:
                        print_parts[id(placement)] = identity
        if press_controls:
            from light_table_parts import _machine
            from room_parts import _box

            preview = _machine("press-soil","Displaced earth","A tile of the wall press surface.")
            preview.parts.append(_box("press-soil.tile",(-.5,-.5,-.5),(.5,.5,.5),"yard-turf"))
            tile, = build_engine_mesh_instances(preview.build_graph())
            press_tile = [*write_shape(tile.geometry),entry("yard-turf")["studio"],None,
                          tile.frame.tolist(),tile.translation.tolist(),-1,0,None,
                          "site/press-soil",False,"site/press-soil",[],"yard-turf"]
            earth=entry("yard-subsoil")["studio"]
            excavation_tile=[*press_tile]
            excavation_tile[2]=earth
            excavation_tile[-1]="yard-subsoil"
        from engine_bay import bay_mesh
        for bay in bays:
            scope = bay["identity"].rpartition("/")[0]
            for name,points,normals,finish in bay_mesh(bay):
                material = "blackened_steel" if finish.name in {"hose","belt","casting_port","small_engine_kit"} else "cast-iron"
                moving_flywheel = name in {"flywheel","crank_pulley"}
                key = (bay["identity"] if bay.get("engine_shop_output") else
                       f"{bay['identity']}/flywheel" if moving_flywheel else None)
                placements.append([*write_shape((points,normals)),entry(material)["studio"],key,
                                   np.eye(3).tolist(),[0.,0.,0.],-1,0,None,scope,False,
                                   bay["identity"],["engine-sim-bake"],material,
                                   f"{bay['identity']}/{name}"])  # the part this mesh is
        for seat in knob_seats:
            mount = seat["knob_mount"]
            material = entry("polypropylene-black")["studio"]
            placements.append([*write_shape(printed_knob),material,mount["print"],mount["mesh_frame"],
                               mount["mesh_center"],-1,0,None,seat["part"].rpartition("/")[0],False,
                               seat["part"].rpartition("/")[0] or seat["part"],[],material,
                               mount["print"]])  # the printed knob this mesh is
        for model,(_,surfaces,axes,at) in mounted_models.items():
            for material,(standard,detail) in surfaces.items():
                placements.append([*write_shape(standard),material,model,axes.T.tolist(),at.tolist(),-1,0,
                                    write_shape(detail),model,False,model,
                                    ["cable"] if model in harnesses else [],material,
                                    model])  # the mounted board or harness this mesh is
    # Every installed unit of a manufactured product carries its accounting in its object's identity
    # (manufacture.py): the serial from the house's one book, in the order the export first names the object.
    import manufacture
    from src.compiler.machine_studio_property_target import object_address

    manufacture.load_products()
    named = [row[14] for row in placements if len(row) > 14 and row[14]]
    ledger = manufacture.assign(named,object_address)
    for row in placements:
        if len(row) > 14 and row[14]:
            row[14] = ledger.identities[row[14]]
    document={"schema":"machine-sim.studio-property.v1","walk":walk,"placements":placements,
              "float_count":offset,"sun":graph["outdoor_sun"],
              "living_map":living_map(graph, walk),"rest_routes":rest_routes(graph)}
    document["units"] = ledger.records
    document["studio_units"] = units
    document["studio_cords"] = cords
    document["cable_takeover"] = cable_takeover
    import material_physics, studio_materials
    material_physics.check()
    # Every bridge material's physics, for the material library (its render record is its Studio material's).
    document["material_physics"] = {name: {**material_physics.profile(name), "studio": studio_materials.BRIDGE[name]["studio"]}
                                    for name in studio_materials.BRIDGE}
    import sheet_metal_parts
    brake_patterns,_,brake_stock,_,_ = sheet_metal_parts._tone_cover_recipe()
    document["brake_wear"] = sheet_metal_parts.brake_wear_law(brake_stock.material,brake_stock.thickness_m,
                                                            bends=brake_patterns.cover.bends)
    import house_stock
    cabinet = next((row[14] for row in placements if len(row) > 14 and row[14] and "records-cabinet." in row[14]), None)
    if cabinet:
        # the records cabinet and the stock it holds: the house builder lays the database (build_records.cpp)
        document["records"] = house_stock.export(cabinet)
    document["units_undeclared"] = ledger.undeclared
    document["units_unplaced"] = ledger.unplaced
    document["geometry_group_rooms"] = {group: next(iter(rooms)) for group, rooms in group_rooms.items()
                                         if len(rooms) == 1}
    document["timing_crystals"] = [
        {"board": node["identity"].rpartition(".")[0], **node["timing_crystal"]}
        for node in nodes.values() if node.get("timing_crystal")
    ]
    plan.save(destination / "house-plan.json")
    document["house_plan"] = "house-plan.json"
    if aquarium_layout:
        document["pond_aquarium_layout"]={**aquarium_layout,"installed":bool(plan.pond_aquarium)}
        if stack_data:
            document["pond_aquarium_layout"]["stack"]=stack_data
    if press_controls:
        document["wall_press"] = {"controls":press_controls,"tile":press_tile,
                                  "authoring_inputs":authoring_inputs or {},
                                  "excavations":excavations,"excavation_tile":excavation_tile}
    if control := next((node for node in nodes.values() if node.get("game_io")),None):
        scope=control["identity"].rpartition("/")[0]
        document["game_io"]={"part":control["identity"],"at":control["reference_position"],
                             "cards":[node["identity"] for node in nodes.values()
                                      if node.get("memory_bay") and node["placement"]==control["placement"]
                                      and node["identity"].startswith(scope+"/")]}
        document["game_io"]["ai_receivers"]=[
            {"part":node["identity"],"actor":node["ai_receiver"],"at":node["reference_position"],
             "inserted":node["ai_receiver_inserted"]}
            for node in nodes.values() if node.get("ai_receiver") and node["identity"].startswith(scope+"/")]
    if travel := next((node for node in nodes.values() if node.get("go_to_board")), None):
        document["go_to"] = {"board": travel["identity"], "revision": travel["fabrication_key"]}
    if seat_boards := player_seat_boards(nodes):
        document["player_seat_boards"] = seat_boards
    if plan.seated_text:
        from machine_object_export import json_graph
        from safe_parts import fitted_cards

        if not seat_boards:
            raise ValueError("Seated text requires a fitted Player machine")
        safe, = (node for node in nodes.values() if node.get("safe_board") == "main")
        rack_prefix = safe["identity"].rsplit("/", 2)[0] + "/"
        rack_nodes = [node for node in graph["nodes"] if node["identity"].startswith(rack_prefix)]
        rack_edges = [edge for edge in graph["edges"]
                      if edge["a"].startswith(rack_prefix) and edge["b"].startswith(rack_prefix)]
        safe_fitting = json_graph({"nodes": rack_nodes, "edges": rack_edges})
        fitted_cards(safe_fitting)
        (destination / "safe-cabinet.machine.json").write_text(json.dumps(safe_fitting), encoding="utf-8")
        document["seated_safe"] = safe["identity"]
        document["seated_text"] = True
    if reader := next((node for node in nodes.values() if node.get("joystick_reader_board")),None):
        game_io_board=next((node["identity"] for node in nodes.values() if node.get("game_io_ai_board")),None)
        if game_io_board is None:
            raise ValueError("The Joystick Reader needs the placed Game I/O board")
        document["joystick_reader"]={"board":reader["identity"],"game_io_board":game_io_board}
    if driver := next((node for node in nodes.values() if node.get("antenna_driver_board")),None):
        document["antenna_driver"]={"board":driver["identity"]}
    for kind in ("av","data"):
        if dish := next((node for node in nodes.values() if node.get(kind+"_dish_board")),None):
            document[kind+"_dish"]={"board":dish["identity"]}

    if clearance := next((node["identity"] for node in nodes.values() if node.get("edit_clearance")),None):
        document["edit_clearance"] = clearance
    from curtain_parts import export_curtain_poses
    if curtain_poses := export_curtain_poses(graph["nodes"],destination):
        document["curtain_poses"] = curtain_poses
    document["geometry_excluded_labels"] = ["cable"]
    document["rest_work"] = [edge for edge in graph["edges"] if edge.get("rest_work")]
    document["cabinet_doors"] = cabinet_doors
    document["inventory_parts"] = inventory_parts
    # The workshop carrier and individual avatar carriers have different
    # programs. The workshop's existing front-panel contract is a single rack.
    workshop_actions = {name:node for name,node in nodes.items()
                        if node.get("nn_action") and not (node.get("avatar_identity") or node.get("chicken_carrier"))}
    actions = {node["nn_action"]:node["reference_position"] for node in workshop_actions.values()}
    if actions:
        owner, = (name for name,node in workshop_actions.items() if node.get("nn_action")=="learn")
        document["learning_rack"] = {"owner":owner.rsplit(".",1)[0], "actions":actions}
    avatar_carriers={node["avatar_identity"]:name.rsplit(".",1)[0] for name,node in nodes.items()
                     if node.get("avatar_identity") and node.get("nn_action")=="learn"}
    if avatar_carriers:
        document["avatar_learning_racks"]=[{"identity":identity,"owner":owner}
                                            for identity,owner in sorted(avatar_carriers.items())]
    if any(node.get("flock_anchor") for node in nodes.values()):
        from chicken_coop import flock_placement

        document["chicken_flock"] = flock_placement(nodes)
    if panel := next((key for key,n in nodes.items() if n.get("hal_source_table")),None):
        from hal_panel import SOURCES
        lead, = (item["part"] for item in inventory_parts if "/hal_link/" in item["part"] and item.get("lead"))
        seat, = (item["part"] for item in inventory_parts if item.get("chip_board","").endswith("/hal-frames.card_bus"))
        keys={n["hal_key"]:{"part":key,"at":n["reference_position"],"mode":n["hal_mode"]}
              for key,n in nodes.items() if n.get("hal_key")}
        document["hal_panel"]={"board":panel,"lead":lead,"seat":seat,"sources":list(SOURCES),"keys":keys}
        if model_service := nodes[panel].get("hal_model_service"):
            document["hal_panel"]["model_service"] = model_service
    document["shop_controls"]={n["shop_action"]:n["reference_position"] for n in nodes.values() if n.get("shop_action")}
    document["source_handles"]={n["transfer_handle"]:n["reference_position"] for n in nodes.values() if n.get("transfer_handle")}
    if services:
        document["property_services"] = services
        if shop := services.get("engine_shop"):
            shop_bays = {recipe["bay"] for recipe in shop["recipes"]}
            shop["output_mesh"] = [row for row in placements if row[3] in shop_bays]
            document["placements"] = [row for row in placements if row[3] not in shop_bays]
    pond_controls={node["pond_control"]:node["reference_position"] for node in nodes.values() if "pond_control" in node}
    if native_physics and pond_controls:
        from excavation_water import compile_excavation_water
        from pond_rows import factory_kernels
        from engine_cycle_sim import BUTTERFLY_MAX_ANGLE_DEG

        water=next(node for node in nodes.values() if node.get("part_role")=="pond-water")
        jet=next(node for node in nodes.values() if node.get("part_role")=="pond-jet")
        routes=[edge for edge in graph["edges"] if edge.get("circuit_identity")=="pond-city-water"]
        if routes:
            nozzle_length=sum(edge["route_length_m"] for edge in routes if
                              edge["identity"].endswith(("pond_city_feed","pond_nozzle_feed")))
            document["pond"]={"water":water["identity"],"jet":jet["identity"],"origin":jet["reference_position"],
                              "controls":pond_controls,"length":nozzle_length,
                              "initial":2100.,"capacity":2440.,"area":np.pi*1.86**2,
                              "angle":np.radians(BUTTERFLY_MAX_ANGLE_DEG),
                              "boards":{node["pond_socket"]:node["identity"]
                                        for node in nodes.values() if "pond_socket" in node},
                              "kernels":factory_kernels(destination/"native")}
            floor=next(node for node in nodes.values() if node.get("part_role")=="pond-floor")
            center=np.asarray(floor["reference_position"],float)
            center[1]+=max(axial*floor["lathe_axis"][1] for axial,_ in floor["lathe_profile_m"])
            from blueprint_rooms import underground
            document["pond_excavation"]={
                **underground(center),"site":1,"floor_part":floor["identity"],
                "center":center.tolist(),"intake_radius":1.65,"pore_fraction":.46,
                "spill_steps":16, "terrain_strength_pa":18000.,
                "timing":{kind:{"interval_s":.125,"step_s":.125} for kind in ("water","soil")},
                "laws":compile_excavation_water(destination/"native"),
            }
            timings={}
            for node in nodes.values():
                if kind := node.get("pond_timing_control"):
                    face=np.asarray(node["reference_position"])+np.asarray(node["box_axes"][2])*node["body_half_extent_m"][2]
                    timings[kind]={"part":node["identity"],"position":face.tolist()}
            if timings:
                document["pond_excavation"]["timing_controls"]=timings
            spill=next((node for node in nodes.values() if node.get("pond_spill_control")),None)
            if spill:
                face=np.asarray(spill["reference_position"])+np.asarray(spill["lathe_axis"])*max(
                    axial for axial,_ in spill["lathe_profile_m"])
                document["pond_excavation"]["spill_control"]={"part":spill["identity"],"position":face.tolist()}
            clock=next((node for node in nodes.values() if node.get("pond_clock_input")),None)
            if clock:
                face=np.asarray(clock["reference_position"])+np.asarray(clock["box_axes"][2])*clock["body_half_extent_m"][2]
                document["pond"]["clock_input"]={"part":clock["identity"],"at":face.tolist()}
            ball=next((node for node in nodes.values() if node.get("part_role")=="pond-float-ball"),None)
            contact=next((edge for edge in graph["edges"] if edge.get("circuit_identity")=="pond-float-24v"),None)
            if ball and contact:
                document["pond"]["float"]={"ball":ball["identity"],"low":2120.,"high":2300.,
                                          "source":contact["a"],"coil":contact["b"],
                                          "length":sum(edge["route_length_m"] for edge in routes if
                                                       not edge["identity"].endswith("pond_nozzle_feed"))}
            irrigation=[edge for edge in graph["edges"] if edge.get("circuit_identity")=="pond-irrigation-reuse"]
            if irrigation:
                document["pond"]["irrigation"]=[{"source":edge["a"],"target":edge["b"],
                                                  "bore_m":edge["radius"]*2,
                                                  "length_m":edge["route_length_m"]} for edge in irrigation]
    if backbone := graph.get("mv_backbone"):
        # the estate's 12.47 kV backbone: the packager bakes it to its ports and compiles its solve
        document["mv_backbone"] = backbone
    document["sodium_luminaires"] = [
        {"group": node["identity"].rsplit("/", 1)[0], "profile": node["emitter"]["profile"],
         "branch": node["light_branch"], "room": node["home_room"], "law": node["law"],
         "sensor": nodes[node["identity"].rsplit("/", 1)[0]+"/photoresistor"]["reference_position"]}
        for node in graph["nodes"] if node.get("emitter", {}).get("profile") == "sodium_vapor_hps"
    ]
    for lamp in document["sodium_luminaires"]:
        if lamp["room"] not in walk["floor_surfaces"]:
            raise ValueError(f"Unplaced sodium luminaire: {lamp['group']}")
        document["geometry_group_rooms"][lamp["group"]]=lamp["room"]
    # Planned machines (planned_machine.py): each site's parts in place, clear blue, and the bill it takes; the makers
    # it needs that the house does not hold yet, with their own bills (planned_bill.MAKERS, plant_makers.DESIGNS).
    planned_sites = {}
    for node in graph["nodes"]:
        if site := (node.get("planned") or {}).get("site"):
            planned_sites.setdefault(site, []).append(node["identity"])
    if planned_sites:
        import planned_bill
        from planned_machine import PlannedMachine

        document["planned_machines"] = []
        for site, parts in sorted(planned_sites.items()):
            label, builder, bill = planned_bill.SITES[site]
            record = PlannedMachine(site, label, builder, bill).record()
            document["planned_machines"].append({**record, "parts": parts})
        needed = {m for record in document["planned_machines"] for m in record["makers_to_build"]}
        document["makers_to_build"] = [PlannedMachine(maker, maker, f"plant_makers.{maker}",
                                                      planned_bill.MAKERS[maker]).record() for maker in sorted(needed)]
    if (plant := graph.get("cat_plant")) and "planned" not in plant:
        # the plant on the backbone: its control panel's card runs Engine Sim's C18 with its three-phase head
        from engines import get as engine
        from generator_engine_chip import PLANT_ENGINE, export_generator_card

        head = engine(PLANT_ENGINE).generator_head
        document["cat_plant"] = {**plant, "room": "plant_room", "transformer": "plant-padmount",
                                 "rated_w": head.rated_w, "rated_hz": head.rated_frequency_hz,
                                 "rated_phase_v": head.rated_phase_v,
                                 "card": export_generator_card(PLANT_ENGINE, plant["control_panel"] + "/engine_card",
                                                               destination)}
        if controller := graph.get("energy_controller"):
            # the energy controller's strategy on its headless server, dispatching the plant from the backbone's meter
            from energy_strategy import export_strategy_card

            document["energy_controller"] = {
                **controller, "room": "generator", "plant_kw": head.rated_w / 1e3,
                "day_tank_l": engine(PLANT_ENGINE).fuel_delivery.tank_capacity_l,
                "card": export_strategy_card(controller["server"].rpartition(".")[0] + "/strategy_card", destination)}
    if electrical := graph.get("house_electrical"):
        document["house_electrical"] = electrical
        if native_physics:
            from house_electrical import compile_rack_strip, compile_service, rack_connections
            import pcb
            sensors = {n["identity"]: n["pcb_machine"] for n in graph["nodes"]
                       if n.get("pcb_machine",{}).get("name")=="gaussian-current-detector"}
            for panel in electrical["panels"]:
                panel["detector"]=panel["part"].removesuffix(".body")+".detector"
                if panel["detector"] not in sensors:
                    raise ValueError("Missing panel detector on "+panel["id"])
            board=next(iter(sensors.values()))
            if any(sensor!=board for sensor in sensors.values()):
                raise ValueError("Incompatible meter boards sharing a power kernel")
            electrical["detectors"]=list(sensors)
            electrical["kernels"] = compile_service(destination/"native",solar_a=electrical["pv_available_a"],
                                                    detector_board=pcb.machine_from_record(board))
            if racks := rack_connections(graph):
                electrical["racks"] = racks
                electrical["kernels"]["rack_strip"] = compile_rack_strip(destination/"native")
    if garden:
        inactive = {slot["part"] for slot in garden["slots"] if not slot["installed"]}
        garden["unseated_meshes"] = [row for row in placements if row[3] in inactive]
        document["placements"] = [row for row in document["placements"] if row[3] not in inactive]
        from excavation_water import ground_soils
        from house_terrain import ground_materials, ground_strata

        garden["ground_strata"] = ground_strata()
        garden["ground_soils"], garden["ground_backfill"] = ground_soils(ground_materials())
        document["garden_play"] = garden
    if plants:
        document["plants"] = plants
        if native_physics:
            from house_terrain import compile_thermal_flux

            garden["erosion"] = compile_thermal_flux(destination / "native")
    document["printer_meshes"] = {str(i):print_parts[id(placement)] for i,placement in enumerate(document["placements"])
                                  if id(placement) in print_parts}
    placement_index = {id(placement):index for index,placement in enumerate(document["placements"])}
    images = {}
    for item in inventory_parts:
        if item.get("output_bin"):
            continue
        meshes = [placement_index[id(preview_meshes[member])] for member in item["members"]
                  if member in preview_meshes and id(preview_meshes[member]) in placement_index]
        if meshes:
            item["preview_placements"] = meshes
            if revision := item.get("fabrication_key"):
                images.setdefault(revision,meshes)
    for item in inventory_parts:
        if not item.get("preview_placements") and (meshes := images.get(item.get("fabrication_key"))):
            item["preview_placements"] = meshes
    document["mounted_mesh_models"] = list(mounted_models)
    document["sheet_motion"] = export_motion_boards(graph["nodes"],destination,flat_cuts=flat_cuts)
    document["fabricators"] = manufacture.fabricator_records()
    printer_owners = [motion["board"].removesuffix("/filament-printer.motion_board")
                      for motion in document["sheet_motion"]
                      if motion["board"].endswith("/filament-printer.motion_board")]
    if len(printer_owners) > 1:
        raise ValueError(f"Several filament printers claim the House production book: {printer_owners}")
    if printer_owners:
        printer = next(record for record in document["fabricators"] if record["name"] == "printer")
        printer["identity"] = printer_owners[0]
    from fabricator import export_printer_wifi

    if wifi := export_printer_wifi(graph,destination,inventory_parts):
        document["printer_wifi"] = {**wifi,"antenna":antenna["identity"],**antenna["printer_wifi_antenna"]}
    if paper := export_printer_wifi(graph,destination,inventory_parts,peer="paper_wifi_peer"):
        paper["tray"], = (node["identity"] for node in nodes.values() if node.get("paper_output"))
        document["paper_printer_wifi"] = paper
    if (generator := services.get("generator", {})).get("engine"):
        from generator_engine_chip import export_generator_card

        generator["card"] = export_generator_card(
            generator["engine"], generator["bake"].rpartition("/")[0] + "/generator.panel/engine_card", destination)
    if console := next((node["identity"] for node in graph["nodes"] if node.get("dyno_cell")),None):
        from dyno_cell_chip import export_cell_card

        document["dyno_cell"] = {"card": export_cell_card(console,destination)}
    from photo_desk import panel_screens, survey

    if board := next((node["identity"] for node in graph["nodes"] if node.get("photo_desk")),None):
        document["photo_desk"] = {"board": board, **survey(graph)}
    document["panel_screens"] = panel_screens(graph)
    document["studio_lamps"] = studio_lamps(graph["nodes"])
    document["studio_lasers"] = studio_lasers(graph["nodes"])
    document["optical_media"] = optical_media(graph["nodes"])
    import camera_link
    import photo_control
    import photo_rack
    if rack := photo_rack.survey(graph, document["studio_lamps"]):
        document["photo_rack"] = rack
    if wifi := camera_link.survey(graph):
        document["camera_wifi"] = wifi
    if units := photo_control.survey(graph):
        document["photo_settings"] = units
    from server_parts import export_panel_order_board
    if panel_order := export_panel_order_board(graph["nodes"],destination):
        document["fabricator_panel_order"] = panel_order
        console = panel_order["board"].rsplit("/",2)[0] + "/console/"
        terminal = {}
        for contact,part,axis in (("keyboard","keyboard",1),("monitor","screen",2)):
            node = next(node for node in nodes.values()
                        if node["identity"].startswith(console) and node["identity"].endswith("."+part))
            center = np.asarray(node["reference_position"])
            normal = np.asarray(node["box_axes"][axis])
            terminal[contact] = (center + normal*(node["body_half_extent_m"][axis]+.008)).tolist()
        document["fabricator_terminal"] = terminal
        if catalogue := next((node for node in nodes.values() if node.get("office_parts_catalogue")),None):
            mail, = (node["identity"] for node in nodes.values() if node.get("office_mail"))
            prefix = panel_order["board"].rsplit("/",2)[0]+"/"
            chassis = {part["part"].rpartition("/")[0]:part["part"]
                       for part in inventory_parts if part.get("chassis")}
            locations = {node["stock_location"]:chassis[node["identity"].rpartition("/")[0]]
                         for node in nodes.values() if node["identity"].startswith(prefix)
                         and node.get("stock_location")}
            top = np.asarray(catalogue["reference_position"]) + [0,catalogue["body_half_extent_m"][1],0]
            document["office_stock"] = {"mail":mail,"position":top.tolist(),"entries":[
                {"key":key,**part,"chassis":locations[part["bin"]]}
                for key,part in catalogue["office_parts_catalogue"].items()]}
            if screen := nodes.get("office/pc/desk-pc.screen"):
                face = np.asarray(screen["reference_position"])+[0,0,screen["body_half_extent_m"][2]+.006]
                document["office_stock"]["computer"] = face.tolist()
    if board := nodes.get("office/bulletin/bulletin-board.cork"):
        face = np.asarray(board["reference_position"]) + [board["body_half_extent_m"][0] + .004, 0, 0]
        document["office_bulletin"] = {"face": face.tolist(), "folder_env": board["office_bulletin"]["folder_env"]}
    if tower := nodes.get("office/pc/desk-pc.tower"):
        face = np.asarray(tower["reference_position"]) + [0, 0, tower["body_half_extent_m"][2] + .006]
        document["office_tower"] = face.tolist()
    if workbench_draft is not None:
        document["workbench_panels"] = "workbench"
    if programmer_nodus is not None:
        from chip_programmer import export_board_notebooks, export_notebook, export_programmer
        document["chip_programmer"] = export_programmer(graph["nodes"],destination,programmer_nodus.resolve(),
                                                        existing_canvas=existing_programmer_canvas)
        if programmer_turing is not None:
            document["chip_programmer"]["notebook"] = export_notebook(destination,programmer_turing.resolve())
            document["chip_programmer"]["board_notebooks"] = export_board_notebooks(
                graph["nodes"],destination,programmer_turing.resolve())
            from workbench import MATH_NOTEBOOK

            math_source = destination / "workbench/math-chip.py"
            math_source.write_text(MATH_NOTEBOOK,encoding="utf-8")
            document["chip_programmer"]["math_notebook"] = math_source.relative_to(destination).as_posix()
    if top := next((node for node in nodes.values() if node.get("machine_service")), None):
        mount = np.asarray(top["reference_position"])
        mount[1] += top["body_half_extent_m"][1]
        document["inventory_workbench"] = mount.tolist()
    if notebook := next((node for node in nodes.values() if node.get("workbench_notebook")), None):
        target = np.asarray(notebook["reference_position"])
        target[1] += notebook["body_half_extent_m"][1]
        document["workbench_notebook"] = target.tolist()
    if sketchbook := next((node for node in nodes.values() if node.get("workbench_panel_sketchbook")),None):
        target = np.asarray(sketchbook["reference_position"])
        target[1] += sketchbook["body_half_extent_m"][1]
        document["workbench_panel_sketchbook"] = {"position":target.tolist(),**panel_editor(draft)}
    if circuit := next((node for node in nodes.values() if node.get("workbench_circuit")),None):
        from workbench import circuit_editor

        target = np.asarray(circuit["reference_position"])
        target[1] += circuit["body_half_extent_m"][1]
        document["workbench_circuit"] = {"position":target.tolist(),**circuit_editor()}
    from pcb import placed_panel_controls

    orphaned = []
    bindings = placed_panel_controls(graph["nodes"], orphaned=orphaned)
    document["faceplates"] = _face_controls(graph["nodes"], control_meshes, board_controls=bindings)
    if settings := document.get("photo_settings"):
        from rack_photo_regions import settings_layers
        document["work_photo_selectors"] = list(settings_layers(nodes, document["faceplates"], settings["units"]))
    document["projectile_boards"] = [dict(node["projectile_board"], board=node["identity"],
                                           circuit=node["pcb_machine"])
                                     for node in graph["nodes"] if node.get("projectile_board")]
    document["avatar_hit_groups"] = {node["identity"].rsplit("/",1)[-1]:
                                    {"zone":node["game_hit_zone"], "weight":node["game_damage_weight"]}
                                    for node in avatar["nodes"] if node.get("game_hit_zone")}
    document["avatar_circulation_lines"] = [line for node in avatar["nodes"]
                                            for line in node.get("game_circulation_lines",())]
    document["rack_binders"] = []
    for node in graph["nodes"]:
        if node.get("rack_binder"):
            rack = node["identity"].rsplit("/", 2)[0]
            document["rack_binders"].append({
                "part": node["identity"], "rack": rack, "position": node["reference_position"],
                "axes": node["box_axes"], "half": node["body_half_extent_m"],
                "title": node.get("rack_manual_title",rack),
                "machines": node.get("rack_manual_machines",[]),
                "inspection": rack_inspection(rack, graph["nodes"], document["faceplates"], bindings, orphaned),
            })
    document["machine_health"] = machine_health(graph["nodes"], document["faceplates"], bindings, orphaned)
    document["fabricated_boards"] = fabricated_boards(graph["nodes"], document["machine_health"], ledger.identities)
    import office_store
    document["equipment_catalogue"] = office_store.catalogue(document["machine_health"], graph["nodes"])
    document["safe"] = office_store.safe_ledger()
    document["tone_generators"] = [
        {"board": node["identity"], "circuit": node["pcb_machine"]}
        for node in graph["nodes"] if node.get("pcb_machine", {}).get("name") == "tone-generator"
    ]
    if native_physics and document["tone_generators"] and existing_tone_table:
        document["tone_table"]=str(Path(existing_tone_table).resolve(strict=True))
    elif native_physics and document["tone_generators"]:
        from crt_bench import crt_bench
        from machine_origin import write_origin
        from tools.build_machine_table import build

        directory=destination/"native"/"tone-generator"
        origin=directory/"origin"
        write_origin(crt_bench(),origin,[])
        table=Path(build(origin,"tone-generator",directory/"table")["table"])
        document["tone_table"]=table.relative_to(destination.resolve()).as_posix()
    document["tone_segments"] = [
        {"part": node["identity"], "slot": node.get("digit_slot", -1),
         "segment": node.get("annunciator") or node["segment"]}
        for node in tone_segments
    ]
    document["machine_actions"] = graph.get("actions", [])
    map_boards = [node for node in graph["nodes"] if node.get("pcb_machine", {}).get("name") == "house-map-server"]
    if map_boards:
        board, = map_boards
        document["map_machine"] = {"board": board["identity"], "circuit": board["pcb_machine"]}
        write_house_traversal(document["living_map"],destination/"traversal")
    clocks = [node for node in graph["nodes"] if node.get("pcb_machine", {}).get("name") == "house-clock"]
    timing_cards = [node for node in graph["nodes"] if node.get("room_timing_card")]
    if clocks and timing_cards:
        clock, = clocks
        card, = timing_cards
        document["room_timing"] = {"clock": clock["identity"], "card": card["identity"],
                                   "room": card["room_id"], "circuit": card["pcb_machine"]}
    render_cards = [node for node in graph["nodes"] if node.get("render_timing_card")]
    if render_cards:
        card, = render_cards
        owner = card["identity"].rpartition("/")[0]
        ribbon, = (node for node in nodes.values() if node["identity"].rpartition("/")[0] == owner
                   and node.get("render_timing_link"))
        link = ribbon["render_timing_link"]
        source, sink = (f"{owner}/{link[key]}" for key in ("from", "to"))
        seats = {node["connected_to"] for node in nodes.values()
                 if node["identity"].rpartition("/")[0] == owner
                 and node.get("service_cable") == ribbon["service_cable"] and node.get("connected_to")}
        if seats != {source, sink} or not seats <= nodes.keys():
            raise ValueError("The render timing ribbon must be seated at the timing card and Phong board")
        document["render_timing"] = {"card": card["identity"], "circuit": card["pcb_machine"],
                                     "frame_link": {**link, "from": source, "to": sink,
                                                    "jacket": ribbon["identity"]}}
    walk_boards = [node for node in graph["nodes"] if node.get("pcb_machine", {}).get("name") == "walk_collide"]
    if walk_boards:
        board, = walk_boards
        document["walk_machine"] = {"board": board["identity"], "circuit": board["pcb_machine"]}
        controller=next((node for node in graph["nodes"]
                         if node.get("pcb_machine",{}).get("name")=="resident-ai"),None)
        strand=next((node["optical_fiber"] for node in graph["nodes"]
                      if node["identity"]=="house_fiber/ai_control"),None)
        if controller and strand:
            document["walk_machine"]["ai"]={"board":controller["identity"],"fiber":strand}
            receiver=next((node["identity"] for node in graph["nodes"] if node.get("game_io_ai_board")),None)
            receiver_fiber=next((node["optical_fiber"] for node in graph["nodes"]
                                 if node["identity"]=="house_fiber/ai_receiver"),None)
            if receiver and receiver_fiber:
                document["walk_machine"]["ai"].update(receiver_board=receiver,receiver_fiber=receiver_fiber)
    screens = [node for node in graph["nodes"] if node.get("display", {}).get("source") == "house-blueprint"]
    if screens:
        screen, = screens
        pixels = tuple(screen["display"]["pixels"])
        frame, levels = console_blueprint(walk, pixels)
        frame.save(destination/"map-screen.bmp")
        roster, = (node for node in graph["nodes"] if node.get("display", {}).get("source") == "house-occupants")
        document["map_display"] = {**_display_pose(screen), "levels": levels, "roster": _display_pose(roster)}
        document["map_display"]["controls"] = [
            {"action": node["map_control"], "center": node["reference_position"], "half": node["panel_half_m"]}
            for node in graph["nodes"] if "map_control" in node]
        document["map_display"]["knob_parts"] = knob_parts
    if compute := installed_compute(graph):
        if native_physics and compute["slime"]:
            from slime_chip import compile_chip, compile_particle_chip
            from slime_machine import CONTROLS, TIMING_CONTROLS

            compute["slime"]["law"] = compile_chip(destination/"slime")
            compute["slime"]["particles"] = compile_particle_chip(destination/"slime")
            compute["slime"]["controls"] = CONTROLS + TIMING_CONTROLS
            compute["slime"]["local_clock"] = any(
                crystal["board"] == compute["slime"]["dt-system"] for crystal in document["timing_crystals"])
        document["compute_rack"] = compute
        from rack_photo_regions import selector_layers

        for board, circuit in compute["boards"].items():
            if circuit["name"] == "phong-renderer":
                owner = board.rpartition("/")[0]
                document.setdefault("work_photo_selectors", []).extend(selector_layers(
                    nodes, document["faceplates"][owner], board, {"shader", "layers", "lane"}))
        if tv := compute["video_matrix"].get("tv_video"):
            display, = (node for node in graph["nodes"]
                        if node["identity"].rpartition("/")[0] == tv["board"].rpartition("/")[0]
                        and node.get("display", {}).get("source") == "lab-tv")
            document["lab_tv"] = _display_pose(display)
        display = next((node for node in graph["nodes"]
                        if node.get("display", {}).get("source") == "light-profiles"), None)
        if display is not None:
            document["light_profile_display"] = _display_pose(display)
        document["hdr_monitors"] = {
            node["display"]["source"].removeprefix("rack-"): _display_pose(node)
            for node in graph["nodes"] if node.get("display", {}).get("source") in ("rack-linear", "rack-hdr")
        }
        if light := compute.get("light"):
            static_state = [(node["identity"], node["reference_position"]) for node in graph["nodes"]]
            light["map_seed"] = zlib.crc32(json.dumps(static_state, separators=(",", ":")).encode("utf-8"))
            if native_physics:
                from light_thermal import compile_panel_servo, compile_thermal

                thermal = compile_thermal(destination/"native")
                light["thermal"] = {"library":thermal.library_path.relative_to(destination).as_posix(),
                                    "entry":thermal.name, "inputs":thermal.input_names,
                                    "outputs":thermal.output_names}
                if panel := compute.get("light_panel"):
                    servo = compile_panel_servo(destination/"native")
                    panel["servo"] = {"library":servo.library_path.relative_to(destination).as_posix(),
                                      "entry":servo.name, "inputs":servo.input_names,
                                      "outputs":servo.output_names}
        from segment_display import GLYPHS
        document["phong_glyphs"] = [sum(1 << "abcdefg".index(segment) for segment in GLYPHS[str(i)]) for i in range(10)]
    eye=walk["camera"]["first_person"]["eye_m"]
    document["resident"]={"placement":"@resident","spawn_eye_m":[eye[0]+.83,eye[1],eye[2]-.16]}
    if map_boards:
        spawn = walk["spawn"]["floor"]
        document["map_occupants"] = [{"identity": "Player", "eye_m": eye, "room": spawn, "local_player": True},
                                     {"identity": "Resident", "eye_m": document["resident"]["spawn_eye_m"],
                                      "room": spawn}]
        # Each physically authored learning carrier gets its own map occupant
        # on the spawn room's actual support. The bake camera has no occupant.
        identities=sorted({node["avatar_identity"] for node in graph["nodes"] if node.get("avatar_identity")})
        if identities:
            from house_walk import _supported
            start=np.asarray(walk["spawn"]["position_m"],float)
            occupied=[np.asarray(person["eye_m"],float)[[0,2]] for person in document["map_occupants"]]
            candidates=sorted(((x,z) for x in range(-8,9) for z in range(-4,5)),key=lambda offset:(offset[0]**2+offset[1]**2,offset))
            for identity in identities:
                for dx,dz in candidates:
                    foot=start+np.array([dx*.8,0.,dz*.8])
                    support=_supported(walk["floor_surfaces"][spawn],foot)
                    if support is None or any(np.linalg.norm(foot[[0,2]]-other)<.7 for other in occupied):continue
                    blocked=False
                    for box in walk["collision_boxes"]:
                        center=np.asarray(box["center_m"]); half=np.asarray(box["half_extent_m"])
                        radius=np.abs(np.asarray(box["axes"])).T@half
                        if center[1]+radius[1]<=support+.202 or center[1]-radius[1]>=support+1.9:continue
                        if np.all(np.abs(foot[[0,2]]-center[[0,2]])<radius[[0,2]]+.25):blocked=True;break
                    if blocked:continue
                    occupied.append(foot[[0,2]])
                    document["map_occupants"].append({"identity":identity,"room":spawn,
                        "eye_m":[float(foot[0]),float(support+1.65),float(foot[2])]})
                    break
                else:raise ValueError(f"No supported spawn in {spawn} for {identity}")
    projectors = [n for n in graph["nodes"] if n.get("display", {}).get("source") == "blueprint-projection"]
    if projectors and map_boards:
        from blueprint_reference import write_library
        screen, = projectors
        source, = (node for node in graph["nodes"]
                   if node.get("pcb_machine", {}).get("name") == "blueprint-projector")
        fiber, = (node for node in graph["nodes"] if node["identity"] == "house_fiber/blueprint_strand")
        frame, _ = console_blueprint(walk, tuple(screen["display"]["pixels"]), fit_floors=True)
        frame.save(destination/"blueprint-projection.bmp")
        write_library(graph, destination/"blueprint-library", document["faceplates"])
        if rack_photo_source is not None:
            from shutil import copyfile
            from blueprint_reference import rack_photo_name

            for binder in document["rack_binders"]:
                filename = rack_photo_name(binder["rack"])
                photo = Path(rack_photo_source) / filename
                if photo.is_file():
                    copyfile(photo, destination/"blueprint-library"/filename)
                    binder["front_image"] = filename
        elif rack_photos and document["rack_binders"]:
            from blueprint_reference import write_rack_faces

            import src.compiler
            studio_root = Path(src.compiler.__file__).resolve().parents[2]
            write_rack_faces(graph, document["rack_binders"], destination/"blueprint-library", studio_root)
        from blueprint_structure import catalogue
        (destination/"blueprint-library"/"structure.json").write_text(
            json.dumps(catalogue(graph["nodes"]),indent=2),encoding="utf-8")
        document["blueprint_machine"] = {
            "board": source["identity"], "circuit": source["pcb_machine"], "fiber": fiber["optical_fiber"],
            "screen": _display_pose(screen),
            "controls": [{"action": node["blueprint_control"], "center": node["reference_position"],
                          "half": node["control_half_m"]} for node in graph["nodes"] if node.get("blueprint_control")],
        }
        desk_scope = source["identity"].rpartition("/")[0]
        structural_cards = {node["blueprint_structural_socket"]: node["identity"] for node in graph["nodes"]
                            if node.get("blueprint_structural_socket") and node["identity"].rpartition("/")[0] == desk_scope}
        if structural_cards:
            document["blueprint_machine"]["structural_cards"] = structural_cards
            timers = {node["structural_timer"]: {"card":node["identity"], "seconds":node["period_s"]}
                      for node in graph["nodes"] if node.get("structural_timer")
                      and node["identity"].rpartition("/")[0] == desk_scope}
            if timers and (timing := document.get("room_timing")):
                timing["desk_timers"] = timers
                timing["desk_room"] = source["room_id"]
            if region:=document.get("pond_excavation"):
                from blueprint_rooms import room_plans
                button,=(n for n in graph["nodes"] if n.get("room_planning_key"))
                document["blueprint_machine"]["room_plans"]={
                    "button":button["reference_position"],"rooms":room_plans(region)}
        video, = (n["dvi_video"] for n in graph["nodes"] if n.get("dvi_video"))
        projector, = (n for n in graph["nodes"] if n.get("pcb_machine", {}).get("name") == "ceiling-projector")
        lens, = (n for n in graph["nodes"] if n.get("wall_projector"))
        wall, = (n for n in graph["nodes"] if n.get("wall_projection_surface"))
        face = np.asarray(wall["reference_position"])-np.asarray(wall["box_axes"][2])*wall["body_half_extent_m"][2]
        document["blueprint_machine"]["wall_projector"] = {**video, "board": projector["identity"],
            "lens": lens["reference_position"], "target": face.tolist(), "half": wall["body_half_extent_m"][:2]}
        projector_owner = projector["identity"].rsplit("/", 1)[0]
        video_buffer, = (node for node in graph["nodes"]
                         if node["identity"].startswith(projector_owner + "/") and
                         node.get("pcb_machine", {}).get("name") == "video-buffer")
        document["blueprint_machine"]["wall_projector"]["buffer"] = {
            "board": video_buffer["identity"], "circuit": video_buffer["pcb_machine"]}
        document["fiber_backbone"] = [{"jacket": n["identity"], **n["optical_fiber"]}
                                      for n in graph["nodes"] if n.get("optical_fiber")]
        resident_boards = {n["pcb_machine"]["name"]: n["identity"] for n in graph["nodes"]
                           if n.get("pcb_machine", {}).get("name") in {"resident", "avatar_projector"}}
        if resident_boards:
            from pcb import machine_from_record
            from speaktome_bridge import board_product

            bridge, = (route for route in document["rest_routes"]
                       if route["interface"]["machine"] == "speaktome-bridge")
            service, = (n for n in graph["nodes"] if n.get("pcb_machine", {}).get("name") == "speaktome-bridge")
            firmware = machine_from_record(service["pcb_machine"]).chips()["firmware"]
            document["resident_rack"] = {**resident_boards, "bridge": bridge["interface"],
                                         "service_board": service["identity"],
                                         **board_product(firmware, "speaktome-bridge", destination)}
        view_tools = {"camera", "geometry-filter"}
        view_boards = {n["pcb_machine"]["name"]: n["identity"] for n in graph["nodes"]
                       if n.get("pcb_machine", {}).get("name") in view_tools}
        if view_boards:
            if view_boards.keys() != view_tools:
                raise ValueError("The rack needs both camera and geometry filter boards")
            document["view_rack"] = view_boards
            camera = next(node for node in graph["nodes"] if node["identity"] == view_boards["camera"])
            if optics := camera.get("camera_optics"):
                document["camera_optics"] = optics
            nodes = {node["identity"]:node for node in graph["nodes"]}
            document["camera_heads"] = []
            for board in graph["nodes"]:
                if not (pupil := board.get("camera_head")):
                    continue
                owner = board["identity"].rsplit("/",1)[0]
                front = nodes[f"{owner}/{pupil}"]
                document["camera_heads"].append({"owner":owner,"board":board["identity"],
                    "eye":front["reference_position"],"direction":front["lathe_axis"],
                    "circuit":board["pcb_machine"]})
    document["table_run_modes"] = initial_execution_modes(document)
    if (timers := document.get("room_timing", {}).get("desk_timers")) and programmer_nodus and programmer_turing:
        from structural_rows import factory_product

        for stage, timer in timers.items():
            product = factory_product(stage, destination / "desk-firmware" / stage, programmer_nodus, programmer_turing)
            timer["firmware"] = product.relative_to(destination).as_posix()
    if document.get("view_rack") and programmer_nodus is not None and programmer_turing is not None:
        from pcb import machine_from_record
        from emissive_importance import compile_product
        board = nodes[document["view_rack"]["geometry-filter"]]["pcb_machine"]
        chip = machine_from_record(board).chips()["emissive_importance"]
        product = compile_product(destination / "emissive-importance", programmer_nodus, programmer_turing, chip=chip)
        document["emissive_importance_product"] = product.relative_to(destination).as_posix()
    if native_physics:
        from src.compiler.abstract_ui_physics import (compile_symbolic_world_physics_c,
                                                     symbolic_world_physics_equations)

        native=compile_symbolic_world_physics_c().compile(destination/"native")
        document["native_physics"]={
            "abi":"f64-input-output-arrays",
            "library":native.library_path.relative_to(destination).as_posix(),
            "entry":native.name,"inputs":native.input_names,"outputs":native.output_names,
            "defaults":{parameter.name:parameter.default
                        for parameter in symbolic_world_physics_equations().parameters},
        }
    manifest=destination/"studio-property.json"
    (destination / "fabricated-boards.json").write_text(json.dumps(document["fabricated_boards"], indent=1), encoding="utf-8")
    manifest.write_text(json.dumps(document,separators=(",",":")),encoding="utf-8")
    return manifest


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--cable-bake",type=Path)
    parser.add_argument("--native-physics",action="store_true")
    parser.add_argument("--assembler-station",action="store_true",help="lay the Fabricator's addressed assembler station")
    parser.add_argument("--camera-media", action="store_true", help="fit the firing Studio camera's rear card stack")
    parser.add_argument("--cable-kernel-product", action="append", type=Path, default=[],
                        help="Fit the 1U line-droop worker with this retained projection product (repeat per width)")
    parser.add_argument("--fabricator-output",type=Path)
    parser.add_argument("--workbench-draft",type=Path)
    parser.add_argument("--programmer-nodus",type=Path)
    parser.add_argument("--programmer-turing",type=Path)
    parser.add_argument("--existing-programmer-canvas",type=Path)
    parser.add_argument("--existing-tone-table",type=Path)
    parser.add_argument("--rack-photo-source",type=Path,help="reuse prebaked rack photos for a room edition")
    parser.add_argument("--rack-photos",action="store_true",help="prebake the installed rack faces through Studio Phong")
    parser.add_argument("--plan",type=Path,help="load a saved house plan")
    parser.add_argument("--public-player-seats",type=int,help="Set the fitted Player's public seat switches")
    parser.add_argument("--seated-text",action="store_true",help="Fit the shared House player journey contacts")
    parser.add_argument("--chicken-coop", action="store_true", help="add the farmhouse coop and flock carrier")
    parser.add_argument("--chicken-free-roam", action="store_true", help="lay the coop with its yard gate open")
    parser.add_argument("--chicken-count", type=int, help="lay the coop with this many hens")
    args=parser.parse_args()
    if args.native_physics:
        workspace = Path(__file__).resolve().parents[1]
        args.programmer_nodus = args.programmer_nodus or workspace / "nodus"
        args.programmer_turing = args.programmer_turing or workspace / "turing"
    from house_config import HousePlan
    plan=HousePlan.load(args.plan) if args.plan else None
    if args.public_player_seats is not None or args.seated_text:
        from dataclasses import replace
        plan=plan or HousePlan()
        plan=replace(plan,public_player_seats=plan.public_player_seats if args.public_player_seats is None
                     else args.public_player_seats,seated_text=args.seated_text or plan.seated_text)
    if args.chicken_coop or args.chicken_free_roam or args.chicken_count is not None:
        from dataclasses import replace

        plan = plan or HousePlan()
        plan = replace(plan, chicken_coop=True, chicken_free_roam=args.chicken_free_roam or plan.chicken_free_roam,
                       chicken_count=args.chicken_count if args.chicken_count is not None else plan.chicken_count)
    cables=json.loads(args.cable_bake.read_text(encoding="utf-8"))["paths"] if args.cable_bake else None
    outputs=json.loads(args.fabricator_output.read_text(encoding="utf-8")) if args.fabricator_output else None
    print(export_property(args.destination,cable_paths=cables,native_physics=args.native_physics,
                          fabricator_outputs=outputs,programmer_nodus=args.programmer_nodus,
                          programmer_turing=args.programmer_turing,workbench_draft=args.workbench_draft,
                          existing_programmer_canvas=args.existing_programmer_canvas,
                          existing_tone_table=args.existing_tone_table,rack_photo_source=args.rack_photo_source,
                          rack_photos=args.rack_photos,assembler_station=args.assembler_station,
                          camera_media=args.camera_media,cable_products=args.cable_kernel_product,
                          plan=plan,authoring_inputs={key:str(path.resolve()) for key in
                            ("cable_bake","fabricator_output","workbench_draft") if (path:=getattr(args,key)) is not None}))


if __name__=="__main__":
    main()
