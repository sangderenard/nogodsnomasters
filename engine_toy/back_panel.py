"""A machine's back-panel board: the front-panel board's twin for the plugs on the back.

Every signal jack on a machine's back (BNC, RCA, D-sub) stands on one board just inside the back panel, its body
through the panel's cut-out, held by its nut as a panel board's jacks are. The board is read off the machine's own
back, so it is where the connector grid put the jacks:

  J1..   PCB-mount jacks behind every back jack: a vertical BNC (centre and four shell legs), a vertical RCA (centre
         and two shell legs), a vertical D-sub (its contacts in two staggered rows, its shell's two board locks);
         every shell to ground
  P1     a 1.27 mm IDC header on the board's inner face: the ribbon to the machine's main board, each jack's signal
         beside a ground

The mains end (inlet, switch, earth terminals) and a network port keep their own parts: the mains is wired, not on a
signal board, and an RJ45 has its network board (server_parts.fit_network_board).

`fit(machine)` lays the board out (two layers first, then a ground plane; standard copper first, then fine), routes
it, stands it behind the back panel component side out, and runs its ribbon to the main board.
"""
from __future__ import annotations

import numpy as np

import board_layout as bl
import connector_bin as cbin
import synth_panel

MARGIN = 3.0                                 # mm past the outermost jack
BOARD_GAP = 0.0056                           # m: the board's component face this far inside the back panel
JACK_ROLES = {"bnc-jack": "bnc", "rca-jack": "rca"}


def rca_pcb():
    """A vertical PCB-mount RCA (the panel-nut kind): its centre pin, its shell's two legs either side."""
    pads = [bl.Pad("1", 0.0, 0.0, size=1.8, drill=1.1, square=True),
            bl.Pad("S1", -3.8, -2.5, size=2.4, drill=1.4), bl.Pad("S2", 3.8, -2.5, size=2.4, drill=1.4)]
    return bl.Footprint("RCA_Vertical_PCB", pads, (5.0, 5.0), 12.0)


def dsub_pcb(contacts):
    """A vertical PCB-mount D-sub of `contacts` (9, 15, 25, 37): its contacts in two rows 2.84 mm apart, the
    rows' pitch 2.77 mm and staggered by half, the shell's two board locks at the ends."""
    top = (contacts + 1) // 2
    bottom = contacts - top
    p, row = 2.77, 2.84
    pads = []
    for i in range(top):
        pads.append(bl.Pad(str(i + 1), (i - 0.5 * (top - 1)) * p, 0.5 * row, size=1.6, drill=1.0, square=(i == 0)))
    for i in range(bottom):
        pads.append(bl.Pad(str(top + i + 1), (i - 0.5 * (bottom - 1)) * p, -0.5 * row, size=1.6, drill=1.0))
    lock = 0.5 * (top - 1) * p + 4.2
    pads += [bl.Pad("S1", -lock, 0.0, size=4.0, drill=3.1), bl.Pad("S2", lock, 0.0, size=4.0, drill=3.1)]
    return bl.Footprint(f"DSUB-{contacts}_Vertical_PCB", pads, (lock + 2.5, 0.5 * row + 2.0), 12.5)


def back_jacks(machine):
    """The machine's back jacks: [(name, kind, x, y, column, contacts)] in metres, read off its parts."""
    back = next(p for p in machine.parts if (p.attributes or {}).get("hull") == "back-panel"
                or p.identity.endswith(".back_panel"))
    z = back.position[2]
    out = []
    for p in machine.parts:
        a = p.attributes or {}
        kind = JACK_ROLES.get(p.part_role)
        if kind is None and p.part_role in ("automation-port", "link-port"):
            kind = "dsub"
        if kind is None or p.position[2] > z + 0.002:
            continue
        name = p.identity.rsplit(".", 1)[1]
        pinout = {int(k): str(v) for k, v in (a.get("pinout") or {}).items()}
        contacts = len(pinout) or 9
        if kind == "dsub":
            # the pins the ribbon carries: grounds share the board's GND, spares are left unconnected
            used = {c: ("GND" if "ground" in pinout.get(c, "").lower() else
                        None if pinout.get(c, "").lower() in ("spare", "nc", "") and pinout else f"{name}_{c}")
                    for c in range(1, contacts + 1)}
            contacts = (contacts, used)
        out.append((name, kind, p.position[0], p.position[1], a.get("carries") or name, contacts))
    return back, out


