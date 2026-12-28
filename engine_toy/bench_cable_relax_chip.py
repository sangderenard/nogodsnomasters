"""The wire factory's cable-settling chip. One interpreter belongs to one board."""

import struct

import numpy as np

from cable_bake import CableRelaxation, CABLES, _resample, cable_mesh, BOOT
from light_table_cabling import relaxed_cable_route


# The Automator supplies the two fitted jack poses. The factory owns the
# resuming solve. Bytes at the output carry a receipt and an optional mesh.
JOB = struct.Struct("<IIIId15d")
REPLY = struct.Struct("<Id")
MESH = struct.Struct("<IIQ")
RINGS, SIDES = 40, 10
FLOOR = .935
SERVICE_SLACK = .10
solve = None
revision = 0


def settle(packet):
    global solve, revision, surface
    if len(packet) > 1:
        first, capacity, automatic, _reserved, length, *geometry = JOB.unpack(packet)
        at_a, out_a, at_b, out_b, origin = np.array(geometry).reshape(5, 3)
        a, b = at_a + out_a * BOOT[1], at_b + out_b * BOOT[1]
        try:
            route = relaxed_cable_route(a, b, slack_fraction=.15, floor_y=FLOOR)
            if automatic:
                solve = CableRelaxation.fit_route(a, out_a, b, out_b, route=route, slack_m=SERVICE_SLACK, floor_y=FLOOR)
            else:
                solve = CableRelaxation(a, out_a, b, out_b, length, seed=route, floor_y=FLOOR)
        except ValueError:
            return REPLY.pack(2, 0.)
        surface = first, capacity, origin
    if solve is None:
        return REPLY.pack(2, 0.)
    points = solve.advance(2)
    status, length = 0, 0.
    if solve.report is not None:
        status = 1 if solve.cut_length_m is not None and points is not None else 2
        length = solve.cut_length_m or 0.
        solve = None
    receipt = REPLY.pack(status, length)
    if points is None:
        return receipt
    first, capacity, origin = surface
    vertices, normals = cable_mesh(_resample(points, RINGS) - origin, CABLES["RG-58"]["radius"], SIDES)
    vertices, normals = vertices.reshape(-1, 3), normals.reshape(-1, 3)
    if len(vertices) != capacity:
        return REPLY.pack(2, 0.)
    revision += 1
    return receipt + MESH.pack(first, capacity, (1 << 63) | revision) + np.column_stack((vertices, normals)).astype("<f4").tobytes()
