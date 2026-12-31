"""Settling vibration: the FFT of every node, the force each needs, and every joint's lever on it."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from creature import anybody, aware, counterweight, law, live, resonance, window

STOCK = {file.stem: (group, file) for _, group, file in window.stock()}


def test_its_transform_is_the_fft_and_so_is_its_backward():
    law.turing()
    from src.common.tensors.numpy_backend import NumPyTensorOperations as T
    k, size = resonance.basis(), resonance.WINDOW
    low, high = resonance.BINS
    x, g = np.random.default_rng(0).normal(size=(size, 3)), np.random.default_rng(1).normal(size=(2, high-low, 3))
    turned = np.exp(2j*np.pi*np.arange(low, high)*k["half"]/size)[:, None]           # its phase is counted from the window's middle
    want = np.fft.fft(k["hann"][:, None]*x, axis=0)[low:high]*turned
    a = T.get_tensor(x)
    a.requires_grad_(True)
    real, imaginary = resonance.phasors(None, {n: T.get_tensor(k[n]) for n in ("cos", "sin")}, a)
    np.testing.assert_allclose(np.asarray(real.data)+1j*np.asarray(imaginary.data), want, atol=1e-12)
    ((real*T.get_tensor(g[0])).sum()+(imaginary*T.get_tensor(g[1])).sum()).backward()
    full = np.zeros((size, 3), complex)
    full[low:high] = (g[0]+1j*g[1])*np.conj(turned)
    np.testing.assert_allclose(np.asarray(a.grad.data), k["hann"][:, None]*size*np.fft.ifft(full, axis=0).real, atol=1e-12)


@pytest.fixture(scope="module")
def herd():
    """Compiled, and `chip` has held it to the NumPy law on two random bodies of motion before handing it over."""
    return live.Herd([anybody.load(STOCK[n][1]) for n in ("person", "dog", "hen")])


def shaken(one, on, seconds=2.):
    one.calm.on = on
    places, n = [], len(one.spans["sway"])
    for i in range(round(240*seconds)):
        one.shaking = .012*np.where(np.arange(n) % 5 == 2, np.sin(2*np.pi*9*i/240), 0.)
        one.tick()
        places.append(one.spans["coms"].reshape(-1, 3).copy())
    assert one.spans["turn"][4] > .95
    last = np.array(places)[-240:]                                # one second, so its ninth bin is 9 Hz and a slow sway is not in it
    wave = np.exp(-2j*np.pi*9*np.arange(240)/240)
    return 1e3*2/240*np.linalg.norm(np.tensordot(wave, last, 1), axis=1).mean()


def test_a_tremor_is_settled_through_every_joint(herd):
    for one in herd:
        fresh = lambda: live.Live(herd, one.body)
        off, on = shaken(fresh(), False), shaken(fresh(), True)
        assert on < .75*off, (off, on)


def test_the_whole_person_is_settled_too():
    """The high-quality person: a `Skeleton`, not a body that was weighed from a file."""
    from creature import poses
    from creature.dynamics import Dynamics
    from creature.skeleton import Skeleton
    s = Skeleton()
    p = poses.solve(s, "Standing, arms relaxed")

    def tremor(on):
        d = Dynamics(s, p.surfaces)
        d.place(p.angles, p.root, p.turn)
        d.balance = "intent"
        n, places = len(d.pins), []
        d.step(1/120, 2)
        d._intent[1].take = on
        for i in range(300):
            d.unasked = .012*np.where(np.arange(n) % 5 == 2, np.sin(2*np.pi*9*i/120), 0.)
            d.step(1/120, 2)
            places.append(s.forward(d.angles, d.root, d.turn)[1][d.bodies])
        assert d.root[1] > p.root[1]-.05
        return np.linalg.norm(np.tensordot(np.exp(-2j*np.pi*9*np.arange(120)/120), np.array(places)[-120:], 1), axis=1).mean()
    assert tremor(True) < .7*tremor(False)


def test_the_rock_a_shove_leaves_dies_sooner(herd):
    def calm(on, way):
        one = live.Live(herd, herd[0].body)
        one.calm.on = on
        share, places = one.spans["mass"]/one.spans["mass"].sum(), []
        for i in range(960):
            if i == 240:
                one.shove(.2*np.cos(way), .2*np.sin(way))
            one.tick()
            places.append(share @ one.spans["coms"].reshape(-1, 3))
        speed = 240*np.linalg.norm(np.diff(places, axis=0), axis=1)[240:]
        return np.flatnonzero(speed > .02)[-1]/240
    ways = np.arange(6)*np.pi/3+.2
    assert np.mean([calm(True, w) for w in ways]) < .85*np.mean([calm(False, w) for w in ways])


def test_free_limbs_swing_when_the_weight_hangs_over_the_edge(herd):
    def shoved(swing, hard):
        one = live.Live(herd, herd[2].body)
        one.summed = False                            # the law by itself; in the sum the limbs swing with everything else
        one.swing.on, out = swing, 0.
        for i in range(640):
            if i == 120:
                one.shove(0., hard*one.tall**.5)
            one.tick()
            out = max(out, np.abs(one.swing.state["away"]).max())
        return one, out
    quiet, out = shoved(True, 0.)
    assert out == 0. and not quiet.swing.torque.any()                  # standing, it asks nothing
    one, out = shoved(True, .55)
    assert out > .05 and one.spans["turn"][4] > .9                     # it swung, stood,
    assert np.abs(one.swing.state["away"]).max() < .3*out              # and brings its limbs back
    legs = one.swing.k["catches"][0] > 0
    assert legs.any() and np.abs(one.swing.state["away"][0][legs]).max() < 1e-6          # never with what it stands on


def test_a_part_turning_has_its_own_moment(herd):
    """What the law is told of every part's spin is the simulation's own: with it, the joints' inertia is the whole one."""
    one = live.Live(herd, herd[0].body)
    for _ in range(4):
        one.tick()
    one.swing.see()
    s, k, f = one.spans, one.swing.k, herd.extents["F"]
    matrix = s["matrix"].reshape(f, f)
    line = s["wv"].reshape(f, -1) @ s["jv"].reshape(f, -1).T
    np.testing.assert_allclose(np.triu(line+k["part_turn"] @ k["part_spin"].T), np.triu(matrix), atol=1e-9)
    assert np.abs(k["part_turn"] @ k["part_spin"].T).max() > .1        # and it is not small


