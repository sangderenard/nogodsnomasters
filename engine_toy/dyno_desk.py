"""The control room's desk under the garage dyno: one L of worktop with three places to sit.

  * DYNO: the console for Engine Sim's test cell (engine_cycle_sim.EngineCycleSim). Every control names the setting of
    that cell it turns or the call of it that it makes (`engine_sim`), and the readout names the readings of it
    (EngineCycleState) that it shows. The garage's cell runs Engine Sim with a drum under each axle
    (`CELL`: dyno_drums 2): BRAKE LOAD is the rear drum's brake, FRONT LOAD the front's, and SYNC gears the two
    drums together (axle_sync). The cell runs on the console's own card (dyno_cell_chip, which holds these tables):
    each control is wired to the chip's pin of its name. The absorbers' temperatures (`PER_AXLE`) are not Engine
    Sim's, whose brakes are torques: the chip has them from house_lab.dyno_train's dyno_brakes.EddyCurrentBrake.
  * WRITING: clear top and a notebook, for working something out.
  * TERMINAL: a second screen and a keyboard on the return.
"""
from __future__ import annotations

from functools import cache

import connector_bin as cbin
import lab_instrument as lab
import print_labels
from dyno_cell_chip import (BUTTONS, CELL, CONTROLS, CRYSTAL, KNOBS, PER_AXLE, READINGS, READOUT, STOP,  # noqa: F401
                            cell_card, scale_labels)
from light_table_parts import _machine
from room_parts import _box

TOP = .74
DEPTH = .72
LENGTH = 2.80
RETURN = 1.75          # how far the return comes forward from the rear wall


@cache
def _cell_layout(controls):
    import board_from_pcb

    return board_from_pcb.lay_out(cell_card(parts=dict(controls)), "card")


def dyno_console():
    """The desk console: its case, its knobs (`KNOBS`), its buttons (`BUTTONS`) and the stop, in one row."""
    import cooling_parts
    from house_compute import _fit_case_board

    identity = "dyno-console"
    m = _machine(identity, "Dyno console", "Engine Sim's test cell controls and readout for the garage's 4WD dyno.")
    half, depth = (.31, .075), .20
    m.parts.extend(lab.hull(identity, half, depth))
    hx, hy, _ = lab.case_half(half, depth)
    m.parts.extend(lab.power_inlet(identity, hx - .05, lab.FOOT_HEIGHT + hy, depth, rated_w=15.))
    lab.fit_ground_block(m)
    cooling_parts.fit_power_and_cooling(m)
    front = next(p for p in m.parts if p.identity.endswith(".front_panel"))
    y, face = front.position[1], front.position[2]
    count = len(KNOBS) + len(BUTTONS) + 1
    spots = [-.252 + .504 * k / (count - 1) for k in range(count)]
    for (name, label, setting, low, high, detent, unit), x in zip(KNOBS, spots):
        parts, lines = lab.knob(identity, name, x, y, face, {
            "control_role": "dyno-setting", "setting": setting, "control_label": label,
            "control_pointer": f"{identity}.pointer_{name}", "control_step": detent,
            "control_positions": scale_labels(low, high, detent),
            "engine_sim": {"object": "EngineCycleSim", "setting": setting, "low": low, "high": high,
                           "detent": detent, "unit": unit}})
        m.parts.extend(parts)
        m.lines.extend(lines)
    for (name, label, does, latched), x in zip(BUTTONS, spots[len(KNOBS):]):
        m.parts.append(lab.push_button(identity, name, x, y, face, {
            "control_role": "dyno-command", "setting": name, "control_label": label,
            "control_positions": ["independent", "synchronised"] if latched else ["ready", "sent"],
            "engine_sim": dict(does)}, latched=latched))
    m.parts.append(cbin._lathe(f"{identity}.stop", (spots[-1], y, face), (0, 0, 1),
                               [(0, 0), (0, .016), (.022, .020), (.026, 0)], "cable-band-red", role="control-button",
                               control_role="dyno-command", setting="stop", control_label="STOP",
                               engine_sim=dict(STOP)))
    printed = [(name, label, x, .020) for (name, label, *_), x in zip((*KNOBS, *BUTTONS), spots)]
    printed.append(("stop", "STOP", spots[-1], .034))
    for name, label, x, below in printed:
        m.parts.append(print_labels.decal(f"{identity}.{name}_label", label, (x, y - below, face + .0004),
                                          (1, 0, 0), (0, 0, 1), .0042))
    m.parts.append(print_labels.decal(f"{identity}.title", "DYNO CELL", (spots[0] - .018, y + .044, face + .0004),
                                      (1, 0, 0), (0, 0, 1), .009, align="left"))
    part = {name: next(p.identity for p in m.parts if p.attributes.get("control_role") and
                       p.identity in (f"{identity}.knob_{name}", f"{identity}.button_{name}", f"{identity}.{name}"))
            for name in CONTROLS}
    # Copper from the fitted control headers to the cell and its timing gate.
    # The board's populated Y1 supplies the clock named by the package.
    job = _cell_layout(tuple(part.items()))
    _fit_case_board(m, cell_card(parts=part), f"{identity}.card", -.15, .04, job=job, dyno_cell=True)
    return m


