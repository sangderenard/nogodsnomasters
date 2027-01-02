"""Fit the manufactured five-channel delivery driver and its stationary leads."""

from dataclasses import replace

import numpy as np

import board_layout as bl
from assembly_ports import PartPort
from connector_bin import _box, _lathe, ribbon_socket
from electrical_hardware import build_cable
from hardware_catalogue import flexible_power
from hardware_construction import authored
from light_table_parts import _contact, _machine, _port
from machines import MachineLine


X, Y, Z = np.eye(3)
CHANNELS = ("red", "green", "blue", "nir", "uv")
ROOT = "delivery_driver"
ROLES = ("positive", "return")


def _pair(nodes, roles):
    return {r: next(p for n in nodes for p in n.get("ports", ()) if p.get("port_role") == name)
            for r, name in zip(ROLES, roles, strict=True)}


def _retired_copper(doc, terminal_ids):
    """Locate the former can leads and programmer supply leads by their contacts."""
    nodes = {n["identity"]: n for n in doc["nodes"]}
    terminals = {p["identity"] for n in nodes.values() for p in n.get("ports", ())
                 if p.get("port_role") in {"supply-input-positive", "supply-input-negative"}}
    ends, old = set(), []
    for edge in doc["edges"]:
        if edge.get("constraint") != "insulated-copper-wire":
            continue
        a, b = edge["a"], edge["b"]
        connected = {p.get("connected_to") for key in (a, b) for p in nodes[key].get("ports", ())}
        if connected & (terminal_ids | terminals):
            ends.update((a, b))
            old.append(edge["identity"])
    return ends, old


def _land(machine, identity, a, b, net, **attributes):
    machine.lines.append(MachineLine(identity, a.part, b.part, constraint="electrical", radius=.0003,
                         material="copper", circuit_identity=net, attributes={
                             "a_port": a.identity, "b_port": b.identity, "in_view": False,
                             "structural_participation": False, **attributes}))


def _terminal(part, pin, at, outward, role):
    _port(part, str(pin), "electrical-contact", at, outward, .0004, mating=False, role=role)
    return part.ports[-1]


def _lead(identity, pair_a, pair_b, bends, *, awg, radius):
    """Build from the stock conductor schedule, keeping the formed route as copper length."""
    def centre(pair):
        return np.mean([pair[role]["position"] for role in ROLES], axis=0)

    points = (centre(pair_a), *bends, centre(pair_b))
    service = authored({"identity": "light-table.delivery.5vdc", "arrangement": "dc-two-wire",
                        "line_voltage_v": 5., "frequency_hz": 0., "line_neutral_voltage_v": None},
                       "electrical-service", "The placed bench supply and the fitted delivery driver")
    catalogue = flexible_power(identity, "industrial", awg, ROLES, service)
    cable = build_cable(catalogue, identity=identity, points=points, preview_radius_m=radius)
    for part, pair in zip(cable.parts, (pair_a, pair_b), strict=True):
        pin = part.ports[0]
        pin.position = np.asarray(pair["positive"]["position"])
        pin.connected_to = pair["positive"]["identity"]
        ret = pair["return"]
        part.ports.append(PartPort(f"{part.identity}.return", part.identity, "electrical-cable-end",
                                   np.asarray(ret["position"]), pin.direction.copy(), pin.radius_m,
                                   False, connected_to=ret["identity"], fluid="electricity"))
    graph = cable.build_graph()
    for node in graph["nodes"]:
        node["placement"] = ROOT
    return graph


