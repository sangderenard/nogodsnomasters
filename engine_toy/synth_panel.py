"""The triple oscillator's front-panel boards, designed from its own panel: a board_layout.Design per insert.

Each insert (the three tone cells, the matrix cell) gets a panel board standing just behind the faceplate, held by
its pots' bushings and its jacks' nuts as a real panel board is. Everything on it is where the faceplate puts it,
read off the mesh:

  RV1..   motorised pots (the Alps RK16 motor-pot family) behind every knob: the track's three pins (CCW to
          ground, CW to the reference, the wiper to the ribbon), the motor's two pins to the ribbon; the pot's
          body between the board and the panel, its gearbox and motor behind the board (automation.servo_parts)
  J1..    PCB-mount BNC jacks behind every panel jack: centre to the ribbon, shell to ground
  DS1     (a tone cell) the frequency readout's LED module behind its window: 8 segment lines and a common per
          digit, multiplexed from the insert's card
  P1      a 1.27 mm IDC header on the board's back in the strip above the servos: the ribbon to the insert's card

The board is passive: the servo loops, the ADC reading the wipers, the motor drivers and the readout's driver live
on the insert's card (behind the motors), which is the insert's law. `fit` lays each board out, routes it, and
stands it in the assembled machine with its ribbon to the card, the card moved back behind the servo motors.
"""
from __future__ import annotations

import collections
import math

import numpy as np

import board_layout as bl
import connector_bin as cbin

STRIP_HALF = 11.5                            # mm above and below a row's centre: rows stand 24 mm apart
SIDE_MARGIN = 3.0                            # mm past the outermost part
BOARD_BEHIND_PANEL = 0.0056                  # m: the board's front face this far behind the panel's back
CARD_FRONT_GAP = 0.0035                      # m: the card's front edge this far behind the servo motors


# ----------------------------------------------------------------------------------------- footprints
def motor_pot():
    """A motorised rotary pot (the Alps RK16 motor-pot family): the track's CCW, wiper, CW pins and the motor's
    + and - in one row below the shaft, two bracket lugs either side. Its body stands between board and panel,
    the gearbox and motor behind the board; the board above the shaft stays clear for routing."""
    pads = [bl.Pad("1", -5.0, -5.5, size=1.6, drill=1.0, square=True), bl.Pad("2", -2.5, -5.5, size=1.6, drill=1.0),
            bl.Pad("3", 0.0, -5.5, size=1.6, drill=1.0),
            bl.Pad("M+", 2.5, -5.5, size=1.6, drill=1.0), bl.Pad("M-", 5.0, -5.5, size=1.6, drill=1.0),
            bl.Pad("L1", -7.5, 0.0, size=3.2, drill=2.0), bl.Pad("L2", 7.5, 0.0, size=3.2, drill=2.0)]
    return bl.Footprint("Potentiometer_Motor_RK16", pads, (8.0, 6.5), 5.5)


def bnc_pcb():
    """A vertical PCB-mount BNC (the panel-nut kind): its centre pin and four shell legs on a 5.08 mm square."""
    pads = [bl.Pad("1", 0.0, 0.0, size=1.8, drill=1.0, square=True)]
    pads += [bl.Pad(f"S{k + 1}", sx * 2.54, sy * 2.54, size=2.4, drill=1.4)
             for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1)))]
    return bl.Footprint("BNC_Vertical_PCB", pads, (5.5, 5.5), 12.0)


READOUT_PINS = ("A", "B", "C", "D", "E", "F", "G", "DP")


