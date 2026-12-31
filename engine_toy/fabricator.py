"""The fabricator rack: the machines that make machine sim's durable parts.

  etcher     a PCB etcher behind a lift-up smoked door: a gantry over a tank scans its head (a
             UV exposure LED for photoresist, a spray bar for spray etching) across the board;
             in bath mode the etchant pumps up from its reservoir and its surface rises over the
             board, then drains. Three reservoirs (etchant, developer, rinse) feed it. Desktop
             spray and bubble etch tanks and UV direct-imaging exposure units are its precedent.
  assembler  an open-bay gantry: a vacuum pick nozzle off tape-reel feeders, a soldering iron,
             and a hot end for printing, on one head over a tooling plate with the board
             clamped on it. Desktop pick-and-place and the gantry printers are its precedent.
  winder     a rack cable factory: a spool bar out front carrying reels of hook-up wire, a
             straightener and a cut-and-strip head counting length on its display, a pull-out
             tray catching cut wires. Wall spool racks and benchtop wire cut-strip machines.

Each is a rack instrument (synth_rack_parts.rack_chassis) whose state is set as built: the
etcher's door angle, bath level and mode; the gantries' positions; the winder's spools. Each
moving thing names its axis so a nodus row can drive it later; nothing here runs.
"""
from __future__ import annotations

from dataclasses import asdict
import math
import pathlib
import numpy as np

import connector_bin as cbin
import crt_bench
import duct_parts
import lab_instrument as lab
import led_parts
import print_labels
import rack_network
import server_parts
import synth_rack_parts as srp

X, Y, Z = np.eye(3)
EYE = np.eye(3)


def _box(identity, centre, half, material, role="structure", axes=EYE, **attrs):
    return cbin._box(identity, centre, half, axes, material, role=role, **attrs)


def _label(identity, text, x, y, face, h=0.0026, ink="pad-white"):
    return print_labels.decal(identity, text, (x, y, face + 0.0001), X, Z, h, ink=ink)


def _window(m, x, y, hw, hh, r=0.004):
    """Cut a rounded window in the front panel, centred at (x, y)."""
    front = next(p for p in m.parts if p.attributes.get("hull") == "front-panel")
    px, py, _ = front.position
    front.attributes["loft_hole_m"] = [x - px, y - py, hw, hh, r]
    return front


def _interior(m):
    """(x0, x1, y0, y1, z0, z1) inside the case: its walls, pan and lid, its back and its panel."""
    front = next(p for p in m.parts if p.attributes.get("hull") == "front-panel")
    pan = next(p for p in m.parts if p.attributes.get("hull") == "bottom-pan")
    walls = [p for p in m.parts if p.attributes.get("hull") == "wrapper"]
    hx = max(abs(p.position[0]) + p.half_extent_m[0] for p in walls) - 0.004
    top = max(p.position[1] + p.half_extent_m[1] for p in walls) - 0.004
    bottom = pan.position[1] + pan.half_extent_m[1]
    back = pan.position[2] - pan.half_extent_m[2] + 0.004
    return -hx, hx, bottom, top, back, front.position[2] - 0.006


def _bay_front(m):
    """The z in front of the machine's power bay (cooling_parts.fit_power puts it at the back on the right):
    the work area starts there."""
    zs = [p.position[2] + p.half_extent_m[2] for p in m.parts
          if p.part_role in ("power-supply", "transformer", "power-dress")]
    return max(zs) + 0.012 if zs else None


def _bulkhead(m, x0, x1, y0, y1, z0):
    """A sheet-metal bulkhead closing off the power bay at the back from the work area; returns the work
    area's back z."""
    bay = _bay_front(m)
    if bay is None:
        return z0
    m.parts.append(_box(f"{m.identity}.bulkhead", (0.5 * (x0 + x1), 0.5 * (y0 + y1), bay - 0.006),
                        (0.5 * (x1 - x0), 0.5 * (y1 - y0), 0.0008), "steel-plate", role="structure"))
    return bay


def _controls(m, ident, cx, y, face, knobs, buttons, lcd=None):
    """A control strip along the panel at height y: an LCD (its lines), knobs, buttons, from the right."""
    x = cx + 0.200
    if lcd:
        m.parts.append(_box(f"{ident}.lcd_bezel", (x - 0.030, y, face + 0.0010), (0.030, 0.011, 0.0010),
                            "black_matte_paint", role="panel-screen"))
        m.parts.append(_box(f"{ident}.lcd_glass", (x - 0.030, y, face + 0.0021), (0.0255, 0.0075, 0.0002),
                            "lcd-reflector", role="panel-screen", character_display={"columns": 16, "rows": 2}))
        for j, text in enumerate(lcd):
            m.parts.append(print_labels.decal(f"{ident}.lcd_line_{j}", text.ljust(16)[:16],
                                              (x - 0.054, y + 0.0035 - j * 0.0058, face + 0.0024), X, Z, 0.0030,
                                              ink="pad-black", align="left"))
        x -= 0.075
    for name, frac in knobs:
        parts, lines = lab.knob(ident, name.lower(), x, y + 0.002, face,
                                {"control_role": "knob", "setting": name.lower(), "control_label": name},
                                angle_deg=-135.0 + 270.0 * frac)
        m.parts += parts
        m.lines += lines
        m.parts.append(_label(f"{ident}.{name.lower()}_label", name, x, y - 0.013, face, 0.0020))
        x -= 0.030
    for name, lit in buttons:
        parts, lines = led_parts.lit_button(ident, name.lower(), x, y + 0.002, face, "green",
                                            {"control_role": "button", "setting": name.lower(),
                                             "control_label": name},
                                            {"column": f"{name.lower()}_lamp", "threshold": 0.5})
        if not lit:                                       # its lamp dark
            parts[1].material = parts[2].material = led_parts.DARK[parts[2].material]
        m.parts += parts
        m.lines += lines
        m.parts.append(_label(f"{ident}.{name.lower()}_label", name, x, y - 0.013, face, 0.0020))
        x -= 0.026
    return x


def _gantry(m, ident, x0, x1, z0, z1, y, at, *, carriage_drop=0.02):
    """A two-rail gantry: rails front to back along each side at height y, a beam across them at z = at[1],
    a carriage on the beam at x = at[0]. Returns the carriage's underside point (x, y, z)."""
    gx, gz = at
    for side, x in (("left", x0 + 0.008), ("right", x1 - 0.008)):
        m.parts.append(_box(f"{ident}.rail_{side}", (x, y, 0.5 * (z0 + z1)), (0.006, 0.006, 0.5 * (z1 - z0)),
                            "aluminium", role="gantry-rail", axis={"name": "y", "travel_m": [z0, z1]}))
        m.parts.append(_box(f"{ident}.truck_{side}", (x, y + 0.009, gz), (0.010, 0.004, 0.016), "black_anodize",
                            role="gantry-truck"))
    m.parts.append(_box(f"{ident}.beam", (0.5 * (x0 + x1), y + 0.017, gz), (0.5 * (x1 - x0) - 0.004, 0.006, 0.010),
                        "aluminium", role="gantry-beam", axis={"name": "y", "at_m": gz}))
    m.parts.append(_box(f"{ident}.carriage", (gx, y + 0.012, gz + 0.016), (0.022, 0.016, 0.008), "black_anodize",
                        role="gantry-carriage", axis={"name": "x", "at_m": gx, "travel_m": [x0 + 0.03, x1 - 0.03]}))
    # the X belt along the beam's front
    m.parts.append(_box(f"{ident}.belt", (0.5 * (x0 + x1), y + 0.017, gz + 0.0105),
                        (0.5 * (x1 - x0) - 0.012, 0.003, 0.0005), "black-nylon"))
    return gx, y + 0.012 - 0.016 - carriage_drop, gz + 0.016


