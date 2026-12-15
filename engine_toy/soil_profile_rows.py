"""Fabricator program for the wheelbarrow's regional soil cards."""

import pcb
from hot_light_rows import write_machine_table, write_row_request

NAME = "soil-wheelbarrow"
ORIGIN = "soil_profile_rows.row_request(batch={batch})"
INPUTS = ("soil_selector",)
OUTPUTS = ("capacity", "infiltration", "drain")


def board():
    signal = pcb.Signal("f64", 1, 1, 4., "Regional soil profile")
    chip = pcb.Chip(NAME, "nodus", (
        pcb.Pin(INPUTS[0], "in", signal),
        *(pcb.Pin(pin, "out", signal) for pin in OUTPUTS),
    ), source=ORIGIN.format(batch=1))
    return pcb.Machine(NAME, [pcb.Board("socket", [chip])],
                       [pcb.Connector(pin, f"{NAME}.{pin}", kind="fifo")
                        for pin in (*INPUTS, *OUTPUTS)])


def row_request(directory, *, batch=1, turing_root=None):
    from garden_services import SOIL_PROFILES

    expressions = []
    for field in ("capacity_mm", "infiltration_mm_s", "drain_mm_s"):
        loam, sand, clay = (SOIL_PROFILES[profile][field] for profile in ("loam", "sand", "clay"))
        expressions.append(f"loam * {loam!r} + sand * {sand!r} + clay * {clay!r}")
    source = (
        "def soil_profile_row(soil_selector):\n"
        "    selector = soil_selector.clamp(min=0.0, max=2.0)\n"
        "    loam = (1.0 - selector).clamp(min=0.0)\n"
        "    clay = (selector - 1.0).clamp(min=0.0)\n"
        "    sand = 1.0 - loam - clay\n"
        "    return " + ", ".join(f"({expr})" for expr in expressions) + "\n"
    )
    return write_row_request("soil_profile_row", source, INPUTS, OUTPUTS, batch, directory,
                             turing_root=turing_root)


def socket_table(design, directory):
    return write_machine_table(design, design.chips()[NAME], "SoilProfile", directory, None,
                               fields=INPUTS, inputs=INPUTS, outputs=OUTPUTS,
                               retained={}, values={}, vectors={})