def readout_module(digits, width_mm, height_mm):
    """A multi-digit LED module as wide as its window: segment lines A..DP along the bottom, a common per digit
    along the top (multiplexed), common cathode."""
    top = [f"DIG{k + 1}" for k in range(digits)]
    k = max(len(READOUT_PINS), len(top))
    pads = [bl.Pad(nm, (i - 0.5 * (k - 1)) * bl.P, -0.5 * height_mm + 2.0, size=1.4, square=(i == 0))
            for i, nm in enumerate(READOUT_PINS)]
    pads += [bl.Pad(nm, (i - 0.5 * (k - 1)) * bl.P, 0.5 * height_mm - 2.0, size=1.4) for i, nm in enumerate(top)]
    fp = bl.Footprint(f"LED_Module_{digits}digit", pads, (0.5 * width_mm, 0.5 * height_mm), 6.0)
    return fp


def idc_fine(n):
    """A 1.27 mm pitch shrouded header (2 x n/2) for 0.635 mm ribbon: low enough to sit over the servos."""
    k = n // 2
    p = 1.27
    pads = []
    for i in range(k):
        pads.append(bl.Pad(str(2 * i + 1), -0.5 * (k - 1) * p + i * p, -0.5 * p, size=1.0, drill=0.6,
                           square=(i == 0)))
        pads.append(bl.Pad(str(2 * i + 2), -0.5 * (k - 1) * p + i * p, 0.5 * p, size=1.0, drill=0.6))
    return bl.Footprint(f"IDC-Header_2x{k:02d}_P1.27mm", pads, (0.5 * k * p + 1.5, 1.7), 5.0)


# ----------------------------------------------------------------------------------------- the panel, read
def regions(doc):
    """The panel's inserts: {prefix: {"knobs": [(name, x, y, channel)], "jacks": [(name, x, y)], "readout":
    (x, y, half w, half h, digits) | None, "card": node}} in metres, read off the assembled machine's graph."""
    out = collections.OrderedDict()
    for n in doc["nodes"]:
        ident = n["identity"]
        if "/" not in ident.split(".")[0]:
            continue
        prefix = ident.split(".")[0]
        if prefix.startswith("chassis"):
            continue
        r = out.setdefault(prefix, {"knobs": [], "jacks": [], "readout": None, "card": None, "digits": set()})
        role = n.get("part_role")
        x, y, z = n["reference_position"]
        tail = ident.split(".", 1)[1] if "." in ident else ""
        if role == "control-knob":
            r["knobs"].append((tail.replace("knob_", ""), x, y, n.get("automation_channel")))
        elif role == "bnc-jack":
            r["jacks"].append((tail, x, y))
        elif role == "readout":
            hx, hy, _ = n["body_half_extent_m"]
            r["readout"] = [x, y, hx, hy]
        elif role == "display-segment" and n.get("digit_slot") is not None:
            r["digits"].add(n["digit_slot"])
        elif role == "circuit-board" and tail == "card":
            r["card"] = n
    for r in out.values():
        if r["readout"] is not None:
            r["readout"] = tuple(r["readout"]) + (len(r["digits"]),)
    return collections.OrderedDict((k, v) for k, v in out.items() if v["knobs"] or v["jacks"])


def _header_size(lines):
    for n in (20, 26, 30, 34, 40, 50, 60, 64, 68, 80):
        if n >= lines:
            return n
    raise ValueError(f"{lines} lines: more than an 80-way fine-pitch ribbon")


