"""A light-table experiment: placed parts, the wires between their ports, and
the drive circuit stepped by the dt system.

Each part is an ordinary machine graph authored in its own frame (Y up,
optical axis +Z, standing on Y = 0). A `Placement` puts it on the table by a
rotation about the part's origin and a translation (a part turned on the
table about Y still stands on its contact face); the composed document is
one graph whose nodes keep their
part's identity under the placement's name, so engine_mesh draws the whole
table at once and every declaration (ports, emitters, optics, apertures,
context spheres) is carried into the table frame.

Wires are graph edges from one port to another. The original table route
lies along the tabletop; the relaxed route sags between the contact directions
and refuses an unsupported floor crossing. Each segment is a tube. A wire names the circuit it
belongs to and its conductor; the drive circuit is built from those wires
and the parts' declared ratings and is stepped by the dt system
(`GraphBuilder.round` + `MetaLoopRunner.run_round`, the `dt_benchmark`
cascade). Its solved diode current is the emitter's gain.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass

import numpy as np

from light_table_parts import KIT, kit

#: attribute keys holding a point in the part frame
_POINT_KEYS = ("fixture_centre_m", "face_center_m", "vertex_m", "flat_m", "image_point_m",
               "centre_m", "center_m")
#: attribute keys holding several points
_POINTS_KEYS = ("vertices_m",)
#: attribute keys holding a direction in the part frame
_VECTOR_KEYS = ("direction", "axis", "annulus_axis", "drum_axis", "optical_axis", "face_normal",
                "tangent", "joint_axis")


@dataclass(frozen=True)
class Placement:
    name: str
    machine: object
    at_m: tuple[float, float, float]
    #: the part's rotation about its own origin (3 x 3, part frame -> table frame)
    rotation: tuple | None = None

    def matrix(self) -> np.ndarray:
        r = np.eye(3) if self.rotation is None else np.asarray(self.rotation, np.float64)
        if not (np.allclose(r.T @ r, np.eye(3), atol=1e-12) and np.linalg.det(r) > 0.0):
            raise ValueError(f"placement {self.name}: the rotation is not a proper rotation")
        return r


def yaw(radians: float) -> tuple:
    """A turn about +Y (the table's up) by `radians`, +Z toward +X."""
    c, s = math.cos(radians), math.sin(radians)
    return ((c, 0.0, s), (0.0, 1.0, 0.0), (-s, 0.0, c))


def port_landing(machine, port_role: str, target_m, rotation=None) -> tuple[float, float, float]:
    """The placement that lands `machine`'s port of that role on `target_m`
    (a point in the table frame), the part turned by `rotation`: where a part
    goes follows from what it must meet on the table."""
    ports = [p for n in machine.build_graph()["nodes"] for p in n.get("ports", ())
             if p["port_role"] == port_role]
    if len(ports) != 1:
        raise ValueError(f"{machine.identity} has {len(ports)} ports of role {port_role!r}")
    r = np.eye(3) if rotation is None else np.asarray(rotation, np.float64)
    q = r @ np.asarray(ports[0]["position"], np.float64)
    return tuple(float(t) - float(v) for t, v in zip(target_m, q))


def placed_point(doc, identity: str, key: str):
    """A point attribute of a placed node, in the table frame."""
    node = next(n for n in doc["nodes"] if n["identity"] == identity)
    return list(node[key])


def _placed(value, rotation, offset):
    """Every declared point and direction of a node's attributes, carried by
    the placement: points rotated about the part origin and moved, directions
    rotated."""
    point = lambda v: (rotation @ np.asarray(v, np.float64) + offset).tolist()
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            vec = isinstance(v, (list, tuple)) and len(v) == 3 and all(
                isinstance(x, (int, float)) for x in v)
            if k in _POINT_KEYS and vec:
                out[k] = point(v)
            elif k in _VECTOR_KEYS and vec:
                out[k] = (rotation @ np.asarray(v, np.float64)).tolist()
            elif k in _POINTS_KEYS:
                out[k] = [point(q) for q in v]
            else:
                out[k] = _placed(v, rotation, offset)
        return out
    if isinstance(value, list):
        return [_placed(v, rotation, offset) for v in value]
    return value


def compose(placements, wires=()) -> dict:
    """One graph for the whole table, in the table frame."""
    nodes, edges, ports = [], [], {}
    for pl in placements:
        g = pl.machine.build_graph()
        off = np.asarray(pl.at_m, np.float64)
        rot = pl.matrix()
        turned = not np.allclose(rot, np.eye(3))
        rename = {n["identity"]: f"{pl.name}/{n['identity']}" for n in g["nodes"]}
        for n in g["nodes"]:
            ports_in = n.pop("ports", None)
            n = _placed(copy.deepcopy(n), rot, off)
            n["identity"] = rename[n["identity"]]
            n["reference_position"] = (rot @ np.asarray(n["reference_position"], np.float64)
                                       + off).tolist()
            if turned and n.get("shape") is None and n.get("drawn_by") is None:
                # a box: its half extents now run along the turned axes
                axes = np.asarray(n.get("box_axes", np.eye(3)), np.float64)
                n["box_axes"] = (axes @ rot.T).tolist()
            if ports_in is not None:
                n["ports"] = []
                for p in ports_in:
                    p = dict(p)
                    p["identity"] = f"{pl.name}/{p['identity']}"
                    p["part"] = n["identity"]
                    p["position"] = (rot @ np.asarray(p["position"], np.float64) + off).tolist()
                    p["direction"] = (rot @ np.asarray(p["direction"], np.float64)).tolist()
                    if p.get("joint_axis") is not None:
                        p["joint_axis"] = (rot @ np.asarray(p["joint_axis"], np.float64)).tolist()
                    ports[p["identity"]] = p
                    n["ports"].append(p)
            n["placement"] = pl.name
            nodes.append(n)
        for e in g["edges"]:
            e = copy.deepcopy(e)
            e["identity"] = f"{pl.name}/{e['identity']}"
            e["a"], e["b"] = rename[e["a"]], rename[e["b"]]
            edges.append(e)
    doc = {"schema": "engine-toy-drivetrain-graph-v1", "identity": "light-table", "machine": True,
           "label": "light table", "nodes": nodes, "edges": edges, "work_edges": [],
           "actions": [], "interaction_poses": [], "wires": []}
    for w in wires:
        route_wire(doc, ports, w)
    return doc


@dataclass(frozen=True)
class Wire:
    identity: str
    a_port: str               # "<placement>/<port identity>"
    b_port: str
    circuit: str
    awg: int = KIT["hookup_wire_awg"][0]
    lay_y_m: float = 0.002    # the height it lies along the table at
    routing: str = "table"     # table | relaxed
    slack_fraction: float = 0.12


def route_wire(doc, ports, wire: Wire) -> None:
    """Connect ports with visible graph edges and measured copper length."""
    from dc_power import AWG_MM2
    a, b = ports[wire.a_port], ports[wire.b_port]
    pa, pb = np.asarray(a["position"], float), np.asarray(b["position"], float)
    da, db = np.asarray(a["direction"], float), np.asarray(b["direction"], float)
    lead = 0.01
    qa, qb = pa + lead * da, pb + lead * db
    if wire.routing == "table":
        points = [pa, qa, np.array([qa[0], wire.lay_y_m, qa[2]]),
                  np.array([qb[0], wire.lay_y_m, qb[2]]), qb, pb]
    elif wire.routing == "relaxed":
        from light_table_cabling import relaxed_cable_route
        centre = relaxed_cable_route(qa, qb, slack_fraction=wire.slack_fraction,
                                     floor_y=wire.lay_y_m)
        points = [pa, *[np.asarray(p) for p in centre], pb]
    else:
        raise ValueError(f"{wire.identity}: unknown cable routing {wire.routing!r}")
    core_r = math.sqrt(AWG_MM2[wire.awg] * 1e-6 / math.pi)
    radius = core_r + 0.6e-3                 # insulation over the core (estimate)
    names = []
    for k, p in enumerate(points):
        ident = f"wire/{wire.identity}/{k}"
        doc["nodes"].append({"identity": ident, "kind": "electrical-junction",
                             "reference_position": p.tolist(), "body_half_extent_m": [radius] * 3,
                             "mass_kg": 0.0, "mass_in_total": False, "material": "pvc-insulation",
                             "in_view": False, "render_primitive": False})
        names.append(ident)
    length = 0.0
    for k in range(len(names) - 1):
        seg = float(np.linalg.norm(points[k + 1] - points[k]))
        if seg < 1e-9:
            continue
        length += seg
        doc["edges"].append({"identity": f"wire/{wire.identity}/seg{k}", "a": names[k],
                             "b": names[k + 1], "constraint": "flexible-cable", "radius": radius,
                             "circuit_identity": wire.circuit, "material": "pvc-insulation",
                             "in_view": True, "transport_domain": "electrical",
                             "awg": wire.awg})
    doc["wires"].append({"identity": wire.identity, "a_port": wire.a_port, "b_port": wire.b_port,
                         "circuit": wire.circuit, "awg": wire.awg, "length_m": length,
                         "routing": wire.routing})


# ---------------------------------------------------------------------
#  THE DRIVE CIRCUIT
# ---------------------------------------------------------------------
def drive_circuit(doc, circuit: str):
    """Supply -> + wire -> module (load with its decoupling capacitor) ->
    - wire -> supply return, from the wires the table declares."""
    from circuit_graph import Branch, CircuitGraph
    from dc_power import Conductor
    wires = {w["identity"]: w for w in doc["wires"] if w["circuit"] == circuit}
    pos = next(w for w in wires.values() if "positive" in w["a_port"])
    neg = next(w for w in wires.values() if "negative" in w["a_port"])

    def r(w):
        return Conductor(identity=w["identity"], awg=w["awg"], length_m=w["length_m"],
                         both_directions=False).resistance_ohm

    v = kit("cps_supply_v")
    i_op = kit("cps_supply_current_a")
    # The incidence is DEC d0: a branch's voltage is phi(head) - phi(tail) and
    # its current G * v. The module's branches run head = module_pos, so their
    # voltage and current read as the module's forward drive.
    branches = (
        Branch("supply_source", "supply", "jack_pos", "resistor", 0.01),   # estimate: output resistance
        Branch("wire_pos", "jack_pos", "module_pos", "resistor", r(pos)),
        Branch("module_load", "module_neg", "module_pos", "resistor", v / i_op),
        Branch("module_decoupling", "module_neg", "module_pos", "capacitor", 10e-6),  # estimate
        Branch("wire_neg", "module_neg", "gnd", "resistor", r(neg)),
    )
    return CircuitGraph(circuit, branches, ports=("supply", "gnd"), label="laser drive")


def laser_gain(current_a: float) -> float:
    """Optical power over nominal: zero below the lasing threshold, linear to
    the nominal operating current (estimates in KIT)."""
    i_op = kit("cps_supply_current_a")
    i_th = kit("cps_threshold_fraction") * i_op
    return max(0.0, (float(current_a) - i_th) / (i_op - i_th))


def run_drive(doc, circuit: str, *, seconds: float, switch_on_s: float = 0.0,
              dt: float = 2e-6, stops=()):
    """Step the drive circuit through the dt system to `seconds`.

    `stops`: times at which a round must end (an exposure's time samples), so the
    state there is the dt system's own, not an interpolation between rounds.
    Returns the engine and a per-round log of (t, module current, gain)."""
    import graph_physics  # noqa: F401  (puts turing on sys.path)
    from circuit_graph import CircuitEngine
    from src.common.dt_system.dt_controller import STController, Targets
    from src.common.dt_system.dt_graph import GraphBuilder, MetaLoopRunner
    from src.common.dt_system.engine_api import EngineRegistration
    from src.common.dt_system.state_table import StateTable

    supply = next(n for n in doc["nodes"] if "supply_volts" in n)["supply_volts"]
    engine = CircuitEngine(drive_circuit(doc, circuit), reference="gnd",
                           driven={"supply": lambda t: supply if t >= switch_on_s else 0.0})
    ctrl = STController(dt_min=1e-9)
    targets = Targets(cfl=1.0, div_max=1.0, mass_max=1.0)
    gb = GraphBuilder(ctrl=ctrl, targets=targets, dx=0.1)
    table = StateTable()
    # The circuit's identities are the scene bodies it runs through: the
    # supply, the wire junctions and the part whose contacts it lands on.
    wired = {w["identity"] for w in doc["wires"] if w["circuit"] == circuit}
    landed = {p.split("/", 1)[0] for w in doc["wires"] if w["circuit"] == circuit
              for p in (w["a_port"], w["b_port"])}
    members = [n for n in doc["nodes"]
               if (n["identity"].startswith("wire/") and n["identity"].split("/")[1] in wired)
               or (n.get("placement") in landed and any(
                   p.get("kind") == "electrical-contact" for p in n.get("ports", ())))]
    engine.register(table, lambda n: {"pos": tuple(float(v) for v in n["reference_position"]),
                                      "mass": float(n.get("mass_kg", 0.0))},
                    members, group_label=circuit)
    regs = [EngineRegistration(name=circuit, engine=engine, targets=targets, dx=0.1,
                               localize=True)]
    runner = MetaLoopRunner(state_table=table)
    log = []
    stops = sorted(float(t) for t in stops)
    if stops and not (0.0 < stops[0] and stops[-1] <= seconds):
        raise ValueError("drive stops lie in (0, seconds]")
    while engine.world_time < seconds - 1e-15:
        ahead = [t for t in stops if t > engine.world_time + 1e-15]
        until = min(seconds, ahead[0]) if ahead else seconds
        node = gb.round(dt=min(dt, until - engine.world_time), engines=regs, state_table=table)
        runner.run_round(node, state_table=table)
        i = engine.state["module_load"][1]
        log.append((engine.world_time, i, laser_gain(i)))
    return engine, log


def sync_emitters(doc, circuit: str, gain: float) -> None:
    """Write the circuit's gain onto every emitter the circuit drives: the
    driven emitters of the placements its wires land on."""
    landed = {p.split("/", 1)[0] for w in doc["wires"] if w["circuit"] == circuit
              for p in (w["a_port"], w["b_port"])}
    for n in doc["nodes"]:
        e = n.get("emitter")
        if e and e.get("electrical") == "drive" and n.get("placement") in landed:
            e["gain"] = float(gain)
            e["circuit"] = circuit
