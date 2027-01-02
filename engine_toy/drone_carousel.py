"""The two removable decks of the drone, built from the Fabricator's finished boards."""

from copy import deepcopy
from dataclasses import dataclass, replace
from functools import lru_cache

import numpy as np

import board_layout as bl
from drone_avionics import _connect, _route, socket_card


BAYS = 24
CARD_WIDTH_MM = 54.
CARD_HEIGHT_MM = 136.
SLOT_RADIUS_MM = 116.84
PAIR_PITCH_MM = 9.4
CLEARANCE_MM = 1.
TILE_MM = 149.86
DECK_PITCH_M = .184
PCB_TOP_M = .0176
FRAME_TOP_M = .008
LOGIC_PINS = {1: "VCC", 2: "LOGIC_RETURN", 19: "VCC", 20: "LOGIC_RETURN"}
POWER_PINS = {**LOGIC_PINS, 5: "SERVO_6V", 6: "SERVO_RETURN", 15: "COIL_12V", 16: "COIL_RETURN"}
BUS = ("VCC", "LOGIC_RETURN", "VCC", "LOGIC_RETURN")
QUADRANTS = 4
PAIRS_PER_TILE = BAYS // QUADRANTS


@dataclass(frozen=True)
class Bay:
    """A seated board's frame. Positive local x always follows increasing connector pin numbers."""
    deck: str
    number: int
    seat: int

    def __post_init__(self):
        if self.deck not in ("logic", "power") or not 1 <= self.number <= BAYS or self.seat not in (1, 2):
            raise ValueError("Select a logic or power bay from 1 to 24 and seat 1 or 2")

    @property
    def outward(self):
        return 1 if self.seat == 1 else -1

    @property
    def pins(self):
        return LOGIC_PINS if self.deck == "logic" else POWER_PINS

    @property
    def slot(self):
        return f"J{2 * ((self.number - 1) % PAIRS_PER_TILE) + self.seat}"

    def limit(self, radius_mm=SLOT_RADIUS_MM):
        # Halfway between adjacent radial pairs, offset by half the desired
        # normal clearance. The back faces share the inner gap of a pair.
        angle = np.pi / BAYS
        edge_x = round(.5 * CARD_WIDTH_MM / 1.27) * 1.27
        def headroom(x):
            radial = radius_mm + self.outward * (x - edge_x)
            return float(radial * np.tan(angle) - .5 * (PAIR_PITCH_MM + bl.CARD_THICKNESS)
                         - .5 * CLEARANCE_MM / np.cos(angle))
        rear = .5 * (PAIR_PITCH_MM - bl.CARD_THICKNESS - CLEARANCE_MM)
        return bl.HeightLimit((headroom(0.), headroom(CARD_WIDTH_MM)), (rear, rear))

    def fit(self, design):
        """Constrain manual parts and pack the free ones in this particular bay."""
        if (design.width, design.height) != (CARD_WIDTH_MM, CARD_HEIGHT_MM):
            raise ValueError("Use the carousel's 54 by 136 mm card outline")
        design.height_limit = self.limit()
        bl.place_edges(design)
        bl.pack(design, margin=1.)
        return _route(design)


@lru_cache(maxsize=2)
def tile(deck):
    """Each quadrant carries six pairs, with separate copper for the motor and coil returns."""
    pins = Bay(deck, 1, 1).pins
    parts, nets = [], {}
    bus = bl.Component("JBUS", bl.idc(4), "LOGIC RISER", (30.48, 30.48), kind="header",
                       side="bottom" if deck == "logic" else "top")
    parts.append(bus)
    for pin, net in enumerate(BUS, 1):
        _connect(nets, net, bus.ref, pin)
    if deck == "power":
        parts.append(bl.Component("JIN", bl.idc(6), "REGULATED FEEDS", (52.07, 30.48), kind="header"))
        for pin, net in enumerate(("VCC", "LOGIC_RETURN", "SERVO_6V", "SERVO_RETURN", "COIL_12V", "COIL_RETURN"), 1):
            _connect(nets, net, "JIN", pin)
    for number in range(1, PAIRS_PER_TILE + 1):
        angle = (number - .5) * (360. / BAYS)
        radial = np.array((np.cos(np.radians(angle)), np.sin(np.radians(angle))))
        across = np.array((radial[1], -radial[0]))
        for seat in (1, 2):
            bay = Bay(deck, number, seat)
            center = SLOT_RADIUS_MM * radial + .5 * bay.outward * PAIR_PITCH_MM * across
            rotation = angle if seat == 1 else angle + 180.
            parts.append(bl.Component(bay.slot, bl.edge_slot(20), deck.upper(), tuple(center),
                                      rot=rotation, kind="edge-socket"))
            for pin, net in pins.items():
                _connect(nets, net, bay.slot, pin)
    for index, at in enumerate(bl.hole_points(TILE_MM, TILE_MM), 1):
        parts.append(bl.Component(f"MH{index}", bl.mount_hole(), "FRAME", at, kind="mount-hole"))
    return _route(bl.Design(f"drone-carousel-{deck}", TILE_MM, TILE_MM, parts, nets,
                            title=f"{deck.upper()} BUS", rules="coarse"))


