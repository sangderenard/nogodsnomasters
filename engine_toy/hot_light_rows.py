"""The hot lights as Nodus rows: a dimmer pack's channels and a tungsten head.

Each is an AbstractTensor row function compiled to a Nodus row tool (the
route the batched tone row took, tone_kernel.row_request): the batch is
the machine's lane count, fixed when the machine is built (a dimmer
pack's four channels, a fresnel's one filament); every column is [batch].
State columns come back as `*_next` outputs and the table carries them to
the next tick. dimmer_law.py and tungsten_head_law.py are the same physics
written as equations, the reference these rows are checked against.

Selections are written as gates, clamp((x - threshold) * 1e6, 0, 1), and
mixes of them, so each row is straight-line tensor arithmetic.
"""
import json
from pathlib import Path

import yaml

import dimmer_law
import tungsten_head_law

TENSOR_TYPE = "src.common.tensors.abstraction.AbstractTensor"

DIMMER_SOURCE = '''
def dimmer_row(level, mode, curve, load_ohm, heat, tripped, reset, line_v, rated_a, breaker_s, dt):
    pi = 3.141592653589793
    lv = level.clamp(min=0.0, max=1.0)
    switch = ((mode - 1.5) * 1000000.0).clamp(min=0.0, max=1.0)
    c = curve * (1.0 - switch) + 2.0 * switch
    w0 = (1.0 - c.abs()).clamp(min=0.0)
    w1 = (1.0 - (c - 1.0).abs()).clamp(min=0.0)
    w2 = (1.0 - (c - 2.0).abs()).clamp(min=0.0)
    goal = w0 * lv + w1 * lv.sqrt() + w2 * ((lv - 0.5) * 1000000.0).clamp(min=0.0, max=1.0)
    g = goal.clamp(min=0.0001, max=0.9999)
    g2 = g * g
    low = ((0.5 - g2) * 1000000.0).clamp(min=0.0, max=1.0)
    a = low * (pi - ((4.71238898038469 * g2).log() / 3.0).exp()) \\
        + (1.0 - low) * ((4.71238898038469 * (1.0 - g2)).log() / 3.0).exp()
    for _ in range(4):
        f = 1.0 - a / pi + (2.0 * a).sin() / (2.0 * pi) - g2
        df = (((2.0 * a).cos() - 1.0) / pi).clamp(max=-0.000001)
        a = (a - f / df).clamp(min=0.0, max=pi)
    live = ((mode - 0.5) * 1000000.0).clamp(min=0.0, max=1.0) \\
        * (1.0 - ((tripped - 0.5) * 1000000.0).clamp(min=0.0, max=1.0))
    off = ((0.0001 - goal) * 1000000.0).clamp(min=0.0, max=1.0)
    frac = (1.0 - a / pi + (2.0 * a).sin() / (2.0 * pi)).clamp(min=0.0).sqrt() * (1.0 - off)
    volts = live * line_v * frac
    amps = volts / load_ohm
    rst = ((reset - 0.5) * 1000000.0).clamp(min=0.0, max=1.0)
    hot = (heat + dt * (amps * amps - rated_a * rated_a)).clamp(min=0.0)
    hit = ((hot - rated_a * rated_a * breaker_s) * 1000000.0).clamp(min=0.0, max=1.0)
    latched = 0.5 * (tripped + hit + (tripped - hit).abs())
    return volts, amps, hot * (1.0 - rst), latched * (1.0 - rst), a
'''
DIMMER_INPUTS = ("level", "mode", "curve", "load_ohm", "heat", "tripped", "reset",
                 "line_v", "rated_a", "breaker_s", "dt")
DIMMER_OUTPUTS = ("output_v", "output_a", "heat_next", "tripped_next", "firing_angle")

TUNGSTEN_SOURCE = '''
def tungsten_row(volts, temp, cold_ohm, hot_ohm, rated_v, ambient, rated_k, heat_cap, share, rated_w, dt):
    frac = ((temp - ambient) / (rated_k - ambient)).clamp(min=0.0, max=1.0)
    ohm = cold_ohm + (hot_ohm - cold_ohm) * frac
    power = volts * volts / ohm
    rated_p = rated_v * rated_v / hot_ohm
    t4 = temp * temp * temp * temp
    a4 = ambient * ambient * ambient * ambient
    r4 = rated_k * rated_k * rated_k * rated_k
    cooling = rated_p * ((1.0 - share) * (t4 - a4) / (r4 - a4) + share * (temp - ambient) / (rated_k - ambient))
    nxt = (temp + dt * (power - cooling) / heat_cap - ambient).clamp(min=0.0) + ambient
    light = power / rated_w * (4.3 * (temp / rated_k).log()).exp()
    return light, nxt, power, ohm
'''
TUNGSTEN_INPUTS = ("volts", "temp", "cold_ohm", "hot_ohm", "rated_v", "ambient", "rated_k", "heat_cap",
                   "share", "rated_w", "dt")
TUNGSTEN_OUTPUTS = ("light_relative", "filament_temperature_k_next", "lamp_power_w", "lamp_resistance_ohm")

ROWS = {"dimmer_row": (DIMMER_SOURCE, DIMMER_INPUTS, DIMMER_OUTPUTS, dimmer_law.CHANNELS),
        "tungsten_row": (TUNGSTEN_SOURCE, TUNGSTEN_INPUTS, TUNGSTEN_OUTPUTS, 1)}