def bench_printer(*, rack=False):
    """The repair bench's enclosed filament gantry and its own printed-parts tray."""
    import board_layout as bl
    import fab_chips as fc
    from printed_parts import PARTS

    name = "filament-printer"
    m,(x,y),face = srp.rack_chassis(name,"Bench filament printer",
        "Print enclosure for repair and finishing parts.",units=5,depth=.255,rated_w=75.,rack=rack)
    x0,x1,y0,y1,z0,z1 = _interior(m)
    width,depth,height = fc.PRINT_VOLUME_M
    z = (z0+z1)*.5
    bed = y0+.029
    _window(m,x,y+.013,.187,.081,.006)
    m.parts.append(_box(f"{name}.glass",(x,y+.013,face+.0012),(.186,.080,.0012),
                        "clear-polycarbonate",role="printer-window"))
    m.parts.append(_box(f"{name}.bed",(x,bed-.004,z),(width*.5,.004,depth*.5),
                        "black_anodize",role="printer-bed",print_volume_m=fc.PRINT_VOLUME_M))
    tip = _gantry(m,name,x0,x1,z-depth*.5,z+depth*.5,bed+height,(x,z))
    m.parts.extend((
        _box(f"{name}.heater",tip,(.012,.005,.008),"aluminium",role="printer-heater"),
        cbin._lathe(f"{name}.nozzle",np.asarray(tip)-[0,.010,0],Y,
                    [(0.,.0003),(.002,.002),(.009,.002)],"brass",role="extrusion-nozzle"),
        _box(f"{name}.tray",(x,y0+.008,face-.012),(.137,.006,.042),"polypropylene-black",
             role="printed-parts-tray",stock_location="drawer:PRINTED",output_pickup="Printed parts"),
        _label(f"{name}.tray_legend","PRINTED PARTS",x-.040,y0+.015,face,.0028),
    ))
    _controls(m,name,x,y-.078,face,[],[("START",False),("PAUSE",False),("SELECT",False)])
    for index,part in enumerate(PARTS.values()):
        m.parts.append(part.mesh(f"{name}.printed_{part.key}",
            (x+(index-(len(PARTS)-1)*.5)*.065,y0+.014+part.height*.5,face+.010),
            print_preset=part.key,print_label=part.label,print_tray=f"{name}.tray"))
    m.parts.append(PARTS["bracket"].mesh(f"{name}.printed_custom",(x,y0+.014,face+.04),
        print_preset="custom",print_label="Custom mesh",print_tray=f"{name}.tray"))
    design = fc.printer_machine(panel=True,networked=True)
    job = own_job("printer","motion",machine=design)
    board = bl.board_mesh(job,f"{name}.motion_board",(x0+.019,y0+.005,z0+.011),X,Y)
    board[0].attributes["pcb_machine"] = asdict(design)
    m.parts.extend(board)
    radio = own_job("printer","network",machine=design)
    m.parts.extend(bl.board_mesh(radio,f"{name}.wifi_board",(x0+.016,y0+.005,z0+.081),X,Y))
    a = (x1-.024,y1+.002,z0+.026)
    m.parts.append(_box(f"{name}.antenna_base",a,(.008,.004,.008),"black-nylon",role="antenna-base"))
    m.parts.append(cbin._lathe(f"{name}.antenna",a,Y,[(0.,.003),(.078,.002),(.084,.0)],
                             "black-nylon",role="antenna",printer_wifi_antenna={"travel_m":.081}))
    m.parts[-2].attributes.update(printer_wifi_peer=True,network_interface={"port":"radio","serves":False})
    if rack:
        back = next(part for part in m.parts if part.attributes.get("hull") == "back-panel")
        m.parts.append(duct_parts.collar(f"{name}.exhaust", (
            .10, back.position[1] + .025, back.position[2] - back.half_extent_m[2]), -Z, '4"'))
    return m


def printer_wifi_router():
    """A compact peer bridge for the vertical half-width terminal slots."""
    import board_layout as bl
    import fab_chips as fc
    import pcb
    from light_table_parts import _machine

    name = "printer-wifi"
    machine = _machine(name,"Printer Wi-Fi bridge","Layer-two Ethernet and radio peer for the bench printer.")
    machine.parts.append(_box(f"{name}.case",(0.,.093,-.048),(.026,.093,.068),"black_anodize",role="router"))
    jack = cbin.modular_jack(f"{name}.peer",(0.,.071,.021),Z,Y,positions=8)
    jack[0].attributes.update(router_peer=True,network_interface={"port":"peer","serves":False})
    machine.parts.extend(jack)
    machine.parts.append(_label(f"{name}.legend","WI-FI",-.020,.108,.021,.004))
    antenna = cbin._lathe(f"{name}.antenna",(0.,.182,-.075),Y,[(0.,.003),(.077,.002),(.082,.0)],
                         "black-nylon",role="antenna",router_wifi_peer=True)
    machine.parts.append(antenna)
    design = pcb.Machine(name,[fc.wifi_network_board(access_point=True)],[
        pcb.Connector("peer","phy.line",f"{name}.peer","rj45"),
        pcb.Connector("radio","phy.radio_rx",antenna.identity,"wifi")])
    board = bl.board_mesh(own_job("printer-wifi","network",machine=design),f"{name}.board",(-.021,.030,-.094),Y,X)
    board[0].attributes["pcb_machine"] = asdict(design)
    machine.parts.extend(board)
    return machine


def export_printer_wifi(graph, destination, inventory, *, peer="wifi_peer"):
    """Package the real radio rows and the plug identities of their wired peer."""
    from dataclasses import replace
    import pcb

    link = next((edge for edge in graph["edges"] if edge.get(peer)),None)
    if not link:
        return None
    endpoints = (link["a"].rpartition("/")[0],link["b"].rpartition("/")[0])
    paper_peer = peer=="paper_wifi_peer"
    directory = destination/"printer-wifi"
    if paper_peer:
        directory /= "paper"
    result = {"plugs":[part["part"] for part in inventory if part.get("lead") and "/printer_wifi_peer/" in part["part"]],
              "slots":link["slots"],"boards":[]}
    for owner in endpoints:
        node = next(node for node in graph["nodes"] if node["identity"].rpartition("/")[0] == owner
                    and node.get("pcb_machine",{}).get("name") in {"filament-printer","printer-wifi","office-laser"})
        machine = pcb.machine_from_record(node["pcb_machine"])
        board = next(board for board in machine.boards if board.name == "network")
        chip = "paper_radio" if paper_peer and machine.name=="printer-wifi" else "radio"
        firmware = machine.chips()[chip]
        if paper_peer:
            firmware = replace(firmware,name="radio")
        radio = pcb.Machine("office-paper-wifi" if paper_peer else machine.name,[pcb.Board(board.name,[firmware])])
        [descriptor] = pcb.write_python_rows(radio,directory)
        result["boards"].append({"owner":node["identity"],"descriptor":descriptor.relative_to(destination).as_posix()})
        if machine.name == "office-laser":
            laser_board = next(board for board in machine.boards if board.name == "laser-engine")
            laser = pcb.Machine(machine.name,[pcb.Board(laser_board.name,laser_board.chips)])
            [paper] = pcb.write_python_rows(laser,directory)
            result["laser"] = {"owner":node["identity"],"descriptor":paper.relative_to(destination).as_posix(),
                               "separator_pad":True}
    return result


def _bottle(identity, at, height, radius, liquid_frac, liquid, cap, *, stock_location):
    """A reservoir: an HDPE bottle (translucent), its liquid inside to `liquid_frac`, its cap."""
    x, y, z = at
    shoulder = height - 0.2 * radius
    parts = [cbin._lathe(identity, (x, y, z), Y, [(0.0, 0.0), (0.0, radius), (shoulder, radius),
                                                   (height, 0.45 * radius), (height, 0.0)], "natural-nylon",
                         role="reservoir", stock_location=stock_location)]
    parts.append(cbin._lathe(f"{identity}.liquid", (x, y + 0.001, z), Y,
                             [(0.0, 0.0), (0.0, radius - 0.0015), (liquid_frac * shoulder, radius - 0.0015),
                              (liquid_frac * shoulder, 0.0)], liquid, role="liquid-surface",
                             liquid={"level": liquid_frac}))
    parts.append(cbin._lathe(f"{identity}.cap", (x, y + height, z), Y,
                             [(0.0, 0.0), (0.0, 0.5 * radius), (0.012, 0.5 * radius), (0.012, 0.0)], cap))
    return parts


# ---------------------------------------------------------------------
#  ETCHER
# ---------------------------------------------------------------------
#: what the bath holds, by the reservoir it was pumped from
BATH = {"etchant": "orange-dyed-glass", "developer": "fibre-aqua", "rinse": "clear-glass"}


