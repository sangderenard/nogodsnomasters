"""The dyno cell's chip, run as its row runs it: a press on a pin, the state pins carried from call to call."""
import numpy as np
import pcb
import pytest

import dyno_cell_chip as cell
import dyno_desk

CHIP = cell.cell_card().chips()["cell"]
PERIOD = 1 / 60


def fresh():
    return {"engine": [0.] * cell.state_doubles(), "held": [0.] * len(cell.HELD)}


def turn(state, *pressed, period=PERIOD):
    """One call; the readout by name. `state` takes the state pins that came back."""
    values = {name: name in pressed for name in cell.CONTROLS}
    out = pcb.run_python_chip(CHIP, {"period_s": period, **values, **state})
    state.update(engine=out["engine"], held=out["held"])
    return dict(zip(cell.READOUT, out["readings"]))


@pytest.fixture(scope="module")
def idling():
    state = fresh()
    r = turn(state, "start")
    for _ in range(150):
        r = turn(state)
    assert r["running"] and r["rpm"] > 300.
    return {k: list(v) for k, v in state.items()}


def test_the_card_carries_the_crystal_its_timing_card_counts():
    console = dyno_desk.dyno_console()
    card, = (p.identity for p in console.parts if p.attributes.get("dyno_cell"))
    crystal, = (p for p in console.parts if p.attributes.get("timing_crystal"))
    assert crystal.identity.rpartition(".")[0] == card
    assert crystal.attributes["timing_crystal"]["frequency"] == cell.CRYSTAL == CHIP.settings["clock"]


def test_the_card_takes_its_pinout_and_every_control_of_the_console_is_wired_to_it():
    pcb.check_python_chips(cell.cell_card())
    console = dyno_desk.dyno_console()
    card, = (p.attributes["pcb_machine"] for p in console.parts if p.attributes.get("dyno_cell"))
    wired = pcb.machine_from_record(card).panel_controls()
    controls = {p.identity for p in console.parts if p.attributes.get("engine_sim")}
    assert set(wired) == controls and {w["pin"] for w in wired.values()} == set(cell.CONTROLS)


def test_an_empty_card_is_a_stopped_engine_and_a_knob_turns_one_detent_and_round():
    state = fresh()
    r = turn(state)
    assert r["rpm"] == 0. and not r["running"] and r["gear_index"] == 0.
    assert r["absorber_temperature_rear_k"] == pytest.approx(293.15)
    for name, _label, setting, low, high, detent, _unit in cell.KNOBS:
        if name == "gear":
            continue
        assert turn(state, name, period=0.)[setting] == pytest.approx(low + detent), name
        for _ in range(round((high - low) / detent) - 1):
            r = turn(state, name, period=0.)
        assert r[setting] == pytest.approx(high), name
        assert turn(state, name, period=0.)[setting] == pytest.approx(low), name


def test_the_starter_starts_it_and_stop_brings_it_to_rest_in_neutral(idling):
    state = dict(idling)
    turn(state, "gear")
    for _ in range(60):
        r = turn(state)
    assert r["gear_index"] == 1. and r["dyno_rpm"] > 0.
    r = turn(state, "stop")
    assert r["rpm"] == 0. and r["gear_index"] == 0. and not r["running"]


def test_a_cell_at_rest_is_given_back_without_being_unpacked_and_wakes_at_a_press(idling, monkeypatch):
    import engine_state

    unpack, calls = engine_state.unpack, []
    monkeypatch.setattr(engine_state, "unpack", lambda *a, **k: (calls.append(1), unpack(*a, **k))[1])
    state = fresh()
    turn(state), turn(state)                     # as built, then as given back
    del calls[:]
    bits = lambda: [np.asarray(state[pin], dtype="<f8").tobytes() for pin in ("engine", "held")]    # noqa: E731
    rest, readings = bits(), turn(state)
    for period in (PERIOD, 0., .1):
        assert turn(state, period=period) == readings and bits() == rest
    assert not calls
    cell._REST.clear()                           # the whole way round gives the same bits
    assert turn(state) == readings and bits() == rest and len(calls) == 1
    with pytest.raises(ValueError, match="period"):
        turn(state, period=float("nan"))
    r = turn(state, "load")
    assert r["brake_load_nm"] == 100. and len(calls) == 2
    turn(state, "start")
    assert turn(state)["rpm"] > 0.
    moving = dict(idling)                        # an engine that turns is never taken for one at rest
    del calls[:]
    assert turn(moving)["rpm"] > 0. and turn(moving)["rpm"] > 0. and len(calls) == 2


def test_the_brake_loads_the_drums_and_heats_its_absorber(idling):
    state = dict(idling)
    turn(state, "gear")
    for _ in range(4):
        turn(state, "throttle", period=0.)
    for _ in range(90):
        r = turn(state)
    turn(state, "load", period=0.)
    r = turn(state, "front_load")
    assert r["dyno_rear_absorbed_kw"] > 0. and r["dyno_front_absorbed_kw"] > 0.
    # the eddy brake's own steady rise at the power Engine Sim's brake absorbs
    assert r["absorber_temperature_rear_k"] - 293.15 == pytest.approx(1000. * r["dyno_rear_absorbed_kw"] / 300.)


def test_a_pull_goes_on_through_a_saved_and_reloaded_cell(idling):
    """The state pins carry the pull: a cell made anew from them every 25 calls goes through the same steps. The rpm is
    compared one call after a reload; later the idle's own irregular firing parts two runs of one cell as well."""
    after = []
    for reload in (False, True):
        if reload:
            cell._CELL.clear()
        after.append(turn({k: list(v) for k, v in idling.items()})["rpm"])
    assert after[1] == pytest.approx(after[0], rel=.02)
    for reload_every in (0, 25):
        state = {k: list(v) for k, v in idling.items()}
        turn(state, "pull")
        seen = []
        for k in range(150):
            if reload_every and k % reload_every == 0:
                cell._CELL.clear()
            r = turn(state)
            step = cell.PULL_STATES[int(r["dyno_pull_state"])]
            seen += [step] if step not in seen else []
        assert seen == ["settle", "shift", "pulling"] and r["gear_index"] == 1.
        # during a pull the cell takes no knob, and STOP ends the pull
        assert turn(state, "load", period=0.)["brake_load_nm"] == 0.
        assert cell.PULL_STATES[int(turn(state, "stop")["dyno_pull_state"])] is None


def test_the_export_names_a_descriptor_and_a_class_of_the_same_pins(tmp_path):
    record = cell.export_cell_card("house/dyno-console.card", tmp_path)
    text = (tmp_path / record["class"]).read_text()
    assert (tmp_path / record["descriptor"]).read_text().startswith("NODUSPYROW")
    for name in cell.CONTROLS:
        assert f"field {name} uint8 1" in text
    assert f"field readings float64 {len(cell.READOUT)}" in text and np.all([len(n) < 32 for n in cell.CONTROLS])
