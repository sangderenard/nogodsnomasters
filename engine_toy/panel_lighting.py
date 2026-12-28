"""Electrical ratings for panel indicators and logical backlights."""

from dataclasses import dataclass
from math import expm1, isfinite


@dataclass(frozen=True)
class LEDLamp:
    """A declared LED operating point and its current-limiting drive."""

    forward_v: float
    rated_a: float
    supply_v: float
    ideality: float = 3.

    def __post_init__(self):
        if (any(not isfinite(value) or value <= 0. for value in (
            self.forward_v, self.rated_a, self.supply_v, self.ideality
        )) or self.supply_v <= self.forward_v):
            raise ValueError("A panel LED needs a rated current and a supply above its forward voltage")

    @property
    def series_ohms(self):
        return (self.supply_v - self.forward_v) / self.rated_a

    @property
    def saturation_a(self):
        return self.rated_a / expm1(self.forward_v / (self.ideality * .02585))

    def brightness(self, current_a):
        """Approximate relative light near the declared operating point."""
        return max(0., current_a) / self.rated_a


def powered_display_brightness(lamp_watts, rated_watts, commanded=1.):
    """Keep image content logical while the lamp power limits its intensity."""
    if not isfinite(rated_watts) or rated_watts <= 0. or not isfinite(lamp_watts) or not 0. <= commanded <= 1.:
        raise ValueError("A display needs valid lamp power, a rating and a brightness command")
    return commanded * min(1., max(0., lamp_watts / rated_watts))