def etcher(*, door_deg=55.0, mode="bath", level=0.7, head=(0.04, 0.0), liquid="etchant", boards=True):
    """The etcher, its door open `door_deg`; `mode` bath (the tank filled to `level` of its depth over the
    board) or spray (the tank drained, the spray bar on); the head at `head` (x, z offset across the board)."""
    ident = "etcher"
    units = 5
    m, (cx, cy), face = srp.rack_chassis(ident, "PCB etcher", "expose, develop, etch and rinse a board: a "
                                         "gantry head over a tank, bath or spray", units=units, depth=0.24,
                                         rated_w=60.0, rack=True, full=True)
    x0, x1, y0, y1, z0, z1 = _interior(m)
    z0 = _bulkhead(m, x0, x1, y0, y1, z0)
    half_h = 0.5 * units * lab.RACK_U
    strip = 0.040                                         # the control strip along the bottom of the panel
    wy0, wy1 = cy - half_h + strip + 0.006, cy + half_h - 0.012
    wx0, wx1 = cx - 0.205, cx + 0.205
    _window(m, 0.5 * (wx0 + wx1), 0.5 * (wy0 + wy1), 0.5 * (wx1 - wx0), 0.5 * (wy1 - wy0), 0.006)
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["etcher"] = {"mode": mode, "level": level, "door_deg": door_deg, "head": list(head),
                            "heater": {"w": 300.0, "fed": "mains, switched by its controller"}}

    # the lift-up door: smoked acrylic hinged along the window's top
    a = np.radians(door_deg)
    down = np.array([0.0, -np.cos(a), np.sin(a)])
    hinge = np.array([cx, wy1 + 0.004, face + 0.003])
    h = (wy1 - wy0) + 0.012
    nrm = np.cross(X, -down)
    m.parts.append(_box(f"{ident}.door", hinge + down * 0.5 * h, (0.5 * (wx1 - wx0) + 0.006, 0.5 * h, 0.0025),
                        "smoked-glass", role="door", axes=np.array([X, -down, nrm]),
                        hinge={"axis": "x", "open_deg": door_deg, "range_deg": [0.0, 95.0]}))
    m.parts.append(_box(f"{ident}.door_handle", hinge + down * (h - 0.004) + nrm * 0.008, (0.050, 0.004, 0.006),
                        "aluminium", role="handle", axes=np.array([X, -down, nrm])))
    for side in (-1.0, 1.0):                              # the gas struts holding it up
        m.parts.append(cbin._tube(f"{ident}.strut_{'l' if side < 0 else 'r'}",
                                  [(cx + side * 0.198, wy0 + 0.04, face + 0.004),
                                   hinge + down * 0.55 * h + X * side * 0.198 + nrm * 0.004], 0.004,
                                  "steel-plate", role="door-strut"))
    m.parts.append(_box(f"{ident}.hinge", hinge, (0.5 * (wx1 - wx0), 0.003, 0.003), "aluminium", role="hinge"))

    # the tank: clear walls, a board on its rack inside, the etchant at its level
    tx0, tx1 = x0 + 0.090, x1 - 0.030
    tz0, tz1 = z0 + 0.010, z1 - 0.030
    ty0, ty1 = y0 + 0.012, y0 + 0.085
    tc = (0.5 * (tx0 + tx1), 0.5 * (ty0 + ty1), 0.5 * (tz0 + tz1))
    thw, thh, thd = 0.5 * (tx1 - tx0), 0.5 * (ty1 - ty0), 0.5 * (tz1 - tz0)
    wall = 0.003
    for name, c, hh in (("tank_floor", (tc[0], ty0 + 0.5 * wall, tc[2]), (thw, 0.5 * wall, thd)),
                        ("tank_left", (tx0, tc[1], tc[2]), (0.5 * wall, thh, thd)),
                        ("tank_right", (tx1, tc[1], tc[2]), (0.5 * wall, thh, thd)),
                        ("tank_back", (tc[0], tc[1], tz0), (thw, thh, 0.5 * wall)),
                        ("tank_front", (tc[0], tc[1], tz1), (thw, thh, 0.5 * wall))):
        m.parts.append(_box(f"{ident}.{name}", c, hh, "clear-polycarbonate", role="tank"))
    board_y = ty0 + 0.020
    m.parts.append(_box(f"{ident}.board_rack", (tc[0], board_y - 0.004, tc[2]), (thw - 0.010, 0.002, thd - 0.010),
                        "ptfe", role="board-holder", stock_location="etcher:blanks"))
    m.parts.append(_box(f"{ident}.board", (tc[0], board_y, tc[2]), (0.085, 0.0008, 0.060), "fr4-laminate",
                        role="workpiece", workpiece={"kind": "pcb-blank", "layers": 2}))
    m.parts.append(_box(f"{ident}.board_copper", (tc[0], board_y + 0.0009, tc[2]), (0.084, 0.0001, 0.059),
                        "copper", role="workpiece"))
    depth = max((ty1 - ty0 - wall) * (level if mode == "bath" else 0.06), 0.0002)
    m.parts.append(_box(f"{ident}.etchant", (tc[0], ty0 + wall + 0.5 * depth, tc[2]),
                        (thw - wall, 0.5 * depth, thd - wall), BATH.get(liquid, "orange-dyed-glass"),
                        role="liquid-surface",
                        liquid={"what": liquid, "level": level if mode == "bath" else 0.06,
                                "rises": "pumped from its reservoir in bath mode, drained back in spray"}))
    for k, name in enumerate(("heater", "air_0", "air_1")):   # a quartz heater and two bubbler bars on the floor
        zk = tz0 + 0.012 + k * 0.4 * thd
        m.parts.append(cbin._tube(f"{ident}.{name}", [(tx0 + 0.010, ty0 + 0.006, zk), (tx1 - 0.010, ty0 + 0.006, zk)],
                                  0.002, "clear-quartz" if k == 0 else "pvc-grey-light", role="tank-fitting"))

    # the gantry over the tank, its head: UV LED bar and spray nozzles
    gx, gy, gz = _gantry(m, ident, tx0 - 0.010, tx1 + 0.010, tz0, tz1, ty1 + 0.030,
                         (tc[0] + head[0], tc[2] + head[1]))
    m.parts.append(_box(f"{ident}.head", (gx, gy - 0.004, gz), (0.018, 0.008, 0.014), "black_anodize",
                        role="tool-head", tools=["uv-exposure", "spray-bar"], job_files=["gerber"]))
    m.parts.append(_box(f"{ident}.uv_window", (gx - 0.006, gy - 0.0125, gz), (0.008, 0.0005, 0.010), "led-lens-blue",
                        role="tool", tool={"kind": "uv-exposure", "nm": 405}))
    for k in range(3):
        m.parts.append(cbin._lathe(f"{ident}.nozzle_{k}", (gx + 0.010, gy - 0.012, gz - 0.008 + k * 0.008), -Y,
                                   [(0.0, 0.0), (0.0, 0.0025), (0.005, 0.0015), (0.007, 0.0008), (0.007, 0.0)],
                                   "brass", role="tool", tool={"kind": "spray-nozzle", "on": mode == "spray"}))
    m.parts.append(cbin._tube(f"{ident}.drag_chain", [(x0 + 0.020, ty1 + 0.030, z0 + 0.02),
                                                      (x0 + 0.030, ty1 + 0.060, z0 + 0.02),
                                                      (gx - 0.020, gy + 0.040, gz - 0.010), (gx, gy + 0.010, gz)],
                              0.005, "black-nylon", role="cable-carrier", sides=8))

    # the reservoirs along the left, their lines into the tank
    for k, (name, liquid, cap, frac) in enumerate((("etchant", "orange-dyed-glass", "cable-band-red", 0.55),
                                                   ("developer", "fibre-aqua", "cable-band-blue", 0.70),
                                                   ("rinse", "clear-glass", "cable-band-white", 0.85))):
        bz = z1 - 0.030 - k * 0.055
        bx = x0 + 0.040
        m.parts += _bottle(f"{ident}.reservoir_{name}", (bx, y0 + 0.002, bz), 0.120, 0.022, frac, liquid, cap,
                           stock_location=f"{ident}:{name}")
        m.parts.append(cbin._tube(f"{ident}.line_{name}", [(bx, y0 + 0.134, bz), (bx, y0 + 0.150, bz),
                                                           (tx0 + 0.010, ty1 + 0.012, bz - 0.01),
                                                           (tx0 + 0.010, ty1 - 0.004, bz - 0.01)],
                                  0.0025, "pvc-grey-light", role="fluid-line", fluid={"from": name, "to": "tank"}))
    m.parts.append(_box(f"{ident}.pump", (x0 + 0.040, y0 + 0.020, z0 + 0.025), (0.022, 0.018, 0.030),
                        "polypropylene-black", role="pump", pump={"lifts": "etchant", "mode": mode}))

    # the control strip
    _controls(m, ident, cx, cy - half_h + 0.5 * strip + 0.002, face,
              knobs=[("TEMP", 0.6), ("TIME", 0.35)],
              buttons=[("EXPOSE", False), ("DEVELOP", False), ("ETCH", True), ("RINSE", False), ("DRAIN", False)],
              lcd=[f"{mode.upper()} 45C  LVL {int(level * 100)}%", "ETCH 06:40 /12:00"])
    duct_parts.fit_vent(m)
    server_parts.fit_rj45(m)
    if boards:
        own_boards(m, "etcher")
    m.parts.append(_label(f"{ident}.name", "ETCHER", cx - 0.185, cy - half_h + 0.5 * strip, face, 0.0036))
    return m


