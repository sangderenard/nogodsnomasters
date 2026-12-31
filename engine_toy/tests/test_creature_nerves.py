"""The nervous system: signals go along the body, any creature fits, and lessons are what really happened next."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from creature import anybody, live, nerves, record, window

STOCK = {file.stem: file for _, group, file in window.stock()}


def test_lines_follow_the_body():
    near, up, down = nerves.lines([-1, 0, 1, 0])                    # hips, thigh, shin, and another thigh
    assert set(np.flatnonzero(near[2])) == {1, 3} and set(np.flatnonzero(near[0])) == {1}
    assert set(np.flatnonzero(down[3])) == {0, 1, 2} and set(np.flatnonzero(up[0])) == {1, 2, 3, 4}
    assert down[3, 2] > down[3, 1] > down[3, 0] > 0                 # it fades on the way
    for a in (near, up, down):
        assert (a.sum(1) < 1+1e-9).all() and not a[5:].any() and not a[:, 5:].any()


def test_a_joint_hears_the_brain_only_along_the_body():
    r = np.random.default_rng(0)
    w = nerves.fresh()
    feeds = {k: v[:nerves.NODES] if v.ndim == 2 else v[:1] for k, v in nerves._example(1, 3).items()}
    before = nerves.plain(w, feeds)
    louder = {**feeds, "x": feeds["x"].copy()}
    louder["x"][0] += r.normal(size=nerves.FEATURES)
    assert abs(nerves.plain(w, louder)-before)[1:8].max(1).min() > 1e-9
    for wire in ("near", "up", "down"):
        feeds[wire], louder[wire] = 0*feeds[wire], 0*louder[wire]
    np.testing.assert_array_equal(nerves.plain(w, louder)[1:], nerves.plain(w, feeds)[1:])


def test_lessons_are_what_happened_next(tmp_path):
    record.record(("Hen", 0, STOCK["hen"], tmp_path, 2, 0))
    one = live.Herd([anybody.load(STOCK["hen"])])[0]
    like = nerves.describe(one)
    lesson = nerves.Recording(tmp_path/"hen.npz", like)
    z = np.load(tmp_path/"hen.npz")
    i = lesson.usable[[0, 40, -1]]
    assert (lesson.run[i] == lesson.run[i+nerves.LATER]).all()
    felt, asked = lesson.felt(i), lesson.answers(i)
    n = lesson.n
    assert felt.shape == (3, nerves.NODES, nerves.FEATURES) and np.isfinite(felt).all() and not felt[:, n+1:].any()
    np.testing.assert_allclose(asked[:, 1:n+1, 0], z["joints"][i+nerves.SOON]-z["joints"][i], atol=1e-6)
    np.testing.assert_allclose(asked[:, 0, 0], z["tip"][i+nerves.SOON, 0]-z["tip"][i, 0], atol=1e-6)
    lessons = nerves.Lessons([lesson])
    feeds, y = lessons.batch(np.random.default_rng(0), lambda o: o.usable, creatures=2)
    assert nerves.plain(nerves.fresh(), feeds).shape == y.shape == (nerves.BATCH*nerves.NODES, nerves.ASKED)
    assert np.isfinite(y).all() and abs(feeds["x"]).max() <= 8
