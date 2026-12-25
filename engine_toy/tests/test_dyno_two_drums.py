import pytest

from engine_cycle_sim import RPM_TO_RAD_S, EngineCycleSim
from engines import get


def _cell(**settings):
    sim = EngineCycleSim(get("ldt465-multifuel-deuce"))
    sim.dyno_drums = 2
    for name, value in settings.items():
        setattr(sim, name, value)
    return sim


def test_apart_the_differential_shares_the_torque_and_conserves_power():
    sim = _cell(brake_load_nm=40.0, front_brake_load_nm=40.0)
    inertia, torque, dt = sim._dyno_inertia_kg_m2, 500.0, 1e-3
    sim._rear_drum_omega, sim._front_drum_omega = 30.0, 50.0
    shaft = sim._advance_two_drums(torque, inertia, dt)
    step = (torque * 0.5 - 40.0) / inertia * dt
    assert sim._rear_drum_omega == pytest.approx(30.0 + step) and sim._front_drum_omega == pytest.approx(50.0 + step)
    assert shaft == pytest.approx(0.5 * (sim._rear_drum_omega + sim._front_drum_omega))
    st = sim.state
    assert st.dyno_rear_torque_nm + st.dyno_front_torque_nm == pytest.approx(torque)
    # the shaft's power is the two drums' power
    assert torque * shaft == pytest.approx(st.dyno_rear_torque_nm * sim._rear_drum_omega
                                           + st.dyno_front_torque_nm * sim._front_drum_omega)
    assert st.dyno_rear_rpm == pytest.approx(sim._rear_drum_omega / RPM_TO_RAD_S)
    assert sim._dyno_absorbed_kw() == pytest.approx(st.dyno_rear_absorbed_kw + st.dyno_front_absorbed_kw)


def test_apart_the_unbraked_drum_runs_away_and_geared_together_they_cannot():
    apart = _cell(brake_load_nm=200.0)
    geared = _cell(brake_load_nm=200.0, axle_sync=True)
    inertia = apart._dyno_inertia_kg_m2
    for sim in (apart, geared):
        sim._rear_drum_omega = sim._front_drum_omega = 40.0
        for _ in range(200):
            sim._advance_two_drums(300.0, inertia, 1e-3)
    assert apart._front_drum_omega > apart._rear_drum_omega
    assert geared._front_drum_omega == geared._rear_drum_omega
    # one body: the torque less both brakes on both inertias
    assert geared._rear_drum_omega == pytest.approx(40.0 + (300.0 - 200.0) / (2.0 * inertia) * 0.2)
    assert geared._dyno_kinetic_energy_j() == pytest.approx(inertia * geared._rear_drum_omega ** 2)


def test_gearing_drums_at_two_speeds_keeps_their_angular_momentum_and_a_brake_cannot_reverse_a_drum():
    sim = _cell(axle_sync=True)
    inertia = sim._dyno_inertia_kg_m2
    sim._rear_drum_omega, sim._front_drum_omega = 10.0, 30.0
    assert sim._advance_two_drums(0.0, inertia, 1e-3) == pytest.approx(20.0)
    sim = _cell(brake_load_nm=1e9, front_brake_load_nm=1e9)
    sim._rear_drum_omega, sim._front_drum_omega = 10.0, 30.0
    assert sim._advance_two_drums(0.0, inertia, 1e-3) == 0.0


def test_one_drum_is_the_default_and_reads_no_second_drum():
    sim = EngineCycleSim(get("ldt465-multifuel-deuce"))
    assert sim.dyno_drums == 1 and not sim.axle_sync
    sim._load_omega, sim.brake_load_nm = 25.0, 80.0
    assert sim._dyno_absorbed_kw() == pytest.approx(80.0 * 25.0 / 1000.0)
    assert sim._dyno_kinetic_energy_j() == pytest.approx(0.5 * sim._dyno_inertia_kg_m2 * 625.0)


def test_a_running_cell_with_two_drums_turns_both():
    sim = _cell(axle_sync=True)
    sim.start()
    sim.gear_index, sim.throttle = 1, 0.6
    for _ in range(240):
        sim.step(1.0 / 120.0)
    st = sim.state
    assert st.dyno_rear_rpm > 0.0 and st.dyno_front_rpm == pytest.approx(st.dyno_rear_rpm)
    assert st.dyno_rpm == pytest.approx(st.dyno_rear_rpm)