def test_no_joint_is_asked_for_more_than_its_share(herd):
    one = live.Live(herd, herd[0].body)
    for i in range(300):
        if i == 120:
            one.shove(.35, 0.)
        one.tick()
        assert (np.abs(one.calm.torque) <= resonance.STRENGTH*one.spans["peak"]+1e-9).all()
    assert one.spans["turn"][4] > .9


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="needs a display (xvfb-run will do)")
def test_the_window_shoves_what_is_dragged():
    pygame = pytest.importorskip("pygame")
    pytest.importorskip("moderngl")
    w = window.Window((900, 560))
    w.fill(["person", "dog"])
    w.run(5)
    x = w.here[1]
    at = [int(v) for v in w.seen(w.hips(x))]
    assert w.under(at) is x
    to = [at[0]+90, at[1]]
    for e in (pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=at), pygame.event.Event(pygame.MOUSEMOTION, pos=to, rel=(90, 0), buttons=(1, 0, 0)), pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=to)):
        assert w.handle(e)
    moving = x.live.spans["v"][[0, 2]]
    right = np.array([np.cos(w.yaw), -np.sin(w.yaw)])
    assert moving @ right > .2
    w.run(5)
    pygame.quit()


def test_a_muscles_own_tremor_is_as_small_as_a_real_one(herd):
    """Tenths of a millimetre at the person's hand; a severe one is far larger, and nobody falls of either."""
    def hand(level):
        one = live.Live(herd, herd[0].body)
        bone = next(i for i, b in enumerate(one.body.skeleton.bones) if b.name.startswith("Hand"))
        one.tremor.level, places = level, []
        for i in range(960):
            one.tick()
            if i >= 480:
                places.append(one.pose()[1][bone])
        assert one.spans["turn"][4] > .99
        wave = np.fft.rfft(np.array(places)-np.mean(places, 0), axis=0)
        wave[np.fft.rfftfreq(480, one.dt) < 2] = 0
        return 1e6*np.sqrt((np.fft.irfft(wave, 480, axis=0)**2).sum(1).mean())
    normal, severe = hand("normal"), hand("severe")
    assert 20 < normal < 600 and severe > 5*normal, (normal, severe)


