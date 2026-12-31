"""Fabricator layout for the passive Go To connector in Walk / Collide."""

from board_layout import Component, Design, idc


RIBBON = ("fps_position", "position_ground", "fps_route", "route_ground",
          "fps_result", "result_ground")


def design():
    """Two keyed headers with a one-to-one trace for every signal and return."""
    headers = [
        Component("J1", idc(6), "WALK / COLLIDE", (11., 12.5), kind="header"),
        Component("J2", idc(6), "GO TO CONNECTOR", (29., 12.5), kind="header"),
    ]
    nets = {name: [("J1", str(i)), ("J2", str(i))] for i, name in enumerate(RIBBON, 1)}
    return Design("walker-go-to-connector", 40., 25., headers, nets, title="WALK / COLLIDE CONNECTOR")


def manufacture():
    """Order the routed passive board from the existing Fabricator Server."""
    from board_layout import route
    from fab_process import FabBus
    from fabricator import fabricator_rack
    import network
    from rest_chip import fabricator_manifests
    from server_os import Server

    layout = route(design())
    if layout.unrouted:
        raise ValueError(f"Open connections on the walker connector: {layout.unrouted}")
    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    manifests = fabricator_manifests({
        name: {"nodes": [node for node in nodes if node["identity"].startswith(name + "/")]}
        for name, _, _ in network.FABRICATOR
    })
    bus = FabBus()
    server = Server(manifests, bus)
    order, missing = server.fabricate(layout)
    if missing:
        raise ValueError(f"Walker connector needs stock: {missing}")
    for _ in range(600):
        server.tick(15.)
        if bus.finished_outputs:
            (workpiece,) = bus.finished_outputs.values()
            return layout, workpiece
        if order.state == "failed":
            break
    raise ValueError(f"Walker connector fabrication did not complete: {order.state}")
