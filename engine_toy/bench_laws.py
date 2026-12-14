"""A bench's laws: the laws of every instrument on it, each placement with
its own columns, joined by the bench's cables. One composition for any
bench of machines that carry their laws (modular_assembly's vocabulary: a
part's `law` = {"module", "stages", "rows"}).

  columns   each instrument's columns are its own: column `c` of the
            instrument placed as `p` is `p__c`. `dt` is the bench's.
  cables    a cable from an output socket to an input socket carries the
            output's column to the input: the reading instrument's input
            column is replaced by the writer's output column, in its laws
            (and is carried within the step, so the reader runs after the
            writer). A socket names its column (`carries`); a cable whose
            ends carry no law column of their instruments (a ground, the
            10 MHz reference no law models yet) joins nothing and is
            reported as `unmodelled`. A cable into an input that reads it
            frames late (its socket's `delay_frames`, a tape monitor's
            return) joins machines only in the frame runtimes, which
            deliver its packet that many frames late; here it is listed
            with its delay and its reader keeps its own column, so it may
            close a loop of machines. An unpatched input whose socket
            names a `closure` (a switched jack normalled to another input)
            reads that input's column, cabled or not.
  law ports a part's `law_ports` [{name, carries, flow[, delay_frames]}] are
            its law's wires on an electrical cable (MachineSim's routed
            Machine cable, light_table_cabling): the cable joins the two
            parts its conductors end on, and each pair of their law ports
            of one name is a cable from the `out` port's column to the
            `in` port's (as a socket's). An instrument's mains inlet and the
            strip outlet it is plugged into trade its load's admittance and
            its inlet volts this way (mains_inlet_law, power_strip_law).
  order     modular_assembly.order_stages over the placed stages: an
            instrument's own wires and every cable are carried columns.
  defaults  each instrument kind's operating point (`KIND_PARAMETERS`), each
            installed law module's own (`PARAMS`) under it, and a law's
            declared `parameters` over both.

`bench_laws` returns {"stages": [(placement, module, stage)], "laws":
{stage: [Eq]}, "rows": {stage: "sample" | "texel"}, "parameters": {column: value}, "cables": [...],
"unmodelled": [...], "missing": [...]}: every column a stage reads that no
stage writes and no parameter gives (a missing instrument).
"""
from __future__ import annotations

import importlib

import sympy as sp

import law_prefix  # noqa: F401  (insert law modules: <module>__<prefix>)
import modular_assembly as modular

#: columns every instrument shares: the bench's step
SHARED = frozenset({"dt"})

#: each instrument kind's operating point, in its own column names
KIND_PARAMETERS = {
    "crt-oscilloscope": lambda: dict(importlib.import_module("crt_scope_panel").PARAMS),
    "raster-source": lambda: dict(importlib.import_module("crt_raster_source").PARAMS),
    "tone-generator": lambda: dict(importlib.import_module("crt_tone_source").params()),
    "ab-switch": lambda: dict(importlib.import_module("crt_ab_switch").PARAMS),
    "stereo-sampler": lambda: dict(importlib.import_module("crt_sampler").PARAMS),
    "speaker-cabinet": lambda: dict(importlib.import_module("crt_speaker").PARAMS),
    "av-receiver": lambda: dict(importlib.import_module("crt_amplifier").PARAMS),
    "vu-meter": lambda: dict(importlib.import_module("vu_meter_law").PARAMS),
    "power-strip": lambda: {**importlib.import_module("power_strip_law").PARAMS,
                            **importlib.import_module("ground_law").PARAMS},
    "rack-cabinet": lambda: dict(importlib.import_module("rack_cabinet").PARAMS),
    "automator": lambda: dict(importlib.import_module("automator_law").PARAMS),
    "master-clock": lambda: dict(importlib.import_module("clock_law").PARAMS),
    "midi-interface": lambda: dict(importlib.import_module("midi_law").PARAMS),
    "step-sequencer": lambda: dict(importlib.import_module("sequencer_law").PARAMS),
    "arpeggiator": lambda: dict(importlib.import_module("arp_law").PARAMS),
    "cassette-fourtrack": lambda: dict(importlib.import_module("fourtrack_law").PARAMS),
    "tape-mixer": lambda: dict(importlib.import_module("tape_mixer_law").PARAMS),
    "strip-chart": lambda: dict(importlib.import_module("plotter_law").PARAMS),
    "envelope-unit": lambda: dict(importlib.import_module("envelope_law").PARAMS),
    "transfer-switch": lambda: dict(importlib.import_module("power_chain_law").PARAMS),
    "modular-voice": lambda: dict(importlib.import_module("voice_law").PARAMS),
    "modular-lfo": lambda: dict(importlib.import_module("lfo_law").PARAMS),
    "modular-quantizer": lambda: dict(importlib.import_module("quantizer_law").PARAMS),
    "modular-panner": lambda: dict(importlib.import_module("panner_law").PARAMS),
    "beat-pattern": lambda: dict(importlib.import_module("beat_law").PARAMS),
    # assembled machines: their chips' own PARAMS (each law node's module) are their operating point
    "triple-oscillator": dict,
    "matrix-mixer": dict,
    "fft-analyser": dict,
    # machines whose work is a Nodus row: their parameters travel with the row (bench_laws' nodus_rows)
    "sync-distributor": dict,
    "sync-distributor-rack": dict,
    "band-split": dict,
    "fir-split": dict,
    "band-combine": dict,
    "fft-split": dict,
    "fft-combine": dict,
}