# ---------------------------------------------------------------------
#  ASSEMBLER
# ---------------------------------------------------------------------
def assembler(*, head=(0.02, 0.0), tool="pick", down=1.0, spindle=False, reels=None, boards=True, ring=False):
    """The open-bay gantry: tape-reel feeders at its left, the board clamped on its tooling plate, the head
    at `head` (x, z over the plate) with `tool` lowered (pick, solder or print)."""
    ident = "assembler"
    units = 4
    m, (cx, cy), face = srp.rack_chassis(ident, "Assembly gantry", "pick and place, solder and print: one "
                                         "head, three tools, over a tooling plate", units=units, depth=0.24,
                                         rated_w=120.0, rack=True, full=True)
    x0, x1, y0, y1, z0, z1 = _interior(m)
    z0 = _bulkhead(m, x0, x1, y0, y1, z0)
    half_h = 0.5 * units * lab.RACK_U
    strip = 0.034
    wy0, wy1 = cy - half_h + strip + 0.004, cy + half_h - 0.008
    _window(m, cx, 0.5 * (wy0 + wy1), 0.205, 0.5 * (wy1 - wy0), 0.004)
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["assembler"] = {"tools": ["pick", "solder", "print", "drill"], "tool": tool, "head": list(head)}

    # the tooling plate and the board clamped on it
    px0, px1 = x0 + 0.110, x1 - 0.020
    pc = (0.5 * (px0 + px1), y0 + 0.010, 0.5 * (z0 + z1) + 0.02)
    m.parts.append(_box(f"{ident}.plate", pc, (0.5 * (px1 - px0), 0.004, 0.5 * (z1 - z0) - 0.04), "aluminium",
                        role="tooling-plate"))
    by = pc[1] + 0.006
    m.parts.append(_box(f"{ident}.board", (pc[0], by, pc[2]), (0.085, 0.0008, 0.060), "fr4-laminate",
                        role="workpiece", workpiece={"kind": "pcb", "stage": "populating"}))
    for k, (dx, dz, hx, hz) in enumerate(((-0.050, 0.020, 0.009, 0.004), (-0.010, 0.020, 0.012, 0.006),
                                          (0.035, -0.015, 0.006, 0.006), (-0.040, -0.030, 0.004, 0.002),
                                          (0.050, 0.030, 0.004, 0.002))):
        m.parts.append(_box(f"{ident}.placed_{k}", (pc[0] + dx, by + 0.0018, pc[2] + dz), (hx, 0.001, hz),
                            "black_matte_paint", role="component"))
    for side in (-1.0, 1.0):                              # the board clamps
        m.parts.append(_box(f"{ident}.clamp_{'l' if side < 0 else 'r'}", (pc[0] + side * 0.092, by + 0.003, pc[2]),
                            (0.006, 0.004, 0.040), "black_anodize", role="clamp"))

    # the feeders: tape reels standing in a row at the left, their tapes out to the plate
    for k in range(4):
        fz = z1 - 0.030 - k * 0.040
        rx = x0 + 0.050
        m.parts.append(cbin._lathe(f"{ident}.reel_{k}", (rx - 0.004, y0 + 0.060, fz), X,
                                   [(0.0, 0.0), (0.0, 0.045), (0.008, 0.045), (0.008, 0.0)], "clear-polycarbonate",
                                   role="feeder-reel", feeder={"slot": k + 1, "pitch_mm": 4}))
        r = {"left": 1.0, "turn": 0.0, "ready": True} if reels is None else \
            reels.get(k + 1, {"left": 0.0, "turn": 0.0, "ready": False})     # an empty slot: a bare reel
        coil = math.sqrt(0.010 ** 2 + r["left"] * (0.040 ** 2 - 0.010 ** 2))    # the tape wound on: area by count
        m.parts.append(cbin._lathe(f"{ident}.reel_{k}_tape", (rx - 0.0035, y0 + 0.060, fz), X,
                                   [(0.0, 0.0), (0.0, coil), (0.007, coil), (0.007, 0.0)], "black_matte_paint"))
        a = r["turn"]                                      # the hub's spoke turns with the tape fed off it
        m.parts.append(_box(f"{ident}.reel_{k}_spoke", (rx + 0.0045, y0 + 0.060 + 0.024 * math.cos(a),
                                                         fz + 0.024 * math.sin(a)),
                            (0.0006, 0.024, 0.002), "white-enamel", role="reel-spoke",
                            axes=((1.0, 0.0, 0.0), (0.0, math.cos(a), math.sin(a)),
                                  (0.0, -math.sin(a), math.cos(a)))))
        if r["ready"]:                                     # a part sitting in the pickup pocket
            m.parts.append(_box(f"{ident}.pocket_{k}", (rx + 0.078, y0 + 0.0298, fz), (0.0015, 0.0008, 0.0012),
                                "black_matte_paint", role="pocket-part"))
        m.parts.append(_box(f"{ident}.feeder_{k}", (rx + 0.040, y0 + 0.018, fz), (0.042, 0.010, 0.005), "aluminium",
                            role="feeder", stock_location=f"reel:{k + 1}"))
        m.parts.append(_box(f"{ident}.tape_{k}", (rx + 0.040, y0 + 0.0285, fz), (0.042, 0.0005, 0.004),
                            "black_matte_paint"))

    # the gantry and the head with its three tools
    gx, gy, gz = _gantry(m, ident, x0 + 0.004, x1 - 0.004, z0 + 0.01, z1 - 0.01, y1 - 0.075,
                         (pc[0] + head[0], pc[2] + head[1]), carriage_drop=0.0)
    # every tool rides up at 12 mm; the selected one is let down `down` of its 18 mm stroke
    k_tool = ("pick", "solder", "print", "drill").index(tool)
    drop = tuple(0.012 + (0.018 * float(down) if k == k_tool else 0.0) for k in range(4))
    m.parts.append(_box(f"{ident}.head", (gx, gy - 0.010, gz), (0.030, 0.012, 0.014), "black_anodize",
                        role="tool-head", tools=["pick", "solder", "print", "drill"],
                        job_files=["excellon", "centroid", "bom"]))
    # the drill: a small spindle beside the three tools, a carbide bit in its collet
    top = np.array([gx + 0.025, gy - 0.022, gz])
    reach = drop[3]
    m.parts.append(cbin._lathe(f"{ident}.tool_drill", top, -Y,
                               [(0.0, 0.0), (0.0, 0.0050), (reach - 0.008, 0.0050), (reach - 0.008, 0.0016),
                                (reach - 0.002, 0.0005), (reach, 0.0003), (reach, 0.0)], "steel-plate", role="tool",
                               tool={"kind": "drill-spindle", "bit_mm": 0.8, "down": tool == "drill",
                                     "spinning": bool(spindle)}))
    for k, (name, dx) in enumerate((("pick", -0.020), ("solder", -0.006), ("print", 0.008))):
        top = np.array([gx + dx, gy - 0.022, gz])
        reach = drop[k]
        if name == "pick":
            m.parts.append(cbin._lathe(f"{ident}.tool_pick", top, -Y,
                                       [(0.0, 0.0), (0.0, 0.003), (reach - 0.004, 0.003), (reach - 0.004, 0.0012),
                                        (reach, 0.0008), (reach, 0.0)], "steel-plate", role="tool",
                                       tool={"kind": "vacuum-pick", "down": tool == name}))
        elif name == "solder":
            m.parts.append(cbin._lathe(f"{ident}.tool_solder", top, -Y,
                                       [(0.0, 0.0), (0.0, 0.0045), (reach - 0.010, 0.0045), (reach - 0.010, 0.0020),
                                        (reach - 0.002, 0.0012), (reach, 0.0003), (reach, 0.0)], "nickel-plate",
                                       role="tool", tool={"kind": "soldering-iron", "down": tool == name}))
        else:
            m.parts.append(cbin._lathe(f"{ident}.tool_print", top, -Y,
                                       [(0.0, 0.0), (0.0, 0.006), (reach - 0.008, 0.006), (reach - 0.008, 0.0035),
                                        (reach - 0.002, 0.0025), (reach, 0.0004), (reach, 0.0)], "brass",
                                       role="tool", tool={"kind": "hot-end", "down": tool == name}))
    m.parts.append(cbin._lathe(f"{ident}.solder_spool", (x1 - 0.040, y1 - 0.020, z0 + 0.06), X,
                               [(0.0, 0.0), (0.0, 0.022), (0.004, 0.022), (0.004, 0.012), (0.022, 0.012),
                                (0.022, 0.022), (0.026, 0.022), (0.026, 0.0)], "nickel-plate", role="consumable",
                               consumable="solder wire"))
    m.parts.append(cbin._tube(f"{ident}.solder_feed", [(x1 - 0.030, y1 - 0.008, z0 + 0.06),
                                                       (gx + 0.010, gy + 0.020, gz - 0.02), (gx + 0.003, gy - 0.030, gz)],
                              0.0005, "nickel-plate", role="consumable"))
    _controls(m, ident, cx, cy - half_h + 0.5 * strip + 0.001, face,
              knobs=[("SPEED", 0.5), ("IRON", 0.7)],
              buttons=[("HOME", False), ("DRILL", tool == "drill"), ("PICK", tool == "pick"),
                       ("SOLDER", tool == "solder"), ("PRINT", tool == "print"), ("HOLD", False)],
              lcd=[f"{tool.upper():6s} X{head[0] * 1000:+.0f} Z{head[1] * 1000:+.0f}", "PART 23/61  U4"])
    duct_parts.fit_vent(m, from_right=0.122)   # its run beside the etcher's
    server_parts.fit_rj45(m)
    if boards:
        own_boards(m, "assembler", ring=ring)
        if not ring:
            _fit_assembler_timing_card(m)
    m.parts.append(_label(f"{ident}.name", "ASSEMBLY", cx - 0.180, cy - half_h + 0.5 * strip, face, 0.0034))
    return m


