"""Compile the fitted UPS controller and front readout with Turing."""

import json
from math import acos, sin, sqrt
from pathlib import Path

from ups_chips import GLYPH_BITS, OCV_CURVES, POINT
from ups_circuit import ITERATIONS, LOAD_PF, NOMINAL_V, R_OFF
from ups_native import compile_buffers


STATE = (
    "period_remainder", "line", "load", "output", "filtered", "pass_through", "line_a", "line_w",
    "bus", "battery_a", "external_a", "soc", "ocv", "duty",
    "trip", "supply_trip", "line_sense", "out_sense", "k1", "k4", "inverter", "tap",
    "charger", "shutdown", "inverter_v", "dc_draw_a", "charge_a", "charge_w", "rect_w",
    "load_w", "power", "standby", "avr", "test", "external_v", "external_r",
    "input_v", "output_v", "output_hz", "load_percent", "battery_percent", "runtime_min", "serial",
    "online_led", "battery_led", "avr_led", "bypass_led", "fault_led",
    *(f"segment_{i}" for i in range(24)),
)
INDEX = {name: i for i, name in enumerate(STATE)}
PHASES = ("fw_prepare", "fw_ac_input", "fw_ac_output", "fw_dc_input", "fw_finish")


def _assign(chip, name, re, im=None):
    names = chip["inputs"]
    real, imag = chip["columns"][name]
    code = [f"components[{names.index(real)}] = {re}"]
    if imag:
        if im is None:
            im = "0.0"
        code.append(f"components[{names.index(imag)}] = {im}")
    return "\n".join(code)


def _probe(chip, name):
    i = chip["probes"][name]
    real = f"solution[{i}]"
    offset = chip["imaginary_offset"]
    if not offset:
        return real, "0.0"
    return real, f"solution[{i + offset}]"


def _magnitude(chip, name):
    re, im = _probe(chip, name)
    return f"({re} * {re} + {im} * {im}) ** 0.5"


def _readouts(readouts):
    """The panel's existing right-aligned SPI words, including nearest-even rounding."""
    code = []
    segment = 0
    for column, digits, fmt in readouts:
        decimals = int(fmt.split(".")[1][0]) if "." in fmt else 0
        scale = 10 ** decimals
        top = 10 ** (digits - decimals) - 1
        code.extend((
            f"shown = min(max(state[{INDEX[column]}], {-top}.0), {top}.0) * {scale}.0",
            "magnitude = abs(shown)",
            "whole = magnitude // 1.0",
            "fraction = magnitude - whole",
            "rounded = whole + (1.0 if fraction > 0.5 or (fraction == 0.5 and whole % 2.0 == 1.0) else 0.0)",
        ))
        for position in range(digits):
            place = 10 ** (digits - position - 1)
            threshold = max(10 ** decimals, place)
            code.append(f"digit = (rounded // {place}.0) % 10.0")
            # The SPI adapter retains the last digits when a sign would overrun the field.
            sign = f"shown < 0.0 and rounded < {threshold}.0"
            sign += (f" and rounded >= {max(scale, place // 10)}.0" if place > scale else " and False")
            code.append(f"word = 64.0 if {sign} else (glyphs[digit] if rounded >= {threshold}.0 or {place}.0 <= {scale}.0 else 0.0)")
            if decimals and place == scale:
                code.append(f"word = word + {POINT}.0")
            code.append(f"state[{INDEX[f'segment_{segment}']}] = word")
            segment += 1
    code.extend(f"state[{INDEX[f'segment_{i}']}] = 0.0" for i in range(segment, 24))
    return "\n".join(code)


