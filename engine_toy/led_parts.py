"""Lit panel parts and the machines that carry them: LEDs, LED bar meters,
illuminated buttons; a stereo LED meter and an eight-way signal router.

Every lit element is its own part, role "indicator", declaring `indicator`
= {column, threshold[, above]} (lit while the column is at or over the
threshold, or `above` False: under it) and its `led` (form, colour), in a
lens material per colour (LENS: led-lens-green, -amber, -red, lamp-lens-
white; studio_materials bridges each to its own emitter, so one colour's
photographs light only that colour). Nothing glows in the scene itself: the
bake lights a part's material in its region's photograph, keyed by its
column (rack_animation_bake), as the sampler's disk LED is.

Drawn simple (a drum or a box of lens), and in detail by `detailed_lights`
(fasteners.detailed includes it): a round LED as a 3 mm dome lens in its
black panel-mount holder, a bar meter's segments between their dividers, an
illuminated button as a lens cap in its bezel, a hair of shadow round it.
"""
from __future__ import annotations

import copy

import lab_instrument as lab
import connector_grid
import synth_rack_parts as srp
from light_table_parts import AXIS, _contact
from machines import Machine, MachinePart

LENS = {"green": "led-lens-green", "amber": "led-lens-amber", "red": "led-lens-red", "blue": "led-lens-blue",
        "white": "lamp-lens-white"}
#: each lens dark: tinted glass with no emission (lit_state)
DARK = {lit: lit + "-off" for lit in LENS.values()}
#: a 3 mm round LED: its lens's radius and how far it stands proud; its holder
LED_R, LED_PROUD, HOLDER_R = 0.0015, 0.0027, 0.0026
#: a bar meter's segment (half along the bar, half across, proud) and pitch
SEGMENT_HALF, SEGMENT_PITCH = (0.0016, 0.0026, 0.0004), 0.0042
#: a 30-segment PPM scale, dB: green under -6, amber to -1, red from 0
METER_SCALE = (-40, -35, -30, -27, -24, -21, -18, -16, -14, -12, -10, -9, -8, -7, -6,
               -5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 6, 8, 10, 12)
#: an illuminated push button: its cap (half) and its bezel's rim
LIT_CAP_HALF, BEZEL_RIM = (0.0045, 0.0045, 0.003), 0.0009


def zone(db):
    return "green" if db < -6 else "amber" if db < 0 else "red"


def led(identity, name, x, y, face_z, colour, indicator, *, label=None):
    """A 3 mm round LED in the panel at (x, y): its lens part."""
    attrs = {"shape": "drum", "drum_axis": list(AXIS), "drum_radius_m": HOLDER_R,
             "drum_length_m": LED_PROUD, "indicator": dict(indicator),
             "led": {"form": "round", "colour": colour, "diameter_m": 2 * LED_R}}
    if label:
        attrs["control_label"] = label
    return MachinePart(f"{identity}.led_{name}", "structural-member", (x, y, face_z + 0.5 * LED_PROUD),
                       (HOLDER_R, HOLDER_R, 0.5 * LED_PROUD), mass_kg=0.0003, material=LENS[colour],
                       part_role="indicator", attributes=attrs)


