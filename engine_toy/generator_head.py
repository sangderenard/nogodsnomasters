"""An AC generator head whose rotor is on the crank.

A portable generator has no clutch and no belt: the alternator rotor is
bolted to the crank, so its shaft load is the engine's load. The head
takes the load the house asks for (watts at rated voltage), and the crank
pays for what the windings actually deliver at the speed the engine is
really turning, plus the copper and the rotor's own losses.

Per phase the head is an EMF behind its winding resistance:

    emf      = ke * omega               (ke = rated phase volts / synchronous omega)
    Z_load   = phases * V_rated^2 / conj(S)    (a balanced constant-impedance load, S = demand_w + j demand_var)
    I        = emf / |Z_load + r_winding|
    V_phase  = I * |Z_load|
    P_out    = phases * I^2 * Re Z_load
    Q_out    = phases * I^2 * Im Z_load       (lagging vars the load takes; zero for a resistive load)
    P_copper = phases * I^2 * r_winding
    P_shaft  = (P_out + P_copper) / mechanical_efficiency
    T_shaft  = P_shaft / omega

Line-to-line voltage between two phases separated by ``phase_separation_deg``
is ``2 * V_phase * sin(separation / 2)``: 240 V on a 180 degree split-phase
head, 208 V on a 120 degree three-phase wye. Frequency is
``poles / 2 * omega / (2 pi)``.
"""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class GeneratorHeadSpec:
    identity: str
    label: str
    phases: int
    phase_separation_deg: float
    rated_w: float
    rated_phase_v: float
    poles: int
    rated_frequency_hz: float
    # copper loss at rated output, as a fraction of rated output
    copper_loss_frac: float
    # bearing, windage and core loss: shaft power in per electrical power made
    mechanical_efficiency: float

    @property
    def synchronous_omega(self) -> float:
        return 2.0 * math.pi * self.rated_frequency_hz * 2.0 / self.poles

    @property
    def ke(self) -> float:
        return self.rated_phase_v / self.synchronous_omega

    @property
    def rated_line_v(self) -> float:
        return 2.0 * self.rated_phase_v * math.sin(math.radians(self.phase_separation_deg) / 2.0)

    @property
    def winding_ohm(self) -> float:
        # at rated output and rated volts each phase carries rated_w/phases;
        # its copper loss is copper_loss_frac of that
        per_phase_w = self.rated_w / self.phases
        current_a = per_phase_w / self.rated_phase_v
        return self.copper_loss_frac * per_phase_w / (current_a * current_a)


#: 120/240 V split-phase: two 120 V legs 180 degrees apart, the portable
#: generator's own standard, 5.5 kW from a two-pole rotor at 3600 rpm.
SPLIT_PHASE_5500 = GeneratorHeadSpec(
    identity="head-5500w-split-phase-120-240",
    label="5.5 kW 120/240 V split-phase head",
    phases=2, phase_separation_deg=180.0,
    rated_w=5500.0, rated_phase_v=120.0, poles=2, rated_frequency_hz=60.0,
    copper_loss_frac=0.06, mechanical_efficiency=0.94,
)

#: The marine plant under the pond: a direct-coupled low-speed salient-pole
#: machine on the RTA96C's crank. 72 poles make 60 Hz at 100 rpm; 6.6 kV
#: line (3811 V phase) three-phase wye; 76 MW, the engine's 80 MW less the
#: head's own losses.
THREE_PHASE_MARINE_76MW = GeneratorHeadSpec(
    identity="head-76mw-three-phase-6600v-72-pole",
    label="76 MW 6.6 kV three-phase 72-pole low-speed head",
    phases=3, phase_separation_deg=120.0,
    rated_w=76_000_000.0, rated_phase_v=6600.0 / math.sqrt(3.0), poles=72,
    rated_frequency_hz=60.0,
    copper_loss_frac=0.008, mechanical_efficiency=0.985,
)

#: The plant under the glass service bay: a four-pole brushless head on the
#: C18's flywheel, 60 Hz at 1800 rpm, 480Y/277 V three-phase -- the
#: estate plant's own voltage, stepped up to the 12.47 kV backbone.
THREE_PHASE_480V_C18 = GeneratorHeadSpec(
    identity="head-500kw-three-phase-480v-4-pole",
    label="500 kW 480Y/277 V three-phase four-pole head",
    phases=3, phase_separation_deg=120.0,
    rated_w=500_000.0, rated_phase_v=277.0, poles=4, rated_frequency_hz=60.0,
    copper_loss_frac=0.025, mechanical_efficiency=0.96,
)


@dataclass
class GeneratorHeadReading:
    phase_v: float = 0.0
    line_v: float = 0.0
    frequency_hz: float = 0.0
    phase_current_a: float = 0.0
    output_w: float = 0.0
    output_var: float = 0.0
    shaft_w: float = 0.0
    shaft_torque_nm: float = 0.0


class GeneratorHead:
    """One head on one crank: demand in, delivered power and shaft load out."""

    def __init__(self, spec: GeneratorHeadSpec) -> None:
        self.spec = spec
        self.reading = GeneratorHeadReading()

    def step(self, omega: float, demand_w: float, demand_var: float = 0.0) -> GeneratorHeadReading:
        spec = self.spec
        omega = max(0.0, float(omega))
        demand_w = max(0.0, float(demand_w))
        demand_var = float(demand_var) if math.isfinite(float(demand_var)) else 0.0
        emf = spec.ke * omega
        frequency_hz = spec.poles / 2.0 * omega / (2.0 * math.pi)
        if demand_w <= 0.0 or omega <= 0.0:
            phase_v, current_a, output_w, output_var, copper_w = emf, 0.0, 0.0, 0.0, 0.0
        else:
            # Z = phases V^2 / conj(S) = phases V^2 S / |S|^2: its real part the load's resistance, its
            # imaginary part the reactance that takes the vars
            apparent2 = demand_w * demand_w + demand_var * demand_var
            load_r = spec.phases * spec.rated_phase_v ** 2 * demand_w / apparent2
            load_x = spec.phases * spec.rated_phase_v ** 2 * demand_var / apparent2
            current_a = emf / math.hypot(load_r + spec.winding_ohm, load_x)
            phase_v = current_a * math.hypot(load_r, load_x)
            output_w = spec.phases * current_a * current_a * load_r
            output_var = spec.phases * current_a * current_a * load_x
            copper_w = spec.phases * current_a * current_a * spec.winding_ohm
        shaft_w = (output_w + copper_w) / spec.mechanical_efficiency
        self.reading = GeneratorHeadReading(
            phase_v=phase_v,
            line_v=2.0 * phase_v * math.sin(math.radians(spec.phase_separation_deg) / 2.0),
            frequency_hz=frequency_hz,
            phase_current_a=current_a,
            output_w=output_w,
            output_var=output_var,
            shaft_w=shaft_w,
            shaft_torque_nm=shaft_w / omega if omega > 0.0 else 0.0,
        )
        return self.reading
