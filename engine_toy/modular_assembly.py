"""Modular machines: modules placed in a host, their signal contacts wired,
and the law chain that follows from what is installed.

A MODULE is an ordinary Machine: a field-replaceable unit (a tube, a yoke,
a board) authored with real parts. What makes it a module is what it
declares at its boundary, all of it existing vocabulary:

  structural-mount ports   where it seats on its host (assembly_ports
                           MATE_PAIRS pairs them: a yoke's seat on a
                           tube's neck, a board's standoffs on a chassis)
  signal-contact ports     pins and leads, each carrying one law column
                           in one direction (PartPort.column, .flow)
  law                      on the part that runs it: {"module", "stages",
                           "rows"}, the stages of a SymPy law module
                           (crt_law_kit) and what one row of them is (a
                           beam sample, a phosphor texel)
  controls                 on a part: the law columns its panel knobs set

A PRODUCT is a host plus modules (`light_table_scene.Placement`s, composed
by `light_table_scene.compose`) and the wires between their contacts
(`light_table_scene.Wire`). Nothing here decides what a product is; the
product's author places modules and wires contacts, and this module says
what that assembly is:

  `assembly_report`  what is not connected: an "in" contact with no wire
                     and no normal closure is unfed; a wire between two
                     outs, two ins or two different columns is a pinout
                     fault; a structural mount with no partner is loose
                     (assembly_ports.mate_ports, unchanged)
  `law_chain`        the (law module, stage) pairs of every installed
                     part, in the order the dt system runs them: a stage
                     runs after every stage whose output it reads. A
                     state output (`x_next`) orders its readers only when
                     the column is carried on a wire (a hand-off within
                     the step, as a board's edge-time pulse to the line
                     stage); unwired, it is the previous step's value (a
                     receiver reading the flyback's mode). Within one law
                     module the declared stage order holds
  `law_report`       a column a stage reads that no installed stage
                     writes and no operating point gives: a missing
                     module (a magnetic tube with no yoke)

Swapping a module swaps parts, contacts and laws together; the dt system
is handed the pieces of `law_chain` and nothing else changes.
"""
from __future__ import annotations

import importlib
from dataclasses import dataclass, field

import numpy as np

SIGNAL_CONTACT = "signal-contact"


def ports_of(doc) -> dict:
    """Every port of a composed document, by identity."""
    return {p["identity"]: p for n in doc["nodes"] for p in n.get("ports", ())}


def assembly_report(doc) -> dict:
    """What the assembly leaves unconnected or connects wrongly."""
    from assembly_ports import PartPort, mate_ports

    ports = ports_of(doc)
    wired: dict[str, list] = {}
    faults = []
    for w in doc.get("wires", ()):
        a, b = ports[w["a_port"]], ports[w["b_port"]]
        for p in (a, b):
            wired.setdefault(p["identity"], []).append(w["identity"])
        if a.get("column") or b.get("column"):
            flows = {a.get("flow"), b.get("flow")}
            if a.get("column") != b.get("column") or flows != {"out", "in"}:
                faults.append(f"{w['identity']}: {a['identity']} ({a.get('flow')} "
                              f"{a.get('column')}) to {b['identity']} ({b.get('flow')} "
                              f"{b.get('column')})")
    unfed = [p["identity"] for p in ports.values()
             if p.get("column") and p.get("flow") == "in"
             and p["identity"] not in wired and not p.get("closure")]
    doubly_fed = [p for p, ws in wired.items()
                  if ports[p].get("flow") == "in" and len(ws) > 1]
    mounts = [PartPort(identity=p["identity"], part=p["part"], kind=p["kind"],
                       position=np.asarray(p["position"], float),
                       direction=np.asarray(p["direction"], float),
                       radius_m=float(p["radius_m"]), mating=True, fluid="",
                       joint=p.get("joint", "bolted-flange"))
               for p in ports.values()
               if p["kind"] == "structural-mount" and p.get("mating")
               and p.get("port_role", "").startswith("seat:")]
    loose = [p.identity for p in mate_ports(mounts).open_ports]
    return {"unfed": sorted(unfed), "pinout_faults": faults,
            "doubly_fed": sorted(doubly_fed), "loose_mounts": sorted(loose)}


def _column(symbol) -> str:
    name = str(symbol)
    return name[:-len("_next")] if name.endswith("_next") else name


def installed_laws(doc) -> list:
    """(law module, stage) of every installed part, in document order."""
    out = []
    for n in doc["nodes"]:
        law = n.get("law")
        if law and not law.get("nodus_row"):      # a Nodus row board carries no SymPy stages
            out += [(law["module"], stage) for stage in law["stages"]]
    if len(out) != len(set(out)):
        dup = sorted({s for s in out if out.count(s) > 1})
        raise ValueError(f"{doc.get('identity')}: stages installed twice: {dup}")
    return out


def _stage_io(stages):
    laws = {}
    for module, _stage in stages:
        if module not in laws:
            laws[module] = importlib.import_module(module).stage_laws()
    io = {}
    for module, stage in stages:
        eqs = laws[module][stage]
        io[(module, stage)] = (
            {str(f) for eq in eqs for f in eq.rhs.free_symbols},
            {_column(eq.lhs): str(eq.lhs).endswith("_next") for eq in eqs})
    return io


def law_rows(doc) -> dict:
    """{(law module, stage): rows} for every installed stage."""
    return {(n["law"]["module"], stage): n["law"].get("rows", "sample")
            for n in doc["nodes"] if n.get("law") for stage in n["law"]["stages"]}


