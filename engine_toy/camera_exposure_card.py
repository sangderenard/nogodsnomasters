"""Fabricate the exposure daughterboard for a Studio camera head."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys


def camera_exposure_machine():
    import pcb
    from studio_room_parts import studio_camera_head

    camera = studio_camera_head()
    carrier = pcb.machine_from_record(next(part.attributes['pcb_machine'] for part in camera.parts
                                          if part.attributes.get('camera_head')))
    head, = carrier.boards
    native, = head.chips
    native = replace(native, pins=(*native.pins,
        pcb.Pin('exposure_command', 'out', pcb.TENSOR_HANDLE),
        pcb.Pin('exposure_receipt', 'in', pcb.TENSOR_HANDLE)))
    head = replace(head, chips=[native])
    exposure = pcb.Chip('exposure', 'nodus', (
        pcb.Pin('command', 'in', pcb.TENSOR_HANDLE), pcb.Pin('receipt', 'state', pcb.TENSOR_HANDLE),
    ), source='nodus.studio.camera.exposure')
    card = pcb.Board('exposure', [exposure], [
        pcb.Trace('native.exposure_command', ('exposure.command',)),
        pcb.Trace('exposure.receipt', ('native.exposure_receipt',)),
    ])
    edge = pcb.Ribbon('exposure', head.name, card.name, 4,
                      carries={'native.exposure_command': 3, 'exposure.receipt': 4},
                      ground=(2,), fixed={1: '+5V'}, kind='card-edge')
    machine = replace(carrier, boards=[head, card], ribbons=[*carrier.ribbons, edge])
    pcb.plan(pcb.Bench([machine], []))
    return machine


def fabricate_camera_exposure(output):
    import board_from_pcb
    import board_layout
    from fab_process import FabBus, workpiece_mesh
    from fabricator import fabricator_rack
    from machine_obj import part_obj
    from machines import Machine
    import network
    import rest_chip
    from server_os import Server
    from studio_parts import studio_part

    machine = camera_exposure_machine()
    carrier = board_from_pcb.lay_out(machine, 'head')
    card = board_from_pcb.lay_out(machine, 'exposure')
    if carrier.unrouted or card.unrouted:
        raise RuntimeError('The camera head or exposure card has unrouted connections')
    nodes = fabricator_rack(cabled=False).build_graph()['nodes']
    manifests = rest_chip.fabricator_manifests({
        name: {'nodes': [node for node in nodes if node['identity'].startswith(name + '/')]}
        for name, _, _ in network.FABRICATOR
    })
    bus = FabBus()
    server = Server(manifests, bus)
    order, stock = server.fabricate(card)
    if stock:
        raise RuntimeError(f'Exposure card stock shortfall: {stock}')
    for _ in range(600):
        server.tick(15.)
        if order.state in ('done', 'failed'):
            break
    if order.state != 'done' or len(bus.finished_outputs) != 1:
        raise RuntimeError(f'Exposure card fabrication ended in {order.state}')
    board, = bus.finished_outputs.values()
    expected = {part.ref for part in card.design.components if part.requires_placement}
    if set(board.soldered) != expected or not board.fabrication_key:
        raise RuntimeError('Exposure card is missing placed parts or a fabrication identity')

    output.mkdir(parents=True, exist_ok=True)
    board_layout.write(carrier, output / 'carrier')
    board_layout.write(card, output / 'exposure')
    parts = workpiece_mesh(card, board, card.design.name, (0, 0, 0), (1, 0, 0), (0, 1, 0))
    mesh = studio_part(card.design.name, Machine(card.design.name, 'Camera exposure card', parts=parts))
    obj, mtl = part_obj(mesh)
    (output / f'{card.design.name}.obj').write_text(obj, encoding='utf-8')
    (output / f'{card.design.name}.mtl').write_text(mtl, encoding='utf-8')
    receipt = dict(machine=machine.name, tool=machine.chips()['exposure'].source,
                   state=order.state, fabrication_key=board.fabrication_key,
                   width_mm=card.design.width, height_mm=card.design.height,
                   soldered=sorted(board.soldered), holes=len(board.holes), vias=len(board.riveted))
    (output / 'fabrication-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    return receipt


if __name__ == '__main__':
    turing = Path(__file__).resolve().parents[1] / 'turing'
    sys.path[:0] = [str(path) for path in (turing, turing / 'examples', turing / 'examples/meowdoku')]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    print(json.dumps(fabricate_camera_exposure(parser.parse_args().output)))
