"""Stationary grasper and landing-gear looms seated on the lower carousel."""

from collections import defaultdict
from types import SimpleNamespace

import numpy as np

from connector_bin import IDC_HEIGHT, IDC_PITCH, MOLEX_FAMILIES, _tube, molex, ribbon_socket
from drone_feedback import _header, _lead, _terminal
from light_table_parts import _contact, _machine


X, Y, Z = np.eye(3)
IDC_EXIT_M = .006


def _mate(machine, tag, source, destination, signal):
    if (not np.allclose(source.position, destination.position, rtol=0, atol=1e-10)
            or not np.allclose(source.direction, -np.asarray(destination.direction), rtol=0, atol=1e-10)):
        raise ValueError(f"Unseated harness contact {source.identity} to {destination.identity}")
    _lead(machine, tag, source, destination, signal, removable=True, harness_contact=True)


def _gear_breakouts(machine, nodes, ports, bundle, stem):
    """Mate the original gear IDC service loop and six-way Micro-Fit."""
    feed = bundle["position"]
    across, _, normal = np.asarray(feed["frame"])
    plug = nodes[feed["identity"] + ".socket_b"]
    header = stem + ".gear.position"
    landed = _header(machine, header, plug["identity"], np.asarray(feed["free_mouth_m"]) - IDC_HEIGHT * normal,
                     across, normal, feed["signals"])
    position = {}
    for number, (label, pin) in enumerate(zip(feed["signals"], feed["pins"], strict=True), 1):
        contact = landed[label]
        _mate(machine, f"{header}.mate{number}", ports[pin], contact, label)
        if label.endswith(".wiper"):
            metal = next(p for p in machine.parts if p.identity == contact.part)
            tail = np.asarray(contact.position) - (IDC_HEIGHT + .001) * normal
            position[pin] = _terminal(metal, "tail", tail, -normal, label)
            _lead(machine, f"{header}.post{number}", contact, position[pin], label)

    socket = nodes[bundle["motor_header"]]
    _, up, normal = np.asarray(socket["box_axes"])
    depth = MOLEX_FAMILIES["Micro-Fit-3.0"]["depth"]
    face = np.asarray(socket["reference_position"]) - .5 * depth * normal
    wires = [ports[pin] for axis in bundle["connections"] for pin in axis["winding"]]
    tag = stem + ".gear.motor"
    pieces = molex(tag, face, -normal, up, family="Micro-Fit-3.0", rows=2, cols=len(wires) // 2,
                   gender="male", side="board")
    machine.parts.extend(pieces)
    for piece in pieces:
        machine.lines.append(_contact(f"{piece.identity}.seat", socket["identity"] if piece is pieces[0] else tag,
                                      piece.identity))
    windings = {}
    for piece in pieces:
        if ".pin_" not in piece.identity:
            continue
        at = np.asarray(piece.position) + .003 * np.asarray(piece.attributes["lathe_axis"])
        pin, = [p for p in wires if np.allclose(p.position, at, atol=1e-10, rtol=0)]
        contact = _terminal(piece, "contact", at, normal, pin.port_role)
        _mate(machine, piece.identity + ".mate", pin, contact, pin.port_role)
        windings[pin.identity] = _terminal(piece, "tail", at - (depth + .003) * normal, -normal, pin.port_role)
        _lead(machine, piece.identity + ".post", contact, windings[pin.identity], pin.port_role)
    return position, windings, [landed[label].identity for label in feed["signals"]]


