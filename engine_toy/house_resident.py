"""The house's rack, its named network devices, and the projector's body mesh."""

from dataclasses import asdict
from math import dist

import connector_bin as cbin
import crt_bench
import lab_instrument as lab
import lcd_display
import network
import netplan
import pcb
import print_labels
import rack_network
import server_parts
import synth_rack_parts as rack
from game_io_parts import AI_CONTROL, AI_ROUTED_CONTROL, game_io, joystick_reader
from light_table_parts import _contact, _machine
from room_parts import _box


MAP_EDGE_CAPACITY = 64
OCCUPANT_CAPACITY = 32
OCCUPANT_ID_BYTES = 64
RESIDENT_ORDER = pcb.Signal("f64", 6, 1, 120., "request, operation, four Walk / Collide inputs")
RESIDENT_RECEIPT = pcb.Signal("f64", 8, 1, 120., "request, result, place, feet, yaw, eye height")


def _device(identity, label, units, colour, **network_options):
    machine, (_, y), face = rack.rack_chassis(identity, label, label, units=units, depth=.14)
    panel = next(p for p in machine.parts if p.attributes.get("hull") == "front-panel")
    panel.material = "black_anodize"
    machine.parts.append(print_labels.decal(f"{identity}.legend", label, (-.118, y, face+.002),
                                            (1, 0, 0), (0, 0, 1), .004, ink="pad-white"))
    if units == 4:
        # A round red lens in a black recess and brushed metal bezel.
        for name, radius, at, material in (
            ("bezel", .048, face+.001, "aluminium"),
            ("recess", .041, face+.004, "black_matte_paint"),
            ("eye", .028, face+.006, "led-lens-red"),
        ):
            machine.parts.append(cbin._lathe(f"{identity}.{name}", (.083, y, at), (0, 0, 1),
                [(0, 0), (0, radius), (.004, radius), (.007, radius*.81), (.007, 0)], material))
    else:
        for k in range(7):
            x = .065 + .012*k
            machine.parts.append(_box(f"{identity}.vent_{k}", (x, y-.007, face),
                (x+.007, y+.007, face+.001), "black_matte_paint"))
        server_parts._lamp(machine, identity, "status", .17, y, face, colour, True)
    server_parts.fit_rj45(machine, serves=f"house.{identity}", **network_options)
    return machine


def _view_board(machine, tool, ports, y, back, *, settings=(), panel=(), rules="standard", extensions=(),
                signals=None, lower_ports=()):
    from blueprint_machine import FIBER, fiber_port
    name = machine.identity
    chip = pcb.Chip("native", "nodus", tuple(pcb.Pin(pin, flow, (signals or {}).get(pin,FIBER))
                                             for pin, flow, _ in (*ports, *lower_ports))+tuple(settings),
                    source=tool, settings={"prototype": True})
    traces = []
    for extension in extensions:
        for pin in extension.pins:
            native = f"native.{pin.name}"
            other = f"{extension.name}.{pin.name}"
            direction = "out" if pin.direction == "in" else "in"
            chip.pins += (pcb.Pin(pin.name,direction,pin.signal),)
            traces.append(pcb.Trace(native,(other,)) if direction == "out" else pcb.Trace(other,(native,)))
    circuit = pcb.Machine(name, [pcb.Board("main", [chip,*extensions], traces, rules=rules)], [
        *[pcb.Connector(pin,f"native.{pin}",f"{name}.{pin}","lc-duplex") for pin, _, _ in (*ports, *lower_ports)],
        *[pcb.Connector(pin,f"native.{pin}",part,"panel-control") for pin, part in panel]])
    board = _box(f"{name}.main", (-.145,y-.022,back+.027), (.145,y-.019,.055),
                 "fr4-laminate", role="circuit-board", pcb_machine=asdict(circuit))
    machine.parts.append(board)
    pitch = min(.035, .30/max(1, len(ports)-1))
    for index, (pin, _, endpoint) in enumerate(ports):
        fiber_port(machine, pin, (-.15+pitch*index,y,back), (0,0,-1), endpoint)
    for index, (pin, _, endpoint) in enumerate(lower_ports):
        fiber_port(machine, pin, (-.15+.035*index,y-.026,back), (0,0,-1), endpoint)
    return board


def _resident_board(machine, tool, ports, *, kind="nodus", state=()):
    from blueprint_machine import fiber_port

    back = next(part for part in machine.parts if part.attributes.get("hull") == "back-panel")
    y, rear = back.position[1], back.position[2] - back.half_extent_m[2]
    chip = pcb.Chip("firmware", kind, tuple(pcb.Pin(pin, direction, signal)
                    for pin, direction, signal, _ in ports)+state, source=tool)
    circuit = pcb.Machine(machine.identity, [pcb.Board("main", [chip])], [
        pcb.Connector(pin, f"firmware.{pin}", f"{machine.identity}.{pin}", "lc-duplex")
        for pin, _, _, _ in ports])
    machine.parts.append(_box(f"{machine.identity}.main", (-.145, y-.015, rear+.024),
                             (.145, y-.012, rear+.056), "fr4-laminate",
                             role="circuit-board", pcb_machine=asdict(circuit)))
    for index, (pin, _, _, endpoint) in enumerate(ports):
        fiber_port(machine, pin, (-.12+.043*index, y, rear), (0, 0, -1), endpoint)