def led_ladder(identity, name, x0, y, face_z, column, *, scale=METER_SCALE, label=None):
    """A horizontal LED bar meter starting at x0 (its first segment's
    centre), one segment per threshold of `scale`, coloured by zone(): (parts,
    lines), its black housing first."""
    n = len(scale)
    length = (n - 1) * SEGMENT_PITCH
    hx, hy, hz = 0.5 * length + SEGMENT_HALF[0] + 0.0012, SEGMENT_HALF[1] + 0.0010, 0.0006
    housing = MachinePart(f"{identity}.ladder_{name}", "structural-member", (x0 + 0.5 * length, y, face_z + hz),
                          (hx, hy, hz), mass_kg=0.002, material="black_matte_paint",
                          part_role="led-housing",
                          attributes={"led_ladder": {"column": column, "scale_db": list(scale)},
                                      **({"control_label": label} if label else {})})
    parts, lines = [housing], []
    for k, db in enumerate(scale):
        c = zone(db)
        seg = MachinePart(f"{identity}.ladder_{name}_seg_{k}", "structural-member",
                          (x0 + k * SEGMENT_PITCH, y, face_z + 2 * hz + SEGMENT_HALF[2]), SEGMENT_HALF,
                          mass_kg=0.00005, material=LENS[c], part_role="indicator",
                          attributes={"indicator": {"column": column, "threshold": float(db)},
                                      "led": {"form": "segment", "colour": c},
                                      "light_group": f"{identity}.ladder_{name}:{c}"})
        parts.append(seg)
        lines.append(_contact(f"{identity}.ladder_{name}_holds_{k}", housing.identity, seg.identity))
    return parts, lines


def lit_button(identity, name, x, y, face_z, colour, attributes, indicator):
    """An illuminated push button: its black bezel, its lens cap (the
    control, `attributes` declaring what it sets) and the lamp behind the
    cap's window (the indicator): (parts, lines)."""
    cx, cy, cz = LIT_CAP_HALF
    bezel = MachinePart(f"{identity}.bezel_{name}", "structural-member", (x, y, face_z + 0.0008),
                        (cx + BEZEL_RIM, cy + BEZEL_RIM, 0.0008), mass_kg=0.001,
                        material="black_matte_paint", part_role="button-bezel")
    cap = MachinePart(f"{identity}.button_{name}", "structural-member", (x, y, face_z + 0.0016 + cz),
                      (cx, cy, cz), mass_kg=0.001, material=LENS[colour], part_role="control-button",
                      attributes={**attributes, "led": {"form": "button", "colour": colour},
                                  "light_group": f"{identity}.button_{name}"})
    lamp = MachinePart(f"{identity}.lamp_{name}", "structural-member",
                       (x, y, face_z + 0.0016 + 2 * cz + 0.00005), (cx - 0.0008, cy - 0.0008, 0.00005),
                       mass_kg=0.00001, material=LENS[colour], part_role="indicator",
                       attributes={"indicator": dict(indicator), "led": {"form": "window", "colour": colour},
                                   "light_group": f"{identity}.button_{name}"})
    return [bezel, cap, lamp], [_contact(f"{identity}.bezel_holds_{name}", bezel.identity, cap.identity),
                                _contact(f"{identity}.cap_lamp_{name}", cap.identity, lamp.identity)]


def rgb_step_button(identity, name, x, y, face_z, attributes, *, track, step, colour):
    """A step switch with three separately driven dies behind one frosted cap."""
    rgb = {"red": (1.0, 0.0, 0.0), "amber": (1.0, 0.35, 0.0),
           "green": (0.0, 1.0, 0.0), "blue": (0.0, 0.0, 1.0)}[colour]
    parts, lines = lit_button(identity, name, x, y, face_z, "red", attributes,
                              {"column": "step", "threshold": step - 0.5, "below": step + 0.5})
    cap, package = parts[1:]
    cap.material = "frosted-glass"
    cap.attributes["led"].update(form="button", colour="rgb")
    cx, cy, z = package.position
    package.position = (cx, cy, z - 0.0022)
    package.half_extent_m = (0.0021, 0.0018, 0.00025)
    package.material = "ivory-nylon"
    package.attributes.pop("indicator")
    package.attributes["led"] = {"form": "rgb-package", "colour": "rgb"}
    for channel, gain, (dx, dy) in zip(("red", "green", "blue"), rgb,
                                      ((-0.0011, -0.0006), (0.0011, -0.0006), (0.0, 0.0007))):
        die = MachinePart(f"{package.identity}.{channel}", "structural-member",
                          (cx + dx, cy + dy, z - 0.0017), (0.0004, 0.0004, 0.00015),
                          mass_kg=1e-6, material=DARK[LENS[channel]], part_role="indicator",
                          attributes={"led": {"form": "rgb-die", "colour": channel},
                                      "light_group": cap.attributes["light_group"],
                                      "step_drive": {"armed": name, "hit": f"hit_{track}", "step": step,
                                                     "default_armed": attributes["latched"], "channel_gain": gain,
                                                     "channel_column": f"track_{track}_led_{channel}_gain"}})
        parts.append(die)
        lines.append(_contact(f"{die.identity}.package", package.identity, die.identity))
    return parts, lines