def _socket(machine, header, pins, tag):
    ordered = sorted(pins, key=lambda pin: int(pin.identity.rsplit(".", 1)[1]))
    numbers = [int(p.identity.rsplit(".", 1)[1]) for p in ordered]
    if len(ordered) < 2 or len(ordered) % 2 or numbers != list(range(1, len(ordered) + 1)):
        raise ValueError(f"Incomplete two-row IDC header {header}")
    points = np.asarray([pin.position for pin in ordered])
    mouth = points.mean(axis=0)
    up = (points[1] - points[0]) / IDC_PITCH
    normal = np.asarray(ordered[0].direction)
    across = np.cross(up, normal) if len(ordered) == 2 else (points[2] - points[0]) / IDC_PITCH
    frame = np.stack((across, up, normal))
    expected = np.array([mouth + IDC_PITCH * ((i // 2 - .5 * (len(ordered) // 2 - 1)) * across
                                             + (i % 2 - .5) * up) for i in range(len(ordered))])
    if not np.allclose(frame @ frame.T, np.eye(3), atol=1e-9) or not all(
            np.allclose(pin.direction, normal, atol=1e-9) for pin in ordered) or not np.allclose(points, expected, atol=1e-9):
        raise ValueError(f"Unkeyed or rotated header {header}")
    socket = ribbon_socket(tag, mouth, frame, len(ordered))
    socket.attributes.update(connected_to=header, pin1_m=points[0].tolist())
    machine.parts.append(socket)
    machine.lines.append(_contact(tag + ".seat", header, socket.identity))
    return socket, normal


def _path(source, target, exit_normal, centre, ceiling, rear_edge, duct, lane):
    """Go above the lower cards. The external brush trunks enter from the rear."""
    begin = np.asarray(source.position)
    end = np.asarray(target.position)
    source_exit = begin + (IDC_EXIT_M if duct == "brush" else .003) * np.asarray(source.direction)
    target_exit = end + IDC_EXIT_M * exit_normal
    high = ceiling + lane * Y
    dst_top = target_exit + (high[1] - target_exit[1]) * Y
    if duct == "brush":
        # The two fixed brush strips are angularly aligned but use independent
        # tracks. Bring both away from the moving ring before turning upward.
        outside = .252 + lane
        entry_y = centre[1] - .137 + .18 * lane
        trunk = [centre + outside * (np.cos(a) * X - np.sin(a) * Z)
                 + (entry_y - centre[1]) * Y for a in np.linspace(0., np.pi / 3, 7)]
        start = trunk[0] + (source_exit[1] - entry_y) * Y
        # Use the service bay side beyond the hatch lip, then pass behind the
        # lid at the rear edge of the card cage before rising above the cards.
        side = centre + (.088 + .4 * lane) * X + (entry_y - centre[1]) * Y
        rear = centre + (.025 + lane) * X + (entry_y - centre[1]) * Y + rear_edge * Z
        corridor = [start, *trunk, side - .199 * Z, side + rear_edge * Z,
                    rear, rear + (high[1] - entry_y) * Y]
    else:
        # Leave below the frame or between the deck and tile, as appropriate
        # for the gear's two actual connector exits, and go around their edge.
        rear = np.array([source_exit[0] + 2. * lane, source_exit[1], centre[2] + rear_edge])
        corridor = [rear, rear + (high[1] - rear[1]) * Y]
    points = np.asarray([begin, source_exit, *corridor, dst_top, target_exit, end])
    return points[np.r_[True, np.linalg.norm(np.diff(points, axis=0), axis=1) > 1e-9]]


def connect_lower(doc, *, pid_bays):
    """Install lower-deck wiper and winding dress after both frames are placed."""
    from drone_carousel import DECK_PITCH_M

    f = doc["feedback"]
    loom = f["looms"]
    if "lower" in loom:
        raise ValueError("Lower harness already fitted")
    nodes = {n["identity"]: n for n in doc["nodes"]}
    ports = {p["identity"]: SimpleNamespace(**p) for n in nodes.values() for p in n.get("ports", ())}
    shell, = (n for n in nodes.values() if n["identity"].endswith(".hull_lower") and n.get("placement") == "craft")
    centre = np.asarray(shell["reference_position"])
    stem = shell["identity"].removesuffix("hull_lower") + "feedback.lower"
    lower = nodes["carousel/power.frame"]
    upper = nodes["carousel/logic.frame"]
    if not np.isclose(lower["reference_position"][1] + DECK_PITCH_M, upper["reference_position"][1]):
        raise ValueError("Lower harness needs the mounted two-deck frame")
    cards = [n for n in nodes.values() if n["identity"].startswith("carousel/power.card") and n.get("fabricated_revision")]
    roof = max(n["reference_position"][1] + n["body_half_extent_m"][1] for n in cards)
    ceiling = centre + (roof + .010 - centre[1]) * Y
    rear_edge = -lower["body_half_extent_m"][2] - .013
    machine = _machine(stem, "Lower carousel looms", "Stationary servo pickups and reversible pairs")
    gear_pos, gear_motor, gear_jack = _gear_breakouts(machine, nodes, ports, loom["servos"]["gear"], stem)
    groups = defaultdict(list)
    for bundle in loom["servos"].values():
        for axis in bundle["connections"]:
            name = axis["axis"]
            arm = name.startswith("A")
            pos = ports[loom["rings"][name + ".wiper"]["stator"]] if arm else gear_pos[axis["wiper"]]
            logic, pid_pin = axis["pid"].split(".J1.")
            bay = pid_bays[logic]
            if bay.deck != "power":
                raise ValueError(f"PID {logic} is outside the lower deck")
            destination = f"carousel/power.card{bay.number}_{bay.seat}.J1"
            physical = f["arms" if arm else "legs"][name]
            groups[destination].append((name, "wiper", pos, pid_pin, physical["feedback"][1]))
            for j, sign in enumerate("+-"):
                wind = ports[loom["rings"][name + sign]["stator"]] if arm else gear_motor[axis["winding"][j]]
                loc, pin = axis["drive"][j].split(".JLOAD.")
                number, seat = map(int, loc[1:].split("."))
                groups[f"carousel/power.card{number}_{seat}.JLOAD"].append(
                    (name, "winding" + sign, wind, pin, physical["winding"][j]))

    rows = []
    for header, channels in groups.items():
        if header not in nodes or nodes[header].get("part_role") != "ribbon-header":
            raise ValueError(f"Missing installed carousel header {header}")
        target = {p.identity.rsplit(".", 1)[1]: p for p in (ports[p["identity"]] for p in nodes[header]["ports"])}
        tag = stem + "." + header.split("/", 1)[1]
        socket, normal = _socket(machine, header, target.values(), tag)
        for name, role, source, pin, device in channels:
            end = target[pin]
            key = f"{name}.{role}"
            receptacle = _terminal(socket, pin, np.asarray(end.position), -normal, key)
            _mate(machine, f"{tag}.mate{pin}", receptacle, end, key)
            route = f"{tag}.{name}.{role}"
            arm = name.startswith("A")
            motor = role != "wiper"
            radius = .00055 if motor else .00030
            station = int(name[1:]) - 1
            lane = (.00125 * station + (.0006 if role.endswith("-") else 0.)) if motor else -.001 * station
            points = _path(source, receptacle, normal, centre, ceiling, rear_edge, "brush" if arm else "gear", lane)
            length = float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())
            part = _tube(route, points, radius, "cable-band-red" if role.endswith("+") else
                         "black-nylon" if motor else "ribbon-grey", role="installed-servo-loom")
            part.mass_kg = length * (.006 if motor else .002)
            machine.parts.append(part)
            machine.lines.append(_contact(route + ".termination", socket.identity, route))
            _lead(machine, route + ".conductor", source, receptacle, key, wire_length_m=length, harness=route)
            rows.append(dict(station=name, signal=role, source=device, pickup=source.identity,
                             socket=receptacle.identity, destination=end.identity, route=route, length_m=length))
    pieces = machine.build_graph()
    for node in pieces["nodes"]:
        node.update(placement="craft", feedback_assembly="lower-carousel")
    doc["nodes"].extend(pieces["nodes"])
    doc["edges"].extend(pieces["edges"])
    gear = loom["servos"]["gear"]["position"]
    nodes[gear["identity"] + ".socket_b"]["unmated"] = False
    gear.update(unmated=False, jack=gear_jack)
    loom["lower"] = rows
    return rows