def map_machine(mesh, *, edge_capacity=MAP_EDGE_CAPACITY):
    """The map server's circuit, with the native MapState table as its map chip."""
    machine = server_parts.server_machine(mesh)
    row = pcb.Signal("i64", 1, 1, 60.0, "map column")
    edge_column = pcb.Signal("i64", edge_capacity, 1, 60.0, "traversal column")
    pins = tuple(pcb.Pin(name, "in", row) for name in
                 ("target", "relationship", "outgoing", "expected_revision", "step_pending"))
    pins += tuple(pcb.Pin(name, "state", row) for name in ("at", "revision", "edge_count", "node_count", "idle"))
    pins += tuple(pcb.Pin(name, "state", edge_column) for name in ("sources", "targets", "relationships"))
    pins += (pcb.Pin("accepted", "out", row),)
    pins += (pcb.Pin("occupant_count", "state", row),
             pcb.Pin("occupant_selected", "state", row),
             pcb.Pin("occupant_seek", "state", row),
             pcb.Pin("occupant_identity", "state", pcb.Signal(
                 "i64", OCCUPANT_CAPACITY * OCCUPANT_ID_BYTES, 1, 60., "UTF-8 identity bytes")),
             pcb.Pin("occupant_room", "state", pcb.Signal("i64", OCCUPANT_CAPACITY, 1, 60., "map place")),
             pcb.Pin("occupant_flags", "state", pcb.Signal("i64", OCCUPANT_CAPACITY, 1, 60., "occupant controls")),
             pcb.Pin("occupant_feet", "state", pcb.Signal("f64", OCCUPANT_CAPACITY * 3, 1, 60., "world metres")))
    pins += tuple(pcb.Pin(name, "state", row) for name in
                  ("monitor_floor", "monitor_floors", "monitor_follow", "monitor_zoom", "monitor_pan_x",
                   "monitor_pan_y", "panel_command", "panel_value", "panel_result"))
    machine.boards[0].chips.append(pcb.Chip(
        "map_state", "nodus", pins,
        source="meowdoku.living_data_navigation:map_move_row",
        settings={"table": "map_state_step", "class": "MapState",
                  "occupants": {"capacity": OCCUPANT_CAPACITY, "identity_bytes": OCCUPANT_ID_BYTES}},
    ))
    manifest = mesh.attributes["rest_manifest"]
    for endpoint in manifest["endpoints"]:
        source = endpoint.get("from", "")
        if source in ("map_state.at", "map_state.revision"):
            pin = endpoint["path"].strip("/").replace("/", ".")
            machine.boards[0].traces.append(pcb.Trace(source, (f"rest.{pin}",)))
    controls = {part.attributes["map_control"]: part.identity for part in mesh.parts
                if "map_control" in part.attributes}
    panel = pcb.Chip("panel_io", "nodus", (pcb.Pin("command", "out", row), pcb.Pin("value", "out", row),
                                         pcb.Pin("result", "in", row),
                                         *(pcb.Pin(name, "in", row) for name in controls)),
                     source="nodus.studio.map_console")
    front_traces = [pcb.Trace("panel_io.command", ("map_state.panel_command",)),
                    pcb.Trace("panel_io.value", ("map_state.panel_value",)),
                    pcb.Trace("map_state.panel_result", ("panel_io.result",))]
    machine.boards.append(pcb.Board("front_panel", [panel], front_traces))
    inventory = pcb.Chip("inventory", "nodus", (
        pcb.Pin("command", "in", pcb.Signal("i64", 3, 1, 60., "actor, action, target")),
        pcb.Pin("result", "out", row),
    ), source="nodus.studio.inventory", settings={"class": "EntityInventory", "actors": OCCUPANT_CAPACITY})
    machine.boards.append(pcb.Board("inventory", [inventory]))
    mesh.parts.append(_box(f"{mesh.identity}.inventory_board", (-.104, .036, -.16), (.045, .038, -.055),
                           "fr4-laminate", role="circuit-board", board_name="inventory"))
    machine.ribbons.append(pcb.Ribbon("panel_link", machine.boards[0].name, "front_panel", 10,
                                      carries={"panel_io.command": 3, "panel_io.value": 5,
                                               "map_state.panel_result": 7},
                                      ground=(2, 4, 6, 8, 10), fixed={1: "+5V"},
                                      part=f"{mesh.identity}.panel_link"))
    machine.connectors.extend(pcb.Connector(name, f"panel_io.{name}", part, "panel-control")
                              for name, part in controls.items())
    return machine


def map_server(*, video=True, graph_board=False):
    """The same MapState, inventory and fitted navigation card, with optional display hardware."""
    address = netplan.PortAddress("house-map-server", "eth0", network.mac("house-map-server.eth0"),
                                  30, mode="static", ip="10.40.2.10", prefix=24)
    server = server_parts.server(name="house-map-server", address=address, units=3, panel_display=True, graph_board=graph_board, services=(
        {"method": "GET", "path": "/map/state", "type": "i64", "from": "map_state.at"},
        {"method": "GET", "path": "/map/revision", "type": "i64", "from": "map_state.revision"},
    ))
    server.attributes["canvas_service"] = "house"
    _map_console(server, video=video)
    machine = map_machine(server)
    eth0_board = next(part for part in server.parts if part.identity == f"{server.identity}.eth0_board")
    eth0_board.attributes["pcb_machine"] = asdict(machine)
    return server


