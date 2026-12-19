"""The fabricator rack's support gear: hopper bins, a fume extractor, a switched PDU, blank panels.

HOPPER BINS (3U): four tilt-out hoppers over the component drawers. The programmer draws blank ICs and the
assembler draws packaged components. Each bin declares what it holds, its starting count and which machines draw from it.

FUME EXTRACTOR (3U, the height a 4" dryer-vent collar needs): a fan pulling through a carbon filter, a front
intake grille, a 4" collar on the back (its duct laid by the rack: duct_parts.fume_run): the etcher's vapour and the iron's flux smoke.

SWITCHED PDU (1U): eight C13 outlets on its back, a lit switch per outlet and an ammeter readout on its
front, a NET port: each outlet a PUT endpoint of its REST manifest, so the server can power-cycle a hung
machine or switch the etcher's heater.

BLANK (1U/2U): a plain or vented steel blank panel for an empty slot.
"""
from __future__ import annotations

import numpy as np

import connector_bin as cbin
import duct_parts
import ic_parts
import lab_instrument as lab
import led_parts
import print_labels
import server_parts
import synth_rack_parts as srp
from fabricator import _box, _controls, _label

X, Y, Z = np.eye(3)


def _rot_x(deg):
    """Axes turned `deg` about X (a plate tipped toward the viewer: its normal goes +Z to +Z/+Y)."""
    a = np.radians(deg)
    return np.array([[1.0, 0.0, 0.0], [0.0, np.cos(a), -np.sin(a)], [0.0, np.sin(a), np.cos(a)]])


def _ears(name, label, note, units, depth, rated_w=1.0, material="black_anodize"):
    """A rack chassis stripped to its front panel and rack screws: (m, panel part, (px, py, pz), (hx, hy))."""
    m, _centre, _face = srp.rack_chassis(name, label, note, units=units, depth=depth, rated_w=rated_w)
    gone = {p.identity for p in m.parts
            if p.attributes.get("hull") != "front-panel" and not p.identity.startswith(f"{name}.rack_screw")}
    m.parts = [p for p in m.parts if p.identity not in gone]
    m.lines = [ln for ln in m.lines if ln.a not in gone and ln.b not in gone]
    front = next(p for p in m.parts if p.attributes.get("hull") == "front-panel")
    front.material = material
    (px, py, pz), (hx, hy, _hz) = front.position, front.half_extent_m
    return m, front, (px, py, pz), (hx, hy)


def _rng(seed):
    return np.random.default_rng(seed)


OUTPUT_BIN_UNITS = 4


def output_bin():
    """Open rack drawer for finished workpieces waiting for pickup."""
    name = "fabricator-output"
    depth = .26
    m,front,(x,y,z),(hx,hy) = _ears(name,"Fabricator output",
        "Pickup for completed jobs from this Fabricator rack.",units=OUTPUT_BIN_UNITS,depth=depth)
    aperture = (hx-.035,hy-.027)
    front.attributes.update(loft_hole_m=[0.,.007,*aperture,.009],fabricator_output=True)
    tray_half = aperture[0]+.006
    floor = y+.007-aperture[1]
    m.parts.append(_box(f"{name}.tray",(x,floor-.003,z-depth*.5),(tray_half,.003,depth*.5),
                        "polypropylene-black",role="output-tray"))
    m.parts.append(_box(f"{name}.back",(x,floor+.026,z-depth),(tray_half,.029,.003),"polypropylene-black"))
    for sign in (-1,1):
        side = "left" if sign < 0 else "right"
        m.parts.append(_box(f"{name}.{side}",(x+sign*(tray_half+.003),floor+.026,z-depth*.5),
                            (.003,.029,depth*.5),"polypropylene-black"))
    m.parts.append(_label(f"{name}.legend","FABRICATOR OUTPUT",x-.064,y-hy+.010,z,.0033))
    return m


