"""Light-table rails: rails bolted to the table, carriers bound to a rail's axis, rails bolted across carriers.

The owner's light table (2026-12-29): "bolted to the table rails that can bolt crosswise to make intermediate
mounts, objects slide on the rails, everything stays very gantry spaghetti". A bolt is "a friction joint on bolt
pressure": it holds while the load along the faying surface stays under friction times the bolt's preload, and a
wrench sets that preload.

Everything here is an existing Machine Sim piece, composed:

  RAIL      ``optical_bench_parts.optical_rail`` (66 mm dovetail, RLA class), plus counterbored M6 socket-cap bolts
            down its centre line at the breadboard's own hole pitch (``fasteners.fastener``), so a rail bolts to the
            tapped grid. Its ``rail_bolting`` declaration gives the bolts' preload and the joint's slip force.
  CARRIER   ``optical_bench_parts.rail_carrier``. Its ``slide`` prismatic joint (``part_motion``) already runs from one
            end of a rail of its length to the other; placed on a rail's seat with the rail's rotation, that joint IS
            the rail's motion axis. Its thumbscrew is the clamp, declared as ``rail_clamp`` (preload and slip force).
  CROSSWISE A rail bolted onto one or more carriers of another rail, turned a quarter turn on the table: an
            intermediate mount that slides with the carrier under it. Its parts carry ``fixed`` joints whose parent is
            the carrier's slide, so posing that carrier moves the cross rail and everything on it.

``bound_axes(doc)`` reads a composed light table back as the rows the rigid-body state table will hold: each bound
slide (axis, origin, travel, value, clamp slip force) and each bolted rail (bolts, preload, slip force, what it is
bolted to).

THE BOLT LAW. Preload from tightening torque, F = T / (K d) (the short-form torque-tension relation, Shigley's
Mechanical Engineering Design, eq. 8-27), with the nut factor K = 0.20 for unlubricated, non-plated steel (Shigley
Table 8-15). It is capped at 90 % of the proof load, the cap ``fabrication.py`` uses. Proof strength from ISO 898-1
(property class 8.8, d <= 16 mm: 580 MPa). Tensile stress area of a metric coarse thread, ISO 898-1:
A_s = pi/4 (d - 0.9382 p)^2. Slip force = mu * preload * bolts * faying faces, with mu the faying material's dry
friction from ``material_physics`` (its coat's, when it is coated: ``black_anodize`` is anodic oxide, 0.60 against
steel).
"""
from __future__ import annotations

import copy
import math

import numpy as np

import fasteners
import material_physics
import optical_bench_parts as obp
from light_table_parts import BENCH_MATERIAL, DOWN, _port
from light_table_scene import Placement, yaw

#: the short-form torque-tension nut factor, unlubricated non-plated steel (Shigley, Table 8-15)
NUT_FACTOR = 0.20
#: ISO 898-1 proof strength, Pa, for d <= 16 mm
PROOF_PA = {"8.8": 580e6, "10.9": 830e6, "12.9": 970e6}
#: the share of proof load a bolt may be tightened to (the cap fabrication.py applies)
PROOF_SHARE = 0.9
#: a rail's bolts are torqued with a hex key; 5 N m is about 40 % of an M6 8.8's proof preload
RAIL_BOLT_TORQUE_NM = 5.0
#: a rail bolt every this many breadboard holes along the rail
RAIL_BOLT_EVERY = 4
#: estimate: a finger-tight knurled thumbscrew (the carrier's lock knob)
THUMBSCREW_TORQUE_NM = 0.4
#: estimate: the carrier's dovetail flank half-angle; the wedge multiplies the screw's force on the flanks
DOVETAIL_HALF_ANGLE_DEG = 45.0
#: the carrier's thumbscrew thread
THUMBSCREW_THREAD = "M6"


def stress_area_m2(thread: str) -> float:
    """ISO 898-1 tensile stress area of a metric coarse thread."""
    if not thread.startswith("M"):
        raise ValueError(f"{thread}: the stress-area formula here is for metric coarse threads")
    d, p = fasteners.spec(thread)
    return math.pi / 4.0 * (d - 0.9382 * p) ** 2


