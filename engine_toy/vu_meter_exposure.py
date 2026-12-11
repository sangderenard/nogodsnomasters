"""Sample the VU Machine law at Marble Studio photographic slice boundaries.

The law pieces run under Turing's managed dt system. The returned intervals
are the same [t0,t1) scene-state intervals used by Studio exposures; Phong
captures their exact column values rather than independently interpolating.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

import crt_scope_dt
import crt_amplifier
import incandescent_law


def meter_exposure_slices(*, seconds: float, substeps: int, sample_rate: int,
                          piece_folder: Path, audio_feed=None, lamp_feed=None, initial=None,
                          movement=True):
    """The law's state at each slice boundary. `initial` overrides starting
    columns (a lamp already at temperature, for its shut-off). Without
    `movement` only the lamp's law runs: for a sequence with no signal, whose
    needle stays where `initial` (or the receiver's PARAMS) leaves it."""
    if (not math.isfinite(seconds) or seconds <= 0 or substeps < math.ceil(seconds * 10)
            or substeps > 216000 or sample_rate < 1000):
        raise ValueError("Exposure requires Studio substeps and an integral dt sample grid")
    from examples.llvm_dt_system import column_names_of, dt_system, load_pieces

    chain = ((("crt_amplifier", "receiver"),) if movement else ()) + (("incandescent_law", "lamp"),)
    pieces = load_pieces(crt_scope_dt.piece_files(chain, piece_folder))
    columns = {name: np.full(1, float(crt_amplifier.PARAMS.get(name, 0.0)))
               for name in column_names_of(pieces)}
    for name, value in (initial or {}).items():
        columns[name][...] = float(value)
    dt = 1.0 / sample_rate
    samples = round(seconds * sample_rate)
    if abs(samples * dt - seconds) > 1e-10 or samples % substeps:
        raise ValueError("Exposure duration must align with the dt sample grid")
    per_slice = samples // substeps
    audio_feed = audio_feed or (lambda t: 0.0 if t < 0.1 else 0.5 * float(crt_amplifier.SINE_MEAN))
    lamp_feed = lamp_feed or (lambda t: 0.0 if t < 0.1 else incandescent_law.PARAMS["lamp_rated_voltage_v"])
    state = controller = None
    intervals = []
    for k in range(samples):
        t = k * dt
        if movement:
            columns["audio_1_left"][...] = float(audio_feed(t))
        columns["lamp_voltage_v"][...] = float(lamp_feed(t))
        state, controller, _ = dt_system(pieces, columns, rounds=1, round_dt=dt, dx=1.0,
                                         dt_initial=dt, state=state, controller=controller)
        if (k + 1) % per_slice == 0:
            i = (k + 1) // per_slice - 1
            intervals.append({"t0": i * seconds / substeps, "t1": (i + 1) * seconds / substeps,
                              "needle_left": float((state.needle_left if movement else columns["needle_left"]
                                                    if "needle_left" in columns else
                                                    np.full(1, (initial or {}).get("needle_left", crt_amplifier.PARAMS["needle_left"])))[0]),
                              "filament_temperature_k": float(state.filament_temperature_k[0]),
                              "lamp_current_a": float(state.lamp_current_a[0])})
    return intervals