# ---------------------------------------------------------------------
#  WINDER
# ---------------------------------------------------------------------
#: the hook-up wire on its spools: colour band, gauge
SPOOLS = (("cable-band-red", 22), ("cable-band-black", 22), ("cable-band-yellow", 22), ("cable-band-green", 22),
          ("cable-band-blue", 22), ("cable-band-white", 22), ("cable-band-orange", 24), ("cable-band-violet", 24))


#: The winder's job loadouts: the spools a job needs, changed onto the bar's holders. Thicker wire comes on bigger
#: spools, fewer to the bar; the head strips longer for it. name: (spools (colour band, AWG), the spool's flange
#: radius and width in m, the head's strip length in mm). The cut-strip head is rated down to 8 AWG (8.4 mm^2), as a
#: benchtop cut-strip machine is; heavier cable is bought by the reel.
LOADOUTS = {
    "hook-up": (SPOOLS, 0.021, 0.036, 6),
    "power": ((("cable-band-red", 14), ("cable-band-black", 14), ("cable-band-red", 12), ("cable-band-black", 12),
               ("cable-band-green", 12), ("cable-band-white", 12)), 0.030, 0.052, 10),
    "heavy": ((("cable-band-red", 10), ("cable-band-black", 10), ("cable-band-red", 8), ("cable-band-black", 8)),
              0.038, 0.080, 16),
}
HEAD_MAX_GAUGE = 8


def winder(*, loadout="hook-up", spools=None, feeding=2, length_mm=150, tray_out=0.10):
    """The rack cable factory: a bar out front with the `loadout`'s spools on it (LOADOUTS), the `feeding` spool's wire
    down through the straightener into the cut-strip head, its tray pulled out `tray_out` m with cut wires in it."""
    load_spools, flange_r, spool_w, strip_mm = LOADOUTS[loadout]
    spools = load_spools if spools is None else spools
    if any(gauge < HEAD_MAX_GAUGE for _, gauge in spools):
        raise ValueError(f"The winder's head strips no heavier than {HEAD_MAX_GAUGE} AWG")
    feeding = min(feeding, len(spools) - 1)
    ident = "winder"
    units = 3
    m, (cx, cy), face = srp.rack_chassis(ident, "Wire winder", "a rack cable factory: spools on a bar, "
                                         "straighten, measure, cut and strip", units=units, depth=0.18,
                                         rated_w=60.0, rack=True)
    half_h = 0.5 * units * lab.RACK_U
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["winder"] = {"loadout": loadout, "spools": [list(s) for s in spools], "feeding": feeding,
                              "length_mm": length_mm, "strip_mm": strip_mm, "head_max_awg": HEAD_MAX_GAUGE}
    bar_y, bar_z = cy + half_h - 0.024, face + 0.045
    for side in (-1.0, 1.0):                             # the bar's brackets off the panel
        m.parts.append(_box(f"{ident}.bracket_{'l' if side < 0 else 'r'}", (cx + side * 0.198, bar_y, face + 0.025),
                            (0.003, 0.014, 0.025), "steel-plate", role="bracket"))
    m.parts.append(cbin._tube(f"{ident}.bar", [(cx - 0.202, bar_y, bar_z), (cx + 0.202, bar_y, bar_z)], 0.005,
                              "steel-plate", role="spool-bar", sides=16))
    pitch = 0.380 / len(spools)
    feed_at = None
    for k, (mat, gauge) in enumerate(spools):
        sx = cx - 0.190 + (k + 0.5) * pitch
        # the spool on its holder: two flanges round a core, the wire wound between them
        w, r, core = min(spool_w, 0.95 * pitch), flange_r, 0.43 * flange_r
        m.parts.append(cbin._lathe(f"{ident}.spool_{k}", (sx - 0.5 * w, bar_y, bar_z), X,
                                   [(0.0, 0.0055), (0.0, r), (0.003, r), (0.003, core), (w - 0.003, core),
                                    (w - 0.003, r), (w, r), (w, 0.0055)], "black-nylon",
                                   role="spool", spool={"wire": mat, "awg": gauge, "loadout": loadout}))
        m.parts.append(cbin._lathe(f"{ident}.spool_{k}_wire", (sx - 0.5 * w + 0.003, bar_y, bar_z), X,
                                   [(0.0, core), (0.0, 0.81 * r), (w - 0.006, 0.81 * r), (w - 0.006, core)], mat))
        if k == feeding:
            feed_at = sx
    fx = feed_at
    head_y = cy - half_h + 0.040
    m.parts.append(_box(f"{ident}.straightener", (fx, cy - 0.006, face + 0.016), (0.012, 0.020, 0.012), "aluminium",
                        role="straightener"))
    for k in range(3):
        m.parts.append(cbin._lathe(f"{ident}.roller_{k}", (fx - 0.006, cy + 0.006 - k * 0.012, face + 0.030), X,
                                   [(0.0, 0.0), (0.0, 0.005), (0.012, 0.005), (0.012, 0.0)], "ivory-nylon"))
    m.parts.append(cbin._tube(f"{ident}.feed_wire", [(fx, bar_y - 0.017, bar_z), (fx, cy + 0.016, face + 0.030),
                                                     (fx, head_y + 0.014, face + 0.026)], 0.0006,
                              spools[feeding][0], role="wire"))
    m.parts.append(_box(f"{ident}.cut_head", (fx, head_y, face + 0.018), (0.018, 0.012, 0.016), "black_anodize",
                        role="cut-strip-head", tool={"kind": "cut-strip", "strip_mm": strip_mm, "max_awg": HEAD_MAX_GAUGE}))
    m.parts.append(_box(f"{ident}.blade_guard", (fx, head_y - 0.008, face + 0.035), (0.012, 0.003, 0.002),
                        "clear-polycarbonate"))
    # the tray, pulled out under the head, its cut wires
    ty = cy - half_h + 0.010
    m.parts.append(_box(f"{ident}.tray", (cx + 0.02, ty, face + 0.5 * tray_out), (0.150, 0.0015, 0.5 * tray_out),
                        "steel-plate", role="tray", slide={"out_m": tray_out}))
    for side in (-1.0, 1.0):
        m.parts.append(_box(f"{ident}.tray_lip_{'l' if side < 0 else 'r'}",
                            (cx + 0.02 + side * 0.150, ty + 0.007, face + 0.5 * tray_out), (0.0015, 0.007, 0.5 * tray_out),
                            "steel-plate"))
    m.parts.append(_box(f"{ident}.tray_lip_front", (cx + 0.02, ty + 0.007, face + tray_out), (0.150, 0.007, 0.0015),
                        "steel-plate"))
    rng = np.random.default_rng(7)
    for k in range(9):
        z = face + 0.015 + 0.07 * rng.random() * tray_out / 0.10
        x = cx + 0.02 + 0.10 * (rng.random() - 0.5)
        a = 0.3 * (rng.random() - 0.5)
        d = np.array([np.cos(a), 0.0, np.sin(a)]) * 0.5 * length_mm / 1000
        c = np.array([x, ty + 0.002 + 0.0007 * k, z])
        m.parts.append(cbin._tube(f"{ident}.cut_{k}", [c - d, c + d], 0.0007, spools[feeding][0], role="wire"))
        for e in (-1, 1):                                 # the stripped ends
            m.parts.append(cbin._tube(f"{ident}.cut_{k}_end_{e + 1}", [c + e * d, c + e * d * (1 + 6 / length_mm * 2)],
                                      0.0004, "copper", role="wire"))
    # its display and keys, right of the head
    _controls(m, ident, cx, cy - 0.012, face, knobs=[("STRIP", 0.4)], buttons=[("CUT", True), ("FEED", False)],
              lcd=[f"LEN {length_mm:4d} MM AWG{spools[feeding][1]}", "COUNT   9 / 24"])
    server_parts.fit_rj45(m)
    m.parts.append(_label(f"{ident}.name", "WIRE", cx - 0.190, cy - 0.036, face, 0.0034))
    return m


