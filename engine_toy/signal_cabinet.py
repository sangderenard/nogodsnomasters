"""The signal cabinet's bench on Nodus: the lab scope and its two tone generators, patched as they stand on the bench.

The bench is crt_bench.crt_bench(): the lower generator into CH1 and its SYNC into EXT TRIG, the upper into CH2, one 10 MHz
reference between them. Its origin (machine_origin) goes through Turing's tools/build_machine_bench.py, which lowers each kind
once: every stage of its law a compiled row, every instrument a table, every lead a cable. The scope's screen is the row
phosphor_screen, whose shader is written from the tube's own phosphor laws (phosphor_shader). nodus_house_build --bench lays it.

    python signal_cabinet.py <folder>          writes the origin, the compiled bench, the shader and the scene the builder reads
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "Signal cabinet"
#: how it is set, over the scope's own starting point (crt_bench.STUDIO_SETUP: X-Y, the beam centred): two tones a little off a
#: fifth apart draw a figure that turns
SETTINGS = {"tone_ch1/frequency": 440.0, "tone_ch2/frequency": 660.2}
TEXELS, FRAMES, EXPOSURE, RATE = 512, 2, 1.0, 48000.0


def number(value):
    return repr(float(value))


def scene(folder, settings=None, *, name=NAME, bench="bench/signal-cabinet.txt"):
    """The scene lines nodus_house_build --bench lays the bench from, the shader's text beside them."""
    import crt_scope_panel as panel
    from phosphor_shader import phosphor_shader, scope_tensor_shader

    shader = phosphor_shader()
    (folder / "phosphor.glsl").write_text(shader["functions"], encoding="utf-8", newline="\n")
    (folder / "scope-tensor.comp").write_text(scope_tensor_shader(shader), encoding="utf-8", newline="\n")
    values = " ".join(f"{json.dumps(name)} {number(value)}" for name, value in shader["parameters"].items())
    # A step longer than half the screen is a jump, not a sweep (scope_core.js MAX_SWEEP: 64 of its 128 texels).
    return [f'map_bench {json.dumps(name)} {json.dumps(bench)}',
            f'map_phosphor {json.dumps(name)} "scope" "phosphor.glsl" {number(panel.SPAN)} {TEXELS} {FRAMES} {number(EXPOSURE)} {number(panel.SPAN/2)} 1 1 '
            f'{json.dumps(shader["crt_texel"])} {json.dumps(shader["crt_phosphor"])} {len(shader["parameters"])} {values}']


def build(folder, *, compiled=True):
    import crt_bench
    import machine_origin

    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    if compiled:
        from tools.build_machine_bench import build as build_bench

        machine_origin.write_origin(crt_bench.crt_bench(), folder / "origin", [])
        made = build_bench(folder / "origin", folder / "bench", rate=RATE)
        print("bench:", made)
    lines = [line for line in Path(_bench_file(folder)).read_text(encoding="utf-8").splitlines()]
    setup = {name: value for name, value in crt_bench.STUDIO_SETUP.items() if name.startswith("scope/")}
    mine = {tuple(name.split("/")): value for name, value in {**setup, **SETTINGS}.items()}
    lines = [line for line in lines if not (line.startswith("value ") and tuple(line.split()[1:3]) in mine)]
    lines += [f"value {placement} {column} {number(value)}" for (placement, column), value in mine.items()]
    (folder / "bench" / "signal-cabinet.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (folder / "scene.txt").write_text("\n".join(scene(folder)) + "\n", encoding="utf-8", newline="\n")
    print("scene:", folder / "scene.txt")


def _bench_file(folder):
    found = [p for p in (folder / "bench").glob("*") if p.is_file() and p.name != "signal-cabinet.txt"
             and p.read_bytes()[:21] == b"nodus.machine-bench.v"]
    if len(found) != 1:
        raise FileNotFoundError(f"{folder / 'bench'}: one compiled bench, not {[p.name for p in found]}")
    return found[0]


if __name__ == "__main__":
    root = HERE.parent
    sys.path[:0] = [str(HERE), str(root / "turing"), str(root / "spectral-analyzer"), str(root / "pcb")]
    build(sys.argv[1], compiled="--scene-only" not in sys.argv[2:])
