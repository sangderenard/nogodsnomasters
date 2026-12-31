"""A small server, a small switch and a console shelf for the fabricator rack.

  server   1U short-depth: two 2.5 in drive sleds with activity lamps, power and ID buttons, status lamps;
           eth0, eth1 and a serial console on the back. It carries its network.Server record (its disk
           image and tick policy).
  switch   1U with stacked access jacks, optical access and bridge groups, and a rear gateway jack.
  console  a cantilever rack shelf with a small terminal monitor resting on it (not rack mounted: it
           just stands in the bay) and a keyboard drawer under it, pulled out with its keyboard and mouse.
"""
from __future__ import annotations

from dataclasses import asdict
import numpy as np

import connector_bin as cbin
import connector_grid
import lab_instrument as lab
import led_parts
import network
import pcb
import print_labels
import synth_rack_parts as srp

X, Y, Z = np.eye(3)
EYE = np.eye(3)


def _box(identity, centre, half, material, role="structure", axes=EYE, **attrs):
    return cbin._box(identity, centre, half, axes, material, role=role, **attrs)


def _label(identity, text, x, y, z, h=0.0022, ink="pad-white", u=X, n=Z):
    return print_labels.decal(identity, text, (x, y, z), u, n, h, ink=ink)


def _lamp(m, ident, name, x, y, face, colour, on):
    led = led_parts.led(ident, name, x, y, face, colour, {"column": f"{name}_lamp", "threshold": 0.5})
    if not on:
        led.material = led_parts.DARK[led.material]
    m.parts.append(led)


def fit_rj45(m, name="net", label="NET", serves=None, at=None, *, services=(), addressed=True, address=None):
    """An RJ45 on `m`'s back, at the right of its free region (or at `at`, its (x, y)): the machine's
    network interface."""
    (x0, x1, y0, y1), back = connector_grid.back_region(m)
    jx, y = at if at is not None else (x1 - 0.012, 0.5 * (y0 + y1))
    x1 = jx + 0.012
    jack = cbin.modular_jack(f"{m.identity}.{name}", (x1 - 0.012, y, back), (0.0, 0.0, -1.0), Y, positions=8)
    endpoint = serves if serves is not None else f"rest.{m.identity}"
    jack[0].attributes.update({"control_label": label, "network_interface": {"port": name, "serves": endpoint}})
    m.parts += jack                                     # its legend: the print's, from its control_label
    if serves is not False and name != "eth1":
        fit_network_board(m, name, (x1 - 0.012, y, back), services=services, addressed=addressed, address=address)
    return jack[0]


def address_of(machine):
    import netplan
    return netplan.address_of(machine)


def fit_network_board(m, port, jack_at, *, services=(), addressed=True, address=None):
    """The network board behind an RJ45: a small FR4 card standing just inside the back, the jack's pins
    through it, carrying the magnetics, the PHY and the REST chip. The REST chip holds only its contract
    (rest_chip.manifest, read from this machine's controls and indicators as built so far), on its body; the
    card's record names the board rest_chip.network_board makes of it."""
    import ic_parts
    import netplan
    import rest_chip
    pa = address if address is not None else (netplan.port_address(m.identity) if addressed else None)
    man = rest_chip.manifest(m, m.identity, pa.ip if pa is not None else None, port, services=services)
    x, y, back = jack_at
    zc = back + 0.0240                                    # the card stands in front of the jack's housing
    cx = x - 0.016
    card = _box(f"{m.identity}.{port}_board", (cx, y, zc), (0.026, 0.0115, 0.0008), "fr4-laminate",
                role="pcb", pcb={"board": "network", "chips": ["phy", "rest"], "port": port})
    if pa is not None:                                    # the port's addressing and its loopback map
        card.attributes["net"] = pa.record()
    m.parts.append(card)
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["rest_manifest"] = man
    zt = zc + 0.0008                                      # the card's component side faces the interior
    m.parts.append(_box(f"{m.identity}.{port}_magnetics", (x, y, zt + 0.0035), (0.0065, 0.0055, 0.0035),
                        "black-nylon", role="magnetics"))
    m.parts += ic_parts.dip(f"{m.identity}.{port}_phy", (cx - 0.004, y + 0.0045, zt), X, Z, pins=16,
                            marking="PHY\n10/100")
    rest = ic_parts.dip(f"{m.identity}.{port}_rest", (cx - 0.004, y - 0.0050, zt), X, Z, pins=14,
                        marking=f"REST\n{len(man['endpoints'])} EP",
                        contract={"kind": "rest", "manifest": man})
    m.parts += rest
    m.parts.append(_box(f"{m.identity}.{port}_crystal", (cx - 0.020, y + 0.0045, zt + 0.0018),
                        (0.0025, 0.0010, 0.0018), "nickel-plate", role="crystal"))
    for k in range(3):
        m.parts.append(_box(f"{m.identity}.{port}_cap_{k}", (cx - 0.020, y - 0.002 - k * 0.003, zt + 0.0004),
                            (0.0008, 0.0005, 0.0004), "fibre-beige", role="capacitor"))


