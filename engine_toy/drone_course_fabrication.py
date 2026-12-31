"""Build the course autopilot card on the installed Fabricator line."""

from dataclasses import dataclass, replace
import json
from pathlib import Path

import numpy as np

import board_from_pcb
import board_layout
import drone_autopilot
from fab_chips import drill_hits
from fab_process import Workpiece, workpiece_mesh


@dataclass
class FabricatedCard:
    job: board_layout.Job
    board: Workpiece
    inspection: dict
    files: dict[str, str]

    def write(self, folder):
        """Package files and inspection for this same pickup workpiece."""
        folder = Path(folder)
        board_layout.write(self.job, folder)
        receipt = json.dumps(self.inspection, indent=2) + "\n"
        (folder / "fabrication-receipt.json").write_text(receipt, encoding="utf-8")


def _inspect_socket(job, pinout):
    """Check each contact against the routed copper and the drilled underside."""
    top = {int(pad[1]): pad for pad in job.pads if pad[0] == "U1"}
    bottom = {int(pad[1]): pad for pad in job.pads if pad[0] == "J1"}
    active = {contact["pad"]: contact["name"] for contact in pinout["contacts"]}
    optional = set(pinout["optional"])
    if set(top) != set(active) | optional or set(bottom) != set(active) or set(active) & optional:
        raise RuntimeError("The socket's routed pads differ from its pinout")
    for number, pad in top.items():
        if (pad[5] or pad[6] != (number == 1) or pad[7] != active.get(number, "")
                or board_layout.surface(job, "U1", str(number)) != (0, pad[4], pad[4], True)):
            raise RuntimeError(f"Socket contact {number} has the wrong top-face plating or allocation")
    for number, pad in bottom.items():
        if (pad[5] or pad[7] != active[number]
                or board_layout.surface(job, "J1", str(number)) != (1, pad[4], pad[4], True)):
            raise RuntimeError(f"Harness landing {number} has the wrong bottom-face plating or conductor")

    _, trace_width, gap = board_layout.rules(job.design)
    for number in sorted(optional):
        _, _, x, y, size, *_ = top[number]
        half = size / 2 + gap
        for layer, (ax, ay), (bx, by), net in job.traces:
            ink = trace_width / 2
            if (max(ax, bx) + ink >= x - half and min(ax, bx) - ink <= x + half
                    and max(ay, by) + ink >= y - half and min(ay, by) - ink <= y + half):
                raise RuntimeError(f"Expansion contact {number} crosses {net} copper on layer {layer}")
        for vx, vy, net in job.vias:
            radius = board_layout.VIA_PAD / 2
            if abs(vx - x) <= half + radius and abs(vy - y) <= half + radius:
                raise RuntimeError(f"Expansion contact {number} crosses a {net} via")
        for ref, pad_number, px, py, width, drill, _square, _net in job.pads:
            surface = board_layout.surface(job, ref, pad_number)
            if surface is not None and surface[0] == 0:
                continue
            w, h = surface[1:3] if surface is not None else (max(width, drill),) * 2
            if abs(px - x) <= half + w / 2 and abs(py - y) <= half + h / 2:
                raise RuntimeError(f"Expansion contact {number} crosses underside pad {ref}.{pad_number}")


def fabricate(folder=None):
    """Spool the routed board, then take the actual drilled and soldered pickup workpiece."""
    from card_diagnostic_bench import diagnostic_fabricator

    layout = drone_autopilot.card()
    pinout = drone_autopilot.pinout()
    _inspect_socket(layout, pinout)
    server = diagnostic_fabricator()
    order, short = server.fabricate(layout)
    if short:
        raise RuntimeError(f"{layout.design.name} stock shortfall: {short}")
    for _ in range(4000):
        server.tick(15.0)
        if order.state in {"done", "failed"}:
            break
    bus = server.bus
    if order.state != "done" or len(bus.finished_outputs) != 1:
        raise RuntimeError(f"{layout.design.name} fabrication ended in {order.state}: {order.log}")
    (board,) = bus.finished_outputs.values()
    job = bus.layout_for(board)
    expected_files = board_layout.fabrication_files(layout)
    files = {name: server.store.get(f"{board.path}/{name}") for name in expected_files}
    if files != expected_files or board.fabrication_key != board_layout.fabrication_key(files):
        raise RuntimeError("The Fabricator output differs from the ordered revision")
    expected_parts = {part.ref for part in job.design.components if part.requires_placement}
    drills = drill_hits(files[f"{job.design.name}.drl"])
    if (board.where != "done" or board.stage != "drilled"
            or set(board.placed) != expected_parts or set(board.soldered) != expected_parts
            or set(board.holes) != {(x, y) for x, y, _ in drills}
            or set(board.riveted) != {(x, y) for x, y, diameter in drills if diameter == board_layout.VIA_DRILL}):
        raise RuntimeError("The pickup workpiece lacks ordered drills, rivets, or solder joints")
    key_x, key_y = board_from_pcb.CPU_KEY_MM
    if (key_x, key_y, 3.2) not in drills:
        raise RuntimeError("The ordered mechanical socket key is missing")
    inspection = {
        "state": order.state,
        "fabrication_key": board.fabrication_key,
        "width_mm": job.design.width,
        "height_mm": job.design.height,
        "key_mm": [key_x, key_y],
        "key_diameter_mm": 3.2,
        "pinout": pinout,
        "soldered": sorted(board.soldered),
        "holes": len(board.holes),
        "riveted": len(board.riveted),
        "output": bus.output_manifest(),
    }
    result = FabricatedCard(job, board, inspection, files)
    if folder is not None:
        result.write(folder)
    return result


def fit(result, identity, origin, u, v):
    """Mount the pickup workpiece with its top face normal to u × v."""
    from printed_parts import _circle

    # Pickup ends assembly. The assembler's stage remains "drilled" for firmware reporting.
    pickup = replace(result.board, stage="finished")
    parts = workpiece_mesh(result.job, pickup, identity, origin, u, v)
    laminate = parts[0]
    hw, hh, ht = laminate.half_extent_m
    across, up, _ = np.asarray(laminate.attributes["box_axes"])
    key_mm = result.inspection["key_mm"]
    x, y = np.asarray(key_mm) * 1e-3 - (hw, hh)
    radius = result.inspection["key_diameter_mm"] * 0.5e-3
    outline = ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))
    laminate.attributes.update(
        shape="panel", panel_thickness_m=2 * ht,
        panel_corners_m=[(a * across + b * up).tolist() for a, b in outline],
        panel_holes_m=[[(a * across + b * up).tolist() for a, b in _circle(x, y, radius, 12)]],
        fabricated=True, fab_revision=result.board.fabrication_key,
        cpu_socket=result.inspection["pinout"], key_mm=key_mm,
    )
    return parts