def connect_converter_outputs(doc):
    """Seat the twelve regulated pairs to their own power quadrant inputs."""
    from drone_drive_card import CONVERTER_RETURNS

    if "converter_output_looms" in doc:
        raise ValueError("The converter output looms are already installed")
    nodes = {n["identity"]: n for n in doc["nodes"]}
    cards = [n for n in nodes.values() if n["identity"].startswith("carousel/power.card") and n.get("fabricated_revision")]
    roof = max(n["reference_position"][1] + n["body_half_extent_m"][1] for n in cards)
    stem = "carousel/power.converter-looms"
    machine = _machine(stem, "Converter distribution looms", "Separate regulated feed and return per zone and quadrant")

    def socket(name):
        header = nodes[name]
        if header["part_role"] != "ribbon-header":
            raise ValueError(f"Missing fitted IDC header {name}")
        pins = {int(p["identity"].rsplit(".", 1)[1]): SimpleNamespace(**p) for p in header["ports"]}
        plug, normal = _socket(machine, name, pins.values(), f"{stem}.{name.split('/', 1)[1]}")
        return header, pins, plug, normal

    rows = []
    for quadrant, (first, second) in enumerate(((3, 6), (7, 10), (13, 14), (20, 21)), 1):
        target, sink_pins, sink_plug, sink_n = socket(f"carousel/power.tile{quadrant}.JIN")
        sink_across, sink_row, _ = np.asarray(sink_plug.attributes["box_axes"])
        for slot, (number, seat, rail) in enumerate(((first, 1, "VCC"), (first, 2, "SERVO_6V"),
                                                      (second, 1, "COIL_12V"))):
            card = f"carousel/power.card{number}_{seat}"
            if not any(n["identity"].startswith(card + ".") and n.get("part_role") == "regulator-module"
                       for n in nodes.values()):
                raise ValueError(f"Converter module is not fitted to {card}")
            source, source_pins, source_plug, source_n = socket(card + ".JOUT")
            for rank, net in enumerate((rail, CONVERTER_RETURNS[rail]), 1):
                src_num, dst_num = str(rank), str(2 * slot + rank)
                if source["contact_nets"][src_num] != net or target["contact_nets"][dst_num] != net:
                    raise ValueError(f"Wrong rail in quadrant {quadrant}: {source['identity']} to {target['identity']}")
                a, b = source_pins[rank], sink_pins[2 * slot + rank]
                tag = f"{stem}.q{quadrant}.{net}"
                first_term = _terminal(source_plug, src_num, a.position, -source_n, net)
                last_term = _terminal(sink_plug, dst_num, b.position, -sink_n, net)
                _mate(machine, tag + ".out_mate", a, first_term, net)
                _mate(machine, tag + ".in_mate", last_term, b, net)
                leave = np.asarray(a.position) + .004 * source_n
                source_spread = leave + (rank - 1.5) * .004 * np.cross(Y, source_n)
                touch = np.asarray(b.position) + .008 * sink_n
                sink_spread = touch + (slot - 1.) * .0035 * sink_across + (rank - 1.5) * .009 * sink_row
                shelf = roof + .004 + .004 * slot + .002 * (rank - 1)
                rise = source_spread + (shelf - source_spread[1]) * Y
                descent = sink_spread + (shelf - sink_spread[1]) * Y
                points = np.asarray((a.position, leave, source_spread, rise, descent, sink_spread, touch, b.position))
                length = float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())
                wire = _tube(tag, points, .00075, "cable-band-red" if rank == 1 else "black-nylon",
                             role="converter-power-loom")
                machine.parts.append(wire)
                machine.lines.append(_contact(tag + ".termination", sink_plug.identity, tag))
                _lead(machine, tag + ".conductor", first_term, last_term, net, wire_length_m=length, harness=tag)
                rows.append(dict(quadrant=quadrant, net=net, source=a.identity, destination=b.identity,
                                 route=tag, length_m=length))
    pieces = machine.build_graph()
    for node in pieces["nodes"]:
        node.update(placement="carousel", feedback_assembly="converter-distribution")
    doc["nodes"].extend(pieces["nodes"])
    doc["edges"].extend(pieces["edges"])
    doc["converter_output_looms"] = rows
    return rows


