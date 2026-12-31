"""Physical pose sets for the native port of the rack photograph baker."""

import json
import math
import shlex

import lcd_digits
from rack_control_pose import control_angles


IDENTITY = tuple(int(i % 5 == 0) for i in range(16))
HIDDEN = (0,) * 15 + (1,)
GLYPHS = "0123456789 "


def rotate_pointer(center, angle):
    x, y, _ = center
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return (c, -s, 0, 0, s, c, 0, 0, 0, 0, 1, 0, x - c*x - s*y, y + s*x - c*y, 0, 1)


def selector_layers(nodes, face, board, fields):
    """Photographic keys for the real selector fields a fitted board reports."""
    import numpy as np

    for control in face:
        field = control.get("action")
        if field not in fields or not (pointer := control.get("pointer")):
            continue
        knob = nodes[control["id"]]
        angle = nodes[pointer]["pointer_angle_deg"]
        sweep = knob.get("control_sweep_deg", 360.)
        angles = control_angles({"min_deg": -sweep / 2, "max_deg": sweep / 2,
                                 "positions": knob["control_positions"]}, None)
        at = knob["reference_position"]
        frame = np.eye(4)
        frame[:3, :3] = np.column_stack((control["right"], control["up"], control["normal"]))
        frame[:3, 3] = at
        inverse = np.linalg.inv(frame)
        poses = []
        for detent in angles:
            local = np.asarray(rotate_pointer((0., 0., 0.), detent - angle)).reshape((4, 4), order="F")
            poses.append((frame @ local @ inverse).ravel(order="F").tolist())
        radius = max(knob["body_half_extent_m"][:2]) + .002
        yield {"layer": control["id"], "pointer": pointer, "board": board, "field": field,
               "center": at, "half": [radius, radius], "poses": poses}


