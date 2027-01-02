"""The second body of the holodeck: its walk, the cord it sees and is held by, and the pointers of the rack's knobs. The laws are
taken as they are written; what runs in a level is their compiled chips."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")

import avatar_battery
import avatar_body as body
import avatar_card as card
import avatar_cord as cord
import avatar_pack as pack
import holodeck_double as double
import holodeck_rows as rows
import holodeck_world as world
import rack_photo_regions

T = lambda v: torch.tensor(np.asarray(v, float))          # noqa: E731
AT = np.array((1.5, 0.0, 2.0))


def law(source, name):
    space = {}
    exec(source, space)
    return space[name + "_row"]


def sized(law_, constants):
    for name, value in constants.items():
        assert np.shape(value) == tuple(law_[1][name]), name
    return {name: T(value) for name, value in constants.items()}


@pytest.fixture(scope="module", params=[1.3, 3.0])
def walked(request):
    """The body along a line at a speed: its poses at every sixtieth of a second while it goes."""
    gait, speed, dt = law(card.GAIT_SOURCE, "avatar_gait"), request.param, 1 / 58
    K = sized(card.LAWS["avatar_gait"], card.gait_constants())
    state, x, out = dict(stood=[[0.0, 0, 0]], going=[[0.0]], phase=[[0.0]], gain=[[0.0]]), 0.0, []
    for _ in range(150):
        x += speed * dt
        pose = np.eye(4)
        pose[3, :3] = 0, 0, x
        got = gait(T(pose.reshape(1, 16)), T([[0, 1.65, x, 0, 0, 1.0]]), **{n: T(v) for n, v in state.items()}, elapsed=T([[dt]]), **K)
        state = {n: got[k].numpy() for k, n in enumerate(state)}
        out.append(got[4].numpy().reshape(-1, 4, 4))
    return np.array(out[50:]), dt


def _feet(poses):
    at = {}
    for side in ("left", "right"):
        region = f"{side}_ankle"
        points = body.triangles(region)[0] + body._part(region)[2]
        at[side] = (np.c_[points, np.ones(len(points))] @ poses[:, 1 + body.LIMBS.index(region)])[:, :, :3], points[:, 1] < 0.02
    return at


def test_a_standing_foot_stays_where_it_stands(walked):
    poses, dt = walked
    feet, slid = _feet(poses), []
    for k in range(1, len(poses)):
        side = min(feet, key=lambda s: feet[s][0][k, :, 1].min())
        points, sole = feet[side]
        slid.append(np.linalg.norm((points[k] - points[k - 1])[sole].mean(0)[[0, 2]]) / dt)
    assert np.median(slid) < 0.05
    lowest = min(points[:, :, 1].min() for points, _ in feet.values())
    assert -0.03 < lowest < 0.03


def test_the_joints_hold_together(walked):
    poses, _ = walked
    bones = [b[0] for b in body._model().bones]
    _, heads = body.stance()
    floor = body._skin()[3]
    for one, other, bone in (("left_thigh", "left_shin", "Shin.L"), ("left_shin", "left_ankle", "Foot.L"), ("left_upper_arm", "left_forearm", "Forearm.L"),
                             ("left_forearm", "left_palm", "Hand.L"), (None, "left_upper_arm", "Upper arm.L")):
        joint = np.r_[(heads[bones.index(bone)] - [0, floor, 0]) * body.SCALE, 1]
        a, b = (0 if region is None else 1 + body.LIMBS.index(region) for region in (one, other))
        assert np.allclose(joint @ poses[:, a], joint @ poses[:, b], atol=1e-9), bone


@pytest.mark.parametrize("source", [0.0, 1.0])
def test_the_cord_is_drawn_from_the_post_to_the_body(source):
    import holodeck_room as room
    seat = np.array((*(AT + room.BODY + (0, 1.65, 0)), *room.FACING))
    points = cord.rest(seat, *pack.plug_at(AT))[0]
    K = double.lead_constants(AT, world.BOX, pack.worn_box(), pack.post_boxes(AT))
    pose = np.eye(4)
    pose[3, :3] = seat[:3] - (0, 1.65, 0)
    drawn = law(double.LEAD_SOURCE, "holodeck_lead")(T(points), T(pose.reshape(1, 16)), T([[1.0]]), T([[source] + [0] * 7]), **sized(double.LEAD_LAW, K)).numpy()
    faces = drawn[:480, :9].reshape(-1, 3, 3)
    normal = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
    line = points + (np.asarray(K["moved"])[0] if source == 0.0 else 0.0)
    middle = faces.mean(1)
    near = line[np.argmin(np.linalg.norm(middle[:, None] - line[None], axis=2), axis=1)]
    assert (np.linalg.norm(middle - near, axis=1) < 0.35).all()                 # the skin lies round the cord's own points
    assert ((normal * (middle - near)).sum(1) > 0).all()                        # and is seen from outside


def test_every_pointer_turns_as_its_photograph_does():
    import holodeck_machines as machines
    knobs = [(1.0 + k, 2.0 - 0.1 * k, 0.1 * k, value, step) for k, (_, _, value, step) in enumerate(machines.KNOBS)]
    turn = [k % 5 - 2 for k in range(rows.KNOBS)]
    K = sized(rows.LAWS["holodeck_displays"], rows.displays_constants([(0, 0)] * rows.GAUGES, [(0, 0)] * rows.LAMPS, knobs))
    given = {**{f"n{k}": T([[1.0]]) for k in range(rows.VALUES)}, **{f"v{k}": T([[120.0]]) for k in range(rows.UNITS_LIT)},
             **{f"k{k}": T([[value + step * turn[k]]]) for k, (_, _, value, step) in enumerate(machines.KNOBS)}}
    poses = law(rows.DISPLAYS_SOURCE, "holodeck_displays")(**given, elapsed=T([[0.5]]), since=T([[0.0]]), held=T(np.zeros((rows.GAUGES, 1))), **K)[0].numpy()
    want = [rack_photo_regions.rotate_pointer((x, y, 0), np.degrees(off) + 45 * t) for (x, y, off, *_), t in zip(knobs, turn)]
    assert len(poses) == len(machines.GLASS) + len(machines.POINTERS)
    assert np.allclose(poses[-rows.KNOBS:], want, atol=1e-9)


@pytest.mark.parametrize("name", [*rows.LAWS, *card.LAWS])
def test_a_law_takes_its_columns_in_the_order_they_are_declared(name):
    source, takes, _ = {**rows.LAWS, **card.LAWS}[name]
    assert [x.strip() for x in source[source.index("(") + 1:source.index("):")].replace("\n", " ").split(",")] == list(takes)


def test_a_jerk_is_more_than_a_stop():
    """What is over one of `taut` draws the body back (signal_relays, `held`)."""
    assert cord.PULLS > 1.0 and avatar_battery.JERK > 1.0


def test_no_row_is_asked_to_take_more_fields_than_it_can():
    """`field_tensors` takes 32 (nodus chip_rows.h); the builder finds out only at the end of a lay."""
    import holodeck_machines as machines
    for unit in (*machines.UNITS, machines.PACKED, machines.HANDSET, machines.SIDEARM, machines.WALLS, machines.FACES):
        for step in machines.steps(unit.program):
            assert len(getattr(step, "fields", ())) <= 32, unit.name