@lru_cache(maxsize=2)
def autopilot_card(seat=1):
    """Keep the socket pin allocation. Clock and sense terminate at the service end."""
    design = deepcopy(socket_card().design)
    design.name = "drone-carousel-autopilot"
    design.height = CARD_HEIGHT_MM
    design.components = [part for part in design.components if part.ref != "JSTACK"]
    for part in design.components:
        if part.ref in ("U1", "J1"):
            part.at = (part.at[0], CARD_HEIGHT_MM / 2.)
        elif part.ref == "J_PWR":
            part.at, part.side = None, "top"
        elif part.kind == "mount-hole":
            part.at = (part.at[0], 16. if part.at[1] < 20. else CARD_HEIGHT_MM - 20.)
    for net, landings in design.nets.items():
        design.nets[net] = [landing for landing in landings if landing[0] != "JSTACK"]
    design.components.append(bl.Component("E1", bl.edge_fingers(20), "POWER EDGE", edge="bottom"))
    for pin, net in LOGIC_PINS.items():
        _connect(design.nets, "GND" if net == "LOGIC_RETURN" else net, "E1", pin)
    _connect(design.nets, "voltage", "J_PWR", 4)
    design.components.append(bl.Component("J_DOCK", bl.idc(4), "RING SWITCH", kind="header"))
    for pin, net in enumerate(("GND", "dock_connected", "VCC"), 1):
        _connect(design.nets, net, "J_DOCK", pin)
    design.keepout = [(0., 0., CARD_WIDTH_MM, CARD_HEIGHT_MM - 15.)]
    return Bay("logic", 1, seat).fit(design)