def _map_console(server, *, video=True):
    name = server.identity
    panel = next(p for p in server.parts if p.attributes.get("hull") == "front-panel")
    _, y, z = panel.position
    face = z + panel.half_extent_m[2]
    if video:
        parts, lines = lcd_display.lcd_module(
            name, -.089, y, face, pixels=(1920, 1080), half=(.092, .05175),
            source="house-blueprint", column="blueprint_rgb", touch=True, layout="tft")
        server.parts.extend(parts)
        server.lines.extend([*lines, _contact(f"{name}.case_holds_display", server.parts[0].identity, parts[0].identity)])
        roster, links = lcd_display.lcd_module(
            f"{name}.roster", .065, y+.025, face, pixels=(480, 272), half=(.04752, .02693),
            source="house-occupants", column="occupant_roster_rgb", layout="tft")
        server.parts.extend(roster)
        server.lines.extend([*links, _contact(f"{name}.case_holds_roster", server.parts[0].identity, roster[0].identity)])
    for offset, control, label in ((.044, "floor", "FLOOR"), (.007, "follow", "FOLLOW"), (-.030, "zoom", "ZOOM")):
        ky = y + offset
        server.parts.append(cbin._lathe(f"{name}.{control}", (-.210, ky, face), (0, 0, 1),
            [(0, 0), (0, .0105), (.003, .0115), (.013, .0115), (.015, .010), (.015, 0)],
            "black_anodize", role="control-knob", map_control=control,
            panel_half_m=[.013, .013], control_role="encoder", continuous_rotation=True))
        server.parts.append(server_parts._label(f"{name}.{control}_label", label, -.210, ky-.017,
                                                face+.0001, .0018))
    dpad_x, dpad_y = .065, y-.020
    for dx, dy, control, arrow in ((-.012, 0, "pan_left", "‹"), (.012, 0, "pan_right", "›"),
                                   (0, .010, "pan_up", "▲"), (0, -.010, "pan_down", "▼")):
        cap = lab.push_button(name, control, dpad_x+dx, dpad_y+dy, face,
                              {"map_control": control, "panel_half_m": [.0055, .0045]},
                              half=(.0055, .0045, .002))
        cap.material = "black_anodize"
        server.parts.append(cap)
        server.parts.append(server_parts._label(f"{name}.{control}_glyph", arrow, dpad_x+dx, dpad_y+dy,
                                                face+.006, .002))
    seek_x, seek_y = .164, y+.027
    server.parts.append(cbin._lathe(f"{name}.seek", (seek_x, seek_y, face), (0, 0, 1),
        [(0, 0), (0, .033), (.003, .034), (.015, .034), (.019, .031),
         (.019, .023), (.017, .021), (.017, 0)],
        "black_anodize", role="control-knob", map_control="seek",
        panel_control_m=[seek_x, seek_y, face+.019], panel_half_m=[.034, .034],
        control_role="encoder", continuous_rotation=True, panel_spin=True, segments=52))
    server.parts.append(cbin._lathe(f"{name}.seek_mark", (seek_x+.024, seek_y, face+.019), (0, 0, 1),
        [(0, 0), (0, .0025), (.001, .0025), (.001, 0)], "white-enamel", role="control-pointer", panel_spin=True))
    for x, control, label, material in (
            (.028, "freeze", "FREEZE", "pvc-grey-light"),
            (.078, "mute", "MUTE", "pvc-grey-light"),
            (.127, "ban", "BAN", "cable-band-red"),
            (.181, "teleport", "HERE", "cable-band-blue")):
        cap = lab.push_button(name, control, x, y-.043, face,
                              {"map_control": control, "panel_half_m": [.016, .007]}, half=(.016, .007, .003))
        cap.material = material
        server.parts.append(cap)
        server.parts.append(server_parts._label(f"{name}.{control}_label", label, x, y-.058,
                                                face+.0001, .0021))
    server.parts.append(_box(f"{name}.front_io", (.023, y-.052, face-.023), (.198, y+.050, face-.021),
                             "fr4-laminate", role="circuit-board", board="front_panel"))
    server.parts.append(_box(f"{name}.panel_io", (.105, y-.013, face-.026), (.123, y+.005, face-.023),
                             "black_anodize", role="ic-package", chip="panel_io"))
    server.parts.extend(cbin.ribbon_cable(f"{name}.panel_link", (.102, y-.035, face-.022),
                                        (.071, y-.035, -.067), (1, 0, 0), pins=10))
    legend = next(p for p in server.parts if p.identity == f"{name}.name")
    server.parts.remove(legend)
    server.parts.append(server_parts._label(f"{name}.name", "MAP / WALK", .107, y+.037, face+.0001, .0034))

    back = next(p for p in server.parts if p.attributes.get("hull") == "back-panel")
    _, by, bz = back.position
    rear = bz - back.half_extent_m[2]
    from blueprint_machine import fiber_port
    if video:
        fiber_port(server, "blueprint_input", (.079, by+.039, rear), (0,0,-1), "walk_collide")
        fiber_port(server, "view_pose", (.115, by+.039, rear), (0,0,-1), "walk_pose")
        fiber_port(server, "geometry_override", (.148, by+.039, rear), (0,0,-1), "walk_override")
    fiber_port(server, "ai_input", (.177, by+.039, rear), (0,0,-1), "walk_ai")
    for index, (pin, role) in enumerate((("resident_order", "walk_resident_order"),
                                        ("resident_receipt", "walk_resident_receipt"),
                                        ("avatar_pose", "walk_avatar_pose"))):
        fiber_port(server, pin, (.075+.035*index, by+.014, rear), (0,0,-1), role)
    # The stock rear fan fits outside the mains bay. Run it as the case intake
    # and exhaust through the side slots, away from the screens and controls.
    fan = next(p for p in server.parts if p.attributes.get("fan"))
    fan.attributes["fan"]["axis"] = [0, 0, 1]
    fan.attributes["fan"]["flow"] = "in"
    for part in server.parts:
        if part.attributes.get("grille") and part.attributes.get("thermal"):
            part.attributes["thermal"]["flow"] = "in" if ".fan_grille" in part.identity else "out"
    if video:
        server.parts.extend(cbin.dsub(f"{name}.vga", (-.075, by+.040, rear), (0, 0, -1), (0, 1, 0),
                                      shell="E", density="high", gender="female", mount="panel"))
        dvi = cbin.dvi_d_panel(f"{name}.dvi", (.014, by+.040, rear), (0, 0, -1), (0, 1, 0))
        dvi[2].attributes.update(map_console_dvi="out", face_normal=[0,0,-1])
        server.parts.extend(dvi)
        for label, xpos in (("VGA", -.075), ("DVI-D", .014)):
            server.parts.append(server_parts._label(f"{name}.{label.lower()}_label", label, xpos, by+.050,
                                                    rear-.001, .0018, u=(-1, 0, 0), n=(0, 0, -1)))

    scalar = pcb.Signal("i64", 1, 1, 120., "navigation command")
    vector = pcb.Signal("f64", 4, 1, 120., "navigation parameters")
    firmware = pcb.Chip("walk", "nodus",
                        (pcb.Pin("operation", "in", scalar), pcb.Pin("parameters", "in", vector),
                         pcb.Pin("ai", "in", AI_ROUTED_CONTROL),
                         pcb.Pin("result", "out", scalar),
                         pcb.Pin("resident_order", "in", RESIDENT_ORDER),
                         pcb.Pin("resident_receipt", "out", RESIDENT_RECEIPT),
                         pcb.Pin("avatar_pose", "out", RESIDENT_RECEIPT)),
                        source="nodus.studio.walk_collide", settings={"prototype": True})
    chips = [firmware]
    connectors = [pcb.Connector("ai", "walk.ai", f"{name}.ai_input", "lc-duplex")]
    if video:
        from blueprint_machine import FIBER
        pose = pcb.Chip("pose", "nodus", (pcb.Pin("view_pose", "out", FIBER), pcb.Pin("override", "in", FIBER)),
                       source="nodus.studio.geometry.pose")
        from video_buffer import FRAME_DESCRIPTOR
        display = pcb.Chip("console_video", "nodus", (pcb.Pin("dvi", "out", FRAME_DESCRIPTOR),),
                           source="nodus.studio.map_console")
        chips.extend([pose, display])
        connectors.extend([
            pcb.Connector("dvi", "console_video.dvi", f"{name}.dvi", "dvi-d"),
            pcb.Connector("view_pose", "pose.view_pose", f"{name}.view_pose", "lc-duplex"),
            pcb.Connector("geometry_override", "pose.override", f"{name}.geometry_override", "lc-duplex"),
        ])
    design = pcb.Machine("walk_collide", [pcb.Board("main", chips)], [*connectors,
        *(pcb.Connector(pin, f"walk.{pin}", f"{name}.{pin}", "lc-duplex")
          for pin in ("resident_order", "resident_receipt", "avatar_pose"))])
    server.parts.append(_box(f"{name}.walk_board", (-.12, y-.034, -.079), (.12, y-.031, .075),
                             "fr4-laminate", role="circuit-board", pcb_machine=asdict(design)))
    from board_layout import SLOT_SEAT, edge_slot

    footprint = edge_slot(20)
    half_x, half_z = (value*.001 for value in footprint.body)
    slot_x, slot_y, slot_z = -.057, y-.031, .032
    slot = f"{name}.pather_slot"
    opening = .0009
    for side, z0, z1 in (("front", opening, half_z), ("rear", -half_z, -opening)):
        housing = _box(f"{slot}_{side}", (slot_x-half_x, slot_y, slot_z+z0),
                       (slot_x+half_x, slot_y+.001*footprint.height, slot_z+z1),
                       "black-nylon", role="pcb-slot")
        server.parts.append(housing)
        server.lines.append(_contact(f"{housing.identity}.fixed", f"{name}.walk_board", housing.identity))
    seat = _box(slot, (slot_x-half_x, slot_y, slot_z-opening),
                (slot_x+half_x, slot_y+.001*SLOT_SEAT, slot_z+opening), "black-nylon", role="pcb-slot",
                expansion_slot={"board": "walk_collide", "accepts": "pather", "installed": True, "card": f"{name}.pather",
                                "footprint": footprint.name, "contacts": len(footprint.pads),
                                "card_size_m": [.048, .043, .0016]})
    server.parts.append(seat)
    # Word counts follow the Nodus FIFO records in house/pather_signals.h.
    pins = tuple(pcb.Pin(pin, flow, pcb.Signal(dtype, lanes, 1, 120., meaning))
                 for pin, flow, dtype, lanes, meaning in (
                     ("walker", "in", "f64", 4, "walker xyz and eye height"),
                     ("show_signs", "in", "bool", 1, "show door signs"),
                     ("query", "in", "i64", 3, "ticket, room and portal pair"),
                     ("answer", "out", "i64", 2, "ticket and distance in metres"),
                     ("signs", "out", "i64", 385, "door sign page")))
    chip = pcb.Chip("pather", "nodus", pins, source="pather")
    card = pcb.Machine("pather", [pcb.Board("main", [chip])],
                       [pcb.Connector(pin.name, f"pather.{pin.name}", kind="card-edge") for pin in pins])
    base = slot_y + .001*SLOT_SEAT
    board = _box(f"{name}.pather", (slot_x-.024, base, slot_z-.0008),
                 (slot_x+.024, base+.043, slot_z+.0008), "fr4-laminate",
                 role="circuit-board", pcb_machine=asdict(card), seated_in=slot)
    server.parts.append(board)
    server.lines.append(_contact(f"{slot}.seated", slot, board.identity))
    for pad in footprint.pads:
        x = slot_x+.001*pad.x
        z = slot_z+(-opening if pad.y < 0 else opening)
        server.parts.append(_box(f"{slot}.contact_{pad.number}", (x-.00034, slot_y+.003, z-.00016),
                                 (x+.00034, slot_y+.008, z+.00016), "gold-plate"))
    server.parts.append(server_parts._label(f"{slot}.legend", "PATHER", slot_x-.026, slot_y+.0002,
                                            slot_z+.011, .002, u=(1,0,0), n=(0,1,0)))


