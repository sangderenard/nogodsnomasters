"""CRT products in the dt system: the development reference.

A product's chain (modular_assembly.law_chain over the modules installed in
it, oscilloscope_parts.crt_machine) is compiled to native
pieces by `native_package.pieces_from_equations` and stepped by
`examples/llvm_dt_system.dt_system` -- `run_superstep`, one STController,
persistent state -- in causal order, the pieces composing by column name. This
is the lane the web page's harness has to reproduce (its stages are the same
laws compiled to Wasm); results here are what the page is checked against.
Nothing here computes physics or advances time: the pieces do, under the dt
system. What this file does is the caller's part: which pieces, in what order,
the starting columns (crt_scope_panel.PARAMS), and per sample the inputs from
outside the system -- the picture's luminance at the station's position.

    python engine_toy/crt_scope_dt.py <turing root> <piece folder> tv-lock [seconds]
    python engine_toy/crt_scope_dt.py <turing root> <piece folder> scope [seconds]
    python engine_toy/crt_scope_dt.py <turing root> <piece folder> xy [seconds]

`tv-lock` runs the station into the TV set's drive (receiver -> yoke driver
-> yoke coupling) and reports
how the oscillators lock (switch edges per second and the station pixel they
fall at; vertical retraces and the line), the deflection currents' ranges,
the and the flyback retrace time. Only columns are visible here: the dt system
publishes a piece's `x_next` outputs and nothing else.
"""
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent

def sample_chain(product, modules=None):
    """(law module, stage) in dt order: the stages of the product's installed
    modules that run over beam samples (the screen's run over texels), of the
    law modules named (all by default)."""
    import modular_assembly as modular
    import oscilloscope_parts

    doc = oscilloscope_parts.crt_machine(product).build_graph()
    rows = modular.law_rows(doc)
    return tuple(stage for stage in modular.law_chain(doc)
                 if rows[stage] == "sample" and (modules is None or stage[0] in modules))


def published_law(module, stage):
    """`stage`'s law as a dt-system piece: every output is published.

    The dt system writes a piece's `x_next` output to column x at once
    (sequential schedule) and keeps nothing else, so a stage's port that is
    not state (`edge_time`, `screen_x`) is published as `<port>_next`: from
    that point of the step column `<port>` holds it, which is the port the
    later stages read. State outputs are already `x_next`.
    """
    import sympy as sp

    return tuple(
        eq if str(eq.lhs).endswith("_next")
        else sp.Eq(sp.Symbol(f"{eq.lhs}_next", real=True), eq.rhs, evaluate=False)
        for eq in module.stage_laws()[stage])


def piece_files(chain, folder, batch=1):
    """Each stage's native piece, compiled once into `folder` and reused.

    A piece is named by its stage and a digest of its published law, so an
    edited law compiles anew instead of reusing the old piece.
    """
    import hashlib
    import importlib

    import sympy as sp

    from src.compiler.native_package import pieces_from_equations

    folder = Path(folder)
    files = []
    for module_name, stage in chain:
        law = published_law(importlib.import_module(module_name), stage)
        digest = hashlib.sha256(repr(tuple(map(sp.srepr, law))).encode()).hexdigest()[:12]
        label = f"{stage}_{digest}"
        path = folder / f"{label}.b{batch}.native.piece"
        if not path.exists():
            started = time.time()
            piece = pieces_from_equations({label: law}, batch, directory=folder / f"{label}.b{batch}")[label]
            piece.save(path, retain_compilation=False)
            print(f"{label}: native piece in {time.time() - started:.1f}s", flush=True)
        files.append(path)
    return files


def starting_columns(pieces, batch=1, **overrides):
    """The panel's operating point for every column the pieces use."""
    import crt_scope_panel as panel
    from examples.llvm_dt_system import column_names_of

    values = {**panel.PARAMS, **overrides}
    return {name: np.full(batch, float(values.get(name, 0.0))) for name in column_names_of(pieces)}


