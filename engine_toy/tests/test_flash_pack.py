"""The flash pack's law: it charges, fires, and its flashes behave like a real capacitor-discharge pack's."""
import numpy as np
import sympy as sp

import flash_pack_law as fp


def _stepper():
    eqs = [e for stage in fp.stage_laws().values() for e in stage]
    names = sorted({str(x) for e in eqs for x in e.rhs.free_symbols} - {str(e.lhs) for e in eqs})
    order = [str(e.lhs) for e in eqs]
    fns = {str(e.lhs): sp.lambdify([sp.Symbol(n, real=True) for n in names + order[:k]], e.rhs, "math")
           for k, e in enumerate(eqs)}

    def step(st):
        vals = [st[n] for n in names]
        out = {}
        for n in order:
            out[n] = float(fns[n](*vals, *[out[m] for m in order[:order.index(n)]]))
        return out
    return step


def _settle(step, st, seconds, dt):
    st = dict(st, dt=dt)
    for _ in range(int(seconds / dt)):
        o = step(st)
        st.update(v=o["v_next"], i=o["i_next"], firing=o["firing_next"], energy=o["energy_next"],
                  trigger_last=st[fp.PREVIOUS["trigger_last"]])
    return st, o


def _flash(step, st, dt=5e-6, limit=0.25):
    st = dict(st, trigger=1.0, dt=dt)
    light = []
    for _ in range(int(limit / dt)):
        o = step(st)
        light.append(o["light"])
        st.update(v=o["v_next"], i=o["i_next"], firing=o["firing_next"], energy=o["energy_next"],
                  trigger_last=st[fp.PREVIOUS["trigger_last"]])
        if len(light) > 2 and not st["firing"]:
            break
    p = np.array(light)
    return st, p, (p >= 0.5 * p.max()).sum() * dt


def test_it_charges_to_its_rating_then_reads_ready():
    step = _stepper()
    st, o = _settle(step, dict(fp.PARAMS), 3.0, 1e-3)
    assert o["ready"] == 1 and abs(st["v"] - fp.V_FULL) < 1.0


def test_a_full_power_flash_delivers_its_energy_in_about_a_250th():
    step = _stepper()
    st, _ = _settle(step, dict(fp.PARAMS), 3.0, 1e-3)
    st, light, t5 = _flash(step, st)
    assert 0.85 * fp.E_FULL < st["energy"] < fp.E_FULL
    assert 1 / 350 < t5 < 1 / 180
    assert st["firing"] == 0 and st["v"] < 0.25 * fp.V_FULL      # the arc is out, the bank spent


def test_each_stop_down_halves_the_energy_and_shortens_the_flash():
    step = _stepper()
    energies, durations = [], []
    for stops in (0.0, -1.0, -2.0, -3.0):
        st, _ = _settle(step, dict(fp.PARAMS, power_stops=stops), 3.0, 1e-3)
        st, _, t5 = _flash(step, st)
        energies.append(st["energy"])
        durations.append(t5)
    ratios = np.array(energies[1:]) / np.array(energies[:-1])
    assert np.all(np.abs(ratios - 0.5) < 0.05)
    assert all(b < a for a, b in zip(durations, durations[1:]))


def test_turning_power_down_bleeds_the_bank_and_never_overcharges():
    step = _stepper()
    st, _ = _settle(step, dict(fp.PARAMS), 3.0, 1e-3)
    st, o = _settle(step, dict(st, power_stops=-0.5), 10.0, 1e-3)
    assert o["v_set"] < fp.V_FULL and abs(st["v"] - o["v_set"]) < 0.02 * o["v_set"]


def test_the_step_holds_at_a_coarse_substep():
    step = _stepper()
    st, _ = _settle(step, dict(fp.PARAMS), 3.0, 1e-3)
    fine = _flash(step, dict(st), dt=2e-6)[0]["energy"]
    coarse = _flash(step, dict(st), dt=50e-6)[0]["energy"]
    assert abs(fine - coarse) < 0.02 * fine


def test_ready_shoe_pulse_preserves_optical_energy():
    stops = -4.
    _, voltage = fp.bank(stops)
    _, light, _ = _flash(_stepper(), dict(fp.PARAMS, power_stops=stops, v=float(voltage)))
    pulse = fp.ready_pulse(stops)
    assert np.isclose(sum(pulse) * .0001, light.sum() * 5e-6)
    assert 0. < len(pulse) * .0001 < .05