def column(placement, name):
    return name if name in SHARED or not placement else f"{placement}__{name}"


def _kind(identity):
    return identity.rsplit("/", 1)[-1].split(".")[0]


def instances(graph) -> dict:
    """{placement: kind} of the instruments on a bench (each front panel, or
    a body that declares itself an instrument's: a rack's power strip)."""
    return {(n.get("placement") or ""): _kind(n["identity"])
            for n in graph["nodes"] if n.get("hull") == "front-panel" or n.get("instrument")}


def law_ports(graph) -> dict:
    """{socket id: {part, name, carries, flow[, delay_frames]}} for every
    part's law ports; a law port's socket id is "<part>#<name>"."""
    return {f"{n['identity']}#{p['name']}": {"part": n["identity"], **p}
            for n in graph["nodes"] for p in n.get("law_ports", ())}


def law_port_cables(graph) -> list:
    """[(cable name, out socket id, in socket id)]: the law wires each
    electrical cable carries between the law ports of the two parts its
    conductors end on."""
    ports = {p["identity"]: p for n in graph["nodes"] for p in n.get("ports", ())}
    by_part = {}
    for ident, lp in law_ports(graph).items():
        by_part.setdefault(lp["part"], {})[lp["name"]] = (ident, lp)
    found, seen = [], set()
    cables = [e for e in graph["edges"] if e.get("transport_domain") == "electrical" and e.get("conductors")]
    nodes = {n["identity"]: n for n in graph["nodes"]}

    def couplers_of(e):
        out = []
        for end in (e["a"], e["b"]):
            out += sorted({ports[q["connected_to"]]["part"] for q in nodes.get(end, {}).get("ports", ())
                           if q.get("connected_to") in ports})
        return out

    ends_of = {id(e): couplers_of(e) for e in cables}
    at_jack = {}
    for e in cables:
        for c in ends_of[id(e)]:
            at_jack.setdefault(c, []).append(e)

    def through(c, came):
        """Past any feed-through couplers (a patch panel's): the jack the
        signal finally reaches from jack `c`, arriving on cable `came`."""
        for _ in range(8):
            twin = (nodes.get(c) or {}).get("feeds_through")
            if not twin:
                return c
            twin_id = c.rsplit(".", 1)[0] + "." + twin
            onward = [e for e in at_jack.get(twin_id, ()) if e is not came]
            if not onward:
                return None
            came = onward[0]
            c = next((x for x in ends_of[id(came)] if x != twin_id), None)
        return c

    for e in cables:
        ends = [through(c, e) for c in ends_of[id(e)]]
        ends = [c for c in ends if c in by_part]
        if len(ends) != 2 or frozenset(ends) in seen:
            continue
        seen.add(frozenset(ends))
        a, b = (by_part[c] for c in ends)
        for name in sorted(set(a) & set(b)):
            (ia, pa), (ib, pb) = a[name], b[name]
            if {pa["flow"], pb["flow"]} != {"in", "out"}:
                raise ValueError(f"{e['identity']}: law port {name} joins two {pa['flow']} ports")
            out, into = (ia, ib) if pa["flow"] == "out" else (ib, ia)
            found.append((e["identity"].split("/")[0], out, into))
    return found


def _placement(identity, placements):
    head = identity.split("/", 1)[0] if "/" in identity else ""
    return head if head in placements else ""


def _rename(eq, placement, binding):
    names = {sym: sp.Symbol(binding.get(column(placement, str(sym)), column(placement, str(sym))), real=True)
             for sym in eq.free_symbols}
    lhs = sp.Symbol(column(placement, str(eq.lhs)), real=True)
    return sp.Eq(lhs, eq.rhs.xreplace(names), evaluate=False)