# ----------------------------------------------------------------------------------------- the design
def design(prefix, r, split_jacks=False):
    """The insert's panel board: (Design, origin (x0, y0) m)."""
    knobs = sorted(r["knobs"], key=lambda k: (-round(k[2], 3), k[1]))
    jacks = sorted(r["jacks"], key=lambda j: (-round(j[2], 3), j[1]))
    rows = sorted({round(k[2], 4) for k in knobs} | {round(j[2], 4) for j in jacks})
    xs = [k[1] for k in knobs] + [j[1] for j in jacks]
    x_lo, x_hi = min(xs) - 0.008, max(xs) + 0.008
    if r["readout"] is not None:
        rx, ry, rhx, rhy, _d = r["readout"]
        x_lo, x_hi = min(x_lo, rx - rhx), max(x_hi, rx + rhx)
    x0 = x_lo - 1e-3 * SIDE_MARGIN
    y0 = rows[0] - 1e-3 * STRIP_HALF
    w = round((x_hi - x_lo) * 1e3 + 2 * SIDE_MARGIN, 2)
    h = round((rows[-1] - rows[0]) * 1e3 + 2 * STRIP_HALF, 2)

    def local(x, y):
        return (round((x - x0) * 1e3, 3), round((y - y0) * 1e3, 3))

    comps, nets = [], collections.defaultdict(list)

    def net(name, ref, pad):
        nets[name].append((ref, str(pad)))

    groups = collections.OrderedDict()          # header -> its lines: the panel's controls; the readout's own
    groups["P1"] = ["VREF", "GND"]
    for k, (name, x, y, ch) in enumerate(knobs):
        ref = f"RV{k + 1}"
        comps.append(bl.Component(ref, motor_pot(), f"MOTOR POT 10kB {name.upper()}", None, kind="motor-pot",
                                  fixed=local(x, y)))
        net("GND", ref, "1")
        net("VREF", ref, "3")
        net("GND", ref, "L1")
        net("GND", ref, "L2")
        net(f"W_{name}", ref, "2")
        net(f"M+_{name}", ref, "M+")
        net(f"M-_{name}", ref, "M-")
        groups["P1"] += [f"W_{name}", f"M+_{name}", f"M-_{name}"]
    for k, (name, x, y) in enumerate(jacks):
        ref = f"J{k + 1}"
        comps.append(bl.Component(ref, bnc_pcb(), f"BNC {name.upper()}", None, kind="bnc", fixed=local(x, y)))
        net(f"SIG_{name}", ref, "1")
        for s_ in range(4):
            net("GND", ref, f"S{s_ + 1}")
        g = groups.setdefault("P3", ["GND"]) if split_jacks else groups["P1"]   # jacks may take their own ribbon
        g += [f"SIG_{name}", "GND"]
    if r["readout"] is not None:
        rx, ry, rhx, rhy, digits = r["readout"]
        fp = readout_module(digits, 2e3 * rhx, 2e3 * rhy)
        comps.append(bl.Component("DS1", fp, f"LED {digits} DIGIT", None, kind="display", fixed=local(rx, ry)))
        groups["P2"] = ["GND"]
        for nm in READOUT_PINS + tuple(f"DIG{k + 1}" for k in range(digits)):
            net(f"LED_{nm}", "DS1", nm)
            groups["P2"].append(f"LED_{nm}")
    knob_at = [local(k[1], k[2]) for k in knobs]
    for ref, lines in groups.items():
        lines += ["GND"] * 2
        size = _header_size(len(lines))
        lines += ["GND"] * (size - len(lines))
        hdr = idc_fine(size)
        hx, hy = _header_spot(comps, hdr, lines, nets, knob_at, w, h)
        comps.append(bl.Component(ref, hdr, f"RIBBON {size} {prefix.split('/')[0].upper()}", None, kind="header",
                                  side="bottom", fixed=(hx, hy)))
        for pin, nm in enumerate(lines, start=1):
            net(nm, ref, pin)
    d = bl.Design(f"{prefix.split('/')[0]}-panel", w, h, comps, dict(nets),
                  title=f"{prefix.split('/')[0].upper()} PANEL")
    return d, (x0, y0), groups


def _pad_boxes(comps, grow=0.6):
    out = []
    for c in comps:
        for p in c.footprint.pads:
            x, y = c.fixed[0] + p.x, c.fixed[1] + p.y
            r = 0.5 * max(p.size, p.h) + grow
            out.append((x - r, y - r, x + r, y + r))
    return out


class HeaderFitError(ValueError):
    """No legal position for a ribbon header within the board outline."""


