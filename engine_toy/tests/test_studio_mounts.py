"""The photo studio's stands, lamp brackets and camera mounts: do they fit, do they hold, and is the eye where it was."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import building_parts as b  # noqa: E402
import fasteners  # noqa: E402
import part_motion  # noqa: E402
import studio_mounts as s  # noqa: E402
from flash_parts import monolight  # noqa: E402
from hot_light_parts import fresnel  # noqa: E402
from studio_room_parts import studio_camera_head  # noqa: E402

LAMPS = ("key_left", "key_right", "fill", "kicker_left", "kicker_right", "background")
CAMERAS = {"camera": "studio_camera", "oblique": "oblique_camera"}
#: the lit house's camera-heads.txt before these mounts, less the room's place in the house (2.43, 3, 0)
EYES = {"camera": ((3.12, 1.397, 4.273), (0., 0., -1.)),
        "oblique": ((4.901778386951707, 1.587, 2.7486438453569915), (-.6946583704589973, 0., -.7193398003386512))}


def _part(machine, name):
    return next(p for p in machine.parts if p.identity.endswith(name))


@pytest.fixture(scope="module", params=("open", "close"))
def room(request):
    more = dict(east_wall=False, studio_service=True, inset_panel=True, front_extension=(6.96, 6.83), back=b.DARK_BACK)
    return request.param, b.photo_studio(**(more if request.param == "open" else {})).document


@pytest.fixture(scope="module")
def nodes(room):
    return {n["identity"]: n for n in room[1]["nodes"]}


def _at(node):
    return np.asarray(node["reference_position"], float)


@pytest.mark.parametrize("unit", CAMERAS)
def test_the_eyes_have_not_moved(room, nodes, unit):
    if room[0] == "close":
        pytest.skip("the lit house has the open set")
    glass, = (n for k, n in nodes.items() if k.startswith(CAMERAS[unit] + "/") and n.get("part_role") == "camera-pupil")
    assert np.allclose(glass["reference_position"], EYES[unit][0], atol=1e-12)
    assert np.allclose(glass["lathe_axis"], EYES[unit][1], atol=1e-12)


@pytest.mark.parametrize("unit", CAMERAS)
def test_every_pan_axis_is_under_the_pupil(room, nodes, unit):
    glass, = (n for k, n in nodes.items() if k.startswith(CAMERAS[unit] + "/") and n.get("part_role") == "camera-pupil")
    eye = _at(glass)
    for part in (f"{unit}_panorama/panoramic-mount.turn", f"{unit}_geared_head/geared-head.pan",
                 f"{unit}_tripod/light_table.tripod.mast_top"):
        assert np.allclose(_at(nodes[part])[[0, 2]], eye[[0, 2]], atol=1e-9), part


@pytest.mark.parametrize("unit", LAMPS)
def test_a_stud_stands_under_each_lamps_spigot(room, nodes, unit):
    stud = nodes[f"{unit}_stand/light_table.tripod.mast_top"]
    assert stud["mount"] == {"stud": "5/8 in", "diameter_m": s.STUD_D, "length_m": s.STUD_L, "screw_up": "1/4-20",
                             "screw_reversed": "3/8-16"}
    assert f"{unit}_stand/light_table.tripod.column_screw" in nodes
    lamp = [n for k, n in nodes.items() if k.startswith((f"{unit}/", f"{unit}_head/")) and n.get("part_role") == "stand-spigot"]
    spigot, = lamp
    seat = _at(spigot) + s.SPIGOT_SHOULDER * np.asarray(spigot["lathe_axis"])
    upper = nodes[f"{unit}_bracket/angle-bracket.upper"]
    assert np.allclose(_at(upper), seat, atol=1e-9)
    assert np.allclose(_at(stud), seat - (0, s.BRACKET_HEIGHT, 0), atol=1e-9)
    assert np.allclose(_at(nodes[f"{unit}_bracket/angle-bracket.lower"]), _at(stud), atol=1e-9)


def test_studs_go_into_their_sockets():
    assert 2 * s.SOCKET_BORE_R == pytest.approx(s.STUD_D, abs=.0015) and 2 * s.SOCKET_BORE_R > s.STUD_D
    assert s.STUD_L + s.STUD_SCREW < s.SOCKET_DEPTH
    for lamp in (monolight(studio_light=1), fresnel()):
        profile = _part(lamp, ".spigot").attributes["lathe_profile_m"]
        inside = [(z, r) for z, r in profile if z > s.SPIGOT_SHOULDER + 1e-9]
        assert max(r for _, r in inside) < s.SOCKET_BORE_R
        assert max(z for z, _ in inside) - s.SPIGOT_SHOULDER < s.SOCKET_DEPTH


def test_threads():
    assert np.allclose(fasteners.spec("3/8-16"), (.009525, .0015875))
    assert _part(s.wedge_plate(studio_camera_head()), ".screw").attributes["thread"] == "1/4-20"
    for machine in (s.camera_tripod(1.2), s.geared_head()):
        assert [p.attributes["thread"] for p in machine.parts if p.part_role == "mount-screw"] == ["3/8-16"]


def test_the_camera_stack_closes():
    """Each piece rests on the one below it, from the camera's underside to the tripod's plate."""
    camera = studio_camera_head()
    mount, plate = s.panoramic_mount(camera), s.wedge_plate(camera)

    def low(m, name):
        p = _part(m, name)
        zs = [z for z, _ in p.attributes["lathe_profile_m"]] if p.attributes.get("shape") == "lathe" else [-p.half_extent_m[1]]
        return p.position[1] + min(zs)

    def high(m, name):
        p = _part(m, name)
        return p.position[1] + p.half_extent_m[1]

    underside = s.camera_seat(camera)["underside"]
    assert high(plate, ".dovetail_neck") == pytest.approx(underside)
    assert low(plate, ".dovetail") == pytest.approx(high(mount, ".plate_clamp.floor"))
    assert low(mount, ".plate_clamp.floor") == pytest.approx(high(mount, ".rail_neck"))
    assert low(mount, ".rail") == pytest.approx(high(mount, ".rail_clamp.floor"))
    assert low(mount, ".base") == pytest.approx(underside - s.CAMERA_STACK + s.HEAD_H)


def test_the_dovetail_is_held_and_slides():
    camera = studio_camera_head()
    dovetail = _part(s.wedge_plate(camera), "wedge-plate.dovetail")
    assert 2 * max(q[1] for q in dovetail.attributes["keyed_stations_m"]) == pytest.approx(.0381)
    mount = s.panoramic_mount(camera)
    for side, sign in (("fixed", -1), ("moving", 1)):
        jaw, lip = (_part(mount, f".plate_clamp.jaw_{side}{end}") for end in ("", "_lip"))
        gap = abs(jaw.position[0]) - jaw.half_extent_m[0] - .5 * s.DOVETAIL_W
        assert gap == pytest.approx(s.JAW_GAP)                                    # free to slide out
        reach = abs(lip.position[0]) - lip.half_extent_m[0]
        assert .5 * s.DOVETAIL_W - s.DOVETAIL_SLOPE < reach < .5 * s.DOVETAIL_W   # over the slope, clear of the neck
        assert np.sign(lip.position[0]) == sign


def test_the_lens_ring_fits_the_barrel_and_clears_the_glass():
    camera = studio_camera_head()
    seat, ring = s.camera_seat(camera), _part(s.panoramic_mount(camera), ".lens_ring")
    front, back = ring.position[2], ring.position[2] + 2 * ring.half_extent_m[2]
    lens, = (p for p in camera.parts if p.part_role == "camera-lens")
    barrel = [(lens.position[2] - z, r) for z, r in lens.attributes["lathe_profile_m"]]
    assert ring.attributes["mount"]["holds_radius_m"] == pytest.approx(seat["lens_radius"])
    assert seat["lens_front_z"] < front                                           # behind the front rim: nothing in view
    focus = next(p for p in camera.parts if "focus" in p.identity)
    assert back <= focus.position[2] - focus.half_extent_m[2] + 1e-9 or front >= focus.position[2] + focus.half_extent_m[2]
    held = [max(r0, r1) for (z0, r0), (z1, r1) in zip(barrel, barrel[1:]) if max(z0, z1) > front and min(z0, z1) < back]
    assert held and max(held) <= seat["lens_radius"] + 1e-9


def _solid(node):
    from vehicle_mesh import _node_solid_geometry

    return np.asarray(_node_solid_geometry(node)[0], float)


@pytest.mark.parametrize("unit", CAMERAS)
def test_nothing_of_the_mount_is_before_the_lens(room, nodes, unit):
    glass, = (n for k, n in nodes.items() if k.startswith(CAMERAS[unit] + "/") and n.get("part_role") == "camera-pupil")
    eye, ahead = _at(glass), np.asarray(glass["lathe_axis"], float)
    for name, node in nodes.items():
        if name.split("/")[0] in (f"{unit}_tripod", f"{unit}_geared_head", f"{unit}_panorama", f"{unit}_plate"):
            to = _solid(node) - eye
            depth = to @ ahead
            wide = np.linalg.norm(to - np.outer(depth, ahead), axis=1)
            assert not np.any((depth > .001) & (wide < depth * math.tan(math.radians(40)))), name      # a 24 mm lens sees 42


@pytest.mark.parametrize("unit", (*LAMPS, *CAMERAS))
def test_feet_are_on_the_floor_and_the_load_is_between_them(room, nodes, unit):
    stand = f"{unit}_tripod" if unit in CAMERAS else f"{unit}_stand"
    feet = [n for k, n in nodes.items() if k.startswith(f"{stand}/light_table.tripod.foot_")]
    assert len(feet) == 3
    for foot in feet:
        assert foot["reference_position"][1] - foot["body_half_extent_m"][1] == pytest.approx(0., abs=1e-9)
    axis = _at(nodes[f"{stand}/light_table.tripod.mast_top"])[[0, 2]]
    corners = [_at(f)[[0, 2]] for f in feet]
    if unit in CAMERAS:
        # camera and lens hang behind the axis: half way between the camera's origin and the pupil, or less
        load, origin = s.published("camera_kg"), _at(nodes[f"{CAMERAS[unit]}/studio-camera.body"])[[0, 2]]
        own, lever = s.published("tripod_kg") + s.published("head_kg"), origin
    else:
        row = s.loads()[unit]
        load, own = row["total_kg"], s.published("stand_kg")
        yaw = math.radians({u["unit"]: u for u in b.studio_units(room[1], room="")}[unit]["yaw_deg"])
        # the box's weight at its front, further out than it is
        lever = axis + np.array((math.sin(yaw), math.cos(yaw))) * row["box_ahead_m"] * row["box_kg"] / load
    centre = (axis * own + lever * load) / (own + load)
    middle = np.mean(corners, axis=0)
    margin = []
    for p, q in ((0, 1), (1, 2), (2, 0)):
        edge = corners[q] - corners[p]
        out = np.array((edge[1], -edge[0])) / np.linalg.norm(edge)
        out *= -np.sign((middle - corners[p]) @ out)
        margin.append(float((corners[p] - centre) @ out))
    assert min(margin) > .10, (unit, margin)


def test_loads_against_their_ratings():
    rows = s.loads()
    assert {k for k, v in rows.items() if v["on"] == "pole"} == set(LAMPS)
    for name in LAMPS:
        assert rows[name]["total_kg"] < .5 * s.published("stand_load_kg"), name
        assert rows[name]["total_kg"] < .5 * s.published("bracket_load_kg"), name
    assert rows["ceiling_fixture"]["on"] == "boom" and rows["underlight"]["on"] == "cradle"
    carried = s.published("camera_kg") + sum(p.mass_kg for m in (s.panoramic_mount(studio_camera_head()),
                                                                s.wedge_plate(studio_camera_head())) for p in m.parts)
    assert carried < .6 * s.published("head_load_kg")


def test_gears_are_in_mesh():
    head = s.geared_head()
    at = {p.identity: np.asarray(p.position, float) for p in head.parts}
    for wheel, worm in (("geared-head.fixed_wheel", "geared-head.pan.worm_pan"),
                        ("geared-head.pan.roll.wheel", "geared-head.pan.worm_roll"),
                        ("geared-head.pan.roll.tilt.wheel", "geared-head.pan.roll.worm_tilt")):
        w, g = _part(head, wheel).attributes, _part(head, worm).attributes
        axis, screw = np.asarray(w["lathe_axis"]), np.asarray(g["lathe_axis"])
        apart = at[worm] - (at[wheel] + axis * .5 * max(z for z, _ in w["lathe_profile_m"]))      # from the wheel's middle
        assert abs(axis @ screw) < 1e-9 and abs(apart @ axis) < 1e-9 and abs(apart @ screw) < 1e-9
        assert np.linalg.norm(apart) == pytest.approx(w["gear"]["pitch_radius_m"] + g["gear"]["pitch_radius_m"])
        assert g["gear"]["axial_pitch_m"] == pytest.approx(math.pi * w["gear"]["module_m"])
    assert s.DEG_PER_TURN == pytest.approx(7.2)


def test_the_head_turns_as_a_chain(nodes):
    graph = {"nodes": [n for k, n in nodes.items() if k.startswith("camera_geared_head/")], "edges": []}
    joints = {j["name"].split("geared-head.")[1]: j for j in part_motion.articulation(graph)["joints"]}
    assert joints["pan.roll"]["parent"] == joints["pan"]["child"]
    assert joints["pan.roll.tilt"]["parent"] == joints["pan.roll"]["child"]
    assert joints["pan.roll.knob_tilt"]["parent"] == joints["pan.roll"]["child"]
    held = [p for j in joints.values() for p in j["parts"]]
    assert len(held) == len(set(held))


def test_every_mount_is_a_unit_the_house_accounts_for():
    import manufacture

    manufacture.load_products()
    camera = studio_camera_head()
    for machine in (s.light_stand(1.), s.angle_bracket(), s.camera_tripod(1.2), s.geared_head(), s.panoramic_mount(camera),
                    s.wedge_plate(camera)):
        kind = machine.parts[0].identity.split(".")[0]
        assert manufacture.product_of(kind, f"photo_studio/{machine.identity}"), kind