def test_trouble_bends_the_knees_and_stiffens_the_core_and_then_lets_go(herd):
    from creature import crouch
    for one in herd:
        d = one.body.dynamics()
        was = d.center_of_mass()[1]
        d.angles[d.pins] += crouch.offsets(d)
        foot = min(d.skeleton.forward(d.angles, d.root, d.turn)[1][:, 1])
        d.angles[d.pins] -= crouch.offsets(d)
        assert foot > min(d.skeleton.forward(d.angles, d.root, d.turn)[1][:, 1])+.01*was    # with the hips held, the feet come up
        c = live.Live(herd, one.body)
        c.crouch.strength, c.ease.core = .5, 1.
        for _ in range(400):
            c.tick()
        rest = c.ease.tension.max()
        c.shove(.2*c.tall**.5, 0.)
        for _ in range(60):
            c.tick()
        assert c.crouch.amount > .2 and c.ease.tension.max() > rest+.3
        c.crouch.strength = c.ease.core = 0.
        for _ in range(1500):
            c.tick()
        assert c.crouch.amount < .01 and np.allclose(c.spans["target"], c.crouch.pose, atol=.01)


def test_every_law_can_be_scaled_at_every_joint(herd):
    def run(law=None, by=1.):
        c = live.Live(herd, herd[1].body)
        c.summed = False                                            # per-law scaling (`balance`, `swing`, ...) runs on the spring-law controller
        c.ease.strength, c.ease.core, c.ease.local, c.crouch.strength = .6, 1., 1., 1.
        c.spans["adrift"][0] = .6
        if law:
            c.scale[law][:] = by
        for i in range(260):
            if i == 200:
                c.shove(.9*c.tall**.5, 0.)
            c.tick()
        return c.spans["q"].copy()
    plain = run()
    np.testing.assert_array_equal(plain, run())
    for law in live.LAWS:
        assert np.abs(run(law, .3)-plain).max() > 1e-6, law


def test_a_falling_person_steps_to_where_the_weight_is_going(herd):
    c = live.Live(herd, herd[0].body)
    c.stepping.strength = 1.
    for i in range(400):
        if i == 60:
            c.shove(.7*c.tall**.5*np.sin(.3), .7*c.tall**.5*np.cos(.3))
        lifted = c.stepping.foot
        c.tick()
        if lifted is not None and c.stepping.foot is None:
            break
    else:
        raise AssertionError("no foot came down")
    step = c.stepping
    foot = step.at(lifted)[[0, 2]]
    assert c.spans["turn"][4] > .95 and foot[1]-step.start[2] > .05*c.tall             # forward, the way it was pushed
    assert np.linalg.norm(foot-step.end) < .1*c.tall, (foot, step.end)
    assert c.spans["firm"].max() > 1.5 and c.spans["soak"].max() > 2                 # its leg braces for the landing
    still = live.Live(herd, herd[0].body)
    still.stepping.strength = 1.
    for _ in range(400):
        still.tick()
    assert not still.stepping.steps                                        # nothing pushes it, so it stays where it is


