"""The Safe is one racked object. Its internal boards are ordered from the Fabricator."""
from dataclasses import asdict
from functools import lru_cache

import board_from_pcb
import board_layout
import lab_instrument as lab
import pcb
import server_parts
from light_table_parts import _contact
from room_parts import _box
from safe_cards import SLOTS, chips
from synth_rack_parts import rack_chassis

NAME = "acme-safe"


def population(installed=SLOTS, enabled=None):
    installed = tuple(installed)
    enabled = installed if enabled is None else tuple(enabled)
    if (len(set(installed)) != len(installed) or len(set(enabled)) != len(enabled)
            or set(installed) - set(SLOTS) or set(enabled) - set(installed)):
        raise ValueError("Select distinct Safe cards and enable only seated cards")
    return tuple(k for k in SLOTS if k in installed), tuple(k for k in SLOTS if k in enabled)


def circuit(installed=SLOTS):
    """Controller harnesses terminate on the same carrier even in a bare machine."""
    laws = chips()
    carrier = pcb.Board("main", [laws["core"]])
    machine = pcb.Machine(NAME, [carrier])
    for name in ("core", *SLOTS):
        law = laws[name]
        pins = []
        carries = {}
        for pin in law.pins:
            host = f"io_{name}.{pin.name}"
            instance = f"{law.name}.{pin.name}"
            incoming = pin.direction == "in"
            pins.append(pcb.Pin(pin.name, "out" if incoming else "in", pin.signal))
            writer, reader = (host, instance) if incoming else (instance, host)
            if name in installed or name == "core":
                carrier.traces.append(pcb.Trace(writer, (reader,)))
                carries[writer] = len(carries) + 1
        if name != "core":
            pins.append(pcb.Pin("enable", "state", pcb.Signal("bool", rate_hz=60., meaning="enable")))
            machine.connectors.append(pcb.Connector(name, f"io_{name}.enable", f"{NAME}.button_{name}", "panel-control"))
            if name in installed:
                machine.boards.append(pcb.Board(name, [law]))
                machine.ribbons.append(pcb.Ribbon(name, "main", name, 16, carries, (15,16), {14:"+5V"}))
        carrier.chips.append(pcb.Chip("io_" + name, "nodus", tuple(pins), source="house_safe_service.PlayerSafe",
                                     settings={"board": name}))
    pcb.check_ribbons(machine)
    return machine


@lru_cache(maxsize=1)
def layouts():
    # The bare carrier still has every socket. Leave empty slots unpopulated.
    full = circuit()
    jobs = {}
    for board in full.boards:
        job = board_from_pcb.lay_out(full, board.name)
        if job.unrouted:
            raise ValueError(f"{board.name}: {len(job.unrouted)} Safe nets failed to route")
        jobs[board.name] = job
    return jobs