def build(tiles, cards, *, split=False, addresses=None, converters=None):
    """Seat real pickup workpieces in both frames. Display the logic deck alongside when split."""
    from connector_bin import _box
    from fab_process import workpiece_mesh
    from fabricator import standoff
    from light_table_parts import _contact, _machine, _port
    from machines import MachineLine

    m = _machine("drone-carousel", "Drone avionics carousel", "Pull cards up. Logic deck lifts off the power frame.")
    x,y,z = np.eye(3)
    seen = set()

    def fit(part,parent=None):
        m.parts.append(part)
        if parent is not None:
            m.lines.append(_contact(part.identity+".seat",parent.identity,part.identity))
        return part

    def pickup(job,board,name,origin,u,v):
        revision = bl.fabrication_key(bl.fabrication_files(job))
        expected = {p.ref for p in job.design.components if p.requires_placement}
        if (board.where!="done" or board.fabrication_key!=revision or set(board.soldered)!=expected
                or set(board.placed)!=expected or id(board) in seen):
            raise ValueError(f"{name} needs a separate, finished pickup of the matching revision")
        seen.add(id(board))
        parts = workpiece_mesh(job,replace(board,stage="finished"),name,origin,u,v)
        parts[0].attributes.update(service_module=name,fabricated_revision=revision)
        for part in parts:
            fit(part,None if part is parts[0] else parts[0])
        return {p.identity:p for p in parts}

    def lands(job,ref):
        return {str(pin):net for net,group in job.design.nets.items() for ident,pin in group if ident==ref}

    def headers(job,board,name,origin,u,v):
        """Expose the same solder-to-mouth contacts on quadrant tiles and pull cards."""
        face = np.cross(u,v)
        for header in job.design.components:
            if not header.footprint.name.startswith("IDC-Header"):
                continue
            shell = board[name+"."+header.ref]
            mapping = lands(job,header.ref)
            front = header.side!="bottom"
            n = face if front else -face
            mouth = header.footprint.height+(0. if front else bl.CARD_THICKNESS)
            shell.attributes.update(contact_nets=mapping)
            for pad in header.footprint.pads:
                pin = str(pad.number)
                px,py = bl._pad_xy(header,pad)
                point = origin+.001*(px*u+py*v+mouth*n)
                _port(shell,pin,"electrical-contact",point,n,.0004,mating=False,role="connector-pin")
                if pin not in mapping:
                    continue
                land = board[f"{name}.pad_{header.ref}_{pin}_{'f' if front else 'b'}"]
                _port(land,"solder","electrical-contact",land.position,n,.0004,mating=False,role="solder-pad")
                m.lines.append(MachineLine(f"{shell.identity}.wire_{pin}",land.identity,shell.identity,
                    constraint="electrical",radius=.00025,material="copper",
                    circuit_identity=f"{name}.{mapping[pin]}",attributes={
                        "a_port":land.ports[-1].identity,"b_port":shell.ports[-1].identity,
                        "in_view":False,"structural_participation":False}))

    if set(tiles)!={"logic","power"} or any(len(group)!=QUADRANTS for group in tiles.values()):
        raise ValueError("Each deck requires four tile pickups")
    addresses = addresses or {}
    converters = converters or {}
    if (not set(addresses)<=cards.keys() or not set(converters)<=cards.keys() or
            len(set(addresses.values()))!=len(addresses)):
        raise ValueError("Use installed cards and unique monitor addresses")
    frames = {}
    for deck in ("power","logic"):
        at = np.zeros(3) if deck=="power" else (.36*x if split else DECK_PITCH_M*y)
        frame = fit(_box(deck+".frame",at+.5*FRAME_TOP_M*y,(.154,.5*FRAME_TOP_M,.154),
                         np.eye(3),"black_anodize",role="deck-frame"))
        frames[deck] = frame
        for q,(u,v) in enumerate(((x,-z),(-z,-x),(-x,z),(z,x))):
            job,board = tiles[deck][q]
            if job.design.name!="drone-carousel-"+deck:
                raise ValueError("Tile on the wrong deck")
            name = f"{deck}.tile{q+1}"
            origin = at+.001*(u+v)+PCB_TOP_M*y
            base = pickup(job,board,name,origin,u,v)
            headers(job,base,name,origin,u,v)
            for hole in (c for c in job.design.components if c.kind=="mount-hole"):
                seat = origin+.001*(hole.at[0]*u+hole.at[1]*v)-(PCB_TOP_M-FRAME_TOP_M)*y
                post = fit(standoff(name+"."+hole.ref+".post",seat,y,
                                    PCB_TOP_M-FRAME_TOP_M-.001*bl.CARD_THICKNESS),frame)
                m.lines.append(_contact(post.identity+".hold",post.identity,name))
            for bay,(cj,cb) in cards.items():
                if bay.deck!=deck or (bay.number-1)//PAIRS_PER_TILE!=q:
                    continue
                if cj.design.height_limit!=bay.limit():
                    raise ValueError(f"{bay} needs a card fitted to this side's envelope")
                cj.design.check_heights()
                slot, = (c for c in job.design.components if c.ref==bay.slot)
                edge, = (c for c in cj.design.components if c.ref=="E1")
                center = origin+.001*(slot.at[0]*u+slot.at[1]*v)
                a = np.radians(slot.rot)
                r = np.cos(a)*u+np.sin(a)*v
                face = np.cross(r,y)
                foot = center+.001*(bl.SLOT_SEAT*y-edge.at[0]*r+.5*bl.CARD_THICKNESS*face)
                card_name = f"{deck}.card{bay.number}_{bay.seat}"
                card = pickup(cj,cb,card_name,foot,r,y)
                m.lines.append(_contact(card_name+".seated",name+"."+bay.slot+"_floor",card_name))
                headers(cj,card,card_name,foot,r,y)
                if bay in addresses:
                    from drone_loop_card import address_jumpers
                    address_jumpers(m,cj,addresses[bay],card_name,foot,r,y)
                if bay in converters:
                    from drone_drive_card import install_converter
                    install_converter(m,cj,converters[bay],card_name,foot,r,y)
                backplane,branch = lands(job,bay.slot),lands(cj,"E1")
                for pad in edge.footprint.pads:
                    pin = pad.number
                    side = 1 if pad.face=="top" else -1
                    spring = base[f"{name}.{bay.slot}_spring_{pin}"]
                    finger = card[f"{card_name}.pad_E1_{pin}_{'f' if side==1 else 'b'}"]
                    p = np.array(spring.position)-side*spring.half_extent_m[1]*face
                    t = np.array(finger.position)+side*finger.half_extent_m[2]*face
                    if not np.allclose(p,t,atol=1.e-9,rtol=0):
                        raise ValueError(f"{card_name}.{pin} misses its spring by {np.linalg.norm(p-t)} m")
                    net = branch.get(pin)
                    if net is None:
                        continue
                    if backplane.get(pin)!={"GND":"LOGIC_RETURN"}.get(net,net):
                        raise ValueError(f"{card_name}.{pin} cross-connects {backplane.get(pin)} and {net}")
                    for part,point,direction in ((spring,p,-side*face),(finger,t,side*face)):
                        _port(part,"land","electrical-contact",point,direction,.0004,mating=False,role="card-edge")
                    m.lines.append(MachineLine(f"{card_name}.pin_{pin}",spring.identity,finger.identity,
                        constraint="electrical",radius=.00025,material="copper",circuit_identity=backplane[pin],
                        attributes={"a_port":spring.ports[-1].identity,"b_port":finger.ports[-1].identity,"in_view":False}))
    for i,(dx,dz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        seat = .146*(dx*x+dz*z)+FRAME_TOP_M*y
        post = fit(standoff(f"power.riser{i}",seat,y,DECK_PITCH_M-FRAME_TOP_M),frames["power"])
        if not split:
            m.lines.append(_contact(post.identity+".lock",post.identity,frames["logic"].identity))
    return m
