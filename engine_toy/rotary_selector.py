"""Contact geometry and shaft mechanics for the panel's motorized selector."""

from dataclasses import dataclass, field
from math import copysign, isfinite, pi, sin

from servo_card import Motor


def contacts(travel, positions):
    """Conducting throw and ohms from shaft overlap, or an open gap."""
    index = round(travel * (positions - 1))
    offset = abs(travel * (positions - 1) - index)
    half_width = .38
    if offset >= half_width:
        return None
    overlap = 1. - offset / half_width
    return index, .05 / overlap


def read_active_low(voltages, ground, supply):
    """Read one asserted throw from already-solved receiver pin voltages."""
    voltages = tuple(voltages)
    span = supply - ground
    if span <= 0.:
        return None
    low = [index for index, volts in enumerate(voltages) if volts - ground <= .3 * span]
    if len(low) != 1 or not all(volts - ground >= .7 * span for index, volts in enumerate(voltages) if index != low[0]):
        return None
    return low[0]


@dataclass
class SelectorShaft:
    """Motor winding current moves a shaft against spring detents and friction.

    The torque constants are simulation parameters. The motor can be released
    between throws, and the spring determines which detent it falls into.
    """

    positions: int
    sweep_rad: float
    motor: Motor = field(default_factory=Motor)
    detent_nm: float = .022
    damping_nm_s: float = .012
    angle: float = 0.
    speed: float = 0.

    def __post_init__(self):
        if self.positions < 2 or not isfinite(self.sweep_rad) or self.sweep_rad <= 0.:
            raise ValueError("A selector needs at least two throws over a positive sweep")

    @property
    def travel(self):
        return self.angle / self.sweep_rad

    @property
    def back_emf(self):
        return self.motor.k * self.speed

    def step(self, current_a, dt):
        if not isfinite(current_a) or not isfinite(dt) or dt <= 0.:
            raise ValueError("A selector step requires finite current and positive elapsed time")
        motor = self.motor
        driven = max(-motor.clutch_nm, min(motor.clutch_nm, motor.k * current_a))
        detent = -self.detent_nm * sin(2. * pi * self.travel * (self.positions - 1))
        torque = driven + detent - self.damping_nm_s * self.speed
        if not self.speed and abs(torque) <= motor.stiction_nm:
            return
        friction = copysign(motor.friction_nm, self.speed or torque)
        speed = self.speed + (torque - friction) * dt / motor.j
        if self.speed and self.speed * speed < 0.:
            speed = 0.
        angle = self.angle + speed * dt
        self.angle = min(self.sweep_rad, max(0., angle))
        self.speed = speed if angle == self.angle else 0.
