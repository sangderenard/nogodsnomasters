"""The nexus as a level: its room can be walked and jumped in, its doors are bodies with poses, its machine is a real one."""
import numpy as np
import pytest

import holodeck_machines as machines
import hub_doorman as doorman
import hub_level as hub
import hub_room as room
import labyrinth
import labyrinth_stone


@pytest.fixture(scope="module")
def level():
    made = hub.level((-5.0, 0.0, 7.0), None)
    made.seat(20)
    return made


def _free(level, x, y, z, r=0.24, tall=1.75):
    low, high = np.array([x - r, y + 0.01, z - r]), np.array([x + r, y + tall, z + r])
    return not any((low < b).all() and (high > a).all() for _, a, b in level.solids())


def test_the_wall_is_round_and_open_only_at_the_four_hallways(level):
    for a in np.linspace(0, 2 * np.pi, 73):
        x, z = np.sin(a), np.cos(a)
        hallway = min(abs(x), abs(z)) * 4.55 < room.HALL / 2 - 0.24
        shut = min(abs(x), abs(z)) * 4.55 > room.HALL / 2
        assert _free(level, 4.12 * x, 0, 4.12 * z)
        assert _free(level, 4.55 * x, 0, 4.55 * z) if hallway else not shut or not _free(level, 4.55 * x, 0, 4.55 * z)
    for x, z in labyrinth.WAYS:
        assert all(_free(level, r * x, 0, r * z) for r in np.arange(4.0, labyrinth_stone.MOUTH - 0.3, 0.1))


def test_no_door_ever_stands_in_a_hallway():
    for n in range(1, room.MOST + 1):
        for a in room.ring(n) + 0.0:
            assert min(abs(np.sin(a)), abs(np.cos(a))) * room.DOOR_AT > room.HALL / 2 + 0.5, n


def test_a_doorway_can_be_reached_and_one_can_jump(level):
    assert doorman.REACH < 4.12
    assert _free(level, 0, 0.8, 0) and not _free(level, 0, 1.2, 0)


def test_each_bay_has_its_own_pose_and_the_stones_none(level):
    poses = {}
    for identity, corners, normals, at, *_ in level.meshes():
        poses.setdefault(identity.split("/")[1], set()).add(level.pose_of(identity))
        assert corners.shape == normals.shape and tuple(at) == ((0, 0, 0) if "/piece " in identity else (-5.0, 0.0, 7.0))
    assert poses.pop("stone") == poses.pop("hallways") == poses.pop("rock") == {0}
    assert sorted(p for each in poses.values() for p in each) == list(range(21, 21 + room.MOST + labyrinth.COUNT))
    assert level.pose_of("Nexus rack/rack/portal-nexus/x") == 20


def test_the_torches_light_the_room():
    assert hub.finish("hub-flame").pbr_record()[8] > 5 and hub.finish("hub-cobble-0").pbr_record()[8:11] == [0, 0, 0]


def test_every_chip_answers_as_its_board_says(level):
    site = machines.Site(origin=(-5.0, 0.0, 7.0), door_poses=level.bays, stones=level.stones, membrane=(), pictures=(), picture_size=())
    for unit in (hub.NEXUS_UNIT, hub.MAZE_UNIT):
        assert not machines.wrong_answers(unit, machines.starts(unit, site))
    chips = machines.circuit(hub.NEXUS_UNIT).chips()
    assert {"admit", "through", "hub_ring", "field_poses"} <= set(chips) and chips["hub_ring"].source == "hub_rows:RING_SOURCE"


def test_a_lamp_goes_with_the_body_that_carries_it(tmp_path):
    from blank_map_render import carried_lamps

    scene = tmp_path / "scene.txt"
    scene.write_text('emissive_light 0 0 0 1 1 1 1 "flame" "bay 0"\nemissive_light 0 0 0 1 1 1 1 "led" "Render rack"\n', encoding="utf-8")
    parts = [[0, 3, "flame", "Nexus/bay 0/flame", None, None, None, None, None, None, None, "bay 0"],
             [3, 3, "led", "Service cabinet/led", None, None, None, None, None, None, None, "Render rack"]]
    assert carried_lamps(scene, parts, {"Nexus/bay 0/flame": 7}) == ['light_pose "bay 0" 7']
    assert carried_lamps(scene, parts, {"Nexus/bay 0/flame": 7}) == []
    assert scene.read_text(encoding="utf-8").count("light_pose") == 1