def server(*, name="server", job_spooler=False, addressed=True, disk_image=None, address=None, services=(),
           units=1, panel_display=False, graph_board=False):
    _ifaces, _switch, srv = network.fabricator_network(disk_image=disk_image)
    m, (cx, cy), face = srp.rack_chassis(name, "Server", "a small 1U server: boots its compressed disk image, "
                                         "answers the rack's REST rows", units=units, depth=0.19, rated_w=40.0, full=True)
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["server"] = srv.record()
    for k in range(0 if panel_display else 2):              # the drive sleds
        x = cx - 0.180 + k * 0.078
        m.parts.append(_box(f"{name}.sled_{k}", (x, cy, face + 0.0012), (0.036, 0.0075, 0.0012), "black_anodize",
                            role="drive-sled", drive={"bay": k, "form": "2.5in", "holds": srv.image.name if k == 0
                                                      else "mirror"}))
        m.parts.append(_box(f"{name}.sled_{k}_latch", (x + 0.026, cy, face + 0.0030), (0.008, 0.005, 0.0008),
                            "aluminium", role="drive-latch"))
        for j in range(5):
            m.parts.append(_box(f"{name}.sled_{k}_vent_{j}", (x - 0.022 + j * 0.008, cy, face + 0.0025),
                                (0.0022, 0.0048, 0.0002), "black_matte_paint"))
        _lamp(m, name, f"drive_{k}", x - 0.031, cy + 0.004, face, "green", True)
        _lamp(m, name, f"activity_{k}", x - 0.031, cy - 0.004, face, "amber", k == 0)
    for j in range(0 if panel_display else 16):            # the standard front's intake vent
        m.parts.append(_box(f"{name}.vent_{j}", (cx + 0.010 + j * 0.006, cy, face + 0.0001), (0.0015, 0.0070, 0.0001),
                            "black_matte_paint"))
    lamps_y = cy - 0.019 if panel_display else cy + 0.003
    for k, (lamp, colour) in enumerate((("health", "green"), ("lan", "green"), ("id", "blue"))):
        _lamp(m, name, lamp, cx + 0.125 + k * 0.012, lamps_y, face, colour, lamp != "id")
        m.parts.append(_label(f"{name}.{lamp}_label", lamp.upper(), cx + 0.125 + k * 0.012, lamps_y - 0.010,
                              face + 0.0001, 0.0014))
    power_x, power_y = (cx + .213, cy + .015) if panel_display else (cx + .180, cy)
    parts, lines = led_parts.lit_button(name, "power", power_x, power_y, face, "green",
                                        {"control_role": "button", "setting": "power", "control_label": "POWER"},
                                        {"column": "power_lamp", "threshold": 0.5})
    m.parts += parts
    m.lines += lines
    if not panel_display:
        m.parts.append(lab.push_button(name, "id", cx + 0.200, cy, face, {"control_role": "button", "setting": "id"}))
    m.parts.append(_label(f"{name}.name", "SERVER", cx + 0.070, cy + 0.011, face + 0.0001, 0.0018))
    (_, rear_right, rear_bottom, rear_top), back = connector_grid.back_region(m)
    rear_y = (rear_bottom+rear_top)*.5
    fit_rj45(m, "eth1", "ETH1", serves=False, at=(rear_right-.070, rear_y))
    jobs = (
        {"method": "PUT", "path": "/jobs/submit", "type": "record", "to": "jobs.submit"},
        {"method": "GET", "path": "/jobs", "type": "record", "from": "jobs.queue"},
    ) if job_spooler else ()
    fit_rj45(m, "eth0", "ETH0", serves=f"rest.{name}", at=(rear_right-.112, rear_y), services=(*jobs, *services),
             addressed=addressed, address=address)
    m.parts += cbin.dsub(f"{name}.console", (rear_right-.020,rear_y,back), -Z, Y, shell="E",
                         gender="male", mount="panel")
    if job_spooler:
        controller = server_machine(m)
        order_pins = tuple(pcb.Pin(pin,direction,pcb.Signal("bool",width,1,1.,"UTF-8 record"))
                           for pin,direction,width in (("request","state",64),("drive","in",1024),
                                                       ("manifest","in",131072),("reply","state",384),
                                                       ("status","out",384)))
        order_pins += (pcb.Pin("period_s","in",pcb.Signal("f64",rate_hz=60.,meaning="seconds")),
                       pcb.Pin("completed","out",pcb.Signal("i32",rate_hz=60.,meaning="boards")),
                       pcb.Pin("pickup_after","in",pcb.Signal("i64",rate_hz=60.,meaning="pickup cursor")),
                       pcb.Pin("pickup_revision","in",pcb.Signal("bool",65,1,60.,"UTF-8 revision")),
                       pcb.Pin("offered","out",pcb.Signal("i64",rate_hz=60.,meaning="workpiece")),
                       pcb.Pin("offer_identity","out",pcb.Signal("bool",96,1,60.,"UTF-8 identity")),
                       pcb.Pin("offer_name","out",pcb.Signal("bool",128,1,60.,"UTF-8 name")),
                       pcb.Pin("offer_revision","out",pcb.Signal("bool",65,1,60.,"UTF-8 revision")),
                       pcb.Pin("taken","out",pcb.Signal("i64",rate_hz=60.,meaning="workpiece")),
                       pcb.Pin("sheet_order","out",pcb.Signal("bool",65,1,60.,"UTF-8 order identity")),
                       pcb.Pin("sheet_plan","out",pcb.Signal("bool",2048,1,60.,"UTF-8 sheet jobs")),
                       pcb.Pin("pcb_plan","out",pcb.Signal("bool",8192,1,60.,"UTF-8 fitted PCB geometry")),
                       pcb.Pin("harness_plan","out",pcb.Signal("bool",32768,1,60.,"UTF-8 seated patch routes")),
                       pcb.Pin("take","state",pcb.Signal("i64",rate_hz=60.,meaning="workpiece")),
                       pcb.Pin("circuit_request","state",pcb.Signal("bool",rate_hz=60.,
                                                                  meaning="circuit command: 1 fabricate, 2 bench check")),
                       pcb.Pin("stock_request","state",pcb.Signal("bool",384,1,60.,"office stock request")),
                       pcb.Pin("stock_reply","state",pcb.Signal("bool",384,1,60.,"office stock receipt")),
                       pcb.Pin("stock_arrivals","state",pcb.Signal("bool",2048,1,60.,"mill stock arrival")))
        controller.boards[0].chips.append(pcb.Chip("panel_order","python",order_pins,
                                                  source="fab_chips:fabricator_pickup_row",bus=("disk",)))
        pcb.check_memory(controller)
        board = next(part for part in m.parts if part.identity == f"{name}.eth0_board")
        board.attributes["pcb_machine"] = asdict(controller)
    if graph_board:
        fit_graph_board(m)
    return m


