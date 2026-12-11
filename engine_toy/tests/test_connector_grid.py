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


def _rear(nodes, role=None, hull=None):
    return [n for n in nodes if n["reference_position"][2] < 0
            and (role is None or n.get("part_role") == role) and (hull is None or n.get("hull") == hull)]


@pytest.mark.parametrize("key", ["led-meter", "signal-router"])
def test_a_packed_1u_back_goes_slim_its_screws_at_the_ends_only(key):
    nodes = led_parts.LED_PARTS[key]().build_graph()["nodes"]
    panel = next(n for n in nodes if n.get("hull") == "back-panel")
    assert panel.get("back") == "slim"
    hx = panel["body_half_extent_m"][0]
    tops = [n for n in nodes if n.get("hull") == "wrapper-flange" and "_top" in n["identity"]]
    assert len(tops) == 2
    for n in _rear(nodes, hull="wrapper-screw"):
        assert abs(n["reference_position"][0]) > hx - lab_end_tab()      # at an end, or down a side
    # and nothing over a frame: every jack is clear of every flange
    for j in _rear(nodes, role="bnc-jack"):
        for f in tops:
            assert abs(j["reference_position"][0] - f["reference_position"][0]) > \
                f["body_half_extent_m"][0] + j["body_half_extent_m"][0]


def lab_end_tab():
    import lab_instrument
    return lab_instrument.SLIM_END_TAB


@pytest.mark.parametrize("key", ["band-split", "fft-combine"])
def test_a_roomy_back_keeps_its_full_flange_and_the_grid_stays_under_it(key):
    nodes = srp.SYNTH_RACK_PARTS[key]().build_graph()["nodes"]
    assert next(n for n in nodes if n.get("hull") == "back-panel").get("back") is None
    top = next(n for n in nodes if n.get("hull") == "wrapper-flange" and n["identity"].endswith("_top"))
    under = top["reference_position"][1] - top["body_half_extent_m"][1]
    for r in _rear(nodes, role="panel-screen"):
        assert r["reference_position"][1] + r["body_half_extent_m"][1] <= under + 1e-9


def _unit(key):
    return {**led_parts.LED_PARTS, **srp.SYNTH_RACK_PARTS}[key]()


@pytest.mark.parametrize("key", ["led-meter", "signal-router", "band-split", "fft-split"])
def test_every_side_screw_head_sits_wholly_on_its_flange(key):
    import fasteners
    import lab_instrument as lab
    m = _unit(key)
    sides = [p for p in m.parts if p.attributes.get("hull") == "wrapper-flange"
             and p.identity.rsplit("_", 1)[-1] in ("left", "right") and "_top" not in p.identity]
    assert len(sides) == 2
    for f in sides:
        (fx, fy, _), (hx, hy, _) = f.position, f.half_extent_m
        on = [s for s in m.parts if s.attributes.get("hull") == "wrapper-screw"
              and abs(s.position[0] - fx) < 1e-6]
        assert on
        r = fasteners.envelope(lab.CASE_SCREW_THREAD, "pan", None)[0]
        for s in on:
            assert abs(s.position[1] - fy) + r <= hy + 1e-9, (f.identity, s.identity)


@pytest.mark.parametrize("style", ["slim", "lip", "bezel"])
def test_each_back_style_down_the_ladder_frees_more_of_the_back(style):
    import lab_instrument as lab
    m = _unit("band-split")
    before = cg.back_region(m)[0]
    lab.set_back(m, style)
    assert lab.back_style(m) == style
    after = cg.back_region(m)[0]
    assert after[3] >= before[3] - 1e-9                # never lower at the top
    if style != "slim":                                # slim trades its ends for the top
        assert after[1] - after[0] >= before[1] - before[0] - 1e-9
    m.build_graph()                                    # still a sound machine
    if style == "lip":
        lip = [p for p in m.parts if p.attributes.get("lip")]
        assert len(lip) == 1 and 2 * lip[0].half_extent_m[1] == pytest.approx(lab.LIP_TOP)
        assert after[3] > before[3]                    # the top opened up
    if style == "bezel":
        assert not [p for p in m.parts if p.attributes.get("hull") == "wrapper-flange"]


@pytest.mark.parametrize("fix", ["sides", "bottom"])
def test_a_bezel_shell_screws_into_rails_tapped_deep_enough(fix):
    import fasteners
    import lab_instrument as lab
    m = _unit("led-meter")
    lab.bezel_back(m, fix=fix)
    rails = {p.identity: p for p in m.parts if p.attributes.get("hull") == "shell-rail"}
    screws = [p for p in m.parts if p.attributes.get("hull") == "shell-screw"]
    assert len(rails) == 2 and screws
    assert {s.attributes["into"] for s in screws} == set(rails)
    d, _ = fasteners.spec(lab.CASE_SCREW_THREAD)
    for s in screws:
        a = s.attributes
        assert a["engaged_m"] >= lab.ENGAGE_PER_D * d and a["engaged_m"] <= a["tapped_depth_m"]
    # flush: nothing stands proud of the shell where a rack rail runs
    panel = next(p for p in m.parts if p.attributes.get("hull") == "back-panel")
    hx = panel.half_extent_m[0] + lab.SHEET
    base = panel.position[1] - panel.half_extent_m[1] - lab.SHEET
    for s in screws:
        assert s.attributes["fastener"]["head"] == "flat"
        (x, y, _z), (ex, ey, _ez) = s.position, s.half_extent_m
        if fix == "sides":
            assert abs(x) + ex <= hx + 1e-9
        else:
            assert y - ey >= base - lab.SHEET - 1e-9
    # the cover comes off with its screws; the rails stay with the chassis
    nodes = lab.case_open(m.build_graph())["nodes"]
    assert not [n for n in nodes if n.get("hull") == "shell-screw"]
    assert len([n for n in nodes if n.get("hull") == "shell-rail"]) == 2