# ---------------------------------------------------------------------
#  THE MACHINES
# ---------------------------------------------------------------------
def led_meter():
    """A 1U stereo LED meter: two 30-segment PPM bars, L over R; the inputs
    on the back."""
    identity = "led-meter"
    m, (cx, cy), face = srp.rack_chassis(
        identity, "Stereo LED meter",
        "A peak programme meter in 1U: left over right, thirty segments each from -40 to +12 dB, "
        "green, amber from -6, red from 0; the inputs on the back.",
        units=1, depth=0.10, rated_w=6.0,
        law={"module": "led_meter_law", "stages": ["ppm"], "rows": "sample"})
    fz = face
    x0 = cx - 0.5 * (len(METER_SCALE) - 1) * SEGMENT_PITCH
    for c, dy in (("left", 0.0055), ("right", -0.0055)):
        parts, lines = led_ladder(identity, c, x0, cy + dy, fz, f"meter_{c}_db", label=c[0].upper())
        m.parts += parts
        m.lines += lines
    m.parts += connector_grid.rear_grid(m, identity, [("in_left", "IN L", "in_left", "in"),
                                       ("in_right", "IN R", "in_right", "in")])
    return m


def signal_router(inputs=8):
    """A 1U eight-way router: a column per input, its illuminated SELECT
    button (amber while routed: a radio row on `route`) with its SIG (green,
    signal present) and CLIP (red, held) LEDs beside it; OUT's SIG at the
    right; the inputs and the output on the back."""
    import signal_router_law as law
    identity = "signal-router"
    m, (cx, cy), face = srp.rack_chassis(
        identity, "Signal router",
        "Eight inputs, one output: an illuminated SELECT button per input, lit amber on the input "
        "routed, its SIG and CLIP LEDs beside it; the inputs and the output on the back.",
        units=1, depth=0.12, rated_w=8.0,
        law={"module": "signal_router_law", "stages": ["router"], "rows": "sample"})
    fz = face
    pitch = 0.040
    x_first = cx - 0.5 * (inputs - 1) * pitch - 0.02
    for k in range(inputs):
        x = x_first + k * pitch
        parts, lines = lit_button(identity, f"select_{k}", x, cy, fz, "amber", {
            "control_role": "route", "control_label": f"IN {k + 1}", "law_column": "route",
            "control_value": float(k), "control_positions": ["off", "routed"]},
            {"column": "route", "threshold": k - 0.5, "below": k + 0.5})
        m.parts += parts
        m.lines += lines
        m.parts += [led(identity, f"sig_{k}", x + 0.0105, cy + 0.0042, fz, "green",
                        {"column": f"sig_{k}_db", "threshold": law.SIG_THRESHOLD_DB}, label="SIG"),
                    led(identity, f"clip_{k}", x + 0.0105, cy - 0.0042, fz, "red",
                        {"column": f"clip_{k}", "threshold": 1e-6}, label="CLIP")]
    xo = x_first + inputs * pitch
    m.parts.append(led(identity, "sig_out", xo, cy, fz, "green",
                       {"column": "out_db", "threshold": law.SIG_THRESHOLD_DB}, label="OUT"))
    m.parts += connector_grid.rear_grid(m, identity, [(f"in_{k}", f"IN {k + 1}", f"in_{k}", "in")
                                                     for k in range(inputs)] + [("out", "OUT", "out", "out")])
    return m


LED_PARTS = {"led-meter": led_meter, "signal-router": signal_router}


