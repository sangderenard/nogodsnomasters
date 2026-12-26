"""Lay powered-machine subassemblies out on a bench without a case."""

import math
from copy import deepcopy

import numpy as np

import board_layout
import automation
import lab_instrument
from engine_mesh import build_engine_mesh_instances
from light_table_parts import _contact
from light_table_scene import Placement, compose
from machines import Machine
from modular_assembly import AssembledMachine
from panel_controls import DEFAULT_POT, POTS, SHAFT_BASE, pot_shaft
from printed_parts import PARTS


BOARD_FACE_UP = ((1, 0, 0), (0, 0, 1), (0, -1, 0))


def open_control_board(job, controls, *, bracketed=False):
    """Put knobs on the fabricated pots identified by the board's wiper nets.

    Controls map the authored wiper suffix to its knob's existing declarations.
    The result is one rigid module ready for the bench layout.
    """
    if job.unrouted:
        raise ValueError(f'{job.design.name} has unrouted connections')
    pots = {part.ref: part for part in job.design.components if part.kind == 'pot'}
    identity = job.design.name
    parts = board_layout.board_mesh(job, identity, (0, 0, 0), (1, 0, 0), (0, 1, 0))
    lines = []
    occupied = set()
    grips = []
    for name, attributes in controls.items():
        matches = [ref for ref, pin in job.design.nets.get(f'W_{name}', ())
                   if str(pin) == '2' and ref in pots]
        if len(matches) != 1 or matches[0] in occupied:
            raise ValueError(f'{identity}: {name} needs its own routed potentiometer')
        ref = matches[0]
        occupied.add(ref)
        pot = pots[ref]
        x, y = (value * .001 for value in pot.at)
        top = pot.footprint.height * .001
        diameter, kind, *_ = POTS[attributes.get('pot', DEFAULT_POT)]
        declarations = {key: value for key, value in attributes.items() if key != 'panel_mount'}
        angle = float(declarations.get('pointer_angle_deg', 0.))
        if not math.isfinite(angle):
            raise ValueError(f'{identity}: {name} has an invalid angle')
        knob_parts, contacts = lab_instrument.knob(identity, name, x, y, top + .003, declarations, angle_deg=angle)
        knob, _, pointer = knob_parts
        radius = knob.attributes['drum_radius_m']
        for previous_x, previous_y, previous_radius in grips:
            if math.hypot(x - previous_x, y - previous_y) < radius + previous_radius:
                raise ValueError(f'{identity}: {name} overlaps a neighboring knob')
        grips.append((x, y, radius))
        knob.attributes.pop('panel_mount', None)
        radians = math.radians(angle)
        shaft = pot_shaft(f'{identity}.{ref}.shaft', np.array((x, y, top - SHAFT_BASE)),
                          np.array((0., 0., 1.)), np.array((math.sin(radians), math.cos(radians), 0.)),
                          SHAFT_BASE + .010, diameter, kind)
        parts.extend((shaft, knob, pointer))
        lines.extend((_contact(f'{shaft.identity}.seat', f'{identity}.{ref}', shaft.identity),
                      _contact(f'{knob.identity}.seat', shaft.identity, knob.identity),
                      contacts[0]))
    machine = Machine(identity, job.design.title or identity, parts=parts, lines=lines)
    machine.attributes = {"automation": False}
    if not bracketed:
        return machine
    holes = [component for component in job.design.components if component.kind == 'mount-hole']
    if len(holes) < 3:
        raise ValueError(f'{identity} needs at least three routed mounting holes for printed feet')
    bracket = PARTS['board-bracket']
    footprints = []
    placements = [Placement("board", machine, (0., 0., 0.))]
    rotation = ((1, 0, 0), (0, 0, -1), (0, 1, 0))
    for hole in holes:
        x, y = (value * .001 for value in hole.at)
        # The M3 board bore is at -4 mm in the printed profile.
        left, right = x - .006, x + .018
        low, high = y - .007, y + .007
        if any(left < r and right > l and low < h and high > b for l, r, b, h in footprints):
            raise ValueError(f'{identity}: printed feet overlap at {hole.ref}')
        footprints.append((left, right, low, high))
        part = bracket.mesh(f'{identity}.{hole.ref}.foot', (0., 0., 0.),
                            board_mount_hole=hole.ref, case_tab_m=(x + .012, y))
        foot = Machine(part.identity, 'Printed PCB foot', parts=[part])
        placements.append(Placement(hole.ref, foot, (x + .004, y, -.0016 - bracket.height / 2), rotation))
    graph = compose(placements)
    graph["automation"] = False
    return AssembledMachine(identity, machine.label, 'PCB on printed feet', graph)


def lay_open_assembly(identity, label, modules, *, width_m, depth_m, gap_m, wires=()):
    """Pack rigid modules in rows, with each module's service face accessible.

    Each module is a Placement whose rotation specifies its working
    orientation. Internal mounts and leads stay in the module. Inter-module
    wires are routed by the same contacts and rules as an ordinary bench.
    """
    if not all(math.isfinite(v) and v > 0 for v in (width_m, depth_m, gap_m)):
        raise ValueError('The bench and service gap need positive finite dimensions')
    placed = []
    names = set()
    cursor_x = cursor_z = row_depth = 0.
    for item in modules:
        if item.name in names:
            raise ValueError(f'Duplicate bench module name {item.name}')
        names.add(item.name)
        machine = automation.fit(deepcopy(item.machine))
        bodies = build_engine_mesh_instances(machine.build_graph())
        if not bodies:
            raise ValueError(f'{item.name} has no placeable geometry')
        rotation = item.matrix()
        bounds = [mesh.vertices @ rotation.T for mesh in bodies]
        low = np.min([vertices.min(axis=0) for vertices in bounds], axis=0)
        high = np.max([vertices.max(axis=0) for vertices in bounds], axis=0)
        size = high - low
        if not np.isfinite(size).all() or size[0] > width_m or size[2] > depth_m:
            raise ValueError(f'{item.name} does not fit the bench')
        if cursor_x + size[0] > width_m:
            cursor_z += row_depth + gap_m
            cursor_x = row_depth = 0.
        if cursor_z + size[2] > depth_m:
            raise ValueError(f'The bench has no free row for {item.name}')
        origin = np.array((cursor_x, 0., cursor_z)) - low
        placed.append(Placement(item.name, machine, tuple(origin), item.rotation))
        cursor_x += size[0] + gap_m
        row_depth = max(row_depth, size[2])
    if not placed:
        raise ValueError('Supply at least one machine module')
    document = compose(placed, wires)
    document["automation"] = False
    return AssembledMachine(identity, label, 'Open bench assembly', document)