def fit_graph_board(server):
    """Fit the Graph board as a real IBM station in a REST server."""
    from assembler_ring import mount_stack_card, stack_card
    import board_from_pcb

    design = stack_card()
    design.name = f"{server.identity}.graph_board"
    (board,) = design.boards
    request = pcb.Signal("i64", 1, 1, 60., "graph request tensor handle")
    reply = pcb.Signal("i64", 1, 1, 60., "graph reply tensor handle")
    station = next(chip for chip in board.chips if chip.name == "station")
    station.pins += (pcb.Pin("replies", "out", reply),)
    board.chips.append(pcb.Chip("stream", "nodus", (pcb.Pin("ask", "out", request), pcb.Pin("reply", "in", reply)),
                                source="tcp_byte_stream"))
    board.traces.extend((pcb.Trace("stream.ask", ("station.requests",)),
                         pcb.Trace("station.replies", ("stream.reply",))))
    for connector, end in zip(design.connectors, ("in", "out"), strict=True):
        connector.part = f"{server.identity}.stack_card.stack_{end}"
    job = board_from_pcb.lay_out(design, board.name)
    if job.unrouted:
        raise ValueError(f"Graph board has unrouted copper: {job.unrouted}")
    wrapper = next(part for part in server.parts if part.identity == f"{server.identity}.wrapper")
    left_wall = wrapper.attributes["sheet_path_m"][-2][1]
    if job.design.height * .001 + .008 > left_wall:
        raise ValueError("The Graph board needs a taller REST server chassis")
    mounted = mount_stack_card(server, job, center_height=left_wall / 2)
    mounted[0].attributes.update(graph_board=True, pcb_machine=asdict(design))
    mounted[0].attributes["pcb_machine"]["boards"][0]["ring_header"] = {"address": True, "data": True}


