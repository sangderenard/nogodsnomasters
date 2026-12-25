"""Every Bright Studio lamp is plugged in: parts touching from the lamp to the strip, from the strip to the photo rack's
switches, and from the rack to the wall."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import building_parts as b  # noqa: E402
import studio_cords  # noqa: E402
from in_wall_parts import recessed_box  # noqa: E402
from light_table_scene import Placement, compose, yaw  # noqa: E402

FRONT, WIDTH = 6.83, 6.96
ROOM = "photo_studio"
STANDS = ("stage", "fill", "key_left", "key_right", "kicker_left", "kicker_right", "background")
SOCKET = f"branch_wiring/{ROOM}_receptacle/recessed-box.socket_1"
STRIP = f"{ROOM}/mains_strip"
FEED = f"{ROOM}/photo_rack_cords"
MULTIPIN = f"{ROOM}/photo_rack/photo_power/photo-power.multipin"


@pytest.fixture(scope="module")
def cabled():
    graph = b.photo_studio(east_wall=False, studio_service=True, inset_panel=True,
                           front_extension=(WIDTH, FRONT), back=b.DARK_BACK).document
    for part in (*graph["nodes"], *graph["edges"]):
        part["identity"] = f"{ROOM}/{part['identity']}"
    for edge in graph["edges"]:
        edge.update({end: f"{ROOM}/{edge[end]}" for end in ("a", "b", "jacket") if end in edge})
    outlet = compose([Placement(f"branch_wiring/{ROOM}_receptacle", recessed_box(entries=("top",)),
                                (0., .46, .90), yaw(np.pi / 2))])
    graph["nodes"] += outlet["nodes"]
    graph["rooms"] = {ROOM: {"at_m": [0., 0., 0.], "size_m": [WIDTH, 3.14, FRONT - b.DARK_BACK]}}
    lamps = {n["identity"].rpartition("/")[0]: "studio-lighting" for n in graph["nodes"] if n.get("studio_dial")}
    graph["house_electrical"] = {"light_branches": lamps, "branches": [
        {"id": f"{ROOM}-receptacles", "room": ROOM, "outlet_normal": [1., 0., 0.], "meter_w": 0.},
        {"id": "studio-lighting", "room": "", "meter_w": 540.}]}
    studio_cords.install_cords(graph)
    return graph


def _by_name(graph):
    return {n["identity"]: n for n in graph["nodes"]}


def _is_cord(name):
    return name.startswith((STRIP + "/", FEED + "/", f"{ROOM}/link_")) or "/mains." in name


def _ends(node):
    """The points of a part where another may meet it."""
    at = np.asarray(node["reference_position"], float)
    if node.get("shape") == "swept-tube":
        return [at + node["sweep_points_m"][0], at + node["sweep_points_m"][-1]]
    if node.get("shape") == "lathe":
        zs = [z for z, _ in node["lathe_profile_m"]]
        return [at + np.multiply(node["lathe_axis"], z) for z in (min(zs), max(zs))]
    if node.get("shape") == "keyed-loft":
        zs = [q[0] for q in node["keyed_stations_m"]]
        return [at + np.multiply(node["keyed_axis"], z) for z in (min(zs), max(zs))]
    if node["identity"].endswith(".inlet"):
        return [at + np.asarray(node["box_axes"][0]) * node["body_half_extent_m"][0]]
    if node["identity"].endswith("mains-strip.body"):
        return [at + (0., 0., s * node["body_half_extent_m"][2]) for s in (-1, 1)]
    return []


def _touching(graph, start):
    """Every part reached from `start` through parts that meet, the strip being one body with its receptacles."""
    nodes = _by_name(graph)
    held = {name: _ends(n) for name, n in nodes.items()
            if _is_cord(name) or name.endswith((".inlet", "fresnel.plug", "recessed-box.socket_1", ".multipin"))}
    inside = [name for name in held if ".outlet_" in name] + [f"{STRIP}/mains-strip.body"]
    seen, waiting = {start}, [start]
    while waiting:
        here = waiting.pop()
        for name, ends in held.items():
            if name not in seen and ((here in inside and name in inside) or
                                     any(np.linalg.norm(p - q) < .0035 for p in held[here] for q in ends)):
                seen.add(name)
                waiting.append(name)
    return seen


def test_every_lamp_reaches_the_wall(cabled):
    nodes = _by_name(cabled)
    lamps = [n for n in nodes if n.startswith(ROOM + "/") and n.endswith((".inlet", "fresnel.plug"))
             and "photo_desk" not in n and "photo_rack" not in n]
    assert len(lamps) == 8
    assert not set(lamps) - _touching(cabled, MULTIPIN)
    # the rack's own supply is in the wall socket, and ends under its power strip's inlet
    assert f"{FEED}/photo-rack.supply" in _touching(cabled, SOCKET)
    inlet = _box(nodes[f"{ROOM}/photo_rack/power_strip/power-strip.body"])
    end = _ends(nodes[f"{FEED}/photo-rack.supply"])[0]
    assert np.all(end > inlet[0] - .005) and np.all(end < inlet[1])
    cores = [e for e in cabled["edges"] if e["identity"].startswith(f"home-service/{ROOM}/studio_cords/")]
    assert len(cores) == 30 and {e["circuit_identity"] for e in cores} == {f"{ROOM}-receptacles"}
    fed = {e["b"] for e in cores}
    assert fed == {*lamps, f"{STRIP}/mains-strip.body", f"{ROOM}/photo_rack/power_strip/power-strip.body"}
    assert all(e["a"] in nodes and e["jacket"] in nodes for e in cores)


def test_the_lamps_are_on_the_receptacle_breaker(cabled):
    electrical = cabled["house_electrical"]
    assert set(electrical["light_branches"].values()) == {f"{ROOM}-receptacles"}
    wall, supplied = electrical["branches"]
    assert wall["meter_w"] == 8 * 45. and supplied["meter_w"] == 540. - 8 * 45.


def test_the_links_lie_on_the_floor_and_meet_at_the_elbow(cabled):
    nodes, records = _by_name(cabled), cabled["studio_cords"]
    assert sorted(r["stand"] for r in records) == sorted(STANDS)
    floor = studio_cords.studio_floor(cabled)
    for r in records:
        anchor, foot, elbow = (np.asarray(r[k]) for k in ("anchor", "foot", "elbow"))
        for end, (jacket, cap) in zip((anchor, foot), r["links"]):
            low, high = _ends(nodes[jacket])
            assert np.allclose(low, end) and np.allclose(high, elbow)
            assert np.allclose([low[1], high[1]], studio_cords.RADIUS)
            assert np.allclose(_ends(nodes[cap])[0], elbow)
        assert 0. < elbow[0] < floor["right"] + .25 and floor["back"] - .25 < elbow[2] < floor["front"] + .25
        # hardly longer than the way there
        run = np.linalg.norm(elbow - anchor) + np.linalg.norm(foot - elbow)
        assert run < 1.16 * np.linalg.norm(foot - anchor)
        reach = _touching(cabled, r["links"][0][0])
        assert r["links"][1][0] in reach and MULTIPIN in reach


def test_the_links_miss_what_stands_on_the_floor(cabled):
    nodes = _by_name(cabled)
    for r in cabled["studio_cords"]:
        boxes = studio_cords._on_floor(nodes, 0., r["stand"])
        assert boxes
        ends = [np.asarray(r[k])[[0, 2]] for k in ("anchor", "elbow", "foot")]
        for a, b_ in zip(ends, ends[1:]):
            for t in np.linspace(0, 1, 500):
                p = a + (b_ - a) * t
                assert not any(np.all(p > low) and np.all(p < high) for low, high in boxes), (r["stand"], p)


def _box(node):
    at = np.asarray(node["reference_position"], float)
    half = np.abs(np.asarray(node.get("box_axes", np.eye(3)), float)).T @ np.asarray(node["body_half_extent_m"], float)
    return at - half, at + half


def test_the_strip_and_fixed_cords_are_clear_of_the_furniture(cabled):
    nodes = _by_name(cabled)
    furniture = [_box(n) for name, n in nodes.items() if "body_half_extent_m" in n and not _is_cord(name)
                 and n.get("part_role") != "structure" and name != MULTIPIN
                 and name.startswith((f"{ROOM}/product_stage/", f"{ROOM}/photo_desk/", f"{ROOM}/photo_screen/", f"{ROOM}/photo_rack/",
                                      *(f"{ROOM}/{stand}_stand/" for stand in STANDS)))]
    fixed = [n for name, n in nodes.items() if name.startswith((STRIP + "/", f"{ROOM}/ceiling_fixture/mains.", FEED + "/"))]
    assert furniture and fixed
    for node in fixed:
        if node.get("shape") == "swept-tube":
            run = np.add(node["sweep_points_m"], node["reference_position"])
            points = [p + (q - p) * t for p, q in zip(run, run[1:]) for t in np.linspace(0, 1, 200)]
        else:
            points = [np.asarray(node["reference_position"], float)]
        for low, high in furniture:
            assert not any(np.all(p > low) and np.all(p < high) for p in points), node["identity"]


def test_the_mast_cords_turn_with_their_heads(cabled):
    units = {u["unit"]: set(u["members"]) for u in b.studio_units(cabled, room=ROOM + "/")}
    for stand in STANDS:
        lamp = {"stage": "underlight", "fill": "fill_head"}.get(stand, stand)
        cord = f"{ROOM}/{lamp}/mains.cord"
        head = "stage" if stand == "stage" else f"{stand}_head"
        assert cord in units[head] and f"{ROOM}/{lamp}/mains.lamp_end.grip" in units[head]
    members = set().union(*units.values())
    assert not any(name.startswith((STRIP, f"{ROOM}/link_")) for name in members)