def write_dimmer_table(machine, directory, product_receipt):
    """Install the placed dimmer's program, panel inputs and retained breaker state."""
    chip = machine.chips()["dimmer"]
    columns = {"level": "level", "mode": "mode", "curve": "curve", "load_ohm": "load_ohm",
               "breaker_heat": "heat", "tripped": "tripped", "breaker_reset": "reset"}
    vectors = {field: [chip.settings[f"ch_{n}_{setting}"] for n in range(1, chip.batch + 1)]
               for setting, field in columns.items()}
    constants = {"line_v": "line_v", "rated_a": "breaker_rated_a", "breaker_s": "breaker_s", "dt": "dt"}
    values = {field: chip.settings[setting] for field, setting in constants.items()}
    return write_machine_table(
        machine, chip, "DimmerPack", directory, product_receipt, fields=DIMMER_INPUTS,
        inputs=("level", "mode", "reset", "line_v", "load_ohm"),
        outputs=("output_v", "output_a", "firing_angle", "tripped"),
        retained={"heat_next": "heat", "tripped_next": "tripped"}, values=values, vectors=vectors,
    )


def write_machine_table(machine, chip, class_name, directory, product_receipt, *,
                        fields, inputs, outputs, retained, values, vectors):
    """Write the Nodus table and class for one compiled, batched board chip."""
    import pcb

    schedule = pcb.schedule(machine)
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    class_file = directory / f"{machine.name}.table-class.txt"
    class_file.write_text("\n".join([
        "nodus.table-class.v1", f"class {class_name}",
        *(f"field {key} float64 {chip.batch}" for key in dict.fromkeys((*fields, *outputs))),
    ]) + "\n", encoding="utf-8")
    if product_receipt is None:
        tool = f"socket {chip.name}"
    else:
        receipt = Path(product_receipt).resolve()
        receipt_path = f"./{receipt.relative_to(directory).as_posix()}" if receipt.is_relative_to(directory) else receipt.as_posix()
        tool = f"tool {chip.name} {receipt_path}"
    lines = ["nodus.machine-table.v1", f"machine {machine.name}", f"frame {chip.batch}",
             f"rate {chip.batch / schedule.period_s:.17g}", f"class ./{class_file.name}",
             f"schedule {schedule.klass} {schedule.period_s:.17g} {schedule.deadline_s:.17g}",
             tool,
             *(f"bind {chip.name} {output} {state}" for output, state in retained.items()),
             *(f"input {key} {key}" for key in inputs),
             *(f"output {key} {key}" for key in outputs),
             *(f"value {key} {value:.17g}" for key, value in values.items()),
             *(f"values {key} " + " ".join(map(str, vector)) for key, vector in vectors.items())]
    table = directory / f"{machine.name}.machine-table.txt"
    table.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return table


def row_request(entry, output_dir, *, batch=None, turing_root=None, backend="llvm"):
    """Write the Nodus row-tool request for row `entry` -> its path. Compile it
    with nodus/tools/turing_row_tool_compiler.py --request <path>."""
    source, inputs, outputs, lanes = ROWS[entry]
    return write_row_request(entry, source, inputs, outputs, batch or lanes, output_dir,
                             turing_root=turing_root, backend=backend)


def write_row_request(entry, source, inputs, outputs, batch, output_dir, *, turing_root=None, backend="llvm",
                      shapes=None):
    """Write the Nodus row-tool request for the AbstractTensor row function `entry` in `source`, every column
    float64 of shape [batch] unless `shapes` names another for it -> its path. turing_root defaults to
    TURING_ROOT, else the turing beside the workspace."""
    shapes = shapes or {}
    shape = lambda n: list(shapes.get(n, [batch]))  # noqa: E731
    import os
    turing_root = Path(turing_root or os.environ.get("TURING_ROOT") or Path(__file__).resolve().parents[1] / "turing")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    contract = yaml.safe_load((turing_root / "extraction_contracts" / "program_extraction.yaml").read_text())
    contract["program_abi"] = {"records": {}, "bindings": [], "values": [
        {"function": entry, "parameter": n, "storage": "span", "dtype": "float64", "rank": len(shape(n)),
         "shape": shape(n), "python_type": TENSOR_TYPE} for n in inputs]}
    (out / f"{entry}.contract.yaml").write_text(yaml.safe_dump(contract))
    columns = [{"name": n, "role": "input", "dtype": "f64", "shape": shape(n)} for n in inputs]
    columns += [{"name": n, "role": "output", "dtype": "f64", "shape": shape(n)} for n in outputs]
    request = {"source_text": source, "row_entry": entry, "columns": columns, "backend": backend,
               "output_dir": str(out / "product"), "turing_root": str(turing_root),
               "extraction_contract": str(out / f"{entry}.contract.yaml"), "allow_uncompiled": False}
    path = out / f"{entry}.request.json"
    path.write_text(json.dumps(request, indent=1))
    return path


def tungsten_values(params=None):
    """The tungsten row's per-lane constants from tungsten_head_law's parameters."""
    p = params or tungsten_head_law.PARAMS
    return {"cold_ohm": p["lamp_resistance_cold_ohm"], "hot_ohm": p["lamp_resistance_hot_ohm"],
            "rated_v": p["lamp_rated_voltage_v"], "ambient": p["lamp_ambient_k"],
            "rated_k": p["lamp_rated_temperature_k"], "heat_cap": p["lamp_heat_capacity_j_k"],
            "share": p["lamp_conduction_share"], "rated_w": p["lamp_rated_power_w"], "dt": p["dt"]}