def recurrences(doc, rows="sample") -> set:
    """The stages over `rows` that must run one row after another: each that
    keeps state (an `x_next` output), and each earlier stage of the same law
    module, whose outputs that state is computed from within the row. The
    rest can run over many rows at once."""
    stages = [s for s, r in law_rows(doc).items() if r == rows]
    io = _stage_io(stages)
    out = set()
    for module in {m for m, _ in stages}:
        own = [s for s in installed_laws(doc) if s[0] == module and s in io]
        last = max((i for i, s in enumerate(own) if any(io[s][1].values())), default=-1)
        out |= set(own[:last + 1])
    return out


def law_chain(doc) -> tuple:
    """The installed stages in dt order (imports the law modules)."""
    stages = installed_laws(doc)
    ports = ports_of(doc)
    wired = {ports[w["a_port"]].get("column") for w in doc.get("wires", ())} - {None, ""}
    return order_stages(stages, _stage_io(stages), wired, doc.get("identity"))


def order_stages(stages, io, wired, identity=None) -> tuple:
    """`stages` in dt order. A stage is a tuple ending in its stage name; the
    rest of the tuple is its law unit (a law module, or a placement and its
    module), whose declared stage order holds. `io[stage]` is (columns read,
    {column written: is state}); `wired` the columns carried between units
    within the step (see `law_chain`)."""
    after = {s: set() for s in stages}         # s runs after every stage in after[s]
    for w in stages:
        _reads_w, writes = io[w]
        for r in stages:
            if r == w:
                continue
            reads, _ = io[r]
            for column, is_state in writes.items():
                if column in reads and (not is_state or (column in wired and r[:-1] != w[:-1])):
                    after[r].add(w)
    for unit in {s[:-1] for s in stages}:
        own = [s for s in stages if s[:-1] == unit]
        for earlier, later in zip(own, own[1:]):
            after[later].add(earlier)
    order, done = [], set()
    while len(order) < len(stages):
        ready = [s for s in stages if s not in done and after[s] <= done]
        if not ready:
            stuck = [s for s in stages if s not in done]
            raise ValueError(f"{identity}: the stages {stuck} read each "
                             f"other's outputs in a cycle")
        order.append(ready[0])
        done.add(ready[0])
    return tuple(order)


def law_report(doc, parameters) -> list:
    """Columns read by installed stages that nothing installed writes and no
    operating point (`parameters`) gives: each names a missing module."""
    stages = installed_laws(doc)
    io = _stage_io(stages)
    written = {c for _reads, writes in io.values() for c in writes}
    missing = {}
    for stage, (reads, _writes) in io.items():
        for column in reads - written - set(parameters):
            missing.setdefault(column, []).append(stage[1])
    return sorted((column, sorted(by)) for column, by in missing.items())


# ---------------------------------------------------------------------
#  ASSEMBLING A PRODUCT
# ---------------------------------------------------------------------


@dataclass(frozen=True)
class Fit:
    """One module seated on its host: the module's `seat:<bay>` port lands on
    the host's port of the same role (light_table_scene.port_landing)."""
    name: str                 # the placement name: identities become "<name>/<identity>"
    machine: object
    bay: str                  # the seat: port role "seat:<bay>" on both
    host: str                 # the placement it seats on


@dataclass
class AssembledMachine:
    """A product: its composed document is its graph. It answers the same
    questions a Machine does for everything downstream (build_graph)."""
    identity: str
    label: str
    note: str
    document: dict = field(repr=False)

    def build_graph(self) -> dict:
        import copy
        return copy.deepcopy(self.document)


def harness(doc, columns, *, prefix="harness"):
    """The wires of a harness that joins, for each column named, its one
    "out" contact to every "in" contact of the same column."""
    from light_table_scene import Wire

    ports = ports_of(doc)
    wires = []
    for column in columns:
        outs = [p for p in ports.values() if p.get("column") == column and p.get("flow") == "out"]
        ins = [p for p in ports.values() if p.get("column") == column and p.get("flow") == "in"]
        if len(outs) != 1 or not ins:
            raise ValueError(f"harness {column}: {len(outs)} out contacts and {len(ins)} in "
                             "contacts; a harness lead joins one out to its ins")
        for p in ins:
            wires.append(Wire(f"{prefix}.{column}.{p['identity'].split('/')[0]}",
                              outs[0]["identity"], p["identity"], f"signal.{column}",
                              routing="relaxed"))
    return wires


def assemble(identity, label, note, root, fits, columns=()) -> AssembledMachine:
    """Seat every module on its host, compose one document, and run the
    harness for `columns`. `root` is (placement name, machine)."""
    from light_table_scene import Placement, compose, port_landing, route_wire

    placed = {root[0]: (root[1], (0.0, 0.0, 0.0))}
    for fit in fits:
        host, offset = placed[fit.host]
        target = [p for n in host.build_graph()["nodes"] for p in n.get("ports", ())
                  if p.get("port_role") == f"seat:{fit.bay}"]
        if len(target) != 1:
            raise ValueError(f"{fit.host} has {len(target)} seats for {fit.bay!r}")
        at = [float(v) + float(o) for v, o in zip(target[0]["position"], offset)]
        placed[fit.name] = (fit.machine, port_landing(fit.machine, f"seat:{fit.bay}", at))
    import automation
    with automation.suspended():          # the product is fitted whole, its inserts' controls with its host's
        doc = compose([Placement(name, machine, at) for name, (machine, at) in placed.items()])
    doc.update(identity=f"{identity}/machine", label=label)
    ports = ports_of(doc)
    for wire in harness(doc, columns):
        route_wire(doc, ports, wire)
    return automation.fit(AssembledMachine(identity, label, note, doc))


def controls_of(machines) -> tuple:
    """The panel controls the modules declare, in module order."""
    out = []
    for machine in machines:
        for part in machine.parts:
            out += [c for c in part.attributes.get("controls", ()) if c not in out]
    return tuple(out)
