"""The modular case's module laws, from spectral-analyzer's analytic modules (analytic_model.AnalyticModule):

lfo        LFODefinition / a multi-channel "lfo" module: CHANNELS oscillators, each its RATE (Hz), SHAPE (sine,
           triangle, sawtooth, square), PHASE (a cycle's fraction) and DEPTH (volts); OUT k = DEPTH x shape;
           RESET IN restarts every phase on its rising edge (PREVIOUS keeps the input's last sample).
quantizer  the "pitch_quantizer" module (QuantizerHandle): IN (1 V an octave) to the nearest degree of SCALE (the
           scale ROM's table) above ROOT, then held to it as INTERPOLATION says: discrete (at once), portamento
           (a one-pole glide of PORTAMENTO s), slew (at most SLEW semitones a second); OUT the result, 1 V an
           octave, and a TRIG of 10 ms on each change of degree.
panner     the "interaural" module: a mono IN placed by AZIMUTH (-1 left .. 1 right, constant power), DISTANCE
           (0 near .. 1 far: the level falls as 1 / (1 + 3 d)) and WIDTH (0 point .. 1 spread: the far side keeps
           that share of the near side); AZ CV adds to AZIMUTH. OUT L and R.
"""
import sympy as sp

import scale_rom
from crt_law_kit import LawSystem, s

LFO_CHANNELS = 4
LFO_SHAPES = ("sine", "triangle", "sawtooth", "square")
INTERPOLATIONS = ("discrete", "portamento", "slew")
TRIG_S = 0.010
half = sp.Rational(1, 2)


def _lfo():
    law = LawSystem()
    reset = (s("reset_in") >= sp.Rational(5, 2)) & (s("reset_prev") < sp.Rational(5, 2))
    for k in range(1, LFO_CHANNELS + 1):
        p = s(f"phase_{k}") + s("dt") * s(f"rate_{k}")
        law.let(f"phase_{k}_next", sp.Piecewise((s(f"phase0_{k}"), reset), (p - sp.floor(p), True)))
        x = s(f"phase_{k}")
        sine, tri = sp.sin(2 * sp.pi * x), 1 - 4 * sp.Abs(x - half)
        saw, square = 2 * x - 1, sp.Piecewise((1, x < half), (-1, True))
        shape = s(f"shape_{k}")
        wave = sp.Piecewise((sine, shape < half), (tri, shape < 3 * half), (saw, shape < 5 * half), (square, True))
        law.let(f"out_{k}", s(f"depth_{k}") * wave)
    return law


def _quantizer():
    law = LawSystem()
    semis = 12 * s("in_v") - s("root")                         # semitones above the root
    octave = sp.floor(semis / 12)
    within = semis - 12 * octave
    names = list(scale_rom.SCALES)
    degrees = {n: scale_rom.table(f"scales/{n}") for n in names}   # the scale ROM's tables
    nearest = []
    for name in names:
        steps = sorted(degrees[name]) + [12]
        # the nearest degree: the step whose midpoints with its neighbours hold `within`
        pick = sp.Piecewise(*((st, within < 0.5 * (st + nxt)) for st, nxt in zip(steps, steps[1:])), (12, True))
        nearest.append(pick)
    target = s("root") + 12 * octave + sp.Piecewise(
        *((n, s("scale") < i + half) for i, n in enumerate(nearest[:-1])), (nearest[-1], True))
    law.let("target", target)
    held = s("held")
    port = held + (target - held) * (1 - sp.exp(-s("dt") / sp.Max(s("portamento"), sp.Rational(1, 10000))))
    step = s("slew") * s("dt")
    slewed = held + sp.Max(-step, sp.Min(step, target - held))
    mode = s("interpolation")
    law.let("held_next", sp.Piecewise((target, mode < half), (port, mode < 3 * half), (slewed, True)))
    law.let("out", s("held") / 12)
    changed = sp.Abs(target - s("last_target")) > sp.Rational(1, 100)
    law.let("last_target_next", target)
    law.let("trig_t_next", sp.Piecewise((0, changed), (s("trig_t") + s("dt"), True)))
    law.let("trig", sp.Piecewise((10, s("trig_t") < TRIG_S), (0, True)))
    return law


def _panner():
    law = LawSystem()
    az = sp.Max(-1, sp.Min(1, s("azimuth") + s("az_cv") / 5))
    angle = (az + 1) * sp.pi / 4                              # 0 (left) .. pi / 2 (right)
    level = 1 / (1 + 3 * s("distance"))
    left, right = sp.cos(angle), sp.sin(angle)
    spread = s("width")
    law.let("out_l", s("in_v") * level * (left + spread * (right - left) * sp.Piecewise((1, left < right), (0, True))))
    law.let("out_r", s("in_v") * level * (right + spread * (left - right) * sp.Piecewise((1, right < left), (0, True))))
    return law


LAWS = {"lfo": _lfo(), "quantizer": _quantizer(), "panner": _panner()}
STAGES = {
    "lfo": (("lfo", [c for k in range(1, LFO_CHANNELS + 1) for c in (f"phase_{k}_next", f"out_{k}")]),),
    "quantizer": (("quantize", ["target", "held_next", "out", "last_target_next", "trig_t_next", "trig"]),),
    "panner": (("pan", ["out_l", "out_r"]),),
}
PARAMS = {
    "lfo": dict(reset_in=0.0, reset_prev=0.0,
                **{f"{c}_{k}": v for k in range(1, LFO_CHANNELS + 1)
                   for c, v in (("rate", 0.5 * k), ("shape", 0.0), ("phase0", 0.0), ("depth", 5.0), ("phase", 0.0),
                                ("out", 0.0))}),
    "quantizer": dict(in_v=0.0, root=0.0, scale=0.0, interpolation=0.0, portamento=0.05, slew=100.0, held=0.0,
                      target=0.0, out=0.0, last_target=0.0, trig_t=1.0, trig=0.0),
    "panner": dict(in_v=0.0, azimuth=0.0, az_cv=0.0, distance=0.0, width=0.0, out_l=0.0, out_r=0.0),
}
PREVIOUS = {"lfo": {"reset_prev": "reset_in"}}


def stage_laws(kind):
    return LAWS[kind].stage_laws(STAGES[kind])
