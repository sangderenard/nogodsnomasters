"""Fabricate the exposure daughterboard for a Studio camera head."""

import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path
import sys


def camera_exposure_machine(*, media=False):
    import pcb
    from studio_room_parts import studio_camera_head

    camera = studio_camera_head()
    carrier = pcb.machine_from_record(next(part.attributes['pcb_machine'] for part in camera.parts
                                          if part.attributes.get('camera_head')))
    head, = carrier.boards
    native, = head.chips
    send, receive = ('media_write', 'media_receipt') if media else ('exposure_command', 'exposure_receipt')
    card_name = 'media' if media else 'exposure'
    native = replace(native, pins=(*native.pins,
        pcb.Pin(send, 'out', pcb.TENSOR_HANDLE),
        pcb.Pin(receive, 'in', pcb.TENSOR_HANDLE)))
    head = replace(head, chips=[native])
    chip = pcb.Chip(card_name, 'nodus', (
        pcb.Pin('command', 'in', pcb.TENSOR_HANDLE), pcb.Pin('receipt', 'state', pcb.TENSOR_HANDLE),
    ), source=f'nodus.studio.camera.{card_name}')
    card = pcb.Board(card_name, [chip], [
        pcb.Trace(f'native.{send}', (f'{card_name}.command',)),
        pcb.Trace(f'{card_name}.receipt', (f'native.{receive}',)),
    ])
    edge = pcb.Ribbon(card_name, head.name, card.name, 20 if media else 4,
                      carries={f'native.{send}': 3, f'{card_name}.receipt': 4},
                      ground=(2,), fixed={1: '+5V'}, kind='card-edge')
    machine = replace(carrier, boards=[head, card], ribbons=[*carrier.ribbons, edge])
    pcb.plan(pcb.Bench([machine], []))
    return machine


def studio_camera_with_media():
    """Fit the routed card and its socket on the Studio camera's rear back."""
    from fabricator import board_stack
    from studio_room_parts import studio_camera_head

    camera = studio_camera_head(sync_channel=1,media_carrier=True)
    machine = camera_exposure_machine(media=True)
    stack, _, _ = board_stack(machine, 'head', 'media', origin=(-.062, -.032, .0616),
                              u=(1., 0., 0.), v=(0., 1., 0.), identity=camera.identity)
    carrier = stack[0]
    carrier.identity = f'{camera.identity}.head'
    carrier.part_role = 'circuit-board'
    carrier.attributes.update(pcb_machine=asdict(machine), camera_head=f'{camera.identity}.front_glass')
    for part in stack:
        if part.part_role == 'edge-socket':
            part.attributes['media_slot'] = 'camera'
    camera.parts = [part for part in camera.parts if part.identity != carrier.identity] + stack
    from camera_dt import fit
    x,y,z = carrier.position
    dx,dy,dz = carrier.half_extent_m
    fit(camera,carrier,(x+dx,y+dy-.012,z+dz+.0082),(1.,0.,0.),(0.,0.,1.))
    return camera


def fabricate_camera_exposure(output, *, media=False):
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

    card_name = 'media' if media else 'exposure'
    machine = camera_exposure_machine(media=media)
    carrier = board_from_pcb.lay_out(machine, 'head')
    card = board_from_pcb.lay_out(machine, card_name)
    if carrier.unrouted or card.unrouted:
        raise RuntimeError('The camera head or exposure card has unrouted connections')
    nodes = fabricator_rack(cabled=False).build_graph()['nodes']
    manifests = rest_chip.fabricator_manifests({
        name: {'nodes': [node for node in nodes if node['identity'].startswith(name + '/')]}
        for name, _, _ in network.FABRICATOR
    })
    bus = FabBus()
    server = Server(manifests, bus)
    output.mkdir(parents=True, exist_ok=True)
    board_layout.write(carrier, output / 'carrier')
    board_layout.write(card, output / card_name)
    def fabricate(layout):
        previous = set(bus.finished_outputs)
        order, stock = server.fabricate(layout)
        if stock:
            raise RuntimeError(f'{layout.design.name} stock shortfall: {stock}')
        for _ in range(600):
            server.tick(15.)
            if order.state in ('done', 'failed'):
                break
        finished = set(bus.finished_outputs) - previous
        if order.state != 'done' or len(finished) != 1:
            raise RuntimeError(f'{layout.design.name} fabrication ended in {order.state}')
        board = bus.finished_outputs[finished.pop()]
        expected = {part.ref for part in layout.design.components if part.requires_placement}
        if set(board.soldered) != expected or not board.fabrication_key:
            raise RuntimeError(f'{layout.design.name} is missing placed parts or a fabrication identity')
        name = layout.design.name
        parts = workpiece_mesh(layout, board, name, (0, 0, 0), (1, 0, 0), (0, 1, 0))
        mesh = studio_part(name, Machine(name, f'Camera {name}', parts=parts))
        obj, mtl = part_obj(mesh)
        (output / f'{name}.obj').write_text(obj, encoding='utf-8')
        (output / f'{name}.mtl').write_text(mtl, encoding='utf-8')
        return dict(state=order.state, fabrication_key=board.fabrication_key,
                    width_mm=layout.design.width, height_mm=layout.design.height,
                    soldered=sorted(board.soldered), holes=len(board.holes), vias=len(board.riveted))

    receipt = dict(machine=machine.name, tool=machine.chips()[card_name].source, **fabricate(card))
    if media:
        receipt['carrier'] = fabricate(carrier)
    (output / 'fabrication-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    return receipt


if __name__ == '__main__':
    turing = Path(__file__).resolve().parents[1] / 'turing'
    sys.path[:0] = [str(path) for path in (turing, turing / 'examples', turing / 'examples/meowdoku')]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--media', action='store_true')
    args = parser.parse_args()
    print(json.dumps(fabricate_camera_exposure(args.output, media=args.media)))
