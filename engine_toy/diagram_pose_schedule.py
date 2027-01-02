"""Compile named pose samples and the existing tone-generator waveform to a dt schedule."""
import hashlib
import json
import math

import numpy as np
import sympy as sp

from crt_tone_source import waveform


SCHEMA = "dark-studio-pose-dictionary-v1"
AXES = ("source-roll", "head_coupling_roll", "front-roll")
WAVES = ("sine", "square", "triangle", "sawtooth", "harmonic")
_phase = sp.Symbol("phase", real=True)
_WAVEFORMS = {name: sp.lambdify(_phase, waveform(i, _phase), "numpy")
              for i, name in enumerate(WAVES)}


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    return float(value)


def positions(raw):
    if not isinstance(raw, dict) or raw.keys() - set(AXES):
        raise ValueError("Use named roll joint positions in degrees")
    return {axis: _number(raw.get(axis, 0), axis) for axis in AXES}


def pose_key(target):
    normalized = {axis: (angle % 360.) for axis, angle in positions(target).items()}
    payload = json.dumps(normalized, sort_keys=True, separators=(",",":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def compile_schedule(document):
    """Each output is a timed position target. No motor state is inferred."""
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise ValueError("Expected a Dark Studio pose dictionary")
    named = document.get("poses")
    steps = document.get("schedule")
    if not isinstance(named, dict) or not named or not isinstance(steps, list) or not steps:
        raise ValueError("Supply named poses and a dt schedule")
    if len(named) > 8192 or len(steps) > 8192:
        raise ValueError("A pose dictionary may carry up to 8192 samples")
    base = {name: positions(row) for name, row in named.items()}
    signals = document.get("signals", {})
    if not isinstance(signals, dict) or signals.keys() - set(AXES):
        raise ValueError("Signals must address named roll joints")
    generators = {}
    for axis, settings in signals.items():
        if not isinstance(settings, dict) or not isinstance(settings.get("wave"), str):
            raise ValueError(f"{axis} requires a waveform")
        wave = settings["wave"]
        if wave not in _WAVEFORMS:
            raise ValueError(f"Unknown waveform for {axis}")
        hz = _number(settings.get("hz"), "Frequency")
        if hz < 0:
            raise ValueError("Frequency must be nonnegative")
        generators[axis] = (_WAVEFORMS[wave], hz,
                            _number(settings.get("amplitude_deg"), "Amplitude"),
                            _number(settings.get("phase_cycles", 0), "Phase"))
    loop = document.get("loop", False)
    if type(loop) is not bool:
        raise ValueError("Loop must be a boolean")
    starts = []
    elapsed = 0.
    for step in steps:
        if not isinstance(step, dict) or not isinstance(step.get("pose"), str) or step["pose"] not in base:
            raise ValueError("Each schedule entry must name a pose")
        dt = _number(step.get("dt_s"), "dt")
        if dt <= 0. or not math.isfinite(elapsed+dt) or elapsed+dt <= elapsed:
            raise ValueError("Each dt must advance finite elapsed time")
        target = base[step["pose"]].copy()
        for axis, (sample, hz, amplitude, phase) in generators.items():
            cycles = _number(elapsed*hz+phase, "Phase")
            target[axis] = _number(target[axis]+amplitude*float(sample(np.remainder(cycles,1.))), axis)
        starts.append(dict(pose=step["pose"],t_s=elapsed,dt_s=dt,positions_deg=target,key=pose_key(target)))
        elapsed += dt
    return dict(duration_s=elapsed,loop=loop,samples=starts)
