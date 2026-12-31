"""Front-panel boards for any rack machine: the triple oscillator's panel boards (synth_panel) made general.

Every control and jack on a machine's front stands on a board just behind the faceplate, read off the machine's
own parts, so each is where the panel put it:

  RV..  a motorised pot (synth_panel.motor_pot) behind an analogue knob: the track to ground and
        the reference, the wiper and the motor's two pins to the ribbon (its gearbox and motor behind the board,
        automation.servo_parts)
  RS..  a motorised rotary selector: ground common, one sense conductor per throw, and the motor pair
  RF..  a motorised fader behind every fader: the track's three pins, the motor's two, the touch-sense line
  SW..  a 6 mm tact switch behind every button, the push solenoid's two pins beside it
  D..   a 3 mm LED behind every lamp, its cathode to ground, its anode to the ribbon
  J..   a vertical PCB-mount BNC or RCA behind every front jack (back_panel's footprints)
  P..   1.27 mm IDC headers on the board's back: the ribbons to the main board, at most 64 lines each

A media drive, a screen or a tape well is a hole in the front no board crosses: the controls either side of one
stand on boards of their own. `fit(machine)` lays out and routes every board (two layers first, then ground and the
reference on inner planes; standard copper first, then fine) and stands each behind the panel.
"""
from __future__ import annotations

import numpy as np

import back_panel
import board_layout as bl
import connector_bin as cbin
import synth_panel
from panel_lighting import LEDLamp

MARGIN = 3.0                                     # mm past the outermost part
TRACK_OHMS = 10_000.0
BOARD_BEHIND_PANEL = synth_panel.BOARD_BEHIND_PANEL
HEADER_LINES = 64
#: front parts no board crosses: a board stops short of them
HOLES = ("media-drive", "display", "crt-screen", "readout-window", "screen")
REACH = {"pot": 0.0080, "selector": 0.0090, "fader": 0.0060, "button": 0.0045, "led": 0.0020,
         "bnc": 0.0075, "rca": 0.0065}


def motor_selector(positions):
    """Panel selector package with a common, numbered throws and an isolated motor pair."""
    if not 2 <= positions <= 6:
        raise ValueError("The panel selector package supports two to six throws")
    pads = [bl.Pad(f"T{i + 1}", 2.54 * (i - (positions - 1) / 2.), -5.5, size=1.6, drill=1.)
            for i in range(positions)]
    pads += [bl.Pad("C", 0., -2., size=1.6, drill=1., square=True),
             bl.Pad("M+", -2.54, 5.5, size=1.6, drill=1.), bl.Pad("M-", 2.54, 5.5, size=1.6, drill=1.),
             bl.Pad("L1", -7.5, 0., size=3.2, drill=2.), bl.Pad("L2", 7.5, 0., size=3.2, drill=2.)]
    return bl.Footprint(f"Rotary_Selector_Motor_{positions}", pads, (8.5, 7.), 8.)


def motor_fader(travel_mm):
    """A motorised fader (the Alps RSA0N motor-fader family): the track's three pins and the touch line at one end,
    the motor's two at the other, two mounting lugs; its slot runs along y."""
    half = 0.5 * travel_mm + 6.0
    pads = [bl.Pad("1", -2.5, -half, size=1.6, drill=1.0, square=True), bl.Pad("2", 0.0, -half, size=1.6, drill=1.0),
            bl.Pad("3", 2.5, -half, size=1.6, drill=1.0), bl.Pad("T", 5.0, -half, size=1.6, drill=1.0),
            bl.Pad("M+", -1.25, half, size=1.6, drill=1.0), bl.Pad("M-", 1.25, half, size=1.6, drill=1.0),
            bl.Pad("L1", -5.5, 0.0, size=3.0, drill=2.0), bl.Pad("L2", 5.5, 0.0, size=3.0, drill=2.0)]
    return bl.Footprint(f"Fader_Motor_{travel_mm:.0f}mm", pads, (6.0, half + 1.5), 9.0)


