"""The etcher's and the assembler's controller boards: their chips and the traces between them.

Each machine's behaviour is three chips in sockets on its controller board (the chip programmer can replace any of
them, in the design and in a deployed unit, with another of the same pinout):

  cam       nodus: kpath's toolpath planner. Fires when an operation is asked for: reads the job's files from the
            controller's job store (the network board put them there on PUT /job; the chip is handed the job's
            number, never the files over a wire) and writes a kpath step tape (fab_kpath), an f64 field. Nothing
            in it knows one board: it reads the drill file, the placement file, the copper's pad flashes (Gerber
            X2 TO.P), the board's edge and the feeder setup, and plans coordinated moves at the machine's limits.
  motion    nodus: kpath's step-tape runner: the tape on the machine's axes, a period at a time, exactly; stops on
            an event step and raises it until acknowledged. The same chip on both machines.
  firmware  python, scalar pins: the front panel and the sequence: a button's edge starts an operation (latching
            where the axes are and the knob settings for the planner), events are acknowledged when the sensors
            agree (a pick waits for the vacuum switch), lamps show what runs, HOLD shows a wait.

`runners(store)` gives the table's runners for the two nodus chips here (pcb.tick's direct hook), working on the
fields as they are: no packing, nothing pretending to be a Python row.

What the tools do to the workpiece is the machine's physics, not a chip (fab_process): a hole is where the bit
plunged, a part goes where the nozzle let it go.
"""
from __future__ import annotations

import csv
import io
import math
import re

import fab_kpath as kp
import pcb
from fab_firmware import (
    ASM_OPS, E_BORE, E_CUT, E_HOME, E_JOINT, E_PLACE, E_PRESS, E_TAKE,
    VACUUM_SETTLE_S, assembler_firmware,
)

# --------------------------------------------------------------------------------------------- signals
TAPE = pcb.Signal("f64", frame=120000, rate_hz=1.0, meaning="kpath-tape")   # the step tape tensor (fab_kpath)
PERIOD_S = 0.1                                       # the controller table's tick
CTRL = pcb.Signal("f64", rate_hz=1.0 / PERIOD_S, meaning="control")
INT = pcb.Signal("i32", rate_hz=1.0 / PERIOD_S, meaning="control")
BIT = pcb.Signal("bool", rate_hz=1.0 / PERIOD_S, meaning="control")


def _mail(slot):
    """Every pending order in a mailbox slot: "ticket\tbody" lines, taken all at once."""
    for line in slot.rstrip(b"\0").decode().split("\n"):
        ticket,tab,body = line.partition("\t")
        if tab:
            yield ticket,body


def _answer(slot, answers):
    """Append "ticket\tresult" lines to a reply slot the host empties after reading it."""
    escape = lambda r: str(r).replace("\\","\\\\").replace("\n","\\n")
    text = slot.rstrip(b"\0").decode() + "".join(f"{t}\t{escape(r)}\n" for t,r in answers)
    return text.encode()[:len(slot)-1].ljust(len(slot),b"\0")


def panel_order_row(drive, manifest, request, reply):
    """Prepare orders for packages that expose the preparation card on its own."""
    orders = list(_mail(request))
    if not orders:
        return request,reply

    import json
    from pathlib import Path
    from workbench import put_panel_order

    answers = []
    for ticket,machine in orders:
        try:
            order,count = put_panel_order(Path(drive.rstrip(b"\0").decode()),machine,
                                          json.loads(manifest.rstrip(b"\0")))
            answers.append((ticket,f"{count} PCB jobs prepared  {order.name[:12]}   Sheet programs ready"))
        except (OSError,ValueError,KeyError,MemoryError) as error:
            answers.append((ticket,f"Order refused: {error}"))
    return bytes(len(request)),_answer(reply,answers)


_panel_jobs = None  # The interpreter belongs to the mounted Server row.


def fabricator_jobs_row(drive, manifest, period_s, request, reply, circuit=False, stock=False):
    """Queue and clock the installed Fabricator's board orders."""
    global _panel_jobs

    orders = list(_mail(request))
    if not orders and not circuit and not stock and _panel_jobs is None:
        return bytes(384),0,request,reply

    import json
    from pathlib import Path
    from server_os import PanelJobController

    try:
        if _panel_jobs is None:
            _panel_jobs = PanelJobController(Path(drive.rstrip(b"\0").decode()),json.loads(manifest.rstrip(b"\0")))
        answers = []
        for ticket,body in orders:
            try:
                answers.append((ticket,_panel_jobs.check_circuit() if body == "circuit:check" else
                                       _panel_jobs.submit_circuit() if body == "circuit:submit" else
                                       _panel_jobs.submit(body)))
            except (OSError,ValueError,KeyError,RuntimeError,MemoryError) as error:
                answers.append((ticket,f"Fabricator: {error}"))
        reply = _answer(reply,answers)
        completed = _panel_jobs.advance(period_s)
        status = _panel_jobs.status()
    except (OSError,ValueError,KeyError,RuntimeError,MemoryError) as error:
        status = f"Fabricator: {error}"
        reply = _answer(reply,[(ticket,status) for ticket,_ in orders])
        completed = 0
    return status.encode()[:383].ljust(384,b"\0"),completed,bytes(len(request)),reply


def fabricator_pickup_row(drive, manifest, period_s, pickup_after, pickup_revision, request, reply, take, circuit_request,
                          stock_request, stock_reply, stock_arrivals=None):
    """Expose one finished workpiece and acknowledge custody of its exact revision."""
    stock = list(_mail(stock_request))
    status,completed,request,reply = fabricator_jobs_row(drive,manifest,period_s,request,reply,circuit_request,bool(stock))
    answers = []
    for ticket,command in stock:
        try:
            if _panel_jobs is None:
                raise ValueError("The Fabricator stock controller is unavailable")
            answers.append((ticket,_panel_jobs.stock_command(command)))
        except (OSError,ValueError,KeyError,RuntimeError) as error:
            answers.append((ticket,f"{error}"))
    if answers:
        stock_reply = _answer(stock_reply,answers)
    number,record = 0,{}
    taken = 0
    if _panel_jobs is not None:
        if take and _panel_jobs.collect_output(take,pickup_revision.rstrip(b"\0").decode()):
            taken = take
            completed = len(_panel_jobs.server.bus.finished_outputs)
            try:
                _panel_jobs.advance(0.)
                status = _panel_jobs.status().encode()[:383].ljust(384,b"\0")
            except OSError as error:
                status = f"Fabricator: {error}".encode()[:383].ljust(384,b"\0")
        number,record = _panel_jobs.next_output(pickup_after)

    def pack(key, size):
        return record.get(key,"").encode()[:size-1].ljust(size,b"\0")

    order = _panel_jobs.sheet_order if _panel_jobs is not None else ""
    plan = _panel_jobs.sheet_plan if _panel_jobs is not None else ""
    pcbs = _panel_jobs.pcb_plan if _panel_jobs is not None else ""
    harnesses = _panel_jobs.harness_plan if _panel_jobs is not None else ""
    result = (status,completed,number,pack("identity",96),pack("name",128),pack("fabrication_key",65),
            taken,order.encode().ljust(65,b"\0"),plan.encode().ljust(2048,b"\0"),
            pcbs.encode().ljust(8192,b"\0"),harnesses.encode().ljust(32768,b"\0"),request,reply,0,0,
            bytes(len(stock_request)),stock_reply)
    if stock_arrivals is None:    # The original order-card pinout.
        return result
    # During backpressure the existing field_mail leaves the packet in its state field.
    # Offer one full record only when that slot has been drained.
    if _panel_jobs is not None and _panel_jobs.stock_received and not stock_arrivals.rstrip(b"\0"):
        from house_stock import arrival_mail
        packet = arrival_mail(_panel_jobs.stock_received[0])
        if len(packet) < len(stock_arrivals):
            stock_arrivals = packet.ljust(len(stock_arrivals), b"\0")
            _panel_jobs.stock_received.pop(0)
    return (*result, stock_arrivals)


