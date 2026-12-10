"""The timebase arms on the source the INT/EXT switch picks."""
import pytest

import crt_scope_board as board
from crt_law_kit import s

MODE_NEXT = {str(eq.lhs): eq.rhs for eq in board.LAW.system}["mode_next"]
ARMED = dict(mode=0, trigger_level=0, trigger_slope=1, phase=0, dt=1e-5, sweep_time=0.01,
             flyback_time=0.001)


@pytest.mark.parametrize("source,ch1_crosses,ext_crosses,fires", [
    (0, True, False, 1), (0, False, True, 0), (1, False, True, 1), (1, True, False, 0)])
def test_the_trigger_follows_its_source(source, ch1_crosses, ext_crosses, fires):
    ch1 = (-0.1, 0.1) if ch1_crosses else (-0.2, -0.1)
    ext = (-1.0, 1.0) if ext_crosses else (-1.0, -1.0)
    values = {**ARMED, "trigger_source": source, "signal_previous": ch1[0], "signal": ch1[1],
              "ext_trigger_previous": ext[0], "ext_trigger": ext[1]}
    assert MODE_NEXT.subs({s(k): v for k, v in values.items()}) == fires