def tact_switch(spec=None, *, illuminated=False):
    """A 6 mm through-hole tact switch (its four legs, two to a side), the push solenoid's two pins under it."""
    pads = [bl.Pad("1", -3.25, 2.25, size=1.7, drill=1.0, square=True), bl.Pad("2", 3.25, 2.25, size=1.7, drill=1.0),
            bl.Pad("3", -3.25, -2.25, size=1.7, drill=1.0), bl.Pad("4", 3.25, -2.25, size=1.7, drill=1.0)]
    if spec is None or spec["actuator"] == "solenoid":
        pads += [bl.Pad("S+", -1.27, -4.6, size=1.5, drill=0.9), bl.Pad("S-", 1.27, -4.6, size=1.5, drill=0.9)]
    elif spec["actuator"] == "logic":
        pads += [bl.Pad("D+", -1.27, -4.6, size=1.5, drill=0.9), bl.Pad("D-", 1.27, -4.6, size=1.5, drill=0.9)]
    name = "SW_Tact_6mm_Solenoid" if spec is None else f"SW_Panel_{spec['action']}_{spec['actuator']}"
    if illuminated:
        pads += [bl.Pad("A", -5.08, 0., size=1.5, drill=.9), bl.Pad("K", 5.08, 0., size=1.5, drill=.9)]
        name += "_LED"
    return bl.Footprint(name, pads, (5.85 if illuminated else 4.0, 5.5), 5.0)


def led_3mm():
    pads = [bl.Pad("A", -1.27, 0.0, size=1.6, drill=0.9, square=True), bl.Pad("K", 1.27, 0.0, size=1.6, drill=0.9)]
    return bl.Footprint("LED_D3.0mm", pads, (2.2, 2.2), 5.0)


def front_parts(machine):
    """(panel, [(name, kind, x, y, extra)], holes [(x0, x1)]) read off the machine's front."""
    panel = next(p for p in machine.parts if (p.attributes or {}).get("hull") == "front-panel")
    face = panel.position[2] + panel.half_extent_m[2]
    out, holes = [], []
    for p in machine.parts:
        a = p.attributes or {}
        if p.position[2] < face - 0.004 or a.get("hull"):
            continue
        name = p.identity.split(".", 1)[1] if "." in p.identity else p.identity
        role = p.part_role
        window = a.get("panel_mount", {}).get("window_half_m") if role == "control-button" else None
        if role == "control-button" and "button_spec" in a:
            extra = {**a["button_spec"], **({"lamp": a["led_circuit"]} if "led_circuit" in a else {})}
            out.append((name, "button", p.position[0], p.position[1], extra))
        elif window or role in HOLES or any(h in role for h in ("display", "screen")):
            half = window[0] if window else p.half_extent_m[0]
            holes.append((p.position[0] - half, p.position[0] + half))
        elif role == "control-knob":
            if a.get("motor_selector"):
                out.append((name, "selector", p.position[0], p.position[1], {"positions": len(a["control_positions"])}))
            else:
                out.append((name, "pot", p.position[0], p.position[1], {}))
        elif role == "control-fader":
            travel = float(a.get("control_travel_m", .06))
            offset = (float(a.get("control_position", .5))-.5)*travel
            axis = a.get("control_axis", (0.,1.,0.))
            out.append((name, "fader", p.position[0]-axis[0]*offset, p.position[1]-axis[1]*offset,
                        {"travel_mm": 1e3*travel}))
        elif role == "control-button":
            out.append((name, "button", p.position[0], p.position[1],
                        {"lamp": a["led_circuit"]} if "led_circuit" in a else {}))
        elif role == "indicator" and (a.get("led") or {}).get("form") in ("round", None):
            out.append((name, "led", p.position[0], p.position[1],
                        {"lamp": a["led_circuit"]} if "led_circuit" in a else {}))
        elif role in ("bnc-jack", "rca-jack"):
            out.append((name, "bnc" if role == "bnc-jack" else "rca", p.position[0], p.position[1], {}))
    return panel, out, holes


def clusters(parts, holes):
    """The parts split where a hole runs between them: [[part]] left to right."""
    groups, current = [], []
    for part in sorted(parts, key=lambda q: q[2]):
        if current and any(current[-1][2] < 0.5 * (h0 + h1) < part[2] for h0, h1 in holes):
            groups.append(current)
            current = []
        current.append(part)
    if current:
        groups.append(current)
    return groups


def design(identity, parts, floor=None, ceiling=None):
    """One board: (Design, origin (x0, y0) m, {header: lines})."""
    try:
        return _design(identity, parts, floor, ceiling)
    except synth_panel.HeaderFitError:
        if floor is None or ceiling is None:
            raise
    return _design(identity, parts, floor, ceiling, use_panel_height=True)


