"""A quick preview photograph of an engine_toy machine: its Studio part
(studio_parts.studio_part) written as OBJ and MTL (machine_obj.part_obj) and
drawn by three.js in headless Chromium, with an environment, a key light and
soft shadows. For looking at a machine while building it, anywhere Chromium
runs; the machine page's photographs are Studio Phong's (build_bench_page).

    npm install                       # once, here: three and playwright
    python snap.py <catalogue key> <out.png> [yaw=-15 pitch=10 fov=20 fit=1.12 w=1600 h=1000]
                   [tx= ty= tz=: aim that far (m) from the machine's centre] [detail=full | bnc=detailed] [case=off] [strip=back_panel] [back=lip|bezel|bezel:bottom]

The key is one of studio_parts.instrument_builders(). Needs turing beside the
workspace (MARBLE_TURING_ROOT, default ../../turing) for material_catalog.
"""
import functools
import http.server
import os
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE_TOY = HERE.parent
TURING = Path(os.environ.get("MARBLE_TURING_ROOT", ENGINE_TOY.parent / "turing"))
sys.path[:0] = [str(ENGINE_TOY), str(TURING), str(TURING / "examples"),
                str(TURING / "examples" / "meowdoku")]


def machine_parts(machine):
    """A machine's parts, an assembly's included."""
    if hasattr(machine, "parts"):
        return list(machine.parts)
    from machines import MachinePart
    return [MachinePart(n["identity"], "structural-member", (0, 0, 0), (0, 0, 0), attributes=n)
            for n in machine.build_graph()["nodes"]]


def snap(key, machine, out, **view):
    """Photograph `machine` (catalogued as `key`) into `out`."""
    import machine_obj
    import studio_parts
    obj, mtl = machine_obj.part_obj(studio_parts.studio_part(key, machine))
    # an engine seated in the machine (engine_bay) is drawn from the engine sim's own mesh
    import engine_bay
    bays = [p for p in machine_parts(machine) if p.attributes.get("engine_bay")]
    if bays:
        extra, extra_mtl = engine_bay.bay_obj(bays, first_vertex=sum(1 for ln in obj.split("\n") if ln.startswith("v ")) + 1)
        obj, mtl = obj.rstrip("\n") + "\n" + extra, mtl.rstrip("\n") + "\n\n" + extra_mtl
    stem = key.replace("/", "_")
    work = HERE / "work"
    work.mkdir(exist_ok=True)
    (work / f"{stem}.obj").write_text(obj.replace(obj.split("\n", 1)[0], f"mtllib {stem}.mtl", 1))
    (work / f"{stem}.mtl").write_text(mtl)
    png, _uv = machine_obj.print_atlas(studio_parts.studio_part(key, machine))
    if png:
        # tiny print: every decal's glyphs in one atlas, drawn nearest-neighbour
        (work / f"{stem}_print.png").write_bytes(png)
        view.setdefault("prints", f"work/{stem}_print.png")
    # a pixel display's picture (lcd_display, fft_spectrogram): the demo
    # signal's spectrogram at the machine's own FFT settings, as a texture
    screens = [p for p in machine_parts(machine) if p.attributes.get("display")]
    if screens and "screen" not in view and screens[0].attributes["display"].get("source") == "envelope":
        import envelope_rows
        avg = envelope_rows.preview_screen(work / f"{stem}_screen.png", play=0.3, grab=2.0)
        view["screen"] = f"work/{stem}_screen.png"
        view["screen_avg"] = ",".join(f"{c:.4f}" for c in avg)
    if screens and screens[0].attributes["display"].get("layout") == "tft":
        view.setdefault("screen_filter", "linear")
    if screens and "screen" not in view:
        import fft_spectrogram
        cols, rows = screens[0].attributes["display"]["pixels"]
        demo = (getattr(machine, "attributes", None) or {}).get("display_demo", {})
        screen = fft_spectrogram.demo_screen(cols, rows, size=demo.get("size", 1024),
                                             window=demo.get("window", "hann"))
        screen.png(work / f"{stem}_screen.png")
        view["screen"] = f"work/{stem}_screen.png"
        view["screen_avg"] = ",".join(f"{c:.4f}" for c in screen.average())
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *_args):
            pass

    handler = functools.partial(Quiet, directory=str(HERE))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        subprocess.run(["node", str(HERE / "shoot.mjs"), str(server.server_port), f"work/{stem}",
                        str(Path(out).resolve()), *(f"{k}={v}" for k, v in view.items())],
                       check=True, cwd=HERE)
    finally:
        server.shutdown()
    return out


if __name__ == "__main__":
    import studio_parts
    key, out, *rest = sys.argv[1:]
    view = dict(arg.split("=", 1) for arg in rest)
    if key.endswith(".pkl"):                     # a machine already built (a lit state, say), pickled
        import pickle
        machine = pickle.load(open(key, "rb"))
        key = machine.identity
    else:
        machine = studio_parts.instrument_builders()[key]()
    back = view.pop("back", "")
    if back:
        # back=lip, back=bezel, back=bezel:bottom -- the back built further
        # down lab_instrument.BACK_STYLES than it needs
        import lab_instrument
        style, _, fix = back.partition(":")
        lab_instrument.set_back(machine, style, **({"fix": fix} if fix else {}))
    if view.pop("detail", "simple") == "full":
        import fasteners
        import print_labels
        machine = print_labels.with_prints(fasteners.with_detail(machine))
    elif view.pop("bnc", "simple") == "detailed":
        import lab_instrument
        machine = lab_instrument.with_detailed_bnc(machine)
    levels = view.pop("levels", "")
    if levels:
        # levels=meter_left_db:-12,route:2 -- each lit part lit or dark as its
        # column reads (led_parts.lit_state); a column not named is dark
        import led_parts
        from modular_assembly import AssembledMachine
        values = {k: float(v) for k, v in (kv.rsplit(":", 1) for kv in levels.split(","))}
        machine = AssembledMachine(machine.identity, machine.label, machine.note,
                                   led_parts.lit_state(machine.build_graph(), values))
    strip = [w for w in view.pop("strip", "").split(",") if w]
    if view.pop("case", "on") == "off" or "wrapper" in strip:
        # the cover is one piece: off, it takes its flanges, its screws, its
        # grilles and its slide taps with it (lab_instrument.case_open)
        import lab_instrument
        machine = lab_instrument.with_case_open(machine)
        strip = [w for w in strip if w != "wrapper"]
    if strip:
        # a reference view with the named parts lifted off (strip=wrapper,back_panel:
        # the case open, what is behind the panel in sight)
        from modular_assembly import AssembledMachine
        doc = machine.build_graph()
        gone = {n["identity"] for n in doc["nodes"] if n["identity"].rsplit(".", 1)[-1] in strip}
        doc["nodes"] = [n for n in doc["nodes"] if n["identity"] not in gone]
        doc["edges"] = [e for e in doc.get("edges", []) if not {e.get("source"), e.get("target"),
                                                                 e.get("a"), e.get("b")} & gone]
        machine = AssembledMachine(machine.identity, machine.label, machine.note, doc)
    snap(key, machine, out, **view)
