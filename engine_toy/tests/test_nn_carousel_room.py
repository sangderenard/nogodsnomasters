"""The NN carousel's place in a map: every part of it on the pose the table sends for it. Needs the compiled rows (test_nn_carousel_poses)."""
from test_nn_carousel_poses import LAWS, baked, gear, pytestmark  # noqa: F401

import nn_carousel
import nn_carousel_room as room


def test_the_map_gives_every_moving_part_the_pose_its_table_sends(tmp_path):
    keys = list(nn_carousel.NETWORKS)
    level = room.level((1.5, 0., 2.), LAWS)
    level.state = baked.State(gear.LEVER_DEG, 52.5, 105., {keys[0]: 25, keys[3]: 2, keys[4]: baked.IN_HAND})
    assert level.seat(10) == 24
    poses = {}
    for node in room.compose(level.placements)["nodes"]:
        poses.setdefault(level.pose_of(node["identity"]), []).append(node["identity"])
    assert sorted(poses) == [0, *range(10, 24)]                 # what stands still, the bodies, the cards, and the cables drawn apart
    assert all(baked.is_cable(room.short(name)) for name in poses[23]) and not any(baked.is_cable(room.short(name)) for name in poses[0])
    for card, pose in enumerate(level.cards, 1):
        assert all(room.short(name).startswith(f"turn.card{card}") for name in poses[pose])
    drawn, at = {}, 700
    for identity, corners, *_ in level.meshes():
        drawn[identity] = at
        at += len(corners)
    records = list(level.records(tmp_path, {}, drawn, []))
    program = (tmp_path / "chips" / f"{room.CAROUSEL}.program.txt").read_text().splitlines()
    assert "poses poses " + " ".join(map(str, range(10, 23))) in program and f"mesh mesh 700 {baked.CORNERS}" in program
    assert program.index("if moved") < program.index("end") < program.index(f"mesh mesh 700 {baked.CORNERS}")
    seen = {pose for pose in level.cards if f"map_hidden_pose {pose}" not in records}
    assert seen == {level.cards[0], level.cards[3]} and "map_hidden_pose 23" in records
