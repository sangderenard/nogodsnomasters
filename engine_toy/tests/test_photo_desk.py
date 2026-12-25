import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "turing"))

import building_parts as b  # noqa: E402
import photo_desk  # noqa: E402

FRONT, WIDTH = 6.83, 6.96
BUTTONS = ["prev", "next", "rack", "side", "place", "shoot", "all", "clear"]


@pytest.fixture(scope="module")
def studio():
    return b.photo_studio(east_wall=False, studio_service=True, inset_panel=True,
                          front_extension=(WIDTH, FRONT), back=b.DARK_BACK).document


def span(graph, *prefixes):
    held = [photo_desk._box_of(n) for n in graph["nodes"]
            if n["identity"].startswith(prefixes) and "body_half_extent_m" in n]
    assert held, prefixes
    return np.min([lo for lo, _ in held], axis=0), np.max([hi for _, hi in held], axis=0)


def test_eight_buttons_each_wired_to_the_card_and_named_for_the_desk(studio):
    from pcb import placed_panel_controls
    from studio_property import _face_controls

    keys = [n for n in studio["nodes"] if n.get("control_role") == "photo-command"]
    assert [n["setting"] for n in keys] == BUTTONS
    bindings = placed_panel_controls(studio["nodes"])
    for node, name in zip(keys, BUTTONS):
        assert node["identity"] == f"photo_desk/photo-keys.button_{name}"
        assert bindings[node["identity"]]["pin"] == name and bindings[node["identity"]]["firmware"] == photo_desk.SOURCE
    meshes = {n["identity"]: np.array([np.add(n["reference_position"], np.multiply(n["body_half_extent_m"], s))
                                       for s in (-1, 1)]) for n in keys}
    faces = _face_controls(studio["nodes"], meshes, board_controls=bindings)["photo_desk"]
    assert [(c["machine"], c["action"], c["rear"]) for c in faces] == [("photo_desk", name, False) for name in BUTTONS]


def test_the_card_has_its_two_chips_power_and_timing(studio):
    card, = (n for n in studio["nodes"] if n.get("photo_desk"))
    assert card["identity"] == "photo_desk/photo-server.card"
    chips = card["pcb_machine"]["boards"][0]["chips"]
    assert [(chip["name"], chip["kind"], chip["source"]) for chip in chips] == [
        ("photo_desk", "nodus", "nodus.studio.photo_desk"), ("studio_lights", "nodus", "nodus.studio.lights")]
    assert any(n["identity"] == "photo_desk/photo-server.power_board" for n in studio["nodes"])
    assert any(n["identity"] == "photo_desk/photo-server.card.Y1" and n["timing_crystal"] for n in studio["nodes"])
    low, high = span(studio, "photo_desk/photo-server.card")
    for name in ("power_board", "transformer"):
        other = [n for n in studio["nodes"] if n["identity"] == f"photo_desk/photo-server.{name}"]
        if other:
            a, c = photo_desk._box_of(other[0])
            assert high[0] <= a[0] or low[0] >= c[0] or high[2] <= a[2] or low[2] >= c[2], name


def test_every_studio_lamp_shines_and_has_a_dial(studio):
    from studio_property import _face_controls, studio_lamps

    lamps = studio_lamps(studio["nodes"])
    assert {lamp["group"].split("/")[0] for lamp in lamps} == {
        "ceiling_fixture", "key_left", "key_right", "fill_modifier", "kicker_left", "kicker_right", "background", "underlight"}
    fronts = {n["identity"].rpartition("/")[0]: n for n in studio["nodes"] if n.get("studio_dial")}
    assert all(fronts[lamp["group"]]["material"].endswith("-lit") and 0 < lamp["level"] <= 1 for lamp in lamps)
    knob = next(n for n in studio["nodes"] if n["identity"] == "fill_head/monolight-8.power")
    corners = np.array([np.add(knob["reference_position"], np.multiply(knob["body_half_extent_m"], s)) for s in (-1, 1)])
    face, = _face_controls(studio["nodes"], {knob["identity"]: corners})["fill_head"]
    assert (face["machine"], face["action"]) == ("studio_lights", "fill_modifier")


