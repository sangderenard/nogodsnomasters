"""Drawings of a machine, generated from the machine itself: its front and back panels, its chips' and ribbons'
pinouts, its netlist. SVG, one sheet each, so a sheet is never out of step with the mesh and the boards it shows.

  panel_sheet(machine, side)  the panel as seen from that side: every part on it outlined at scale (a box as its
                              rectangle, a drum as its circle), its legend beside it, the rack ears and the unit lines
  pinout_sheet(board_machine) every chip of a pcb.Machine as a block: its inputs left, its outputs right, its state
                              pins below, each with its signal; every ribbon as a numbered conductor table; every
                              panel connector and the chip pin it brings out
  netlist_sheet(components)   the schematic's components (ref, kind, value, nets, what drives it) and every net
                              with the component terminals on it
"""
from __future__ import annotations

import html

import numpy as np

INK, FAINT, PAPER = "#1b1b1b", "#9a9a9a", "#fbfaf6"
MM = 1000.0


def _svg(width, height, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" '
            f'viewBox="0 0 {width:.1f} {height:.1f}" font-family="DejaVu Sans Mono, monospace">'
            f'<rect width="100%" height="100%" fill="{PAPER}"/>'
            f'<text x="16" y="26" font-size="16" font-weight="bold" fill="{INK}">{html.escape(title)}</text>'
            + "".join(body) + "</svg>")


def _nodes(machine):
    return machine.build_graph()["nodes"]


def panel_sheet(machine, side="front", *, scale=2.4, depth_mm=4.0):
    """the panel of `side` (front or back) at `scale` px a millimetre: the parts on its face, outlined."""
    nodes = _nodes(machine)
    pts = [(np.asarray(n["reference_position"]), np.asarray(n.get("body_half_extent_m", (0, 0, 0)))) for n in nodes]
    sign = 1.0 if side == "front" else -1.0
    hull = next((n for n in nodes if n.get("hull") == f"{side}-panel"), None)
    if hull is not None:
        hp, hh = np.asarray(hull["reference_position"]), np.asarray(hull["body_half_extent_m"])
        face = hp[2] + sign * hh[2]
        x_lo, x_hi, y_lo, y_hi = hp[0] - hh[0] - 0.02, hp[0] + hh[0] + 0.02, hp[1] - hh[1] - 0.01, hp[1] + hh[1] + 0.01
    else:
        # no panel hull (a monolight's rear plate, a desk unit): the panel is wherever the labelled
        # controls and connectors sit; such a machine has one control face, drawn as its "front"
        marked = [(p, h) for n, (p, h) in zip(nodes, pts) if n.get("control_label") or n.get("connector")]
        if side != "front" or not marked:
            marked = []
        if marked:
            face = max(p[2] + h[2] for p, h in marked)
            x_lo = min(p[0] - h[0] for p, h in marked) - 0.01
            x_hi = max(p[0] + h[0] for p, h in marked) + 0.01
            y_lo = min(p[1] - h[1] for p, h in marked) - 0.01
            y_hi = max(p[1] + h[1] for p, h in marked) + 0.01
            depth_mm = max(depth_mm, 1000 * (face - min(p[2] - h[2] for p, h in marked)))
        else:
            face, x_lo, x_hi, y_lo, y_hi = 0.0, 1.0, -1.0, 1.0, -1.0      # an empty window: no panel
    on = [] if hull is None else [(hull, hp, hh)]
    for n, (p, h) in zip(nodes, pts):
        if n is hull:
            continue
        reaches = (p[2] + sign * h[2]) * sign >= face * sign - depth_mm / MM
        inside = (p[2] - sign * h[2]) * sign <= face * sign + 0.08
        within = x_lo <= p[0] <= x_hi and y_lo <= p[1] <= y_hi
        tiny = max(h[0], h[1]) < 0.0012 and not n.get("control_label")
        if not (reaches and inside and within) or tiny or n.get("print") or h[0] > 0.2 or h[1] > 0.06:
            continue
        on.append((n, p, h))
    if not on:          # nothing on that face (a light, a rack frame, a parts tray): say so on the sheet
        return _svg(520, 120, [f'<text x="40" y="70" font-size="11" fill="{FAINT}">no {side} panel: '
                               f'nothing on this face carries a control or a connector</text>'],
                    f"{machine.identity}  {side} panel")
    all_x = [p[0] * sign + s * h[0] for _, p, h in on for s in (-1, 1)]
    all_y = [p[1] + s * h[1] for _, p, h in on for s in (-1, 1)]
    x0, x1, y0, y1 = min(all_x), max(all_x), min(all_y), max(all_y)
    pad = 40
    W = max((x1 - x0) * MM * scale + 2 * pad, 560)
    H = (y1 - y0) * MM * scale + 2 * pad + 60
    X = lambda x: pad + (x - x0) * MM * scale                  # noqa: E731
    Y = lambda y: 60 + pad + (y1 - y) * MM * scale              # noqa: E731
    body = [f'<rect x="{X(x0):.1f}" y="{Y(y1):.1f}" width="{(x1 - x0) * MM * scale:.1f}" '
            f'height="{(y1 - y0) * MM * scale:.1f}" fill="none" stroke="{FAINT}" stroke-dasharray="4 3"/>']
    labels = []
    for n, p, h in sorted(on, key=lambda t: -t[2][0] * t[2][1]):
        cx, cy = p[0] * sign, p[1]
        if n.get("shape") in ("drum", "lathe") and abs(h[0] - h[1]) < 0.3 * max(h[0], h[1], 1e-6):
            body.append(f'<circle cx="{X(cx):.1f}" cy="{Y(cy):.1f}" r="{max(h[0], h[1]) * MM * scale:.1f}" '
                        f'fill="none" stroke="{INK}" stroke-width="0.8"/>')
        else:
            body.append(f'<rect x="{X(cx - h[0]):.1f}" y="{Y(cy + h[1]):.1f}" width="{2 * h[0] * MM * scale:.1f}" '
                        f'height="{2 * h[1] * MM * scale:.1f}" fill="none" stroke="{INK}" stroke-width="0.6"/>')
        label = n.get("control_label")
        if label:
            labels.append((X(cx), Y(cy - h[1]) + 11, label))
        conn = n.get("connector")
        if conn and not label and n.get("part_role") not in ("ribbon-header", "ribbon-socket"):
            labels.append((X(cx), Y(cy - h[1]) + 11, str(conn)))
    for x, y, t in labels:
        body.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="8.5" text-anchor="middle" fill="{INK}">'
                    f'{html.escape(t)}</text>')
    w_mm, h_mm = (x1 - x0) * MM, (y1 - y0) * MM
    body.append(f'<text x="{pad}" y="{H - 10:.0f}" font-size="10" fill="{FAINT}">{side.upper()} PANEL, '
                f'{w_mm:.1f} x {h_mm:.1f} mm, {"seen from the front" if side == "front" else "seen from behind"}; '
                f'{len(on)} parts</text>')
    return _svg(W, H, body, f"{machine.identity}  {side} panel")


