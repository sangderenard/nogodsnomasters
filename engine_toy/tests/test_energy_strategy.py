import itertools

import pytest

import pcb
import energy_strategy as es


def run(service, price, load_w, fuel_l, *, l_per_kwh=.27, plant_kw=500., offer=(0., 0.), state=None,
        answered=0, market=0., delivered=0., period=3600.):
    state = state or [0, 0., 0., 0., 0., 0]
    out = es.strategy(period, service, price, l_per_kwh, plant_kw, offer[0], offer[1], load_w,
                      fuel_l, 265., answered, market, delivered, *state)
    return out, list(out[9:])


def test_card_pinout_matches_the_function():
    pcb.check_python_chips(es.strategy_card("estate/energy-controller/strategy"))


@pytest.mark.parametrize("service,price,load_kw,fuel_l", itertools.product(
    (.10, .30, .60), (.60, 1.10, 2.50), (0., 120., 449., 700.), (0., 50., 757.)))
def test_mode_follows_the_cheaper_source_and_the_plant_limits(service, price, load_kw, fuel_l):
    out, _ = run(service, price, load_kw*1e3, fuel_l)
    mode, plant_w, grid_w, grid_rate, plant_rate = out[:5]
    assert plant_w+grid_w == pytest.approx(load_kw*1e3)
    assert out[5] <= fuel_l
    if mode != es.GRID:
        assert fuel_l > 265.*.25 and plant_rate < grid_rate*(1-es.HYSTERESIS)
    if mode == es.ISLAND:
        assert grid_w == pytest.approx(0.) and load_kw <= 500.*.9
    if mode == es.PARALLEL:
        assert load_kw > 500.*.9 and plant_w == pytest.approx(500e3*es.ECONOMIC_LOAD)
    if fuel_l > 265.*.25 and plant_rate < grid_rate*(1-es.HYSTERESIS):
        assert mode != es.GRID


@pytest.mark.parametrize("assumed,paid", ((1.10, 1.32), (1.10, .90), (1.40, 1.40)))
def test_resupply_records_the_cost_of_its_price_assumption(assumed, paid):
    state, fuel, burned = None, 757., 0.
    for _ in range(3):
        out, state = run(.60, assumed, 180e3, fuel, state=state)
        burned += fuel-out[5]
        fuel = out[5]
    out, state = run(.60, assumed, 0., fuel, state=state, answered=1, market=paid, delivered=757.-fuel, period=1.)
    assert out[7] == pytest.approx(burned*(paid-assumed)) and out[8] == pytest.approx(out[7])
    assert out[5] == pytest.approx(757.)
    again, _ = run(.60, assumed, 0., out[5], state=state, answered=1, market=paid, period=1.)
    assert again[7] == 0.      # one delivery is counted once