def test_the_desk_is_clear_of_the_camera_line_the_set_and_the_curtain(studio):
    low, high = span(studio, "photo_desk/", "photo_screen/")
    stage = photo_desk._box_of(next(n for n in studio["nodes"] if n["identity"].endswith("product-stage.top")))
    middle = .5 * (stage[0][0] + stage[1][0])
    assert low[0] < .05 and high[0] <= middle - .6
    assert FRONT - 2. < low[2] and high[2] < span(studio, "bay_curtain/")[0][2] - .45      # room to stand before it
    for unit in ("key_left", "key_right", "fill", "kicker_left", "kicker_right", "background", "camera_tripod",
                 "oblique_tripod", "product_stage"):
        a, c = span(studio, unit)
        assert high[0] <= a[0] or low[0] >= c[0] or high[2] <= a[2] or low[2] >= c[2], unit


def test_the_screens_name_their_pixels(studio):
    import dyno_desk
    from light_table_scene import compose

    screen, = photo_desk.panel_screens(studio)
    assert screen["identity"] == "photo_screen/photo-screen.glass" and screen["pixels"] == [960, 600]
    assert np.allclose(screen["half"], (.24, .15)) and np.allclose(screen["right"], (1, 0, 0))
    dyno = photo_desk.panel_screens(compose(dyno_desk.placements(0., 0.)))
    assert [s["pixels"] for s in dyno] == [[928, 576], [960, 600]]
    assert screen["shows"] == "photo_desk" and dyno[0]["shows"] == "EngineCycleSim"
    assert np.allclose(dyno[1]["right"], (0, 0, 1))          # the terminal is turned to the return


def test_the_room_the_lens_and_the_cord(studio):
    import copy

    from in_wall_parts import recessed_box
    from light_table_scene import Placement, compose, yaw

    graph = copy.deepcopy(studio)
    for node in graph["nodes"]:
        node["identity"] = "photo_studio/" + node["identity"]
    outlet = compose([Placement("branch_wiring/photo_studio_receptacle", recessed_box(entries=("top",)),
                                (0., .46, .90), yaw(np.pi / 2))])
    graph["nodes"] += outlet["nodes"]
    graph["rooms"] = {"photo_studio": {"at_m": [0., 0., 0.], "size_m": [WIDTH, 3.14, FRONT - b.DARK_BACK]}}
    graph["house_electrical"] = {"branches": [{"id": "photo_studio-receptacles", "room": "photo_studio",
                                              "outlet_normal": [1., 0., 0.]}]}
    graph["nodes"].append({"identity": "camera", "camera_optics": {
        "focal_mm": [28, 35, 50, 85], "focus_m": [.45, 1.], "f_numbers": [2.8],
        "backs": ["micro_four_thirds", "aps_c", "full_frame", "medium_44x33"]}})
    measured = photo_desk.survey(graph)
    assert measured["lens"] == {"shortest_mm": 28., "longest_mm": 85., "gate_width_mm": 36.,
                                "gate_height_mm": 24., "nearest_m": .45}
    room = measured["room"]
    assert (room["floor"], room["ceiling"]) == (0., 3.14)
    assert .81 < room["left"] < room["stage_x"] < room["right"] < WIDTH
    assert b.DARK_BACK < room["back"] < room["stage_z"] < room["front"] < 6.2
    assert np.isclose(room["table_height"], 1.219, atol=.002)
    graph["nodes"].pop()
    photo_desk.install_cord(graph)
    cores = [e for e in graph["edges"] if e["identity"].startswith("home-service/photo_studio/photo_desk/")]
    assert [e["conductor"] for e in cores] == ["line", "neutral", "protective-earth"]
    assert all(e["a"].endswith("recessed-box.socket_-1") and e["b"].endswith("photo-server.power_inlet")
               for e in cores)
    cord, = (n for n in graph["nodes"] if n["identity"] == "photo_desk_cord/photo-cord.cord")
    run = np.add(cord["sweep_points_m"], cord["reference_position"])
    assert run[:, 1].min() > -.001 and run[:, 0].min() > 0.          # on the floor, inside the west wall
