"""A bench's runtime package: what a page (or any host) needs to run the
laws of every instrument on a bench, each kind compiled once.

`bench_package(machine)` describes, from the bench's graph and its laws
(bench_laws), with no compiled code:

  instances  {placement: kind}
  steps      every placed stage in dt order: {placement, module, stage, key,
             run, canvas}. `canvas` is the canvas the stage runs on: its
             module's CANVAS ("power" for the rack's power laws), else
             "bench", the signal canvas. `key` names the compiled stage ("module.stage"), shared
             by every placement of one kind. `run` says how a host runs it:
               sample  one row a sample, in order (it keeps state, or what
                       it writes reaches a socket or a sample step);
               frame   once a frame over all its samples (a batch core): the
                       rest of the sample stages, which only feed the draw;
               texel   the screen's laws, run by the draw (see `screens`).
  columns    {placement: {column: value}}: each instrument's law
             parameters, its own column names; `dt` is shared.
  sockets    {socket part id: {placement, column, flow[, closure]}}: a
             cable from an output socket to an input socket carries the
             output's column into the input's (bench_laws' rule, applied
             by the host to whatever cables the page holds). `column` is
             null where the socket carries no law column of its instrument
             (ground, the 10 MHz reference no law models yet).
  lookups    the caller's lookups the laws declare (LOOKUPS): a column set
             from a loaded medium where the step reads it.
  previous   [{placement, column, of}]: a column the host sets to another
             column's value at the previous sample (PREVIOUS).
  media      {placement/setting: {placement, setting, kind, sets}}: what a
             floppy loads, and the columns loading it sets (MEDIA_SETS).
  audio      [{column, channel}]: the columns the host plays, from the
             speakers' declarations.
  displays   [{column, setting}]: state the page shows moving (cones).
  screens    [{placement, samples, grid, span, landing, clock}]: a screen's
             draw, from the screen law's SCREEN declaration.
  frame      samples a frame: the screens' frame (1024 without one).
  canvases   the canvases the bench runs on, "bench" first; each runs on
             its own at its own speed.
  crossings  [{placement, column, from, to}]: a column one canvas's stage
             writes and the other's reads in the same placement; the host
             carries its latest value across, as it sets a setting.

A socket carries `canvas` too: the canvas of the stages that use its column.
"""
import importlib

import bench_laws
import modular_assembly as modular

column = bench_laws.column


def _io(eqs):
    return ({str(f) for eq in eqs for f in eq.rhs.free_symbols},
            {modular._column(eq.lhs): str(eq.lhs).endswith("_next") for eq in eqs})


