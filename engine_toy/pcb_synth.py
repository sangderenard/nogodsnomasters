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


def _coefficients(lanes):
    """A coefficient set a coefficient row computes and a split row reads: `lanes` values, one set a tick."""
    return Signal("f64", lanes, 1, TICK_HZ, "coefficient")


def _band_jacks(chip, pins):
    return [Connector("input", f"{chip}.input")] + [Connector(f"band_{k + 1}", f"{chip}.{pin}")
                                                     for k, pin in enumerate(pins)]


def band_split(name="bands"):
    """The band splitter (clean separation, not reconstructing): its band passes' edges from a compiled
    coefficient row, the ten band passes one batched Nodus row, a lane a band."""
    import band_rows
    n = len(band_rows.CENTRES)
    coef = Chip("coefficients", "nodus", (
        Pin("k_lo", "out", _coefficients(n)), Pin("k_hi", "out", _coefficients(n)),
    ), source="band_rows.row_request('iir_coefficients_row')", batch=n,
        settings={"rate_hz": RATE, "centre": tuple(band_rows.CENTRES)})
    split = Chip("split", "nodus", (
        Pin("input", "in", AUDIO),
        Pin("k_lo", "in", _coefficients(n)), Pin("k_hi", "in", _coefficients(n)),
        Pin("sections", "state", Signal("f64", n * 4 * band_rows.SECTIONS, 1, TICK_HZ, "filter-state")),
        Pin("bands", "out", Signal("f64", n, FRAME, RATE, "voltage")),
    ), source="band_rows.row_request('band_split_row')", batch=n,
        settings={"input_level": 1.0, "slope": 1, "levels": (1.0,) * n})
    board = Board("main", [coef, split], [Trace("coefficients.k_lo", ("split.k_lo",)),
                                          Trace("coefficients.k_hi", ("split.k_hi",)),
                                          Trace("split.sections", ("split.sections",))])
    return Machine(name, [board], [Connector("input", "split.input")]
                   + [Connector(f"band_{k + 1}", "split.bands", lane=k) for k in range(n)], klass="realtime")


def fft_split(name="fft_bands", size=1024, bands_per_octave=1, history_frames=None):
    """The FFT splitter (reconstructing, a frame late): fftfree forward, crossover.py's bin weights from a
    compiled weights row, the mask row, fftfree inverse by overlap-add, a lane a band (MODE LINEAR); or spectral-analyzer's
    constant-Q transform as a python chip (MODE MUSICAL); a mode row picks which reaches the jacks. Its history of spectra is kept in a DRAM
    chip the mask row writes, served by the network board's REST chip (its manifest the mesh's: GET /history,
    GET /bands, a PUT for each control). Every band leaves by the SERIAL port (one DE-9, all lanes); up to
    band_rows.MAX_JACKED_BANDS bands each also has its own jack."""
    import band_rows
    import rest_chip
    import synth_rack_parts
    mesh = synth_rack_parts.fft_split(bands_per_octave=bands_per_octave,
                                      **({"history_frames": history_frames} if history_frames else {}))
    n, bins = 10 * bands_per_octave, size // 2 + 1
    frames = mesh.attributes["rest_manifest"]["endpoints"][-2]["frames"]
    frame_rate = RATE / size
    spectrum = Signal("c128", bins, 1, frame_rate, "spectrum")
    bands_spectra = Signal("c128", n * bins, 1, frame_rate, "spectrum")
    weights = Chip("weights", "nodus", (Pin("weight", "out", Signal("f64", n * bins, 1, frame_rate, "coefficient")),),
                   source=f"band_rows.row_request('crossover_weights_row', size={size}, "
                          f"bands_per_octave={bands_per_octave})", batch=bins,
                   settings={"structure": "band_rows.crossover_constants", "size": float(size), "rate_hz": RATE,
                             "bands_per_octave": float(bands_per_octave)})
    frame = Signal("f64", 1, size, RATE, "voltage")
    band_frames = Signal("f64", n, size, RATE, "voltage")
    buffer = Chip("buffer", "nodus", (Pin("input", "in", frame), Pin("output", "out", frame)),
                  source="band_rows.row_request('buffer_row')", batch=size)
    fwd = Chip("analyse", "nodus", (Pin("input", "in", frame), Pin("spectrum", "out", spectrum)),
               source="nodus.fftfree", settings={"size": size, "window": "hann", "overlap": 0.5})
    musical = Chip("musical", "python", (
        Pin("input", "in", frame),
        Pin("history", "state", Signal("f64", band_rows.MUSICAL_WINDOW * size, 1, frame_rate, "history")),
        Pin("bands", "out", band_frames),
    ), source="band_rows:musical_split_chip",
        settings={"size": float(size), "rate_hz": RATE, "bands_per_octave": float(bands_per_octave)},
        bus=("history",))
    select = Chip("mode", "nodus", (Pin("linear", "in", band_frames), Pin("musical", "in", band_frames),
                                    Pin("bands", "out", band_frames)),
                  source="band_rows.row_request('mode_select_row')", batch=n * size, settings={"mode": 0})
    history = pcb.memory_chip("history", "dram", frames * n * bins * 8)
    mask = Chip("mask", "nodus", (Pin("spectrum", "in", spectrum),
                                  Pin("weight", "in", Signal("f64", n * bins, 1, frame_rate, "coefficient")),
                                  Pin("bands", "out", bands_spectra)),
                source=f"band_rows.row_request('fft_split_row', bands_per_octave={bands_per_octave})", batch=bins,
                settings={"levels": (1.0,) * n, "history_frames": frames}, bus=("history",))
    inv = Chip("resynthesise", "nodus", (Pin("bands", "in", bands_spectra), Pin("output", "out", band_frames)),
               source="nodus.fftfree", settings={"size": size, "inverse": 1, "lanes": n, "overlap_add": 1})
    board = Board("main", [buffer, weights, fwd, musical, history, mask, inv, select], [
        Trace("buffer.output", ("analyse.input", "musical.input")),
        Trace("weights.weight", ("mask.weight",)),
        Trace("analyse.spectrum", ("mask.spectrum",)),
        Trace("mask.bands", ("resynthesise.bands",)),
        Trace("musical.history", ("musical.history",)),
        Trace("resynthesise.output", ("mode.linear",)),
        Trace("musical.bands", ("mode.musical",)),
    ])
    network = rest_chip.network_board(mesh.attributes["rest_manifest"])
    jacks = [Connector("input", "buffer.input"), Connector("serial", "mode.bands", kind="de9")]
    if n <= band_rows.MAX_JACKED_BANDS:
        jacks += [Connector(f"band_{k + 1}", "mode.bands", lane=k) for k in range(n)]
    return Machine(name, [board, network], jacks, klass="realtime")


