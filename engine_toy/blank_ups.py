"""Table-state adapter for the Empty rack's fitted UPS circuit."""

import copy
import json
import math
import threading
from functools import lru_cache
from pathlib import Path
from shutil import copy2

from ups_circuit import UPS
from ups_native import CircuitChip, compile_chips
from ups_parts import ups


STATE_BYTES = 8192


@lru_cache(maxsize=8)
def _board(manifest):
    """Keep fitted hardware and native buffers across calls from Nodus workers."""
    solvers = {}
    if manifest is not None:
        chips = json.loads(manifest.read_text(encoding="utf-8"))
        solvers = {f"{side}_solver": CircuitChip(manifest.parent, chips[side]) for side in ("ac", "dc")}
    circuit = UPS(ups("ups-1000-lfp"), **solvers)
    return circuit, copy.deepcopy(circuit.fields), threading.Lock()


def supply(line_v, rack_v, period_s, rated_load_w, state):
    """Open saved previews that predate the compiled simulation board."""
    return _turn(line_v, rack_v, period_s, rated_load_w, state, None)


def native_supply(line_v, rack_v, period_s, rated_load_w, chip_manifest, state):
    manifest = Path(chip_manifest.split(b"\0", 1)[0].decode())
    return _turn(line_v, rack_v, period_s, rated_load_w, state, manifest)


def _turn(line_v, rack_v, period_s, rated_load_w, state, manifest):
    circuit, initial, lock = _board(manifest)
    previous = state.split(b"\0", 1)[0]
    if previous:
        saved = json.loads(previous)
        fields, elapsed, tripped = saved
    else:
        fields, elapsed, tripped = copy.deepcopy(initial), 0., 0
    if math.isfinite(period_s) and period_s > 0:
        elapsed += period_s
    load_w = rated_load_w if rack_v >= 85. else 0.
    from ups_chips import breaker

    # Scratch buffers belong to the fitted board. The live state belongs to each
    # table, including when multiple clones use the same native products.
    with lock:
        circuit.fields.clear()
        circuit.fields.update(fields)
        while elapsed >= circuit.dt:
            report = circuit.tick(0. if tripped else line_v, load_w)
            tripped, = breaker(report["line_a"], tripped, 15., 1.)
            elapsed -= circuit.dt
        output = float(circuit.fields["ac_path.out_v"])
        saved = json.dumps((circuit.fields, elapsed, tripped), default=lambda value: value.tolist()).encode()
    if len(saved) >= STATE_BYTES:
        raise ValueError("The UPS state exceeds its board memory")
    return output, saved.ljust(STATE_BYTES, b"\0")


def export_board(folder, chip_products=None):
    from shlex import split
    from tempfile import TemporaryDirectory
    from ups_firmware import compile_firmware, link_image

    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder / "ups-board.txt"
    if chip_products is not None:
        chip_products = Path(chip_products).resolve(strict=True)
        staged = chip_products.read_text(encoding="utf-8")
        if staged.startswith("nodus.ups-board.v2\n"):
            images = [split(line) for line in staged.splitlines() if line.startswith("image ")]
            if len(images) != 1:
                raise ValueError("The UPS board requires one U1 image")
            _, library, _ = images[0]
            _copy_image(chip_products.parent, folder, library)
            manifest.write_text(staged, encoding="utf-8")
            return manifest.name
        if staged.startswith("nodus.ups-board.v1\n"):
            raise ValueError("Reuse a single-image UPS manifest or the AC/DC compiler products")

    circuit = UPS(ups("ups-1000-lfp"))
    with TemporaryDirectory(prefix="ups-build-", dir=folder) as scratch:
        build = Path(scratch)
        chips = compile_chips(circuit.bank, build) if chip_products is None else json.loads(staged)
        firmware = compile_firmware(circuit, chips, build)
        circuit_ir = build if chip_products is None else chip_products.parent
        routines = {name: (routine, circuit_ir / f"{routine['entry']}.ll") for name, routine in chips.items()}
        routines.update({name: (routine, build / f"{routine['entry']}.ll") for name, routine in firmware.items()})
        image, descriptor = link_image(circuit, routines, build)
        _copy_image(image.parent, folder, image.name)
        manifest.write_text(descriptor, encoding="utf-8")
    return manifest.name


def _copy_image(source, destination, library):
    if Path(library).name != library:
        raise ValueError("The UPS image must be beside the manifest")
    if (source / library).resolve() != (destination / library).resolve():
        copy2(source / library, destination / library)
