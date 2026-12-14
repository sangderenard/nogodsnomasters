"""REST chips: a machine's network address answered by a contract, not by code.

A machine's network board carries a REST chip. The chip holds one thing, its contract YAML (its manifest):
the machine's address and, for each endpoint, its method, path, value type and the board pin it drives (a
PUT: the request's value written to that pin, a control's input) or reads (a GET: that pin's value returned,
an indicator or a state). The chip runs nothing itself. One REST server row in nodus holds many manifests and
routes every request to its machine's virtual address and on to the pin; the pin's board and controls act on
it as if a hand had turned the knob.

MANIFEST (YAML)
  rest: 1
  machine: etcher
  address: 10.40.0.21
  port: net                       # the RJ45 it answers on
  endpoints:
    - {method: PUT, path: /controls/temp,  type: f64,  to: controls.temp}
    - {method: PUT, path: /controls/etch,  type: bool, to: controls.etch}
    - {method: GET, path: /indicators/etch_lamp, type: bool, from: indicators.etch_lamp}
    - {method: GET, path: /state, type: record, from: state}
  `to` / `from` name a board pin "chip.pin". Until a machine's controls are on its own boards they land on its
  control surface: controls.<setting> (the setting a knob, button or fader declares) and
  indicators.<column>; then the manifest is rewritten to name the boards' pins, and nothing else changes.

network_board(mesh) is the board behind a machine's RJ45: its PHY (frames in and out: nodus's link rows) and
its REST chip, the manifest as the chip's source. Router is the REST server's behaviour, a PROTOTYPE of the
nodus row: it loads manifests, and resolves (address, method, path, value) to (machine, pin, value), refusing
what no manifest declares.
"""
from __future__ import annotations

import yaml

import netplan
import network
import pcb

#: a control's value type by its role
CONTROL_TYPES = {"knob": "f64", "fader": "f64", "slider": "f64", "button": "bool", "control-button": "bool",
                 "switch": "bool", "toggle": "bool"}
TYPES = ("f64", "i32", "i64", "bool", "record", "path")
SIGNALS = {"f64": pcb.Signal("f64", 1, 1, 50.0, "control"), "i32": pcb.Signal("i32", 1, 1, 50.0, "control"),
           "i64": pcb.Signal("i64", 1, 1, 60.0, "map column"),
           "bool": pcb.Signal("bool", 1, 1, 50.0, "control"), "record": pcb.Signal("f64", 1, 1, 50.0, "state"),
           "path": pcb.Signal("i32", 64, 1, 1.0, "path")}
ROUTE_ORDER = pcb.Signal("i64", 3, 1, 1000.0, "RestRoute work order")


def _nodes(mesh):
    return mesh.build_graph()["nodes"] if hasattr(mesh, "build_graph") else mesh["nodes"]


def endpoints(mesh):
    """Every endpoint a machine's mesh declares: a PUT for each control (its setting or law column), a GET for
    each indicator, a GET of its state record."""
    eps, seen = [], set()
    for n in _nodes(mesh):
        name = n.get("setting") or n.get("law_column")
        role = n.get("control_role") or n.get("part_role")
        if name and role in CONTROL_TYPES and name not in seen:
            seen.add(name)
            positions = n.get("control_positions")
            kind = "i32" if positions else CONTROL_TYPES[role]
            ep = {"method": "PUT", "path": f"/controls/{name}", "type": kind, "to": f"controls.{name}"}
            if positions:
                ep["values"] = [str(p) for p in positions]
            eps.append(ep)
        ind = n.get("indicator")
        if isinstance(ind, dict) and ind.get("column") and ind["column"] not in seen:
            seen.add(ind["column"])
            eps.append({"method": "GET", "path": f"/indicators/{ind['column']}", "type": "bool",
                        "from": f"indicators.{ind['column']}"})
    # a machine that works from files (a board's Gerbers, its drill and placement files) is told where they are:
    # a path on the server's disk, which it fetches
    files = sorted({f for n in _nodes(mesh) for f in (n.get("job_files") or ())})
    if files:
        eps.append({"method": "PUT", "path": "/job", "type": "path", "to": "job", "files": files})
    eps.append({"method": "GET", "path": "/state", "type": "record", "from": "state"})
    return eps