def design(identity, jacks, floor=None, extend=0.0):
    """The back board: (Design, origin x (the board's right edge seen from inside, m), origin y, ribbon lines).
    Seen from inside the case the back runs the other way, so local x runs along -X. `extend` (m) lengthens the
    board past its last jack, for a header that finds no room among few jacks."""
    xs = [j[2] for j in jacks]
    ys = [j[3] for j in jacks]
    reach = {"bnc": 0.0075, "rca": 0.0065, "dsub": 0.022}
    x_lo = min(j[2] - reach[j[1]] for j in jacks) - extend
    x_hi = max(j[2] + reach[j[1]] for j in jacks)
    y_lo, y_hi = min(ys) - 0.0085, max(ys) + 0.0085
    ox, oy = x_hi + 1e-3 * MARGIN, y_lo - 1e-3 * MARGIN
    if floor is not None and oy < floor:              # the board stands on nothing: clear of the bottom pan
        y_lo, oy = y_lo + (floor - oy), floor
    w = round((ox - (x_lo - 1e-3 * MARGIN)) * 1e3, 2)
    h = round((y_hi - y_lo) * 1e3 + 2 * MARGIN, 2)

    def local(x, y):
        return (round((ox - x) * 1e3, 3), round((y - oy) * 1e3, 3))

    comps, nets = [], {}

    def net(name, ref, pad):
        nets.setdefault(name, []).append((ref, str(pad)))

    lines = ["GND"]
    for k, (name, kind, x, y, column, contacts) in enumerate(sorted(jacks, key=lambda j: (-round(j[3], 3), -j[2]))):
        ref = f"J{k + 1}"
        if kind == "dsub":
            n, used = contacts if isinstance(contacts, tuple) else (contacts, {})
            fp, value = dsub_pcb(n), f"DSUB-{n} {name.upper()}"
            for c in range(1, n + 1):
                wire = used.get(c, f"{name}_{c}")
                if wire is None:
                    continue
                net(wire, ref, c)
                if wire != "GND":
                    lines.append(wire)
            shells = ("S1", "S2")
        else:
            fp = synth_panel.bnc_pcb() if kind == "bnc" else rca_pcb()
            value = f"{kind.upper()} {name.upper()}"
            net(f"SIG_{column}", ref, "1")
            lines += [f"SIG_{column}", "GND"]
            shells = ("S1", "S2", "S3", "S4") if kind == "bnc" else ("S1", "S2")
        for s in shells:
            net("GND", ref, s)
        comps.append(bl.Component(ref, fp, value, None, kind=kind, fixed=local(x, y)))
    lines += ["GND"]
    size = synth_panel._header_size(len(lines))
    lines += ["GND"] * (size - len(lines))
    hdr = synth_panel.idc_fine(size)
    try:
        hx, hy = synth_panel._header_spot(comps, hdr, lines, nets, [], w, h)
    except ValueError:
        if extend > 0.08:
            raise
        # a jack or two leave no room beside them: run the board on past them, a header's length at a time
        return design(identity, jacks, floor, extend + 1e-3 * (2 * hdr.body[0] + 2 * (1.3 + 2.3)))
    comps.append(bl.Component("P1", hdr, f"RIBBON {size} MAIN", None, kind="header", side="bottom", fixed=(hx, hy)))
    for pin, nm in enumerate(lines, start=1):
        net(nm, "P1", pin)
    d = bl.Design(f"{identity}-back", w, h, comps, nets, title=f"{identity.upper()} BACK")
    return d, ox, oy, lines


