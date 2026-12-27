"""Rack-mounted Go To machine and its fitted, Fabricator-produced PCB."""
from dataclasses import asdict
from functools import lru_cache

import pcb
import print_labels
from blueprint_machine import fiber_port
from room_parts import _box
from synth_rack_parts import rack_chassis


PORTS = (
    ("select", "in", 2, "FPS destination"),
    ("order", "out", 2, "PATHER destination"),
    ("arrival", "in", 7, "Walk / Collide journey receipt"),
    ("status", "out", 7, "FPS journey receipt"),
    ("position", "in", 7, "Walk / Collide position"),
    ("observation", "out", 7, "PATHER position"),
    ("plan", "in", 1, "PATHER route"),
    ("route", "out", 1, "Walk / Collide route"),
)


def circuit():
    identity = "go-to"
    firmware = pcb.Chip("controller", "nodus", tuple(
        pcb.Pin(name, flow, pcb.Signal("i64", words, 1, 60., "frame"))
        for name, flow, words, _ in PORTS), source="go_to")
    return pcb.Machine(identity, [pcb.Board("main", [firmware])], [
        pcb.Connector(label, f"controller.{name}", f"{identity}.{name}", "lc-duplex")
        for name, _, _, label in PORTS])


@lru_cache(maxsize=1)
def manufactured_board():
    from board_from_pcb import lay_out
    from fab_process import FabBus
    from fabricator import fabricator_rack
    import network
    from rest_chip import fabricator_manifests
    from server_os import Server

    layout = lay_out(circuit(), "main")
    if layout.unrouted:
        raise ValueError(f"Open connections on the Go To board: {layout.unrouted}")
    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    manifests = fabricator_manifests({
        name: {"nodes": [node for node in nodes if node["identity"].startswith(name + "/")]}
        for name, _, _ in network.FABRICATOR
    })
    bus = FabBus()
    server = Server(manifests, bus)
    order, missing = server.fabricate(layout)
    if missing:
        raise ValueError(f"Go To board needs stock: {missing}")
    for _ in range(600):
        server.tick(15.)
        if bus.finished_outputs:
            (finished,) = bus.finished_outputs.values()
            return layout, finished
        if order.state == "failed":
            break
    raise ValueError(f"Go To board did not finish fabrication: {order.state}")


def go_to():
    from fab_process import workpiece_mesh

    identity = "go-to"
    case, (_, y), face = rack_chassis(identity, "Go To", "FPS destination selector and route receipt.",
                                      units=1, depth=.17, rated_w=2., cooling="passive")
    rear = next(part for part in case.parts if part.attributes.get("hull") == "back-panel")
    back = rear.position[2] - rear.half_extent_m[2]
    layout, workpiece = manufactured_board()
    width, depth = layout.design.width*.001, layout.design.height*.001
    board = workpiece_mesh(layout, workpiece, f"{identity}.main",
                          (-width*.5, y-.012, back+.025+depth), (1, 0, 0), (0, 0, -1))
    board[0].attributes.update(pcb_machine=asdict(circuit()), go_to_board=True,
                               fabrication_key=workpiece.fabrication_key)
    case.parts.extend(board)
    for i, (name, _, _, _) in enumerate(PORTS):
        fiber_port(case, name, (-.154 + i*.044, y, back), (0, 0, -1), f"go_to_{name}")
    for text, x, size in (("GO TO", -.117, .009), ("G   DESTINATION", .075, .005)):
        case.parts.append(print_labels.decal(f"{identity}.{text.split()[0].lower()}_legend", text,
                                             (x, y, face+.001), (1, 0, 0), (0, 0, 1), size, ink="pad-white"))
    return case
