import sympy as sp

import hal_panel
import power_card


def _run(**values):
    known = {"mains_inlet_v": 118., "load_admittance_s": .004, "rocker": 1., "ground_mode": 1., "leakage_f": 2.2e-9,
             **values}
    return {str(e.lhs): float(e.rhs.subs({sp.Symbol(k, real=True): v for k, v in known.items()}))
            for e in power_card.equations()}


def test_rocker_is_in_series_with_the_line_and_the_filter_leaks_either_way():
    on, off = _run(rocker=1.), _run(rocker=0.)
    assert (on["supply_v"], on["inlet_admittance_s"]) == (118., .004)
    assert (off["supply_v"], off["inlet_admittance_s"]) == (0., 0.)
    assert on["chassis_leak_s"] == off["chassis_leak_s"] > 0 and on["chassis_mode"] == off["chassis_mode"] == 1.


def test_card_takes_the_machines_rear_rocker_and_routes():
    card = power_card.machine("hal-frames", on=False)
    assert card.panel_controls() == {"hal-frames.power_switch": {
        "board": "main", "chip": "switch", "firmware": "power_card:equations", "pin": "rocker"}}
    assert card.chips()["switch"].settings["rocker"] == 0.
    assert power_card.machine().panel_controls() == {}
    assert not power_card.layout(card).unrouted


def test_hal_starts_with_its_rear_rocker_off():
    rockers = [p for p in hal_panel.panel().parts if p.attributes.get("power_switch")]
    assert [p.attributes.get("control_position") for p in rockers] == ["OFF"]