def readout(identity, label, shows, *, pixels, width=.29, height=.18):
    """A monitor on its foot. `shows` says what is meant to be on it, `pixels` how finely; its glass is dark until
    something draws there."""
    m = _machine(identity, label, "Monitor on a weighted foot.")
    m.parts.extend((
        _box(f"{identity}.foot", (-.12, 0, -.09), (.12, .012, .09), "blackened_steel"),
        _box(f"{identity}.post", (-.02, .012, -.055), (.02, .20, -.03), "blackened_steel"),
        _box(f"{identity}.case", (-width - .015, .10, -.03), (width + .015, .13 + 2 * height, .012), "black-nylon"),
        _box(f"{identity}.glass", (-width, .115, .012), (width, .115 + 2 * height, .015), "black-nylon",
             role="monitor-glass", monitor_shows=shows, monitor_pixels=list(pixels))))
    return m


def dyno_desk():
    """The desk itself, its rear left corner at the origin: `LENGTH` along +x, the return forward at the far end."""
    m = _machine("dyno-desk", "Control room desk", "An L of worktop: the dyno console, a writing place and a terminal.")
    m.parts.extend((
        _box("dyno-desk.top", (0, TOP - .035, 0), (LENGTH, TOP, DEPTH), "studio-oak"),
        _box("dyno-desk.return", (LENGTH - DEPTH, TOP - .035, DEPTH), (LENGTH, TOP, RETURN), "studio-oak"),
        _box("dyno-desk.cable_tray", (.10, TOP - .16, .03), (LENGTH - .10, TOP - .145, .15), "galvanized-steel",
             role="cable-tray"),
        _box("dyno-desk.drawers", (1.62, .06, .05), (2.02, TOP - .035, .62), "aluminium"),
        _box("dyno-desk.notebook", (.24, TOP, .34), (.52, TOP + .014, .56), "white-enamel"),
        _box("dyno-desk.notebook_cover", (.235, TOP, .33), (.24, TOP + .015, .57), "black-nylon"),
        _box("dyno-desk.keyboard", (LENGTH - .36, TOP, 1.02), (LENGTH - .22, TOP + .022, 1.44), "black-nylon",
             role="keyboard")))
    for i, (x, z) in enumerate(((.04, .04), (.04, DEPTH - .04), (LENGTH - DEPTH + .04, RETURN - .04),
                                (LENGTH - .04, .04), (LENGTH - .04, RETURN - .04))):
        m.parts.append(_box(f"dyno-desk.leg_{i}", (x - .022, 0, z - .022), (x + .022, TOP - .035, z + .022),
                            "galvanized-steel"))
    return m


def placements(x, z):
    """The desk and what stands on it, its rear left corner at (x, z) in the room's frame."""
    import math

    from house_edit_tools import movable_stool
    from light_table_scene import Placement, yaw
    return (
        Placement("dyno_desk", dyno_desk(), (x, 0, z)),
        Placement("dyno_console", dyno_console(), (x + 1.12, TOP, z + .42)),
        Placement("dyno_readout", readout("dyno-readout", "Dyno readout", {"object": "EngineCycleSim",
                                                                         "readings": list(READINGS),
                                                                         "per_axle": list(PER_AXLE)}, pixels=(928, 576)),
                  (x + 1.12, TOP, z + .14)),
        Placement("desk_terminal", readout("desk-terminal", "Desk terminal", {"terminal": True}, width=.24, height=.15,
                                           pixels=(960, 600)),
                  (x + LENGTH - .14, TOP, z + 1.23), yaw(-math.pi / 2)),
        Placement("desk_stool", movable_stool(), (x + 1.05, 0, z + 1.02)),
    )
