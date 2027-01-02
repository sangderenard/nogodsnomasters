"""The cave animals' practice as a row of a Nodus table with a clock of its own. It touches nothing that anybody plays.

Every run is a slice of one try (`SLICE` ticks). What has been learned is the field `learned`, which stays on the table and goes with a
saved canvas; a try that is cut off is simply begun again. `say` is the last try in words.

`learned` starts as the bytes `begun()` gives, and is what the maze's animals are driven by: `classroom.Pupil` with `unpacked(learned)`.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
if __package__ in (None, ""):                          # Nodus loads this file by its path
    if str(HERE.parents[1]) not in sys.path:
        sys.path.insert(0, str(HERE.parents[1]))
    __package__ = "creature"
    import creature                                    # noqa: F401

import numpy as np

from . import classroom

#: the animals of the maze that practise, as taxonomy.json names them, and their files in stock/animals
PUPILS = {"Black bear": "black-bear", "Dog": "dog", "Cat": "cat", "Lizard": "lizard", "Raccoon": "raccoon", "Theropod": "theropod"}
SLICE = 16
PORTS = {"INPUT": (("learned", "bytes"),), "OUTPUT": (("learned", "bytes"), ("say", "string"))}

_herds, _now = {}, [None, None, ""]


def packed(state):
    held = io.BytesIO()
    np.savez(held, **state)
    return held.getvalue()


def unpacked(learned):
    with np.load(io.BytesIO(learned), allow_pickle=False) as held:
        return {k: held[k] for k in held.files}


def begun(seed=0):
    base, scale = classroom.general()
    return packed({**classroom.begin(list(PUPILS), seed, base), **{"w_"+k: v for k, v in scale.items()}})


def _body(name):
    from . import anybody, live
    if name not in _herds:
        _herds[name] = live.Herd([anybody.load(HERE.parent/"stock"/"animals"/f"{PUPILS[name]}.glb")])
    return live.Live(_herds[name], _herds[name][0].body)


def practise(learned):
    """The row."""
    if _now[0] != learned or _now[1] is None:
        _now[:2] = learned, classroom.trying(unpacked(learned), list(PUPILS), _body)
    if _now[1].go(SLICE):
        state, _now[2] = classroom.over(unpacked(learned), list(PUPILS), _now[1].ran)
        learned, _now[1] = packed(state), None
    return learned, _now[2]
