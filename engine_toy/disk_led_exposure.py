"""Sampler read-indicator states at Marble Studio photographic dt slices."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

import crt_scope_dt
import crt_sampler


def disk_led_exposure_slices(*, seconds: float, substeps: int, sample_rate: int,
                             piece_folder: Path, read_feed=None, power_feed=None,
                             supply_feed=None):
    if (not math.isfinite(seconds) or seconds <= 0 or
            substeps < math.ceil(seconds * 10) or substeps > 216000 or sample_rate < 1000):
        raise ValueError("Exposure requires Studio substeps and an integral dt sample grid")
    from examples.llvm_dt_system import column_names_of, dt_system, load_pieces

    pieces = load_pieces(crt_scope_dt.piece_files((("crt_sampler", "led"),), piece_folder))
    columns = {name: np.full(1, float(crt_sampler.PARAMS.get(name, 0.0)))
               for name in column_names_of(pieces)}
    dt = 1.0 / sample_rate
    samples = round(seconds * sample_rate)
    if abs(samples * dt - seconds) > 1e-10 or samples % substeps:
        raise ValueError("Exposure duration must align with the dt sample grid")
    per_slice = samples // substeps
    read_feed = read_feed or (lambda t: 0.1 <= t < 0.45)
    power_feed = power_feed or (lambda t: 1.0)
    supply_feed = supply_feed or (lambda t: 0.22 if 0.28 <= t < 0.31 else 1.0)
    state = controller = None
    intervals = []
    for k in range(samples):
        t = k * dt
        columns["disk_read"][...] = float(read_feed(t))
        columns["power"][...] = float(power_feed(t))
        columns["led_supply"][...] = float(supply_feed(t))
        state, controller, _ = dt_system(pieces, columns, rounds=1, round_dt=dt, dx=1.0,
                                         dt_initial=dt, state=state, controller=controller)
        if (k + 1) % per_slice == 0:
            i = (k + 1) // per_slice - 1
            intervals.append({"t0": i * seconds / substeps,
                              "t1": (i + 1) * seconds / substeps,
                              "disk_read": float(columns["disk_read"][0]),
                              "power": float(columns["power"][0]),
                              "led_supply": float(columns["led_supply"][0]),
                              "disk_led_level": float(state.disk_led_level[0])})
    return intervals
