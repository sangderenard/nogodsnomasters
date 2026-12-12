"""The synth bench as boards: the triple oscillator, the automator and the FFT analyser, wired and cabled.

Audio runs at 48 kHz in 64-sample packets, so every audio table ticks at 750 Hz (1.333 ms). Control (the automation
lanes) is one value a tick at that same 750 Hz: a lane changes at most once a packet, which is how the servos read
it. The analyser takes SIZE samples a transform (16 packets at 1024), and its spectrum is complex: SIZE/2 + 1 bins
of c128, carried as paired f64 lanes, at one spectrum a transform.
"""
from __future__ import annotations

import pcb
from pcb import Board, Bench, Cable, Chip, Connector, Machine, Pin, Signal, Trace

RATE, FRAME = 48000.0, 64
TICK_HZ = RATE / FRAME
LANES = 8

AUDIO = Signal("f64", 1, FRAME, RATE, "voltage")
TONES = Signal("f64", 3, FRAME, RATE, "voltage")           # the tone row's batch: three voltages a sample
PHASES = Signal("f64", 3, 1, TICK_HZ, "phase")              # carried a tick (the row returns its last sample's)
CONTROL = Signal("f64", 2 * LANES, 1, TICK_HZ, "lane")      # each lane's value and channel
CV = Signal("f64", 1, FRAME, RATE, "control-voltage")


def triple_oscillator(name="osc"):
    tone = Chip("tone", "nodus", (
        Pin("phase", "state", PHASES),
        Pin("lanes", "in", CONTROL),
        Pin("voltage", "out", TONES),
        Pin("sync", "out", TONES),
    ), source="tone_kernel.row_request(batch=3)", batch=3,
        settings={"frequency": (110.0, 165.0, 55.0), "waveform": (1, 3, 2), "amplitude": (0.5, 0.5, 0.5)})
    mixer = Chip("matrix", "sympy", (
        Pin("inputs", "in", TONES),
        Pin("lanes", "in", CONTROL),
        Pin("mix_1", "out", AUDIO), Pin("mix_2", "out", AUDIO), Pin("mix_3", "out", AUDIO),
    ), source="matrix_mixer_3x3", settings={"gains": "identity", "levels": (1.0, 1.0, 1.0)})
    port = Chip("automation_receiver", "sympy", (
        Pin("link", "in", CONTROL),
        Pin("lanes", "out", CONTROL),
    ), source="servo_chip")
    board = Board("main", [port, tone, mixer], [
        Trace("automation_receiver.lanes", ("tone.lanes", "matrix.lanes")),
        Trace("tone.phase", ("tone.phase",)),
        Trace("tone.voltage", ("matrix.inputs",)),
    ])
    return Machine(name, [board], [
        Connector("automation", "automation_receiver.link", kind="de9"),
        Connector("mix_1", "matrix.mix_1"), Connector("mix_2", "matrix.mix_2"), Connector("mix_3", "matrix.mix_3"),
        Connector("sync_1", "tone.sync"),
    ], klass="realtime")


def automator(name="auto"):
    lanes = Chip("lanes", "sympy", (
        Pin("cv", "in", Signal("f64", LANES, FRAME, RATE, "control-voltage")),
        Pin("values", "state", Signal("f64", LANES, 1, TICK_HZ, "lane")),
        Pin("link", "out", CONTROL),
    ), source="automator_law", settings={"slew": "trimmers", "channel": "switches", "depth": "knobs"})
    board = Board("main", [lanes], [Trace("lanes.values", ("lanes.values",))])
    return Machine(name, [board], [Connector("cv", "lanes.cv"), Connector("automation", "lanes.link", kind="de9")],
                   klass="realtime")


def fft_analyser(name="fft", size=1024):
    bins = size // 2 + 1
    spectrum = Signal("c128", bins, 1, RATE / size, "spectrum")
    fft = Chip("fft", "nodus", (
        Pin("input", "in", Signal("f64", 1, size, RATE, "voltage")),
        Pin("spectrum", "out", spectrum),
    ), source="nodus.fftfree", settings={"size": size, "window": "hann"})
    screen = Chip("screen", "sympy", (
        Pin("spectrum", "in", spectrum),
        Pin("column", "out", Signal("f64", 64, 1, RATE / size, "pixel")),
    ), source="lcd_column")
    board = Board("main", [fft, screen], [Trace("fft.spectrum", ("screen.spectrum",))])
    return Machine(name, [board], [Connector("input", "fft.input")], klass="normal")


def bench(size=1024) -> Bench:
    return Bench([automator(), triple_oscillator(), fft_analyser(size=size)], [
        Cable("auto.automation", "osc.automation"),
        Cable("osc.mix_1", "fft.input"),
    ])


if __name__ == "__main__":
    print(pcb.plan(bench()).describe())