def _design(identity, parts, floor, ceiling, *, use_panel_height=False):
    def reach(q):
        if q[1] == "fader":
            return 0.0060, 0.5e-3 * q[4]["travel_mm"] + 0.0075
        if q[1] == "button" and "lamp" in q[4]:
            return .006, .007
        return REACH[q[1]], REACH[q[1]] + (0.0025 if q[1] == "button" else 0.0)
    x_lo = min(q[2] - reach(q)[0] for q in parts) - 1e-3 * MARGIN
    x_hi = max(q[2] + reach(q)[0] for q in parts) + 1e-3 * MARGIN
    y_lo = min(q[3] - reach(q)[1] for q in parts) - 1e-3 * MARGIN
    y_hi = max(q[3] + reach(q)[1] for q in parts) + 1e-3 * MARGIN
    if use_panel_height:
        y_lo, y_hi = floor, ceiling
    elif floor is not None:
        y_lo = max(y_lo, floor)
    if not use_panel_height and ceiling is not None:
        y_hi = min(y_hi, ceiling)
    w, h = round((x_hi - x_lo) * 1e3, 2), round((y_hi - y_lo) * 1e3, 2)

    def local(x, y):
        return (round((x - x_lo) * 1e3, 3), round((y - y_lo) * 1e3, 3))

    comps, nets, lines, models = [], {}, [], {}

    def net(name, ref, pad):
        nets.setdefault(name, []).append((ref, str(pad)))

    def lamp_circuit(ref, tag, specification):
        lamp = LEDLamp(**specification)
        if lamp.supply_v ** 2 / lamp.series_ohms > .25:
            raise ValueError(f"{ref}: the LED drive exceeds the panel's quarter-watt series resistor")
        models.setdefault(ref, {})["lamp"] = dict(specification)
        resistor = f"R_{ref}"
        comps.append(bl.Component(resistor, bl.axial(7.62), f"{lamp.series_ohms:g} ohm LED limit", kind="resistor"))
        models[resistor] = {"resistance_ohms": lamp.series_ohms}
        source, return_net, anode = f"LED+_{tag}", f"LED-_{tag}", f"LED_A_{tag}"
        net(source, resistor, "1")
        net(anode, resistor, "2")
        net(anode, ref, "A")
        net(return_net, ref, "K")
        lines.extend((source, return_net))

    count = {}
    for name, kind, x, y, extra in sorted(parts, key=lambda q: (-round(q[3], 3), q[2])):
        prefix = {"pot": "RV", "selector": "RS", "fader": "RF", "button": "SW", "led": "D",
                  "bnc": "J", "rca": "J"}[kind]
        count[prefix] = count.get(prefix, 0) + 1
        ref = f"{prefix}{count[prefix]}"
        tag = name.replace(".", "_")
        if kind == "pot":
            fp, value = synth_panel.motor_pot(), f"MOTOR POT 10kB {tag.upper()}"
            for pad, n in (("1", "GND"), ("3", "VREF"), ("L1", "GND"), ("L2", "GND"), ("2", f"W_{tag}"),
                           ("M+", f"M+_{tag}"), ("M-", f"M-_{tag}")):
                net(n, ref, pad)
            lines += [f"W_{tag}", f"M+_{tag}", f"M-_{tag}"]
        elif kind == "selector":
            positions = extra["positions"]
            fp, value = motor_selector(positions), f"MOTOR SELECTOR {positions} THROW {tag.upper()}"
            for pad in ("C", "L1", "L2"):
                net("GND", ref, pad)
            for pad in (*(f"T{index + 1}" for index in range(positions)), "M+", "M-"):
                name = f"{pad}_{tag}"
                net(name, ref, pad)
                lines.append(name)
        elif kind == "fader":
            fp, value = motor_fader(extra["travel_mm"]), f"MOTOR FADER 10kB {tag.upper()}"
            for pad, n in (("1", "GND"), ("3", "VREF"), ("L1", "GND"), ("L2", "GND"), ("2", f"W_{tag}"),
                           ("T", f"T_{tag}"), ("M+", f"M+_{tag}"), ("M-", f"M-_{tag}")):
                net(n, ref, pad)
            lines += [f"W_{tag}", f"T_{tag}", f"M+_{tag}", f"M-_{tag}"]
        elif kind == "button":
            spec = {key: value for key, value in extra.items() if key != "lamp"} if "action" in extra else None
            fp = tact_switch(spec, illuminated="lamp" in extra)
            value = f"{spec['action'].upper()} PUSH BUTTON {tag.upper()}" if spec else f"TACT 6mm {tag.upper()}"
            if spec is not None:
                models[ref] = {"button": spec}
            for pad, n in (("1", f"SW_{tag}"), ("2", f"SW_{tag}"), ("3", "GND"), ("4", "GND")):
                net(n, ref, pad)
            lines.append(f"SW_{tag}")
            for pad in (pad.number for pad in fp.pads if pad.number in ("S+", "S-", "D+", "D-")):
                name = f"{pad}_{tag}"
                net(name, ref, pad)
                lines.append(name)
            if "lamp" in extra:
                lamp_circuit(ref, tag, extra["lamp"])
        elif kind == "led":
            fp, value = led_3mm(), f"LED 3mm {tag.upper()}"
            if "lamp" in extra:
                lamp_circuit(ref, tag, extra["lamp"])
            else:
                net(f"LED_{tag}", ref, "A")
                net("GND", ref, "K")
                lines.append(f"LED_{tag}")
        else:
            fp = synth_panel.bnc_pcb() if kind == "bnc" else back_panel.rca_pcb()
            value = f"{kind.upper()} {tag.upper()}"
            net(f"SIG_{tag}", ref, "1")
            for pad in fp.pads[1:]:
                net("GND", ref, pad.number)
            lines += [f"SIG_{tag}", "GND"]
        comps.append(bl.Component(ref, fp, value, None, kind=kind, fixed=local(x, y)))
    # the ribbons: at most HEADER_LINES each, the reference and grounds on every one
    groups = {}
    room = HEADER_LINES - 4
    for k in range(0, max(len(lines), 1), room):
        groups[f"P{len(groups) + 1}"] = ["VREF", "GND", *lines[k:k + room]]
    knob_at = [c.fixed for c in comps if c.kind in ("pot", "selector", "fader")]
    for ref, ln in groups.items():
        ln += ["GND"] * 2
        size = synth_panel._header_size(len(ln))
        ln += ["GND"] * (size - len(ln))
        hdr = synth_panel.idc_fine(size)
        hx, hy = synth_panel._header_spot(comps, hdr, ln, nets, knob_at, w, h)
        comps.append(bl.Component(ref, hdr, f"RIBBON {size} MAIN", None, kind="header", side="bottom",
                                  fixed=(hx, hy)))
        for pin, nm in enumerate(ln, start=1):
            net(nm, ref, pin)
    return bl.Design(f"{identity}-front", w, h, comps, nets, title=f"{identity.upper()} FRONT",
                     component_models=models), (x_lo, y_lo), groups