# ---------------------------------------------------------------------
#  DETAIL
# ---------------------------------------------------------------------
def _round_dress(node):
    import numpy as np
    n = np.asarray(node["drum_axis"], np.float64)
    c = np.asarray(node["reference_position"], np.float64)
    face = c - n * 0.5 * float(node["drum_length_m"])
    off = float((face - c) @ n)
    r, h = LED_R, LED_PROUD
    # the lens: its collar, its body, its dome (the node itself)
    dome = [(0.0012, 0), (0.0012, r + 0.0002), (0.0016, r + 0.0002), (0.0016, r)]
    import math
    for k in range(1, 7):
        a = 0.5 * math.pi * k / 6
        dome.append((h - r + r * math.sin(a), r * math.cos(a)))
    dome[-1] = (h, 0.0)
    node.update(shape="lathe", lathe_axis=n.tolist(), lathe_segments=28,
                lathe_profile_m=[[z + off, rr] for z, rr in dome])
    holder = MachinePart(f"{node['identity']}.holder", "structural-member", tuple(face.tolist()),
                         (HOLDER_R, HOLDER_R, 0.001), mass_kg=0.0002, material="black_matte_paint",
                         part_role="led-dress",
                         attributes={"shape": "lathe", "lathe_axis": n.tolist(), "lathe_segments": 28,
                                     "lathe_profile_m": [[0, r + 0.00005], [0, HOLDER_R], [0.0008, HOLDER_R],
                                                         [0.0013, HOLDER_R - 0.0004],
                                                         [0.0013, r + 0.00005], [0, r + 0.00005]]})
    return [holder] + _round_interior(node["identity"], face, n)


def _round_interior(ident, face, n):
    """Behind the panel: the LED's two leads, bent back to the board (the
    anode the longer, as it comes from the reel)."""
    import panel_controls as pc
    down, side = pc.panel_frame(n)
    back = face - n * pc.PANEL_T
    out = [MachinePart(f"{ident}.base", "structural-member", tuple((back - n * 0.0005).tolist()),
                       (LED_R + 0.0003,) * 2 + (0.0005,), mass_kg=1e-5, material="smoked-glass",
                       part_role="interior",
                       attributes={"shape": "lathe", "lathe_axis": n.tolist(), "lathe_segments": 20,
                                   "lathe_profile_m": [[-0.0005, 0], [-0.0005, LED_R + 0.0003],
                                                       [0.0005, LED_R + 0.0003], [0.0005, 0]]})]
    for k, (sgn, length) in enumerate(((-1, 0.006), (1, 0.0075))):
        out.append(MachinePart(f"{ident}.lead_{k}", "structural-member",
                               tuple((back - n * (0.001 + 0.5 * length) + side * sgn * 0.00127).tolist()),
                               (0.00025, 0.00025, 0.5 * length), mass_kg=1e-6, material="nickel-plate",
                               part_role="interior",
                               attributes={"box_axes": [side.tolist(), down.tolist(), n.tolist()]}))
    return out