def tv_lock(turing_root, folder, seconds=2.0, rate=48000.0, picture=0.5):
    sys.path[:0] = [str(HERE), str(turing_root)]
    from examples.llvm_dt_system import dt_system, load_pieces

    chain = (("crt_tv_board", "tv_station"), *sample_chain("tv_set", ("crt_tv_board", "crt_yoke_driver")))
    pieces = load_pieces(piece_files(chain, folder))
    # The flyback stage's model starts from a running set: a cold yoke (0 A)
    # launches a retrace whose pulse never returns the collector to 0 V,
    # outside the stage's model (crt_yoke_driver, h_valid). Start at the
    # beginning of a trace, the coil at minus the trace amplitude.
    columns = starting_columns(pieces, h_external_drive=1.0, h_yoke_current=-0.7)
    dt = 1.0 / rate
    state = controller = None
    edges, vrets, h_cur, v_cur, flyback, invalid = Counter(), Counter(), [], [], 0.0, 0
    samples = int(seconds * rate)
    started = time.time()
    for k in range(samples):
        columns["station_video"][...] = picture
        px = float(columns["station_pixel"][0])
        v_before, h_before = float(columns["tv_v_mode"][0]), float(columns["h_mode"][0])
        state, controller, _results = dt_system(
            pieces, columns, rounds=1, round_dt=dt, dx=1.0, dt_initial=dt,
            state=state, controller=controller)
        if k >= samples // 2:   # the second half: settled
            if h_before == 0.0 and float(state.h_mode[0]) == 1.0:   # the flyback switch opened
                edges[round(px)] += 1
            if v_before == 0.0 and float(state.tv_v_mode[0]) == 1.0:
                vrets[int(state.station_line[0])] += 1
            h_cur.append(float(state.h_current[0])); v_cur.append(float(state.v_current[0]))
            flyback = max(flyback, float(state.h_retrace_time[0]))
    wall = time.time() - started
    half = seconds / 2
    print(f"{samples} samples in {wall:.1f}s ({samples / wall:.0f} samples/s)")
    print(f"switch edges {sum(edges.values()) / half:.0f}/s at station pixel {edges.most_common(3)}")
    print(f"vertical retraces {sum(vrets.values()) / half:.1f}/s at line {vrets.most_common(3)}")
    print(f"h_current {min(h_cur):+.3f}..{max(h_cur):+.3f} A, v_current {min(v_cur):+.3f}..{max(v_cur):+.3f} A")
    print(f"retrace time {1e6 * flyback:.1f} us (Newton root of the flyback pulse)")


def scope(turing_root, folder, seconds=0.05, rate=48000.0):
    """The lab scope, free-running as the page starts it (scope_core.js):
    the trigger input alternating +-1 mV every sample about the level 0, so
    the trigger fires each time the timebase re-arms and the trace is the
    flat sweep (1 mV is 0.2 V on the Y plates at the default gain)."""
    sys.path[:0] = [str(HERE), str(turing_root)]
    import crt_scope_panel as panel
    from examples.llvm_dt_system import dt_system, load_pieces

    pieces = load_pieces(piece_files(sample_chain("lab_scope"), folder))
    dt = 1.0 / rate
    columns = starting_columns(pieces, sample_interval=dt, frame_interval=panel.SAMPLES * dt,
                               xy_mode=0.0)
    dt = 1.0 / rate
    slope = 1e-3 * float(panel.PARAMS["trigger_slope"])
    state = controller = None
    samples = int(seconds * rate)
    sweeps, xs, ys, energy, sigma = 0, [], [], [], []
    started = time.time()
    for k in range(samples):
        columns["signal_previous"][...] = (-1 if k % 2 == 0 else 1) * slope
        columns["signal"][...] = (-1 if (k + 1) % 2 == 0 else 1) * slope
        before = float(columns["mode"][0])
        state, controller, _results = dt_system(
            pieces, columns, rounds=1, round_dt=dt, dx=1.0, dt_initial=dt,
            state=state, controller=controller)
        sweeps += before != 0.0 and float(state.mode[0]) == 0.0
        xs.append(float(state.screen_x[0])); ys.append(float(state.screen_y[0]))
        energy.append(float(state.deposited_energy[0]))
        sigma.append((float(state.sigma_x[0]), float(state.sigma_y[0])))
    wall = time.time() - started
    sx, sy = zip(*sigma)
    print(f"{samples} samples in {wall:.1f}s ({samples / wall:.0f} samples/s)")
    print(f"sweeps begun {sweeps / seconds:.1f}/s")
    print(f"screen_x {1e3 * min(xs):+.2f}..{1e3 * max(xs):+.2f} mm, screen_y {1e3 * min(ys):+.2f}..{1e3 * max(ys):+.2f} mm")
    print(f"deposited energy per sample {min(energy):.3e}..{max(energy):.3e} J")
    print(f"spot sigma x {1e6 * min(sx):.0f}..{1e6 * max(sx):.0f} um, y {1e6 * min(sy):.0f}..{1e6 * max(sy):.0f} um")