def _header_spot(comps, hdr, lines, nets, knob_at, w, h):
    """Where a ribbon header goes on the board's back: clear of every pad on the board, of every servo's gearbox
    behind it, and of the edge, as near as it can be to the pads its lines serve."""
    hw, hh = hdr.body
    pads = _pad_boxes(comps)
    mine = []
    for nm in set(lines) - {"GND", "VREF"}:
        for ref, num in nets.get(nm, []):
            c = next(c for c in comps if c.ref == ref)
            p = next(p for p in c.footprint.pads if p.number == str(num))
            mine.append((c.fixed[0] + p.x, c.fixed[1] + p.y))
    cx, cy = (np.mean(mine, axis=0) if mine else (0.5 * w, 0.5 * h))
    best = None
    lane = 2.3                                   # room round the header for both pad rows to escape
    g = 0.635                                    # candidates on the router's grid, so no rounding moves them

    def grid(lo, hi):
        return np.arange(math.ceil(lo / g) * g, hi, g)

    for y in grid(hh + 1.3 + lane, h - hh - 1.3 - lane):
        for x in grid(hw + 1.3 + lane, w - hw - 1.3 - lane):
            box = (x - hw - lane, y - hh - lane, x + hw + lane, y + hh + lane)
            if any(box[2] > b[0] and box[0] < b[2] and box[3] > b[1] and box[1] < b[3] for b in pads):
                continue
            if any(abs(x - kx) < 7.5 + hw + 0.8 and abs(y - ky) < 7.5 + hh + 0.8 for kx, ky in knob_at):
                continue
            d = math.hypot(x - cx, y - cy)
            if best is None or d < best[0]:
                best = (d, x, y)
    if best is None:
        raise HeaderFitError(f"no room for a {len(hdr.pads)}-way ribbon header on the board's back")
    return round(best[1], 3), round(best[2], 3)


def lay_out(prefix, r):
    """The fewest layers and ribbons that route: two layers first, then four with ground and the pots' reference on
    inner planes; one control ribbon first, then the jacks on a ribbon of their own; standard copper first, then
    fine (6/6 mil). The first that routes wins, else the one with fewest nets left."""
    best = None
    for rule, split, planes in [(rl, sp_, pl) for rl in ("standard", "fine") for sp_ in (False, True)
                                for pl in ({}, {"GND": 1, "VREF": 2})]:
        if True:
            d, origin, groups = design(prefix, r, split_jacks=split)
            for c in d.components:
                c.at = c.fixed
            d.planes, d.rules = dict(planes), rule
            job = bl.route(d, passes=8)
            if best is None or len(job.unrouted) < len(best[0].unrouted):
                best = (job, origin, groups)
            if not job.unrouted:
                return best
    return best


# ----------------------------------------------------------------------------------------- into the machine
#: a clip-on facade (facade="clip"): the structural plate given up for a skin of black-soldermask FR4 with its
#: legend in white silk, held by the pots' and jacks' nuts and two nylon snaps on each panel board's top edge; the
#: rack load goes through steel L-bracket ears screwed to the case's sides, never through the skin or the boards.
#: Real practice where a front is packed (DIY and boutique synth panels are FR4; consumer gear clips a bezel to its
#: board); what it saves here is the plate's lip, so the boards come forward.
FACADE_T, FACADE_LIP = 0.0016, 0.002
EAR_T, EAR_RETURN = 0.002, 0.030                 # the ear plate's thickness; its return flange along the case side


