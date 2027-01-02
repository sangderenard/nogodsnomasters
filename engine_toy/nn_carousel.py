"""The NN machine as a card changer: the machine on top, a ring of network cards under it, and the plate that powers them.

A network card is one whole network: the NN machine's forward, backward, loss and optimizer chips (learning_rack.SLOTS) on one
board. Along its bottom edge it takes its supply from a slot_ring power plate, whose first bus is hooked up to 5 V, and the line
that says it is the active one. Along its top edge it meets the NN machine by the same 20-contact expansion edge the machine's own
cards have, with every one of its chips' signals on it, so what the machine did with one it goes on doing with whichever is active.
"""
from dataclasses import asdict, replace
from pathlib import Path
import pickle

import numpy as np

import board_from_pcb
import board_layout as bl
import pcb
import slot_ring
from learning_rack import BIT, CARRIER_API, CONTROLS, F64, SLOTS, TENSORS
from slot_ring import ACTIVE, BAYS, FACE_MM, POWER, QUADRANTS, SEATS, SLOTS_PER_TILE, Bay, Shape


# What goes over the edge, by the chip and the pin it belongs to. A name that two chips read is one contact.
EDGE_IN = (("sample", ("forward.sample", "reverse.sample")), ("weights", ("forward.weights", "reverse.weights", "optimizer.weights")),
           ("seed", ("reverse.seed",)), ("judged", ("loss.prediction",)), ("target", ("loss.target",)),
           ("descent", ("optimizer.gradients",)), ("settings", ("optimizer.settings",)))
EDGE_OUT = (("prediction", "forward.prediction"), ("gradients", "reverse.gradients"), ("loss", "loss.loss"),
            ("loss_seed", "loss.seed"), ("weight_updates", "optimizer.weight_updates"))
CONTACTS = {**{name: 3 + k for k, (name, _) in enumerate(EDGE_IN)}, **{name: 11 + k for k, (name, _) in enumerate(EDGE_OUT)}}
(SUPPLY, RETURN), GROUND = POWER["P1"], 2          # the contacts of the bus that is given 5 V, and the return beside the signals

#: the networks on the ring: what the card says, and the compiled chip in each of its places (none: nothing is fitted there)
NETWORKS = {
    "herd": ("HERD", dict(forward="mind", reverse="mind_back", loss="loss", optimizer="adam")),
    **{key: (label, dict(forward=f"mind_{key}", reverse=f"mind_{key}_back", loss="loss", optimizer=f"adam_{key}"))
       for key, label in (("linear", "LINEAR"), ("layers", "TWO LAYERS"), ("gru", "GATED MEMORY"), ("attention", "ATTENTION"), ("rhythm", "RHYTHM"))},
    "evolved": ("EVOLVED GRAPH", dict(forward="mind_evolved", loss="loss")),
}


def network_card(name, *, products=None):
    """The card as a machine: its chips, their signals, and the edge it plugs in by. `products`: what each chip is, by its slot."""
    chips, products = [], products or {}
    for slot, _, inputs, outputs in SLOTS:
        pins = [pcb.Pin(key, "in", TENSORS) for key in inputs] + [pcb.Pin("enable", "in", BIT)] + [pcb.Pin(key, "out", TENSORS) for key in outputs]
        chips.append(pcb.Chip(slot, "nodus", tuple(pins), source=f"nn.{slot}", settings={"product": products.get(slot, ""), "installed": slot in products}))
    chips[0].settings.update(xtal=True, clock="16 MHz")
    above = pcb.Chip("machine", "nodus", tuple([pcb.Pin(key, "state", TENSORS) for key, _ in EDGE_IN] +
                                               [pcb.Pin(key, "in", TENSORS) for key, _ in EDGE_OUT]), source="nn_carousel.controller")
    below = pcb.Chip("seat", "nodus", (pcb.Pin("active", "state", BIT),), source="nn_carousel.select")
    traces = [pcb.Trace(f"machine.{key}", readers) for key, readers in EDGE_IN] + [pcb.Trace(writer, (f"machine.{key}",)) for key, writer in EDGE_OUT]
    traces.append(pcb.Trace("seat.active", tuple(f"{slot}.enable" for slot, *_ in SLOTS)))
    carries = {**{f"machine.{key}": CONTACTS[key] for key, _ in EDGE_IN}, **{writer: CONTACTS[key] for key, writer in EDGE_OUT}}
    edges = [pcb.Ribbon("power", "below", "card", 20, carries={"seat.active": ACTIVE}, ground=RETURN, fixed={pin: "+5V" for pin in SUPPLY}, kind="card-edge"),
             pcb.Ribbon("network", "above", "card", 20, carries=carries, ground=(GROUND,), kind="card-edge")]
    return pcb.Machine(name, [pcb.Board("below", [below]), pcb.Board("above", [above]), pcb.Board("card", chips, traces)], ribbons=edges)