def fabricator_placed_pickup_row(drive, manifest, period_s, pickup_after, pickup_revision, request, reply, take,
                                 circuit_request, stock_request, stock_reply, stock_arrivals,
                                 assembler_request, assembler_reply):
    """Move the live job's firmware registers through the placed assembler's mail slots."""
    from assembler_job_io import IDLE_FRAME

    if _panel_jobs is not None:
        _panel_jobs.server.bus.assembler.firmware_reply(assembler_reply)
    result = fabricator_pickup_row(drive, manifest, period_s, pickup_after, pickup_revision, request, reply, take,
                                   circuit_request, stock_request, stock_reply, stock_arrivals)
    if _panel_jobs is not None and not any(assembler_request):
        assembler = _panel_jobs.server.bus.assembler
        if assembler.firmware_request:
            assembler_request = assembler.firmware_request
            assembler.firmware_request = b""
    return (*result, assembler_request, IDLE_FRAME)


def _lanes(x):
    """a lane pin as nodus's Python row hands it over (its packed f64 bytes) as numbers."""
    return list(pcb.unpack(x, "f64")) if isinstance(x, (bytes, bytearray)) else list(x)


def _packed(values):
    return pcb.pack([float(v) for v in values], "f64")


def LANES(n):
    return pcb.Signal("f64", lanes=n, rate_hz=1.0 / PERIOD_S, meaning="position")


# --------------------------------------------------------------------------------------------- the head as built
#: each tool's tip from the head's reference, along x (m); the head's reference sits HEAD_DZ behind the beam
TOOLS = ("pick", "solder", "print", "drill")
TOOL_DX = {"pick": -0.020, "solder": -0.006, "print": 0.008, "drill": 0.025}
HEAD_DZ = 0.016
PARK = (-0.10 - TOOL_DX["pick"], 0.04 - HEAD_DZ)     # the nozzle over the feeders' ends
UV_DX, UV_SPAN_Z = -0.006, 0.020                     # the etcher's UV window on its head, the band it covers
UV_HALF_X = 0.008                                    # the window's half width along its scan (each pass overscans it)
UV_SCAN_M_S = 0.004                                  # a point under the window gets about 4 s
ETCHER_PARK = (0.0, -0.06)
FILL_LEVEL, DOOR_OPEN = 0.7, 55.0
SOLDER_S_PAD, PRESS_S, DRY_S = 1.2, 0.6, 20.0
#: the homing cycle: each axis's home coordinate (where its half-flag switch sits), the way it seeks (0: not a
#: motor, e.g. the bath level, which its float reads), and how fast it creeps (the latch error is one period's creep)
ASM_HOMING = {"home": (PARK[0], PARK[1], 0.0), "seek_dir": (-1, 1, -1), "v_seek": (0.01, 0.01, 0.5)}
ETCH_HOMING = {"home": (DOOR_OPEN, 0.0, ETCHER_PARK[0], ETCHER_PARK[1]), "seek_dir": (1, 0, 1, -1),
               "v_seek": (10.0, 0.0, 0.01, 0.01)}
INK_SWEEP_M_S = 0.03                                 # the print head's speed while its jets fire
HOMING_BUMP = 50.0                                   # the second touch's creep is this much slower
SOAK_S = {"develop": 60.0, "rinse": 60.0}
ETCH_S_AT_45C = 480.0

ETCH_OPS = ("expose", "develop", "etch", "rinse", "drain")
ETCH_BATHS = {"develop": "developer", "etch": "etchant", "rinse": "rinse"}
RESERVOIRS = tuple(ETCH_BATHS.values())             # the etcher's tool_id when it pumps


# --------------------------------------------------------------------------------------------- reading the files
_XY = re.compile(r"X(-?\d+)Y(-?\d+)D0([123])")


def _text(text):
    return text or ""


def edge_size(edge):
    xy = [(int(m.group(1)) * 1e-6, int(m.group(2)) * 1e-6) for m in _XY.finditer(_text(edge))]
    return (max(p[0] for p in xy), max(p[1] for p in xy)) if xy else (0.0, 0.0)


CUT_BIT_MM = 1.0


def edge_cuts(edge):
    """[[(x, y) mm]]: the paths a board's shape is cut along, where its outline leaves the sides of its square blank; the bit runs
    half its width outside the outline, which goes round anticlockwise."""
    xy = [(int(m.group(1)) * 1e-6, int(m.group(2)) * 1e-6) for m in _XY.finditer(_text(edge))]
    w, h = edge_size(edge)
    out, path = [], []
    for (x0, y0), (x1, y1) in zip(xy, xy[1:]):
        length = math.hypot(x1 - x0, y1 - y0)
        if length < 1e-6:
            continue
        if any(abs(a - side) < 1e-6 and abs(b - side) < 1e-6 for a, b, side in ((x0, x1, 0.0), (x0, x1, w), (y0, y1, 0.0), (y0, y1, h))):
            path = []
            continue
        off = (0.5 * CUT_BIT_MM * (y1 - y0) / length, -0.5 * CUT_BIT_MM * (x1 - x0) / length)
        if not path:
            path = [(x0 + off[0], y0 + off[1])]
            out.append(path)
        path.append((x1 + off[0], y1 + off[1]))
    return out


def drill_hits(drill):
    """[(x, y, diameter mm)] in the drill file's order."""
    tools, tool, out = {}, None, []
    for ln in _text(drill).splitlines():
        if ln.startswith("T") and "C" in ln:
            tools[ln.split("C")[0]] = float(ln.split("C")[1])
        elif ln in tools:
            tool = ln
        elif ln.startswith("X") and "Y" in ln:
            x, y = (float(v) for v in ln[1:].split("Y"))
            out.append((x, y, tools.get(tool, 0.0)))
    return out


