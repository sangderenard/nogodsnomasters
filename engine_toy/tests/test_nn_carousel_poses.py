"""The carousel's baked poses, run by the rows Turing compiled, against the machine built standing where they say.

The rows are made with nn_carousel_poses.row_request and nodus/tools/turing_row_tool_compiler.py; NN_CAROUSEL_LAWS is the folder they are in."""
import ctypes
import os
from pathlib import Path
import shlex

import numpy as np
import pytest

import nn_carousel as nn
import nn_carousel_lift as gear
import nn_carousel_poses as baked

LAWS = Path(os.environ.get("NN_CAROUSEL_LAWS", "no such folder"))
pytestmark = pytest.mark.skipif(not LAWS.is_dir(), reason="NN_CAROUSEL_LAWS names no folder of compiled rows")
K = list(nn.NETWORKS)
WORLD = baked.about(np.zeros(3), (0., 1., 0.), .7)
WORLD[:3, 3] = 3.2, .9, -4.1
STATES = (baked.State(), baked.State(30., -45., 0., {K[0]: 25, K[1]: 48, K[3]: 2, K[4]: 13}),
          baked.State(gear.LEVER_DEG, 150., 105.), baked.State(gear.LEVER_DEG, -37.5, 60., {K[2]: 47, K[5]: 24, K[6]: 1}))


def run(name, **columns):
    """One call of a compiled row with these inputs -> its outputs."""
    (abi,) = (LAWS / name / "product" / "backend").glob("*.nodus_buffer_abi.txt")
    lines = [shlex.split(line) for line in abi.read_text().splitlines()]
    shapes = {w[2]: [int(n) for n in w[5:]] for w in lines if w[0] == "VALUE"}
    names, outputs = ({w[1]: w[2] for w in lines if w[0] == "COLUMN"}, [w[2] for w in lines if w[:2] == ["VALUE", "OUTPUT"]])
    data = {v: np.zeros(shapes[v]) if v in outputs else np.array(columns[names[v]], float).reshape(shapes[v]) for v in shapes}
    order = [w[1] for w in lines if w[0] == "BUFFER"]
    library = ctypes.CDLL(str(abi.with_name(f"{name}_row.dll")))
    library[f"{name}_row"]((ctypes.c_void_p * len(order))(*(data[v].ctypes.data for v in order)), None)
    return {names[v]: data[v] for v in outputs}


HUNG = {"hung_lever": 0., "hung_turn": 0.}


def corners(node):
    """A part's corners; of one that is round and may be turned on itself, two points on its axis."""
    from vehicle_mesh import _node_solid_geometry
    way = node.get("lathe_axis") if node.get("lathe_axis") is not None else node.get("annulus_axis")
    if way is not None:
        at = np.asarray(node["reference_position"], float)
        return np.array((at, at + .01 * np.asarray(way, float)))
    try:
        return np.asarray(_node_solid_geometry(node)[0], float).reshape(-1, 3)
    except ValueError:
        return None


@pytest.fixture(scope="module")
def home():
    graph, joints, _ = baked._closed()
    owner = {part: k for k, name in enumerate(baked.BODIES) for part in joints[name]["parts"]}
    for node in graph["nodes"]:
        short = node["identity"].split("nn-carousel.")[-1]
        if short.startswith("turn.card"):
            owner[node["identity"]] = len(baked.BODIES) + int(short[9:].split(".")[0]) - 1
    return {n["identity"]: corners(n) for n in graph["nodes"]}, owner


@pytest.fixture(scope="module")
def rom():
    return baked.pose_constants(WORLD)


@pytest.mark.parametrize("state", STATES)
def test_the_baked_poses_stand_it_where_it_is_built(state, home, rom):
    at_home, owner = home
    poses = run("carousel_poses", **state.fields(), **HUNG, **rom)["poses"].reshape(-1, 4, 4).swapaxes(1, 2)
    seen, off = set(), []
    for node in state.machine().build_graph()["nodes"]:
        name = node["identity"]
        there = corners(node)
        if there is None or at_home.get(name) is None or baked.is_cable(name):
            continue
        pose = poses[owner[name]] if name in owner else np.eye(4)
        here = at_home[name] @ WORLD[:3, :3].T + WORLD[:3, 3]
        there = there @ WORLD[:3, :3].T + WORLD[:3, 3]
        if len(here) != len(there):                         # the notched disc, which is cut into other triangles once turned
            continue
        gap = np.abs(here @ pose[:3, :3].T + pose[:3, 3] - there).max()
        seen.add(owner.get(name))
        if gap > 2e-5:
            off.append((name, round(1e3 * float(gap), 3)))
    assert not off, off[:6]
    full = {len(baked.BODIES) + k for k, place in enumerate(state.numbers()) if place > 0}
    assert seen == {None, *range(len(baked.BODIES)), *full}