def test_a_hard_shove_hurts_more_than_standing(herd):
    def suffered(v):
        c = live.Live(herd, herd[0].body)
        for i in range(600):
            if i == 60:
                c.pain.clear()
                c.shove(v*c.tall**.5, 0.)
            c.tick()
        return c.pain
    calm, fell = suffered(0.), suffered(1.2)
    assert calm.worst[:, 0].max() < .2 and calm.worst[:, 1].max() < .01
    for kind in range(len(aware.KINDS)):
        assert fell.damage[:, kind].sum() > 1.2*calm.damage[:, kind].sum(), aware.KINDS[kind]
    assert (fell.damage >= 0).all() and fell.worst[:, 0].max() > .5


def test_quiet_ears_let_the_tension_go_and_a_push_brings_it_back(herd):
    one = live.Live(herd, herd[0].body)
    one.ease.strength = .6
    for _ in range(600):
        one.tick()
    slack = one.ease.tension.copy()
    assert one.ease.calm > .95 and slack.min() < .45                   # what does nothing goes slack,
    holds = np.abs(one.spans["torque"]) > .05*one.spans["peak"]
    assert holds.any() and slack[holds].min() > slack.min()+.1         # what holds it up earns its tension back,
    assert one.spans["turn"][4] > .999                                 # and it does not sag
    one.shove(.3, 0.)
    for _ in range(40):
        one.tick()
    assert one.ease.tension.min() > .8


@pytest.mark.parametrize("name", ["ladybug", "mantis"])
def test_an_insect_stands_at_its_own_size(herd, name):
    one = live.Live(herd, anybody.load(STOCK[name][1]))
    assert one.dt < 1/1000 and one.body.skeleton.masses.sum() < .004
    high = one.spans["hips"][1]
    for i in range(720):
        if i == 240:
            one.shove(0., .4*one.tall**.5)
        one.tick()
    assert one.spans["turn"][4] > .99 and abs(one.spans["hips"][1]-high) < .02*one.tall


def test_two_centres_and_what_the_eyes_say(herd):
    c = live.Live(herd, herd[0].body)
    s = c.spans
    for _ in range(80):
        c.tick()
    weight, being = s["sense"][[15, 18, 16]].copy(), s["being"].copy()
    assert abs(weight-being[:3]).max() > .02*c.tall and being[4] > .99                # not the same place, and upright
    before = s["seen"].copy()
    assert before.shape == (2*aware.RAYS,) and (before >= 0).all() and (before <= 1).all() and np.ptp(before) > .1
    c.shove(.35*c.tall**.5, 0.)
    for _ in range(40):
        c.tick()
    assert abs(s["seen"]-before).max() > .005


def test_the_resting_pose_lets_go_until_the_ears_settle(herd):
    c = live.Live(herd, herd[1].body)
    c.spans["adrift"][0] = aware.LETS
    level = []
    for i in range(1900):
        if i == 520:
            c.shove(.3*c.tall**.5, 0.)
        c.tick()
        level.append(c.spans["adrift"][1])
    assert max(level[500:520]) < .1 and max(level[520:660]) > .5 and level[-1] < .1, (level[519], max(level[520:660]), level[-1])
    assert c.spans["turn"][4] > .95


def test_a_robot_has_a_cord_that_pulls_out(herd, tmp_path):
    from creature import gltf_io
    c = live.Live(herd, herd[1].body)
    c.cord = True
    s = c.spans
    for _ in range(240):
        c.tick()
    points = s["cord_at"].reshape(-1, 3)
    long = np.linalg.norm(np.diff(points, axis=0), axis=1).sum()
    assert s["cord_set"][8] == 1 and abs(long/s["cord_set"][7]-1) < .1 and points[:, 1].min() > -.01*c.tall
    s["hips"][0] -= 2*s["cord_set"][7]
    c.tick()
    assert s["cord_set"][8] == 0
    body = herd[1].body
    gltf_io.write(aware.fitted(body.rig, body.skeleton), tmp_path/"robot.glb")
    gltf_io.write(body.rig, tmp_path/"plain.glb")
    robot, plain = anybody.load(tmp_path/"robot.glb"), anybody.load(tmp_path/"plain.glb")
    assert any(m["name"] == "Power cord" for m in robot.rig.materials)
    np.testing.assert_allclose(robot.skeleton.masses, plain.skeleton.masses, rtol=1e-9)       # it is worn, not weighed