def lay_out(identity, parts, floor=None, ceiling=None):
    best = None
    for rule in ("standard", "fine"):
        for planes in ({}, {"GND": 1, "VREF": 2}):
            d, origin, groups = design(identity, parts, floor, ceiling)
            for c in d.components:
                c.at = c.fixed
            if any(c.at is None for c in d.components):
                bl.pack(d, margin=.5)
            d.planes, d.rules = dict(planes), rule
            job = bl.route(d, passes=8)
            if best is None or len(job.unrouted) < len(best[0].unrouted):
                best = (job, origin, groups)
            if not job.unrouted:
                job.panel_circuit = circuit_design(job.design)
                return best
    return best


def circuit_design(design):
    """Use the same component identities, pads and nets as the copper router."""
    return {
        "schema": "machine-sim.front-panel-circuit.v1",
        "parts": [{"ref": part.ref, "kind": part.kind, "value": part.value,
                   "pads": [pad.number for pad in part.footprint.pads],
                   **({"track_ohms": TRACK_OHMS} if part.kind in ("pot", "fader") else {}),
                   **({"throws": sum(pad.number.startswith("T") for pad in part.footprint.pads)}
                      if part.kind == "selector" else {}),
                   **getattr(design, "component_models", {}).get(part.ref, {})}
                  for part in design.components],
        "nets": {name: [list(contact) for contact in pads] for name, pads in design.nets.items()},
    }