def geometry_filter(*, with_los_selector=False, serviceable=False):
    from emissive_importance import chip_design
    from geometry_feed import REGION_SNAPSHOT, SERVICES

    geometry, (_, y), face = rack.rack_chassis("geometry-filter", "GEOMETRY FILTER", "View frustum and exposure planner",
                                           units=2, depth=.22)
    panel = next(part for part in geometry.parts if part.attributes.get("hull") == "front-panel")
    geometry.parts.append(print_labels.decal("geometry-filter.legend", "GEOMETRY FILTER", (-.09,y,.002+panel.position[2]),
                                            (1,0,0),(0,0,1),.004,ink="pad-white"))
    parts, lines = lab.knob("geometry-filter","detail", .127,y+.005,face+.0006,
        {"control_pointer":"geometry-filter.pointer_detail",
         "law_column":"mesh_detail","setting":"mesh_detail","control_role":"switch",
         "control_label":"Mesh quality","control_positions":["Standard","High"]})
    detail_control = parts[0].identity
    geometry.parts.extend(parts)
    geometry.lines.extend(lines)
    groups = _box("geometry-filter.groups",(-.075,y-.025,face),(.066,y+.012,face+.004),
                  "display-screen",role="control-button",control_label="Triangle groups",
                  panel_mount={"face":"front", "window_half_m":(.0705,.0185)},
                  law_column="groups",setting="groups",control_role="momentary")
    geometry.parts.append(groups)
    geometry.parts.append(server_parts._label("geometry-filter.groups_label","TRIANGLE GROUPS",
                                              -.069,y-.01,face+.005,.005))
    wheel, guides = lab.knob("geometry-filter","group_scroll",.090,y-.004,face+.0006,
        {"control_label":"Triangle group scroll", "law_column":"group_scroll","setting":"group_scroll",
         "control_role":"encoder","continuous_rotation":True})
    geometry.parts.extend(wheel)
    geometry.lines.extend(guides)
    for text, x, dy in (("MESH QUALITY",.12,-.022),("STD",.103,.021),("HIGH",.153,.021)):
        geometry.parts.append(server_parts._label(f"geometry-filter.{text.lower().replace(' ','_')}",
                                                   text,x,y+dy,face+.0001,.0034))
    if serviceable:
        from front_panel import fit
        fit(geometry)
    inputs = [("mesh_detail", detail_control),("groups",groups.identity),("group_scroll",wheel[0].identity)]
    descriptions = ["mesh quality detent", "triangle group list", "triangle group scroll"]
    if with_los_selector:
        selector, guides = lab.knob("geometry-filter", "sampled_visibility", .175, y-.008, face+.0006,
            {"control_pointer":"geometry-filter.pointer_sampled_visibility",
             "law_column":"sampled_visibility", "setting":"sampled_visibility", "control_role":"switch",
             "control_label":"LOS + 1", "control_positions":["Off","On"]})
        legend = server_parts._label("geometry-filter.los_label","LOS + 1",.162,y-.026,face+.0001,.0034)
        for part in (*selector,legend):
            part.attributes["panel_added_with"] = selector[0].identity
        geometry.parts.extend((*selector,legend))
        geometry.lines.extend(guides)
        inputs.append(("sampled_visibility", selector[0].identity))
        descriptions.append("direct and one-bounce visibility detent")
    back = next(part for part in geometry.parts if part.attributes.get("hull") == "back-panel")
    board = _view_board(geometry, "nodus.studio.geometry.filter", (("bounds","in","filter_bounds"),
                ("pose","in","filter_pose"),("view","in","filter_view"),("plan","out","filter_plan"),
                ("override","out","filter_override"),
                ("group_mask","in","filter_groups"),("shadow_views","in","filter_shadow_views"),
                ("shadow_masks","out","filter_shadow_masks"),("importance","out","filter_importance"),
                *((f"{service}_updates","out",f"geometry_{service}_out") for service in SERVICES)),
                y, back.position[2]-back.half_extent_m[2], panel=inputs, extensions=(chip_design(),),
                signals={f"{service}_updates":REGION_SNAPSHOT for service in SERVICES},
                settings=tuple(pcb.Pin(name,"state",pcb.Signal("i64",1,1,60.,description))
                               for (name,_),description in zip(inputs,descriptions,strict=True)))
    if with_los_selector:
        board.attributes["workbench_order_board"] = "main"
    return geometry


