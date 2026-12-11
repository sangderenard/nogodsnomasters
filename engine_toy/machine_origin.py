"""A machine's origin (turing `machine_product`, docs/MACHINE_PRODUCT_CONTRACT.md):
everything every target needs, from the machine alone, written once.

    kind_contracts(machine)            {kind: KindContract}, and each stage's laws
    write_origin(machine, root, views) the origin under `root`

A kind's contract is read from its first placement on the machine (every
placement of a kind runs the same laws; only its settings differ). Stage
names are `module.stage`, the compiled stage's key on every target.
"""
from __future__ import annotations

import importlib
import tempfile
from pathlib import Path

import bench_canvas
import bench_laws
import bench_package
import machine_page_model


def _local(placement, name):
    """A placement's own name for one of its columns or parts."""
    prefix = f"{placement}__" if "__" in name else f"{placement}/"
    return name[len(prefix):] if name.startswith(prefix) else name


def kind_contracts(machine, package=None):
    """({kind: KindContract without law files}, {(kind, stage): equations},
    {(kind, media): (file name, bytes)})."""
    package = package or bench_package.bench_package(machine)
    graph = machine.build_graph()
    nodes = graph["nodes"]
    kinds, laws, starts = {}, {}, {}
    for placement, kind in package["instances"].items():
        if kind in kinds:
            continue
        steps = [s for s in package["steps"] if s["placement"] == placement]
        stages, state = [], {}
        for s in steps:
            module = importlib.import_module(s["module"])
            eqs = module.stage_laws()[s["stage"]]
            laws[(kind, s["key"])] = eqs
            batch = getattr(module, "BATCH_ROWS", {}).get(s["stage"])
            stages.append({"stage": s["key"], "run": s["run"], "canvas": s["canvas"],
                           **({"batch": batch} if batch else {})})
            for eq in eqs:
                lhs = str(eq.lhs)
                if lhs.endswith("_next"):
                    state[lhs[:-len("_next")]] = lhs
        sockets = {_local(placement, ident): {k: v for k, v in s.items() if k != "placement"}
                   for ident, s in package["sockets"].items() if s["placement"] == placement}
        media = {}
        for name, m in package["media"].items():
            if m["placement"] != placement:
                continue
            media[m["setting"]] = {"kind": m["kind"], "sets": m["sets"]}
            if m.get("start"):
                file, write = importlib.import_module(m["start"]["module"]).MEDIA_START[m["setting"]]
                with tempfile.TemporaryDirectory() as tmp:
                    write(Path(tmp) / file)
                    starts[(kind, m["setting"])] = (file, (Path(tmp) / file).read_bytes())
        screen = next(({k: v for k, v in s.items() if k != "placement"}
                       for s in package["screens"] if s["placement"] == placement), None)
        if screen:
            # the screen's draw host, by target: the web's is the page's module
            draw = Path(__file__).resolve().parent / screen["draw"]
            screen["draw"] = {"web": (draw.name, draw.read_bytes())}
        mine = [n for n in nodes if bench_laws._placement(n["identity"], package["instances"]) == placement]
        kinds[kind] = {
            "stages": stages,
            "parameters": dict(package["columns"][placement]),
            "state": state,
            "previous": {p["column"]: p["of"] for p in package["previous"] if p["placement"] == placement},
            "sockets": sockets,
            "lookups": {l["column"]: {k: v for k, v in l.items() if k not in ("placement", "column")}
                        for l in package["lookups"] if l["placement"] == placement},
            "media": media,
            "audio": [_local(placement, a["column"])
                      for a in package["audio"] if a["column"].startswith(f"{placement}__")],
            "displays": [{"column": _local(placement, d["column"])}
                         for d in package["displays"] if d["column"].startswith(f"{placement}__")],
            "meters": [dict(n["meter"]) for n in mine if n.get("meter")],
            "screen": screen,
            "power": "power" if any(n.get("power_switch") for n in mine) else None,
        }
    return kinds, laws, starts


def write_origin(machine, root, views):
    """Write `machine`'s origin under `root`. `views` [{name, width, height,
    image: bytes, regions}] are its photographs (build_bench_page.photograph)."""
    from src.compiler.machine_product import write_machine_origin

    package = bench_package.bench_package(machine)
    model = machine_page_model.bench_page_model(machine)
    setup = machine.build_graph().get("setup", {})
    unknown = sorted(set(setup) - set(model["settings"]))
    if unknown:
        raise ValueError(f"{model['identity']}: its setup names settings it does not have: {unknown}")
    model["settings"].update(setup)
    canvas, contacts, modules = bench_canvas.bench_canvas(package, model["cables"], "bench")
    # every other canvas (the rack's power) is a network of its own, run on its own at its own speed
    networks = {}
    for name in package["canvases"][1:]:
        text, where, placed = bench_canvas.bench_canvas(package, model["cables"], name)
        networks[name] = {"canvas": text, "contacts": where, "modules": placed}
    kinds, laws, starts = kind_contracts(machine, package)
    return write_machine_origin(
        root, identity=model["identity"], label=model["label"], frame=package["frame"],
        canvas=canvas, contacts=contacts, modules=modules, networks=networks, crossings=package["crossings"],
        kinds=kinds, laws=laws, instances=package["instances"],
        settings={k: v for k, v in model["settings"].items() if v is not None},
        model=model, views=views, media_start=starts,
        audio=[{"placement": a["column"].split("__", 1)[0], "column": a["column"].split("__", 1)[1],
                "channel": a["channel"]} for a in package["audio"]])