# --------------------------------------------------------------- what the bins hold
def _led(identity, at, colour):
    lens = cbin._lathe(identity, at, Y, [(0.0, 0.0), (0.0, 0.0025), (0.0040, 0.0025), (0.0055, 0.0)],
                       f"led-lens-{colour}", role="stock-led")
    return [lens, cbin._tube(f"{identity}_leg", [np.add(at, (0.0, 0.0002, 0.0)), np.add(at, (0.008, 0.0004, 0.003))],
                             0.00025, "tinned-copper", sides=4)]


def _screw(identity, at, direction):
    d = np.asarray(direction, float) / np.linalg.norm(direction)
    head = cbin._lathe(identity, at, d, [(0.0, 0.0), (0.0, 0.0028), (0.0015, 0.0028), (0.0018, 0.0)],
                       "nickel-plate", role="stock-screw")
    shank = cbin._tube(f"{identity}_shank", [at, np.add(at, -0.010 * d)], 0.0013, "nickel-plate", sides=6)
    return [head, shank]


def _stock(kind, identity, at, rng):
    if kind in ("dip", "programmable-blank"):
        u = np.array([np.cos(a := rng.uniform(0, np.pi)), 0.0, np.sin(a)])
        blank = kind == "programmable-blank"
        return ic_parts.dip(identity, at, u, Y, pins=16 if blank else int(rng.choice([8, 14, 16])),
                            blank=blank)
    if kind == "led":
        return _led(identity, at, ["red", "green", "amber"][int(rng.integers(3))])
    if kind == "screw":
        return _screw(identity, at, (rng.uniform(-1, 1), 0.3, rng.uniform(-1, 1)))
    raise ValueError(kind)


#: the hoppers: (label, the catalogue kind it holds, its count, the machines that draw from it)
HOPPERS = (("BLANK IC", "programmable-blank", 120, ("programmer",)), ("DIP", "dip", 120, ("assembler",)),
           ("LEDS", "led", 500, ("assembler",)), ("SCREWS", "screw", 800, ("assembler", "winder")))
#: the drawers' labels (what each holds)
DRAWERS = ("DISPLAY", "SWITCH", "HEADER", "RIVETS", "XTALS", "FUSES", "JACKS", "SERVO", "BNC", "IDC127")


