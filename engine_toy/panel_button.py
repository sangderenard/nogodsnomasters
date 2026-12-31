"""Contact action, cap travel and actuator are independent panel choices."""

from dataclasses import dataclass
from math import exp, isfinite


@dataclass(frozen=True)
class ButtonSpec:
    action: str = "momentary"
    travel_m: float = 0.
    actuator: str = "hand"
    spring_n_per_m: float | None = None
    solenoid_n_per_a2: float | None = None
    response_s: float = .015
    contact_ohms: float = .05
    logic_threshold_v: float = 2.
    logic_input_ohms: float = 10_000.

    def __post_init__(self):
        if self.action not in ("momentary", "toggle") or self.actuator not in ("hand", "logic", "solenoid"):
            raise ValueError("Choose a button action and a hand, logic, or solenoid actuator")
        if (not isfinite(self.travel_m) or self.travel_m < 0. or not isfinite(self.response_s) or
                self.response_s <= 0. or not isfinite(self.contact_ohms) or self.contact_ohms <= 0.):
            raise ValueError("Invalid button travel, response time or contact resistance")
        if self.actuator == "logic" and self.travel_m:
            raise ValueError("A logic actuator has no mechanical stroke")
        if self.actuator == "logic" and any(not isfinite(value) or value <= 0. for value in (
            self.logic_threshold_v, self.logic_input_ohms
        )):
            raise ValueError("A logic actuator needs a positive input threshold and impedance")
        if self.actuator == "solenoid" and (not self.travel_m or any(
            value is None or not isfinite(value) or value <= 0.
            for value in (self.spring_n_per_m, self.solenoid_n_per_a2)
        )):
            raise ValueError("A solenoid button needs a stroke, spring rate and force coefficient")


@dataclass
class PanelButton:
    spec: ButtonSpec
    position_m: float = 0.
    down: bool = False
    closed: bool = False

    def advance(self, dt, *, hand=0., actuator_v=0., coil_a=0.):
        """Update actuator position, then derive the contact from the stroke."""
        if not isfinite(dt) or dt < 0. or not 0. <= hand <= 1. or not isfinite(coil_a) or not isfinite(actuator_v):
            raise ValueError("Invalid button input")
        spec = self.spec
        travel = spec.travel_m
        if not travel:
            down = hand > .5 or (spec.actuator == "logic" and actuator_v >= spec.logic_threshold_v)
        else:
            target = hand * travel
            if spec.actuator == "solenoid":
                force = spec.solenoid_n_per_a2 * coil_a**2
                target = min(travel, max(target, force / spec.spring_n_per_m))
            self.position_m = target + (self.position_m - target) * exp(-dt / spec.response_s)
            down = self.position_m >= travel * (.45 if self.down else .65)
        if spec.action == "momentary":
            self.closed = down
        elif down and not self.down:
            self.closed = not self.closed
        self.down = down
        return self.closed
