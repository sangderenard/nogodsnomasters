"""Inline region snapshots carried by the game's Geometry fibers."""

import pcb


from blueprint_rooms import CAPACITY

REGION_PAYLOAD = "terrain-region-v2"
REGION_BYTES = 64 + 2 * (CAPACITY // 8)
REGION_SNAPSHOT = pcb.Signal("bool", REGION_BYTES, 1, 8., REGION_PAYLOAD)
SERVICES = ("pond", "irrigation", "soil")


def placed_ports(nodes):
    """Index the snapshot contacts by their actual flange in the placed mesh."""
    ports = {}
    for node in nodes:
        if not (circuit := node.get("pcb_machine")):
            continue
        pins = {f'{chip["name"]}.{pin["name"]}': pin["direction"]
                for board in circuit["boards"] for chip in board["chips"] for pin in chip["pins"]
                if pin["signal"]["meaning"] == REGION_PAYLOAD}
        if not pins:
            continue
        owner = node["identity"].rpartition("/")[0]
        for connector in circuit["connectors"]:
            if connector["kind"] != "lc-duplex" or connector["pin"] not in pins:
                continue
            flange = f'{owner}/{connector["part"]}.flange'
            if flange in ports:
                raise ValueError(f"Duplicate geometry snapshot contact {flange}")
            ports[flange] = (node["identity"], pins[connector["pin"]])
    return ports


def receiver_part(identity, port, service, low, high):
    """The fixed optical receiver behind one water or soil control."""
    from dataclasses import asdict

    from room_parts import _box

    circuit = pcb.Machine(identity, [])
    add_receiver(circuit, port, service)
    return _box(identity, low, high, "fr4-laminate", role="circuit-board",
                pcb_machine=asdict(circuit), geometry_receiver=service)


def add_receiver(circuit, port, service):
    """Keep the snapshot receiver separate from the socketed simulation law."""
    receiver = pcb.Chip("regions", "nodus", (pcb.Pin("geometry_updates", "in", REGION_SNAPSHOT),),
                        source=f"nodus.studio.terrain.{service}")
    circuit.boards.append(pcb.Board("regions", [receiver]))
    circuit.connectors.append(pcb.Connector("geometry_updates", "regions.geometry_updates", port, "lc-duplex"))
