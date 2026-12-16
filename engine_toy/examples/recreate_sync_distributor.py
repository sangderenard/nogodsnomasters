"""Rebuild the Machine Sim sync distributor board and its native Nodus row."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import pickle
import subprocess
import sys

ENGINE = Path(__file__).resolve().parents[1]
ROOT = ENGINE.parent
TURING = ROOT / "turing"
sys.path[:0] = [str(ENGINE), str(TURING), str(TURING / "examples"), str(TURING / "examples" / "meowdoku")]

import board_from_pcb
import board_layout
import chip_programmer
import fab_process
import fab_support
import fabricator
from machine_obj import part_obj, print_atlas
from machines import Machine
import pcb
import pcb_studio
import rest_chip
import server_os
import server_parts
from studio_parts import studio_part
import sync_rows


def fabricate(machine, output):
    job = board_from_pcb.lay_out(machine, "main")
    if job.unrouted:
        raise RuntimeError(f"Unrouted connections: {job.unrouted}")
    files = output / "fabrication"
    board_layout.write(job, files)
    meshes = {
        "server": server_parts.server(),
        "programmer": chip_programmer.chip_programmer(),
        "etcher": fabricator.etcher(boards=False),
        "assembler": fabricator.assembler(boards=False),
        "winder": fabricator.winder(),
        "fume": fab_support.fume_extractor(),
        "pdu": fab_support.switched_pdu(),
    }
    bus = fab_process.FabBus()
    short = bus.stock.check(job.design)
    if short:
        raise RuntimeError(f"Fabricator stock shortfall: {short}")
    server = server_os.Server(rest_chip.fabricator_manifests(meshes), bus)
    fab_process.publish(server, job, files)
    name = job.design.name
    instructions = server_os.fab_job(server.store, name)
    (output / "fabrication.job").write_text(instructions, encoding="utf-8")
    spool = server.spooler.submit(name, instructions)
    for _ in range(10000):
        server.tick()
        if spool.state in ("done", "failed"):
            break
    board = bus.boards_in_work.get(name)
    expected = {part.ref for part in job.design.placement_components}
    if (spool.state != "done" or board is None or board.where != "done"
            or set(board.placed) != expected or set(board.soldered) != expected
            or len(board.riveted) != len(job.vias) or not board.inked):
        raise RuntimeError(f"Fabrication stopped at step {spool.at}/{len(spool.steps)}: "
                           f"{spool.log or bus.assembler.state()}")
    receipt = {
        "board": name, "size_mm": [job.design.width, job.design.height], "state": board.where,
        "steps": len(spool.steps), "simulated_seconds": bus.clock, "unrouted": len(job.unrouted),
        "parts_soldered": len(board.soldered), "holes_drilled": len(board.holes),
        "vias_riveted": len(board.riveted), "ink_dots": len(board.inked),
    }
    (output / "fabrication-result.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    with (output / "finished-board.pkl").open("wb") as stream:
        pickle.dump((job, board), stream)
    return job, board


def export_board(job, board, output):
    name = job.design.name
    parts = fab_process.workpiece_mesh(job, board, name, (0, 0, 0), (1, 0, 0), (0, 1, 0))
    entry = studio_part(name, Machine(name, "Sync distributor main board", parts=parts))
    (output / "machine-graph.json").write_text(json.dumps(entry["graph"]), encoding="utf-8")
    obj, mtl = part_obj(entry)
    (output / f"{name}.obj").write_text(obj, encoding="utf-8")
    (output / f"{name}.mtl").write_text(mtl, encoding="utf-8")
    atlas, _ = print_atlas(entry)
    if atlas:
        (output / f"{name}_print.png").write_bytes(atlas)


def lower_program(machine, output):
    chip = machine.chips()["sync"]
    batch = chip.batch
    request = sync_rows.row_request(output / "program", batch=batch, turing_root=TURING)
    compiler = ROOT / "nodus" / "tools" / "turing_row_tool_compiler.py"
    with (output / "program" / "lowering.log").open("w", encoding="utf-8") as log:
        subprocess.run([sys.executable, str(compiler), "--request", str(request)],
                       cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)

    # Nodus's table consumes one vector of simultaneous outputs per board tick.
    # The two state results are written back to their input fields for the next tick.
    schedule = pcb.schedule(machine)
    name = machine.name
    fields = (*sync_rows.SYNC_INPUTS, *sync_rows.SYNC_OUTPUTS[:-2])
    class_file = output / f"{name}.table-class.txt"
    class_file.write_text("\n".join(["nodus.table-class.v1", f"class {name}",
                                    *(f"field {column} float64 {batch}" for column in fields)]) + "\n",
                          encoding="utf-8")
    settings = sync_rows.lane_values(chip.settings, batch)
    table = ["nodus.machine-table.v1", f"machine {name}", f"frame {batch}",
             f"rate {batch / schedule.period_s:.17g}", f"class {class_file.name}",
             f"schedule {schedule.klass} {schedule.period_s:.17g} {schedule.deadline_s:.17g}",
             "tool sync program/product/nodus-row-tool-product.receipt",
             "bind sync since_next since", "bind sync last_next last",
             *(f"input {key} {key}" for key in ("sync_in", "radio_sync", "radio_channel", "test")),
             *(f"output {key} {key}" for key in sync_rows.SYNC_OUTPUTS[:-2]),
             f"value dt {schedule.period_s:.17g}", f"value since {sync_rows.IDLE:.17g}", "value last 0"]
    for column, values in settings.items():
        table.append(f"values {column} " + " ".join(map(str, values)))
    (output / "dist.machine-table.txt").write_text("\n".join(table) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    bench, _ = pcb_studio.bench()
    machine = next(machine for machine in bench.machines if machine.name == "dist")
    job, board = fabricate(machine, output)
    export_board(job, board, output)
    lower_program(machine, output)
    print(output)


if __name__ == "__main__":
    main()