def fir_split(name="fir_bands"):
    """The linear-phase splitter (reconstructing and separating, band_rows.fir_latency() samples late): its nine
    low passes' taps from compiled taps rows (a row a crossover), the crossover tree one Nodus row, each band its
    own output."""
    import band_rows
    src, inputs, outputs, shapes = band_rows._fir_split_source(RATE)
    taps = sorted((a for a in inputs if a.startswith("h_")), key=lambda a: int(a[2:]))   # h_0 ... h_8, as the chip returns them
    states = [a for a in inputs if a.startswith(("d_", "e_"))]
    n = len(band_rows.CENTRES)
    coefs = [Chip(f"taps_{h[2:]}", "nodus", (Pin("h", "out", _coefficients(shapes[h][0])),),
                  source=f"band_rows.row_request('fir_taps_row', crossover={h[2:]})", batch=shapes[h][0],
                  settings={"structure": f"band_rows.fir_constants_for({h[2:]})", "rate_hz": RATE})
             for h in taps]
    split = Chip("split", "nodus", (
        Pin("input", "in", AUDIO),
        *(Pin(h, "in", _coefficients(shapes[h][0])) for h in taps),
        *(Pin(z, "state", Signal("f64", shapes[z][0], 1, TICK_HZ, "delay-line")) for z in states),
        *(Pin(f"band_{k + 1}", "out", AUDIO) for k in range(n)),
    ), source="band_rows.row_request('fir_split_row')",
        settings={"input_level": 1.0, "levels": (1.0,) * n, "latency_samples": band_rows.fir_latency(RATE)})
    board = Board("main", [*coefs, split], [Trace(f"taps_{h[2:]}.h", (f"split.{h}",)) for h in taps]
                  + [Trace(f"split.{z}", (f"split.{z}",)) for z in states])
    return Machine(name, [board], _band_jacks("split", [f"band_{k + 1}" for k in range(n)]), klass="realtime")


def bench(size=1024) -> Bench:
    return Bench([automator(), triple_oscillator(), fft_analyser(size=size)], [
        Cable("auto.automation", "osc.automation"),
        Cable("osc.mix_1", "fft.input"),
    ])


if __name__ == "__main__":
    print(pcb.plan(bench()).describe())
