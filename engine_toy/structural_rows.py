"""Compiled scalar load and breakage cards for the Blueprint Desk.

Each work order describes one Geometry member and a governing load direction.
The host resolves actual dead, water, and soil loads and selects the intact
capacity for that member. The integrity card conservatively sums the load
magnitudes in pascals and reduces capacity by the fraction of material left.
The separate breakage card advances a retained damage fraction when the
member is overloaded. The host applies any resulting geometry change.
"""

from pathlib import Path
import subprocess
import sys

import pcb
from hot_light_rows import write_machine_table, write_row_request

STAGES = ("integrity", "breakage", "planner")
LABELS = {"planner": "Room planner card", "integrity": "Structural integrity card", "breakage": "Breakage card"}
INPUTS = {
    "planner": ("published","soil_cells","frame_missing","lining_missing","finish_missing"),
    "integrity": ("dead_load_pa", "fluid_load_pa", "soil_load_pa", "allowable_pa", "remaining_fraction"),
    "breakage": ("utilization", "damage", "elapsed_s", "failure_time_s"),
}
OUTPUTS = {
    "planner": ("dig_cells","frame_ready","lining_ready","finish_ready"),
    "integrity": ("demand_pa", "capacity_pa", "utilization"),
    "breakage": ("damage_next", "remaining_fraction"),
}
SOURCES = {
    "planner": """\
def structure_planner_row(published, soil_cells, frame_missing, lining_missing, finish_missing):
    active = published.clamp(min=0.0, max=1.0)
    blocked = soil_cells.clamp(min=0.0, max=1.0)
    clear = active * (1.0 - blocked)
    frame = clear * (1.0 - frame_missing.clamp(min=0.0, max=1.0))
    lining = frame * (1.0 - lining_missing.clamp(min=0.0, max=1.0))
    finish = lining * (1.0 - finish_missing.clamp(min=0.0, max=1.0))
    return active * soil_cells, frame, lining, finish
""",
    "integrity": """\
def structure_integrity_row(dead_load_pa, fluid_load_pa, soil_load_pa, allowable_pa, remaining_fraction):
    demand = dead_load_pa.abs() + fluid_load_pa.abs() + soil_load_pa.abs()
    capacity = allowable_pa.clamp(min=0.0) * remaining_fraction.clamp(min=0.0, max=1.0)
    return demand, capacity, demand / capacity.clamp(min=1.0)
""",
    "breakage": """\
def structure_breakage_row(utilization, damage, elapsed_s, failure_time_s):
    overload = (utilization - 1.0).clamp(min=0.0)
    progression = elapsed_s.clamp(min=0.0) * overload / failure_time_s.clamp(min=0.001)
    damage_next = (damage.clamp(min=0.0, max=1.0) + progression).clamp(max=1.0)
    return damage_next, 1.0 - damage_next
""",
}


def origin(stage):
    return f"structural_rows.row_request({stage!r}, batch={{batch}})"


def board(stage):
    name = f"structure-{stage}"
    signal = pcb.Signal("f64", 1, 1, 4., LABELS[stage])
    pins = (*(pcb.Pin(pin, "in", signal) for pin in INPUTS[stage]),
            *(pcb.Pin(pin, "out", signal) for pin in OUTPUTS[stage]))
    chip = pcb.Chip(name, "nodus", pins, source=origin(stage).format(batch=1))
    return pcb.Machine(name, [pcb.Board("socket", [chip])],
                       [pcb.Connector(pin.name, f"{name}.{pin.name}", kind="fifo") for pin in pins])


def row_request(stage, directory, *, batch=1, turing_root=None):
    return write_row_request(f"structure_{stage}_row", SOURCES[stage], INPUTS[stage], OUTPUTS[stage],
                             batch, directory, turing_root=turing_root)


def factory_product(stage, directory, nodus_root, turing_root):
    request = row_request(stage, directory, turing_root=turing_root)
    compiler = Path(nodus_root).resolve() / "tools" / "turing_row_tool_compiler.py"
    subprocess.run([sys.executable, "-B", str(compiler), "--request", str(request)], check=True)
    return request.parent / "product"


def socket_table(stage, design, directory):
    return write_machine_table(design, design.chips()[f"structure-{stage}"], f"Structure{stage.title()}",
                               directory, None, fields=INPUTS[stage], inputs=INPUTS[stage],
                               outputs=OUTPUTS[stage], retained={}, values={}, vectors={})