def fit(machine, bay, shape=Shape(), *, title=""):
    design = board_from_pcb.design(machine, "card", title=title)
    design.name = machine.name
    design.components = [c for c in design.components if c.ref != "J_PWR"]                  # its supply comes up the edge
    next(c for c in design.components if c.value.endswith("NETWORK")).ref = "JTOP"          # the second edge goes along the top
    called = lambda pads: [("JTOP" if ref == "J2" else ref, pin) for ref, pin in pads if ref != "J_PWR"]
    design.nets = {net: called(pads) for net, pads in design.nets.items()}
    return slot_ring.fit(design, bay, shape)


def controller():
    """The changer's own board: the NN machine's controller and its panel, with the ring where its four card slots were, and the
    selector that raises one slot's line."""
    controls = [pcb.Pin(key, "state", F64) for key, *_ in CONTROLS] + [pcb.Pin(key, "state", BIT) for key in ("accumulation", "clip_enable")]
    pins = [pcb.Pin(key, "state", TENSORS) for key, _ in EDGE_IN] + [pcb.Pin(key, "in", TENSORS) for key, _ in EDGE_OUT] + controls
    pins += [pcb.Pin(f"host_{key}", direction, TENSORS) for key, direction, _ in CARRIER_API[:-1]] + [pcb.Pin("learning", "in", F64)]
    chip = pcb.Chip("carrier", "nodus", tuple(pins), source="nn_carousel.controller", settings={"xtal": True, "clock": "16 MHz"})
    each = range(1, SLOTS_PER_TILE + 1)
    selects = [pcb.Chip(f"select{q}", "nodus", tuple([pcb.Pin("seat", "state" if q == 1 else "in", BIT)] + [pcb.Pin(f"line{k}", "out", BIT) for k in each]),
                        source="nn_carousel.select", settings={"first_seat": SLOTS_PER_TILE * (q - 1) + 1}) for q in range(1, QUADRANTS + 1)]
    ring = pcb.Chip("ring", "nodus", tuple([pcb.Pin(key, "in", TENSORS) for key, _ in EDGE_IN] + [pcb.Pin(f"line{q}_{k}", "in", BIT) for q in range(1, QUADRANTS + 1) for k in each] +
                                           [pcb.Pin(key, "out", TENSORS) for key, _ in EDGE_OUT]), source="nn_carousel.ring")
    traces = [pcb.Trace(f"carrier.{key}", (f"ring.{key}",)) for key, _ in EDGE_IN] + [pcb.Trace(f"ring.{key}", (f"carrier.{key}",)) for key, _ in EDGE_OUT]
    traces += [pcb.Trace("select1.seat", tuple(f"select{q}.seat" for q in range(2, QUADRANTS + 1)))]
    traces += [pcb.Trace(f"select{q}.line{k}", (f"ring.line{q}_{k}",)) for q in range(1, QUADRANTS + 1) for k in each]
    carries = {**{f"carrier.{key}": CONTACTS[key] for key, _ in EDGE_IN}, **{f"ring.{key}": CONTACTS[key] for key, _ in EDGE_OUT}}
    ribbons = [pcb.Ribbon("ring", "main", "ring", 20, carries=carries, ground=(GROUND,))]
    ribbons += [pcb.Ribbon(f"lines{q}", "main", "ring", 16, ground=(13, 14, 15, 16), carries={f"select{q}.line{k}": k for k in each}) for q in range(1, QUADRANTS + 1)]
    plugs = [pcb.Connector(key, f"carrier.host_{key}", kind="lc-simplex") for key, *_ in CARRIER_API[:-1]] + [pcb.Connector("learning", "carrier.learning", kind="bnc")]
    plugs += [pcb.Connector(pin.name, f"carrier.{pin.name}", kind="panel-control") for pin in controls] + [pcb.Connector("seat", "select1.seat", kind="panel-control")]
    return pcb.Machine("nn-carousel", [pcb.Board("main", [chip, *selects], traces), pcb.Board("ring", [ring])], plugs, ribbons=ribbons)


#: the controller lies on the back of the ring behind its middle: its near edge from there, and its holes as a quarter has them
MAIN_BACK_MM = 26.
MAIN_HOLES = ((57., 30.), (57., 100.))


LINES_ORDER = (3, 0, 1, 2)          # the quarters of seats whose lines start from it, left to right, so that no ribbon crosses another's drop


