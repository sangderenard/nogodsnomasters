"""A serviceable autopilot and a six-gate course on the native Blank Union."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import shlex

import numpy as np

import chip_products
import drone_autopilot as autopilot
import drone_course_fabrication as fabrication
import drone_course_parts as parts
import drone_flight as flight
import pcb
from light_table_scene import Placement
from modular_assembly import AssembledMachine


AIRFRAME = f"{parts.DRONE_ID}/Airframe"
PILOT = f"{parts.DRONE_ID}/Autopilot"
CONSOLE_AT = (-2.0, 0.0, -0.85)
CONTROLS = {
    "arm": "run", "hold": "hold", "reset": "reset", "hatch": "hatch",
    "landing_gear": "legs", "sample": "collect", "fuel": "fuel",
}
FEEDBACK = ("position", "velocity", "target", "interval", "armed")
PILOT_OUTPUT = {"demand": "pilot_demand", "raw": "pilot_raw", "integrated": "pilot_integrated"}
SENSORS = tuple(dict.fromkeys(field for _, direction, field, _ in autopilot.contacts() if direction == "in"))


def _program(folder, name, fields, values, rows):
    chips = folder / "chips"
    chips.mkdir(parents=True, exist_ok=True)
    lines = ["passive", *(f"field {key} {width}" for key, width in fields.items())]
    stores = []
    offset = 0
    for key, value in values.items():
        column = np.asarray(value, dtype="<f8").ravel()
        if column.size != fields[key]:
            raise ValueError(f"{name}.{key} has {column.size} values instead of {fields[key]}")
        lines.append(f"value {key} {offset} {column.size}")
        stores.append(column.tobytes())
        offset += column.size
    relative = f"chips/{name}.program.txt"
    path = folder / relative
    path.write_text("\n".join([*lines, *rows]) + "\n", encoding="utf-8")
    path.with_suffix(".f64").write_bytes(b"".join(stores))
    return relative


def _pilot_program(folder, receipt, output_widths):
    _, ins, outs = autopilot.LAWS[autopilot.LAW]
    fields = {field: int(np.prod(shape)) for field, shape in {**ins, **outs}.items() if field != "memory"}
    fields.update({field: output_widths[field] for field in SENSORS})
    fields["elapsed"] = 1
    # The prior tick's integrated error is the fitted CPU's memory.
    bindings = " ".join(f"{name} {name if name != 'memory' else 'integrated'}" for name in (*ins, *outs))
    return _program(folder, "autopilot", fields, {"integrated": np.zeros(3)},
                    ["in " + " ".join((*FEEDBACK, *SENSORS)), f"law {json.dumps(receipt)} {bindings}",
                     "out " + " ".join(PILOT_OUTPUT)])


def _flight_program(folder, origin, course, pose_ids):
    inputs = flight.row_inputs(len(course))
    outputs = flight.ROW_OUTPUTS
    pins = tuple(
        pcb.Pin(name, direction, pcb.Signal("f64", lanes=width, rate_hz=autopilot.RATE))
        for direction, columns in (("in", inputs), ("out", outputs)) for name, width in columns.items()
    )
    chip = pcb.Chip("flight", "python", pins, source="drone_flight:dt_step")
    relative = "chips/drone-flight.pyrow"
    source = folder / "chips" / "drone_flight.py"
    source.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(flight.__file__), source)
    (folder / relative).write_text(pcb.python_row_descriptor(chip, parts.DRONE_ID, str(source)), encoding="utf-8")
    initial = {"origin": origin, "course": course, "stored_charge": flight.INITIAL_CHARGE}
    published = tuple(field for field in outputs if field != "poses")
    return _program(folder, "airframe", {**inputs, **outputs}, initial,
                    ["message branch_v 8 0", "in " + " ".join((*PILOT_OUTPUT.values(), "stored_charge")),
                     f"python {json.dumps(relative)}", "out " + " ".join(published),
                     "poses poses " + " ".join(map(str, pose_ids))])


def _placement(name, machine, at):
    document = machine.build_graph()
    return Placement(name, AssembledMachine(name, machine.label, machine.note, document), tuple(at))


class level:  # blank_map --room drone_course
    """The course is authored as one Blank Union room with placed machines."""

    def __init__(self, at, products):
        if products is None:
            raise ValueError("The course needs the compiled drone autopilot product")
        self.at = np.asarray(at, dtype=float)
        self.products = Path(products)
        self.players = []
        self.start = self.at + parts.START
        console_at = self.at + CONSOLE_AT
        self.fitted = fabrication.fabricate()
        self.placements = [
            _placement(parts.DRONE_ID, parts.airframe(self.fitted), self.start),
            _placement(parts.COURSE_ID, parts.course(), self.at),
            _placement(parts.CONSOLE_ID, parts.console(), console_at),
        ]
        self.spawn_camera = (*tuple(console_at + (0., 1.64, 1.40)),
                             *tuple(console_at + (0., 1.015, .11)), 58., 1.64)

    def seat(self, first_pose):
        groups = flight.pose_groups()
        self.pose_ids = range(first_pose, first_pose + len(groups))
        self.part_poses = {leaf: pose for group, pose in zip(groups, self.pose_ids, strict=True) for leaf in group}
        return self.pose_ids.stop

    def pose_of(self, identity):
        if not identity.startswith(parts.DRONE_ID + "/"):
            return 0
        return self.part_poses.get(identity.rsplit(".", 1)[-1].rsplit("/", 1)[-1], self.pose_ids.start)

    def meshes(self):
        return ()

    def screens(self):
        return ()

    def shown(self, identity, first_panel):
        return None

    def items(self):
        return ()

    def solids(self):
        console = np.asarray(CONSOLE_AT)
        yield 0, console + (-.33, 0., -.24), console + (.33, 1.17, .21)

    def records(self, folder, graph, drawn, controls):
        folder = Path(folder)
        self.fitted.write(folder / "autopilot-card")
        room = np.asarray(parts.gate_records(), dtype=float)
        room[:, :3] += self.at
        flight_program = _flight_program(folder, self.start, room, self.pose_ids)
        pilot_program = _pilot_program(folder, chip_products.install(self.products, folder, autopilot.LAW), flight.ROW_OUTPUTS)
        q = json.dumps
        mounted = [n for n in graph["nodes"] if n["identity"].startswith(parts.DRONE_ID + "/") and n.get("cpu_socket")]
        if len(mounted) != 1 or mounted[0].get("fab_revision") != self.fitted.board.fabrication_key:
            raise ValueError("The drone needs the inspected CPU card in its bay")
        yield f"map_machine_capsule {q(parts.DRONE_ID)}"
        yield f"map_chip_machine {q(parts.DRONE_ID)} {q(AIRFRAME)} {q(flight_program)}"
        yield f"map_chip_machine {q(parts.DRONE_ID)} {q(PILOT)} {q(pilot_program)}"
        leads = [*((AIRFRAME, name, PILOT, name, "newest") for name in (*FEEDBACK, *SENSORS)),
                 *((PILOT, name, AIRFRAME, target, "newest") for name, target in PILOT_OUTPUT.items()),
                 (AIRFRAME, "battery_charge", AIRFRAME, "stored_charge", "newest"),
                 (AIRFRAME, "poses_out", "walker", "edits", "poses"),
                 ("mains", "load", AIRFRAME, "branch_v", "packet:8")]
        for *ends, fifo in leads:
            yield "map_chip_cable " + " ".join(map(q, ends)) + f" {fifo}"
        for field, command in CONTROLS.items():
            leaf = f"{parts.CONSOLE_ID}.button_{field}"
            found = [line for line in controls if (words := shlex.split(line))[2].endswith("/" + leaf)]
            if len(found) != 1:
                raise ValueError(f"{leaf} has {len(found)} hand controls")
            yield found[0]
            yield f"map_chip_control {q(shlex.split(found[0])[2])} {q(AIRFRAME)} {q(command)} 3 1 0 0"