def coil_winder_module():
    """The wire winder's coil module, racked under it (4U): a faceplate spindle carrying the winding form out past
    the rack face, a traverse laying magnet wire from a tensioned spool, the tailstock on its slide, a turn counter.
    Winds a generator head's stator coils on forms up to 600 mm across, in front of the rack."""
    ident = "coil_winder"
    units = 4
    m, (cx, cy), face = srp.rack_chassis(ident, "Coil winder", "the wire winder's coil module: faceplate spindle, "
                                         "traverse, tensioner and turn counter", units=units, depth=.30,
                                         rated_w=400.0, rack=True)
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["coil_winder"] = {"max_form_mm": 600, "rpm_max": 600, "wire": "magnet-wire-awg18"}
    m.parts.append(cbin._lathe(f"{ident}.spindle", (cx - .12, cy, face), (0, 0, 1),
                               [(0, 0), (0, .028), (.25, .028), (.25, 0)], "steel-plate", role="winding-spindle",
                               spindle={"max_form_mm": 600, "rpm_max": 600}))
    m.parts.append(cbin._lathe(f"{ident}.faceplate", (cx - .12, cy, face + .25), (0, 0, 1),
                               [(0, 0), (0, .09), (.015, .09), (.015, 0)], "steel-plate", role="faceplate"))
    m.parts.append(_box(f"{ident}.traverse", (cx + .07, cy + .05, face + .06), (.10, .010, .012), "aluminium",
                        role="wire-traverse"))
    m.parts.append(_box(f"{ident}.tensioner", (cx + .15, cy - .03, face + .03), (.025, .03, .015),
                        "black_matte_paint", role="wire-tensioner"))
    m.parts.append(cbin._lathe(f"{ident}.supply_spool", (cx + .15, cy - .03, face + .05), (0, 0, 1),
                               [(0, 0), (0, .035), (.05, .035), (.05, 0)], "copper", role="spool",
                               spool={"wire": "magnet-wire-awg18"}))
    _controls(m, ident, cx + .05, cy - .05, face, knobs=[("RPM", 0.3)], buttons=[("RUN", False), ("STOP", True)],
              lcd=["TURNS 00000 / 00042", "FORM  600 MM"])
    m.parts.append(_label(f"{ident}.name", "COIL", cx - .190, cy - .07, face, 0.0034))
    return m


# ---------------------------------------------------------------------
#  THE RACK
# ---------------------------------------------------------------------
def fabricator_rack(*, cabled=True, server_disk_image=None, power_drop=None, assembler_ring=False,
                    rack_printer=False):
    """The fabricator rack, bottom up: finished-work pickup, the lithium UPS (the rack's strip on its
    battery-backed outlets), the etcher, a vented blank over it, the assembler, the fume extractor, the hopper bins,
    the server, the switched PDU, the winder, the chip programmer, the switch, the RJ45 patch panel, the console
    shelf; every networked machine on the switch (network.fabricator_network)."""
    import chip_programmer
    import fab_support
    import network
    import ups_parts
    from light_table_scene import Placement, compose
    from light_table_parts import _machine

    peer_port = len(network.FABRICATOR)+1
    switch = network.fabricator_network()[1]
    switch.plug(peer_port,"printer_wifi.peer")

    def accessories(doc):
        screen = next(n for n in doc["nodes"] if n["identity"].startswith("console/") and n.get("part_role") == "monitor")
        x,y,z = screen["reference_position"]
        slots = _machine("terminal-mounts","Vertical terminal mounts","Paired half-width accessory slots.")
        for side in (-1,1):
            for edge in (-1,1):
                slots.parts.append(_box(f"terminal-mounts.{side}.{edge}",(x+side*.174+edge*.028,y,z-.05),
                                         (.003,.103,.060),"black_anodize",role="half-width-mount"))
        router = Placement("printer_wifi",printer_wifi_router(),(x+.174,y-.088,z))
        mounted = [Placement("terminal_mounts",slots,(0.,0.,0.)),router]
        if not cabled:
            return mounted
        wired = {**doc,"nodes":[*doc["nodes"],*compose([router])["nodes"]]}
        exhaust = duct_parts.fume_run(wired)
        if rack_printer:
            exhaust += duct_parts.fume_run(wired, collar_of="filament_printer", placement="printer_exhaust",
                                          printed_adapter=True)
        return [*mounted,*rack_network.cabling(doc),*exhaust,
                rack_network.peer_cable(wired,"printer_wifi_peer","printer_wifi",peer_port)]

    rows = [[("etcher", etcher())], [("vent_blank", fab_support.blank(1, vented=True))],
            [("assembler", assembler(ring=assembler_ring))], [("fume", fab_support.fume_extractor())],
            [("hoppers", fab_support.hopper_bins())],
            [("server", server_parts.server(job_spooler=True, disk_image=server_disk_image))],
            [("pdu", fab_support.switched_pdu())],
            [("winder", winder())], [("coil_winder", coil_winder_module())],
            [("programmer", chip_programmer.chip_programmer(target="row",live=True))],
            [("switch", server_parts.switch(profile=switch))],
            [("patch", rack_network.patch_panel(labels=rack_network.labels()))],
            [("console", server_parts.console())]]
    if rack_printer:
        rows.insert(3, [("filament_printer", bench_printer(rack=True))])
    return crt_bench.racked_bench("fabricator-rack", "Fabricator rack",
                                  "the machines that make parts: program chips, etch boards, assemble and "
                                  "solder them, cut and strip wire; their stock in hoppers, their fumes drawn "
                                  "off; a server, a switch, a switched PDU and a console serve them, a lithium "
                                  "UPS supplies it and completed jobs go to its pickup drawer",
                                  37+fab_support.OUTPUT_BIN_UNITS+5*rack_printer, rows, [], cabled=cabled, rack_style="open",
                                  keep_order=True, floor_rows=[[("output",fab_support.output_bin())],
                                                               [("ups",ups_parts.ups("ups-1000-lfp"))]],
                                  power_drop=power_drop,
                                  extras=accessories)


def placeable_fabricator_rack(*, power_drop=None):
    """The complete rack and its printer, with an optional installed power drop."""
    return fabricator_rack(assembler_ring=True, rack_printer=True, power_drop=power_drop)


