"""The studio flash set as boards: camera X-sync -> flash pack -> head, and the head's light into one Studio light.

This replaces Studio's flash window (a 10 ms on/off gain, `flash_duration_s` for photos) with the circuit that
makes one: the camera's shutter closes its X-sync contact when the shutter is fully open; the pack fires its bank
through the head cable on that edge; the head's tube power, through the head's reflector, is the light Studio
integrates. Each Studio control is ported onto a part of this set one at a time (PORTS below); until a control is
ported, Studio keeps its own.

Managed dt: the pack's table runs at the exposure's substep. Studio's photo program cuts the exposure on a 0.1 ms
grid; the pack steps at 50 us (two steps a grid cell), which its law holds to within 2% of a 2 us step. While the
tube is dark nothing changes, so the exposure program's interval splitting (it cuts only where a light's level
changes) costs nothing between flashes.
"""
from __future__ import annotations

import pcb
from pcb import Board, Bench, Cable, Chip, Connector, Machine, Pin, Signal, Trace

#: the pack's substep: 50 us, two to Studio's 0.1 ms exposure grid
STEP_HZ = 20000.0

SYNC = Signal("f64", 1, 1, STEP_HZ, "contact")             # 1 closed, 0 open (the X-sync contact)
HEAD = Signal("f64", 1, 1, STEP_HZ, "tube-power")          # watts into the head's tube, down the head cable
LIGHT = Signal("f64", 1, 1, STEP_HZ, "radiant-power")      # watts out of the head's reflector
STATE = Signal("f64", 6, 1, STEP_HZ, "pack-state")         # v, i, firing, trigger_last, energy, (spare)
PANEL = Signal("f64", 3, 1, STEP_HZ, "panel")              # ready, v_set, capacitance: the READY lamp and meter


def camera(name="camera"):
    shutter = Chip("shutter", "sympy", (
        Pin("x_sync", "out", SYNC),
    ), source="camera_shutter", settings={"exposure_s": 1 / 125, "sync": "X"})
    return Machine(name, [Board("main", [shutter])], [Connector("x_sync", "shutter.x_sync", kind="pc-sync")],
                   klass="realtime")


def flash_pack(name="pack"):
    pack = Chip("bank", "sympy", (
        Pin("sync", "in", SYNC),
        Pin("state", "state", STATE),
        Pin("head", "out", HEAD),
        Pin("panel", "out", PANEL),
    ), source="flash_pack_law", settings={"power_stops": 0.0, "test": 0.0})
    board = Board("main", [pack], [Trace("bank.state", ("bank.state",))])
    return Machine(name, [board], [
        Connector("sync", "bank.sync", kind="pc-sync"),
        Connector("head_a", "bank.head", kind="flash-head"),
    ], klass="realtime")


def flash_head(name="head", studio_light=0):
    tube = Chip("reflector", "sympy", (
        Pin("tube", "in", HEAD),
        Pin("light", "out", LIGHT),
    ), source="flash_head_law", settings={"efficiency": 0.5, "reflector": "standard 7 in", "studio_light": studio_light})
    return Machine(name, [Board("main", [tube])], [
        Connector("cable", "reflector.tube", kind="flash-head"),
        Connector("light", "reflector.light", kind="studio-light"),
    ], klass="realtime")


def bench() -> Bench:
    return Bench([camera(), flash_pack(), flash_head()], [
        Cable("camera.x_sync", "pack.sync"),
        Cable("pack.head_a", "head.cable", circuit=True),   # the head cable is the tube's circuit, not a queue
    ])


#: Studio's controls, ported onto the set one at a time: (control, where it is today, the part that takes it over,
#: done). Order: the flash itself first (its timing and its energy), then what shapes the light, then the exposure.
PORTS = (
    ("Fire flash in Phong / stage programmer FLASH key", "trigger_grid_bridge.pulse (a 10 ms window)",
     "pack TEST button and the camera's X-sync into the pack's SYNC", False),
    ("camera_trigger_timing.flash_duration_s", "marble_photo.py, agent API only",
     "the discharge itself: t.5 from POWER, the tube and the bank", False),
    ("camera_trigger_timing.shop_cutoff_lead_s", "marble_photo.py",
     "the camera's shutter: X-sync closes when the shutter is fully open", False),
    ("Key/fill/... strength sliders (flash share)", "studio_scene_builder roleStrength",
     "pack POWER (stops, 0 .. -6) per head outlet", False),
    ("Per-light filter", "roleColor", "a gel in the head's filter holder", False),
    ("Trigger grid Mix / Delay", "RoutingGraph edges", "sync cables and a delayed slave cell", False),
    ("Modulators mod:1..3", "trigger_generators", "a sequencer driving the pack's SYNC", False),
    ("Exposure seconds / substeps / ISO", "photo-seconds / photo-substeps / photo-iso",
     "the camera's shutter speed and ISO dial; substeps from the pack's step", False),
)


if __name__ == "__main__":
    print(pcb.plan(bench()).describe())
