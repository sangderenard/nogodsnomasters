"""The fabricator's network as contracts: addresses, frames, the switch, servers, and how an RJ45 reaches a row.

Every machine with an RJ45 is an Interface on one subnet. Its address is virtual: what answers it is a REST
server row in nodus (the machine's own, or one REST server row serving several machines), reached over the
nodus link rows until a REST row exists (nodus has nodus_link_rows: <id>.control.send/.receive and
<id>.bulk.send/.receive over loopback, wss or udp, and contract_socket; no HTTP row yet).

FRAMES
  "minimal"  the frames this sim makes itself: dst, src (6-byte MACs), type, length, payload; no preamble, no FCS.
             A frame is a U8 tensor on a fifo, the switch's ports are fifos.
  "real"     Ethernet II frames on a real interface (a tap): cheaper and faster when a host has one, and the
             same switch logic forwards them.

SWITCH
  a learning switch: each port a fifo (keep the newest `queue` frames: a full port drops its oldest), a MAC
  table learnt from each frame's source, an unknown or broadcast destination flooded to every other port.

SERVERS
  a server boots a DiskImage: its blocks a tensor, wrapped losslessly (frame_tensor_packet) and compressed by
  nodus's exec row (exec.zstd.pack / unpack), stored as an artefact. Its TickPolicy says how much it does a
  turn: a budget of requests and of work, and its class (realtime, normal, background) so it yields to the
  machines it serves.

Nothing here runs: this is the plan the nodus side builds from, as pcb.py is for boards.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

SUBNET = "10.40.0.0/24"
FRAME_KINDS = ("minimal", "real")
#: the minimal frame's header: (field, bytes)
MINIMAL_HEADER = (("dst", 6), ("src", 6), ("type", 2), ("length", 2))
MAX_PAYLOAD = 1500
#: payload types the fabricator speaks
TYPES = {"rest": 0x0F01, "link-control": 0x0F02, "link-bulk": 0x0F03, "arp": 0x0806}


def mac(name):
    """A locally administered MAC from a machine's name: stable across builds."""
    h = hashlib.sha256(name.encode()).digest()
    return ":".join(f"{b:02x}" for b in (0x02, *h[:5]))


@dataclass
class Interface:
    machine: str
    port: str                    # the RJ45's part name on the machine
    ip: str
    mac: str = ""
    serves: str = ""             # the nodus row that answers this address (REST server row id)

    def __post_init__(self):
        self.mac = self.mac or mac(f"{self.machine}.{self.port}")
        self.serves = self.serves or f"rest.{self.machine}"


@dataclass
class TickPolicy:
    klass: str = "background"    # realtime, normal, background
    requests_per_tick: int = 4   # requests it answers a turn
    work_ms_per_tick: float = 2.0
    yield_to: tuple = ("realtime", "normal")


@dataclass
class DiskImage:
    name: str
    size_bytes: int
    codec: str = "zstd"
    pack_row: str = "exec.zstd.pack"
    unpack_row: str = "exec.zstd.unpack"
    envelope: str = "frame_tensor_packet"
    artefact: str = ""

    def record(self):
        return {"name": self.name, "size_bytes": self.size_bytes, "codec": self.codec, "pack_row": self.pack_row,
                "unpack_row": self.unpack_row, "envelope": self.envelope,
                "artefact": self.artefact or f"{self.name}.img.zst"}


@dataclass
class Server:
    name: str
    image: DiskImage
    tick: TickPolicy = field(default_factory=TickPolicy)
    services: tuple = ("rest",)

    def record(self):
        return {"name": self.name, "image": self.image.record(), "tick": vars(self.tick), "services": list(self.services)}


@dataclass
class Switch:
    name: str
    ports: int = 8
    uplink: int = 0              # the uplink port's number (0: none)
    queue: int = 32              # frames a port holds; a full port drops its oldest
    frames: str = "minimal"
    wiring: dict = field(default_factory=dict)    # port number -> "machine.port"

    def __post_init__(self):
        if self.frames not in FRAME_KINDS:
            raise ValueError(f"frames {self.frames!r} not in {FRAME_KINDS}")

    def plug(self, port, interface):
        if not 1 <= port <= self.ports + (1 if self.uplink else 0):
            raise ValueError(f"{self.name} has no port {port}")
        if port in self.wiring:
            raise ValueError(f"{self.name} port {port} is taken by {self.wiring[port]}")
        self.wiring[port] = interface

    def record(self):
        return {"name": self.name, "ports": self.ports, "uplink": self.uplink, "queue": self.queue,
                "frames": self.frames, "wiring": {str(k): v for k, v in sorted(self.wiring.items())}}


def frame(dst, src, kind, payload: bytes):
    """A minimal frame's bytes."""
    if len(payload) > MAX_PAYLOAD:
        raise ValueError(f"payload {len(payload)} bytes; a frame carries {MAX_PAYLOAD}")
    b = lambda m: bytes(int(x, 16) for x in m.split(":"))                     # noqa: E731
    return b(dst) + b(src) + TYPES[kind].to_bytes(2, "big") + len(payload).to_bytes(2, "big") + payload


def forward(switch_table: dict, in_port: int, data: bytes, ports: int):
    """The learning switch on one frame: learn its source on `in_port`, return the ports it goes out on."""
    dst, src = data[:6], data[6:12]
    switch_table[src] = in_port
    if dst == b"\xff" * 6 or dst not in switch_table:
        return [p for p in range(1, ports + 1) if p != in_port]
    out = switch_table[dst]
    return [] if out == in_port else [out]


#: the fabricator rack's plan: who has which address, which switch port, what answers it
#: (the console's terminal is the server's own: its video and keyboard, not a network port)
FABRICATOR = (("server", "eth0", 10), ("programmer", "link", 20), ("etcher", "net", 21), ("assembler", "net", 22),
              ("winder", "net", 23),
              ("fume", "net", 24), ("pdu", "net", 25))


def fabricator_network(*, disk_image=None):
    """(interfaces, switch, server): the fabricator rack's network, each machine on its own switch port."""
    interfaces = [Interface(m, p, f"10.40.0.{host}") for m, p, host in FABRICATOR]
    switch = Switch("switch", ports=8, uplink=9)
    for k, i in enumerate(interfaces):
        switch.plug(k + 1, f"{i.machine}.{i.port}")
    server = Server("server", disk_image if disk_image is not None else DiskImage("fabricator-os", 8 << 30),
                    TickPolicy("background", requests_per_tick=8, work_ms_per_tick=4.0),
                    services=("rest", "artefacts", "jobs"))
    return interfaces, switch, server