def _firmware_stages(bank, machine, chips):
    """Lower the existing half-cycle chip order to a fixed simulation-board span."""
    chip = machine.chips()
    bridge = next(part for part in bank.components if part.kind == "BRIDGE")
    ratios = bank.ref["T1"].value
    ac, dc = chips["ac"], chips["dc"]
    settings = {name: item.settings for name, item in chip.items()}
    S = {name: f"state[{idx}]" for name, idx in INDEX.items()}
    p = settings["bridge"]
    charger = settings["charger"]
    battery = settings["battery"]
    breaker = settings["breaker"]
    sense = settings["line_sense"]
    mcu = settings["mcu"]
    stages = []
    stages.append(f"""
        {S['duty']} = min(max({S['duty']} * {p['nominal_v']} / {S['out_sense']}, 0.05), 0.95) if {S['inverter']} > 0.5 and {S['out_sense']} > 1.0 else {S['duty']}
        {S['inverter_v']} = {S['duty']} * {S['bus']} / {sqrt(2.)} if {S['inverter']} > 0.5 else 0.0
        {S['dc_draw_a']} = {S['load_w']} / {p['efficiency']} / max({S['bus']}, 1.0) if {S['inverter']} > 0.5 else 0.0
        {S['charge_a']} = min(max(({charger['charge_cv']} - {S['ocv']}) / {charger['pack_r']}, 0.0), {charger['charge_cc']}) if {S['charger']} > 0.5 else 0.0
        {S['charge_w']} = {S['charge_a']} * {charger['charge_cv']} / {charger['conversion']}
        {S['rect_w']} = {S['charge_w']} + ({S['dc_draw_a']} * max({S['bus']}, 1.0) if {S['k1']} > 0.5 and {S['inverter']} > 0.5 else 0.0) + 15.0
        {S['output']} = {S['output']} if {S['output']} != 0.0 else {NOMINAL_V}
        {S['filtered']} = max(max({S['pass_through']}, {S['line']}), 1.0) if {S['k1']} > 0.5 and {S['filtered']} <= 1.0 else max({S['filtered']}, 1.0)
    """)
    suspect = f"({S['output']} * {S['output']})"
    active = f"({S['load']} + 1e-9)"
    reactive = f"({S['load']} * {sin(acos(LOAD_PF)) / LOAD_PF})"
    divider = f"({active} * {active} + {reactive} * {reactive})"
    ac_values = {
        "line": (f"{S['line']} if {S['trip']} < 0.5 and {S['supply_trip']} < 0.5 else 0.0",),
        "load": (f"{suspect} * {active} / {divider} if {S['output']} > 1.0 else 1e6",
                 f"{suspect} * {reactive} / {divider} if {S['output']} > 1.0 else 0.0"),
        bridge.ref: (S["inverter_v"],),
        "U1.in": (f"{S['filtered']} * {S['filtered']} / {S['rect_w']} if {S['k1']} > 0.5 else 1e6",),
        "T1": (f"{ratios['boost']} if {S['tap']} > 0.0 else ({ratios['buck']} if {S['tap']} < 0.0 else {ratios['through']})",),
        "K1": (S["k1"],), "K4.line": (S["k4"],), "K4.inverter": (S["inverter"],),
        "F1": (f"1.0 - {S['trip']}",), "pass_load": ("1e6",),
    }
    stages.append("\n".join(_assign(ac, name, *value) for name, value in ac_values.items()))
    ire, iim = _probe(ac, "line_current")
    vre, vim = _probe(ac, "inlet")
    stages.append(f"""
        {S['output']} = {_magnitude(ac, 'out')}
        {S['filtered']} = max({_magnitude(ac, 'filt')}, 1.0)
        {S['pass_through']} = {_magnitude(ac, 'inlet')}
        {S['line_a']} = {_magnitude(ac, 'line_current')}
        {S['line_w']} = {vre} * {ire} + {vim} * {iim}
    """)
    dc_values = {
        "BT1.ocv": S["ocv"],
        f"{bridge.ref}.draw": f"0.0 if {S['k1']} > 0.5 else {S['dc_draw_a']}",
        "U1.out": S["charge_a"], "BT2.ocv": S["external_v"],
        "BT2.r": f"{S['external_r']} if {S['external_r']} > 0.0 else {R_OFF}",
    }
    stages.append("\n".join(_assign(dc, name, value) for name, value in dc_values.items()))
    cells_int, _ = _probe(dc, "cells_int")
    cells, _ = _probe(dc, "cells")
    bus, _ = _probe(dc, "bus")
    bus_int, _ = _probe(dc, "bus_int")
    xs, ys = OCV_CURVES[int(battery["chemistry"])]
    curve = repr(ys[-1])
    for x0, x1, y0, y1 in reversed(list(zip(xs, xs[1:], ys, ys[1:]))):
        curve = f"({y0} + {(y1-y0)/(x1-x0)} * ({S['soc']} - {x0}) if {S['soc']} <= {x1} else {curve})"
    stages.append(f"""
        {S['bus']} = {bus}
        {S['battery_a']} = ({cells_int} - {cells}) / {bank.pack_r}
        {S['external_a']} = ({bus_int} - {bus}) / ({S['external_r']} if {S['external_r']} > 0.0 else {R_OFF})
        {S['load_w']} = {S['load']} if {S['output']} > 1.0 else 0.0
        draw = {S['battery_a']} * max({S['battery_a']} / {battery['ah'] / 20.}, 1.0) ** {battery['peukert'] - 1.} if {S['battery_a']} > 0.0 else 0.95 * {S['battery_a']}
        {S['soc']} = min(max({S['soc']} - draw * {battery['dt']} / {battery['ah'] * 3600.}, 0.0), 1.0)
        {S['ocv']} = {curve} * {battery['series']}
        {S['trip']} = 1.0 if {S['trip']} > 0.5 or {S['line_a']} > {breaker['trip_factor'] * breaker['rating_a']} else 0.0
        {S['supply_trip']} = 1.0 if {S['supply_trip']} > 0.5 or {S['line_a']} > 15.0 else 0.0
        {S['line_sense']} = {S['line_sense']} + {sense['window']} * ({sense['gain']} * {S['pass_through']} - {S['line_sense']})
        {S['out_sense']} = {S['out_sense']} + {sense['window']} * ({sense['gain']} * {S['output']} - {S['out_sense']})
        line_ok = {mcu['transfer_lo']} < {S['line_sense']} and {S['line_sense']} < {mcu['transfer_hi']} and {S['test']} <= 0.0 and {S['trip']} < 0.5
        tap = (1.0 if {S['line_sense']} < {mcu['avr_boost']} else (-1.0 if {S['line_sense']} > {mcu['avr_buck']} else {S['tap']})) if {S['avr']} > 0.0 else 0.0
        tap = 0.0 if (tap > 0.0 and {S['line_sense']} > {mcu['avr_boost'] + mcu['avr_hyst']}) or (tap < 0.0 and {S['line_sense']} < {mcu['avr_buck'] - mcu['avr_hyst']}) or not line_ok else tap
        {S['tap']} = tap
        empty = {S['bus']} < {mcu['cutoff']} or {S['soc']} < 0.01
        shutdown = 1.0 if {S['power']} <= 0.0 or (not line_ok and ({S['shutdown']} > 0.5 or empty)) else 0.0
        {S['shutdown']} = shutdown
        feeds = (1.0 - shutdown) if {S['standby']} <= 0.0 or not line_ok else 0.0
        k1 = 1.0 if line_ok else 0.0
        {S['inverter']} = feeds
        {S['charger']} = k1
        {S['k1']} = k1
        {S['k4']} = (1.0 - feeds) * k1
        {S['input_v']} = {S['line_sense']} if {S['trip']} < 0.5 and {S['line_sense']} > 10.0 else 0.0
        {S['output_v']} = {S['out_sense']} if {S['out_sense']} > 10.0 else 0.0
        {S['output_hz']} = {mcu['line_hz']} if {S['out_sense']} > 1.0 else 0.0
        {S['load_percent']} = 100.0 * {S['load_w']} / {mcu['watts']}
        {S['battery_percent']} = 100.0 * {S['soc']}
        {S['runtime_min']} = {mcu['usable_wh']} * {S['soc']} * {mcu['efficiency']} / max({S['load_w']}, 1.0) * 60.0 if {S['load_w']} > 1.0 else 999.0
        {S['online_led']} = 1.0 if {S['out_sense']} > 1.0 and line_ok else 0.0
        {S['battery_led']} = 1.0 if {S['out_sense']} > 1.0 and not line_ok else 0.0
        {S['avr_led']} = 1.0 if tap != 0.0 else 0.0
        {S['bypass_led']} = 0.0
        {S['fault_led']} = 1.0 if {S['trip']} > 0.5 or shutdown > 0.5 else 0.0
        {S['serial']} = k1 + 2.0 * feeds + (4.0 if tap != 0.0 else 0.0) + 8.0 * shutdown + 16.0 * {S['trip']} + (32.0 if {S['soc']} < 0.2 else 0.0)
    """)
    stages[4] = _normalized(stages[4]) + "\n" + _readouts(bank.readouts)
    return [_normalized(stage) for stage in stages]