def clip_facade(machine):
    """The machine's front changed in place to a clip-on facade between steel ears (FACADE_T above). Returns the
    extra parts (the ears, their screws) for fit to add, and moves the rack screws and rack-ear mounts to the ears."""
    from machines import Machine
    import fasteners
    import lab_instrument as lab
    doc = machine.document
    panel = next(n for n in doc["nodes"] if n.get("hull") == "front-panel")
    wrap = next(n for n in doc["nodes"] if n.get("hull") == "wrapper")
    case_x = wrap["reference_position"][0] + wrap["body_half_extent_m"][0]
    px, py, pz = panel["reference_position"]
    half_w, half_h, _ = panel["body_half_extent_m"]
    skin_w = case_x + 0.002
    panel["loft_half_m"] = [skin_w, half_h]
    panel["body_half_extent_m"] = [skin_w, half_h, 0.5 * FACADE_LIP]
    panel["loft_profile_m"] = [[0.0008, -FACADE_LIP], [0.0, -FACADE_LIP], [0.0, 0.0], [0.0006, 0.0006],
                               [0.0016, 0.0]]
    panel["material"] = "black_matte_paint"
    panel["facade"] = {"kind": "clip-on", "stock": "FR4 1.6 mm, black soldermask, white silk legend",
                       "held_by": "pot and jack nuts; two nylon snaps on each panel board's top edge",
                       "rack_load": "steel L-bracket ears on the case sides"}
    extra = Machine(identity=f"{machine.identity}.facade_ears", label="rack ears")
    extra.parts, extra.lines = [], []
    ports = panel.pop("ports", [])
    panel["ports"] = [q for q in ports if "rack_ear" not in q["identity"]]
    ear_of = {}
    for sign, name in ((-1.0, "left"), (1.0, "right")):
        ear = f"{machine.identity}.ear_{name}"
        ear_of[name] = ear
        w = 0.5 * (half_w - skin_w - 0.0005)
        extra.parts.append(cbin._box(ear, (px + sign * (skin_w + 0.0005 + w), py, pz - 0.5 * EAR_T),
                                     (w, half_h, 0.5 * EAR_T), np.eye(3), "steel-plate", role="rack-ear"))
        fx = px + sign * (case_x + 0.00075)
        flange = cbin._box(f"{ear}_return", (fx, py, pz - EAR_T - 0.5 * EAR_RETURN),
                           (0.00075, half_h - 0.004, 0.5 * EAR_RETURN), np.eye(3), "steel-plate",
                           role="rack-ear")
        extra.parts.append(flange)
        for k, dy in enumerate((-0.5, 0.5)):
            extra.parts.append(fasteners.fastener(
                f"{ear}_screw_{k}", (fx + sign * 0.00075, py + dy * half_h, pz - EAR_T - 0.5 * EAR_RETURN),
                (sign, 0.0, 0.0), thread=lab.CASE_SCREW_THREAD, head="pan", material="nickel-plate",
                mass_kg=0.002))
        extra.ear_ports = getattr(extra, "ear_ports", {})
        extra.ear_ports[ear] = [dict(q, identity=f"{ear}.rack_ear", part=ear) for q in ports
                                if q["identity"].endswith(f"rack_ear_{name}")]
    for e in doc["edges"]:
        if e.get("a") == panel["identity"] and "rack_screw_" in str(e.get("b")):
            e["a"] = ear_of["left" if "_left_" in e["b"] else "right"]
    return extra