def bench_package(machine) -> dict:
    laws = bench_laws.bench_laws(machine)
    graph = machine.build_graph()
    placed = laws["instances"]
    order = laws["stages"]
    modules = {m: importlib.import_module(m) for _p, m, _s in order}
    raw = {key: modules[key[1]].stage_laws()[key[2]] for key in order}
    io = {key: _io(eqs) for key, eqs in raw.items()}

    # sockets: the column each carries, where its instrument's laws use it
    sockets = {}
    for n in graph["nodes"]:
        if not n.get("connector") or n.get("carries") in (None, "ground"):
            continue
        p = bench_laws._placement(n["identity"], placed)
        c = n["carries"]
        used = any(c in (io[k][0] | set(io[k][1])) for k in order if k[0] == p)
        sockets[n["identity"]] = {"placement": p, "column": c if used else None,
                                  "flow": n.get("connector_flow"),
                                  **({"closure": n["closure"]} if n.get("closure") else {}),
                                  **({"delay_frames": int(n["delay_frames"])} if n.get("delay_frames") else {})}
    # a part's law ports (its law's wires on an electrical cable) are sockets too
    for ident, lp in bench_laws.law_ports(graph).items():
        p = bench_laws._placement(lp["part"], placed)
        c = lp["carries"]
        used = any(c in (io[k][0] | set(io[k][1])) for k in order if k[0] == p)
        sockets[ident] = {"placement": p, "column": c if used else None, "flow": lp["flow"],
                          **({"delay_frames": int(lp["delay_frames"])} if lp.get("delay_frames") else {})}
    socket_columns = {(s["placement"], s["column"]) for s in sockets.values() if s["column"]}

    # how each stage runs
    run = {}
    for key in order:
        if laws["rows"][key] != "sample":
            run[key] = laws["rows"][key]
    sample = [k for k in order if k not in run]
    per = set()
    for unit in {k[:2] for k in sample}:
        own = [k for k in sample if k[:2] == unit]
        last = max((i for i, k in enumerate(own) if any(io[k][1].values())), default=-1)
        per |= set(own[:last + 1])
    per |= {k for k in sample if any((k[0], c) in socket_columns for c in io[k][1])}
    grew = True
    while grew:
        grew = False
        for k in sample:
            if k in per:
                continue
            writes = {c for c, state in io[k][1].items() if not state}
            if any(r[0] == k[0] and writes & io[r][0] for r in per):
                per.add(k)
                grew = True
    for k in sample:
        run[k] = "sample" if k in per else "frame"

    lookups, media, previous = [], {}, []
    for p, kind in placed.items():
        for m in sorted({k[1] for k in order if k[0] == p}):
            for col, of in getattr(modules[m], "PREVIOUS", {}).items():
                previous.append({"placement": p, "column": col, "of": of})
            for col, spec in getattr(modules[m], "LOOKUPS", {}).items():
                lookups.append({"placement": p, "column": col, **spec})
                sets = getattr(modules[m], "MEDIA_SETS", {}).get(spec["media"], {})
                start = getattr(modules[m], "MEDIA_START", {}).get(spec["media"])
                media[f"{p}/{spec['media']}"] = {"placement": p, "setting": spec["media"],
                                                 "kind": spec["kind"], "sets": sets,
                                                 **({"start": {"module": m, "file": start[0]}}
                                                    if start else {})}

    audio, displays = [], []
    for n in graph["nodes"]:
        driver = n.get("driver")
        if not driver:
            continue
        p = bench_laws._placement(n["identity"], placed)
        displays.append({"column": column(p, driver["column"]),
                         "setting": f"{p}/{driver['column']}"})
        if driver.get("audio"):
            audio.append({"column": column(p, driver["audio"]["column"]),
                          "channel": driver["audio"]["channel"]})

    screens = []
    for (p, m, _s), how in run.items():
        if how == "texel" and hasattr(modules[m], "SCREEN") and p not in {s["placement"] for s in screens}:
            screens.append({"placement": p, **modules[m].SCREEN})
    frame = screens[0]["samples"] if screens else 1024

    canvas_of = {key: getattr(modules[key[1]], "CANVAS", "bench") for key in order}
    for ident, sock in sockets.items():
        users = {canvas_of[k] for k in order if k[0] == sock["placement"] and sock["column"]
                 and sock["column"] in (io[k][0] | set(io[k][1]))}
        if len(users) > 1:
            raise ValueError(f"socket {ident}: its column {sock['column']} is used on canvases {sorted(users)}")
        sock["canvas"] = users.pop() if users else "bench"
    crossings = []
    for p in placed:
        mine = [k for k in order if k[0] == p]
        for k in mine:
            for c in io[k][1]:
                for to in sorted({canvas_of[r] for r in mine if c in io[r][0]} - {canvas_of[k]}):
                    crossings.append({"placement": p, "column": c, "from": canvas_of[k], "to": to})
    canvases = ["bench", *sorted(set(canvas_of.values()) - {"bench"})]

    columns = {p: {} for p in placed}
    shared = {}
    for name, value in laws["parameters"].items():
        if "__" in name:
            p, c = name.split("__", 1)
            columns[p][c] = value
        else:
            shared[name] = value
    return {"schema": "engine-toy.bench-package.v1", "identity": laws["identity"],
            "instances": placed, "frame": frame, "shared": sorted(bench_laws.SHARED),
            "shared_values": shared,
            "steps": [{"placement": p, "module": m, "stage": s, "key": f"{m}.{s}",
                       "run": run[(p, m, s)], "canvas": canvas_of[(p, m, s)]} for p, m, s in order],
            "canvases": canvases, "crossings": crossings,
            "columns": columns, "sockets": sockets, "lookups": lookups, "media": media,
            "previous": previous,
            "audio": audio, "displays": displays, "screens": screens}