def _segment_dress(doc, housing):
    """The dividers between a ladder's segments: black fins standing as
    proud as the lenses."""
    import numpy as np
    c = np.asarray(housing["reference_position"], np.float64)
    hx, hy, hz = housing["body_half_extent_m"]
    n = len(housing["led_ladder"]["scale_db"])
    x0 = c[0] - 0.5 * (n - 1) * SEGMENT_PITCH
    # behind the panel: the bar module's white body (its segments' reflector
    # cells), the panel's 3 mm in front of it
    out = [MachinePart(f"{housing['identity']}.module", "structural-member",
                       (c[0], c[1], c[2] - hz - 0.0030 - 0.00275), (hx - 0.0006, hy - 0.0002, 0.00275),
                       mass_kg=0.002, material="white-enamel", part_role="interior")]
    for k in range(n + 1):
        x = x0 + (k - 0.5) * SEGMENT_PITCH
        out.append(MachinePart(f"{housing['identity']}.fin_{k}", "structural-member",
                               (x, c[1], c[2] + hz + SEGMENT_HALF[2] + 0.0001),
                               (0.0002, SEGMENT_HALF[1] + 0.0002, SEGMENT_HALF[2] + 0.0001), mass_kg=1e-5,
                               material="black_matte_paint", part_role="led-dress"))
    for side in (-1, 1):
        out.append(MachinePart(f"{housing['identity']}.module_pins_{'top' if side > 0 else 'bottom'}",
                               "structural-member",
                               (c[0], c[1] + side * (hy - 0.0008), c[2] - hz - 0.0030 - 0.0055 - 0.0020),
                               (hx - 0.0015, 0.00025, 0.0020), mass_kg=1e-5, material="nickel-plate",
                               part_role="interior"))
        out.append(MachinePart(f"{housing['identity']}.rail_{'top' if side > 0 else 'bottom'}",
                               "structural-member",
                               (c[0], c[1] + side * (SEGMENT_HALF[1] + 0.0004), c[2] + hz + SEGMENT_HALF[2] + 0.0001),
                               (hx - 0.0006, 0.0002, SEGMENT_HALF[2] + 0.0001), mass_kg=1e-5,
                               material="black_matte_paint", part_role="led-dress"))
    return out


def _button_dress(doc, cap):
    """An illuminated button: the cap's sides drawn as its frosted skirt (a
    hair narrower than its top), a shadow gap inside the bezel."""
    import numpy as np
    c = np.asarray(cap["reference_position"], np.float64)
    hx, hy, hz = cap["body_half_extent_m"]
    cap["body_half_extent_m"] = [hx - 0.0003, hy - 0.0003, hz]
    face = c[2] - hz - 0.0016
    back = face - 0.003
    body_d = 0.0105
    interior = [MachinePart(f"{cap['identity']}.switch_body", "structural-member",
                            (c[0], c[1], back - 0.5 * body_d), (hx - 0.0002, hy - 0.0002, 0.5 * body_d),
                            mass_kg=0.002, material="black_matte_paint", part_role="interior")]
    for k, sgn in enumerate((-1, 1)):
        interior.append(MachinePart(f"{cap['identity']}.clip_{k}", "structural-member",
                                    (c[0] + sgn * (hx - 0.0001), c[1], back - 0.0025),
                                    (0.00015, 0.5 * hy, 0.0025), mass_kg=1e-5, material="steel-plate",
                                    part_role="interior"))
    # the switch's two contacts (inner) and the lamp's two (outer), out of the back
    for k, x in enumerate((-0.0035, -0.00125, 0.00125, 0.0035)):
        interior.append(MachinePart(f"{cap['identity']}.pin_{k}", "structural-member",
                                    (c[0] + x, c[1] - 0.5 * hy, back - body_d - 0.00175),
                                    (0.0004, 0.00015, 0.00175), mass_kg=1e-6,
                                    material="gold-plate" if k in (1, 2) else "nickel-plate",
                                    part_role="interior"))
    gap = MachinePart(f"{cap['identity']}.gap", "structural-member", (c[0], c[1], c[2] - hz + 0.0001),
                        (hx + 0.0004, hy + 0.0004, 0.0001), mass_kg=1e-6, material="black_matte_paint",
                        part_role="led-dress")
    if cap["led"].get("colour") == "rgb":
        return [*interior, gap]
    return [*interior, gap, MachinePart(f"{cap['identity']}.crown", "structural-member", (c[0], c[1], c[2] + hz - 0.0004),
                        (hx, hy, 0.0004), mass_kg=1e-6, material=cap["material"], part_role="led-dress",
                        attributes={k: cap[k] for k in ("light_group",) if cap.get(k)})]


