from dataclasses import asdict

import pytest

import front_panel
from front_panel_circuit import PinDrive
from panel_button import ButtonSpec, PanelButton
from panel_lighting import LEDLamp
from stock import fabricator_stock


def test_panel_button_travel_and_latching_are_independent():
    specs = [ButtonSpec(action, travel, actuator, spring, force)
             for actuator, travel, spring, force in (("logic", 0., None, None), ("solenoid", .002, 150., 20.))
             for action in ("momentary", "toggle")]
    parts = [(f"button_{index}", "button", .028 * index, 0., asdict(spec)) for index, spec in enumerate(specs)]
    parts[0][4]["lamp"] = asdict(LEDLamp(2., .010, 5.))
    job, _, _ = front_panel.lay_out("panel-buttons", parts, -.025, .025)
    assert not job.unrouted and not fabricator_stock().check(job.design, vias=len(job.vias))
    buttons = {f"SW{index + 1}": PanelButton(spec) for index, spec in enumerate(specs)}
    coil_refs = {ref for ref, button in buttons.items() if button.spec.actuator == "solenoid"}
    panel = front_panel.open_circuit(job, winding_ohms=dict.fromkeys(coil_refs, 20.))

    def header(net):
        return next(tuple(pin) for pin in job.design.nets[net] if pin[0] == "P1")

    ground, supply = map(header, ("GND", "VREF"))
    signals = [header(f"SW_button_{index}") for index in range(4)]
    pullups = {pin: PinDrive(0., 4_700., supply) for pin in signals}
    pullups[supply] = PinDrive(5., 1., ground)
    logic = {}
    for index in (0, 1):
        positive, negative = map(header, (f"D+_button_{index}", f"D-_button_{index}"))
        logic[positive] = PinDrive(3.3, 50., negative)
        logic[negative] = PinDrive(0., 1., ground)
    coils = {}
    for index in (2, 3):
        positive, negative = map(header, (f"S+_button_{index}", f"S-_button_{index}"))
        coils[positive] = PinDrive(3., 1., negative)
        coils[negative] = PinDrive(0., 1., ground)

    def read(drives):
        pins = panel.resolve(drives=drives, positions={}, button_contacts={ref: b.closed for ref, b in buttons.items()})
        return [pins[pin] < 1. for pin in signals]

    def advance(drives):
        read(drives)  # solve the coil before applying its force
        for ref, button in buttons.items():
            actuator_v = panel.pins[ref, "D+"] - panel.pins[ref, "D-"] if button.spec.actuator == "logic" else 0.
            button.advance(.050, actuator_v=actuator_v, coil_a=panel.currents.get(ref, 0.))
        return read(drives)

    assert read(pullups) == [False] * 4
    assert panel.lamps["SW1"].relative_brightness == 0.
    lamp_positive, lamp_negative = map(header, ("LED+_button_0", "LED-_button_0"))
    lamp_drive = {lamp_positive: PinDrive(5., .1, lamp_negative), lamp_negative: PinDrive(0., .1, ground)}
    assert read(pullups | lamp_drive) == [False] * 4  # the lamp doesn't actuate the button
    assert panel.lamps["SW1"].current_a == pytest.approx(.010, rel=.01)
    assert panel.lamps["SW1"].power_w == pytest.approx(.020, rel=.01)
    assert panel.display_brightness("SW1", .5) == pytest.approx(.5, rel=.01)
    assert job.panel_circuit["nets"]["LED_A_button_0"] == [["R_SW1", "2"], ["SW1", "A"]]
    assert advance(pullups | logic) == [True, True, False, False]
    assert advance(pullups | logic | coils) == [True] * 4
    assert buttons["SW1"].position_m == 0.
    assert buttons["SW3"].position_m > .001
    assert advance(pullups | logic | coils) == [True] * 4  # a held press cannot toggle twice
    assert advance(pullups) == [False, True, False, True]
    assert buttons["SW3"].position_m < .0001
    assert advance(pullups | logic | coils) == [True, False, True, False]


@pytest.mark.parametrize("action", ["momentary", "toggle"])
@pytest.mark.parametrize("travel", [0., .0015])
def test_manual_button_can_be_flush_or_have_a_stroke(action, travel):
    button = PanelButton(ButtonSpec(action, travel))
    assert button.advance(.050, hand=1.)
    assert button.advance(.050, hand=0.) == (action == "toggle")


def test_fader_track_and_motor_have_separate_header_connections():
    job, _, _ = front_panel.lay_out("fader-panel", [
        ("first", "fader", -.020, 0., {"travel_mm": 60.}),
        ("second", "fader", .020, 0., {"travel_mm": 60.}),
    ], -.055, .055)
    assert not job.unrouted and not fabricator_stock().check(job.design, vias=len(job.vias))

    def header(net):
        return next(tuple(pin) for pin in job.design.nets[net] if pin[0] == "P1")

    ground, supply, wiper, motor_a, motor_b = map(header, ("GND", "VREF", "W_first", "M+_first", "M-_first"))
    drives = {supply: PinDrive(5., .1, ground), motor_a: PinDrive(3., 1., motor_b)}
    positions = {"RF1": .7, "RF2": .1}
    circuit = front_panel.open_circuit(job, winding_ohms={"RF1": 30.})
    pins = circuit.resolve(drives=drives, positions=positions)
    assert pins[wiper] == pytest.approx(3.5, rel=.01)
    assert circuit.currents["RF1"] == pytest.approx(3. / 31.)
    circuit.resolve(drives=drives, positions=positions, open_pins={motor_a})
    assert circuit.currents["RF1"] == pytest.approx(0., abs=1e-8)
    assert circuit.pins[wiper] == pytest.approx(pins[wiper])