def safe_machine(*, installed=SLOTS, enabled=None, ledger_path=None):
    import front_panel
    import office_store
    import rest_chip
    installed, enabled = population(installed, enabled)
    machine, (_, y), face = rack_chassis(NAME, "ACME Safe", "Steel vault and removable bank cards",
                                        units=2, depth=.26, rated_w=12., cooling="passive", full=True)
    for i, name in enumerate(SLOTS):
        x = -.012 + .043*i
        switch = lab.push_button(NAME, name, x, y, face,
                dict(control_role="switch", control_positions=["Off","On"], control_label=name.title(),
                     law_column=name, setting=name, control_position=int(name in enabled),
                     safe_switch=name), latched=name in enabled)
        # These five contacts are board-mounted tact switches, not window cutouts.
        switch.attributes["panel_mount"] = {"face": "front", "drill_m": .0065}
        machine.parts.append(switch)
        machine.parts.append(server_parts._label(f"{NAME}.label_{name}", name.upper(), x-.012, y+.016, face+.0002, .003))
    server_parts.fit_rj45(machine, "net", "SAFE", serves="safe", addressed=False, at=(-.108, y))
    net = rest_chip.network_board(machine.attributes["rest_manifest"])
    interface = pcb.Machine(NAME, [net], [pcb.Connector("net", "phy.line", NAME+".net", "rj45")])
    network = next(p for p in machine.parts if p.identity == NAME+".net_board")
    network.attributes["pcb_machine"] = asdict(interface)
    network.attributes["safe_terminal"] = {"order": "PlayerTextOrder", "reply": "PlayerTextReply"}
    # The valuables belong to this vault, including the existing instance's currency stacks.
    vault = office_store.house_safe(ledger_path=ledger_path, empty=ledger_path is None)
    for index, part in enumerate(p for p in vault.parts if "safe_valuable" in p.attributes):
        x, z = -.19 + (index % 4)*.029, face-.03-(index//4)*.026
        machine.parts.append(_box(f"{NAME}.holding_{index}", (x, y-.019, z-.020), (x+.026, y-.009,z),
                                  part.material, safe_valuable=part.attributes["safe_valuable"]))
    machine.parts.append(_box(NAME+".door", (-.205,y-.031,face), (-.056,y+.031,face+.004),
                              "steel-plate", role="door", safe_door=True))
    machine.parts.append(server_parts._label(NAME+".brand", "ACME SAFE", -.192,y+.011,face+.0045,.006))
    import connector_bin
    machine.parts.append(connector_bin._lathe(NAME+".dial", (-.092, y, face+.004), (0,0,1),
             [(0,0),(0,.017),(.012,.017),(.012,0)], "stainless-sheet", segments=48,
             role="control-button", control_role="momentary", control_label="Safe", safe_dial=True,
             panel_mount={"face":"front","window_half_m":(.017,.017)}))
    jobs = layouts()
    pan = next(p.identity for p in machine.parts if p.attributes.get("hull") == "bottom-pan")
    for index, name in enumerate(("main", *SLOTS)):
        job = jobs[name]
        width, height = job.design.width*.001, job.design.height*.001
        x, z = ((-.002,.078) if not index else (-.185+((index-1)%3)*.127, .107-((index-1)//3)*.211))
        layer = y-.025 if not index else y+.007
        identity = NAME+"."+(name if index else "board")
        if index:
            socket = identity + "_slot"
            machine.parts.append(_box(socket, (x,layer-.004,z-height-.005),(x+.038,layer+.004,z-height),
                "black-nylon", role="pcb-slot", expansion_slot=dict(board="main", accepts=name,
                installed=name in installed, card=identity, contacts=16, card_size_m=[width,height,.0016])))
            machine.lines.append(_contact(socket+".fixed", pan, socket))
            if name not in installed:
                continue
        parts = board_layout.board_mesh(job, identity, (x,layer,z), (1,0,0),(0,0,-1))
        body = parts[0]
        body.attributes.update(safe_board=name, fabrication_key=board_layout.fabrication_key(board_layout.fabrication_files(job)))
        if not index:
            body.part_role = "circuit-board"
            body.attributes["pcb_machine"] = asdict(circuit(installed))
        else:
            body.attributes["seated_in"] = socket
        machine.parts.extend(parts)
        machine.lines.append(_contact(identity+".seated", socket if index else pan, identity))
    front_panel.fit(machine)
    return machine


def fitted_cards(graph):
    """Read installed cards from the actual placed object, never the player's request."""
    import rack_power
    nodes = {n["identity"]: n for n in graph["nodes"]}
    main, = (n for n in nodes.values() if n.get("safe_board") == "main")
    base = main["identity"].rsplit("/", 1)[0]
    prefix = base + "/" + NAME + "."
    local = {k:v for k,v in nodes.items() if k.startswith(prefix)}
    if base not in rack_power.plugged(graph) or not local[prefix+"power_board"].get("power_latch"):
        raise ValueError("The Safe requires a plugged-in standard power board")
    ends = [n["connected_to"] for n in nodes.values() if n.get("service_connector") == "rj45-plug"
            and n.get("connected_to") == prefix + "net"]
    if len(ends) != 1 or not local[prefix+"net_board"].get("safe_terminal"):
        raise ValueError("The Safe needs its network lead")
    cable, = (n["identity"].rsplit("/", 1)[0] for n in nodes.values() if n.get("connected_to") == ends[0])
    peers = [n["connected_to"] for k,n in nodes.items() if k.startswith(cable+"/")
             and n.get("service_connector") == "rj45-plug" and n.get("connected_to") != ends[0]]
    if len(peers) != 1 or peers[0] not in nodes or not peers[0].endswith("/house-map-server.eth1"):
        raise ValueError("The Safe patch must reach the cabinet server")
    active, installed = [], []
    for name in SLOTS:
        socket = local[prefix+name+"_slot"]["expansion_slot"]
        body = local.get(prefix+name)
        if (socket["accepts"] != name or socket["installed"] != bool(body) or
                body and (body["safe_board"] != name or body["seated_in"] != NAME+"."+name+"_slot")):
            raise ValueError(f"Check the Safe {name} socket")
        switch = local[prefix+"button_"+name]
        if switch["safe_switch"] != name or switch["control_position"] not in (0,1):
            raise ValueError("Invalid Safe selector")
        if body:
            installed.append(name)
            if switch["control_position"]:
                active.append(name)
    import json
    if json.dumps(main["pcb_machine"], sort_keys=True) != json.dumps(asdict(circuit(installed)), sort_keys=True):
        raise ValueError("Safe circuit and seated cards disagree")
    return tuple(active)


def patch(doc, *, server="Map server", safe="Safe"):
    """Short factory-made 8P8C cable from the bank to the cabinet's spare Ethernet jack."""
    import cable_factory as cf
    from rack_network import _jack
    from light_table_scene import Placement
    a, u, left = _jack(doc, safe, ".net")
    b, v, right = _jack(doc, server, ".eth1")
    lead = cf.build(cf.CableSpec("safe-cat5", cf.Conductor("safe-cat5", 24, "blue"),
        (cf.End("rj45-plug", tuple(a), tuple(u), f"{safe}.net", service_port=left),
         cf.End("rj45-plug", tuple(b), tuple(v), f"{server}.eth1", service_port=right)),
        route=[a+u*.060, b+v*.060]))
    return Placement("Safe Cat 5", cf.Harness("safe-cat5",[lead]).machine("Safe Cat 5"), (0.,0.,0.))