def xy(turing_root, folder, seconds=0.01, rate=48000.0, frequency=440.0, volts=0.5, gain=200.0):
    """The lab scope in X-Y: CH1 (Y) a sine, CH2 (X) the cosine, through the
    plate amplifiers. The trace is an ellipse whose axes are the two plate
    sensitivities; the timebase runs on but no longer blanks the beam."""
    sys.path[:0] = [str(HERE), str(turing_root)]
    import crt_scope_panel as panel
    from examples.llvm_dt_system import dt_system, load_pieces

    pieces = load_pieces(piece_files(sample_chain("lab_scope"), folder))
    dt = 1.0 / rate
    columns = starting_columns(pieces, sample_interval=dt, frame_interval=panel.SAMPLES * dt,
                               xy_mode=1.0, x_gain=gain, y_gain=gain)
    state = controller = None
    samples = int(seconds * rate)
    xs, ys, blanks, energy = [], [], [], []
    started = time.time()
    for k in range(samples):
        phase = 2 * np.pi * frequency * k * dt
        columns["signal_previous"][...] = columns["signal"][0]
        columns["signal"][...] = volts * np.sin(phase)
        columns["x_signal"][...] = volts * np.cos(phase)
        state, controller, _results = dt_system(
            pieces, columns, rounds=1, round_dt=dt, dx=1.0, dt_initial=dt,
            state=state, controller=controller)
        xs.append(float(state.screen_x[0])); ys.append(float(state.screen_y[0]))
        blanks.append(float(state.blank[0])); energy.append(float(state.deposited_energy[0]))
    wall = time.time() - started
    # skip the amplifiers' settling (first cycle); fit the ellipse's semi-axes
    settle = int(rate / frequency)
    x, y = np.asarray(xs[settle:]), np.asarray(ys[settle:])
    cx, cy = 0.5 * (x.max() + x.min()), 0.5 * (y.max() + y.min())
    ax, ay = 0.5 * (x.max() - x.min()), 0.5 * (y.max() - y.min())
    closure = np.max(np.abs(((x - cx) / ax) ** 2 + ((y - cy) / ay) ** 2 - 1))
    print(f"{samples} samples in {wall:.1f}s ({samples / wall:.0f} samples/s)")
    print(f"blank max {max(blanks):g}; deposited energy {min(energy):.3e}..{max(energy):.3e} J")
    print(f"ellipse centre ({1e3 * cx:+.3f}, {1e3 * cy:+.3f}) mm, semi-axes x {1e3 * ax:.3f} mm,"
          f" y {1e3 * ay:.3f} mm; worst departure from the ellipse {closure:.2e}")


if __name__ == "__main__":
    turing_root, folder, command, *rest = sys.argv[1:]
    if command == "tv-lock":
        tv_lock(turing_root, folder, *(float(x) for x in rest))
    elif command == "scope":
        scope(turing_root, folder, *(float(x) for x in rest))
    elif command == "xy":
        xy(turing_root, folder, *(float(x) for x in rest))
    else:
        raise SystemExit(f"unknown command {command!r}")