def placements(centroid):
    """[(ref, package, x, y)] in the placement file's order."""
    rows = list(csv.reader(io.StringIO(_text(centroid))))[1:]
    return [(r[0], r[2], float(r[3]), float(r[4])) for r in rows if r]


def pad_flashes(copper):
    """{ref: [(x, y) mm]} from the copper layer's flashes and their Gerber X2 pin attributes (TO.P)."""
    out, ref = {}, None
    for ln in _text(copper).splitlines():
        if ln.startswith("%TO.P,"):
            ref = ln[6:].split(",")[0]
        elif ln.startswith("%TD"):
            ref = None
        else:
            m = _XY.match(ln)
            if m and m.group(3) == "3" and ref:
                out.setdefault(ref, []).append((int(m.group(1)) * 1e-6, int(m.group(2)) * 1e-6))
    return out


def silk_image(silk):
    """The legend layer: (dots [(x, y, size mm)] from its flashes, strokes [((x0, y0), (x1, y1), width)] from its
    draws), apertures read from its %ADD lines."""
    sizes, size, dots, strokes, at = {}, 0.0, [], [], None
    for ln in _text(silk).splitlines():
        if ln.startswith("%ADD"):
            m = re.match(r"%ADD(\d+)([CR]),([\d.]+)", ln)
            if m:
                sizes[m.group(1)] = float(m.group(3))
        elif re.fullmatch(r"D(\d+)\*", ln) and int(ln[1:-1]) >= 10:
            size = sizes.get(ln[1:-1], 0.0)
        else:
            m = _XY.match(ln)
            if not m:
                continue
            xy = (int(m.group(1)) * 1e-6, int(m.group(2)) * 1e-6)
            if m.group(3) == "3":
                dots.append((xy[0], xy[1], size))
            elif m.group(3) == "1" and at is not None:
                strokes.append((at, xy, size))
            at = xy
    return dots, strokes


def feeder_setup(setup):
    """[(stock key, x, z)]: the feeder setup file, each place a part is taken from, in head frame (m from the
    plate's centre, the nozzle's tip)."""
    rows = list(csv.reader(io.StringIO(_text(setup))))[1:]
    return [(r[0], float(r[1]), float(r[2])) for r in rows if r]


def _tour(points):
    left, out, cur = list(points), [], (0.0, 0.0)
    while left:
        k = min(range(len(left)), key=lambda i: (left[i][0] - cur[0]) ** 2 + (left[i][1] - cur[1]) ** 2)
        cur = left.pop(k)
        out.append(cur)
    return out


def package_key(package):
    import stock
    return stock.key_of(package)


# --------------------------------------------------------------------------------------------- the planners
def _on_board(size, tool, xy):
    """(hx, hz) that puts `tool`'s tip over a board point (mm from its lower left), the board centred on the plate,
    its x across, its y toward the back."""
    w, h = size
    return {"hx": 1e-3 * (xy[0] - 0.5 * w) - TOOL_DX[tool], "hz": -1e-3 * (xy[1] - 0.5 * h) - HEAD_DZ}


def _at_source(tool, x, z):
    return {"hx": x - TOOL_DX[tool], "hz": z - HEAD_DZ}


def _plan_assembler(drill, centroid, edge, copper, setup, op, request, item, origin, speed, lim, silk="", *, iron=0.7):
    v_xy, a_xy, v_down, a_down, feed = lim
    scale = 0.25 + 1.5 * speed
    t = kp.Tape(("hx", "hz", "down"), origin, serial=request)
    name = ASM_OPS[op - 1] if 1 <= op <= len(ASM_OPS) else ""
    size = edge_size(edge)
    parts = placements(centroid)
    feeders = feeder_setup(setup)
    where = {k: (x, z) for k, x, z in feeders}
    token = {k: j for j, (k, _x, _z) in enumerate(feeders)}

    def go(target):
        t.move(target, v_xy * scale, a_xy)

    def down(to, v=None):
        t.move({"down": to}, v or v_down, a_down)

    def select(tool, mode=kp.TOOL_OFF, power=1.0):
        down(0.0)
        t.set_tool(mode=mode, tool_id=TOOLS.index(tool), power=power if mode else 0.0)

    if name == "home":
        select("pick")
        go({"hx": PARK[0], "hz": PARK[1]})
        t.event(E_HOME)
    elif name == "drill" and size[0] > 0:
        hits = drill_hits(drill)
        select("drill", kp.TOOL_SPINDLE)
        order = _tour([(x, y) for x, y, _d in hits])
        index = {(x, y): k for k, (x, y, _d) in enumerate(hits)}
        for x, y in order:
            go(_on_board(size, "drill", (x, y)))
            down(1.0, feed)                                # the plunge, at its feed
            t.event(E_BORE, index[(x, y)])
            down(0.0)
        done = 0
        for path in edge_cuts(edge):                       # the board's shape, where it is not its blank's: the bit run along it
            go(_on_board(size, "drill", path[0]))
            down(1.0, feed)
            for xy in path[1:]:
                t.move(_on_board(size, "drill", xy), feed, a_xy)
                t.event(E_CUT, done)
                done += 1
            down(0.0)
        vias = _tour([(x, y) for x, y, d in hits if abs(d - 0.5) < 1e-6])
        if vias and "rivet" in where:
            select("pick")
            for x, y in vias:
                t.set_tool(mode=kp.TOOL_VACUUM)
                go(_at_source("pick", *where["rivet"]))
                down(1.0)
                t.event(E_TAKE, token["rivet"])
                down(0.0)
                go(_on_board(size, "pick", (x, y)))
                down(1.0)
                t.dwell(PRESS_S)
                t.event(E_PRESS, index[(x, y)])
                t.set_tool(mode=kp.TOOL_OFF)
                down(0.0)
    elif name == "pick" and 0 <= item < len(parts):
        ref, package, x, y = parts[item]
        key = package_key(package)
        if key in where:
            select("pick", kp.TOOL_VACUUM)
            go(_at_source("pick", *where[key]))
            down(1.0)
            t.event(E_TAKE, token[key])
            down(0.0)
            go(_on_board(size, "pick", (x, y)))
            down(1.0)
            t.set_tool(mode=kp.TOOL_OFF)                    # vacuum off: the part let go
            t.event(E_PLACE, item)
            down(0.0)
    elif name == "print" and size[0] > 0:
        # the legend: the print head sweeps each row of the image's dots with its jets firing, then draws the
        # outlines, as an inkjet legend printer does; rows nearest first, alternate rows the other way
        dots, strokes = silk_image(silk)
        rows = {}
        for x, y, s in dots:
            rows.setdefault(round(y, 3), []).append((x, s))
        select("print")
        flip = False
        for y in sorted(rows, reverse=True):
            xs = sorted(rows[y])
            a, b = xs[0][0] - 0.5 * xs[0][1], xs[-1][0] + 0.5 * xs[-1][1]
            if flip:
                a, b = b, a
            flip = not flip
            go(_on_board(size, "print", (a, y)))
            down(1.0)
            t.set_tool(mode=kp.TOOL_INK, power=1.0)
            t.move(_on_board(size, "print", (b, y)), INK_SWEEP_M_S, a_xy)
            t.set_tool(mode=kp.TOOL_OFF, power=0.0)
            down(0.0)
        at = None
        for p0, p1, _w in strokes:
            if at != p0:
                t.set_tool(mode=kp.TOOL_OFF, power=0.0)
                down(0.0)
                go(_on_board(size, "print", p0))
                down(1.0)
                t.set_tool(mode=kp.TOOL_INK, power=1.0)
            t.move(_on_board(size, "print", p1), INK_SWEEP_M_S, a_xy)
            at = p1
        t.set_tool(mode=kp.TOOL_OFF, power=0.0)
        down(0.0)
    elif name == "solder" and 0 <= item < len(parts):
        ref = parts[item][0]
        pads = pad_flashes(copper).get(ref, [])
        select("solder", kp.TOOL_IRON, iron)
        for k, pad in enumerate(pads):
            go(_on_board(size, "solder", pad))
            down(1.0)
            t.dwell(SOLDER_S_PAD)                           # the wire feeding into the joint
            t.event(E_JOINT, item)
            down(0.0)
    return t.pack(), len(t.steps)