def source_for(bank, machine, chips):
    """The phase-selecting Python reference for the fitted code."""
    lines = ["def tick(state, control, components, solution, glyphs):"]
    for phase, stage in enumerate(_firmware_stages(bank, machine, chips)):
        lines.append(f"    if control[0] == {phase}.0:")
        lines.extend(f"        {line}" for line in stage.splitlines())
    lines.append("    return state")
    return "\n".join(lines)


def _normalized(code):
    from textwrap import dedent
    return dedent(code).strip()


def compile_firmware(ups, chips, directory, phases=PHASES):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    capacities = {"state": len(STATE), "components": max(len(c["inputs"]) for c in chips.values()),
                  "solution": max(dict(c["buffers"])["rhs"] for c in chips.values()), "glyphs": 10}
    firmware = {}
    for name, stage in zip(PHASES, _firmware_stages(ups.bank, ups.machine, chips), strict=True):
        if name not in phases:
            continue
        sockets = {field: size for field, size in capacities.items() if field == "state" or f"{field}[" in stage}
        source = "\n".join([f"def tick({', '.join(sockets)}):",
                            *(f"    {line}" for line in stage.splitlines()), "    return state", ""])
        (directory / f"{name}.tensor.py").write_text(source, encoding="utf-8")
        firmware[name] = compile_buffers(name, "tick", source, sockets, directory)
    return firmware