def controller_board(width=122., height=78.):
    """The controller routed: each selector stands over the header of its own twelve lines, and the rest is packed round the carrier."""
    design = board_from_pcb.design(controller(), "main", title="NN CAROUSEL")
    design.width, design.height = width, height
    part = {c.ref: c for c in design.components}
    headers = {c.value.split()[-1]: c for c in design.components if c.kind == "header"}
    bl.fit_holes(design)
    bl.place_edges(design)
    for k, q in enumerate(LINES_ORDER):                     # turned so that pin 1 of each ribbon comes out at pin 1
        x = 18.5 + 28.4 * k
        headers[f"LINES{q + 1}"].at, part[f"U{q + 2}"].at = (x, 13.97), (x, 29.21)
        headers[f"LINES{q + 1}"].rot = 180. if q > 1 else 0.
    part["J1"].rot = 180.
    design.components.sort(key=lambda c: (c.at is None, -np.prod(c.footprint.body)))
    bl.pack(design, margin=2.)
    return bl.route(design)


def signal_plate():
    """A quarter of the plate over the cards: the NN machine's card slot, all of its signals, in every place, a header to the next
    quarter at either end, and one on its back for the machine's own board."""
    nets = {**{pin: key for key, pin in CONTACTS.items()}, GROUND: "GND"}
    headers = {"JA": ((50.8, 8.89), 0., 20, "top", nets), "JB": ((8.89, 50.8), 90., 20, "top", nets), "JT": ((50.8, 50.8), 135., 20, "bottom", nets)}
    return slot_ring.quarter("nn-carousel-ring", "NN RING", nets, headers, ["GND"],
                             holes=tuple(at for x, y in MAIN_HOLES for at in ((x, y), (y, x))))


def orders(networks=NETWORKS):
    """Every board of the machine, routed, by the name it is kept under: four quarters of each plate, the controller, a card a network."""
    jobs = {**{f"power-{q + 1}": slot_ring.power_plate() for q in range(QUADRANTS)}, **{f"ring-{q + 1}": signal_plate() for q in range(QUADRANTS)}}
    jobs["main"] = controller_board()
    for place, (key, (label, products)) in enumerate(networks.items(), 1):
        jobs[f"card-{place}"] = fit(network_card(f"nn-{key}", products=products), Bay.at(place), title=label)
    return jobs


def fabricate(folder, jobs):
    """Have the house's Fabricator make each board, one pickup an order, and keep the routed job with the piece that came out."""
    import network
    import rest_chip
    from fab_process import FabBus
    from fabricator import fabricator_rack
    from server_os import Server

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    manifests = rest_chip.fabricator_manifests({name: {"nodes": [n for n in nodes if n["identity"].startswith(name + "/")]}
                                                for name, *_ in network.FABRICATOR})
    for name, job in jobs.items():
        if job.unrouted:
            raise ValueError(f"{name}: unrouted contacts {job.unrouted}")
        bus = FabBus()
        for key, count in bus.stock.check(job.design, vias=len(job.vias)).items():
            if count is not None:                            # a bin holds fewer than a board full of slots takes
                bus.stock.refill(key, count[0] - count[1])
        server = Server(manifests, bus)
        order, short = server.fabricate(job)
        if short:
            raise RuntimeError(f"The Fabricator has no stock for {name}: {short}")
        for _ in range(6000):
            server.tick(15.)
            if order.state in ("done", "failed"):
                break
        if order.state != "done" or len(bus.finished_outputs) != 1:
            raise RuntimeError(f"The Fabricator left {name} {order.state}")
        (made,) = bus.finished_outputs.values()
        if made.fabrication_key != bl.fabrication_key(bl.fabrication_files(job)):
            raise RuntimeError(f"The Fabricator made another board than {name}")
        (folder / f"{name}.pickup").write_bytes(pickle.dumps((job, made)))
        print(f"{name}: {job.design.name}, {job.design.width:.0f} x {job.design.height:.0f} mm, {len(made.soldered)} parts soldered", flush=True)


# ------------------------------------------------------------------------------------- the machine
UNITS, DEPTH, RATED_W = 6, .32, 60.
CENTRE = np.array((0., 0., .135))           # the ring's middle in the case
POST_M, MAIN_POST_M = .006, .010            # the lower plate off its turntable, and the controller off the back of the upper one
FIRST_QUARTER = 2                           # where seat 1 is: the quarter behind the window (they go round from the back right)
MACHINE_QUARTER = 2                         # whose header on the back of the ring the controller plugs into


def _seated(mesh, base, parts, line):
    mesh.parts.extend(parts)
    mesh.lines += [line(f"{p.identity}.seat", base, p.identity) for p in parts]
    return parts