def lay_out(identity, jacks, floor=None):
    """The fewest layers that route: two first, then a ground plane; standard copper first, then fine."""
    best = None
    for rule in ("standard", "fine"):
        for planes in ({}, {"GND": 1}):
            d, ox, oy, lines = design(identity, jacks, floor)
            for c in d.components:
                c.at = c.fixed
            d.planes, d.rules = dict(planes), rule
            job = bl.route(d, passes=8)
            if best is None or len(job.unrouted) < len(best[0].unrouted):
                best = (job, ox, oy, lines)
            if not job.unrouted:
                return best
    return best


def panel_layout(machine):
    """Route the rear board from the current jack positions."""
    try:
        back, jacks = back_jacks(machine)
    except StopIteration:
        return None
    if not jacks:
        return None
    pan = next((p for p in machine.parts if (p.attributes or {}).get("hull") == "bottom-pan"), None)
    floor = None if pan is None else pan.position[1] + pan.half_extent_m[1] + 0.0005
    return back, lay_out(machine.identity, jacks, floor)


def fit(machine):
    """Stand the back board in `machine` (a Machine, in place): the board, its jacks' bodies through the panel, its
    ribbon to the main board. Returns the board's routing job, or None when the back has no signal jacks."""
    from light_table_parts import _contact
    if any(p.part_role == "back-board" for p in machine.parts):
        return None
    layout = panel_layout(machine)
    if layout is None:
        return None
    back, (job, ox, oy, lines) = layout
    inner = back.position[2] + back.half_extent_m[2]
    face = inner + BOARD_GAP                     # the component face, toward the panel
    ident = f"{machine.identity}.back_board"
    shown = {c.ref for c in job.design.components if c.kind == "header"}
    # local x along -X, y along +Y: the top face's normal (-X) x (+Y) = -Z, toward the back panel
    parts = bl.board_mesh(job, ident, (ox, oy, face), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), placed=shown,
                          soldered={c.ref for c in job.design.components}, silkscreen=True)
    parts[0].part_role = "back-board"
    parts[0].attributes.update({"ribbon": list(lines), "layers": job.design.layers, "unrouted": len(job.unrouted),
                               "fabrication_key": bl.fabrication_key(bl.fabrication_files(job))})
    machine.parts += parts
    machine.lines.append(_contact(f"{machine.identity}.back_holds_back_board", back.identity, parts[0].identity))
    # the ribbon from P1 on the board's inner face down to the main board's edge
    main = next((p for p in machine.parts if p.part_role == "circuit-board" and p.identity.endswith(".board")), None)
    if main is not None:
        ph = next(c for c in job.design.components if c.ref == "P1")
        hx, hy = ox - 1e-3 * ph.at[0], oy + 1e-3 * ph.at[1]
        ways = len(ph.footprint.pads)
        span = 0.5e-3 * (ways // 2) * 1.27 + 0.001
        top = main.position[1] + main.half_extent_m[1]
        edge = main.position[2] - main.half_extent_m[2]           # the main board's back edge
        a = np.array([hx, hy, face + 0.0016 + 0.005])
        b = np.array([hx, top + 0.004, edge + 0.004])
        mid, ln = 0.5 * (a + b), float(np.linalg.norm(b - a))
        along = (b - a) / ln
        across = np.array([1.0, 0.0, 0.0])
        machine.parts.append(cbin._box(f"{machine.identity}.back_ribbon", tuple(mid), (span, 0.5 * ln, 0.0003),
                                       np.array([across, along, np.cross(along, across)]), "ribbon-grey",
                                       role="ribbon", ribbon={"ways": ways, "pitch_mm": 1.27,
                                                              "from": f"{ident}.P1", "to": main.identity,
                                                              "lines": list(lines)}))
        machine.parts.append(cbin._box(f"{machine.identity}.main_header_back", (hx, top + 0.0025, edge + 0.004),
                                       (span + 0.0005, 0.0025, 0.0017), np.eye(3), "black-nylon",
                                       role="ribbon-header"))
    return job