def _clear_panel(machine, name, at, u, v, hw, hh, holes=()):
    from printed_parts import _circle

    n = np.cross(u, v)
    panel = _box(name, at, (hw, hh, .001), (u, v, n), "black_anodize", role="driver-enclosure")
    panel.attributes.update(shape="panel", panel_thickness_m=.002, panel_corners_m=[
        (a * hw * u + b * hh * v).tolist() for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
        panel_holes_m=[[(x * u + y * v).tolist() for x, y in _circle(a, b, r, 16)] for a, b, r in holes])
    machine.parts.append(panel)
    return panel


def _enclosure(machine, deck_node, origin, size, height, exits):
    """Deck tray, removable sheet lid, and the actual perforated gland walls."""
    hw, hh = .5 * np.asarray(size) + .009
    base = np.asarray(origin) + .5 * size[0] * Z + .5 * size[1] * X
    base[1] = exits["deck"] + .0015
    tray = _box(f"{ROOT}/tray", base, (hh, .0015, hw), np.eye(3), "black_anodize", role="driver-tray")
    machine.parts.append(tray)
    machine.lines.append(_contact(f"{ROOT}/tray.mount", deck_node, tray.identity))
    side = base + (.0015 + .5 * height) * Y
    for wall, sign in (("input", -1.), ("output", 1.)):
        centre = side + sign * hh * X
        holes = [(p[2] - centre[2], p[1] - centre[1], radius) for p, radius in exits[wall]]
        part = _clear_panel(machine, f"{ROOT}/{wall}_wall", centre, Z, Y, hw, height / 2, holes)
        machine.lines.append(_contact(part.identity + ".seat", tray.identity, part.identity))
        for index, (p, radius) in enumerate(exits[wall]):
            gland = _lathe(f"{part.identity}.gland_{index}", p, X, [(-.002, radius - .0005),
                           (-.002, radius + .001), (.002, radius + .001), (.002, radius - .0005),
                           (-.002, radius - .0005)], "black-nylon", role="cable-gland", segments=20)
            machine.parts.append(gland)
            machine.lines.append(_contact(gland.identity + ".seat", part.identity, gland.identity))
    for tag, sign in (("near", -1.), ("far", 1.)):
        part = _clear_panel(machine, f"{ROOT}/{tag}_wall", side + sign * hw * Z, X, Y, hh, height / 2)
        machine.lines.append(_contact(part.identity + ".seat", tray.identity, part.identity))
    vents = [(.60 * hw * x, .65 * hh * z, .0024) for x in np.linspace(-1., 1., 7) for z in (-1., 1.)]
    cover = _clear_panel(machine, f"{ROOT}/lid", side + (.5 * height + .001) * Y, Z, X, hw, hh, vents)
    machine.lines.append(_contact(cover.identity + ".seat", tray.identity, cover.identity))
    cover.attributes.update(removable=True, service_part="driver-lid")
    return tray


def _pickup(machine, job, workpiece, origin, tray, revision):
    from fab_process import workpiece_mesh
    from fabricator import standoff
    from fasteners import fastener
    from printed_parts import _circle

    identity = f"{ROOT}/card"
    parts = workpiece_mesh(job, replace(workpiece, stage="finished"), identity, origin, Z, X)
    board = parts[0]
    board.attributes.update(fabricated=True, fab_revision=revision, service_part="delivery-current-driver")
    by_id = {p.identity: p for p in parts}
    machine.parts.extend(parts)
    for p in parts[1:]:
        machine.lines.append(_contact(p.identity + ".seat", board.identity, p.identity))
    holes = [c for c in job.design.components if c.kind == "mount-hole"]
    if {tuple(p.at) for p in holes} != set(bl.hole_points(job.design.width, job.design.height)):
        raise ValueError("The driver pickup mounting holes differ from its stock tray pattern")
    hw, hh, ht = board.half_extent_m
    board.attributes.update(shape="panel", panel_thickness_m=2. * ht, panel_holes_m=[], panel_corners_m=[
        (x * hw * Z + y * hh * X).tolist() for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for hole in holes:
        x, z = hole.at
        seat = origin + .001 * (x * Z + z * X)
        if (round(x, 3), round(z, 3)) not in workpiece.holes:
            raise ValueError(f"The pickup's mounting hole {hole.ref} was not drilled")
        radius = .0005 * hole.footprint.pads[0].drill
        board.attributes["panel_holes_m"].append([
            (a * Z + b * X).tolist() for a, b in _circle(.001 * x - hw, .001 * z - hh, radius, 16)])
        grip = seat.copy()
        grip[1] = tray.position[1] + tray.half_extent_m[1]
        post = standoff(f"{identity}.{hole.ref}.post", grip, Y, seat[1] - grip[1] - .0016)
        screw = fastener(f"{identity}.{hole.ref}.screw", seat, Y, thread="M3", shank_m=.006)
        machine.parts.extend((post, screw))
        for a, b in ((tray, post), (post, board), (board, screw)):
            machine.lines.append(_contact(a.identity + ".to." + b.identity, a.identity, b.identity))

    def header(ref, mate):
        c, = (c for c in job.design.components if c.ref == ref)
        shell = by_id[f"{identity}.{ref}"]
        cols = len(c.footprint.pads) // 2
        if c.side != "top" or not c.footprint.name.startswith("IDC-Header") or not cols:
            raise ValueError(f"{ref} must be a front-side IDC header")
        theta = np.radians(c.rot)
        across = np.cos(theta) * Z + np.sin(theta) * X
        frame = (across, np.cross(Y, across), Y)
        mouth = origin + .001 * (c.at[0] * Z + c.at[1] * X + c.footprint.height * Y)
        plug = ribbon_socket(f"{shell.identity}.plug", mouth, frame, 2 * cols) if mate else None
        if plug is not None:
            machine.parts.append(plug)
            machine.lines.append(_contact(plug.identity + ".seat", shell.identity, plug.identity))
        pins = {}
        nets = {str(pin): net for net, group in job.design.nets.items() for name, pin in group if name == ref}
        for p in c.footprint.pads:
            x, y = bl._pad_xy(c, p)
            at = origin + .001 * (x * Z + y * X + c.footprint.height * Y)
            net = nets[p.number]
            pad = by_id[f"{identity}.pad_{ref}_{p.number}_f"]
            solder = _terminal(pad, "solder", pad.position, Y, net)
            terminal = _terminal(shell, p.number, at, Y, net)
            _land(machine, f"{shell.identity}.pin_{p.number}.solder", solder, terminal, net)
            if plug is not None:
                contact = _terminal(plug, p.number, at, -Y, net)
                _land(machine, f"{plug.identity}.pin_{p.number}.mate", terminal, contact, net, removable=True)
                tail = _terminal(plug, p.number + ".tail", at + .003 * Y, Y, net)
                _land(machine, f"{plug.identity}.pin_{p.number}.crimp", contact, tail, net)
                terminal = tail
            pins[int(p.number)] = terminal
        return pins, frame

    headers = {key: header(key, key != "JCMD")[0] for key in ("JIN", "JOUT", "JCMD")}
    modules = []
    for ch, name in enumerate(CHANNELS, 1):
        ref = f"JDRV{ch}"
        pins, frame = header(ref, True)
        specification = job.design.component_models[ref]["driver"]
        centre = np.mean([p.position for p in pins.values()], axis=0) + .0026 * Y
        tag = f"{identity}.{ref}.stage"
        part = _box(tag, centre, (.0075, .0065, .0008), frame, "fr4-laminate",
                    role="linear-pass-stage", driver_spec=specification, delivery_channel=ch - 1)
        machine.parts.append(part)
        machine.lines.append(_contact(tag + ".seat", f"{identity}.{ref}.plug", tag))
        device = _box(tag + ".device", centre + .0023 * Y, (.0040, .0046, .0015), frame,
                      "black-nylon", role="pass-device", device=specification.get("pass_device", "linear pass stage"))
        spreader = _box(tag + ".spreader", centre + .0040 * Y, (.006, .005, .0006), frame,
                        "aluminium", role="pass-stage-spreader")
        machine.parts.extend((device, spreader))
        for piece in (device, spreader):
            machine.lines.append(_contact(piece.identity + ".seat", tag, piece.identity))
        for j, pin in pins.items():
            socket = _terminal(part, j, np.asarray(pin.position) + .0026 * Y, -Y, pin.role)
            _land(machine, f"{tag}.pin_{j}", pin, socket, pin.role)
        modules.append(dict(identity=tag, line=name, contacts={j: _record(pin) for j, pin in pins.items()}))
    return identity, headers, modules


def _record(port):
    return {"identity": port.identity, "position": list(port.position), "kind": port.kind,
            "part": port.part, "port_role": port.role}


def _feed_block(machine, at, headers, tray):
    """Two insulated copper distribution strips, with independent bolted terminals."""
    inlet = headers["JIN"]
    if len(inlet) != 10 or len({inlet[i].role for i in range(1, 11, 2)}) != 1 or len({inlet[i].role for i in range(2, 11, 2)}) != 1:
        raise ValueError("The shared feed needs five parallel positive and return contacts")
    if inlet[1].role == inlet[2].role:
        raise ValueError("Input positive and return require separate strips")
    foot = _box(f"{ROOT}/feed_block", at - .003 * Y, (.0025, .002, .019), np.eye(3), "black-nylon",
                role="feed-terminal-insulator")
    machine.parts.append(foot)
    machine.lines.append(_contact(foot.identity + ".seat", tray.identity, foot.identity))
    source = {}
    taps = [dict() for _ in range(5)]
    for pole, role in enumerate(ROLES):
        centre = at + (pole - .5) * .006 * X
        bar = _box(f"{foot.identity}.{role}", centre, (.0014, .0010, .018), np.eye(3), "tinned-copper",
                   role="feed-distribution-strip")
        machine.parts.append(bar)
        machine.lines.append(_contact(bar.identity + ".seat", foot.identity, bar.identity))
        label = inlet[1 + pole].role
        upstream = _terminal(bar, "feed", centre + .001 * Y + .015 * Z, Y, label)
        source[role] = _record(upstream)
        for k, pair in enumerate(taps):
            screw = _lathe(f"{bar.identity}.screw_{k + 1}", centre + ((k - 2) * .004 - .003) * Z,
                           Y, [(0., .0012), (.0017, .0012), (.0017, 0.)], "tinned-copper",
                           role="feed-clamp-screw", segments=12)
            machine.parts.append(screw)
            machine.lines.append(_contact(screw.identity + ".seat", bar.identity, screw.identity))
            wire = _terminal(screw, "terminal", np.asarray(screw.position) + .0017 * Y, Y, label)
            _land(machine, f"{bar.identity}.conductor_{k + 1}", upstream, wire, label)
            pair[role] = _record(wire)
    return source, taps


def mount(doc, job, workpiece):
    """Replace the legacy drive wiring with one installed driver and six stock leads."""
    from drone_delivery_card import COMMAND_PINS, OUTPUT_PINS, POWER_PINS

    if "delivery_driver" in doc:
        raise ValueError("The delivery driver is already fitted")
    key = bl.fabrication_key(bl.fabrication_files(job))
    expected = {p.ref for p in job.design.components if p.requires_placement}
    if (job.unrouted or workpiece.where != "done" or key != workpiece.fabrication_key
            or set(workpiece.placed) != expected or set(workpiece.soldered) != expected):
        raise ValueError("Fit a finished and inspected delivery driver pickup of this layout")
    ordered = {(ref, str(pin)): net for net, group in job.design.nets.items() for ref, pin in group}
    for header, expected_pins in (("JIN", POWER_PINS), ("JOUT", OUTPUT_PINS), ("JCMD", COMMAND_PINS)):
        if tuple(ordered.get((header, str(i))) for i in range(1, len(expected_pins) + 1)) != expected_pins:
            raise ValueError(f"The driver pickup has the wrong pinout at {header}")
    deck, = (n for n in doc["nodes"] if n.get("part_role") == "optical-deck")
    deck_port, = (p for p in deck["ports"] if p.get("port_role") == "breadboard-deck")
    deck_y = deck_port["position"][1]
    bench = _pair([n for n in doc["nodes"] if n.get("placement") == "supply"], ("supply-positive", "supply-negative"))
    loads = [_pair([n for n in doc["nodes"] if n["identity"].rpartition("/")[0].rsplit("/", 1)[-1] == "laser_" + name
                    and n["identity"].endswith(".back_plate")], ("drive-positive", "drive-negative")) for name in CHANNELS]
    centers = np.array([np.mean([p["position"] for p in end.values()], axis=0) for end in loads])
    rear = centers.mean(axis=0)
    size = .001 * np.array([job.design.width, job.design.height])
    # Quarter-inch service gap to the back of the cartridge bank, with the
    # case parallel to the rows of the existing optical breadboard.
    front = rear[0] - .052
    back = front - size[1] - .018
    height = max(.045, .001 * max(p.footprint.height for p in job.design.components) + .029)
    origin = np.array((back + .009, deck_y + .014, rear[2] - .5 * size[0]))
    outputs = np.column_stack((np.full(5, front), deck_y + .029 + .44 * (centers[:, 1] - rear[1]), centers[:, 2]))
    input_at = np.array((back, deck_y + .028, rear[2] + .055))
    machine = _machine(ROOT, "Five-channel delivery driver", "Fitted analogue current board with a shared bench feed")
    tray = _enclosure(machine, deck["identity"], origin, size, height,
                      {"deck": deck_y, "output": [(p, .0030) for p in outputs], "input": [(input_at, .0040)]})
    card, headers, modules = _pickup(machine, job, workpiece, origin, tray, key)
    jout = headers["JOUT"]
    end, taps = _feed_block(machine, input_at + .0045 * X - .006 * Y - .033 * Z, headers, tray)
    bench_top_x = deck["reference_position"][0] - deck["body_half_extent_m"][0]
    feed_name = f"{ROOT}/feed"
    strip_input = np.mean([p["position"] for p in end.values()], axis=0)
    feed = _lead(feed_name, bench, end,
                 ((bench_top_x - .016, deck_y + .010, input_at[2]),
                  input_at - .015 * X, input_at, input_at + .007 * X,
                  input_at + .007 * X + .011 * Y, strip_input + .016 * Y), awg=18, radius=.0030)
    cables = [feed]
    inputs = []
    for index, taps_pair in enumerate(taps):
        pins = {role: _record(headers["JIN"][2 * index + j]) for j, role in enumerate(ROLES, 1)}
        tag = f"{ROOT}/feed_{index + 1}"
        a = np.mean([p["position"] for p in taps_pair.values()], axis=0)
        b = np.mean([p["position"] for p in pins.values()], axis=0)
        shelf = max(a[1], b[1]) + .003 + .0027 * index
        exit_point = b + (shelf - b[1]) * Y
        cables.append(_lead(tag, taps_pair, pins,
                            (a + (shelf - a[1]) * Y, exit_point - .011 * X, exit_point), awg=20, radius=.0012))
        inputs.append(dict(cable=tag + ".run", splice=taps_pair, pins=pins))
    rows = []
    for index, (name, load, gland, face) in enumerate(zip(CHANNELS, loads, outputs, centers, strict=True)):
        pins = {role: _record(jout[2 * index + i]) for i, role in enumerate(ROLES, 1)}
        wire = f"{ROOT}/{name}_lead"
        start = np.mean([p["position"] for p in pins.values()], axis=0)
        shelf = deck_y + .030 + .0028 * index
        # Red crosses under the UV shelf, then dresses along its own gland row.
        turn = gland - (.010 if name == "red" else .004) * X
        rise = start + (shelf - start[1]) * Y
        upper = turn + (shelf - turn[1]) * Y
        cables.append(_lead(wire, pins, load, (rise, upper, turn, gland, gland + .008 * X, face - .012 * X),
                            awg=20, radius=.0012))
        rows.append(dict(channel=index, line=name, driver=pins, load=load, cable=wire + ".run"))
    old_nodes, old_edges = _retired_copper(doc, {p["identity"] for load in loads for p in load.values()})
    body = machine.build_graph()
    for n in body["nodes"]:
        n["placement"] = ROOT
    record = dict(card=card, fabrication_key=key, source=bench, inlet=end, feed=feed_name + ".run", input_branches=inputs, channels=rows,
                  commands={pin: _record(port) for pin, port in headers["JCMD"].items()}, pass_stages=modules, retired_copper=old_edges)
    doc["nodes"] = [n for n in doc["nodes"] if n["identity"] not in old_nodes] + body["nodes"]
    doc["edges"] = [e for e in doc["edges"] if not ({e["a"], e["b"]} & old_nodes)] + body["edges"]
    if "wires" in doc:
        doc["wires"] = [w for w in doc["wires"] if not set(w.get("nodes", ())) & old_nodes]
    for cable in cables:
        doc["nodes"].extend(cable["nodes"])
        doc["edges"].extend(cable["edges"])
    doc["delivery_driver"] = record
    return record


def inspect(doc):
    """Check the installed endpoints before including cable resistance in the driver solve."""
    driver = doc["delivery_driver"]
    nodes = {n["identity"]: n for n in doc["nodes"]}
    edges = {e["identity"]: e for e in doc["edges"]}
    if (nodes[driver["card"]].get("fab_revision") != driver["fabrication_key"]
            or any(old in edges for old in driver["retired_copper"])):
        raise ValueError("The delivery pickup or the former programmer wiring differs from the mount record")
    owners = {}
    for edge in edges.values():
        if edge.get("constraint") != "insulated-copper-wire":
            continue
        for side in ("a", "b"):
            for p in nodes[edge[side]].get("ports", ()):
                contact = p.get("connected_to")
                if contact:
                    owners.setdefault(contact, set()).add(edge["identity"])

    def resistance(identity, a, b):
        edge = edges.get(identity)
        if edge is None:
            raise ValueError(f"Missing fitted delivery lead {identity}")
        values = {c["role"]: c["resistance_ohm"] for c in edge["conductors"]}
        for side, pins in zip(("a", "b"), (a, b), strict=True):
            ports = nodes[edge[side]]["ports"]
            for role, contact in pins.items():
                matches = [p for p in ports if p.get("connected_to") == contact["identity"]]
                if len(matches) != 1 or owners.get(contact["identity"]) != {identity}:
                    raise ValueError(f"Open or multiply fed delivery contact {contact['identity']}")
                np.testing.assert_allclose(matches[0]["position"], contact["position"], rtol=0., atol=1e-10)
                if not np.isfinite(values[role]) or values[role] <= 0.:
                    raise ValueError(f"Invalid copper resistance in {identity}")
        return tuple(values[role] for role in ROLES)

    def plug(pins):
        for contact in pins.values():
            tail = contact["identity"]
            shell, _, numbered = tail.rpartition(".plug.")
            number, _, _ = numbered.partition(".")
            crimp = edges.get(f"{shell}.plug.pin_{number}.crimp")
            mate = edges.get(f"{shell}.plug.pin_{number}.mate")
            solder = edges.get(f"{shell}.pin_{number}.solder")
            if (not all((crimp, mate, solder)) or crimp["b_port"] != tail
                    or crimp["a_port"] != mate["b_port"] or mate["a_port"] != solder["b_port"]):
                raise ValueError(f"Open driver connector at {tail}")

    trunk = resistance(driver["feed"], driver["source"], driver["inlet"])
    branches = []
    for index, row in enumerate(driver["input_branches"], 1):
        plug(row["pins"])
        for role in ROLES:
            source = driver["inlet"][role]
            tap = row["splice"][role]
            bridge = edges.get(f"{source['part']}.conductor_{index}")
            if (bridge is None or bridge["a_port"] != source["identity"] or bridge["b_port"] != tap["identity"]
                    or source["port_role"] != tap["port_role"]):
                raise ValueError(f"Open or crossed feed strip terminal {tap['identity']}")
        branches.append(resistance(row["cable"], row["splice"], row["pins"]))
    if len(branches) != 5:
        raise ValueError("The shared input needs five fitted parallel pairs")
    equiv = tuple(a + 1. / sum(1. / v for v in b) for a, b in zip(trunk, zip(*branches), strict=True))
    output = {}
    for row in driver["channels"]:
        plug(row["driver"])
        output[row["channel"]] = resistance(row["cable"], row["driver"], row["load"])
    if set(output) != set(range(5)):
        raise ValueError("The fitted driver does not reach all five cartridges")
    if len(driver["pass_stages"]) != 5:
        raise ValueError("The carrier must have five fitted pass stages")
    for stage in driver["pass_stages"]:
        plug(stage["contacts"])
        for pin, contact in stage["contacts"].items():
            seat = edges.get(f"{stage['identity']}.pin_{pin}")
            if seat is None or seat['a_port'] != contact["identity"] or seat["b"] != stage["identity"]:
                raise ValueError(f"Open pass-stage contact {stage['identity']}.{pin}")
    return dict(fabrication_key=driver["fabrication_key"], lead_ohms=output, feed_ohms=equiv,
                channels=len(output), parallel_feed_pairs=len(branches), pass_stages=len(driver["pass_stages"]))
