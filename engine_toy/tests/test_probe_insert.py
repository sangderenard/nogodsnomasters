"""Ground-lead propagation keeps the steady component after the transient decays."""

import pytest
import sympy as sp

from probe_insert import ground_lead_equations


@pytest.fixture(scope="module")
def ground_lead_step():
    parameters = (
        "ground_lead_inductance", "ground_lead_resistance",
        "probe_input_capacitance", "probe_input_resistance", "dt",
        "source_voltage", "lead_current", "lead_voltage",
    )
    return [
        sp.lambdify(parameters, equation.rhs, modules="math")
        for equation in ground_lead_equations()
    ]


@pytest.mark.parametrize("lead_resistance", [1.0, 4.0], ids=["ringing", "overdamped"])
def test_ground_lead_settles_to_small_nonzero_state(ground_lead_step, lead_resistance):
    source_voltage = 1e-20
    input_resistance = 10.0
    steady_current = source_voltage / (lead_resistance + input_resistance)
    voltage, current = (
        step(1.0, lead_resistance, 1.0, input_resistance, 2000.0, source_voltage, 1.0, 1.0)
        for step in ground_lead_step
    )
    assert current == pytest.approx(steady_current, rel=1e-12, abs=0.0)
    assert voltage == pytest.approx(input_resistance * steady_current, rel=1e-12, abs=0.0)


def test_ground_lead_zero_step_keeps_initial_state(ground_lead_step):
    voltage, current = (
        step(1.0, 4.0, 1.0, 10.0, 0.0, 1e-20, 1.0, 2.0)
        for step in ground_lead_step
    )
    assert (voltage, current) == (2.0, 1.0)
