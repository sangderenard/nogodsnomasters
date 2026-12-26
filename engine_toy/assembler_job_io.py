"""Fabricator Server mail for one turn of the placed assembler controller."""

from dataclasses import replace
from functools import cache
from pathlib import Path
from struct import Struct

import network
import pcb


PACKET_SIZE = 256
TICKET = Struct("<q")
EMPTY = bytes(PACKET_SIZE)
FRAME_HEADER_SIZE = sum(size for _, size in network.MINIMAL_HEADER)
FRAME_SIZE = 1536
IDLE_FRAME = bytes(FRAME_SIZE)


def _ethernet(payload, *, reply=False):
    source = network.mac("server.eth0")
    target = network.mac("assembler.net")
    if reply:
        source, target = target, source
    return network.frame(target, source, "link-bulk", payload).ljust(FRAME_SIZE, b"\0")


def _payload(frame, *, reply=False):
    if len(frame) != FRAME_SIZE:
        return EMPTY
    if frame[:FRAME_HEADER_SIZE] != _ethernet(EMPTY, reply=reply)[:FRAME_HEADER_SIZE]:
        return EMPTY
    return frame[FRAME_HEADER_SIZE:FRAME_HEADER_SIZE + PACKET_SIZE]


@cache
def firmware_chip():
    from fab_chips import assembler_machine

    return assembler_machine().chips()["firmware"]


@cache
def _lanes(output):
    chip = firmware_chip()
    inputs, outputs = pcb.python_ports(chip)
    physical = {pin.name: (pin.signal.element, pin.signal.lanes * pin.signal.frame) for pin in chip.pins}
    return [(name, *physical.get(name, ("f64", 1))) for name, _ in (outputs if output else inputs)]


def _encode(ticket, values, output):
    data = bytearray(TICKET.pack(ticket))
    for (_, element, lanes), value in zip(_lanes(output), values, strict=True):
        if lanes == 1:
            scalar = float(value) if element == "f64" else int(value)
            data.extend(pcb.pack((scalar,), element))
        else:
            wire = value if isinstance(value, bytes) else pcb.pack(value, element)
            if len(wire) != lanes * Struct(pcb.PACK[element]).size:
                raise ValueError("Assembler message lane does not match the firmware pinout")
            data.extend(wire)
    if len(data) > PACKET_SIZE:
        raise ValueError("Assembler message exceeds its mail slot")
    return bytes(data).ljust(PACKET_SIZE, b"\0")


def _decode(packet, output):
    if len(packet) != PACKET_SIZE:
        raise ValueError("Assembler message has the wrong mail-slot width")
    ticket, = TICKET.unpack_from(packet)
    cursor = TICKET.size
    values = []
    for _, element, lanes in _lanes(output):
        size = lanes * Struct(pcb.PACK[element]).size
        field = packet[cursor:cursor + size]
        values.append(pcb.unpack(field, element)[0] if lanes == 1 else field)
        cursor += size
    return ticket, values


def send_request(ticket, values):
    settings = firmware_chip().settings
    return _ethernet(_encode(ticket, (values[name] if name in values else settings[name]
                                     for name, _, _ in _lanes(False)), False))


def receive_reply(packet):
    ticket, values = _decode(_payload(packet, reply=True), True)
    return ticket, {name: pcb.unpack(value, element) if lanes > 1 else value
                    for (name, element, lanes), value in zip(_lanes(True), values, strict=True)}


def receive_assembler_frame(assembler_line):
    """The placed ENC28J60 receives the addressed link frame from its jack."""
    return _payload(assembler_line)


def unpack_registers(assembler_request):
    """Nodus chip ahead of firmware, unpacking its existing input pins."""
    ticket, values = _decode(assembler_request, False)
    return (ticket, *values)


def pack_registers(assembler_ticket, *values):
    """Return the turn through the jack and clear the consumed receive fields."""
    frame = _ethernet(_encode(assembler_ticket, values, True), reply=True) if assembler_ticket else IDLE_FRAME
    return frame, EMPTY, IDLE_FRAME


def export_board(directory):
    """Write the placed controller's field class and its existing firmware row alongside the jack adapters."""
    import fab_firmware

    directory.mkdir(parents=True, exist_ok=True)
    firmware = firmware_chip()
    pins = {pin.name: pin for pin in firmware.pins}
    for key in firmware.settings:
        pins[key] = pcb.Pin(key, "in", pcb.Signal("f64"))
    inputs, outputs = pcb.python_ports(firmware)
    packet = pcb.Signal("bool", lanes=PACKET_SIZE, meaning="assembler registers")
    ethernet = pcb.Signal("bool", lanes=FRAME_SIZE, meaning="Ethernet frame")
    line = pcb.Pin("assembler_line", "in", ethernet)
    request = pcb.Pin("assembler_request", "in", packet)
    reply = pcb.Pin("assembler_reply", "out", ethernet)
    ticket = pcb.Pin("assembler_ticket", "in", pcb.Signal("i64"))
    phy = pcb.Chip("phy", "python", (line, replace(request, direction="out")),
                   source="assembler_job_io:receive_assembler_frame")
    unpacker = pcb.Chip("unpack", "python", (request, replace(ticket, direction="out"),
                       *(replace(pins[name], direction="out") for name, _ in inputs)),
                       source="assembler_job_io:unpack_registers")
    packer = pcb.Chip("pack", "python", (ticket, *(replace(pins[name], direction="in") for name, _ in outputs),
                       reply, replace(request, direction="out"), replace(line, direction="out")),
                       source="assembler_job_io:pack_registers")
    paths = []
    schema = directory / "assembler.class.txt"
    fields = dict(pins, **{p.name: p for p in (line, request, reply, ticket)})
    storage = {"bool": "uint8", "i32": "int32", "i64": "int64", "f64": "float64"}
    schema.write_text("nodus.table-class.v1\nclass PlacedAssembler\n" + "".join(
        f"field {pin.name} {storage[pin.signal.element]} {pin.signal.lanes * pin.signal.frame}\n"
        for pin in fields.values()), encoding="utf-8")
    for chip in (phy, unpacker, firmware, packer):
        location = Path(fab_firmware.__file__) if chip is firmware else Path(__file__)
        descriptor = directory / f"chip.assembler.{chip.name}.pyrow"
        descriptor.write_text(pcb.python_row_descriptor(chip, "assembler", location.resolve()), encoding="utf-8")
        paths.append(descriptor)
    return (schema, *paths)