def nn_carousel(pickups=None, networks=NETWORKS, *, lever=0., turn=0., door=0., seats=None):
    """The card changer in its rack case: the power ring on its turntable, the network cards standing in it, and the NN machine on top
    of them, a ring of its card slots facing down with its controller on the back. The lines that pick a card and the supply go down
    the open middle. `pickups`: a folder `fabricate` has filled, for the very boards that came out of the Fabricator; without it the
    boards are drawn finished from the same routed jobs. `lever`, `turn`, `door`: where those stand, in degrees (nn_carousel_lift).
    `seats`: the holder each network's card is in, 1 to 48, or None for a card that is not in the machine; without it, in their order."""
    import nn_carousel_lift as gear
    import connector_bin as cbin
    import lab_instrument as lab
    import panel_adjusters
    import synth_rack_parts as rack
    from fab_process import workpiece_mesh
    from fabricator import standoff
    from learning_rack import _legend
    from light_table_parts import _contact, _port
    from machines import MachineLine

    steps = round(turn * BAYS / 360.)
    if not (0. <= lever <= gear.LEVER_DEG and abs(turn) <= gear.TURN_DEG and 0. <= door <= 110.):
        raise ValueError(f"The lever, ring or door is past its stop: {lever}, {turn}, {door}")
    if lever < gear.LEVER_DEG and abs(turn - steps * 360. / BAYS) > 1e-9:
        raise ValueError(f"The ring cannot stand at {turn} degrees with the machine down on its cards")
    seats = {key: place for place, key in enumerate(networks, 1)} if seats is None else {key: seats.get(key) for key in networks}
    full = [place for place in seats.values() if place is not None]
    if len(set(full)) != len(full):
        raise ValueError("Two cards are in one holder")
    jobs = orders(networks) if pickups is None else {}
    X, Y, Z = np.eye(3)
    thick = .001 * bl.CARD_THICKNESS
    m, (_, mid), face = rack.rack_chassis("nn-carousel", "NN carousel", "One NN machine over a ring of network cards: turn to a seat and it runs "
                                          "that card. The lever lifts the machine off them, and the ring turns to bring any card to the door.", units=UNITS, depth=DEPTH, rated_w=RATED_W)
    pan = next(p for p in m.parts if p.attributes.get("hull") == "bottom-pan")
    floor = pan.position[1] + pan.half_extent_m[1]
    design = controller()

    def board(key, name, origin, u, v):
        """A board stood in the case: its job, and its parts by name."""
        if pickups is None:
            job = jobs[key]
            parts = bl.board_mesh(job, name, origin, u, v)
        else:
            job, piece = pickle.loads((Path(pickups) / f"{key}.pickup").read_bytes())
            wanted = {c.ref for c in job.design.components if c.requires_placement}
            if piece.where != "done" or set(piece.soldered) != wanted or piece.fabrication_key != bl.fabrication_key(bl.fabrication_files(job)):
                raise ValueError(f"{key} is not a finished pickup of its own job")
            parts = workpiece_mesh(job, replace(piece, stage="finished"), name, origin, u, v)
        parts[0].attributes.update(service_module=name, fab_revision=bl.fabrication_key(bl.fabrication_files(job)))
        m.parts.append(parts[0])
        _seated(m, parts[0].identity, parts[1:], _contact)
        return job, {p.identity: p for p in parts}

    def post(name, under, over, at, length):
        part = standoff(name, tuple(at), Y, length)
        m.parts.append(part)
        m.lines += [_contact(f"{name}.foot", under, name), _contact(f"{name}.hold", name, over)]

    def spot(tile, at):
        _, _, origin, u, v, _ = tile
        return origin + .001 * (at[0] * u + at[1] * v)

    def mouth(tile, ref):
        """Where a header's plug goes on, and that header's frame: its row towards pin 1, across, and out of it."""
        job, _, origin, u, v, _ = tile
        c = next(c for c in job.design.components if c.ref == ref)
        a = np.radians(c.rot)
        along, out = -(np.cos(a) * u + np.sin(a) * v), np.cross(u, v)
        foot = spot(tile, c.at)
        if c.side == "bottom":
            foot, out = foot - thick * out, -out
        return foot + .009 * out, np.array((along, np.cross(out, along), out))

    def ribbon(name, host, a, b, pins, lift, via=(), laid=()):
        (at, af), (bt, bf) = a, b
        _seated(m, host, cbin.ribbon_cable(f"{m.identity}.{name}", at, bt, af[0], pins=pins, lift=lift, via=via, end_axes=(af, bf), laid=laid), _contact)

    def folded(name, host, a, b, pins, lift, corners, across=()):
        """A ribbon from one header to another through level and upright runs. Its width lies across each level run and stays as it
        was going down one, unless `across` gives it for the run to that corner; and pin 1 has to come out at pin 1."""
        (at, af), (bt, bf) = a, b
        points = [at, at + lift * af[2], *(np.asarray(c, float) for c in corners), bt + lift * bf[2], bt]
        across = [None, *(across or [None] * len(corners)), None, None]
        kept = [k for k, p in enumerate(points) if k == 0 or np.linalg.norm(p - points[k - 1]) > 1e-6]
        points, across = [points[k] for k in kept], [across[k - 1] for k in kept[1:]]
        laid = []
        for p, q, given in zip(points, points[1:], across):
            way = np.cross(q - p, Y)
            if given is not None:                           # a hanging run: as it has turned there, square to the way it goes
                along = (q - p) / np.linalg.norm(q - p)
                way = given - (given @ along) * along
            way = af[0] if not laid else laid[-1] if np.linalg.norm(way) < 1e-6 else way / np.linalg.norm(way)
            laid.append(way if not laid or way @ laid[-1] >= 0 else -way)
        laid[-1] = bf[0]
        if len(laid) > 2 and laid[-2] @ bf[0] < .99:
            raise ValueError(f"{name} comes to its header turned {np.degrees(np.arccos(np.clip(laid[-2] @ bf[0], -1, 1))):.0f} degrees")
        ribbon(name, host, a, b, pins, lift, points[2:-2], laid)

    carrier, stand = gear.turntable(m, CENTRE, floor, turn, _contact, pan.identity)
    low = stand + POST_M + thick                            # the lower plate's face, and the upper one's, which looks down at it
    lift = gear.raised(lever)
    high = low + .001 * FACE_MM + lift
    carried, drive = gear.carriage(m, CENTRE, floor, high + thick, lever, _contact, pan.identity)
    ways = ((X, -Z), (-Z, -X), (-X, Z), (Z, X))
    plates = {"power": [], "ring": []}
    for q, (u, v) in enumerate(ways):
        for plate, height, (a, b) in (("power", low, (gear.turned(u, turn), gear.turned(v, turn))), ("ring", high, (v, u))):
            name = f"{carrier if plate == 'power' else carried}.{plate}{q + 1}"
            origin = CENTRE + height * Y + .0001 * (a + b)
            plates[plate].append((*board(f"{plate}-{q + 1}", name, origin, a, b), origin, a, b, name))
        below, over = plates["power"][q], plates["ring"][q]
        for k, at in enumerate((*slot_ring.RIM_HOLES, *slot_ring.POST_HOLES)):
            foot = spot(below, at)
            post(f"{below[-1]}.foot{k + 1}", carrier, below[-1], (foot[0], stand, foot[2]), POST_M)
        for k, at in enumerate(slot_ring.RIM_HOLES):
            post(f"{over[-1]}.hanger{k + 1}", over[-1], carried, spot(over, at) + thick * Y, .005)
    back = high + thick
    for q in range(QUADRANTS):                              # the machine's quarters, joined across their seams inside the cards
        ends = [spot(plates["ring"][q], slot_ring.POST_HOLES[0]), spot(plates["ring"][(q + 1) % QUADRANTS], slot_ring.POST_HOLES[1])]
        for k, end in enumerate(ends):
            post(f"{carried}.splice{q + 1}_post{k + 1}", plates["ring"][(q + k) % QUADRANTS][-1], f"{carried}.splice{q + 1}", (end[0], back, end[2]), .004)
        along = (ends[1] - ends[0]) / np.linalg.norm(ends[1] - ends[0])
        bar = cbin._box(f"{carried}.splice{q + 1}", np.array((*(.5 * (ends[0] + ends[1]))[:1], back + .005, .5 * (ends[0][2] + ends[1][2]))),
                        (.5 * np.linalg.norm(ends[1] - ends[0]) + .004, .001, .004), (along, Y, np.cross(along, Y)), "aluminium", role="bracket")
        m.parts.append(bar)

    def mated(tile, ref, name, card, pieces, edge, nets, front, named):
        """A card's edge in a slot: every finger that carries something meets its own spring, and the same net behind it."""
        job, base, *_, plate = tile
        behind = {str(pin): net for net, pads in job.design.nets.items() for at, pin in pads if at == ref}
        m.lines.append(_contact(f"{name}.{edge.ref}_seated", f"{plate}.{ref}_floor", name))
        for pad in edge.footprint.pads:
            net = nets.get(pad.number)
            spring = base[f"{plate}.{ref}_spring_{pad.number}"]
            side = 1 if pad.face == "top" else -1
            finger = pieces[f"{name}.pad_{edge.ref}_{pad.number}_{'f' if side == 1 else 'b'}"]
            at = np.array(finger.position) + side * finger.half_extent_m[2] * front
            gap = np.linalg.norm(np.array(spring.position) - side * spring.half_extent_m[1] * front - at)
            if gap > (1e-9 if steps == 0 else .0002):       # at another bay the 0.1 mm between the quarters is somewhere else
                raise ValueError(f"{name} contact {edge.ref}.{pad.number} misses its spring by {1e3 * gap:.3f} mm")
            if net is None:
                continue
            if behind.get(pad.number) != named(net):
                raise ValueError(f"{name} contact {edge.ref}.{pad.number} joins {net} to {behind.get(pad.number)}")
            for part, way in ((spring, -side * front), (finger, side * front)):
                _port(part, "land", "electrical-contact", at, way, .0004, mating=False, role="card-edge")
            m.lines.append(MachineLine(f"{name}.{edge.ref}_{pad.number}", spring.identity, finger.identity, constraint="electrical", radius=.00025,
                                       material="copper", circuit_identity=f"{plate}.{behind[pad.number]}",
                                       attributes={"a_port": spring.ports[-1].identity, "b_port": finger.ports[-1].identity, "in_view": False}))

    def holder(bay, shape=Shape()):
        """The slot of a bay's seat, and where a card in it has its corner and which way its x goes."""
        below = plates["power"][(bay.quarter + FIRST_QUARTER) % QUADRANTS]
        held = next(c for c in below[0].design.components if c.ref == bay.slot)
        a = np.radians(held.rot)
        out = np.cos(a) * below[3] + np.sin(a) * below[4]
        return below, held, spot(below, held.at) + .001 * bl.SLOT_SEAT * Y - .001 * bay.fingers(shape) * out + .5 * thick * np.cross(out, Y), out

    disc = next(p for p in m.parts if p.identity == carrier)
    disc.attributes["card_holders"] = [[*(foot - disc.position).tolist(), *out.tolist()] for place in range(1, SEATS * BAYS + 1)
                                       for _, _, foot, out in (holder(Bay.at(place)),)]
    signal = {**{f"machine.{key}": key for key, _ in EDGE_IN}, **{writer: key for key, writer in EDGE_OUT}, "GND": "GND"}
    for number, (key, (label, products)) in enumerate(networks.items(), 1):
        if (place := seats[key]) is None:
            continue
        bay, shape = Bay.at(place), Shape()
        below, held, foot, out = holder(bay, shape)
        front = np.cross(out, Y)
        name = f"{carrier}.card{number}"
        card, pieces = board(f"card-{number}", name, foot, out, Y)
        if card.design.height_limit != bay.limit(shape):
            raise ValueError(f"{name} was laid out for the other side of a bay, not for holder {place}")
        card.design.check_heights()
        pieces[name].attributes.update(nn_network=key, nn_label=label, nn_seat=place, nn_products=dict(products))
        nets = lambda ref: {str(pin): net for net, pads in card.design.nets.items() for at, pin in pads if at == ref}
        edges = {c.ref: c for c in card.design.components if c.edge}
        mated(below, bay.slot, name, card, pieces, edges["J1"], nets("J1"), front,
              {"VCC": "P1", "GND": "P1_RETURN", "seat.active": f"A{bay.slot[1:]}"}.get)
        if lever == 0.:                                     # every slot of the machine is the same, so whichever the ring has brought it to
            over, slot = min(((tile, c) for tile in plates["ring"] for c in tile[0].design.components if c.kind == "edge-socket"),
                             key=lambda q: np.linalg.norm((spot(q[0], q[1].at) - spot(below, held.at))[[0, 2]]))
            mated(over, slot.ref, name, card, pieces, edges["JTOP"], nets("JTOP"), front, signal.get)

    for q in range(QUADRANTS - 1):                          # each plate's quarters joined end to end
        ribbon(f"turn.power_link{q + 1}", plates["power"][q][-1], mouth(plates["power"][q], "PB"), mouth(plates["power"][q + 1], "PA"), 12, .009)
        ribbon(f"lift.ring_link{q + 1}", plates["ring"][q][-1], mouth(plates["ring"][q], "JA"), mouth(plates["ring"][q + 1], "JB"), 20, .009)

    # the controller on the back of the ring, behind the opening
    name = f"{carried}.main"
    at = CENTRE + np.array((-.061, back + MAIN_POST_M + thick, -.001 * MAIN_BACK_MM))
    job, parts = board("main", name, at, X, -Z)
    top = (job, parts, at, X, -Z, name)
    for q in (0, 1):
        for k, (x, y) in enumerate(MAIN_HOLES):
            foot = CENTRE + back * Y + .001 * np.array((x if q == 0 else -x, 0., -y))
            post(f"{name}.post{2 * q + k + 1}", plates["ring"][q][-1], name, foot, MAIN_POST_M)
    a, b = mouth(top, "J1"), mouth(plates["ring"][MACHINE_QUARTER], "JT")
    x, over = a[0][0], a[0][1] + .014
    ends = CENTRE + np.array((x, 0., -x))                   # on the diagonal its header lies across
    folded("lift.machine_link", name, a, b, 20, .014, [(x, over, ends[2])])
    for q in range(QUADRANTS):                              # a quarter's twelve lines, each down the middle on its own side of it
        a, b = mouth(top, f"J{(q - FIRST_QUARTER) % QUADRANTS + 2}"), mouth(plates["power"][q], "JS")
        lift = .006 if q < 2 else .010
        over = a[0][1] + lift
        home = np.array((1. if q in (0, 3) else -1., 0., -1. if q < 2 else 1.)) / np.sqrt(2.)     # its side, before the ring turns
        if q < 2:                                           # straight across to it
            drop = CENTRE + .013 * home
            corners = [(drop[0], over, drop[2])]
        else:                                               # past the middle, and out again to its own side
            x = a[0][0]
            drop = CENTRE + np.array((x, 0., abs(x)))
            corners = [(x, over, drop[2])]
        hole = high - .004                                  # below the machine it hangs free, with slack for the lift and the turn
        end = b[0][1] + lift
        runs = lambda raise_, turn_: gear.down_the_middle(CENTRE, np.array((drop[0], hole - lift_now + raise_, drop[2])), np.array((drop[0], end, drop[2])), home, turn_)
        lift_now = gear.raised(lever)
        points, turns = runs(lift_now, turn)
        longest = np.linalg.norm(np.diff(runs(gear.LIFT_M, gear.TURN_DEG)[0](0.), axis=0), axis=1).sum() + .002
        hanging = gear.drape(points, longest)
        side = np.cross(Y, home)
        folded(f"lines{q + 1}", name, a, b, 16, lift, [*corners, *hanging], [*[None] * (len(corners) + 1), *(gear.turned(side, angle) for angle in turns)])

    _supply(m, plates, top, mouth, floor, drive, high, lever, turn, door, pan, cbin, gear, _contact)
    _front(m, mid, face, networks, design, lab, panel_adjusters, _legend)
    gear.door(m, face, next(p for p in m.parts if p.attributes.get("hull") == "front-panel").identity, door, _contact)
    _back(m, mid, design, cbin, rack)
    parts[name].attributes.update(role="circuit-board", pcb_machine=asdict(design))
    return m