def preload_n(torque_nm: float, thread: str = "M6", bolt_class: str = "8.8") -> float:
    """A bolt's clamp force from its tightening torque, capped at its share of proof load."""
    if not math.isfinite(torque_nm) or torque_nm < 0.0:
        raise ValueError("a tightening torque is finite and not negative")
    d, _ = fasteners.spec(thread)
    return min(torque_nm / (NUT_FACTOR * d), PROOF_SHARE * stress_area_m2(thread) * PROOF_PA[bolt_class])


def faying_friction(material: str) -> float:
    """Dry friction of a faying surface: its coat's when the material is coated, else its substance's."""
    substance, coat = material_physics.PHYSICS[material]
    if coat:
        substance = material_physics.COATS[coat].substance
    return float(material_physics.substance(substance).friction)


def slip_force_n(mu: float, preload: float, bolts: int, faces: int = 1) -> float:
    """The load along the faying surface a friction joint holds before it slips."""
    return float(mu) * float(preload) * int(bolts) * int(faces)


def table_rail(length_m: float = 0.60, *, torque_nm: float = RAIL_BOLT_TORQUE_NM,
               pitch_m: float | None = None, bolt_every: int = RAIL_BOLT_EVERY):
    """A dovetail rail with counterbored M6 socket caps down its centre line at the table's hole pitch."""
    rail = obp.optical_rail(length_m)
    pitch = float(pitch_m) if pitch_m is not None else obp.lab_kit("breadboard_pitch_m6")
    step = pitch * int(bolt_every)
    base = next(p for p in rail.parts if "rail" in p.attributes)
    length = float(base.attributes["rail"]["length_m"])
    count = int(math.floor((length - pitch) / step)) + 1
    if count < 2:
        raise ValueError("a table rail needs at least two bolts inside its length")
    first = -0.5 * (count - 1) * step
    seat_y = float(base.position[1] + base.half_extent_m[1])   # the counterbore floor is the base's top face
    bolts = []
    for k in range(count):
        z = first + k * step
        bolt = fasteners.fastener(f"optical-rail.bolt_{k}", (0.0, seat_y, z), (0.0, 1.0, 0.0), thread="M6",
                                  head="socket", drive="hex-socket", material="blackened_steel",
                                  part_role="rail-bolt")
        _port(bolt, "tap", "structural-mount", (0.0, 0.0, z), DOWN, 0.003, role=f"bolt-{k}")
        bolts.append(bolt)
    mu = faying_friction(BENCH_MATERIAL)
    clamp = preload_n(torque_nm)
    base.attributes["rail_bolting"] = {
        "thread": "M6", "bolt_class": "8.8", "torque_nm": float(torque_nm), "preload_n": clamp,
        "bolts": count, "pitch_m": step, "bolt_z_m": [first + k * step for k in range(count)],
        "faying_material": BENCH_MATERIAL, "mu": mu, "slip_n": slip_force_n(mu, clamp, count),
    }
    rail.parts.extend(bolts)
    return rail


def bound_carrier(rail_length_m: float, station_m: float = 0.0, *,
                  lock_torque_nm: float = THUMBSCREW_TORQUE_NM):
    """The rail carrier for a rail of this length, at ``station_m`` along it, its thumbscrew a friction clamp."""
    carrier = obp.rail_carrier(rail_length_m, station_m)
    body = next(p for p in carrier.parts if p.part_role == "rail-carriage")
    mu = faying_friction(BENCH_MATERIAL)
    clamp = preload_n(lock_torque_nm, THUMBSCREW_THREAD)
    # the screw's force wedges the dovetail: the flanks' total normal force is F / sin(alpha)
    flank_normal = clamp / math.sin(math.radians(DOVETAIL_HALF_ANGLE_DEG))
    body.attributes["rail_clamp"] = {
        "thread": THUMBSCREW_THREAD, "torque_nm": float(lock_torque_nm), "preload_n": clamp,
        "dovetail_half_angle_deg": DOVETAIL_HALF_ANGLE_DEG, "flank_normal_n": flank_normal,
        "faying_material": BENCH_MATERIAL, "mu": mu, "slip_n": mu * flank_normal,
    }
    return carrier


def _rail_length(rail) -> float:
    return float(next(p for p in rail.parts if "rail" in p.attributes).attributes["rail"]["length_m"])


