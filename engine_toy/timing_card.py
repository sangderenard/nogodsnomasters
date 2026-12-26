"""The standard board timing circuit and its Fabricator inputs."""

from dataclasses import asdict
from pathlib import Path

import sympy as sp

import pcb


NAME = "timing_gate"
INPUTS = ("clock_seconds", "frequency_hz", "gate_divisor", "opportunity_index",
          "enabled", "synchronize", "last_cycle", "last_frequency", "last_run_seconds")
OUTPUTS = ("due", "give_back", "run", "elapsed", "last_cycle_next", "last_frequency_next",
           "last_run_seconds_next")
STATE = {"last_cycle_next": "last_cycle", "last_frequency_next": "last_frequency",
         "last_run_seconds_next": "last_run_seconds"}
SIGNAL = pcb.Signal("f64", rate_hz=60., meaning="Timing circuit scalar")


def equations():
    """One decision on an offered Nodus turn using the selected clock's seconds.

    `elapsed` is the board's time step: the clock's seconds since the card last let the board run, zero on a turn
    it does not run. A rebase (synchronize, a new frequency, the clock running backwards) restarts it from now.
    """
    clock, frequency, divisor, opportunity, enabled, sync, previous, old_hz, last_run = (
        sp.symbols(INPUTS, real=True)
    )
    division = sp.Max(1, sp.floor(divisor))
    gate_open = sp.And(enabled > 0, sp.Eq(sp.Mod(opportunity, division), 0))
    phase = sp.floor(clock * frequency)
    rebase = sp.Or(sync > 0, sp.Ne(frequency, old_hz), phase < previous)
    due_now = sp.And(frequency > 0, phase > previous, sp.Not(rebase))
    due = sp.Piecewise((1, due_now), (0, True))
    give_back = sp.Piecewise((0, gate_open), (1, True))
    run = sp.Piecewise((1, sp.And(due_now, gate_open)), (0, True))
    next_cycle = sp.Piecewise((phase, sp.Or(rebase, due_now)), (previous, True))
    next_frequency = sp.Piecewise((frequency, rebase), (old_hz, True))
    granted = sp.And(due_now, gate_open)
    elapsed = sp.Piecewise((clock - last_run, granted), (0, True))
    next_run = sp.Piecewise((clock, sp.Or(granted, rebase)), (last_run, True))
    return tuple(sp.Eq(sp.Symbol(key), value) for key, value in
                 zip(OUTPUTS, (due, give_back, run, elapsed, next_cycle, next_frequency, next_run), strict=True))


def machine(*, crystal_hz=None, boot=False):
    """A populated regional card, or the same circuit with an external clock input.

    The regional socket supplies seconds for the channel keyed by its fitted
    crystal. The unpopulated variant uses the carrier's clock reference.
    Set `boot` to fit the machine's field initialization BIOS on the card.
    """
    if crystal_hz is not None and (type(crystal_hz) is not int or crystal_hz <= 0):
        raise ValueError("The fitted crystal frequency must be a positive integer in Hz")
    settings = {"entry": NAME}
    if crystal_hz is not None:
        settings.update(xtal=True, clock=f"{crystal_hz / 1_000_000:g} MHz",
                        clock_channel_hz=crystal_hz)
    state_pins = tuple(STATE.values())
    gate = pcb.Chip("gate", "sympy",
                    tuple(pcb.Pin(pin, direction, SIGNAL) for direction, pins in
                          (("in", INPUTS[:-len(STATE)]),
                           ("state", state_pins),
                           ("out", OUTPUTS)) for pin in pins),
                    source="timing_card:equations", settings=settings)
    traces = [pcb.Trace(f"gate.{value}", (f"gate.{field}",))
              for value, field in STATE.items()]
    connectors = [pcb.Connector(pin, f"gate.{pin}", kind=kind) for pin, kind in (
        ("clock_seconds", "clock-socket"), ("frequency_hz", "board-header"),
        ("gate_divisor", "board-header"), ("opportunity_index", "board-header"),
        ("enabled", "board-header"), ("synchronize", "board-header"),
        ("due", "board-header"), ("give_back", "board-header"), ("run", "board-header"),
        ("elapsed", "board-header"),
    )]
    card = pcb.Machine("timing-card", [pcb.Board("main", [gate], traces)], connectors,
                       klass="realtime")
    if boot:
        card.boards[0].chips.append(pcb.Chip("boot", "bios", (), source="field_init"))
    pcb.plan(pcb.Bench([card]))
    return card


def system_clock():
    """A separate source card for carriers that take their clock from the system."""
    chip = pcb.Chip("reference", "nodus", (pcb.Pin("clock_seconds", "out", SIGNAL),),
                    source="nodus.timing.system_clock")
    return pcb.Machine("system-clock-reference", [pcb.Board("main", [chip])],
                       [pcb.Connector("clock_seconds", "reference.clock_seconds", kind="clock-socket")],
                       klass="realtime")


def layout(card):
    """Route the card's declared chips, crystal, header and feedback traces."""
    import board_from_pcb

    routed = board_from_pcb.lay_out(card, "main")
    if routed.unrouted:
        raise ValueError(f"Timing card has unrouted copper: {routed.unrouted}")
    return routed


def build(card, directory, *, installed=False):
    """Produce the routed Fabricator job and the native Nodus table from one card."""
    import board_layout
    from bench_canvas import bench_canvas
    from src.compiler.machine_product import write_machine_origin
    from tools.build_machine_table import build as build_table

    directory = Path(directory)
    routed = layout(card)
    files = board_layout.fabrication_files(routed)
    chip = card.chips()["gate"]
    state = {trace.readers[0].split(".")[1]: trace.writer.split(".")[1]
             for trace in card.boards[0].traces}
    controls = {"frequency_hz": 60., "gate_divisor": 1., "enabled": 1., "synchronize": 0.} if installed else {}
    sockets = {pin.name: {"flow": pin.direction, "column": pin.name}
               for pin in chip.pins if pin.name not in controls
               and any(port.pin == f"gate.{pin.name}" for port in card.connectors)}
    kind = card.name
    instances = {kind: kind}
    canvas, contacts, modules = bench_canvas({"instances": instances,
        "sockets": {f"{kind}/{name}": {**socket, "placement": kind} for name, socket in sockets.items()},
        "steps": [{"key": NAME, "placement": kind}]}, [])
    schedule = pcb.schedule(card)
    spec = {"stages": [{"stage": NAME, "run": "sample"}], "state": state, "sockets": sockets,
            "parameters": {**dict.fromkeys(state, 0.), **controls}, "schedule": {"class": schedule.klass,
                "period_s": schedule.period_s, "deadline_s": schedule.deadline_s}}
    origin = directory / "origin"
    write_machine_origin(origin, identity=kind, label="Standard timing card", frame=1,
                         canvas=canvas, contacts=contacts, modules=modules, kinds={kind: spec},
                         laws={(kind, NAME): equations()}, instances=instances, settings={},
                         model={"pcb_machine": asdict(card),
                                "fabrication_key": board_layout.fabrication_key(files)}, views=[])
    table = build_table(origin, kind, directory / "native", rate=chip.pin("run").signal.rate_hz)
    return table, routed

