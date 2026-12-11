"""The connector grid: like sockets grouped, efficient rectangles, rules and
label spaces, clear of the mains end."""
import pytest

import connector_grid as cg
import led_parts
import synth_rack_parts as srp


def _sockets(n, flow, prefix):
    return [(f"{prefix}_{k}", f"{prefix.upper()} {k + 1}", f"{prefix}_{k}", flow) for k in range(n)]


def test_like_sockets_group_inputs_then_outputs_then_reference():
    groups = cg.group_sockets(_sockets(2, "out", "o") + [("ref_in", "REF IN", "ref", "in")]
                              + _sockets(3, "in", "i"))
    assert [g.key for g in groups] == ["in", "out", "ref"]
    assert [len(g.sockets) for g in groups] == [3, 2, 1]


@pytest.mark.parametrize("n,rows,cols", [(10, 2, 5), (9, 3, 3), (7, 1, 7), (12, 3, 4)])
def test_a_group_takes_the_shape_wasting_fewest_cells(n, rows, cols):
    height = 3 * cg.PITCH_Y + 2 * cg.FRAME_PAD + cg.TITLE_H + 0.001
    # wide enough only for the expected shape (and every narrower one)
    width = cols * cg.PITCH_X + 2 * cg.FRAME_PAD + 0.001
    groups, titled = cg.layout(cg.group_sockets(_sockets(n, "out", "o")), (0.0, width, 0.0, height))
    assert titled and (groups[0].rows, groups[0].cols) == (rows, cols)


def test_groups_stay_inside_the_region_and_apart():
    region = (-0.2, 0.08, 0.0, 0.08)
    groups, _ = cg.layout(cg.group_sockets(_sockets(10, "out", "o") + _sockets(1, "in", "i")), region)
    boxes = sorted(g.box for g in groups)
    for x0, x1, y0, y1 in boxes:
        assert region[0] <= x0 < x1 <= region[1] and region[2] <= y0 < y1 <= region[3]
    for a, b in zip(boxes, boxes[1:]):
        assert b[0] - a[1] >= cg.GROUP_GAP - 1e-12
    for g in groups:
        cells = set(g.cells)
        assert len(cells) == len(g.sockets)


def test_too_many_sockets_is_refused():
    with pytest.raises(ValueError):
        cg.layout(cg.group_sockets(_sockets(40, "in", "i")), (0.0, 0.1, 0.0, 0.02))


@pytest.mark.parametrize("key", ["band-split", "fft-combine"])
def test_rack_backs_have_framed_groups_and_label_spaces(key):
    nodes = srp.SYNTH_RACK_PARTS[key]().build_graph()["nodes"]
    jacks = [n for n in nodes if n.get("part_role") == "bnc-jack" and n["reference_position"][2] < 0]
    rules = [n for n in nodes if n.get("part_role") == "panel-screen"]
    assert jacks and all(n.get("label_region") for n in jacks)
    assert len(rules) >= 4 * len({n["identity"].rsplit("_", 1)[0] for n in rules if n["identity"].endswith("_top")})
    # every label space sits above its socket, inside the group frame's top rule
    for j in jacks:
        assert j["label_region"]["center_m"][1] > j["reference_position"][1]


def test_one_u_backs_fit_a_row_untitled():
    nodes = led_parts.signal_router().build_graph()["nodes"]
    jacks = [n for n in nodes if n.get("part_role") == "bnc-jack"]
    assert len(jacks) == 9 and len({round(n["reference_position"][1], 6) for n in jacks}) == 1
    tops = [n for n in nodes if n.get("part_role") == "panel-screen" and n["identity"].endswith("_top")]
    assert tops and not any(n.get("control_label") for n in tops)
