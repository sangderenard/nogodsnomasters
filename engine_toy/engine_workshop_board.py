"""Fabricator design and programmer notebooks for a fitted generator.

A CARD IS A THING FROM THE FABRICATOR. This design declares two chips and
their copper. Each notebook is submitted to the chip programmer separately.
"""

from dataclasses import asdict
from inspect import getsource
import json
from pathlib import Path

import numpy as np

import pcb
from engine_abi import engine_graph_abi
from engine_workshop import model_from_manifest


def starter_contacts(start, requested):
    """Decode the two edges of a binary run contact and retain its position."""
    run = np.where(start >= 0.5, 1.0, 0.0)
    engage = run * (1.0 - requested)
    release = requested * (1.0 - run)
    return engage, release, run, requested + engage - release


ENGINE_READINGS = ("rpm", "crank_angle_deg", "running", "phase_v", "line_v",
                   "frequency_hz", "output_w", "fuel_frac")


def design(work_order):
    """Fit the work order's engine topology and size the internal state pin."""
    model = model_from_manifest(work_order)
    abi = engine_graph_abi(model)
    signal = pcb.Signal("f64", rate_hz=60.)
    starter = pcb.Chip("starter", "python", (
        pcb.Pin("start", "in", signal),
        pcb.Pin("requested", "state", signal),
        pcb.Pin("engage", "out", signal),
        pcb.Pin("release", "out", signal),
        pcb.Pin("run", "out", signal),
    ), source="engine_workshop_board:starter_contacts")
    engine = pcb.Chip("engine", "python", (
        *(pcb.Pin(name, "in", signal) for name in ("period_s", "demand_w", "run", "engage", "release")),
        *(pcb.Pin(name, "out", signal) for name in ENGINE_READINGS),
        pcb.Pin("engine", "state", pcb.Signal("f64", abi.state_stride, rate_hz=60., meaning="Engine Sim state")),
    ), source="engine_workshop_board:engine_core")
    traces = [pcb.Trace(f"starter.{name}", (f"engine.{name}",)) for name in ("engage", "release", "run")]
    connectors = [pcb.Connector("start", "starter.start", kind="board-header")]
    connectors.extend(pcb.Connector(name, f"engine.{name}", kind="board-header")
                      for name in ("period_s", "demand_w", *ENGINE_READINGS))
    machine = pcb.Machine(model.identity, [pcb.Board("generator", [starter, engine], traces)], connectors)
    pcb.schedule(machine)
    return machine, abi


ENGINE_CONFIGURATION = '''from engine_cycle_sim import EngineCycleSim
from engine_workshop import model_from_manifest
from engine_abi import engine_graph_abi
from engine_state import pack, unpack
from generator_engine_chip import advance_generator, generator_readings
import numpy as np

MODEL = model_from_manifest({work_order})
ABI = engine_graph_abi(MODEL)
'''


# The programmer notebook supplies MODEL and ABI from the work order.
# The live simulator is local, and its retained state crosses the declared pin.
def engine_core(period_s, demand_w, run, engage, release, engine):
    """Advance the fitted engine using the board's configured model and retained span."""
    sim = EngineCycleSim(MODEL)
    sim.stop()
    if np.any(engine):
        unpack(sim, ABI, engine)
    running_contact = run[0] != 0.0
    advance_generator(sim, period_s[0], running_contact, engage[0] != 0.0, release[0] != 0.0, demand_w[0])
    readings, _var = generator_readings(sim, running_contact)
    rpm, angle, running, phase, line, frequency, power, fuel = readings
    return (np.array([rpm]), np.array([angle]), np.array([float(running)]), np.array([phase]),
            np.array([line]), np.array([frequency]), np.array([power]), np.array([fuel]), pack(sim, ABI))


def write_notebooks(machine, work_order, directory, turing_root):
    """Publish each chip's source with its own pins and extraction contract."""
    import yaml

    from compile_contract import contract
    from hot_light_rows import write_row_request

    directory = Path(directory)
    for chip in machine.chips().values():
        entry = chip.source.rpartition(":")[2]
        inputs = [pin.name for direction in ("in", "state") for pin in chip.pins if pin.direction == direction]
        outputs = [pin.name if pin.direction == "out" else f"{pin.name}_next"
                   for direction in ("out", "state") for pin in chip.pins if pin.direction == direction]
        shapes = {name: [pin.signal.stride] for pin in chip.pins
                  for name in (pin.name, f"{pin.name}_next")}
        source = ("import numpy as np\n\n" + getsource(starter_contacts) if chip.name == "starter" else
                  ENGINE_CONFIGURATION.format(work_order=repr(work_order)) + "\n\n" + getsource(engine_core))
        folder = directory / chip.name
        request_path = write_row_request(entry, source, inputs, outputs, chip.batch, folder,
                                         shapes=shapes, turing_root=turing_root)
        request = json.loads(request_path.read_text(encoding="utf-8"))
        extraction_path = Path(request.pop("extraction_contract"))
        extraction = yaml.safe_load(extraction_path.read_text(encoding="utf-8"))
        if chip.name == "engine":
            policy = contract(full_native=True).with_sources([
                (name, Path(__file__).parent / f"{name}.py") for name in (
                    "engine_cycle_sim", "engine_workshop", "engine_abi", "engine_state", "generator_engine_chip",
                )
            ])
            abi = policy.program_abi.receipt()
            abi["values"].extend(extraction["program_abi"]["values"])
            extraction.update(execution=policy.execution.receipt(), program_abi=abi,
                              sources=policy.sources_receipt())
        extraction["roots"] = {"repository": [str(turing_root)], "authored": [str(folder.resolve())]}
        # Record field order determines the ABI's derived table column order.
        (folder / "extraction-contract.yaml").write_text(yaml.safe_dump(extraction, sort_keys=False), encoding="utf-8")
        (folder / "source.py").write_text(request.pop("source_text"), encoding="utf-8")
        del request["output_dir"]
        (folder / "request.json").write_text(json.dumps(request, indent=2) + "\n", encoding="utf-8")


def prepare(work_order_path, directory, turing_root):
    """Prepare the routed board, exact Fabricator job files and programmer inputs."""
    from board_from_pcb import lay_out
    import board_layout
    from schematic_sheets import pinout_sheet

    directory = Path(directory)
    work_order = json.loads(Path(work_order_path).read_text(encoding="utf-8"))
    machine, abi = design(work_order)
    layout = lay_out(machine, machine.boards[0].name)
    if layout.unrouted:
        raise ValueError(f"{machine.name} has unrouted copper: {layout.unrouted}")
    board_layout.write(layout, directory / "fabrication")
    (directory / "board.json").write_text(json.dumps(asdict(machine), indent=2) + "\n", encoding="utf-8")
    (directory / "pinout.svg").write_text(pinout_sheet(machine), encoding="utf-8")
    write_notebooks(machine, work_order, directory / "chips", turing_root)
    return machine, layout, abi
