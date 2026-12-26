"""The bright studio's set uses the room it stands in."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import building_parts as b  # noqa: E402

FRONT, WIDTH = 6.83, 6.96


@pytest.fixture(scope="module")
def boxes():
    room = b.photo_studio(east_wall=False, studio_service=True, inset_panel=True,
                          front_extension=(WIDTH, FRONT), back=b.DARK_BACK)
    out = {}
    for n in room.document["nodes"]:
        half = n.get("body_half_extent_m")
        if half is None:
            continue
        reach = np.abs(np.asarray(n.get("box_axes", np.eye(3)), float).reshape(3, 3).T) @ np.asarray(half, float)
        at = np.asarray(n["reference_position"], float)
        out[n["identity"]] = (at - reach, at + reach)
    return out


def span(boxes, *names):
    held = [v for k, v in boxes.items() if any(k == n or k.startswith(n + "/") for n in names)]
    assert held, names
    return np.min([lo for lo, _ in held], axis=0), np.max([hi for _, hi in held], axis=0)


STANDING = ("key_left", "key_right", "fill_head", "fill_modifier", "kicker_left", "kicker_right", "background",
            "product_stage", "studio_camera", "oblique_camera", *(p for stand, held, _ in b.STUDIO_STANDS.values() for p in (stand, *held)))


def test_backdrop_hangs_on_the_rear_wall(boxes):
    lo, hi = boxes["shell/photo-studio-shell.sweep"]
    assert b.DARK_BACK <= lo[2] and hi[2] < b.DARK_BACK + .1


def test_set_reaches_through_the_room(boxes):
    lo, hi = span(boxes, *STANDING)
    assert hi[2] - lo[2] > .5 * (FRONT - b.DARK_BACK)
    assert lo[0] > .5 and hi[0] < b.CUTAWAY_RIGHT - b.CUTAWAY_DIVIDER - .7


def test_ways_through_stay_open(boxes):
    # (x, z) floor that has to stay clear: the electrical panel's front, and the walk from the arch to the office door
    for x0, x1, z0, z1 in ((0, .95, 1.4, 2.6), (5.45, 6.2, -2.9, 4.4), (5.45, 6.9, 4.5, 5.9)):
        for name in STANDING:
            lo, hi = span(boxes, name)
            assert hi[0] <= x0 or lo[0] >= x1 or hi[2] <= z0 or lo[2] >= z1, (name, (x0, x1, z0, z1))


def test_lights_face_the_subject():
    stand = b.STUDIO_SETS["open"]
    for name in ("key_left", "key_right", "fill", "kicker_left", "kicker_right"):
        x, z, yaw = stand[name]
        toward = math.degrees(math.atan2(stand["stage"][0] - x, stand["stage"][1] - z))
        assert abs((toward - yaw + 180) % 360 - 180) < 2, name


@pytest.mark.parametrize("light", ("underlight/modifier", "ceiling_fixture/modifier"))
def test_softboxes_over_and_under_lie_along_the_table(boxes, light):
    (lo, hi), = [v for k, v in boxes.items() if k.startswith(light) and k.endswith(".front_diffuser")]
    table_lo, table_hi = boxes["product_stage/product-stage.top"]
    assert hi[0] - lo[0] > 1.3 * (hi[2] - lo[2])
    assert table_lo[0] < lo[0] and hi[0] < table_hi[0]


def test_the_close_room_keeps_its_set():
    room = b.photo_studio()
    at = {n["identity"]: n["reference_position"] for n in room.document["nodes"]}
    assert np.allclose(at["product_stage/product-stage.top"], (3.12, 1.2025, 1.60))
    assert np.allclose(at["shell/photo-studio-shell.sweep"], (3.10, 1.285, .0305))


UNITS = ("stage", *(name + end for name in b.STUDIO_STANDS for end in ("", "_head")))


@pytest.fixture(scope="module")
def studio():
    """The open set as a room of its own, and its movable units."""
    room = b.photo_studio(east_wall=False, studio_service=True, inset_panel=True,
                          front_extension=(WIDTH, FRONT), back=b.DARK_BACK)
    graph = room.document
    return graph, b.studio_units(graph, room="")


def test_the_set_declares_its_movable_units(studio):
    graph, units = studio
    assert [u["unit"] for u in units] == list(UNITS)
    members = [part for u in units for part in u["members"]]
    assert len(members) == len(set(members))
    held = {u["unit"]: set(u["members"]) for u in units}
    every = [n["identity"] for n in graph["nodes"]] + [e["identity"] for e in graph["edges"]]
    fixed = {part for part in every if part.split("/")[0] not in
             {*b.STUDIO_STAGE, *(p for stand, carried, _ in b.STUDIO_STANDS.values() for p in (stand, *carried))}}
    assert {part.split("/")[0] for part in fixed} == {"shell", "ceiling_fixture", "bay_curtain", "branch_receptacle",
                                                    "photo_desk", "photo_screen", "photo_rack"}
    assert set(members) == set(every) - fixed
    assert "key_left_stand/light_table.tripod.leg_0" in held["key_left"]
    assert {"key_left_stand/light_table.tripod.mast", "key_left_stand/light_table.tripod.mast_top",
            "key_left/fresnel.lens", "key_left/fresnel.focus_knob"} <= held["key_left_head"]
    assert "studio_camera/studio-camera.button_finder" in held["camera_head"]
    assert "underlight_support/underlight-stand.base" in held["stage"]


def test_unit_points_and_bearings(studio):
    units = {u["unit"]: u for u in studio[1]}
    stand = b.STUDIO_SETS["open"]
    nodes = {n["identity"]: n for n in studio[0]["nodes"]}
    for name in b.STUDIO_STANDS:
        # a pole stands under its lamp's spigot, a tripod under its camera's pupil
        held, = (n["reference_position"] for k, n in nodes.items()
                 if k.split("/")[0] in b.STUDIO_STANDS[name][1] and n.get("part_role") in ("stand-spigot", "camera-pupil"))
        assert np.allclose(units[name]["at"], (held[0], 0, held[2])), name
        x, z = stand[name][:2]
        assert math.dist((held[0], held[2]), (x, z + b.DARK_BACK)) < .15, name
        assert units[name]["yaw_deg"] == units[name + "_head"]["yaw_deg"]
    for name in ("key_left", "key_right", "fill", "kicker_left", "kicker_right", "background"):
        assert abs((units[name]["yaw_deg"] - stand[name][2] + 180) % 360 - 180) < .1, name
    # a camera looks down its own -Z, so its bearing is half a turn past its placement's yaw
    assert abs(abs(units["camera"]["yaw_deg"]) - 180) < .1
    assert abs(units["oblique"]["yaw_deg"] - (stand["oblique"][2] - 180)) < .1
    assert np.allclose(units["stage"]["at"], (stand["stage"][0], 0, stand["stage"][1] + b.DARK_BACK))


def test_every_light_of_a_unit_moves_with_it(studio):
    from src.compiler.machine_studio_property_target import _package_studio_units

    graph, units = studio
    names = [n["identity"] for n in graph["nodes"]]
    # named photographic emitters (house_power_light) are fixture scopes; lens LEDs are emitting meshes of the heads
    faces = [n for n in names if n.endswith(("fresnel.lens", ".front_diffuser"))]
    leds = [n for n in names if n.endswith(".inlet")]
    named = {n.rpartition("/")[0] for n in faces}
    assets = {"material_index": {"led": 0, "dull": 1},
              "materials": {"pbr": {"floats_per_record": 11, "data": [0] * 8 + [1] * 3 + [0] * 11}}}

    def row(part, material):
        scope = part.rpartition("/")[0]
        return [0, 9, material, part, None, None, -1, 0, None, scope, False, scope]

    lines, owners, controls = [], {}, {}
    end = _package_studio_units(units, [row(n, "dull") for n in faces] + [row(n, "led") for n in leds], assets,
                                named, owners, controls, 1, lambda *v: lines.append(v), str)
    sets = {v[1]: v[2] for v in lines if v[0] == "studio_set"}
    assert sorted(sets.values()) == list(range(1, len(UNITS) + 1)) and end == len(UNITS) + 1
    lit = {v[1].strip('"'): v[2] for v in lines if v[0] == "light_pose"}
    groups = named | {n.rpartition("/")[0] for n in leds}
    assert set(lit) == {g for g in groups if g.split("/")[0] != "ceiling_fixture"}
    for group, pose in lit.items():
        fixture = group.split("/")[0]
        unit = ("stage" if fixture == "underlight" else
                ("fill" if fixture.startswith("fill_") else fixture) + "_head")
        assert pose == sets[unit], group
    assert controls["studio_camera/studio-camera.button_finder"] == sets["camera_head"]
    assert not any(part.startswith(("shell/", "ceiling_fixture/", "bay_curtain/", "branch_receptacle/"))
                   for part in owners)
