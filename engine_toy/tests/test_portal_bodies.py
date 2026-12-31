"""The portals' files play what the code poses: every clip's keys, read back out of the .glb, give the same bones."""
import json
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import portal_bodies as bodies                      # noqa: E402
import portal_scenes as scenes                      # noqa: E402
from creature.skeleton import matrix                # noqa: E402

LOOKS = [("tube", s) for s in bodies.TUBES] + [("door", s) for s in bodies.DOORS]


def _file(path):
    raw = path.read_bytes()
    size, = struct.unpack_from("<I", raw, 12)
    head, data = json.loads(raw[20:20 + size]), raw[28 + size:]

    def read(i):
        a = head["accessors"][i]
        n = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
        at = head["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(data, "<f4", a["count"] * n, at).reshape(a["count"], n).astype(float)
    return head, read


def _bones(head, read, clip, key):
    """The world matrices of the joints at one key."""
    moved = {}
    for c in clip["channels"]:
        moved[c["target"]["node"], c["target"]["path"]] = read(clip["samplers"][c["sampler"]]["output"])[key]
    joints, nodes = head["skins"][0]["joints"], head["nodes"]
    parent = {child: i for i in joints for child in nodes[i].get("children", ())}
    world = {}
    for i in joints:
        own = np.eye(4)
        own[:3, :3] = matrix(moved.get((i, "rotation"), (0, 0, 0, 1))) @ np.diag(moved.get((i, "scale"), (1, 1, 1)))
        own[:3, 3] = moved.get((i, "translation"), nodes[i]["translation"])
        world[i] = world[parent[i]] @ own if i in parent else own
    return np.array([world[i] for i in joints])


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    at = tmp_path_factory.mktemp("portals")
    assert len(list(scenes.write(at))) == 6
    return at


@pytest.mark.parametrize("kind,skin", LOOKS)
def test_the_file_plays_what_the_code_poses(folder, kind, skin, monkeypatch):
    poses = {}
    made = bodies.clip
    monkeypatch.setattr(bodies, "clip", lambda body, name, p, times: poses.setdefault(name, p) and made(body, name, p, times))
    scenes.clips(kind, skin)
    seen = 0
    for tail in ("", "-traveller"):
        head, read = _file(folder / f"portal-{kind}-{skin}{tail}.glb")
        for clip in head["animations"]:
            for key in (0, len(poses[clip["name"]]) // 2, -1):
                turns, places = poses[clip["name"]][key]
                got = _bones(head, read, clip, key)
                assert np.allclose(got[:, :3, :3], turns, atol=2e-5), (clip["name"], key)
                assert np.allclose(got[:, :3, 3], places, atol=2e-5), (clip["name"], key)
            seen += 1
    assert seen == len(poses) >= 3


def test_the_traveller_goes_right_through():
    for skin in bodies.TUBES:
        own, traveller = scenes.clips("tube", skin)
        assert traveller[0].times[-1] == own[0].times[-1]
        assert np.linalg.norm(traveller[0].root[-1] - traveller[0].root[0]) > 4


def test_the_sheet_lies_over_whoever_leans_on_it():
    at = scenes.travel.stood("press", (0, 0, scenes.DOOR_SCENES["sheet"][1]), (0, 0, -1))
    corners = np.concatenate([c for _, c, _ in scenes._person(at)])
    pushed = bodies.membrane(corners)
    assert pushed.max() == pytest.approx(-corners[..., 2].min() + 0.006, abs=0.02)
    assert (pushed > 0.03).mean() > 0.2                       # a whole body, not two hands
    assert not pushed[0].any() and not pushed[-1].any() and not pushed[:, 0].any() and not pushed[:, -1].any()
