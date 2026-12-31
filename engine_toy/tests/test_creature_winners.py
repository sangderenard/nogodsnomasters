"""A network that learns past its teacher: only its effort is changed, and staying up comes before hurting less."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from creature import anybody, live, nerves, window, winners


def test_a_nudge_changes_only_the_effort():
    w = nerves.fresh()
    feeds = {k: v[:nerves.NODES] if v.ndim == 2 else v[:1] for k, v in nerves._example(1, 3).items()}
    apart = abs(nerves.plain(winners.nudged(w, .1*np.ones(nerves.HIDDEN)), feeds)-nerves.plain(w, feeds)).max(0)
    assert apart[winners.EFFORT] > 1e-6 and not np.delete(apart, winners.EFFORT).any()


def test_staying_up_comes_first():
    one = np.ones(4)
    plain = (.5, one, one)
    assert winners.merit((.8, 2*one, 2*one), plain) > winners.merit(plain, plain) > winners.merit((.5, 2*one, 2*one), plain)


def test_a_mind_listens_without_being_heard_and_drives_when_it_is():
    file = {f.stem: f for _, _, f in window.stock()}["dog"]
    herd = live.Herd([anybody.load(file)])
    weights = dict(np.load(Path(nerves.__file__).parent/"weights/balancing/dog-nerves.npz"))

    def after(mind):
        one = live.Live(herd, herd[0].body)
        if mind is not None:
            one.mind = nerves.Mind(one, weights, heard=mind)
            np.testing.assert_allclose(nerves.Mind(one, weights, tensors="numpy").think(FEEDS), one.mind.think(FEEDS), atol=1e-9)
        for _ in range(48):
            one.tick()
        one.shove(.3*one.tall**.5, 0.)
        for _ in range(240):
            one.tick()
        return one

    FEEDS = nerves._example(1, 1)
    alone, listening, driving = after(None), after(0.), after(1.)
    np.testing.assert_allclose(listening.spans["q"], alone.spans["q"], atol=1e-12)
    assert abs(driving.spans["q"]-alone.spans["q"]).max() > 1e-5 and driving.spans["being"][4] > .95
