"""The UPS's boards: every board-crossing trace rides a ribbon conductor, and the plan orders its rows."""
import pytest

import pcb
import pcb_ups
import ups_parts


@pytest.fixture(scope="module")
def machine():
    return pcb_ups.ups_machine(ups_parts.ups("ups-1500-vrla"))


def test_the_ups_plans_as_one_realtime_table(machine):
    s = pcb.schedule(machine)
    assert s.klass == "realtime" and s.rows[-2:] == ("display_adapter", "led_driver")
    kinds = {c.name: c.kind for c in machine.chips().values()}
    assert kinds["ac_path"] == kinds["dc_path"] == "linear" and kinds["display_adapter"] == "nodus"


def test_the_idc_ribbons_are_the_meshes(machine):
    drawn = {r.name: r.part for r in machine.ribbons if r.kind == "idc"}
    assert all(drawn.values()) and len(drawn) == 4


def test_a_crossing_trace_on_no_ribbon_is_refused(machine):
    ribbon = next(r for r in machine.ribbons if r.name == "ribbon_display")
    ribbon.carries.pop("display_adapter.spi")
    with pytest.raises(ValueError, match="on no ribbon"):
        pcb.schedule(machine)