def _supply(m, plates, top, mouth, floor, drive, high, lever, turn, door, pan, cbin, gear, contact):
    """5 V: through the cutoff, then a lead to the controller and one down the open middle to the power ring's first bus. Both hang
    with slack for the lift, and the second for the turn as well."""
    Y = np.array((0., 1., 0.))
    supply = next(p for p in m.parts if p.part_role == "power-supply")
    sx, sy, sz = supply.position
    left, front = sx - supply.half_extent_m[0], sz + supply.half_extent_m[2]
    half = np.array((.022, .018, .012))
    box = np.array((.148, floor + .020, -.158))
    gear.cutoff(m, box, half, drive, floor, lever < gear.CUT_DEG and door == 0., contact, pan.identity)
    (bus, bf), (own, of) = mouth(plates["power"][0], "P1"), mouth(top, "J_PWR")
    lift = gear.raised(lever)
    def span(a, b):
        """A lead from the fixed cutoff to where it is clipped to the machine, sagging by what the lift has not taken up."""
        share = np.linspace(0., 1., 13)[:, None]
        hung = lambda b_: lambda sag: a + share * (b_ - a) - sag * 4. * share * (1. - share) * Y
        up = b + (gear.LIFT_M - lift) * Y
        return gear.drape(hung(b), np.linalg.norm(up - a) + .003)

    for k, (pole, colour) in enumerate((("5v", "cable-band-red"), ("return", "cable-band-black"))):
        # pins 1 and 3 are the supply and stand on one side of the plug, 2 and 4 on the other
        sign = 1. if k == 0 else -1.
        start, into = np.array((left + .030 + .005 * k, sy + .002, front - .004)), box + np.array((-half[0], .004 - .008 * k, 0.))
        runs = [(f"in_{pole}", f"{m.identity}.cutoff", [start, start + .010 * Y, (start[0], sy + .012, front + .006 + .004 * k), (start[0], into[1], box[2]), into])]
        riser = box + np.array((.015 - .005 * k, half[1], 0.))
        own_end, level = own + sign * .00135 * of[1], own[1] + .019 + .004 * (1 - k)
        a, b = np.array((riser[0] - .020, .188, riser[2])), np.array((own_end[0], level, own_end[2] - .022))
        runs.append((f"machine_{pole}", top[-1], [riser - .020 * np.eye(3)[0], *span(a, b), (own_end[0], level, own_end[2]), own_end - .002 * Y]))
        x, z, level = CENTRE[0], CENTRE[2] + .0053 - .0046 * k, own[1] + .019 + .004 * (1 - k)
        rise = bus[1] + .012 + .004 * k                     # the one whose pin is farther passes over the other
        a, b = np.array((riser[0], .188, riser[2])), np.array((x, level, own_end[2] - .022))
        out = np.eye(3)[0]
        hang = lambda raise_, turn_: gear.down_the_middle(CENTRE, np.array((x, high - lift + raise_, z)), np.array((x, rise, z)), out, turn_)[0]
        longest = np.linalg.norm(np.diff(hang(gear.LIFT_M, gear.TURN_DEG)(0.), axis=0), axis=1).sum() + .002
        local = lambda point: CENTRE + gear.turned(np.asarray(point, float) - CENTRE, turn)
        flat = CENTRE + gear.turned(bus - CENTRE, -turn)
        runs.append((f"bus_{pole}", plates["power"][0][-1], [riser, *span(a, b), (x, level, z), *gear.drape(hang(lift, turn), longest), local((flat[0] - .006 * k, rise, z)),
                                                             bus + sign * .00135 * bf[1] + (rise - bus[1]) * Y, bus + sign * .00135 * bf[1] - .002 * Y]))
        for name, host, points in runs:
            wire = cbin._tube(f"{m.identity}.supply_{name}", [np.asarray(p, float) for p in points], .0011, colour, role="connector-wire")
            _seated(m, host, wire if isinstance(wire, list) else [wire], contact)