def initial_state(ups):
    values = {"bus": ups.fields["dc_path.bus_v"], "soc": 1.0, "ocv": ups.fields["battery.ocv"],
              "duty": .8, "line_sense": NOMINAL_V, "out_sense": NOMINAL_V, "output": NOMINAL_V,
              "filtered": NOMINAL_V, "k1": 1.0, "k4": 1.0, "power": 1.0, "avr": 1.0}
    return [values.get(name, 0.0) for name in STATE]


def link_image(ups, routines, directory):
    """Link the Turing routines into U1's single half-cycle entry point."""
    from src.compiler.ssa_llvm_backend import LLVMFunctionArtifact, compile_artifact

    # Each routine keeps its existing ordered span ABI. Only the request
    # components and solution are passed between routines in U1's RAM.
    sequence = (
        "fw_prepare", *(("fw_ac_input", "ac", "fw_ac_output") * ITERATIONS),
        "fw_dc_input", "dc", "fw_finish",
    )
    storage = {}
    bindings = {}
    modules = []
    for name in dict.fromkeys(sequence):
        product, module = routines[name]
        entry = product["entry"]
        modules.append((entry, Path(module).read_text(encoding="utf-8")))
        buffers = []
        for buffer, extent in product["buffers"]:
            if buffer == "state":
                if extent != len(STATE):
                    raise ValueError(f"{entry}: UPS state layout mismatch")
            else:
                if buffer in ("rhs", "solution"):
                    buffer = "solution"
                elif buffer not in ("components", "glyphs"):
                    buffer = f"{name}_{buffer}"
                storage[buffer] = max(storage.get(buffer, 0), extent)
            buffers.append(buffer)
        bindings[name] = (entry, buffers)

    ir = [f"declare void @{entry}(ptr, ptr)" for entry, _ in modules]
    ir += ["", "define void @ups_cycle(ptr %state) {", "entry:"]
    for buffer, extent in storage.items():
        span = f"[{extent} x double]"
        initial = "zeroinitializer"
        if buffer == "glyphs":
            initial = "[" + ", ".join(f"double {float(GLYPH_BITS[str(i)])}" for i in range(10)) + "]"
        ir.append(f"  %{buffer} = alloca {span}, align 8")
        ir.append(f"  store {span} {initial}, ptr %{buffer}, align 8")
    for name, (_, buffers) in bindings.items():
        sockets = f"[{len(buffers)} x ptr]"
        ir.append(f"  %{name}_args = alloca {sockets}, align 8")
        for index, buffer in enumerate(buffers):
            slot = f"%{name}_arg{index}"
            ir.append(f"  {slot} = getelementptr {sockets}, ptr %{name}_args, i32 0, i32 {index}")
            ir.append(f"  store ptr %{buffer}, ptr {slot}, align 8")
    for name in sequence:
        entry, _ = bindings[name]
        ir.append(f"  call void @{entry}(ptr %{name}_args, ptr null)")
    ir += ["  ret void", "}", ""]

    artifact = compile_artifact(LLVMFunctionArtifact(
        name="ups_cycle", llvm_ir="\n".join(ir), buffer_order=(), buffer_shapes=(),
        extent_order=(), shortfalls=(), linked_llvm=tuple(modules),
        needs_validation_runtime=any("@turing_validation_error(" in module for _, module in modules),
    ), directory=directory)
    image = Path(artifact.library_path)
    lines = ["nodus.ups-board.v2", f"period {ups.dt!r}"]
    lines += [f"field {name} {index}" for name, index in INDEX.items()]
    lines.append("initial " + " ".join(map(repr, initial_state(ups))))
    lines.append(f"image {json.dumps(image.name)} {json.dumps(artifact.name)}")
    return image, "\n".join(lines) + "\n"


def board_manifest(ups, chips, firmware):
    """The fitted chip sockets, initial BIOS data, and state columns."""
    lines = ["nodus.ups-board.v1", f"cycles {ITERATIONS}", f"period {ups.dt!r}"]
    lines += [f"field {name} {index}" for name, index in INDEX.items()]
    lines.append("initial " + " ".join(map(repr, initial_state(ups))))
    lines.append("glyphs " + " ".join(str(GLYPH_BITS[str(i)]) for i in range(10)))
    for name, chip in (*chips.items(), *firmware.items()):
        lines.append(f"chip {name} {json.dumps(chip['library'])} {json.dumps(chip['entry'])}")
        lines.extend(f"buffer {name} {buffer} {size}" for buffer, size in chip["buffers"])
    return "\n".join(lines) + "\n"