def circuit_file(job):
    """Sidecar for an order. Its model can change without revising the copper."""
    import json

    design = getattr(job, "panel_circuit", None)
    if design is None:
        return {}
    return {f"{job.design.name}-circuit.json": json.dumps(design, sort_keys=True) + "\n"}


def open_circuit(job, **component_models):
    """Open the electrical design produced with this routed board."""
    from front_panel_circuit import FrontPanelCircuit

    if job.unrouted or getattr(job, "panel_circuit", None) is None:
        raise ValueError("A front-panel circuit needs a completely routed Front Panel Maker job")
    return FrontPanelCircuit(job.panel_circuit, **component_models)


def panel_layouts(machine):
    """Route front boards from the current panel hardware positions."""
    try:
        panel, parts, holes = front_parts(machine)
    except StopIteration:
        return []
    if not parts:
        return []
    pan = next((p for p in machine.parts if (p.attributes or {}).get("hull") == "bottom-pan"), None)
    floor = None if pan is None else pan.position[1] + pan.half_extent_m[1] + 0.0005
    ceiling = panel.position[1] + panel.half_extent_m[1] - 0.003
    return [lay_out(f"{machine.identity}-{k + 1}" if k else machine.identity, group, floor, ceiling)
            for k, group in enumerate(clusters(parts, holes))]


def fit(machine):
    """Stand every front board in `machine` (a Machine, in place) with its ribbons to the main board. Returns the
    boards' routing jobs."""
    from light_table_parts import _contact
    if any(p.part_role == "panel-board" for p in machine.parts):
        return []
    layouts = panel_layouts(machine)
    if not layouts:
        return []
    panel = next(p for p in machine.parts if p.attributes.get("hull") == "front-panel")
    z = panel.position[2] - panel.half_extent_m[2] - BOARD_BEHIND_PANEL
    main = next((p for p in machine.parts if p.part_role == "circuit-board" and p.identity.endswith(".board")), None)
    jobs = []
    for k, (job, (x0, y0), groups) in enumerate(layouts):
        ident = f"{machine.identity}.front_board_{k + 1}"
        shown = {c.ref for c in job.design.components if c.kind in ("pot", "selector", "fader", "header")}
        parts_ = bl.board_mesh(job, ident, (x0, y0, z), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), placed=shown,
                               soldered={c.ref for c in job.design.components}, silkscreen=True)
        parts_[0].part_role = "panel-board"
        parts_[0].attributes.update({"ribbons": {r: list(v) for r, v in groups.items()},
                                     "layers": job.design.layers, "unrouted": len(job.unrouted),
                                     "fabrication_key": bl.fabrication_key(bl.fabrication_files(job)),
                                     "panel_circuit": job.panel_circuit})
        machine.parts += parts_
        machine.lines.append(_contact(f"{machine.identity}.panel_holds_front_board_{k + 1}", panel.identity,
                                      parts_[0].identity))
        jobs.append(job)
        if main is None:
            continue
        top = main.position[1] + main.half_extent_m[1]
        edge = main.position[2] + main.half_extent_m[2]            # the main board's front edge
        for ref, ln in groups.items():
            ph = next(c for c in job.design.components if c.ref == ref)
            hx, hy = x0 + 1e-3 * ph.at[0], y0 + 1e-3 * ph.at[1]
            ways = len(ph.footprint.pads)
            span = 0.5e-3 * (ways // 2) * 1.27 + 0.001
            a = np.array([hx, hy, z - 0.0016 - 0.005])
            b = np.array([hx, top + 0.004, edge - 0.004])
            if b[2] >= a[2]:
                continue                                            # the main board reaches the panel: no run
            mid, length = 0.5 * (a + b), float(np.linalg.norm(b - a))
            along = (b - a) / length
            across = np.array([1.0, 0.0, 0.0])
            machine.parts.append(cbin._box(f"{ident}.ribbon_{ref}", tuple(mid), (span, 0.5 * length, 0.0003),
                                           np.array([across, along, np.cross(along, across)]), "ribbon-grey",
                                           role="ribbon", ribbon={"ways": ways, "pitch_mm": 1.27,
                                                                  "from": f"{ident}.{ref}", "to": main.identity,
                                                                  "lines": list(ln)}))
    return jobs
