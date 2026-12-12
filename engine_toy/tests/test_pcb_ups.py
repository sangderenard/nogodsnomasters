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


def test_the_boards_agree_with_the_mesh(machine):
    mesh = ups_parts.ups("ups-1500-vrla")
    pcb_ups.check(mesh, machine)
    assert {c.name for c in machine.connectors} >= {"mains_in", "backed_0", "pass_through_0", "display", "serial"}


def test_every_part_on_the_cards_is_a_component():
    import ups_schematic
    for model in ups_parts.MODELS:
        mesh = ups_parts.ups(model)
        refs = {c.ref for c in ups_schematic.components_of(mesh)}
        assert {"K1", "K4", "T1", "L1", "BT1", "U1", "U2", "U3"} <= refs


def test_a_crossing_trace_on_no_ribbon_is_refused(machine):
    ribbon = next(r for r in machine.ribbons if r.name == "ribbon_display")
    ribbon.carries.pop("display_adapter.spi")
    with pytest.raises(ValueError, match="on no ribbon"):
        pcb.schedule(machine)
