"""One VU movement, using the receiver's measured moving-coil law unchanged.

This is the single-meter law for baking and for the native/web machine rows.
It selects the left movement equations from crt_amplifier, so the receiver and
the standalone meter cannot silently acquire different ballistics.
"""
from __future__ import annotations

import crt_amplifier
import incandescent_law

PARAMS = {name: value for name, value in crt_amplifier.PARAMS.items()
          if name in ("audio_1_left", "audio_2_left", "select_audio", "level_left",
                      "vu_reference", "vu_omega", "vu_damping", "needle_left",
                      "needle_left_velocity")}
PARAMS.update(incandescent_law.PARAMS)


def stage_laws():
    equations = crt_amplifier.stage_laws()["receiver"][:4]
    return {"movement": equations, "lamp": incandescent_law.stage_laws()["lamp"]}