def hopper_bins(*, name="hopper-bins", tilted=(1,), drawer_out=(2,)):
    """3U: four tilt-out hoppers over the component drawers. `tilted`: the hoppers tipped open; `drawer_out`: the drawers
    pulled out."""
    m, front, (px, py, pz), (hx, hy) = _ears(name, "Hopper bins", "the rack's stock of small parts: "
                                             "hoppers over drawers", units=3, depth=0.16)
    ear = 0.010                                            # the panel becomes the two ears and a frame
    front.position = (px - hx + ear, py, pz)
    front.half_extent_m = (ear, hy, front.half_extent_m[2])
    front.attributes["loft_half_m"] = [ear, hy]
    front.attributes.pop("loft_hole_m", None)
    m.parts.append(_box(f"{name}.ear_right", (px + hx - ear, py, pz), (ear, hy, 0.0008), "black_anodize"))
    inner = hx - 2 * ear - 0.004
    depth = 0.17
    for side in (-1.0, 1.0):                              # the carcass: sides, shelf, top and bottom
        m.parts.append(_box(f"{name}.side_{'l' if side < 0 else 'r'}", (px + side * (inner + 0.001), py,
                                                                        pz - 0.5 * depth),
                            (0.0012, hy - 0.001, 0.5 * depth), "steel-plate"))
    y_shelf = py - hy + 0.050
    for nm, y in (("bottom", py - hy + 0.001), ("shelf", y_shelf), ("top", py + hy - 0.001)):
        m.parts.append(_box(f"{name}.{nm}", (px, y, pz - 0.5 * depth), (inner, 0.0010, 0.5 * depth), "steel-plate"))
    m.attributes = dict(getattr(m, "attributes", {}) or {})
    m.attributes["hoppers"] = []
    # the hoppers: open-topped polypropylene bins, a clear front leaning out, pivoting on their front lip
    bw = (2 * inner - 0.010) / len(HOPPERS)
    hh = (py + hy - 0.002) - (y_shelf + 0.001) - 0.004
    for k, (label, kind, count, feeds) in enumerate(HOPPERS):
        bx = px - inner + 0.005 + (k + 0.5) * bw
        y0 = y_shelf + 0.002
        tip = 16.0 if k in tilted else 0.0
        R = _rot_x(tip)
        pivot = np.array([bx, y0, pz - 0.002])
        def at(local, R=R, pivot=pivot):
            return tuple((pivot + R @ np.asarray(local)).tolist())
        bd = 0.100                                         # a tilt-out bin: shallow, its back low
        low = 0.55 * hh
        bin_ = dict(bin=k, label=label, holds=kind, count=count, feeds=list(feeds), open=bool(tip))
        bottom = np.asarray(at((0.0, 0.0012, -0.5 * bd)))
        m.parts.append(_box(f"{name}.hopper_{k}", tuple(bottom), (0.5 * bw - 0.002, 0.0012, 0.5 * bd),
                            "polypropylene-black", role="hopper", axes=R.T, hopper=bin_,
                            stock_location=f"hopper:{label}",
                            joint={"type": "revolute", "axis": [1.0, 0.0, 0.0],
                                   "origin_offset": (pivot - bottom).tolist(), "limit_deg": [0.0, 22.0],
                                   "value_deg": tip, "action": "tip"}))
        for side in (-1.0, 1.0):                          # its sides full height in front, low behind
            sx = side * (0.5 * bw - 0.003)
            m.parts.append(_box(f"{name}.hopper_{k}_wall_{'l' if side < 0 else 'r'}",
                                at((sx, 0.5 * hh, -0.2 * bd)), (0.0010, 0.5 * hh, 0.2 * bd),
                                "polypropylene-black", axes=R.T))
            m.parts.append(_box(f"{name}.hopper_{k}_wall_{'l' if side < 0 else 'r'}_rear",
                                at((sx, 0.5 * low, -0.7 * bd)), (0.0010, 0.5 * low, 0.3 * bd),
                                "polypropylene-black", axes=R.T))
        m.parts.append(_box(f"{name}.hopper_{k}_back", at((0.0, 0.5 * low, -bd)), (0.5 * bw - 0.002, 0.5 * low, 0.0010),
                            "polypropylene-black", axes=R.T))
        m.parts.append(_box(f"{name}.hopper_{k}_front", at((0.0, 0.42 * hh, 0.0)), (0.5 * bw - 0.002, 0.42 * hh, 0.0010),
                            "clear-polycarbonate", role="hopper-window", axes=R.T))
        m.parts.append(_box(f"{name}.hopper_{k}_tag", at((0.0, 0.88 * hh, 0.0012)), (0.018, 0.0040, 0.0004),
                            "white-enamel", role="label-strip", axes=R.T))
        m.parts.append(print_labels.decal(f"{name}.hopper_{k}_text", label, at((0.0, 0.88 * hh, 0.0018)),
                                          R @ X, R @ Z, 0.0028, ink="pad-black"))
        m.parts.append(_box(f"{name}.hopper_{k}_lip", at((0.0, hh - 0.0015, 0.0025)), (0.012, 0.0015, 0.0025),
                            "polypropylene-black", role="handle", axes=R.T))
        rng = _rng(31 + k)                                 # its stock heaped toward the front
        for j in range(14):
            lx = rng.uniform(-0.5 * bw + 0.010, 0.5 * bw - 0.010)
            lz = -rng.uniform(0.010, 0.060)
            ly = 0.004 + 0.002 * (j // 5) + rng.uniform(0.0, 0.002)
            m.parts += _stock(kind, f"{name}.hopper_{k}_stock_{j}", at((lx, ly, lz)), rng)
        m.attributes["hoppers"].append(bin_)
    # the drawers: black fronts, a label holder and a pull each
    dw = (2 * inner - 0.010) / len(DRAWERS)
    dy = py - hy + 0.025
    for k, label in enumerate(DRAWERS):
        dx = px - inner + 0.005 + (k + 0.5) * dw
        out = 0.07 if k in drawer_out else 0.0
        fz = pz + out
        m.parts.append(_box(f"{name}.drawer_{k}", (dx, dy, fz), (0.5 * dw - 0.0015, 0.021, 0.0012),
                            "polypropylene-black", role="drawer", slide={"out_m": out},
                            stock_location=f"drawer:{label}",
                            hopper=dict(bin=len(HOPPERS) + k, label=label, holds=label.lower(), drawer=True)))
        m.parts.append(_box(f"{name}.drawer_{k}_holder", (dx, dy + 0.010, fz + 0.0016), (0.016, 0.0045, 0.0004),
                            "clear-polycarbonate"))
        m.parts.append(_box(f"{name}.drawer_{k}_card", (dx, dy + 0.010, fz + 0.0013), (0.015, 0.0038, 0.0002),
                            "white-enamel", role="label-strip"))
        m.parts.append(print_labels.decal(f"{name}.drawer_{k}_text", label, (dx, dy + 0.010, fz + 0.0021), X, Z,
                                          0.0024, ink="pad-black"))
        m.parts.append(cbin._tube(f"{name}.drawer_{k}_pull", [(dx - 0.010, dy - 0.007, fz + 0.001),
                                                              (dx - 0.008, dy - 0.007, fz + 0.007),
                                                              (dx + 0.008, dy - 0.007, fz + 0.007),
                                                              (dx + 0.010, dy - 0.007, fz + 0.001)],
                                  0.0012, "nickel-plate", role="handle", sides=8))
        if out:                                            # a pulled drawer shows its tray and what is in it
            tz = fz - 0.5 * depth
            m.parts.append(_box(f"{name}.drawer_{k}_tray", (dx, dy - 0.019, tz), (0.5 * dw - 0.002, 0.0010,
                                                                                  0.5 * depth - 0.002),
                                "polypropylene-black"))
            for side in (-1.0, 1.0):
                m.parts.append(_box(f"{name}.drawer_{k}_tray_{'l' if side < 0 else 'r'}",
                                    (dx + side * (0.5 * dw - 0.003), dy - 0.010, tz), (0.0010, 0.009,
                                                                                        0.5 * depth - 0.002),
                                    "polypropylene-black"))
            rng = _rng(77 + k)
            for j in range(10):                            # glass fuses
                fx = dx + rng.uniform(-0.5 * dw + 0.008, 0.5 * dw - 0.008)
                fz2 = fz - rng.uniform(0.010, 0.060)
                a = rng.uniform(0, np.pi)
                d = np.array([np.cos(a), 0.0, np.sin(a)]) * 0.010
                c = np.array([fx, dy - 0.0165, fz2])
                m.parts.append(cbin._tube(f"{name}.drawer_{k}_fuse_{j}", [c - d, c + d], 0.0025, "clear-glass",
                                          role="stock-fuse", sides=10))
                for e, s in (("a", -1), ("b", 1)):            # its end caps
                    m.parts.append(cbin._tube(f"{name}.drawer_{k}_fuse_{j}_{e}", [c + s * 0.7 * d, c + s * d],
                                              0.0027, "nickel-plate", sides=10))
    return m


def fume_extractor(*, name="fume-extractor", speed=0.6):
    """2U: a fan pulling through a carbon filter, the intake grille across its face, the duct up the back."""
    m, (cx, cy), face = srp.rack_chassis(name, "Fume extractor", "a fan through a carbon filter: the etcher's "
                                         "vapour and the iron's flux smoke out of the rack", units=3, depth=0.15,
                                         rated_w=30.0)
    for j in range(36):                                   # the intake: a field of slots, left of the controls
        x = cx - 0.205 + j * 0.0068
        m.parts.append(_box(f"{name}.grille_{j}", (x, cy + 0.004, face + 0.0001), (0.0018, 0.042, 0.0001),
                            "black_matte_paint", role="vent"))
    _controls(m, name, cx, cy, face, [("SPEED", speed)], [("ON", True), ("FILTER", False)])
    # inside: the carbon filter right behind the grille, the fan behind it, both in the work area
    m.parts.append(_box(f"{name}.filter", (cx - 0.085, cy + 0.004, face - 0.020), (0.120, 0.045, 0.012),
                        "black_felt", role="filter", filter={"medium": "activated carbon", "life_h": 600}))
    m.parts.append(_box(f"{name}.filter_frame", (cx - 0.085, cy + 0.004, face - 0.020), (0.124, 0.048, 0.0125),
                        "aluminium"))
    # the back: a 4" (dryer-vent) collar; its duct is laid by the rack (duct_parts.fume_run)
    back = min(p.position[2] - p.half_extent_m[2] for p in m.parts if p.attributes.get("hull") == "back-panel")
    m.parts.append(duct_parts.collar(f"{name}.collar", (cx - 0.120, cy, back), (0.0, 0.0, -1.0), '4"'))
    # the hood inlets: 2" collars the machines' sequenced vents duct into, each behind a blast gate
    import connector_grid
    (x0, x1, y0, y1), _b = connector_grid.back_region(m)
    for k, x in enumerate((x1 - 0.120, x1 - 0.060)):
        c = duct_parts.collar(f"{name}.inlet_{k}", (x, cy + 0.010, back), (0.0, 0.0, -1.0), '2"', length=0.030)
        c.attributes["duct_collar"] = {"size": '2"', "flow": "in", "inlet": k}
        m.parts.append(c)
        # a blast gate on the collar: its housing, and the blade's handle standing out of its top
        m.parts.append(_box(f"{name}.inlet_{k}_gate", (x, cy + 0.010, back - 0.010), (0.031, 0.031, 0.006),
                            "aluminium", role="blast-gate"))
        m.parts.append(_box(f"{name}.inlet_{k}_blade", (x, cy + 0.010 + 0.031 + 0.005, back - 0.010),
                            (0.012, 0.005, 0.0012), "aluminium", role="blast-gate-blade",
                            joint={"type": "prismatic", "axis": [0.0, 1.0, 0.0], "origin_offset": [0.0, 0.0, 0.0],
                                   "limit_m": [0.0, 0.050], "value_m": 0.0, "action": "pull"}))
    server_parts.fit_rj45(m)
    return m


#: what each PDU outlet feeds (its cord's other end): the machines the server may power-cycle. The server, the
#: switch and the console are on the UPS's own outlets, never switched: a watchdog must not cut its own power.
PDU_FEEDS = {1: "etcher", 2: "assembler", 3: "winder", 4: "programmer", 5: "fume", 6: "inline-fan"}


def switched_pdu(*, name="pdu", on=(0, 1, 2, 3, 4, 5), amps=3.4):
    """1U: eight C13 outlets on its back, a lit switch per outlet on its front, an ammeter readout, NET."""
    m, (cx, cy), face = srp.rack_chassis(name, "Switched PDU", "eight switched C13 outlets: the server turns "
                                         "machines on and off", units=1, depth=0.10, rated_w=4.0, full=True)
    for k in range(8):
        parts, lines = led_parts.lit_button(name, f"outlet_{k + 1}", cx - 0.180 + k * 0.030, cy + 0.002, face, "green",
                                            {"control_role": "button", "setting": f"outlet_{k + 1}",
                                             "control_label": str(k + 1)},
                                            {"column": f"outlet_{k + 1}_lamp", "threshold": 0.5})
        if k not in on:
            parts[1].material = parts[2].material = led_parts.DARK[parts[2].material]
        m.parts += parts
        m.lines += lines
        m.parts.append(_label(f"{name}.outlet_{k + 1}_label", str(k + 1), cx - 0.180 + k * 0.030, cy - 0.012, face, 0.0020))
    m.parts.append(_box(f"{name}.amps_bezel", (cx + 0.120, cy, face + 0.0010), (0.022, 0.009, 0.0010),
                        "black_matte_paint", role="panel-screen"))
    m.parts.append(print_labels.decal(f"{name}.amps", f"{amps:4.1f}A", (cx + 0.120, cy, face + 0.0022), X, Z, 0.0060,
                                      ink="laser"))
    back = min(p.position[2] - p.half_extent_m[2] for p in m.parts if p.attributes.get("hull") == "back-panel")
    for k in range(8):
        x = cx - 0.150 + k * 0.026
        socket = cbin.iec_c13_outlet(f"{name}.socket_{k + 1}", (x, cy, back), (0.0, 0.0, -1.0), Y,
                                     side="pdu-switched", label=str(k + 1))
        socket[0].attributes.update({"pdu_outlet": {"index": k + 1, "switched_by": f"outlet_{k + 1}",
                                                    "on": k in on}})
        m.parts += socket
    server_parts.fit_rj45(m)
    return m


def blank(units=1, *, vented=False, name=None):
    name = name or f"blank-{units}u{'-vented' if vented else ''}"
    m, front, (px, py, pz), (hx, hy) = _ears(name, f"{units}U blank", "a steel blank panel", units=units,
                                             depth=0.01, material="black_matte_paint")
    if vented:
        for j in range(30):
            m.parts.append(_box(f"{name}.slot_{j}", (px - 0.160 + j * 0.011, py, pz + 0.0001),
                                (0.0022, hy - 0.010, 0.0001), "black_anodize", role="vent"))
    return m


def _loose(identity, label, note, parts):
    from crt_bench import _machine
    m = _machine(identity, label, note)
    m.parts = parts
    return m


def inline_duct_fan(size='4"'):
    parts, inlet, outlet = duct_parts.inline_fan("inline-fan", (0.0, 0.12, 0.0), (1.0, 0.0, 0.0), size)
    parts += duct_parts.flex_duct("inline-fan.duct_in", [inlet, inlet - np.array([0.25, 0.0, 0.0])], size)
    return _loose("inline-duct-fan", f"Inline duct fan {size}", "a mixed-flow inline fan on a run of flex duct",
                  parts)


def duct_port(size='4"'):
    return _loose("duct-port", f"Duct port {size}", "a wall or ceiling port with a gravity backdraft flap",
                  duct_parts.duct_port("duct-port", (0.0, 0.10, 0.0), (0.0, 0.0, 1.0), size))


SUPPORT_PARTS = {
    "inline-duct-fan": lambda: inline_duct_fan(),
    "duct-port": lambda: duct_port(),
    "hopper-bins": lambda: hopper_bins(),
    "fume-extractor": lambda: fume_extractor(),
    "switched-pdu": lambda: switched_pdu(),
    "blank-1u-vented": lambda: blank(1, vented=True),
}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("fab-support", SUPPORT_PARTS, make="Studio", version="1", lot="chassis-sheet-1", batch="0",
                               made_by=manufacture.FABRICATOR["assembler"])

manufacture.declare_catalogue("fab-rack", ('pdu', 'patch-panel', 'printer-wifi', 'fume', 'fume_ducting', 'chip-programmer', 'scope', 'switch'), make="Studio", version="1", lot="chassis-sheet-1",
                              batch="0", made_by=manufacture.FABRICATOR["assembler"])
