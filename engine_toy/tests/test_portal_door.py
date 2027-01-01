"""The door between two levels: who walks through it crosses, and nobody else does. The law as it is written; a level runs its compiled chip."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")

import portal_door as door

T = lambda v: torch.tensor(np.asarray(v, float))          # noqa: E731
HERE, THERE = (4.0, -2.0, 0.0, 1.0, 0.5), (-7.0, 3.0, -1.0, 0.0, 0.5)      # one faces +z, the other -x
K = {n: T(v) for n, v in door.constants(HERE, THERE).items()}
space = {}
exec(door.SOURCE, space)
NAMES = "before", "last", "wanted"


class Door:
    def __init__(self, side=0.0):
        self.side, self.state = side, dict(before=0.0, last=side, wanted=side)

    def at(self, x, z, cord=0.0):
        got = space["portal_door_row"](T([[x, 1.65, z]]), T([[self.side]]), T([[cord]]), **{n: T([[v]]) for n, v in self.state.items()}, **K)
        self.state = {n: float(v) for n, v in zip(NAMES, got)}
        return got[3].numpy()[0]

    def walks(self, points, **more):
        return [self.at(*p, **more) for p in points]


def _through(x=4.0, far=-.3):
    return [(x, z) for z in np.arange(-.5, -2 + far, -.05)]


def test_whoever_walks_through_is_put_down_before_the_other_door_and_the_body_left_is_put_away():
    asks = Door().walks(_through())
    sides = [a[0] for a in asks]
    assert sides[0] == 0 and sides[-1] == 1 and np.diff(sides).min() >= 0
    assert np.allclose(asks[-1][1:4], (-7.0 - door.BEFORE, 1.65, 3.0)) and asks[-1][5] == -50.0


def test_it_goes_on_asking_until_the_other_level_has_answered_and_gives_it_up_when_the_body_steps_back():
    d = Door()
    d.walks(_through())
    assert all(a[0] == 1 for a in d.walks([(4.0, -2.3)] * 20))
    assert d.at(4.0, -1.8)[0] == 0


@pytest.mark.parametrize("points, cord", [(_through(4.8), 0.0), (_through(), 1.0), ([(4.0, z) for z in np.arange(-3.0, -1.0, .05)], 0.0),
                                          ([(4.0, 3.0), (4.0, -2.5)], 0.0)],
                         ids=["beside it", "on its cord", "out of its back", "put down behind it"])
def test_nobody_else_crosses(points, cord):
    assert all(a[0] == 0 for a in Door().walks(points, cord=cord))


def test_the_far_door_does_not_send_back_who_has_just_come_and_does_who_walks_back():
    d = Door()
    d.walks(_through())
    d.side = 1.0                                         # the row's answer: it is there. The eye told is still the old one for a turn or two
    assert all(a[0] == 1 for a in d.walks([(4.0, -2.3)] * 3))
    x = -7.0 - door.BEFORE
    assert all(a[0] == 1 for a in d.walks([(x - s, 3.0) for s in np.arange(0, 2, .05)]))
    back = d.walks([(-9 + s, 3.0) for s in np.arange(0, 2.3, .05)])
    assert back[0][0] == 1 and back[-1][0] == 0 and np.allclose(back[-1][1:4], (4.0, 1.65, -2.0 + door.BEFORE))
