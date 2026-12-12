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
    assert s.klass == "realtime" and s.rows[-1] == "led_driver" and s.rows.index("mcu") < s.rows.index("display_adapter")
    kinds = {c.name: c.kind for c in machine.chips().values()}
    assert kinds["ac_path"] == kinds["dc_path"] == "linear"
    assert {n for n, k in kinds.items() if k == "python"} == {
        "line_sense", "breaker", "bridge", "battery", "charger", "mcu", "display_adapter", "led_driver", "indicators"}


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


def test_each_python_chip_takes_its_pinout(machine):
    pcb.check_python_chips(machine)                       # every function's arguments are its pins, in order
    chip = machine.chips()["breaker"]
    text = pcb.python_row_descriptor(chip, machine.name, "ups_chips.py")
    assert text.splitlines()[:2] == ["NODUSPYROW 2", "MODE INTERPRETED"]
    assert 'CALLABLE "breaker"' in text and 'INPUT "line_a" Float64' in text and 'OUTPUT "tripped" UInt8' in text


def test_a_chip_whose_function_drifts_from_its_pins_is_refused(machine):
    import copy
    bad = copy.deepcopy(machine)
    chip = bad.chips()["breaker"]
    chip.pins = chip.pins + (pcb.Pin("reset", "in", pcb_ups.FLAG),)
    with pytest.raises(ValueError, match="does not take its pinout"):
        pcb.check_python_chips(bad)


def test_the_panel_reads_what_the_boards_run():
    import ups_circuit
    u = ups_circuit.UPS(ups_parts.ups("ups-1000-lfp"))
    for _ in range(16):                                  # the regulator settles over a few ticks
        u.tick(120.0, 0.5 * u.bank.watts)
    text = ups_circuit.readout_text(u)
    assert text["output_v"] == "120" and text["load_percent"] == " 50"
    for _ in range(4):
        r = u.tick(0.0, 0.5 * u.bank.watts)
    assert r["led_battery"] == 1.0 and r["led_online"] == 0.0 and ups_circuit.readout_text(u)["input_v"] == "  0"