def server_machine(mesh):
    """The placed server's board, including its path-addressed disk."""
    import rest_chip

    manifest = mesh.attributes["rest_manifest"]
    image = mesh.attributes["server"]["image"]
    board = rest_chip.network_board(manifest)
    disk = pcb.memory_chip("disk", "disk", image["size_bytes"], image=image["name"])
    board.chips.append(disk)
    rest = next(chip for chip in board.chips if chip.kind == "rest")
    rest.bus = (disk.name,)
    jack = pcb.Connector(manifest["port"], "phy.line", f"{mesh.identity}.{manifest['port']}", "rj45")
    machine = pcb.Machine(mesh.identity, [board], [jack], klass=mesh.attributes["server"]["tick"]["klass"])
    pcb.check_memory(machine)
    return machine


def export_panel_order_board(nodes, destination):
    """Emit the Python row and REST manifests from the placed Fabricator rack."""
    import json
    import rest_chip
    from assembler_job_io import FRAME_SIZE, export_board
    from assembler_ring import job_controller

    placed = [node for node in nodes if any(chip["name"] == "panel_order"
              for board in node.get("pcb_machine",{}).get("boards",()) for chip in board["chips"])]
    if not placed:
        return None
    node, = placed
    circuit = pcb.machine_from_record(node["pcb_machine"])
    chip = circuit.chips()["panel_order"]
    pcb.check_python_chips(circuit)
    rack = node["identity"].rpartition("/")[0].rpartition("/")[0]
    prefix = rack+"/" if rack else ""
    endpoints = {name:{"nodes":[n for n in nodes if n["identity"].startswith(f"{prefix}{name}/")]}
                 for name,_,_ in network.FABRICATOR}
    manifests = rest_chip.fabricator_manifests(endpoints)
    assembler_board = None
    for record in manifests:
        machine = record["machine"]
        if machine == "server":
            disk = circuit.chips()["disk"].settings
            record["disk_image"] = {"name":disk["image"],"size_bytes":disk["capacity_bytes"]}
            record["stock_locations"] = sorted({n["stock_location"] for n in nodes
                if n["identity"].startswith(prefix) and n.get("stock_location")})
            if mail := next((n for n in nodes if n.get("office_mail")),None):
                record["parts_mail"] = mail["identity"]
            record["rear_harness_routes"] = {
                n["identity"].rpartition("/")[0]:related["recipe"] for n in nodes
                if (related := n.get("rear_harness")) and "recipe" in related}
        elif machine in {"etcher","assembler"}:
            control, = (n for n in endpoints[machine]["nodes"] if n.get("pcb_machine",{}).get("name") == machine)
            record.update(controller=control["pcb_machine"],board=control["identity"])
            if machine == "assembler" and any(n.get("stack_card") for n in endpoints[machine]["nodes"]):
                assembler_board = control["identity"]
                record.update(placed_firmware=True, controller=job_controller(control["pcb_machine"]))
    if assembler_board:
        chip.pins += tuple(pcb.Pin(name, "state", pcb.Signal("bool", lanes=FRAME_SIZE, meaning="Ethernet frame"))
                           for name in ("assembler_request", "assembler_reply"))
        chip.source = "fab_chips:fabricator_placed_pickup_row"
        pcb.check_python_chips(circuit)
    manifest = json.dumps(manifests,separators=(",",":")).encode()
    if len(manifest) >= chip.pin("manifest").signal.lanes:
        raise ValueError("Fabricator REST contracts exceed the panel order board's input")
    folder = destination / "fabricator-server"
    descriptor, = pcb.write_python_rows(circuit,folder)
    storage = {"bool":"uint8","i32":"int32","i64":"int64","f64":"float64"}
    fields = [f"field {pin.name} {storage[pin.signal.element]} "
              f"{len(manifest)+1 if pin.name == 'manifest' else pin.signal.lanes}"
              for pin in chip.pins]
    schema = folder / "panel-order.class.txt"
    schema.write_text("nodus.table-class.v1\nclass PanelOrder\n"+"\n".join(fields)+"\n",encoding="utf-8")
    routes = folder / "manifest.json"
    routes.write_bytes(manifest)
    product = {"board":node["identity"], "class":schema.relative_to(destination).as_posix(),
            "descriptor":descriptor.relative_to(destination).as_posix(),
            "manifest":routes.relative_to(destination).as_posix()}
    if assembler_board:
        files = export_board(folder / "assembler")
        product["assembler"] = {"board": assembler_board,
                                "files": [path.relative_to(destination).as_posix() for path in files]}
    return product