def records(graph, routes, bench, bench_table, owners, next_pose):
    """Assign real moving parts to photo-only overrides of their placed poses."""
    nodes = {p["identity"]: p for p in graph["nodes"]}
    pointers = {}
    for edge in graph["edges"]:
        a, b = (nodes[edge[end]] for end in ("a", "b"))
        if a.get("part_role") == "control-pointer":
            a, b = b, a
        if a.get("part_role") == "control-knob" and b.get("part_role") == "control-pointer":
            pointers[a["identity"]] = b
    files = bench_table.read_text(encoding="utf-8").splitlines() if bench_table else ()     # a rack without LCD readouts has none
    initial = {(placement, field): float(value) for line in files if line.startswith("value ")
               for _, placement, field, value in [line.split()]}
    base = []
    out = []

    def pose(part, shown=True):
        nonlocal next_pose
        owners[part] = next_pose
        next_pose += 1
        if not shown:
            out.append(f"map_hidden_pose {owners[part]}")
        return owners[part]

    def key(layer, value, center, half, changes):
        words = ("map_photo_key", json.dumps(layer), value, *center, *half, len(changes),
                 *(number for index, matrix in changes for number in (index, *matrix)))
        out.append(" ".join(map(str, words)))

    for route in routes:
        _, machine, identity, field, step, kind = shlex.split(route)
        node = nodes[identity]
        if not (pointer := pointers.get(identity)):
            continue
        angle = pointer["pointer_angle_deg"]
        positions = node.get("control_positions")
        sweep = node.get("control_sweep_deg", 360.)
        if kind == "sign":
            positions, sweep = (-1, 1), 60.
        angles = control_angles({"min_deg": -sweep / 2, "max_deg": sweep / 2, "positions": positions}, 9)
        center = node["reference_position"]
        radius = max(node["body_half_extent_m"][:2]) + .002
        index = pose(pointer["identity"])
        out.append(f'map_photo_state {json.dumps(machine)} {json.dumps(identity)} {json.dumps(field)} '
                   f'{kind} {step} {len(angles)} {min(range(len(angles)), key=lambda k: abs(angles[k]-angle))}')
        for k, at in enumerate(angles):
            key(identity, k, center, (radius, radius), [(index, rotate_pointer(center, at-angle))])

    prefix = bench + "/"
    for readout in nodes.values() if bench_table else ():
        name = readout["identity"]
        if not name.startswith(prefix) or not readout.get("readout", {}).get("prefix_annunciator"):
            continue
        placement = name[len(prefix):].split("/", 1)[0]
        field = readout["readout"]["setting"]
        if (placement, field) not in initial:
            continue
        glyphs, kilo = lcd_digits.frequency_state(initial[placement, field])
        machine = prefix + placement
        center = readout["reference_position"]
        slot_positions = (*lcd_digits.SLOT_X_M, lcd_digits.K_X_M)
        segments = [p for p in nodes.values() if p["identity"].startswith(name + "_") and p.get("tone_segment")]
        for slot, x in enumerate(slot_positions):
            annunciator = slot == lcd_digits.SLOT_COUNT
            label = name + ("/annunciator/k" if annunciator else f"/digit/{slot}")
            selected = [p for p in segments if (p.get("annunciator") == "k" if annunciator else p.get("digit_slot") == slot)]
            enabled = [(pose(p["identity"], kilo if annunciator else p["segment"] in lcd_digits.SEGMENTS[glyphs[slot]]),
                        None if annunciator else p["segment"]) for p in selected]
            if not enabled:
                raise ValueError(f"{label}: LCD has no fitted strokes")
            base.extend(index for index, _ in enabled)
            out.append(f'map_photo_state {json.dumps(machine)} {json.dumps(label)} {json.dumps(field)} '
                       f'{"kilo" if annunciator else "digit"} 0 {2 if annunciator else len(GLYPHS)} {slot}')
            half = .48 * min(abs(x - v) for v in slot_positions if v != x)
            at = (center[0]+x, center[1] - (.0015 if slot >= 5 else 0), center[2]+.0009)
            for k, glyph in enumerate((False, True) if annunciator else GLYPHS):
                key(label, k, at, (half, .0058 if slot < 5 else .004),
                    [(index, IDENTITY if (glyph if annunciator else segment in lcd_digits.SEGMENTS[glyph]) else HIDDEN)
                     for index, segment in enabled])
    if base:
        out.append("map_photo_base " + " ".join(map(str, base)))
    return out, next_pose


def led_records(machine, digits, lamps):
    """The same layers for LEDs, whose strokes and lamps are parts of their own, shown or hidden by a pose. `digits`: (layer,
    field, place, center, half, {segment: pose}), the place counted from the units; the field is the number shown, or below 0
    for a blank display. `lamps`: (layer, field, center, half, pose), the field 0 or 1. Every one of them is dark in the base."""
    import segment_display

    out = ["map_photo_base " + " ".join(str(index) for *_, strokes in digits for index in strokes.values()) + " "
           + " ".join(str(index) for *_, index in lamps)]

    def key(layer, value, center, half, changes):
        words = ("map_photo_key", json.dumps(layer), value, *center, *half, len(changes),
                 *(number for index, shown in changes for number in (index, *(IDENTITY if shown else HIDDEN))))
        out.append(" ".join(map(str, words)))

    for layer, field, place, center, half, strokes in digits:
        out.append(f"map_photo_state {json.dumps(machine)} {json.dumps(layer)} {json.dumps(field)} digit 0 {len(GLYPHS)} {4 - place}")
        for k, glyph in enumerate(GLYPHS):
            key(layer, k, center, half, [(index, letter in segment_display.GLYPHS.get(glyph, "")) for letter, index in strokes.items()])
    for layer, field, center, half, index in lamps:
        out.append(f"map_photo_state {json.dumps(machine)} {json.dumps(layer)} {json.dumps(field)} switch 2 2 0")
        for k in (0, 1):
            key(layer, k, center, half, [(index, bool(k))])
    return out