def test_a_card_is_in_a_holder_or_put_away_or_in_hand(rom):
    hidden = np.eye(16)[15]
    seat = np.array([[1., -1., 0., 3., 5., 8., 5.]])           # held, away, in hand, in the wrong side, two in one holder, and one more held
    out = run("carousel_poses", lever=0., turn=0., door=0., seat=seat, **HUNG, **rom)
    cards = out["poses"][len(baked.BODIES):]
    assert cards[0, 15] == 1. and np.abs(cards[0].reshape(4, 4) - np.eye(4)).max() < 1e-9
    assert (cards[1] == hidden).all()
    assert all(cards[k, 15] != 1. for k in (2, 3, 4, 6)) and cards[5, 15] == 1.       # `field_poses` passes over these
    assert out["full"].ravel()[:8].tolist() == [1, 0, 0, 0, 2, 0, 0, 1]
    assert (out["poses"][:, 15][:len(baked.BODIES)] == 1.).all()


def test_an_empty_holder_goes_round_too(rom):
    for turn in (0., 60.):
        frames = run("carousel_poses", lever=gear.LEVER_DEG, turn=turn, door=0., seat=-np.ones((1, baked.CARDS)), **HUNG, **rom)["holders"].reshape(-1, 4, 4).swapaxes(1, 2)
        for place in (1, 2, 30, 48):
            state = baked.State(gear.LEVER_DEG, turn, 0., {K[1 - place % 2]: place})
            card = next(p for p in state.machine().parts if p.attributes.get("nn_network"))
            jobs = np.asarray(card.position)                    # the board's middle: half its size from the corner the pose is of
            half = frames[place - 1] @ (.027, .068, 0., 1.)
            assert np.abs(half[:3] - (WORLD @ (*jobs, 1.))[:3]).max() < 1.7e-3


def test_the_cables_are_drawn_again_only_when_something_they_hang_from_has_moved(rom):
    at = {"lever": gear.LEVER_DEG, "turn": 15., "seat": -np.ones((1, baked.CARDS))}
    first = run("carousel_poses", **at, door=0., hung_lever=-1., hung_turn=0., **rom)
    hung = {"hung_lever": first["hung_lever_next"], "hung_turn": first["hung_turn_next"]}
    assert first["moved"] > 0. and run("carousel_poses", **at, door=90., **hung, **rom)["moved"] == 0.
    assert run("carousel_poses", **{**at, "turn": 16.}, door=90., **hung, **rom)["moved"] > 0.


def test_it_refuses_a_state_it_cannot_be_in():
    for wrong in ({"seats": {K[0]: 2}}, {"seats": {K[0]: 1, K[2]: 1}}, {"seats": {K[0]: 49}}, {"turn": 20.}, {"lever": 100.}, {"seats": {"no such": 1}}):
        with pytest.raises(ValueError):
            baked.State(**wrong)


@pytest.mark.parametrize("lever,turn", ((0., 0.), (0., 165.), (90., -165.), (gear.LEVER_DEG, 52.5), (gear.LEVER_DEG, -97.5), (40., 30.)))
def test_the_cables_hang_as_they_are_built(lever, turn):
    made = baked.cables()
    assert made["corners"] == baked.CORNERS
    mesh = run("carousel_cables", lever=lever, turn=turn, **baked.cable_constants(WORLD))["mesh"].reshape(-1, 6)
    materials, counts, rows = baked._hanging((lever, turn))
    material, built = np.repeat(materials, counts), rows.reshape(-1, 3, 6)
    for name, (first, count) in made["bent"].items():
        want = built[material == name][..., :3].reshape(-1, 3) @ WORLD[:3, :3].T + WORLD[:3, 3]
        got = mesh[first:first + count, :3]
        want = {tuple(np.round(p / 1e-3).astype(int)) for p in want}
        # every baked corner is within a millimetre of one that is built
        near = {(x + i, y + j, z + k) for x, y, z in want for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)}
        assert all(tuple(np.round(p / 1e-3).astype(int)) in near for p in got)
    length = np.linalg.norm(mesh[:, 3:], axis=1)
    assert .9 < length.min() and length.max() < 1.1