def _front(m, y, face, networks, design, lab, panel_adjusters, legend):
    """The opening the cards come out of, and beside it the seat knob, the networks by their seats, the trainer's settings, and LEARN."""
    from light_table_parts import _contact
    from room_parts import _box
    ports = {c.name: c for c in design.connectors if c.kind == "panel-control"}
    panel = next(p for p in m.parts if p.attributes.get("hull") == "front-panel")
    for part in m.parts:
        if part.attributes.get("hull") in ("front-panel", "wrapper", "wrapper-flange", "back-panel"):
            part.material = "black_anodize"
    from nn_carousel_lift import DOOR
    wx, wy, *half = DOOR
    panel.attributes["loft_hole_m"] = [wx - panel.position[0], wy - panel.position[1], *half, .006]
    legend(m, "title", "NN CAROUSEL", (.128, y + .101, face + .001), .0075)
    parts, lines = lab.knob(m.identity, "seat", .092, y + .068, face, {"control_role": "seat", "control_label": "SEAT", "law_column": "seat",
                            "control_positions": list(range(1, SEATS * BAYS + 1)), "control_sweep_deg": 330., "control_step": 1.,
                            "control_multiplicative": False}, angle_deg=-165.)
    m.parts += parts
    m.lines += [*lines, _contact(f"{m.identity}.panel_holds_seat", panel.identity, parts[0].identity)]
    ports["seat"].part = parts[0].identity
    legend(m, "seat_legend", "SEAT", (.092, y + .050, face + .001), .0042)
    for place, (key, (label, _)) in enumerate(networks.items(), 1):
        legend(m, f"seat_{place}", f"{place} {label}", (.144, y + .084 - .0080 * (place - 1), face + .001), .0036)
    for k, (key, title, default, low, high) in enumerate(CONTROLS):
        x = .080 + .0225 * k
        parts = panel_adjusters.recessed_trimmer(f"{m.identity}.{key}", (x, y + .004, face), (0, 0, 1), column=key, label=title,
                                                 setting=(default - low) / (high - low), minimum=low, maximum=high)
        ports[key].part = parts[0].identity
        m.parts += parts
        legend(m, f"{key}_legend", title, (x, y + .015, face + .001), .0026)
    for key, title, x, bits in (("accumulation", "ACCUMULATE", .090, (0, 0, 0, 0)), ("clip_enable", "CLIP ON", .126, (0,))):
        parts = panel_adjusters.recessed_dip(f"{m.identity}.{key}", (x, y - .030, face), (0, 0, 1), column=key, label=title, bits=bits)
        ports[key].part = parts[0].identity
        m.parts += parts
        legend(m, f"{key}_legend", title, (x, y - .043, face + .001), .0026)
    m.parts.append(_box(f"{m.identity}.learn", (.146, y - .040, face), (.176, y - .020, face + .010), "aluminium", nn_action="learn"))
    legend(m, "learn_label", "LEARN", (.161, y - .049, face + .001), .0042)
    legend(m, "change_cards_legend", "LIFT TO CHANGE CARDS", (.140, y - .080, face + .001), .0036)


def _back(m, y, design, cbin, rack):
    """The NN machine's own sockets: the four fibres and the learning jack."""
    for k, port in enumerate(p for p in design.connectors if p.kind == "lc-simplex"):
        parts = cbin.lc_adapter(f"{m.identity}.{port.name}", (-.055 + .032 * k, y + .035, -DEPTH), (0, 0, -1), (0, 1, 0), duplex=False, caps=False)
        port.part = parts[1].identity
        m.parts.extend(parts)
    port = next(p for p in design.connectors if p.kind == "bnc")
    jack = rack.rear_row(m.identity, [(port.name, "LEARN", port.name, "in")], y + .035, DEPTH, left=.082, host=m)[0]
    port.part = jack.identity
    m.parts.append(jack)