def inspect_converter_outputs(doc):
    """Check each fitted pair conducts only to its own tile solder land."""
    rows = doc["converter_output_looms"]
    edges = {e["identity"]: e for e in doc["edges"] if e["constraint"] == "electrical"}
    ports = {p["identity"]: p for n in doc["nodes"] for p in n.get("ports", ())}
    connections = defaultdict(set)
    for edge in edges.values():
        if edge.get("a_port") and edge.get("b_port"):
            a, b = edge["a_port"], edge["b_port"]
            connections[a].add(b)
            connections[b].add(a)
    terminals = {row[side] for row in rows for side in ("source", "destination")}
    if len(rows) != 24 or len(terminals) != 48:
        raise ValueError("Incomplete or shared converter output conductors")
    for row in rows:
        source, dest = row["source"], row["destination"]
        todo, wires = [source], set()
        while todo:
            port = todo.pop()
            if port not in wires:
                wires.add(port)
                todo.extend(connections[port] - wires)
        for mouth in (source, dest):
            header, pin = mouth.rsplit(".", 1)
            solder = edges[f"{header}.wire_{pin}"]
            if solder["a_port"] not in wires or solder["circuit_identity"].rsplit(".", 1)[1] != row["net"]:
                raise ValueError(f"Wrong or open converter solder land on {mouth}")
        if wires & terminals != {source, dest}:
            raise ValueError(f"Open or cross-connected converter zone {source}")
        for side, mouth in (("out", source), ("in", dest)):
            mate = edges[row["route"] + f".{side}_mate"]
            np.testing.assert_allclose(ports[mate["a_port"]]["position"], ports[mate["b_port"]]["position"], atol=1e-10)
            if mouth not in (mate["a_port"], mate["b_port"]):
                raise ValueError(f"The converter plug does not mate {mouth}")
    return dict(quadrants=len({row["quadrant"] for row in rows}), pairs=len(rows) // 2, conductors=len(rows))