ASM_FILES = {"drill": ".drl", "centroid": "-pos.csv", "edge": "-Edge_Cuts.gbr", "copper": "-F_Cu.gbr",
             "silk": "-F_SilkS.gbr"}


def _plan_etcher(edge, op, request, origin, temp, lim):
    v_door, v_pump, v_head, a_head = lim
    t = kp.Tape(("door", "level", "hx", "hz"), origin, serial=request)
    name = ETCH_OPS[op - 1] if 1 <= op <= len(ETCH_OPS) else ""
    shut = lambda: t.move({"door": 0.0}, v_door, 2 * v_door)              # noqa: E731
    open_ = lambda: t.move({"door": DOOR_OPEN}, v_door, 2 * v_door)       # noqa: E731
    if name == "expose":
        w, h = (1e-3 * v for v in edge_size(edge))
        shut()
        passes = max(1, math.ceil(h / UV_SPAN_Z))
        for k in range(passes):                            # back and forth, a band a pass
            z = -h * ((k + 0.5) / passes - 0.5) - HEAD_DZ
            xs = (-0.5 * w - UV_HALF_X - UV_DX, 0.5 * w + UV_HALF_X - UV_DX)
            a, c = xs if k % 2 == 0 else xs[::-1]
            t.set_tool(mode=kp.TOOL_OFF, power=0.0)
            t.move({"hx": a, "hz": z}, v_head, a_head)
            t.set_tool(mode=kp.TOOL_UV, power=1.0)
            t.move({"hx": c}, UV_SCAN_M_S, a_head)
        t.set_tool(mode=kp.TOOL_OFF, power=0.0)
        t.move({"hx": ETCHER_PARK[0], "hz": ETCHER_PARK[1]}, v_head, a_head)
        open_()
    elif name in ETCH_BATHS:
        liquid = ETCH_BATHS[name]
        soak = (ETCH_S_AT_45C * 2.0 ** ((45.0 - (20.0 + 40.0 * temp)) / 10.0) if name == "etch" else SOAK_S[name])
        shut()
        t.set_tool(mode=kp.TOOL_PUMP, tool_id=RESERVOIRS.index(liquid), power=1.0)
        t.move({"level": FILL_LEVEL}, v_pump, 4 * v_pump)
        t.set_tool(mode=kp.TOOL_OFF, power=0.0)
        t.dwell(soak)
        if name != "rinse":                                # pumped back; the rinse stays till DRAIN
            t.set_tool(mode=kp.TOOL_PUMP, power=1.0)
            t.move({"level": 0.0}, v_pump, 4 * v_pump)
            t.set_tool(mode=kp.TOOL_OFF, power=0.0)
            open_()
    elif name == "drain":
        shut()
        t.set_tool(mode=kp.TOOL_PUMP, tool_id=RESERVOIRS.index("rinse"), power=1.0)
        t.move({"level": 0.0}, v_pump, 4 * v_pump)
        t.set_tool(mode=kp.TOOL_OFF, tool_id=0, power=1.0)   # the bubblers' air over the board
        t.dwell(DRY_S)
        t.set_tool(power=0.0)
        open_()
    return t.pack(), len(t.steps)


ETCH_FILES = {"edge": "-Edge_Cuts.gbr"}


# --------------------------------------------------------------------------------------------- the nodus chips
def home_cycle(base, switch, seeking, backing, found, fine, home, seek_dir, v_seek, period_s):
    """kpath's homing cycle (a CNC's G28), a period. Each motor axis (seek_dir +1 or -1; 0: not homed) runs to its
    home switch, a half flag that reads 1 on the home side of the axis's home position: an axis that starts on
    the flag backs off it first, then every axis creeps toward the switch at v_seek; when it trips the axis backs
    off and comes in again at v_seek / HOMING_BUMP (a second, slow touch, as GRBL and Marlin home), and when it
    trips again its position is latched to its home coordinate (the counter set; the motor does not move). The
    latch is good to one period of the slow creep. Returns (pos, busy, homed, seeking, backing, found, fine)."""
    base = list(base)
    mask = sum(1 << k for k, d in enumerate(seek_dir) if d)
    if not seeking:
        seeking, backing, found, fine = 1, int(switch) & mask, 0, 0
    for k, d in enumerate(seek_dir):
        bit = 1 << k
        if not d or found & bit:
            continue
        on = bool(int(switch) & bit)
        v = v_seek[k] / (HOMING_BUMP if fine & bit else 1.0)
        if backing & bit:
            if on:
                base[k] -= d * v_seek[k] * period_s
            else:
                backing &= ~bit
        elif on and fine & bit:
            found |= bit
            base[k] = float(home[k])
        elif on:
            fine |= bit
            backing |= bit
        else:
            base[k] += d * v * period_s
    homed = found == mask
    return base, not homed, homed, 0 if homed else seeking, backing, found, fine


