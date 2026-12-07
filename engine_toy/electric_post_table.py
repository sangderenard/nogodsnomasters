"""First Python state class for the independent Nodus table host.

The Machine post declares the slider travel and electrical contacts. This
table records a requested height; it does not claim that a motor moved.

From the workspace root, with the Turing checkout on PYTHONPATH:
    python engine_toy/electric_post_table.py
Open http://127.0.0.1:8765/ and edit this file to live reload the table.
"""

from __future__ import annotations

import math
from light_table_parts import post_mount
from src.compiler.abstract_ui_nodus_rows import table_control, table_row, table_text
from src.common.dt_system.state_table import StateTable


class ElectricPostMountTable:
    """Stateful table for one MachineSim electric post mount request."""

    def __init__(self, state_table: StateTable | None = None):
        self.state_table = state_table if state_table is not None else StateTable()
        self.machine = post_mount()
        graph = self.machine.build_graph()
        travel = [node["travel_m"] for node in graph["nodes"]
                  if node.get("motion_group") == "height"]
        if len(travel) != 1 or len(travel[0]) != 2:
            raise ValueError("Machine post has no single declared height joint")
        self.minimum_m, self.maximum_m = map(float, travel[0])
        roles = {port["port_role"] for node in graph["nodes"]
                 for port in node.get("ports", ())}
        if not {"control-power-positive", "control-power-negative",
                "control-data-a", "control-data-b"} <= roles:
            raise ValueError("Machine post lacks its electric control contacts")
        for field, default in (("powered", False), ("requested_fraction", .5),
                               ("mode", "off"), ("scene_time_s", 0.)):
            if self.state_table.get("nodus-table", self.machine.identity, field) is None:
                self.state_table.set("nodus-table", self.machine.identity, field, default)

    def _get(self, field):
        return self.state_table.get("nodus-table", self.machine.identity, field)

    def _set(self, field, value):
        self.state_table.set("nodus-table", self.machine.identity, field, value)

    @property
    def powered(self):
        return self._get("powered")

    @property
    def requested_fraction(self):
        return self._get("requested_fraction")

    @property
    def mode(self):
        return self._get("mode")

    @property
    def scene_time_s(self):
        return self._get("scene_time_s")

    @property
    def requested_height_m(self) -> float:
        return self.minimum_m + self.requested_fraction * (self.maximum_m-self.minimum_m)

    def table_rows(self):
        return (
            table_row("post/header", "header", "Electric post mount",
                      table_text("post/identity", self.machine.identity)),
            table_row("post/power", "device", "Control power",
                      table_control("post/power/toggle", "button", destination="post/power",
                                    label="On" if self.powered else "Off")),
            table_row("post/height", "axis", "Height request",
                      table_control("post/height/axis", "axis", destination="post/height",
                                    value=self.requested_fraction, label="Travel")),
            table_row("post/reading", "note", "Requested height",
                      table_text("post/reading/value", f"{self.requested_height_m*1000:.2f} mm")),
            table_row("post/mode", "note", "Control state",
                      table_text("post/mode/value", self.mode)),
            table_row("post/time", "note", "Scene time",
                      table_text("post/time/value", f"{self.scene_time_s:.3f} s")),
        )

    def transition(self, destination: str, *, part: int, fraction: float):
        if destination == "post/power":
            self._set("powered", not self.powered)
            self._set("mode", "ready" if self.powered else "off")
        elif destination == "post/height":
            if not self.powered:
                raise RuntimeError("Turn on post control power before requesting height")
            if not 0 <= fraction <= 1:
                raise ValueError("post height fraction must be 0..1")
            self._set("requested_fraction", fraction)
            self._set("mode", "height requested")
        else:
            raise KeyError(f"unknown post table action {destination!r}")

    def tick(self, dt: float):
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError("post table tick needs positive scene dt")
        self._set("scene_time_s", self.scene_time_s + dt)


if __name__ == "__main__":
    from python_table_host import LiveTableHost, serve

    serve(LiveTableHost(__file__, "ElectricPostMountTable"))
