"""Cold checks only. No electrical, motion, optics or fabrication ticks."""
import pytest

from drone_camera_drum import journal, AXES
from drone_slip import inspect_rim, CAMERA_NETS
from part_motion import articulation


def fixture():
    graph = journal().build_graph()
    rotor, = (n for n in graph["nodes"] if n.get("part_role")=="drum-bearing")
    return graph,rotor["slip_contacts"]


def test_every_head_has_an_independent_path_with_no_cable_across_the_bearing():
    graph,contacts = fixture()
    assert set(contacts)=={f"{head}.{key}" for head in AXES for key in CAMERA_NETS}
    result = inspect_rim(graph,contacts)
    assert result["tracks"]==24 and result["pickups"]==48
    assert result["minimum_axial_margin_mm"]>0
    joints = {j["name"]:j for j in articulation(graph)["joints"]}
    drum = joints["drum.running"]
    assert drum["type"]==joints["balance.hoop"]["type"]=="continuous"
    assert all(n["identity"] in drum["parts"] for n in graph["nodes"]
               if n["identity"].startswith("drum."))
    assert not any(name.startswith(("fixed.","balance.")) for name in drum["parts"])
    cross = [e for e in graph["edges"] if e["constraint"]=="electrical" and
             ((e["a"] in drum["parts"]) != (e["b"] in drum["parts"]))]
    assert len(cross)==48 and all(e["sliding_contact"] for e in cross)


def test_a_wire_past_the_brush_is_not_valid_even_if_the_meter_has_continuity():
    graph,contacts = fixture()
    seam = next(e for e in graph["edges"] if e.get("sliding_contact"))
    graph["edges"].append(dict(seam,identity="bad-bypass",sliding_contact=False))
    with pytest.raises(ValueError,match="bypass"):
        inspect_rim(graph,contacts)


def test_wrong_axial_lane_and_failed_fingers_are_rejected():
    graph,contacts = fixture()
    edge = next(e for e in graph["edges"] if e.get("sliding_contact"))
    brush = next(n for n in graph["nodes"] if n["identity"]==edge["b"])
    brush["reference_position"][1]+=.001
    brush["ports"][0]["position"][1]+=.001
    with pytest.raises(ValueError,match="off its band"):
        inspect_rim(graph,contacts)
    graph["edges"].remove(edge)
    with pytest.raises(ValueError,match="redundant"):
        inspect_rim(graph,contacts)