def manifest(mesh, machine, address, port="net", *, services=()):
    """The machine's REST contract as a dict (yaml.safe_dump it for the chip)."""
    return {"rest": 1, "machine": machine, "address": address, "port": port,
            "endpoints": endpoints(mesh) + [dict(endpoint) for endpoint in services]}


def manifest_yaml(mesh, machine, address, port="net"):
    return yaml.safe_dump(manifest(mesh, machine, address, port), sort_keys=False)


def rest_chip(man):
    """The REST chip of a manifest: its pins are its endpoints (a PUT drives an out pin, a GET reads an in pin);
    its source is the manifest itself."""
    pins = []
    for ep in man["endpoints"]:
        name = ep["path"].strip("/").replace("/", ".")
        pins.append(pcb.Pin(name, "out" if ep["method"] == "PUT" else "in", SIGNALS[ep["type"]]))
    return pcb.Chip("rest", "rest", tuple(pins), source=yaml.safe_dump(man, sort_keys=False))


def network_board(man):
    """The board behind a machine's RJ45: the PHY (magnetics and PHY: frames to and from the nodus link rows)
    and the REST chip, a trace from the PHY's frames into the REST chip."""
    frames = pcb.Signal("i32", 1536 // 4, 1, 1000.0, "frame")
    phy = pcb.Chip("phy", "nodus", (pcb.Pin("line", "in", frames), pcb.Pin("rx", "out", frames),
                                   pcb.Pin("route_request", "out", ROUTE_ORDER),
                                   pcb.Pin("route_reply", "in", ROUTE_ORDER)),
                   source="nodus link rows (<id>.bulk.receive / .send)")
    chip = rest_chip(man)
    chip.pins = chip.pins + (pcb.Pin("rx", "in", frames),)
    return pcb.Board("network", [phy, chip], [pcb.Trace("phy.rx", ("rest.rx",))])


class Router:
    """PROTOTYPE of nodus's REST server row: many manifests, one table of routes."""

    def __init__(self, manifests=()):
        self.routes = {}
        self.machines = {}
        for m in manifests:
            self.add(m)

    def add(self, man):
        if man.get("rest") != 1:
            raise ValueError("not a rest: 1 manifest")
        if man["address"] in self.machines:
            raise ValueError(f"{man['address']} is {self.machines[man['address']]}'s already")
        self.machines[man["address"]] = man["machine"]
        for ep in man["endpoints"]:
            if ep["type"] not in TYPES:
                raise ValueError(f"{man['machine']} {ep['path']}: type {ep['type']!r}")
            self.routes[(man["address"], ep["method"], ep["path"])] = (man["machine"], ep)

    def route(self, address, method, path, value=None):
        """(machine, pin, value) the request lands on; KeyError for what no manifest declares."""
        key = (address, method, path)
        if key not in self.routes:
            raise KeyError(f"no {method} {path} at {address}")
        machine, ep = self.routes[key]
        if method == "GET":
            return machine, ep["from"], None
        kind = ep["type"]
        if "values" in ep:
            if str(value) not in ep["values"]:
                raise ValueError(f"{machine} {path}: {value!r} not one of {ep['values']}")
            value = ep["values"].index(str(value))
        elif kind == "bool":                 # "0", "off", "false" are off: a string is not truthy here
            value = str(value).strip().lower() in ("1", "true", "on", "yes")
        elif kind == "f64":
            value = float(value)
        elif kind == "path":
            value = str(value)
            if not value.startswith("/"):
                raise ValueError(f"{machine} {path}: {value!r} is not a path on the server's disk")
        return machine, ep["to"], value


def fabricator_manifests(doc_or_meshes):
    """The fabricator's manifests from its meshes ({placement name: mesh}) and network.FABRICATOR."""
    out = []
    for machine, port, host in network.FABRICATOR:
        mesh = doc_or_meshes[machine]
        installed = next((node["chip_contract"]["manifest"] for node in _nodes(mesh)
                          if node["identity"].endswith(f"{machine}.{port}_rest")
                          and node.get("chip_contract",{}).get("kind") == "rest"),None)
        # A rack placement can assign its own planned address to the same contract.
        out.append({**installed,"address":netplan.address_of(machine)} if installed else
                   manifest(mesh, machine, netplan.address_of(machine), port))
    return out
