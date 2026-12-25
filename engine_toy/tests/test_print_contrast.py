"""Legends on the house's own machines can be read on the faces they are printed on."""
import copy

import photo_desk
import photo_rack
import print_contrast as pc


def _inks(nodes):
    return {n["identity"]: n["material"] for n in nodes if str(n.get("material", "")).startswith("print-")}


def test_white_ink_on_bare_aluminium_becomes_black():
    nodes = photo_desk.photo_desk().build_graph()["nodes"]
    before = _inks(nodes)
    assert before["photo-keys.shoot_label"] == "print-silkscreen"
    assert pc.legible_inks(nodes) > 0
    after = _inks(nodes)
    assert all(after[f"photo-keys.{k}_label"] == "print-pad-black" for k in ("prev", "next", "rack", "side", "place", "shoot", "all", "clear"))
    assert pc.legible_inks(nodes) == 0                       # and it stays


def test_a_machine_turned_in_its_rack_is_read_the_same():
    nodes = photo_rack.photo_rack().build_graph()["nodes"]
    pc.legible_inks(nodes)
    inks = [m for k, m in _inks(nodes).items() if "outlet_" in k and k.endswith("_label")]
    assert len(inks) == 8 and set(inks) == {"print-pad-black"}


def test_white_ink_on_a_dark_face_stays_white():
    nodes = photo_desk.photo_desk().build_graph()["nodes"]
    for n in nodes:
        if n["identity"].endswith("front_panel"):
            n["material"] = "blackened_steel"
    before = _inks(copy.deepcopy(nodes))
    pc.legible_inks(nodes)
    assert _inks(nodes)["photo-keys.shoot_label"] == before["photo-keys.shoot_label"]