def rail_on_table(name: str, rail, board_placement: Placement, hole: tuple[int, int], *, along: str = "z") -> Placement:
    """Place a table rail on a breadboard so its centre stands on tapped hole ``hole`` and every bolt lands on a hole.

    ``along`` is the table axis the rail runs along ("x" or "z")."""
    if along not in ("x", "z"):
        raise ValueError("a table rail runs along the table's x or z axis")
    board = board_placement.machine
    meta = next(p for p in board.parts if "breadboard" in p.attributes).attributes["breadboard"]
    bolting = next(p for p in rail.parts if "rail_bolting" in p.attributes).attributes["rail_bolting"]
    if abs(bolting["pitch_m"] / meta["pitch_m"] - round(bolting["pitch_m"] / meta["pitch_m"])) > 1e-9:
        raise ValueError(f"{name}: the rail's bolt pitch is not a whole number of the board's hole pitch")
    every = int(round(bolting["pitch_m"] / meta["pitch_m"]))
    count = int(bolting["bolts"])
    offsets = [every * k - every * (count - 1) // 2 for k in range(count)]
    if every * (count - 1) % 2:
        raise ValueError(f"{name}: the rail's bolts straddle its centre hole; use an odd bolt count")
    for k in offsets:          # every bolt lands inside the tapped area (breadboard_hole refuses one outside)
        ix, iz = (hole[0], hole[1] + k) if along == "z" else (hole[0] + k, hole[1])
        obp.breadboard_hole(board, ix, iz)
    local = obp.breadboard_hole(board, *hole)
    origin = np.asarray(board_placement.at_m, float) + board_placement.matrix() @ np.asarray(local, float)
    rotation = board_placement.matrix() @ (np.eye(3) if along == "z" else np.asarray(yaw(math.pi / 2.0), float))
    placed = copy.deepcopy(rail)
    next(p for p in placed.parts if "rail_bolting" in p.attributes).attributes["rail_bolting"]["bolted_to"] = {
        "placement": board_placement.name, "hole": [int(hole[0]), int(hole[1])], "along": along}
    return Placement(name, placed, tuple(origin.tolist()), tuple(map(tuple, rotation.tolist())))


def carrier_on_rail(name: str, carrier, rail_placement: Placement) -> Placement:
    """Seat a carrier on a placed rail: its slide joint becomes the rail's axis, its travel the rail's length."""
    rail = rail_placement.machine
    seat = next(port for part in rail.parts for port in part.ports if port.role == "rail-seat")
    joint = next(p for p in carrier.parts if p.part_role == "rail-carriage").attributes["joint"]
    travel = 0.5 * _rail_length(rail) - 0.5 * obp.lab_kit("carrier_length")
    if not math.isclose(joint["limit_m"][1], max(0.02, travel), rel_tol=0, abs_tol=1e-12):
        raise ValueError(f"{name}: the carrier was made for a rail of another length")
    r = rail_placement.matrix()
    origin = np.asarray(rail_placement.at_m, float) + r @ np.asarray(seat.position, float)
    placed = copy.deepcopy(carrier)
    body = next(p for p in placed.parts if p.part_role == "rail-carriage")
    body.attributes["rail_binding"] = {"rail": rail_placement.name}
    # on a rail that is itself carried (a cross rail), the carrier rides that rail's frame
    base = next(p for p in rail.parts if "rail" in p.attributes)
    if base.attributes.get("joint", {}).get("action") == "carried":
        under = f"{rail_placement.name}/{base.identity}"
        body.attributes["joint"]["parent"] = under
        for part in placed.parts:
            if "joint" not in part.attributes:
                part.attributes["joint"] = {"type": "fixed", "axis": [0.0, 1.0, 0.0], "limit_m": [0.0, 0.0],
                                            "value_m": 0.0, "action": "carried", "parent": under}
    return Placement(name, placed, tuple(origin.tolist()), tuple(map(tuple, r.tolist())))


def rail_on_carriers(name: str, rail, carrier_placements, *, carried_by: str) -> Placement:
    """Bolt a rail crosswise onto carriers of one rail: a quarter turn on the table, its base on their decks.

    ``carried_by`` names the carrier whose slide carries this rail (with two carriers under it, both must
    move together; the first is the carrying one). The rail's parts get ``fixed`` joints under that slide."""
    carriers = {p.name: p for p in carrier_placements}
    if carried_by not in carriers:
        raise ValueError(f"{name}: {carried_by!r} is not one of the carriers it is bolted to")
    decks = []
    for placement in carriers.values():
        deck = next(port for part in placement.machine.parts for port in part.ports if port.role == "deck")
        decks.append(np.asarray(placement.at_m, float) + placement.matrix() @ np.asarray(deck.position, float))
    under = carriers[carried_by]
    origin = np.mean(decks, axis=0)
    rotation = under.matrix() @ np.asarray(yaw(math.pi / 2.0), float)
    placed = copy.deepcopy(rail)
    slide = f"{carried_by}/{next(p for p in under.machine.parts if p.part_role == 'rail-carriage').identity}"
    for part in placed.parts:
        if "joint" not in part.attributes:
            part.attributes["joint"] = {"type": "fixed", "axis": [0.0, 1.0, 0.0], "limit_m": [0.0, 0.0],
                                        "value_m": 0.0, "action": "carried", "parent": slide}
    bolting = next(p for p in placed.parts if "rail_bolting" in p.attributes).attributes["rail_bolting"]
    bolting["bolted_to"] = {"carriers": sorted(carriers), "carried_by": carried_by}
    return Placement(name, placed, tuple(origin.tolist()), tuple(map(tuple, rotation.tolist())))


def mount_on_carrier(name: str, machine, carrier_placement: Placement, rotation=None, *,
                     lift_m: float = 0.0) -> Placement:
    """Stand ``machine`` ``lift_m`` above a placed carrier's deck at the carriage's REST pose, riding its slide.

    The slide's value (the station) moves it, as it moves the carriage: seated at the rest deck, as
    ``rail_on_carriers`` seats a cross rail, so the station is applied once, by the pose.

    Every part without a joint of its own gets a ``fixed`` joint under the carriage, as ``rail_on_carriers`` does
    for a carried rail, so posing the carrier moves the machine with it. (Moved here from the house bench's
    ``studio_room_parts._on_carrier``, written by the session that placed the house rails.)"""
    carriage = next(p for p in carrier_placement.machine.parts if p.part_role == "rail-carriage")
    deck = next(port for port in carriage.ports if port.role == "deck")
    local = np.asarray(deck.position, float)
    at = (np.asarray(carrier_placement.at_m, float) + carrier_placement.matrix() @ local
          + np.array([0.0, float(lift_m), 0.0]))
    placed = copy.deepcopy(machine)
    parent = f"{carrier_placement.name}/{carriage.identity}"
    for part in placed.parts:
        if "joint" not in part.attributes:
            part.attributes["joint"] = {"type": "fixed", "axis": [0.0, 1.0, 0.0], "limit_m": [0.0, 0.0],
                                        "value_m": 0.0, "action": "carried", "parent": parent}
    return Placement(name, placed, tuple(at.tolist()), rotation)


def bound_axes(doc: dict) -> dict:
    """The composed light table's bound motion axes and bolted rails, as the rigid-body state table's joint rows."""
    import part_motion

    nodes = {n["identity"]: n for n in doc["nodes"]}
    joints = {j["name"]: j for j in part_motion.articulation(doc)["joints"]}
    slides = []
    for ident, node in nodes.items():
        binding = node.get("rail_binding")
        if not binding:
            continue
        j = joints[ident]
        # names by the full path (a bench nested in a room is "optics_bench/laser_carrier")
        carrier = ident.rsplit("/", 1)[0]
        scope = carrier.rsplit("/", 1)[0] + "/" if "/" in carrier else ""
        slides.append({"carrier": carrier, "rail": scope + binding["rail"], "joint": ident,
                       "axis": j["axis"], "origin": j["origin"], "lower": j["limit"]["lower"],
                       "upper": j["limit"]["upper"], "value": j["value"], "parent": j["parent"],
                       "clamp_slip_n": node["rail_clamp"]["slip_n"]})
    rails = [{"rail": ident.rsplit("/", 1)[0], **{k: node["rail_bolting"][k] for k in
                                            ("bolts", "preload_n", "mu", "slip_n", "bolted_to")}}
             for ident, node in nodes.items() if node.get("rail_bolting")]
    return {"slides": slides, "rails": rails}