def switch(*, name="switch", ports=24, lit=(1, 2, 3, 4, 5, 6), profile=None):
    sw = profile if profile is not None else network.fabricator_network(switch_ports=ports)[1]
    if not 1 <= sw.ports <= 24:
        raise ValueError("The 1U switch panel has two rows of up to twelve access jacks")
    m, (cx, cy), face = srp.rack_chassis(name, "Switch", "Layer-two access and switch bridges",
                                         units=1, depth=0.12, rated_w=15.0)
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["switch"] = sw.record()
    (rear_left, _, rear_bottom, rear_top), back = connector_grid.back_region(m)
    for port in sw.interfaces():
        group, medium, index = port["group"], port["medium"], port["index"]
        tag = f"{name}.port_{port['number']}"
        if group == "gateway":
            x, y = rear_left+.018, (rear_bottom+rear_top)*.5
            parts = cbin.modular_jack(tag, (x,y,back), -Z, Y, positions=8)
            m.parts.append(_label(f"{tag}_label","GATEWAY",x,y+.011,back-.0001,.002,u=-X,n=-Z))
        else:
            row, column = divmod(index, (sw.ports+1)//2 if medium == "copper" and group == "access" else
                                 1 if medium == "copper" else 2)
            y = cy+(.008 if row == 0 else -.008)
            if group == "access" and medium == "copper":
                x = cx-.176+.017*column
            elif group == "access":
                x = cx+.031+.017*column
            elif medium == "copper":
                x = cx+(.100 if group == "bridge" else .190)
            else:
                x = cx+.132+.017*column
            if medium == "copper":
                parts = cbin.modular_jack(tag,(x,y,face),Z,Y if row == 0 else -Y,positions=8)
            else:
                parts = cbin.lc_adapter(tag,(x,y,face),Z,Y,caps=False)
            m.parts.append(_label(f"{tag}_label",str(port["number"]),x,cy+(.017 if row == 0 else -.017),
                                  face+.0001,.0015))
        parts[0].attributes.update(control_label=group.upper(), switch_port=port)
        m.parts.extend(parts)
    _lamp(m, name, "power", cx-.204, cy, face, "green", True)
    m.parts.append(_label(f"{name}.fiber_bank","FIBER",cx+.039,cy,face+.0001,.002))
    m.parts.append(_label(f"{name}.bridge_bank","BRIDGE",cx+.130,cy,face+.0001,.002))
    return m


