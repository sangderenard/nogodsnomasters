"""The wire factory's cable-settling chip. One interpreter belongs to one board."""

import struct

import numpy as np

from cable_bake import CableRelaxation, CABLES, _resample, cable_mesh, BOOT, relax_together_steps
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


class CableFitBatch:
    """The factory's in-flight fit state, separate from stock ownership.

    Stock supplies a ticket and its existing JOB packet for each reservation.
    One advance returns at most one whole projection request. Its reply
    returns on a later tick. Finished fits go back with their stock tickets.
    """

    projection_header = struct.Struct("<QQ")

    def __init__(self):
        self.active = {}
        self.finished = {}
        self._steps = None
        self._dirty = False
        self._waiting = None
        self._sequence = 0
        self._revision = 0

    @property
    def idle(self):
        return not self.active and self._waiting is None

    def submit(self, ticket, packet):
        if not ticket or ticket in self.active or ticket in self.finished:
            raise ValueError("Cable fitting ticket is already in use or empty")
        first, capacity, automatic, _, length, *geometry = JOB.unpack(packet)
        at_a, out_a, at_b, out_b, origin = np.array(geometry).reshape(5, 3)
        a, b = at_a + out_a * BOOT[1], at_b + out_b * BOOT[1]
        try:
            route = relaxed_cable_route(a, b, slack_fraction=.15, floor_y=FLOOR)
            if automatic:
                length = float(np.linalg.norm(np.diff(route, axis=0), axis=1).sum()) + SERVICE_SLACK
            CableRelaxation(a, out_a, b, out_b, length, seed=route, floor_y=FLOOR)
        except ValueError:
            self.finished[ticket] = REPLY.pack(2, 0.)
            return
        if capacity != (RINGS - 1) * SIDES * 6:
            self.finished[ticket] = REPLY.pack(2, 0.)
            return
        self.active[ticket] = (dict(points=route, directions=(out_a, out_b),
                                    length=length, cable="RG-58"), first, capacity, origin)
        self._dirty = True

    def _retire(self, ticket, points):
        route, first, capacity, origin = self.active[ticket]
        vertices, normals = cable_mesh(_resample(points, RINGS) - origin, CABLES["RG-58"]["radius"], SIDES)
        self._revision += 1
        mesh = np.column_stack((vertices.reshape(-1, 3), normals.reshape(-1, 3))).astype("<f4")
        self.finished[ticket] = (REPLY.pack(1, route["length"])
                                 + MESH.pack(first, capacity, (1 << 63) | self._revision)
                                 + mesh.tobytes())
        del self.active[ticket]

    def advance(self, reply=None):
        correction = None
        if reply is not None:
            if len(reply) < self.projection_header.size:
                self._fail_remaining()
                return None
            number, count = self.projection_header.unpack_from(reply)
            if self._waiting is None or number != self._waiting[0]:
                return None
            _, width = self._waiting
            self._waiting = None
            if count != width or len(reply) != self.projection_header.size + count * 24:
                self._fail_remaining()
                return None
            correction = np.frombuffer(reply, "<f8", offset=self.projection_header.size).reshape(count, 3)
        if self._waiting is not None or self.idle:
            return None
        if self._dirty:
            # A new order joins the next packed solve after the outstanding
            # board ticket has returned. Its reply still belongs to the old
            # layout, so it cannot be applied to this new population.
            tickets = tuple(self.active)
            routes = [self.active[t][0] for t in tickets]
            self._steps = relax_together_steps(
                routes, floor_y=FLOOR, projection_board=True,
                retire=lambda i, points: self._retire(tickets[i], points))
            self._dirty = False
            correction = None
        try:
            request = self._steps.send(correction)
        except (StopIteration, ValueError):
            self._fail_remaining()
            return None
        if request is None:
            return None
        width = len(request[0])
        self._sequence += 1
        self._waiting = self._sequence, width
        return self.projection_header.pack(*self._waiting) + b"".join(
            np.asarray(column, dtype="<f8").tobytes(order="C") for column in request)

    def _fail_remaining(self):
        self._steps = None
        self._dirty = False
        self._waiting = None
        for ticket in self.active:
            self.finished[ticket] = REPLY.pack(2, 0.)
        self.active.clear()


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