def detailed_lights(doc):
    """`doc` with every LED, bar meter and illuminated button drawn in detail
    (see the module's note). Idempotent."""
    doc = copy.deepcopy(doc)
    added_nodes, added_edges = [], []
    for node in list(doc["nodes"]):
        if node.get("lights_detailed"):
            continue
        form = (node.get("led") or {}).get("form")
        if form == "round" and node.get("shape") == "drum":
            dress = _round_dress(node)
        elif node.get("part_role") == "led-housing":
            dress = _segment_dress(doc, node)
        elif form == "button":
            dress = _button_dress(doc, node)
        else:
            continue
        node["lights_detailed"] = True
        host = Machine(identity=node["identity"], label="light dress", power="self-contained",
                       medium="mechanical", note="")
        host.parts = dress
        host.lines = [_contact(f"{node['identity']}.dress_{k}", dress[0].identity, p.identity)
                      for k, p in enumerate(dress[1:])]
        graph = host.build_graph()
        for added in graph["nodes"]:
            if node.get("placement") is not None:
                added["placement"] = node["placement"]
            added_nodes.append(added)
        added_edges += graph["edges"]
    doc["nodes"] = list(doc["nodes"]) + added_nodes
    doc["edges"] = list(doc.get("edges", [])) + added_edges
    return doc


# ---------------------------------------------------------------------
#  LIT OR DARK, FROM THE LAW'S COLUMNS
# ---------------------------------------------------------------------
def is_lit(indicator, values):
    """Whether an indicator declaration ({column, threshold[, below]}, or
    above False: lit under the threshold) is lit with its column at
    `values[column]`. A column `values` does not name is dark."""
    v = values.get(indicator["column"])
    if v is None:
        return False
    if indicator.get("above") is False:
        return v < indicator["threshold"]
    return v >= indicator["threshold"] and ("below" not in indicator or v < indicator["below"])


def lit_state(doc, values):
    """`doc` (a machine's graph, simple or detailed) with each lit part lit or
    dark as its indicator reads `values` (column -> value): a dark one's lens
    swapped for its dark glass (DARK). A lamp button's cap and crown follow
    their window (one light group). Columns are named as the machine's own
    (a placed machine's under its placement: "unit/meter_left_db" also
    matches). RGB step switches emit a gain for each die from arm state, the
    matching track hit, and its optional colour-drive column."""
    import copy
    doc = copy.deepcopy(doc)

    def value_for(node):
        ind = node["indicator"]
        unit = node["identity"].rsplit("/", 1)[0] + "/" if "/" in node["identity"] else ""
        return {ind["column"]: values[unit + ind["column"]]} if unit + ind["column"] in values else values

    lit_groups, dark_groups = set(), set()
    for n in doc["nodes"]:
        drive = n.get("step_drive")
        if drive:
            unit = n["identity"].rsplit("/", 1)[0] + "/" if "/" in n["identity"] else ""

            def column(name, default):
                return values.get(unit + name, values.get(name, default))

            armed = column(drive["armed"], drive["default_armed"]) >= 0.5
            hit = column("step", -1) == drive["step"] and column(drive["hit"], 0) >= 0.5
            colour = min(1.0, max(0.0, column(drive["channel_column"], drive["channel_gain"])))
            gain = colour * (1.0 if armed and hit else 0.08 if armed else 0.0)
            material = LENS[n["led"]["colour"]]
            n["material"] = material if gain else DARK[material]
            n["emission_gain"] = gain
        if n.get("indicator") and (n.get("material") in DARK or n.get("material") in DARK.values()):
            lit = is_lit(n["indicator"], value_for(n))
            base = n["material"][:-4] if n["material"].endswith("-off") else n["material"]
            n["material"] = base if lit else DARK[base]
            if n.get("light_group"):
                (lit_groups if lit else dark_groups).add(n["light_group"])
    for n in doc["nodes"]:
        g = n.get("light_group")
        if g and not n.get("indicator") and (g in lit_groups or g in dark_groups):
            base = n["material"][:-4] if n["material"].endswith("-off") else n["material"]
            n["material"] = base if g in lit_groups else DARK[base]
    return doc