def _chip_block(chip, x, y):
    ins = [p for p in chip.pins if p.direction == "in"]
    outs = [p for p in chip.pins if p.direction == "out"]
    states = [p for p in chip.pins if p.direction == "state"]
    rows = max(len(ins), len(outs), 1)
    w, row = 260, 15
    h = 34 + rows * row + (12 + len(states) * row if states else 0)
    b = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff" stroke="{INK}" stroke-width="1.2"/>',
         f'<text x="{x + w / 2}" y="{y + 15}" font-size="11" font-weight="bold" text-anchor="middle">'
         f'{html.escape(chip.name)}</text>',
         f'<text x="{x + w / 2}" y="{y + 27}" font-size="8.5" text-anchor="middle" fill="#555">'
         f'{chip.kind.upper()}{f" x{chip.batch}" if chip.batch > 1 else ""}</text>']
    for k, p in enumerate(ins):
        yy = y + 42 + k * row
        b.append(f'<line x1="{x - 18}" y1="{yy - 3}" x2="{x}" y2="{yy - 3}" stroke="{INK}"/>')
        b.append(f'<text x="{x + 4}" y="{yy}" font-size="8.5">{html.escape(p.name)}</text>')
        b.append(f'<text x="{x - 21}" y="{yy}" font-size="7.5" text-anchor="end" fill="#555">'
                 f'{html.escape(p.signal.legend())}</text>')
    for k, p in enumerate(outs):
        yy = y + 42 + k * row
        b.append(f'<line x1="{x + w}" y1="{yy - 3}" x2="{x + w + 18}" y2="{yy - 3}" stroke="{INK}"/>')
        b.append(f'<text x="{x + w - 4}" y="{yy}" font-size="8.5" text-anchor="end">{html.escape(p.name)}</text>')
        b.append(f'<text x="{x + w + 21}" y="{yy}" font-size="7.5" fill="#555">{html.escape(p.signal.legend())}</text>')
    if states:
        sy = y + 34 + rows * row + 6
        b.append(f'<line x1="{x}" y1="{sy - 2}" x2="{x + w}" y2="{sy - 2}" stroke="{FAINT}" stroke-dasharray="3 2"/>')
        for k, p in enumerate(states):
            yy = sy + 10 + k * row
            b.append(f'<text x="{x + 4}" y="{yy}" font-size="8.5">&#x21bb; {html.escape(p.name)}  '
                     f'<tspan fill="#555" font-size="7.5">{html.escape(p.signal.legend())}</tspan></text>')
    return b, h


