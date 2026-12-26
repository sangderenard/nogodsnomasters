"""Symbolic laws for the light table's electric actuator rows.

The Nodus canvas owns component order, ports, and transport. These equations
own the arithmetic; a row product must be printed and compiled from them.
The moving post returns its velocity as motor back EMF on the next scene tick.
"""

from __future__ import annotations

from dataclasses import dataclass

import sympy as sp


@dataclass(frozen=True)
class ComponentLaw:
    name: str
    inputs: tuple[str, ...]
    output: str
    equation: sp.Equality

    def source(self) -> str:
        """Print the authored SymPy right hand side for Turing's row compiler."""
        if str(self.equation.lhs) != self.output:
            raise ValueError(f"{self.name}: output disagrees with its equation")
        free = {str(symbol) for symbol in self.equation.rhs.free_symbols}
        if free != set(self.inputs):
            raise ValueError(f"{self.name}: inputs disagree with its equation: {free}")
        # Preserve the authored operand order: SymPy's default lexical order
        # turns ``a - b`` into a standalone unary negation in emitted Python.
        expression = sp.pycode(self.equation.rhs, order="none")
        imports = "import math\n" if "math." in expression else ""
        return (imports +
                f"def {self.name}({', '.join(self.inputs)}):\n"
                f"    return {expression}\n")


def _winding_rhs(voltage, emf, current, winding, inductance, dt):
    equilibrium = (voltage - emf) / winding
    return equilibrium + (current - equilibrium) * sp.exp(-winding * dt / inductance)


def component_laws() -> tuple[ComponentLaw, ...]:
    v, f, track, sense, source = sp.symbols(
        "supply_v pot_fraction track_ohm sense_ohm source_ohm", real=True)
    lower = track * f
    upper = track * (1 - f)
    loaded_lower = lower * sense / (lower + sense)
    pot = ComponentLaw(
        "post_pot", ("supply_v", "pot_fraction", "track_ohm", "sense_ohm", "source_ohm"),
        "wiper_v", sp.Eq(sp.Symbol("wiper_v"),
                          v * loaded_lower / (source + upper + loaded_lower),
                          evaluate=False))

    target_v, sensed_v, integral_v, resistance, capacitance, dt_s = sp.symbols(
        "target_v sensed_v integral_v integrator_ohm integrator_f dt_s", real=True)
    integrator = ComponentLaw(
        "post_integrator", ("target_v", "sensed_v", "integral_v",
                            "integrator_ohm", "integrator_f", "dt_s"),
        "integral_next_v",
        sp.Eq(sp.Symbol("integral_next_v"),
              integral_v + dt_s * (target_v - sensed_v) / (resistance * capacitance),
              evaluate=False))
    bridge = ComponentLaw(
        "post_bridge", ("target_v", "sensed_v", "integral_v"), "drive_v",
        sp.Eq(sp.Symbol("drive_v"), target_v - sensed_v + integral_v,
              evaluate=False))

    voltage, emf, current, winding, inductance, dt = sp.symbols(
        "drive_v back_emf_v current_a winding_ohm inductance_h dt_s", real=True)
    next_current = _winding_rhs(voltage, emf, current, winding, inductance, dt)
    winding_law = ComponentLaw(
        "post_winding", ("drive_v", "back_emf_v", "current_a", "winding_ohm",
                         "inductance_h", "dt_s"),
        "current_next_a", sp.Eq(sp.Symbol("current_next_a"),
                                 next_current, evaluate=False))

    speed, back_emf_constant, gear, lead = sp.symbols(
        "velocity_m_s back_emf_v_s_rad gear_ratio lead_m", real=True)
    back_emf = ComponentLaw(
        "post_back_emf", ("velocity_m_s", "back_emf_v_s_rad", "gear_ratio", "lead_m"),
        "back_emf_v", sp.Eq(sp.Symbol("back_emf_v"),
                            back_emf_constant * 2 * sp.pi * gear * speed / lead,
                            evaluate=False))

    torque_constant, efficiency = sp.symbols(
        "torque_n_m_a screw_efficiency", real=True)
    screw = ComponentLaw(
        "post_screw", ("current_a", "torque_n_m_a", "gear_ratio", "lead_m",
                       "screw_efficiency"),
        "force_n", sp.Eq(sp.Symbol("force_n"),
                         efficiency * 2 * sp.pi * gear * torque_constant * current / lead,
                         evaluate=False))
    # Compose the two authored laws before lowering. Nodus's current output
    # contact has one receiving edge; this gives the screw its winding current
    # in the same electrical table without introducing a Python calculation.
    drive = ComponentLaw(
        "post_drive",
        ("drive_v", "back_emf_v", "current_a", "winding_ohm",
         "inductance_h", "dt_s", "torque_n_m_a", "gear_ratio",
         "lead_m", "screw_efficiency"),
        "force_n",
        sp.Eq(sp.Symbol("force_n"),
              screw.equation.rhs.subs(current, winding_law.equation.rhs),
              evaluate=False))
    return pot, integrator, bridge, back_emf, drive


def rotary_laws() -> tuple[ComponentLaw, ComponentLaw]:
    velocity, back_emf_constant, gear = sp.symbols(
        "velocity_rad_s back_emf_v_s_rad gear_ratio", real=True)
    back_emf = ComponentLaw(
        "gimbal_back_emf", ("velocity_rad_s", "back_emf_v_s_rad", "gear_ratio"),
        "back_emf_v", sp.Eq(sp.Symbol("back_emf_v"),
                            velocity * back_emf_constant * gear, evaluate=False))
    voltage, emf, current, winding, inductance, dt = sp.symbols(
        "drive_v back_emf_v current_a winding_ohm inductance_h dt_s", real=True)
    torque_constant, efficiency = sp.symbols(
        "torque_n_m_a gear_efficiency", real=True)
    drive = ComponentLaw(
        "gimbal_drive",
        ("drive_v", "back_emf_v", "current_a", "winding_ohm",
         "inductance_h", "dt_s", "torque_n_m_a", "gear_ratio",
         "gear_efficiency"),
        "torque_nm",
        sp.Eq(sp.Symbol("torque_nm"),
              efficiency * gear * torque_constant *
              _winding_rhs(voltage, emf, current, winding, inductance, dt),
              evaluate=False))
    return back_emf, drive


def all_component_laws() -> tuple[ComponentLaw, ...]:
    return (*component_laws(), *rotary_laws())


__all__ = ["ComponentLaw", "component_laws", "rotary_laws", "all_component_laws"]
