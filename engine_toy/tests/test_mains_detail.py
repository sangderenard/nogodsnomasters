"""The detailed IEC inlet and rocker (mains_detail)."""
import copy

import led_parts
import mains_detail


def _doc():
    return led_parts.signal_router().build_graph()


def test_inlet_and_rocker_keep_their_nodes_and_add_their_parts():
    doc = _doc()
    out = mains_detail.detailed_mains(doc)
    before = {n["identity"]: n for n in doc["nodes"]}
    after = {n["identity"]: n for n in out["nodes"]}
    inlet = next(n for n in out["nodes"] if n.get("part_role") == "power-inlet")
    assert inlet["shape"] == "folded-sheet" and inlet["identity"] in before
    assert inlet["reference_position"] == before[inlet["identity"]]["reference_position"]
    assert inlet.get("ports") == before[inlet["identity"]].get("ports")
    for name in ("flange", "floor", "pin_line", "pin_neutral", "pin_earth", "body",
                 "tab_line", "tab_neutral", "tab_earth"):
        assert f"{inlet['identity']}.{name}" in after
    paddle = next(n for n in out["nodes"] if n["identity"].endswith(".power_switch"))
    assert paddle["shape"] == "folded-sheet" and paddle["setting"] == "power"
    assert f"{paddle['identity']}.mark_on" in after and f"{paddle['identity']}.mark_off" in after
    # idempotent
    assert len(mains_detail.detailed_mains(out)["nodes"]) == len(out["nodes"])


def test_the_earth_blade_stands_out_further_than_line_and_neutral():
    out = mains_detail.detailed_mains(_doc())
    pins = {n["identity"].rsplit("_", 1)[-1]: n for n in out["nodes"] if ".pin_" in n["identity"]}
    reach = {k: -(n["reference_position"][2] - n["body_half_extent_m"][2]) for k, n in pins.items()}
    assert reach["earth"] > reach["line"] and reach["line"] == reach["neutral"]


def test_the_paddle_tips_the_way_it_is_thrown():
    doc = _doc()
    tops = {}
    for pos in ("ON", "OFF"):
        d = copy.deepcopy(doc)
        next(n for n in d["nodes"] if n["identity"].endswith(".power_switch"))["control_position"] = pos
        p = next(n for n in mains_detail.detailed_mains(d)["nodes"] if n["identity"].endswith(".power_switch"))
        path = p["sheet_path_m"]                       # traced from +x ("O") to -x ("I")
        assert p["sheet_axis"] == [0.0, 1.0, 0.0]      # rocking along its long side
        tops[pos] = path[0][1] - path[-1][1]
    assert tops["OFF"] < 0 < tops["ON"]                 # ON: the "I" half pressed in