def resident_rack(*, power_drop=None, geometry_filter_retrofit=False, ai=True, public_player_seats=0,
                  seated_text=False):
    """The House Map Server's rack. With `ai`, it also carries the resident AI: the Resident, the avatar projector,
    the AI control, HAL frames and the SpeakToMe bridge (each still a design the fabricators can build)."""
    devices = (("camera", "PLAYER CAMERA", 3, "green"),
               *((("avatar_projector", "AVATAR PROJECTOR", 2, "blue"),
                  ("resident", "RESIDENT", 4, "red")) if ai else ()))
    terminal = server_parts.console(name="house-terminal", drawer_out=.10,
                                   lines=["HOUSE MAP", "NODUS CANVAS", "", "RESIDENT TERMINAL", "> _"])
    monitor = next(p for p in terminal.parts if p.part_role == "monitor")
    x, y, z = monitor.position
    terminal_nic = cbin.modular_jack("house-terminal.net", (x+.08, y-.056, z-.021),
                                   (0, 0, -1), (0, 1, 0))
    terminal_nic[0].attributes["network_interface"] = {"port": "net", "serves": False}
    terminal.parts += terminal_nic
    server = map_server()
    bridge_address = netplan.PortAddress("speaktome-bridge", "net", network.mac("speaktome-bridge.net"),
                                         30, mode="static", ip="10.40.2.11", prefix=24)
    bridge = _device("speaktome-bridge", "SPEAKTOME BRIDGE", 1, "blue", address=bridge_address)
    from speaktome_bridge import REQUEST_BYTES, RESPONSE_BYTES

    request = pcb.Signal("bool", REQUEST_BYTES, 1, 1., "SpeakToMe request bytes")
    response = pcb.Signal("bool", RESPONSE_BYTES, 1, 1., "SpeakToMe response bytes")
    ticket = pcb.Signal("i64", 1, 1, 1., "service request sequence")
    _resident_board(bridge, "speaktome_bridge:exchange", (
        ("request", "in", request, "bridge_request"),
        ("response", "state", response, "bridge_response"),
    ), kind="python", state=(pcb.Pin("serial", "in", ticket), pcb.Pin("completed", "state", ticket)))
    plan = [(identity, "net", label) for identity, label, _, _ in devices]
    import hal_panel
    if ai:
        plan.append(("speaktome-bridge", "net", "SpeakToMe Bridge"))
    plan += [("server", "eth0", "house canvas"), ("terminal", "net", "resident terminal")]
    if ai:
        plan.append(("hal_frames","net","HAL frames"))
    frame_switch = network.standard_switch("house-switch", backbone=True)
    for port, (machine, jack, _) in enumerate(plan, 1):
        frame_switch.plug(port, f"{machine}.{jack}")
    switch = server_parts.switch(name=frame_switch.name, profile=frame_switch)
    rows = [[(identity, _device(identity, label, units, colour))] for identity, label, units, colour in devices]
    if ai:
        avatar, resident = rows[1][0][1], rows[2][0][1]
        _resident_board(resident, "nodus.canvas_row", (
            ("order", "out", RESIDENT_ORDER, "resident_order"),
            ("receipt", "in", RESIDENT_RECEIPT, "resident_receipt"),
            ("service_request", "out", request, "resident_service_request"),
            ("service_response", "in", response, "resident_service_response")))
        hal_panel.fit_resident(resident)
        _resident_board(avatar, "nodus.studio.avatar_projector", (
            ("pose", "in", RESIDENT_RECEIPT, "avatar_projector_pose"),))
    camera = rows[0][0][1]
    front = next(part for part in camera.parts if part.attributes.get("hull") == "front-panel")
    front_y, face = front.position[1], front.position[2]+front.half_extent_m[2]
    camera_settings = {
        "focal_mm": [24,35,50,85,135],
        # Spectral's lens products (configs/lenses). Each sets how wide its iris opens and how near it focuses.
        "lenses": ["wide_24mm","standard_35mm","macro_50mm","portrait_85mm","tele_135mm"],
        # 2.7 and 3.5 m are the open studio set's oblique and stage cameras (building_parts.STUDIO_SETS).
        "focus_m": [.45,1.,2.,2.7,3.5,4.,8.],
        "f_numbers": [1.4,2.,2.8,4.,5.6,8.,11.],
        "backs": ["micro_four_thirds","aps_c","full_frame","medium_44x33"],
    }
    selectors = []
    for action, label, x, positions in (
        ("lens","LENS",-.151,[str(value) for value in camera_settings["focal_mm"]]),
        ("focus","FOCUS",-.076,[str(value) for value in camera_settings["focus_m"]]),
        ("iris","IRIS",0.,[str(value) for value in camera_settings["f_numbers"]]),
        ("back","BACK",.076,["MFT","APS-C","35 MM","44X33"]),
        ("finder","VIEW",.151,["Walk","Camera"]),
    ):
        attrs = {"control_label":label,"control_role":"switch",
                 "control_positions":positions,"setting":action,"law_column":action,
                 "control_pointer":f"camera.pointer_{action}"}
        parts, lines = lab.knob("camera",action,x,front_y-.016,face+.0006,attrs)
        selectors.append((action,parts[0].identity))
        camera.parts.extend(parts)
        camera.lines.extend(lines)
        camera.parts.append(server_parts._label(f"camera.{action}_label",label,x,front_y-.039,face+.001,.005))
    # The Camera's controls occupy the full width below the top legend.
    camera.parts = [part for part in camera.parts if not part.identity.startswith("camera.vent_")]
    camera.parts = [part for part in camera.parts if part.identity != "camera.legend"]
    camera.parts.append(server_parts._label("camera.legend","PLAYER CAMERA",-.096,front_y+.035,face+.002,.005))
    # What the player's own keys do to these dials, and the way out of the camera's view.
    camera.parts.append(server_parts._label("camera.keys","V VIEW   WHEEL LENS   [ ] FOCUS   , . IRIS",.075,
                                            front_y+.035,face+.002,.0035))
    back = next(part for part in camera.parts if part.attributes.get("hull") == "back-panel")
    from blueprint_machine import FRAME_REQUEST

    _view_board(camera, "nodus.studio.geometry.camera", (("view","out","camera_view"),("plan","in","camera_plan"),
                ("backup","in","camera_backup"),("phong","out","camera_phong"),
                ("groups","out","camera_groups"),("shadow_views","out","camera_shadow_views"),
                ("shadow_masks","in","camera_shadow_masks"),("importance","in","camera_importance"),
                ("phong_importance","out","camera_phong_importance"),
                ("phong_studio","out","camera_phong_studio")),
                back.position[1], back.position[2]-back.half_extent_m[2],
                rules="fine", panel=selectors,
                lower_ports=(("status", "out", "camera_status"), ("frame_orders", "out", "camera_frame_orders")),
                signals={"frame_orders": FRAME_REQUEST},
                settings=tuple(pcb.Pin(action,"state",pcb.Signal("i64",1,1,60.,"camera selector"))
                               for action in ("lens","focus","iris","back","finder")))
    next(part for part in camera.parts if part.identity == "camera.main").attributes["camera_optics"] = camera_settings
    rows.insert(1, [("geometry_filter", geometry_filter(with_los_selector=geometry_filter_retrofit,serviceable=True))])
    edit_filter, (_,y), face = rack.rack_chassis("edit-clearance","EDIT CLEARANCE",
                                               "Property clearance for walls and portable objects",units=1,depth=.16,cooling="passive")
    edit_filter.parts.append(print_labels.decal("edit-clearance.legend","EDIT CLEARANCE",(-.10,y,face+.001),
                                               (1,0,0),(0,0,1),.004,ink="pad-white"))
    from room_edit_rows import machine as edit_machine
    import ic_parts

    edit_board=_box("edit-clearance.clearance",(-.13,y-.012,-.09),(.04,y-.009,.035),"fr4-laminate",
                    role="circuit-board",pcb_machine=asdict(edit_machine()),edit_clearance=True)
    socket,seat=ic_parts.zif("edit-clearance.socket",(-.045,y-.009,-.025),(1.,0.,0.),(0.,1.,0.),
                             pins=24,locked=False)
    chip=ic_parts.dip("edit-clearance.program",ic_parts.seat_at(seat,ic_parts.ROW_DIP_PINS),(1.,0.,0.),
                      (0.,1.,0.),pins=ic_parts.ROW_DIP_PINS,marking="ROOM EDIT")
    socket[0].attributes["service_chip_socket"]={"board":edit_board.identity,"chip":chip[0].identity,
                                                 "label":"Room edit card socket"}
    edit_filter.parts.extend((edit_board,*socket,*chip,
        _box("edit-clearance.tool-link",(.05,y-.012,-.08),(.13,y-.009,.035),"fr4-laminate",
             role="circuit-board",wireless="bluetooth"),
    ))
    rows.insert(2,[("edit_clearance",edit_filter)])
    rows.insert(3,[("game_io",game_io(public_seats=public_player_seats))])
    rows.insert(4,[("joystick_reader",joystick_reader())])
    ai_unit, (_,ai_y), ai_face = rack.rack_chassis("resident-ai","AI CONTROL","Resident movement control",
                                               units=1,depth=.16,cooling="passive")
    from blueprint_machine import fiber_port

    ai_back=next(part for part in ai_unit.parts if part.attributes.get("hull")=="back-panel")
    fiber_port(ai_unit,"control_out",(.13,ai_y,ai_back.position[2]-ai_back.half_extent_m[2]),
               (0,0,-1),"ai_walk")
    ai_unit.parts.append(print_labels.decal("resident-ai.legend","AI CONTROL",(-.079,ai_y,ai_face+.001),
                                       (1,0,0),(0,0,1),.005,ink="pad-white"))
    drive=pcb.Chip("drive","nodus",(pcb.Pin("control","out",AI_CONTROL),),
                   source="nodus.studio.ai.control")
    board=pcb.Machine("resident-ai",[pcb.Board("main",[drive])],[
        pcb.Connector("control","drive.control","resident-ai.control_out","lc-duplex")])
    ai_unit.parts.append(_box("resident-ai.main",(-.13,ai_y-.012,-.082),(.14,ai_y-.009,.033),
                         "fr4-laminate",role="circuit-board",pcb_machine=asdict(board)))
    if ai:
        rows.append([("hal_frames",hal_panel.panel())])
        rows.append([("speaktome-bridge", bridge)])
    # Keep the short front jumpers together below the map server's displays.
    rows.extend(([("switch", switch)],
                 [("patch", rack_network.patch_panel(labels=rack_network.labels(plan), name="house-patch"))],
                 *([[("resident_ai", ai_unit)]] if ai else ()),
                 [("server", server)],
                 [("terminal", terminal)]))
    rows.append(rows.pop(0))
    from go_to_machine import go_to

    rows.append([("go_to", go_to())])
    auxiliary_power = {"joystick_reader": 0, "go_to": 0}
    if ai:
        auxiliary_power["hal_frames"] = 0
    if seated_text:
        import safe_parts
        rows.append([("Safe", safe_parts.safe_machine())])
        auxiliary_power["Safe"] = 0

    def harness(doc):
        leads = rack_network.cabling(doc, plan=plan)
        if ai:
            leads.append(hal_panel.harness(doc))
        if seated_text:
            leads.append(safe_parts.patch(doc, server="server"))
        return leads

    return crt_bench.racked_bench("house-resident-rack", "House map and resident rack",
                                 "The canvas host and resident's body, camera and terminal.", 34, rows, [],
                                 rack_style="open", keep_order=True, power_drop=power_drop,
                                 aux_strips=("wall",),aux_loads=auxiliary_power,
                                 extras=harness)


