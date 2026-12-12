"""The matrix mixer's chip: one row that mixes `ROWS` inputs into `COLS`
outputs, every gain and master level a servo'd setting it holds as state.

Each step (one sample): first its settings follow their automation (each
gain and level a servo chip, servo_chip.servo: held unless a lane on the
automation port addresses its channel), then

    output_<c> = level_<c> x sum_r gain_<r>_<c> x input_<r>

with the settings as they stood at the start of the step. A gain's knob
spans 0 .. 1 over its travel, a master level 0 .. 2 (unity at mid travel).

This module is the 4 x 4 matrix (the standalone mixer); `matrix(rows, cols)`
any shape (matrix_mixer_3x3: the triple oscillator's insert).
"""
import sympy as sp

import servo_chip
from crt_law_kit import LawSystem, s

GAIN_SPAN, LEVEL_SPAN = (0.0, 1.0), (0.0, 2.0)


def settings(rows, cols):
    return ([f"gain_{r}_{c}" for r in range(1, rows + 1) for c in range(1, cols + 1)]
            + [f"level_{c}" for c in range(1, cols + 1)])


def matrix(rows, cols):
    """(stage_laws, PARAMS) of a rows x cols matrix chip."""
    def stage_laws():
        law = LawSystem()
        outs = []
        for c in range(1, cols + 1):
            mix = sp.Add(*[s(f"gain_{r}_{c}") * s(f"input_{r}") for r in range(1, rows + 1)])
            law.let(f"output_{c}", s(f"level_{c}") * mix)
            outs.append(f"output_{c}")
        for name in settings(rows, cols):
            span = LEVEL_SPAN if name.startswith("level_") else GAIN_SPAN
            outs.append(servo_chip.servo(law, name, *span))
        return law.stage_laws((("mix", outs),))

    params = {**{f"input_{r}": 0.0 for r in range(1, rows + 1)},
              **{f"gain_{r}_{c}": (1.0 if r == c else 0.0) for r in range(1, rows + 1) for c in range(1, cols + 1)},
              **{f"level_{c}": 1.0 for c in range(1, cols + 1)},
              **servo_chip.params(settings(rows, cols))}
    return stage_laws, params


ROWS, COLS = 4, 4
stage_laws, PARAMS = matrix(ROWS, COLS)
