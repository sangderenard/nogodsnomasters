"""Batched Geometry Filter chip for local emissive sphere intersections."""

from pathlib import Path
import shutil
import subprocess
import sys

from hot_light_rows import write_row_request


SOURCE = '''
def emissive_importance_row(delta_x, delta_y, delta_z, light_radius, viewer_radius):
    radius = light_radius + viewer_radius
    return radius * radius - (delta_x * delta_x + delta_y * delta_y + delta_z * delta_z)
'''
INPUTS = ("delta_x", "delta_y", "delta_z", "light_radius", "viewer_radius")
OUTPUT = "overlap_margin_m2"
BATCH = 512
REQUEST = "emissive_importance.row_request"


def chip_design():
    import pcb

    packet = pcb.Signal("f64", frame=BATCH, rate_hz=BATCH*60, meaning="emissive sphere batch")
    # The return travels through the board's one-tick FIFO, carrying the completed batch.
    pins = tuple(pcb.Pin(name, "in", packet) for name in INPUTS) + (pcb.Pin(OUTPUT, "state", packet),)
    return pcb.Chip("emissive_importance", "nodus", pins, source=REQUEST, batch=BATCH)


def row_request(output_dir, *, batch, turing_root=None):
    """One tensor row evaluates a lane per registered emitter using world metres."""
    return write_row_request("emissive_importance_row", SOURCE, INPUTS, (OUTPUT,), batch,
                             output_dir, turing_root=turing_root)


def compile_product(output_dir, nodus_root, turing_root, *, chip=None):
    expected = chip_design()
    if chip is None:
        chip = expected
    if (chip.source, chip.batch, chip.pins) != (expected.source, expected.batch, expected.pins):
        raise ValueError("The emissive importance compiler request differs from the placed chip pins")
    request = row_request(output_dir, batch=chip.batch, turing_root=turing_root)
    compiler = Path(nodus_root).resolve() / "tools" / "turing_row_tool_compiler.py"
    subprocess.run([sys.executable, "-B", str(compiler), "--request", str(request)], check=True)
    product = request.parent / "product"
    shutil.copy2(request, product / "compiler-request.json")
    return product