def bench_laws(machine) -> dict:
    graph = machine.build_graph()
    placed = instances(graph)
    laws_by_module = {}
    placed_stages, rows, nodus_rows = [], {}, []
    for n in graph["nodes"]:
        law = n.get("law")
        if not law:
            continue
        placement = _placement(n["identity"], placed)
        if law.get("nodus_row"):
            nodus_rows.append({"placement": placement, "part": n["identity"], **law["nodus_row"],
                               "parameters": dict(law.get("parameters") or {})})
            # The MIDI board also has a distinct analogue output stage.
            if not law.get("python_chip"):
                continue
        module = law["module"]
        if module not in laws_by_module:
            laws_by_module[module] = importlib.import_module(module).stage_laws()
        placed_stages += [(placement, module, stage) for stage in law["stages"]]
        rows.update({(placement, module, stage): law.get("rows", "sample") for stage in law["stages"]})
    if len(placed_stages) != len(set(placed_stages)):
        raise ValueError(f"{graph['identity']}: a stage installed twice in one placement")
    raw = {key: laws_by_module[key[1]][key[2]] for key in placed_stages}
    written = {key: {modular._column(eq.lhs) for eq in eqs} for key, eqs in raw.items()}
    read = {key: {str(f) for eq in eqs for f in eq.rhs.free_symbols} for key, eqs in raw.items()}

    parts = {n["identity"]: n for n in graph["nodes"]}
    ports = modular.ports_of(graph)
    binding, cables, unmodelled = {}, [], []
    lports = law_ports(graph)
    joins = []
    # a cable onto a patch panel's feed-through coupler joins the cable on its
    # twin: the two make one run from jack to jack
    linked = [e for e in graph["edges"] if e.get("connects")]
    at_coupler = {}
    def end_part(p):
        """A cable end: a port's part, or a part named directly (a multi-way connector, its wires its law ports)."""
        return ports[p]["part"] if p in ports else p

    for e in linked:
        for p in e["connects"]:
            if p in ports and parts[ports[p]["part"]].get("feeds_through"):
                at_coupler[ports[p]["part"]] = e
    done = set()
    for e in linked:
        if id(e) in done:
            continue
        done.add(id(e))
        ends = [end_part(p) for p in e["connects"]]
        if all(parts.get(c, {}).get("law_ports") for c in ends):
            # a multi-way cable (a LINK, say): each wire both ends name joins the out end to the in end
            (ca, cb) = ends
            wa = {w["name"]: w for w in parts[ca]["law_ports"]}
            wb = {w["name"]: w for w in parts[cb]["law_ports"]}
            for w in sorted(set(wa) & set(wb)):
                if {wa[w]["flow"], wb[w]["flow"]} != {"in", "out"}:
                    raise ValueError(f"{e['identity']}: wire {w} joins two {wa[w]['flow']} ends")
                (oc, ow), (ic, iw) = sorted(((ca, wa[w]), (cb, wb[w])), key=lambda t: t[1]["flow"] != "out")
                joins.append((f"{e['identity'].split('/')[0]}.{w}", f"{oc}#{w}",
                              {"identity": f"{oc}#{w}", "connector_flow": "out", "carries": ow["carries"]},
                              f"{ic}#{w}", {"identity": f"{ic}#{w}", "connector_flow": "in", "carries": iw["carries"],
                                            **({"delay_frames": iw["delay_frames"]} if iw.get("delay_frames") else {})}))
            continue
        for k, c in enumerate(ends):
            for _ in range(8):
                twin = parts[c].get("feeds_through")
                if not twin:
                    break
                onward = at_coupler.get(c.rsplit(".", 1)[0] + "." + twin)
                if onward is None or id(onward) in done:
                    break
                done.add(id(onward))
                c = next(ports[p]["part"] for p in onward["connects"]
                         if ports[p]["part"] != c.rsplit(".", 1)[0] + "." + twin)
            ends[k] = c
        nodes_ = [parts[c] for c in ends]
        out, into = sorted(nodes_, key=lambda n: n.get("connector_flow") != "out")
        joins.append((e["identity"].split("/")[0].removesuffix("_rear"), out["identity"], out,
                      into["identity"], into))
    for name, out, into in law_port_cables(graph):
        a, b = lports[out], lports[into]
        joins.append((name, a["part"], {"identity": a["part"], "connector_flow": "out", "carries": a["carries"]},
                      b["part"], {"identity": b["part"], "connector_flow": "in", "carries": b["carries"],
                                  **({"delay_frames": b["delay_frames"]} if b.get("delay_frames") else {})}))
    # a DB-25 breakout (cable_factory.db25_breakout): each tail joins the jack its BNC plug is in to the
    # override port's pin it is wired to, the column that pin drives (cv_override `pin_columns`)
    for n in graph["nodes"]:
        sch = n.get("harness_schema")
        if not sch:
            continue
        trunk = next((c for c in sch["cables"] if c["ends"][0]["kind"] == "db25-plug"), None)
        port = parts.get(trunk["ends"][0]["port"]) if trunk else None
        if not port or not port.get("pin_columns"):
            continue
        for c in sch["cables"]:
            col = port["pin_columns"].get(str(c.get("pin")))
            jack = parts.get(c["ends"][1]["port"]) if col else None
            if jack is not None:
                joins.append((c["name"], jack["identity"], jack, port["identity"],
                              {"identity": port["identity"], "connector_flow": "in", "carries": col}))
    for name, _o, out, _i, into in joins:
        po, pi = _placement(out["identity"], placed), _placement(into["identity"], placed)
        co, ci = out.get("carries"), into.get("carries")
        writes_co = any(co in written[k] for k in placed_stages if k[0] == po)
        reads_ci = any(ci in read[k] for k in placed_stages if k[0] == pi)
        if out.get("connector_flow") == "out" and into.get("connector_flow") == "in" and writes_co and reads_ci:
            if into.get("delay_frames"):
                cables.append({"cable": name, "from": column(po, co), "to": column(pi, ci),
                               "delay_frames": int(into["delay_frames"])})
                continue
            binding[column(pi, ci)] = column(po, co)
            cables.append({"cable": name, "from": column(po, co), "to": column(pi, ci)})
        else:
            unmodelled.append({"cable": name, "from": out["identity"], "to": into["identity"],
                               "carries": [co, ci]})

    # an unpatched input with a closure reads the column it is normalled to
    # (and that one's cable, if it has one)
    for n in graph["nodes"]:
        if n.get("closure") and n.get("connector_flow") == "in":
            p = _placement(n["identity"], placed)
            own = column(p, n["carries"])
            if own not in binding:
                to = column(p, n["closure"])
                binding[own] = binding.get(to, to)
                cables.append({"cable": f"{n['identity']}:closure", "from": binding[own], "to": own,
                               "closure": True})
    # a board's traces: a chip's column read from another chip's column on the
    # same machine (the triple oscillator's matrix inputs from its cells' outputs)
    for n in graph["nodes"]:
        traces = (n.get("law") or {}).get("traces")
        if traces:
            p = _placement(n["identity"], placed)
            for reads, from_ in traces.items():
                binding.setdefault(column(p, reads), column(p, from_))
                cables.append({"cable": f"{n['identity']}:trace", "from": column(p, from_),
                               "to": column(p, reads), "trace": True})
    laws = {key: [_rename(eq, key[0], binding) for eq in eqs] for key, eqs in raw.items()}
    io = {key: ({str(f) for eq in eqs for f in eq.rhs.free_symbols},
                {modular._column(eq.lhs): str(eq.lhs).endswith("_next") for eq in eqs})
          for key, eqs in laws.items()}
    wired = set(binding.values())
    for w in graph.get("wires", ()):
        a = ports.get(w["a_port"], {})
        if a.get("column"):
            wired.add(column(_placement(a["part"], placed), a["column"]))
    order = modular.order_stages(placed_stages, io, wired, graph["identity"])

    parameters = {}
    for placement, kind in placed.items():
        defaults = KIND_PARAMETERS.get(kind)
        if defaults is None:
            continue
        for name, value in defaults().items():
            parameters[column(placement, name)] = value
    for n in graph["nodes"]:
        law = n.get("law")
        if not law:
            continue
        placement = _placement(n["identity"], placed)
        if law.get("nodus_row") and not law.get("python_chip"):
            continue                       # its parameters travel with its row (nodus_rows)
        for name, value in getattr(importlib.import_module(law["module"]), "PARAMS", {}).items():
            parameters.setdefault(column(placement, name), value)
        for name, value in law.get("parameters", {}).items():
            parameters[column(placement, name)] = value
    writes_all = {c for _r, w in io.values() for c in w}
    missing = sorted({c for r, _w in io.values() for c in r} - writes_all - set(parameters) - set(SHARED))
    return {"identity": graph["identity"], "instances": placed, "stages": list(order),
            "laws": {key: laws[key] for key in order}, "rows": {key: rows[key] for key in order},
            "parameters": parameters,
            "cables": cables, "unmodelled": unmodelled, "missing": missing, "nodus_rows": nodus_rows}