FABRICATOR_PARTS = {
    "etcher": lambda: etcher(),
    "etcher/spray": lambda: etcher(mode="spray", door_deg=0.0),
    "assembler": lambda: assembler(),
    "assembler/solder": lambda: assembler(tool="solder", head=(-0.03, 0.02)),
    "winder": lambda: winder(),
    "coil-winder": lambda: coil_winder_module(),
    "fabricator-rack": lambda: fabricator_rack(),
}


# ------------------------------------------------------------------------------------------ the machines' own boards
BOARD_BAKES = pathlib.Path(__file__).with_name("board_bakes")
_LAID = {}


def _fit_assembler_timing_card(machine, job=None):
    """Mount the standard BIOS and clock card on the rear face of the work-bay bulkhead."""
    from dataclasses import asdict

    import board_layout
    import timing_card
    from fab_process import fabricated_board_mesh

    standalone = job is None
    if standalone:
        design = timing_card.machine(crystal_hz=16_000_000, boot=True)
        job = timing_card.layout(design)
    bulkhead = next(part for part in machine.parts if part.identity == f"{machine.identity}.bulkhead")
    bx, by, bz = bulkhead.position
    hx, hy, hz = bulkhead.half_extent_m
    feet, thickness, margin = .006, .0016, .012
    rear = bz - hz
    x = bx - hx + margin + .001 * job.design.width
    y = by + hy - margin - .001 * job.design.height
    z = rear - feet - thickness
    name = f"{machine.identity}.timing_card"
    normal = (0., 0., -1.)
    board_mesh = board_layout.board_mesh if standalone else fabricated_board_mesh
    parts = board_mesh(job, name, (x, y, z), (-1., 0., 0.), (0., 1., 0.))
    if standalone:
        parts[0].attributes["pcb_machine"] = asdict(design)
    for index, hole in enumerate(part for part in job.design.components if part.kind == "mount-hole"):
        px, py = x - .001 * hole.at[0], y + .001 * hole.at[1]
        parts.append(standoff(f"{name}.foot_{index}", (px, py, rear), normal, feet))
        parts.append(pan_screw(f"{name}.screw_{index}", (px, py, z), normal))
    machine.parts.extend(parts)


#: bump when board_layout or board_from_pcb lays boards out differently, so cached layouts are redone
LAYOUT_VERSION = 2                          # 2: grounded mounting holes


def own_job(kind, board, *, machine=None):
    """A fabricator machine's own board, packed and routed from its pcb.Machine (board_from_pcb.lay_out): the
    same layout the fabricator fabricates for it. Cached by the board's netlist, in memory and on disk."""
    import hashlib
    import pickle
    import board_from_pcb as bp
    import fab_chips as fc
    if machine is None:
        machine = {"etcher": fc.etcher_machine, "assembler": fc.assembler_machine}[kind]()
    # Panel controls on otherwise unconnected firmware inputs use the same
    # J_IO conductors as those inputs do in the standalone board.
    key = hashlib.sha1(repr((LAYOUT_VERSION,kind,board,machine)).encode()).hexdigest()[:16]
    if key in _LAID:
        return _LAID[key]
    path = BOARD_BAKES / f"{kind}-{board}-{key}.pkl"
    if path.exists():
        job = pickle.loads(path.read_bytes())
    else:
        job = bp.lay_out(machine, board)
        BOARD_BAKES.mkdir(exist_ok=True)
        path.write_bytes(pickle.dumps(job))
    _LAID[key] = job
    return job


def own_boards(m, kind, jobs=None, *, circuit=None, ring=False):
    """Stand the machine's own controller and network boards inside its back, as a card cage does: the network
    board behind its RJ45, the jack on its component side facing the panel (the panel's jack is that jack's
    face), the controller beside it facing the bay, the 10-way ribbon between their J1 headers. The stand-in
    network card goes. `jobs`: (network, controller) laid out elsewhere, for a machine that isn't a fab machine
    (the chip programmer)."""
    import board_layout as bl
    import fab_chips as fc
    import pcb
    from board_from_pcb import conductors
    from fab_process import fabricated_board_mesh

    if circuit is None and jobs is None:
        circuit = {"etcher": fc.etcher_machine, "assembler": fc.assembler_machine}[kind]()
        wired = {reader for card in circuit.boards for trace in card.traces for reader in trace.readers}
        inputs = {pin.name for pin in circuit.chips()["firmware"].pins
                  if pin.direction == "in" and f"firmware.{pin.name}" not in wired}
        controls = {pin: f"firmware.{pin}" for pin in inputs}
        if kind == "assembler":
            controls["hold"] = "motion.hold"
            controls["iron"] = "cam.iron"
        for part in m.parts:
            if part.part_role not in {"control-knob", "control-button"}:
                continue
            setting = part.attributes.get("setting", "")
            pin = "print_" if setting == "print" else setting
            if pin in controls:
                circuit.connectors.append(pcb.Connector(setting,controls[pin],part.identity,"panel-control"))
    if circuit is not None:
        if ring:
            import assembler_ring

            assembler_ring.connect(circuit)
        pcb.plan(pcb.Bench([circuit]))
    port = next(p for p in m.parts if (p.attributes or {}).get("network_interface"))
    stand_in = f"{m.identity}.{port.attributes['network_interface']['port']}_"
    m.parts = [p for p in m.parts if not (p.identity.startswith(stand_in) and
                                          p.identity[len(stand_in):].split("_")[0] in
                                          ("board", "magnetics", "phy", "rest", "crystal", "cap"))]
    net, ctl = jobs if jobs is not None else (own_job(kind, card, machine=circuit) for card in ("network", "controller"))
    for contact in circuit.panel_controls().values() if circuit is not None else ():
        chip = contact["chip"]
        pin = circuit.chips()[chip].pin(contact["pin"])
        for conductor in conductors(pin):
            if not any(ref == "J_IO" for ref, _ in ctl.design.nets.get(f"{chip}.{conductor}", ())):
                raise ValueError(f"{kind}: no controller I/O contact for {conductor}")
    jx, jy, back = port.position
    gap = back + 0.0215                                    # the board behind the jack's 21 mm body
    j2 = next(c for c in net.design.components if c.footprint.name.startswith("RJ45"))
    # the network board faces the panel: x along -X, y up, its top face toward -Z
    n_origin = (jx + 1e-3 * j2.at[0], jy - 1e-3 * j2.at[1], gap)
    network_name = f"{m.identity}.network_board"
    if ring:
        network = fabricated_board_mesh(net, network_name, n_origin, (-1., 0., 0.), (0., 1., 0.))
        jack = f"{network_name}.{j2.ref}"
        # The authored panel jack is the same component, with its live network contact.
        network = [part for part in network if part.identity not in (jack, jack + "_mouth")]
    else:
        refs = {c.ref for c in net.design.components} - {j2.ref}
        network = bl.board_mesh(net, network_name, n_origin, (-1., 0., 0.), (0., 1., 0.),
                                placed=refs, soldered=refs, silkscreen=True)
    m.parts.extend(network)
    # the controller beside it, toward the left, facing the bay, in front of anything standing off the back
    # inside its outline (a fan, a duct collar) on 12 mm standoffs' worth of clearance
    left = n_origin[0] - 1e-3 * net.design.width - 0.012
    cx0, cy0 = left - 1e-3 * ctl.design.width, jy - 0.5e-3 * ctl.design.height
    cx1, cy1 = left, cy0 + 1e-3 * ctl.design.height
    # keep clear of the vent's duct to the work bed: drop the board under it if the bay is tall enough
    floor = min((p.position[1] - p.half_extent_m[1] for p in m.parts if p.identity == f"{m.identity}.bulkhead"),
                default=None)
    for d in (p for p in m.parts if p.part_role == "vent-duct"):
        dx, dy = d.position[0], d.position[1]
        hx, hy = d.half_extent_m[0], d.half_extent_m[1]
        if dx + hx > cx0 and dx - hx < cx1 and dy + hy > cy0 and dy - hy < cy1:
            top = dy - hy - 0.004
            if floor is not None and top - 1e-3 * ctl.design.height >= floor + 0.008:
                cy0, cy1 = top - 1e-3 * ctl.design.height, top
    clear = gap + 0.004
    for p in m.parts:
        if (p.attributes or {}).get("hull") or ".network_board" in p.identity or p.part_role == "vent-duct":
            continue
        x, y, z = p.position
        ex, ey, ez = p.half_extent_m
        if x + ex > cx0 and x - ex < cx1 and y + ey > cy0 and y - ey < cy1 and z - ez < back + 0.06 and z + ez > back - 0.002:
            clear = max(clear, z + ez + 0.012)
    c_origin = (cx0, cy0, clear)
    controller_name = f"{m.identity}.controller_board"
    if ring:
        controller = fabricated_board_mesh(ctl, controller_name, c_origin, (1., 0., 0.), (0., 1., 0.))
    else:
        controller = bl.board_mesh(ctl, controller_name, c_origin, (1., 0., 0.), (0., 1., 0.), silkscreen=True)
    controller[0].attributes["pcb_machine"] = asdict(circuit)
    m.parts.extend(controller)

    def j1(job, origin, u):
        c = next(c for c in job.design.components if c.ref == "J1")
        return (origin[0] + u * 1e-3 * c.at[0], origin[1] + 1e-3 * c.at[1])
    (ax_, ay), (bx, by) = j1(net, n_origin, -1.0), j1(ctl, c_origin, 1.0)
    zr = gap + 0.009                                       # over the headers, in the gap between the boards
    mx, my = 0.5 * (ax_ + bx), 0.5 * (ay + by)
    ln = math.hypot(ax_ - bx, ay - by)
    ang = math.atan2(ay - by, ax_ - bx)
    m.parts.append(_box(f"{m.identity}.board_ribbon", (mx, my, zr), (0.5 * ln, 0.0064, 0.0004), "ribbon-grey",
                        role="ribbon", axes=((math.cos(ang), math.sin(ang), 0.0), (-math.sin(ang), math.cos(ang), 0.0),
                                             (0.0, 0.0, 1.0)), ribbon={"ways": 10, "from": "network.J1",
                                                                       "to": "controller.J1"}))
    if ring:
        stack = own_job(kind, "stack-card", machine=circuit)
        timing = own_job(kind, "main", machine=circuit)
        _fit_assembler_timing_card(m, timing)
        assembler_ring.mount(m, circuit, {"controller": ctl, "network": net, "stack-card": stack, "main": timing})
    return m


