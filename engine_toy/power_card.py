"""A machine's power card: the rear rocker, the inlet's earth and the signal common, as one circuit on the power board.

The power board (cooling_parts.fit_power) carries the machine's latch, the Nodus row `power_latch`, whose `supply`
pin today is cabled straight to the house mains, so a rear rocker reaches nothing. This card is the circuit between
the inlet and that pin:

    line      inlet line -> the rear rocker -> the supply's primary. `supply_v` is the inlet's volts while the rocker
              is ON and 0 while it is OFF; it is what the latch's `supply` pin reads, so a machine whose rocker is
              OFF has no good supply and its boards do not run.
    load      what the machine draws: `inlet_admittance_s` is the supply's load (mains_inlet_law's inlet) while the
              rocker is ON, 0 while it is OFF. The strip's circuit (power_strip_law) reads it as the outlet's load.
    earth     the inlet's earth pin bonded to CHASSIS, and the line filter's Y-capacitor from line to chassis. The
              filter sits ahead of the rocker, so it leaks whether the machine is on or not: `chassis_leak_s` is
              w C, ground_law's column of the same name.
    common    COMMON through the ground terminals' mode (lab_instrument.ground_block: 0 linked, 1 lifted,
              2 floating), published as `chassis_mode`, ground_law's column of the same name.

The rocker's start position is the card's `rocker` parameter: 1 ON, 0 OFF (HAL's, hal_panel.panel). The rocker is
the card's one panel control: its part is the machine's `<identity>.power_switch` (lab_instrument.power_switch).

What is on the card beyond this (a fuse, the latch's own law, the supply stage) is the owner's to say; nothing
here builds the card's native table (that is tools.build_machine_table, a Turing compile, as timing_card.build).
"""
import sympy as sp

import pcb
from ground_law import MODES, OMEGA
from lab_instrument import GROUND_LEAKAGE_F

NAME = "power_card"
INPUTS = ("mains_inlet_v", "load_admittance_s", "rocker", "ground_mode", "leakage_f")
OUTPUTS = ("supply_v", "inlet_admittance_s", "chassis_mode", "chassis_leak_s")
SIGNAL = pcb.Signal("f64", rate_hz=60., meaning="Power circuit scalar")


def equations():
    """The card's circuit on one turn of the power canvas."""
    inlet_v, load, rocker, mode, leakage = sp.symbols(INPUTS, real=True)
    closed = rocker > 0
    supply = sp.Piecewise((inlet_v, closed), (0, True))
    drawn = sp.Piecewise((load, closed), (0, True))
    return tuple(sp.Eq(sp.Symbol(key), value, evaluate=False) for key, value in
                 zip(OUTPUTS, (supply, drawn, mode, OMEGA * leakage), strict=True))


def parameters(*, on=True, ground_mode="linked", leakage_f=GROUND_LEAKAGE_F):
    """The card's settings as its table's parameters: the rocker's start position and the ground terminals."""
    return {"rocker": 1. if on else 0., "ground_mode": float(MODES.index(ground_mode)), "leakage_f": float(leakage_f)}


def machine(identity="", *, on=True, ground_mode="linked", leakage_f=GROUND_LEAKAGE_F):
    """The card for the machine `identity`, whose rear rocker is the part `<identity>.power_switch`.

    With no identity the card has no panel control: the rocker is then a board header, for a bench."""
    switch = pcb.Chip("switch", "sympy",
                      tuple(pcb.Pin(pin, direction, SIGNAL) for direction, pins in (("in", INPUTS), ("out", OUTPUTS))
                            for pin in pins),
                      source="power_card:equations",
                      settings={"entry": NAME, **parameters(on=on, ground_mode=ground_mode, leakage_f=leakage_f)})
    rocker = (pcb.Connector("rocker", "switch.rocker", f"{identity}.power_switch", "panel-control") if identity
              else pcb.Connector("rocker", "switch.rocker", kind="board-header"))
    connectors = [rocker, *(pcb.Connector(pin, f"switch.{pin}", kind=kind) for pin, kind in (
        ("mains_inlet_v", "mains-inlet"), ("inlet_admittance_s", "mains-inlet"),
        ("load_admittance_s", "board-header"), ("supply_v", "board-header"),
        ("chassis_mode", "ground-terminal"), ("chassis_leak_s", "ground-terminal")))]
    card = pcb.Machine(f"{identity}-power-card" if identity else "power-card", [pcb.Board("main", [switch])],
                       connectors, klass="realtime")
    pcb.plan(pcb.Bench([card]))
    return card


def layout(card):
    """Route the card's chip, its headers and its power."""
    import board_from_pcb

    routed = board_from_pcb.lay_out(card, "main")
    if routed.unrouted:
        raise ValueError(f"Power card has unrouted copper: {routed.unrouted}")
    return routed