def pinout_sheet(board_machine):
    """every chip, ribbon and connector of a pcb.Machine."""
    body, y = [], 50
    col_x = (150, 640)
    for board in board_machine.boards:
        body.append(f'<text x="16" y="{y + 14}" font-size="13" font-weight="bold">{html.escape(board.name.upper())} '
                    f'BOARD</text>')
        y += 28
        heights = [0, 0]
        for k, chip in enumerate(board.chips):
            c = k % 2
            b, h = _chip_block(chip, col_x[c], y + heights[c])
            body += b
            heights[c] += h + 18
            if chip.source:
                body.append(f'<text x="{col_x[c]}" y="{y + heights[c] - 6}" font-size="7.5" fill="#777">'
                            f'{html.escape(chip.source[:80])}</text>')
                heights[c] += 6
        y += max(heights) + 10
    body.append(f'<text x="16" y="{y + 14}" font-size="13" font-weight="bold">RIBBONS AND HARNESSES</text>')
    y += 26
    for r in board_machine.ribbons:
        by_pin = {}
        for g in r.ground:
            by_pin[g] = "GND"
        by_pin.update(r.fixed)
        chips = board_machine.chips()
        for writer, first in r.carries.items():
            c, p = writer.split(".", 1)
            lanes = chips[c].pin(p).signal.lanes
            for k in range(lanes):
                by_pin[first + k] = writer + (f"[{k}]" if lanes > 1 else "")
        body.append(f'<text x="16" y="{y + 10}" font-size="10" font-weight="bold">{html.escape(r.name)}  '
                    f'<tspan font-weight="normal" fill="#555">{r.kind.upper()} {r.pins}-pin, {r.a} &#x2194; {r.b}'
                    f'{"" if r.part else " (not drawn)"}</tspan></text>')
        y += 16
        half = (r.pins + 1) // 2
        for k in range(r.pins):
            pin = k + 1
            col, line = (0, k) if r.kind == "harness" else ((k % 2), k // 2)
            if r.kind == "harness":
                col, line = (0 if k < half else 1), (k if k < half else k - half)
            xx, yy = 40 + col * 360, y + 11 * line
            what = by_pin.get(pin, "n/c")
            colour = "#999" if what in ("GND", "n/c") else INK
            body.append(f'<text x="{xx}" y="{yy + 9}" font-size="8.5" fill="{colour}">{pin:>2}  '
                        f'{html.escape(str(what))}</text>')
        y += 11 * (half if r.kind == "harness" else (r.pins + 1) // 2) + 12
    body.append(f'<text x="16" y="{y + 14}" font-size="13" font-weight="bold">PANEL CONNECTORS</text>')
    y += 26
    for c in board_machine.connectors:
        body.append(f'<text x="40" y="{y}" font-size="8.5">{html.escape(c.name):<18} {html.escape(c.kind):<16} '
                    f'&#x2192; {html.escape(c.pin):<26} <tspan fill="#777">{html.escape(c.part)}</tspan></text>')
        y += 12
    return _svg(1180, y + 20, body, f"{board_machine.name}  boards, pinouts")


def netlist_sheet(components, title):
    """the schematic's components and nets."""
    body, y = [], 52
    cols = (16, 110, 200, 330, 560, 760)
    for x, h in zip(cols, ("REF", "KIND", "VALUE", "NETS", "DRIVEN BY", "NOTE")):
        body.append(f'<text x="{x}" y="{y}" font-size="9" font-weight="bold">{h}</text>')
    y += 14
    nets = {}
    for c in components:
        value = c.value
        if isinstance(value, float):
            value = f"{value:.3g}"
        elif isinstance(value, dict):
            value = "/".join(f"{v:g}" for v in value.values())
        cells = (c.ref, c.kind, str(value if value is not None else ""), " ".join(c.nodes), c.driven, c.note)
        for x, t in zip(cols, cells):
            body.append(f'<text x="{x}" y="{y}" font-size="8.5">{html.escape(str(t)[:46])}</text>')
        y += 12
        for k, n in enumerate(c.nodes):
            nets.setdefault(n, []).append(f"{c.ref}.{k + 1}")
    y += 16
    body.append(f'<text x="16" y="{y}" font-size="11" font-weight="bold">NETS</text>')
    y += 14
    for n, terms in sorted(nets.items()):
        body.append(f'<text x="16" y="{y}" font-size="8.5"><tspan font-weight="bold">{html.escape(n):<10}</tspan> '
                    f'{html.escape(", ".join(terms))}</text>')
        y += 12
    return _svg(1100, y + 20, body, title)


def write_all(model, out_dir):
    """every sheet of a UPS model into out_dir: front, back, boards, netlist."""
    from pathlib import Path

    import pcb_ups
    import ups_parts
    import ups_schematic
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    mesh = ups_parts.ups(model)
    machine = pcb_ups.ups_machine(mesh)
    sheets = {"front": panel_sheet(mesh, "front"), "back": panel_sheet(mesh, "back"),
              "boards": pinout_sheet(machine),
              "netlist": netlist_sheet(ups_schematic.components_of(mesh), f"{model}  schematic: components and nets")}
    paths = []
    for name, svg in sheets.items():
        p = out / f"{model}_{name}.svg"
        p.write_text(svg)
        paths.append(p)
    return paths