def human_form():
    body = _machine("resident-avatar", "Resident avatar", "A human form in the walker's metre frame.")
    material = "clear-glass"
    def volume(name, x, y, z, profile):
        zone = "core" if name in {"pelvis", "torso", "neck", "head"} else "limb"
        body.parts.append(cbin._lathe(f"resident-avatar.{name}", (x, y, z), (0, 1, 0),
                                     profile, material, role="avatar-body", segments=24,
                                     physical_material="avatar-sim-tissue",
                                     game_hit_zone=zone, game_damage_weight=1. if zone == "core" else .5))

    volume("pelvis", 0, .77, 0, [(0, .11), (.14, .15), (.23, .14), (.23, 0)])
    volume("torso", 0, .94, 0, [(0, .12), (.24, .17), (.41, .19), (.44, .10), (.44, 0)])
    volume("neck", 0, 1.35, 0, [(0, .057), (.12, .059), (.12, 0)])
    volume("head", 0, 1.44, .015, [(0, .039), (.035, .081), (.117, .098), (.207, .078), (.253, 0)])
    for side, sign in (("left", -1), ("right", 1)):
        x = sign*.090
        volume(f"{side}_leg", x, .071, 0, [(0, .039), (.32, .055), (.67, .074), (.77, .081), (.77, 0)])
        volume(f"{side}_foot", x, .01, .055, [(0, .063), (.07, .058), (.11, .034), (.11, 0)])
        body.parts.append(cbin._tube(f"resident-avatar.{side}_arm",
            [(sign*.176, 1.34, 0), (sign*.228, 1.12, .011), (sign*.237, .93, .043)],
            .048, material, role="avatar-body", sides=18, physical_material="avatar-sim-tissue",
            game_hit_zone="limb", game_damage_weight=.5))
        volume(f"{side}_hand", sign*.237, .853, .046, [(0, .02), (.035, .034), (.10, .029), (.10, 0)])
    _avatar_circulation(body)
    return body


