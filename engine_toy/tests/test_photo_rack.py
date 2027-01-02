"""The Bright Studio's photo rack: every control has its place on the rack's row, and every lamp its switch and output."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import photo_rack  # noqa: E402
from photo_desk import ROOM  # noqa: E402
from studio_cords import LAMPS  # noqa: E402


def test_the_rack_has_a_switch_a_lamp_and_an_output_a_flash():
    nodes = photo_rack.photo_rack().document["nodes"]
    controls = sorted(n["photo_rack_control"] for n in nodes if "photo_rack_control" in n)
    assert controls == sorted(["test", *(f"lamp_{k}" for k in range(1, 9)), *(f"out_{k}" for k in range(1, 6))])
    card, = (n for n in nodes if n.get("photo_rack"))
    assert card["pcb_machine"] and sum("timing_crystal" in n for n in nodes) == 1
    assert [n["identity"].rpartition("/")[2] for n in nodes if n.get("part_role") == "mains-multipin"] == [photo_rack.MULTIPIN]
    camera_radio, = (n for n in nodes if n.get("camera_wifi"))
    assert not camera_radio.get("router_wifi_peer")


def test_the_survey_pairs_each_switch_with_its_lamp():
    lamps = [{"group": f"{ROOM}/{placed.removesuffix('_head')}"} for _, placed in LAMPS]
    found = photo_rack.survey({"nodes": [{"identity": "card", "photo_rack": True}]}, lamps)
    assert found["board"] == "card" and [row["group"] for row in found["lamps"]] == [lamp["group"] for lamp in lamps]
    assert sorted(row["output"] for row in found["lamps"]) == [0, 0, 0, 1, 2, 3, 4, 5]
    assert found["fresnel_channels"] == {f"{ROOM}/{name}": k for k, name in
                                       enumerate(("key_left", "key_right", "background"), start=1)}
    assert set(found["fresnel_channels"]) == {row["group"] for row in found["lamps"] if row["output"] == 0}
    assert photo_rack.survey({"nodes": []}, lamps) is None