def run_tape(tape, ack, hold, cursor, t_in, base, serial, period_s):
    """kpath's step-tape runner, a period: (pos, event, token, tool_mode, tool_id, tool_power, busy, cursor, t_in,
    base, serial). State: the step (cursor), the time into it, where the axes were when it began (base), the
    tape's serial."""
    base = list(base)
    got = kp.unpack(tape)
    if got is None:
        return base, 0, 0, 0, 0, 0.0, False, cursor, t_in, base, serial
    tser, a, s, deltas, ch = got
    if tser != serial:                                     # a new tape: from its first step, from here
        cursor, t_in, serial = 0, 0.0, tser
    left = 0.0 if hold else period_s
    event = token = 0
    while cursor < s:
        if ch["sync_id"][cursor]:
            if int(ack) == cursor + 1:                     # acknowledged: on past it
                cursor += 1
                continue
            event, token = int(ch["sync_id"][cursor]), int(ch["token_id"][cursor])
            break
        dt = ch["dt"][cursor]
        if t_in + left >= dt:
            left -= dt - t_in
            for k in range(a):
                base[k] += float(deltas[k][cursor])
            cursor, t_in = cursor + 1, 0.0
            continue
        t_in += left
        break
    k_ch = min(cursor, s - 1)
    pos = list(base)
    if cursor < s and not ch["sync_id"][cursor] and ch["dt"][cursor] > 0:
        f = kp.fraction(int(ch["interp_mode"][cursor]), t_in / ch["dt"][cursor])
        pos = [base[k] + float(deltas[k][cursor]) * f for k in range(a)]
    busy = cursor < s
    return (pos, event, token, int(ch["tool_mode"][k_ch]) if busy else 0, int(ch["tool_id"][k_ch]),
            float(ch["tool_power"][k_ch]) if busy else 0.0, busy, cursor, t_in, base, serial)


NO_TAPE = kp.np.zeros(0)


def runners(jobmem: pcb.Memory, setup=""):
    """The table's runners for the controller's nodus chips (pcb.tick's direct hook): the planner, which fires
    only when its request changes and reads the job's files from the job memory by the handle on its job pin,
    and the tape runner."""
    planned = {}

    def cam(chip, read, inputs):
        key = (int(read("job")), int(read("op")), int(read("request")))
        is_asm = any(p.name == "item" for p in chip.pins)
        if is_asm:
            key += (int(read("item")),)
        if key in planned:
            return planned[key]
        files = jobmem.read(key[0], {}) if key[0] else {}
        op, request = key[1], key[2]
        origin = tuple(read("origin"))
        lim = tuple(chip.settings.values())
        if is_asm:
            parts = len(placements(files.get("centroid", "")))
            if op == 0 or request == 0 or not files:
                out = {"tape": NO_TAPE, "steps": 0, "parts": parts}
            else:
                iron = float(read("iron")) if any(pin.name == "iron" for pin in chip.pins) else 0.7
                tape, steps = _plan_assembler(files["drill"], files["centroid"], files["edge"], files["copper"],
                                              setup, op, request, key[3], origin, float(read("speed")), lim,
                                              files.get("silk", ""), iron=iron)
                out = {"tape": tape, "steps": steps, "parts": parts}
        elif op == 0 or request == 0 or not files:
            out = {"tape": NO_TAPE, "steps": 0}
        else:
            tape, steps = _plan_etcher(files["edge"], op, request, origin, float(read("temp")), lim)
            out = {"tape": tape, "steps": steps}
        planned.clear()                                    # it holds only its latest plan
        planned[key] = out
        return out

    def phy(chip, read, inputs):                           # the link rows: frames arrive as REST deliveries
        return {}

    return {"cam": cam, "motion": motion_controller, "phy": phy}


def motion_controller(chip, read, inputs):
    """Run the actual homing cycle or advance the loaded step tape."""
    st = chip.settings
    if int(read("seek")):
        pos, busy, homed, seeking, backing, found, fine = home_cycle(
            read("base"), read("switch"), int(read("seeking")), int(read("backing")), int(read("found")),
            int(read("fine")), st["home"], st["seek_dir"], st["v_seek"], st["period_s"])
        return {"pos": pos, "base": pos, "busy": busy, "homed": int(homed), "seeking": seeking,
                "backing": backing, "found": found, "fine": fine, "event": 0, "token": 0, "tool_mode": 0, "tool_power": 0.0}
    names = ("pos", "event", "token", "tool_mode", "tool_id", "tool_power", "busy", "cursor", "t_in", "base", "serial")
    got = run_tape(read("tape"), read("ack"), read("hold"), int(read("cursor")), float(read("t_in")),
                   read("base"), int(read("serial")), st["period_s"])
    mask = sum(1 << k for k, d in enumerate(st["seek_dir"]) if d)
    return dict(zip(names, got), homed=int(int(read("found")) == mask), seeking=0)


# --------------------------------------------------------------------------------------------- the firmware
def _sequence(buttons, ops, loaded, busy, steps, pos, op, request, last, origin, homed=1):
    """Shared: a button's rising edge starts its operation when idle; the operation ends when its tape (this
    request's) has run. Till the axes are homed nothing starts and a held button keeps its edge for after.
    Returns (op, request, last, origin, started, finished, nothing_to_do)."""
    if not homed:
        return op, request, last, origin, False, False, False
    pressed = sum(1 << k for k, b in enumerate(buttons) if b)
    rising = pressed & ~int(last)
    started = finished = empty = False
    if op == 0 and rising:
        k = (rising & -rising).bit_length() - 1
        op, request, origin, started = k + 1, request + 1, _lanes(pos), True
    elif op:                                               # the planner has seen this request since the start
        if steps == 0:
            empty, op = True, 0
        elif int(loaded) == request and not busy:
            finished, op = True, 0
    return op, request, pressed, origin, started, finished, empty


def etcher_firmware(expose, develop, etch, rinse, drain, loaded, busy, steps, pos, temp, homed, seek,
                    op, request, last, origin, temp_run, fault):
    op, request, last, origin, started, finished, empty = _sequence(
        (expose, develop, etch, rinse, drain), ETCH_OPS, loaded, busy, steps, pos, op, request, last, origin, homed)
    if started:
        temp_run, fault = temp, 0
    if empty:
        fault = 2
    lamps = [1 if op == k + 1 else 0 for k in range(len(ETCH_OPS))]
    return (*lamps, 0, 0 if homed else 1, op, request, last, _packed(_lanes(origin)), temp_run, fault)


# --------------------------------------------------------------------------------------------- the boards
def _pins(spec):
    return tuple(pcb.Pin(n, d, s) for n, d, s in spec)


#: the job memory: a 128 KB SPI SRAM (the board's files are ~30 KB; two jobs fit)
JOBMEM = dict(medium="sram", capacity_bytes=128 * 1024, part="23LC1024")
JOB_HANDLE = next(pin.signal for pin in pcb.memory_pins() if pin.name == "handle")