def _avatar_circulation(body):
    """A closed fictional game circulation on the existing posed body.

    Follow the stylized solid centrelines and their overlaps, using relative
    bore sizes from those solids. These are game conduits, not a clinical
    anatomical model. Their coordinates are in the avatar's metre frame.
    """
    parts={part.identity.rsplit(".",1)[-1]:part for part in body.parts}
    radii={name:(part.attributes["sweep_radius_m"] if part.attributes["shape"]=="swept-tube"
                 else max(radius for _,radius in part.attributes["lathe_profile_m"]))
           for name,part in parts.items()}
    offset=min(radii.values())*.15
    junctions={}

    def height_range(region):
        part=parts[region]
        heights=[p[0] for p in part.attributes["lathe_profile_m"]]
        return part.position[1]+min(heights),part.position[1]+max(heights)

    def centre(region):
        part=parts[region]
        low,high=height_range(region)
        return (part.position[0],(low+high)/2,part.position[2])

    def join(first,second):
        a,b=parts[first],parts[second]
        low0,high0=height_range(first)
        low1,high1=height_range(second)
        return ((a.position[0]+b.position[0])/2,(max(low0,low1)+min(high0,high1))/2,
                (a.position[2]+b.position[2])/2)

    def add_junction(name,position):
        x,y,z=position
        junctions[name+".arterial"]=(x,y,z-offset)
        junctions[name+".venous"]=(x,y,z+offset)

    def line(region,kind,first,last):
        a,b=junctions[first],junctions[last]
        part=parts[region]
        part.attributes.setdefault("game_circulation_lines",[]).append({
            "identity":f"{region}.{kind}.{first}.{last}",
            "region":part.identity, "class":kind, "from":first, "to":last,
            "start_m":list(a), "end_m":list(b),
            "diameter_m":radii[region]*.08, "length_m":dist(a,b),
        })

    def branch(region,first,last):
        line(region,"arterial",first+".arterial",last+".arterial")
        line(region,"venous",last+".venous",first+".venous")

    def exchange(region,at):
        line(region,"exchange",at+".arterial",at+".venous")

    add_junction("core",centre("torso"))
    add_junction("pelvis",join("torso","pelvis"))
    add_junction("neck",join("torso","neck"))
    add_junction("collar",join("neck","head"))
    add_junction("head",centre("head"))
    line("torso","pump","core.venous","core.arterial")
    branch("torso","core","pelvis")
    branch("torso","core","neck")
    branch("neck","neck","collar")
    branch("head","collar","head")
    exchange("pelvis","pelvis")
    exchange("neck","neck")
    exchange("head","head")

    for side in ("left","right"):
        leg,foot,arm,hand=(f"{side}_{region}" for region in ("leg","foot","arm","hand"))
        hip,ankle,tip=(f"{side}_{name}" for name in ("hip","ankle","foot_end"))
        add_junction(hip,join("pelvis",leg))
        add_junction(ankle,join(leg,foot))
        add_junction(tip,centre(foot))
        branch("pelvis","pelvis",hip)
        branch(leg,hip,ankle)
        branch(foot,ankle,tip)
        exchange(leg,ankle)
        exchange(foot,tip)

        arm_part=parts[arm]
        arm_points=[tuple(at+delta for at,delta in zip(arm_part.position,point))
                    for point in arm_part.attributes["sweep_points_m"]]
        shoulder,elbow,wrist=(f"{side}_{name}" for name in ("shoulder","elbow","wrist"))
        # Place the shared junctions just inside the swept tube's end caps,
        # where the authored torso and hand overlap it.
        add_junction(shoulder,tuple(.96*a+.04*b for a,b in zip(arm_points[0],arm_points[1])))
        add_junction(elbow,arm_points[1])
        add_junction(wrist,tuple(.96*a+.04*b for a,b in zip(arm_points[-1],arm_points[-2])))
        hand_end=f"{side}_hand_end"
        add_junction(hand_end,centre(hand))
        branch("torso","core",shoulder)
        branch(arm,shoulder,elbow)
        branch(arm,elbow,wrist)
        branch(hand,wrist,hand_end)
        exchange(arm,elbow)
        exchange(hand,hand_end)

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("resident-rack", ('resident', 'resident-ai', 'camera', 'avatar_projector', 'game-io', 'geometry-filter', 'speaktome-bridge', 'edit-clearance', 'house-map-server', 'house-switch', 'house-patch', 'house-terminal'), make="Studio", version="1", lot="chassis-sheet-1",
                              batch="0", made_by=manufacture.FABRICATOR["assembler"])
