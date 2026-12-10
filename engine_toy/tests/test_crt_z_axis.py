"""The Z-axis input modulates the beam: +5 V at the jack cuts it off."""
import pytest

import crt_emitter as emitter
import crt_scope_panel as panel
from crt_law_kit import s

CURRENT = {str(eq.lhs): eq.rhs for eq in emitter.LAW.system}["beam_current"]


def _current(z):
    values = {**panel.PARAMS, "blank": 0, "z_axis": z}
    return float(CURRENT.subs({s(k): v for k, v in values.items() if s(k) in CURRENT.free_symbols}))


def test_z_axis_dims_and_cuts_off_the_beam():
    assert _current(0.0) > _current(2.5) > 0.0
    assert _current(5.0) == 0.0
    assert _current(-1.0) > _current(0.0)          # negative brightens