# ------------------------------------------------------------------------- boards on boards
def standoff(identity, at, axis, length, *, thread="M3"):
    """A brass hex standoff (female both ends) from `at` along `axis`: plated, so it carries the boards' ground
    through their mounting holes."""
    return cbin._lathe(identity, tuple(at), tuple(axis), [(0.0, 0.0), (0.0, 0.00275), (length, 0.00275),
                                                          (length, 0.0)], "brass", role="standoff", segments=6,
                       standoff={"thread": thread, "length_m": round(length, 4), "grounds": True})


def pan_screw(identity, at, axis):
    """An M3 pan-head screw's head seated at `at`, its shank going along -`axis` into the hole."""
    return cbin._lathe(identity, tuple(at), tuple(axis), [(0.0, 0.0), (0.0, 0.0028), (0.0012, 0.0027),
                                                          (0.0021, 0.0018), (0.0021, 0.0)], "nickel-plate",
                       role="fastener", fastener={"thread": "M3", "head": "pan"})


def board_stack(machine, mother, daughter, *, origin=(0.0, 0.0, 0.0), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, -1.0),
                feet=0.006, identity=None):
    """`daughter` joined to `mother` by their board-to-board link (pcb.Ribbon kind card-edge or mezzanine) with
    no cable: both laid out (board_from_pcb.lay_out), the mother at `origin` (lower left, x along u, y along v),
    on `feet` standoffs at its holes. A mezzanine daughter stacks over it on brass standoffs through both boards'
    aligned grounded holes, its header in the mother's socket; a card stands in the mother's edge socket at
    right angles, its gold fingers in the slot. Returns (parts, mother_job, daughter_job)."""
    import board_from_pcb as bp
    import board_layout as bl
    rb = next(r for r in machine.ribbons if {r.a, r.b} == {mother, daughter} and r.kind in ("card-edge", "mezzanine"))
    ident = identity or machine.name
    dj = bp.lay_out(machine, daughter)
    mj = bp.lay_out(machine, mother, stacked=dj if rb.kind == "mezzanine" else None)
    u, v = np.asarray(u, float), np.asarray(v, float)
    n = np.cross(u, v)
    o = np.asarray(origin, float)
    t = 0.0016

    def on(job, org, uu, vv, x, y, z=0.0):
        nn = np.cross(uu, vv)
        return org + uu * 1e-3 * x + vv * 1e-3 * y + nn * z

    parts = bl.board_mesh(mj, f"{ident}.{mother}_board", tuple(o), tuple(u), tuple(v))
    mholes = [c.at for c in mj.design.components if c.kind == "mount-hole"]
    for k, (x, y) in enumerate(mholes):                    # the mother on its feet to the chassis
        parts.append(standoff(f"{ident}.{mother}_foot_{k}", on(mj, o, u, v, x, y, -t - feet), n, feet))
    if rb.kind == "mezzanine":
        gap = 1e-3 * (bl.SOCKET_HEIGHT + bl.HEADER_PLASTIC)
        do = o + n * (gap + t)                             # the daughter's top face over the mother's lower left
        parts += bl.board_mesh(dj, f"{ident}.{daughter}_board", tuple(do), tuple(u), tuple(v))
        for k, c in enumerate(c for c in dj.design.components if c.kind == "mount-hole"):
            x, y = c.at
            parts.append(standoff(f"{ident}.{daughter}_standoff_{k}", on(mj, o, u, v, x, y), n, gap))
            parts.append(pan_screw(f"{ident}.{daughter}_screw_{k}", on(dj, do, u, v, x, y), n))
        for k, (x, y) in enumerate(mholes):
            if not any(np.hypot(x - c.at[0], y - c.at[1]) < 0.5 for c in dj.design.components
                       if c.kind == "mount-hole"):
                parts.append(pan_screw(f"{ident}.{mother}_screw_{k}", on(mj, o, u, v, x, y), n))
    else:                                                  # the card upright in its slot
        skt = next(c for c in mj.design.components if c.footprint.name.startswith("CardEdge_Socket"))
        fng = next(c for c in dj.design.components if c.footprint.name.startswith("CardEdge_Fingers"))
        ud, vd = u, n
        nd = np.cross(ud, vd)
        slot = on(mj, o, u, v, skt.at[0], skt.at[1], 1e-3 * bl.SLOT_SEAT)
        do = slot - ud * 1e-3 * fng.at[0] + nd * 0.5 * t
        parts += bl.board_mesh(dj, f"{ident}.{daughter}_board", tuple(do), tuple(ud), tuple(vd))
        for k, (x, y) in enumerate(mholes):
            parts.append(pan_screw(f"{ident}.{mother}_screw_{k}", on(mj, o, u, v, x, y), n))
    return parts, mj, dj


def board_stack_demo(kind="assembler", link="mezzanine", pitch=1.27):
    """The machine's network board joined to its controller by `link` instead of the ribbon: a sample to look
    at and the layouts to fabricate."""
    import dataclasses
    import fab_chips as fc
    mach = {"etcher": fc.etcher_machine, "assembler": fc.assembler_machine}[kind]()
    mach.ribbons = [dataclasses.replace(r, a=r.b, b=r.a, kind=link, pitch=pitch) if {r.a, r.b} ==
                    {"network", "controller"} else r for r in mach.ribbons]
    parts, mj, dj = board_stack(mach, "controller", "network", identity=f"{kind}_{link}")
    from light_table_parts import _machine
    m = _machine(f"{kind}_{link}", f"{kind} boards on a {link} link",
                 "the network board joined to the controller with no ribbon")
    m.parts = parts
    return m, mj, dj

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("fabricator", [*FABRICATOR_PARTS, "filament-printer"], make="Studio",
                              version="1", lot="chassis-sheet-1", batch="0", made_by=manufacture.FABRICATOR["assembler"])

# the boards the fabricator server's jobs make: the etcher's bare board, then the assembler's populated one (the panel
# order card counts a job when the assembler has finished its board; each machine's output row stamps its own unit)
manufacture.declare("pcb/etched-board", make="Studio", model="pcb-board", version=str(LAYOUT_VERSION), lot="pcb-blank-1",
                    batch="0", made_by=manufacture.FABRICATOR["etcher"], revision=f"layout-{LAYOUT_VERSION}")
manufacture.declare("pcb/populated-board", make="Studio", model="populated-board", version=str(LAYOUT_VERSION),
                    lot="pcb-blank-1", batch="0", made_by=manufacture.FABRICATOR["assembler"],
                    revision=f"layout-{LAYOUT_VERSION}")