def test_everything_is_written_down_to_learn_from(herd):
    from creature import record
    rows = record.run(herd, herd[1].body, "thrown", np.random.default_rng(3))
    n = len(rows["time"])
    assert n > 100 and all(len(rows[k]) == n and np.isfinite(rows[k]).all() for k in (*record.SENSED, *record.DONE))
    assert rows["eyes"].shape[1:] == (2*aware.RAYS,) and rows["pain"].shape[2] == len(aware.KINDS)
    assert (np.diff(rows["damage"].sum((1, 2))) >= -1e-3).all() and abs(rows["ears"]).max() > .1


def test_the_stable_takes_a_creature_and_lays_it_out(tmp_path, monkeypatch):
    import json
    import zlib
    from base64 import b64decode
    from creature import stable
    monkeypatch.setattr(stable, "HOME", tmp_path/"stable")
    monkeypatch.setenv("CREATURE_NATIVE_CACHE", os.environ.get("CREATURE_NATIVE_CACHE") or str(live.native.cache()))
    data = STOCK["dog"][1].read_bytes()
    assert [stable.add(data, "Rex <b>!"), stable.add(data, "../Rex b")] == ["rex-b", "rex-b-2"]
    assert stable.names() == ["rex-b", "rex-b-2"] and stable.HOME.joinpath("rex-b.glb").read_bytes() == data
    said = json.loads(stable.kept("rex-b"))
    size = live.spans(live.Herd([anybody.load(STOCK["dog"][1])]).extents)
    assert said["creature"]["name"] == "Rex b" and len(zlib.decompress(b64decode(said["start"])))//8 == sum(size[n] for n in said["first"])
    with pytest.raises(Exception):
        stable.add(b"not a creature", "junk")
    assert len(stable.names()) == 2


def test_tipping_feels_like_nothing_and_then_like_everything(herd):
    c = live.Live(herd, herd[0].body)
    s = c.spans
    for _ in range(80):
        c.tick()
    assert s["tip"][0] < .05 and s["tip"][1] < .5
    felt = []
    for v in np.linspace(0, 1.2, 13):
        s["sense"][12] = v*c.tall**.5                       # only what it senses of its speed
        herd.run("past", s)
        felt.append((s["tip"][1], s["tip"][0]))
    near, urgent = np.array(felt).T
    assert (np.diff(near) > -1e-9).all() and near[-1] > 1.5 and urgent[-1] > .8 and s["tip"][2] > .7             # it says which way
    np.testing.assert_allclose(urgent, near**4/(1+near**4), atol=1e-9)


def test_the_off_foot_shifts_before_the_other_catches():
    hen = live.Herd([anybody.load(STOCK["hen"][1])])
    c = live.Live(hen, hen[0].body)
    c.stepping.strength = 1.
    s, seen = c.spans, []
    for i in range(420):
        if i == 40:
            c.shove(.7*c.tall**.5*np.sin(.3), .7*c.tall**.5*np.cos(.3))
        c.tick()
        now = int(s["shift"][1]), int(s["stride"][1])
        assert not now[0] or now[0] != now[1]              # never the same foot
        if not seen or seen[-1] != now:
            seen.append(now)
    assert s["shift"][4] >= 1 and any(a for a, _ in seen), seen
    c.stepping.shifts = 0.
    assert c.stepping.strength == 1.