def fit(machine, facade="plate"):
    """Lay out and stand every insert's panel board in the assembled machine, the card behind the servos and
    a ribbon between them. The machine, fitted in place."""
    from machines import Machine
    doc = machine.document
    if any(n.get("part_role") == "panel-board" for n in doc["nodes"]):
        return machine
    panel = next((n for n in doc["nodes"] if n.get("hull") == "front-panel"), None)
    if panel is None:
        return machine
    ears = clip_facade(machine) if facade == "clip" else None
    face_back = panel["reference_position"][2] - panel["body_half_extent_m"][2]
    z_top = face_back - BOARD_BEHIND_PANEL
    motors = [n for n in doc["nodes"] if n.get("part_role") == "servo-motor"]
    motor_back = min((n["reference_position"][2] - n["body_half_extent_m"][2] for n in motors), default=z_top - 0.03)
    extra = Machine(identity=f"{machine.identity}.panel_boards", label="panel boards")
    extra.parts, extra.lines = [], []
    boards = {}
    for prefix, r in regions(doc).items():
        job, (x0, y0), groups = lay_out(prefix, r)
        ident = f"{prefix}.panel_board"
        shown = {c.ref for c in job.design.components if c.kind in ("motor-pot", "header")}
        parts = bl.board_mesh(job, ident, (x0, y0, z_top), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), placed=shown,
                              soldered={c.ref for c in job.design.components}, silkscreen=True)
        parts[0].part_role = "panel-board"
        parts[0].attributes.update({"insert": prefix, "ribbons": {k: list(v) for k, v in groups.items()},
                                    "layers": job.design.layers, "unrouted": len(job.unrouted)})
        extra.parts += parts
        boards[prefix] = job
        card = r["card"]
        if card is None:
            continue
        # the card back behind the motors, its front edge a little clear of them
        cx, cy, cz = card["reference_position"]
        hx, hy, hz = card["body_half_extent_m"]
        front = motor_back - CARD_FRONT_GAP
        card["reference_position"] = [cx, cy, front - hz]
        back_face = z_top - 0.0016
        for ref, lines in groups.items():
            # each ribbon from its header on the panel board's back to a header at the card's front edge
            ph = next(c for c in job.design.components if c.ref == ref)
            hx_m = x0 + 1e-3 * ph.at[0]
            hy_m = y0 + 1e-3 * ph.at[1]
            ways = len(ph.footprint.pads)
            span = 0.5e-3 * (ways // 2) * 1.27 + 0.001
            a = np.array([hx_m, hy_m, back_face - 0.005])
            b = np.array([hx_m, cy + 0.0008 + 0.005, front - 0.004])
            mid, ln = 0.5 * (a + b), float(np.linalg.norm(b - a))
            along = (b - a) / ln
            across = np.array([1.0, 0.0, 0.0])
            normal = np.cross(along, across)
            extra.parts.append(cbin._box(f"{prefix}.panel_ribbon_{ref}", tuple(mid), (span, 0.5 * ln, 0.0003),
                                         np.array([across, along, normal]), "ribbon-grey", role="ribbon",
                                         ribbon={"ways": ways, "pitch_mm": 1.27,
                                                 "from": f"{prefix}.panel_board.{ref}", "to": f"{prefix}.card",
                                                 "lines": lines}))
            extra.parts.append(cbin._box(f"{prefix}.card_header_{ref}", (hx_m, cy + 0.0008 + 0.0025, front - 0.004),
                                         (span + 0.0005, 0.0025, 0.0017), np.eye(3), "black-nylon",
                                         role="ribbon-header"))
    if ears is not None:
        extra.parts += ears.parts
        for part in [p for p in extra.parts if p.part_role == "panel-board"]:
            bx, by, bz = part.position
            hx_, hy_, hz_ = part.half_extent_m
            for k, sx in enumerate((-1.0, 1.0)):   # the facade's two nylon snaps on its top edge
                gap = face_back - (bz + hz_)
                extra.parts.append(cbin._box(f"{part.identity}_snap_{k}",
                                             (bx + sx * (hx_ - 0.004), by + hy_ - 0.0015, bz + hz_ + 0.5 * gap),
                                             (0.002, 0.0015, 0.5 * gap), np.eye(3), "black-nylon",
                                             role="facade-snap"))
    g = extra.build_graph()
    for n in g["nodes"]:                              # the rack-ear mounts, moved from the plate to the ears
        if ears is not None and n["identity"] in ears.ear_ports:
            n["ports"] = list(n.get("ports", [])) + ears.ear_ports[n["identity"]]
    doc["nodes"] += g["nodes"]
    doc["edges"] = list(doc.get("edges", [])) + list(g.get("edges", []))
    doc["panel_boards"] = {p: {"width_mm": j.design.width, "height_mm": j.design.height, "layers": j.design.layers,
                               "unrouted": len(j.unrouted)} for p, j in boards.items()}
    return machine