def network_board(endpoints=("job",)):
    """The board behind the machine's RJ45: the PHY, the REST chip (its PUT /job delivery writes the job's files
    into the job memory and raises the memory's handle) and the job memory. Its `endpoints` are the REST chip's
    out pins here; the full manifest's chip (rest_chip.rest_chip) replaces it once a mesh gives one."""
    frames = pcb.Signal("i32", 1536 // 4, 1, 1000.0, "frame")
    phy = pcb.Chip("phy", "nodus", (pcb.Pin("line", "in", frames), pcb.Pin("rx", "out", frames)),
                   source="nodus link rows (<id>.bulk.receive / .send)",
                   settings={"part": "ENC28J60", "pins": 28, "xtal": True, "clock": "25 MHz"})
    path = pcb.Signal("i32", 1, 1, 1.0, "path")
    rest = pcb.Chip("rest", "rest", tuple(pcb.Pin(e, "out", path) for e in endpoints) + (pcb.Pin("rx", "in", frames),),
                    source="the machine's rest: 1 manifest", bus=("jobmem",))
    mem = pcb.memory_chip("jobmem", **JOBMEM)
    return pcb.Board("network", [phy, rest, mem], [pcb.Trace("phy.rx", ("rest.rx",))])


PAPER_PRINT_PACKET = pcb.Signal("i64",6,1,60.,"office print order, cassette count, separator feeds, jam, door, and result")


def camera_wifi_board():
    """A camera's Wi-Fi card: the peer card's Ethernet board and radio, and the camera's own spool on it. The orders the
    radio brings wait in the camera and go to its shutter one at a time; each picture goes back the same way."""
    board = network_board()
    phy = board.chips[0]
    frame = phy.pin("rx").signal
    phy.pins += (pcb.Pin("radio_rx", "in", frame), pcb.Pin("radio_tx", "out", frame))
    phy.source = "Nodus Ethernet frame FIFO with an associated peer radio FIFO"
    photo = pcb.Signal("i64", 2, 1, 60., "PhotoTaken: shutter ticket and image tensor handle")
    state = pcb.Signal("i64", 4, 1, 60., "orders waiting, exposing, pictures taken, orders without a picture")
    board.chips.append(pcb.Chip("spool", "nodus", (
        pcb.Pin("order_0", "in", pcb.TENSOR_HANDLE), pcb.Pin("shutter", "out", pcb.TENSOR_HANDLE),
        pcb.Pin("photo", "in", photo), pcb.Pin("taken_0", "out", photo), pcb.Pin("state", "out", state)),
        source=CAMERA_SPOOL, settings={"capacity": 256}))
    return board


def wifi_network_board(*, paper=False, access_point=False):
    """The Fabricator peer card adds a Nodus FIFO radio lane to its Ethernet board."""
    board = network_board()
    phy = board.chips[0]
    frame = phy.pin("rx").signal
    phy.pins += (pcb.Pin("radio_rx","in",frame),pcb.Pin("radio_tx","out",frame))
    phy.source = "Nodus Ethernet frame FIFO with an associated peer radio FIFO"
    signal = PAPER_PRINT_PACKET if paper else pcb.Signal("i64",rate_hz=60.,meaning="printer job handle")
    board.chips.append(pcb.Chip("radio","python",(pcb.Pin("request","in",signal),pcb.Pin("received","out",signal)),
                                source="fab_chips:printer_wifi_frame"))
    if access_point:
        board.chips.append(pcb.Chip("paper_radio","python",(
            pcb.Pin("request","in",PAPER_PRINT_PACKET),pcb.Pin("received","out",PAPER_PRINT_PACKET)),
            source="fab_chips:printer_wifi_frame"))
    return board


def printer_wifi_frame(request):
    """Forward the admitted print order across the paired FIFO."""
    return request


def nvram(keeps=()):
    """The controller's EEPROM (a 25LC256, 32 KB SPI): the firmware's progress, checkpointed every tick, survives
    a power cycle (the server's watchdog resets a hung machine at its PDU outlet)."""
    return pcb.memory_chip("nvram", "eeprom", 32 * 1024, part="25LC256", keeps=keeps)


#: the machine's network jack, on the network board
NET_JACK = pcb.Connector("net", "phy.line", kind="rj45")


#: the spool on a camera's Wi-Fi card (nodus camera_spool.h)
CAMERA_SPOOL = "nodus.studio.camera.spool"


def network_ribbon():
    """The 10-way ribbon from the network board to the controller: the job memory's handle (its ready line) and
    its SPI bus, so the planner reads the files where the REST chip put them."""
    return pcb.Ribbon("net", "network", "controller", 10, carries={"jobmem.handle": 1},
                      ground=(2, 8, 10), fixed={3: "SCK", 4: "MOSI", 5: "MISO", 6: "/CS", 7: "+5V", 9: "/RESET"},
                      buses=("jobmem",))


def motion_chip(axes,homing):
    A = LANES(axes)
    return pcb.Chip("motion", "nodus", _pins([
        ("tape", "in", TAPE), ("ack", "in", INT), ("hold", "in", BIT),
        ("pos", "out", A), ("event", "out", INT), ("token", "out", INT), ("tool_mode", "out", INT),
        ("tool_id", "out", INT), ("tool_power", "out", CTRL), ("busy", "out", BIT),
        ("seek", "in", BIT), ("switch", "in", INT), ("homed", "out", BIT),
        ("cursor", "state", INT), ("t_in", "state", CTRL), ("base", "state", A), ("serial", "state", INT),
        ("seeking", "state", BIT), ("backing", "state", INT), ("found", "state", INT), ("fine", "state", INT)]),
        source="kpath.step_tape_runner + homing cycle", settings={"period_s": PERIOD_S, **homing})


def prepared_motion(tape, ack, hold, period_s, cursor, t_in, base, serial):
    """The existing Kpath runner at the Python chip's byte ports."""
    tape = kp.np.frombuffer(tape,dtype="<f8")
    if tape.size and not tape[0]:  # a zeroed job-memory field has no loaded tape
        tape = NO_TAPE
    pos,event,token,mode,tool,power,busy,cursor,t_in,base,serial = run_tape(
        tape,ack,hold,cursor,t_in,_lanes(base),serial,period_s)
    # A laser tape moves X and Y on the same four-axis head as the spindle.
    # The other axes retain their positions during the move.
    pos = pos+base[len(pos):]
    return _packed(pos),event,token,mode,tool,power,int(busy),cursor,t_in,_packed(base),serial


def sheet_cycle(tape, next_tape, period_s, available, cursor, t_in, base, serial,
                start, pause, hold, phase, started, completed):
    """The placed card accepts one workpiece and runs its prepared tapes."""
    result = 0
    if start:
        if phase:
            result = -2
        elif started >= available:
            result = -1
        else:
            started += 1
            phase, serial, hold = 1,-1,0
            result = 1
    if pause:
        if phase:
            hold = int(not hold)
            result = 2 if hold else 3
        else:
            result = -3
    pos, event, token, mode, tool, power = base,0,0,0,0,0.
    if phase:
        program = tape if phase == 1 else next_tape
        pos,event,token,mode,tool,power,busy,cursor,t_in,base,serial = prepared_motion(
            program,0,hold,period_s,cursor,t_in,base,serial)
        if event == 1:
            pos,event,token,mode,tool,power,busy,cursor,t_in,base,serial = prepared_motion(
                program,cursor+1,hold,0.,cursor,t_in,base,serial)
            if busy:
                raise RuntimeError("The motion chip did not acknowledge the tape's completion")
            if phase == 1 and kp.np.frombuffer(next_tape,dtype="<f8",count=1)[0]:
                phase,serial = 2,-1
            else:
                phase = 0
                completed += 1
    return (pos,event,token,mode,tool,power,int(bool(phase)),result,
            cursor,t_in,base,serial,0,0,hold,phase,started,completed)


SHEET_JOBS = ("cover","front","rear")


def sheet_cutter_cycle(tape,next_tape,period_s,available,cursor,t_in,base,serial,
                       start,pause,hold,phase,started,completed,select,recipe):
    """The cutter shares one head between its job slots and keeps stock per slot."""
    return _slotted_cycle(tape,next_tape,period_s,_lanes(available),cursor,t_in,base,serial,
                          start,pause,hold,phase,_lanes(started),_lanes(completed),select,recipe)


def _slotted_cycle(tape,next_tape,period_s,available,cursor,t_in,base,serial,
                   start,pause,hold,phase,counts,finished,select,recipe):
    recipe = int(recipe)
    selection_result = 0
    if select:
        if phase:
            selection_result = -2
        else:
            recipe = (recipe+1) % len(counts)
            selection_result = 4
        start = 0
    cycle = list(sheet_cycle(tape,next_tape,period_s,available[recipe],cursor,t_in,base,serial,
                             start,pause,hold,phase,counts[recipe],finished[recipe]))
    counts[recipe],finished[recipe] = cycle[-2:]
    cycle[-2:] = _packed(counts),_packed(finished)
    if selection_result:
        cycle[7] = selection_result
    return (*cycle,0,recipe)


def printer_cycle(tape,next_tape,period_s,consumption,cursor,t_in,base,serial,
                  start,pause,hold,phase,started,completed,select,recipe,filament):
    """Share the prepared-tape head while drawing material from one filament spool."""
    costs,counts = _lanes(consumption),_lanes(started)
    available = [count+(0 < cost <= filament) for count,cost in zip(counts,costs,strict=True)]
    cycle = _slotted_cycle(tape,next_tape,period_s,available,cursor,t_in,base,serial,
                           start,pause,hold,phase,counts,_lanes(completed),select,recipe)
    return (*cycle,filament-int(costs[cycle[-1]]) if cycle[7] == 1 else filament)


def sheet_motion_machine(name, axes, *, panel=False) -> pcb.Machine:
    """The sheet machines' prepared-tape motion card and job memory."""
    homing = {"home":(0.,)*axes,"seek_dir":(0,)*axes,"v_seek":(0.,)*axes}
    motion = motion_chip(axes,homing)
    motion.kind = "python"
    motion.source = "fab_chips:prepared_motion"
    motion.settings = {}
    motion.bus = ("jobmem",)
    homing_signals = {"seek","switch","homed","seeking","backing","found","fine"}
    motion.pins = tuple(pin for pin in motion.pins if pin.name not in homing_signals) + (pcb.Pin("period_s","in",CTRL),)
    memory = pcb.memory_chip("jobmem",**JOBMEM)
    if panel and name == "sheet-cutter":
        memory.source = "sheet_job_memory"
    machine = pcb.Machine(name,[pcb.Board("motion",[motion,memory])])
    if panel:
        motion.settings.update(xtal=True, clock="16 MHz")
        cutter = name == "sheet-cutter"
        motion.source = "fab_chips:sheet_cutter_cycle" if cutter else "fab_chips:sheet_cycle"
        count = LANES(len(SHEET_JOBS)) if cutter else CTRL
        motion.pins = tuple(_pins([
            ("tape","in",TAPE), ("next_tape","in",TAPE), ("period_s","in",CTRL), ("available","in",count),
            ("pos","out",LANES(axes)), ("event","out",INT), ("token","out",INT), ("tool_mode","out",INT),
            ("tool_id","out",INT), ("tool_power","out",CTRL), ("busy","out",BIT), ("result","out",INT),
            ("cursor","state",INT), ("t_in","state",CTRL), ("base","state",LANES(axes)), ("serial","state",INT),
            ("start","state",BIT), ("pause","state",BIT), ("hold","state",BIT), ("phase","state",INT),
            ("started","state",count), ("completed","state",count)]))
        if cutter:
            motion.pins += (pcb.Pin("select","state",BIT),pcb.Pin("recipe","state",INT))
        machine.connectors.extend(pcb.Connector(button,f"motion.{button}",f"{name}.button_{button}","panel-control")
                                  for button in (("start","pause","select") if cutter else ("start","pause")))
    return machine


def printer_machine(*, panel=False, networked=False) -> pcb.Machine:
    memory = pcb.memory_chip("jobmem","flash",1024*1024,part="W25Q80BV carrier")
    if panel:
        name = "filament-printer"
        memory.source = "sheet_job_memory"
        machine = sheet_motion_machine(name,3,panel=True)
        machine.boards[0].chips[1] = memory
        motion = machine.chips()["motion"]
        motion.source = "fab_chips:printer_cycle"
        jobs = NETWORK_PRINT_JOBS if networked else PRINT_JOBS
        motion.pins = tuple(
            pcb.Pin("consumption","in",LANES(len(jobs))) if pin.name == "available" else
            pcb.Pin(pin.name,pin.direction,LANES(len(jobs))) if pin.name in {"started","completed"} else pin
            for pin in motion.pins
        ) + (pcb.Pin("select","state",BIT),pcb.Pin("recipe","state",INT),pcb.Pin("filament","state",INT))
        machine.connectors.append(pcb.Connector("select","motion.select",f"{name}.button_select","panel-control"))
        if not networked:
            return machine
        network = wifi_network_board()
        network.chips = [chip for chip in network.chips if chip.name != "jobmem"]
        machine.boards.append(network)
        link = network_ribbon()
        link.b = "motion"
        link.carries = {}
        machine.ribbons.append(link)
        machine.connectors.append(pcb.Connector("radio","phy.radio_rx",kind="wifi"))
        return machine
    homing = {"home":(0.,0.,0.),"seek_dir":(0,0,0),"v_seek":(0.,0.,0.)}
    motion = motion_chip(3,homing)
    motion.bus = ("jobmem",)
    return pcb.Machine("filament-printer",[pcb.Board("motion",[motion,memory])])


PRINT_VOLUME_M = (.22,.19,.12)  # X, depth and lift in bed-local coordinates.
BRACKET_PRINT_JOBS = ("board-bracket","fan-bracket")
PRINT_JOBS = ("knob","bracket")
NETWORK_PRINT_JOBS = (*PRINT_JOBS,"custom",*BRACKET_PRINT_JOBS)
PRINT_EXTRUDE = 4             # Tool mode 4 selects the extruder on this controller.
PRINT_FINISHED = 1            # End of the prepared additive manufacturing tape.


def assembler_machine() -> pcb.Machine:
    A = LANES(3)
    cam = pcb.Chip("cam", "nodus", _pins([
        ("job", "in", JOB_HANDLE), ("op", "in", INT), ("request", "in", INT), ("item", "in", INT),
        ("origin", "in", A), ("speed", "in", CTRL), ("iron", "in", CTRL),
        ("tape", "out", TAPE), ("steps", "out", INT), ("parts", "out", INT)]),
        source="fab_chips:_plan_assembler",
        settings={"v_xy": 0.20, "a_xy": 2.0, "v_down": 2.0, "a_down": 30.0, "feed": 0.20}, bus=("jobmem",))
    mot = motion_chip(3,ASM_HOMING)
    mot.source = "fab_chips:motion_controller"
    fw = pcb.Chip("firmware", "python", _pins([
        ("home", "in", BIT), ("drill", "in", BIT), ("pick", "in", BIT), ("solder", "in", BIT),
        ("print_", "in", BIT), ("event", "in", INT), ("token", "in", INT), ("at", "in", INT),
        ("loaded", "in", INT), ("busy", "in", BIT), ("steps", "in", INT), ("vacuum", "in", BIT),
        ("parts", "in", INT), ("speed", "in", CTRL), ("pos", "in", A), ("homed", "in", BIT),
        ("home_lamp", "out", BIT), ("drill_lamp", "out", BIT), ("pick_lamp", "out", BIT),
        ("solder_lamp", "out", BIT), ("print_lamp", "out", BIT), ("hold_lamp", "out", BIT), ("seek", "state", BIT),
        ("op", "state", INT), ("request", "state", INT), ("last", "state", INT), ("origin", "state", A),
        ("speed_run", "state", CTRL), ("item", "state", INT), ("placed_n", "state", INT),
        ("soldered_n", "state", INT), ("ack", "state", INT), ("fault", "state", INT), ("waited", "state", CTRL)]),
        source="fab_firmware:assembler_firmware", settings={"period_s": PERIOD_S}, bus=("nvram",))
    traces = [pcb.Trace("cam.tape", ("motion.tape",)), pcb.Trace("cam.steps", ("firmware.steps",)),
              pcb.Trace("cam.parts", ("firmware.parts",)),
              pcb.Trace("motion.pos", ("firmware.pos",)), pcb.Trace("motion.event", ("firmware.event",)),
              pcb.Trace("motion.token", ("firmware.token",)), pcb.Trace("motion.busy", ("firmware.busy",)),
              pcb.Trace("motion.cursor", ("firmware.at",)), pcb.Trace("motion.serial", ("firmware.loaded",)),
              pcb.Trace("firmware.op", ("cam.op",)), pcb.Trace("firmware.request", ("cam.request",)),
              pcb.Trace("firmware.item", ("cam.item",)), pcb.Trace("firmware.origin", ("cam.origin",)),
              pcb.Trace("firmware.speed_run", ("cam.speed",)), pcb.Trace("firmware.ack", ("motion.ack",)),
              pcb.Trace("motion.homed", ("firmware.homed",)), pcb.Trace("firmware.seek", ("motion.seek",))]
    traces.append(pcb.Trace("jobmem.handle", ("cam.job",)))
    keep = nvram(("firmware.placed_n", "firmware.soldered_n"))
    keep.source = "pcb:Memory"
    net = network_board()
    for chip in net.chips:
        if chip.name == "jobmem":
            chip.source = "pcb:Memory"
        elif chip.name == "rest":
            chip.source = "rest_chip:Router.route"
    return pcb.Machine("assembler", [pcb.Board("controller", [cam, mot, fw, keep], traces), net],
                       klass="normal", ribbons=[network_ribbon()], connectors=[NET_JACK])


def etcher_machine() -> pcb.Machine:
    A = LANES(4)
    cam = pcb.Chip("cam", "nodus", _pins([
        ("job", "in", JOB_HANDLE), ("op", "in", INT), ("request", "in", INT), ("origin", "in", A), ("temp", "in", CTRL),
        ("tape", "out", TAPE), ("steps", "out", INT)]),
        source="kpath.toolpath_planner (kpath_toolpath_solver): UV raster, pump and soak plans",
        settings={"v_door": 40.0, "v_pump": 0.0175, "v_head": 0.10, "a_head": 1.0}, bus=("jobmem",))
    mot = pcb.Chip("motion", "nodus", _pins([
        ("tape", "in", TAPE), ("ack", "in", INT), ("hold", "in", BIT),
        ("pos", "out", A), ("event", "out", INT), ("token", "out", INT), ("tool_mode", "out", INT),
        ("tool_id", "out", INT), ("tool_power", "out", CTRL), ("busy", "out", BIT),
        ("seek", "in", BIT), ("switch", "in", INT), ("homed", "out", BIT),
        ("cursor", "state", INT), ("t_in", "state", CTRL), ("base", "state", A), ("serial", "state", INT),
        ("seeking", "state", BIT), ("backing", "state", INT), ("found", "state", INT), ("fine", "state", INT)]),
        source="kpath.step_tape_runner + homing cycle", settings={"period_s": PERIOD_S, **ETCH_HOMING})
    fw = pcb.Chip("firmware", "python", _pins([
        ("expose", "in", BIT), ("develop", "in", BIT), ("etch", "in", BIT), ("rinse", "in", BIT),
        ("drain", "in", BIT), ("loaded", "in", INT), ("busy", "in", BIT), ("steps", "in", INT), ("pos", "in", A),
        ("temp", "in", CTRL), ("homed", "in", BIT),
        ("expose_lamp", "out", BIT), ("develop_lamp", "out", BIT), ("etch_lamp", "out", BIT),
        ("rinse_lamp", "out", BIT), ("drain_lamp", "out", BIT), ("hold_lamp", "out", BIT), ("seek", "state", BIT),
        ("op", "state", INT), ("request", "state", INT), ("last", "state", INT), ("origin", "state", A),
        ("temp_run", "state", CTRL), ("fault", "state", INT)]),
        source="fab_chips:etcher_firmware", bus=("nvram",))
    traces = [pcb.Trace("cam.tape", ("motion.tape",)), pcb.Trace("cam.steps", ("firmware.steps",)),
              pcb.Trace("motion.pos", ("firmware.pos",)), pcb.Trace("motion.busy", ("firmware.busy",)),
              pcb.Trace("motion.serial", ("firmware.loaded",)),
              pcb.Trace("firmware.op", ("cam.op",)), pcb.Trace("firmware.request", ("cam.request",)),
              pcb.Trace("firmware.origin", ("cam.origin",)), pcb.Trace("firmware.temp_run", ("cam.temp",)),
              pcb.Trace("motion.homed", ("firmware.homed",)), pcb.Trace("firmware.seek", ("motion.seek",))]
    traces.append(pcb.Trace("jobmem.handle", ("cam.job",)))
    keep = nvram(("firmware.temp_run",))
    return pcb.Machine("etcher", [pcb.Board("controller", [cam, mot, fw, keep], traces), network_board()],
                       klass="normal", ribbons=[network_ribbon()], connectors=[NET_JACK])