def console(*, name="console", drawer_out=0.16, lines=None):
    """The console shelf: rack ears, a vented cantilever shelf, the terminal standing on it, and the keyboard
    drawer under it pulled out `drawer_out`."""
    units = 6
    m, (cx, cy), face = srp.rack_chassis(name, "Console shelf", "a terminal resting on a rack shelf, its "
                                         "keyboard drawer under it", units=units, depth=0.11, rated_w=30.0)
    keep = {"front-panel"}
    gone = {p.identity for p in m.parts
            if p.attributes.get("hull") not in keep and not p.identity.startswith(f"{name}.rack_screw")}
    m.parts = [p for p in m.parts if p.identity not in gone]
    m.lines = [ln for ln in m.lines if ln.a not in gone and ln.b not in gone]
    # the panel becomes the left ear; a right ear to match: each a 2 mm angle down the rail
    front = next(p for p in m.parts if p.attributes.get("hull") == "front-panel")
    (px, py, pz), (hx, hy, hz) = front.position, front.half_extent_m
    ear = 0.010
    front.position = (px - hx + ear, py, pz)
    front.half_extent_m = (ear, hy, hz)
    front.attributes["loft_half_m"] = [ear, hy]
    front.attributes.pop("loft_hole_m", None)
    m.parts.append(_box(f"{name}.ear_right", (px + hx - ear, py, pz), (ear, hy, 0.0008), "black_anodize"))
    bottom = py - hy
    depth = 0.22
    # the keyboard drawer: its frame in the lowest unit, its tray slid out with a keyboard and mouse
    dy = bottom + 0.012
    for side in (-1.0, 1.0):
        m.parts.append(_box(f"{name}.drawer_rail_{'l' if side < 0 else 'r'}", (px + side * (hx - 0.028), dy,
                                                                            pz - 0.5 * depth),
                            (0.004, 0.010, 0.5 * depth), "steel-plate", role="slide",
                            slide={"out_m": drawer_out}))
        m.parts.append(_box(f"{name}.drawer_bracket_{'l' if side < 0 else 'r'}", (px + side * (hx - 0.020), dy, pz - 0.006),
                            (0.010, 0.012, 0.006), "black_anodize"))
    tz = pz - 0.5 * depth + drawer_out
    m.parts.append(_box(f"{name}.drawer", (px, dy - 0.006, tz), (hx - 0.036, 0.0015, 0.5 * depth), "black_anodize",
                        role="tray", slide={"out_m": drawer_out}))
    m.parts.append(_box(f"{name}.drawer_lip", (px, dy - 0.001, tz + 0.5 * depth), (hx - 0.036, 0.006, 0.0015),
                        "black_anodize"))
    kz = tz + 0.03
    m.parts.append(_box(f"{name}.keyboard", (px - 0.030, dy + 0.0005, kz), (0.150, 0.006, 0.055), "beige-wrinkle-paint",
                        role="keyboard", keyboard={"layout": "us-104"}))
    for r in range(5):                                    # its key rows
        m.parts.append(_box(f"{name}.keys_{r}", (px - 0.034, dy + 0.0070, kz - 0.044 + r * 0.019),
                            (0.138, 0.0012, 0.0075), "ivory-nylon"))
    m.parts.append(_box(f"{name}.mouse_pad", (px + 0.165, dy - 0.0040, kz), (0.040, 0.0005, 0.045), "black_felt"))
    m.parts.append(_box(f"{name}.mouse", (px + 0.165, dy + 0.0005, kz), (0.016, 0.006, 0.028), "beige-wrinkle-paint",
                        role="mouse"))
    m.parts.append(cbin._tube(f"{name}.keyboard_cord", [(px - 0.030, dy + 0.002, kz - 0.056),
                                                        (px - 0.030, dy - 0.002, pz - depth + 0.02)], 0.0018,
                              "pvc-grey-light", role="cable"))
    # the shelf over it, its lip and vents
    sy = bottom + 0.032
    m.parts.append(_box(f"{name}.shelf", (px, sy, pz - 0.5 * depth), (hx - 0.022, 0.0012, 0.5 * depth), "black_anodize",
                        role="shelf", shelf={"load_kg": 20}))
    for side in (-1.0, 1.0):
        m.parts.append(_box(f"{name}.shelf_gusset_{'l' if side < 0 else 'r'}",
                            (px + side * (hx - 0.022), sy + 0.012, pz - 0.5 * depth), (0.0012, 0.012, 0.5 * depth - 0.01),
                            "black_anodize"))
    for j in range(10):
        m.parts.append(_box(f"{name}.shelf_vent_{j}", (px - 0.15 + j * 0.033, sy + 0.0013, pz - 0.5 * depth),
                            (0.010, 0.0001, 0.070), "black_matte_paint"))
    # the terminal standing on it: base, neck, a 10 in screen with its text
    mz = pz - 0.10
    m.parts.append(_box(f"{name}.monitor_base", (px, sy + 0.005, mz), (0.070, 0.004, 0.055), "beige-wrinkle-paint",
                        role="monitor-stand"))
    m.parts.append(_box(f"{name}.monitor_neck", (px, sy + 0.030, mz - 0.010), (0.020, 0.024, 0.006),
                        "beige-wrinkle-paint"))
    screen_c = np.array([px, sy + 0.140, mz + 0.002])
    m.parts.append(_box(f"{name}.monitor", screen_c, (0.130, 0.098, 0.020), "beige-wrinkle-paint", role="monitor",
                        monitor={"diagonal_in": 10.4, "columns": 64, "rows": 20, "serves": "terminal"}))
    m.parts.append(_box(f"{name}.screen", screen_c + Z * 0.0205, (0.106, 0.080, 0.0004), "display-screen",
                        role="display"))
    text = lines or ["FABRICATOR  10.40.0.0/24", "", "SERVER     10.40.0.10  UP", "PROGRAMMER 10.40.0.20  UP",
                     "ETCHER     10.40.0.21  BATH", "ASSEMBLER  10.40.0.22  PICK", "WINDER     10.40.0.23  CUT",
                     "", "> JOBS", "  1  BOARD VOICE -> CANVAS  PASS 3/3", "> _"]
    # the text fills the glass: a row's pitch from the rows shown, a glyph's height from the longest line
    # (a 5x7 glyph on a 6-wide cell: a character is 6/7 of its height wide)
    rows = max(len(text), 1)
    pitch = min(0.0125, 0.150 / rows)
    widest = max((len(t) for t in text), default=1)
    height = min(0.0060, 0.62 * pitch, 0.200 / (max(widest, 1) * 6.0 / 7.0))
    for j, t in enumerate(text):
        if t:
            m.parts.append(print_labels.decal(f"{name}.screen_line_{j}", t, screen_c + Z * 0.0210
                                              + X * -0.100 + Y * (0.072 - (j + 0.5) * pitch), X, Z, height,
                                              ink="laser", align="left"))
    _lamp(m, name, "monitor_power", float(screen_c[0] + 0.115), float(screen_c[1] - 0.090),
          float(screen_c[2] + 0.020), "green", True)
    m.parts.append(cbin._tube(f"{name}.video_cord", [(px + 0.05, sy + 0.08, mz - 0.020),
                                                     (px + 0.08, sy + 0.01, pz - depth + 0.02)], 0.002,
                              "pvc-grey-light", role="cable"))
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["console"] = {"terminal": "the server's console (video, keyboard)", "keyboard": "us-104", "drawer_out_m": drawer_out}
    return m


SERVER_PARTS = {"server": lambda: server(), "switch": lambda: switch(), "console": lambda: console()}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("server", SERVER_PARTS, make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                               made_by=manufacture.FABRICATOR["assembler"])
