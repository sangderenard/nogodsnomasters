"""A small server, a small switch and a console shelf for the fabricator rack.

  server   1U short-depth: two 2.5 in drive sleds with activity lamps, power and ID buttons, status lamps;
           eth0, eth1 and a serial console on the back. It carries its network.Server record (its disk
           image and tick policy).
  switch   1U: eight ports and an uplink on its front, each port's link lamps in its jack.
  console  a cantilever rack shelf with a small terminal monitor resting on it (not rack mounted: it
           just stands in the bay) and a keyboard drawer under it, pulled out with its keyboard and mouse.
"""
from __future__ import annotations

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


def fit_rj45(m, name="net", label="NET", serves=None, at=None, *, services=()):
    """An RJ45 on `m`'s back, at the right of its free region (or at `at`, its (x, y)): the machine's
    network interface."""
    (x0, x1, y0, y1), back = connector_grid.back_region(m)
    jx, y = at if at is not None else (x1 - 0.012, 0.5 * (y0 + y1))
    x1 = jx + 0.012
    jack = cbin.modular_jack(f"{m.identity}.{name}", (x1 - 0.012, y, back), (0.0, 0.0, -1.0), Y, positions=8)
    jack[0].attributes.update({"control_label": label, "network_interface": {"port": name, "serves": serves
                                                                              or f"rest.{m.identity}"}})
    m.parts += jack                                     # its legend: the print's, from its control_label
    if serves is not False and name != "eth1":
        fit_network_board(m, name, (x1 - 0.012, y, back), services=services)
    return jack[0]


def address_of(machine):
    import netplan
    return netplan.address_of(machine)


def fit_network_board(m, port, jack_at, *, services=()):
    """The network board behind an RJ45: a small FR4 card standing just inside the back, the jack's pins
    through it, carrying the magnetics, the PHY and the REST chip. The REST chip holds only its contract
    (rest_chip.manifest, read from this machine's controls and indicators as built so far), on its body; the
    card's record names the board rest_chip.network_board makes of it."""
    import ic_parts
    import rest_chip
    man = rest_chip.manifest(m, m.identity, address_of(m.identity), port, services=services)
    x, y, back = jack_at
    zc = back + 0.0240                                    # the card stands in front of the jack's housing
    cx = x - 0.016
    card = _box(f"{m.identity}.{port}_board", (cx, y, zc), (0.026, 0.0115, 0.0008), "fr4-laminate",
                role="pcb", pcb={"board": "network", "chips": ["phy", "rest"], "port": port})
    import netplan
    pa = netplan.port_address(m.identity)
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


def server(*, name="server", job_spooler=False, disk_image=None):
    _ifaces, _switch, srv = network.fabricator_network(disk_image=disk_image)
    m, (cx, cy), face = srp.rack_chassis(name, "Server", "a small 1U server: boots its compressed disk image, "
                                         "answers the rack's REST rows", units=1, depth=0.19, rated_w=40.0, full=True)
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["server"] = srv.record()
    for k in range(2):                                    # the drive sleds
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
    for j in range(16):                                   # the front's intake vent
        m.parts.append(_box(f"{name}.vent_{j}", (cx + 0.010 + j * 0.006, cy, face + 0.0001), (0.0015, 0.0070, 0.0001),
                            "black_matte_paint"))
    for k, (lamp, colour) in enumerate((("health", "green"), ("lan", "green"), ("id", "blue"))):
        _lamp(m, name, lamp, cx + 0.125 + k * 0.012, cy + 0.003, face, colour, lamp != "id")
        m.parts.append(_label(f"{name}.{lamp}_label", lamp.upper(), cx + 0.125 + k * 0.012, cy - 0.007,
                              face + 0.0001, 0.0014))
    parts, lines = led_parts.lit_button(name, "power", cx + 0.180, cy, face, "green",
                                        {"control_role": "button", "setting": "power", "control_label": "POWER"},
                                        {"column": "power_lamp", "threshold": 0.5})
    m.parts += parts
    m.lines += lines
    m.parts.append(lab.push_button(name, "id", cx + 0.200, cy, face, {"control_role": "button", "setting": "id"}))
    m.parts.append(_label(f"{name}.name", "SERVER", cx + 0.070, cy + 0.011, face + 0.0001, 0.0018))
    fit_rj45(m, "eth1", "ETH1")
    jobs = (
        {"method": "PUT", "path": "/jobs/submit", "type": "record", "to": "jobs.submit"},
        {"method": "GET", "path": "/jobs", "type": "record", "from": "jobs.queue"},
    ) if job_spooler else ()
    fit_rj45(m, "eth0", "ETH0", serves="rest.server", services=jobs)
    (x0, x1, y0, y1), back = connector_grid.back_region(m)
    m.parts += cbin.dsub(f"{name}.console", (x1 - 0.020, 0.5 * (y0 + y1), back), (0.0, 0.0, -1.0), Y, shell="E",
                         gender="male", mount="panel")
    return m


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


def switch(*, name="switch", ports=8, lit=(1, 2, 3, 4, 5, 6)):
    _ifaces, sw, _srv = network.fabricator_network()
    m, (cx, cy), face = srp.rack_chassis(name, "Switch", f"a small {ports}-port switch and its uplink",
                                         units=1, depth=0.12, rated_w=15.0)
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["switch"] = sw.record()
    import rack_network                                   # its ports under a patch panel's, cord for cord
    for k in range(ports + 1):
        uplink = k == ports
        x = cx + rack_network._port_x(k if not uplink else rack_network.PORTS - 1)
        jack = cbin.modular_jack(f"{name}.port_{k + 1}", (x, cy - 0.001, face), Z, Y, positions=8)
        jack[0].attributes.update({"control_label": "UPLINK" if uplink else str(k + 1),
                                   "switch_port": {"number": k + 1, "uplink": uplink,
                                                   "wired": sw.wiring.get(k + 1, "")}})
        m.parts += jack
        m.parts.append(_label(f"{name}.port_{k + 1}_label", "UP" if uplink else str(k + 1), x, cy + 0.0115,
                              face + 0.0001, 0.0016))
    _lamp(m, name, "power", cx - 0.180, cy, face, "green", True)
    m.parts.append(_label(f"{name}.name", f"SWITCH {ports}+1", cx - 0.130, cy, face + 0.0001, 0.0024))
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
