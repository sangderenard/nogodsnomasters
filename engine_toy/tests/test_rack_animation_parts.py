"""Rack digit objects and knob poses used by the Studio animation bake."""
import math

import crt_bench
import lcd_digits
from rack_control_pose import knob_extents, pose_knob
from rack_animation_bake import lcd_crop


def test_lcd_digit_sizes_and_k_annunciator_are_machine_parts():
    blank = {"tone_ch1": " " * 7, "tone_ch2": " " * 7}
    machine = crt_bench.whole_bench(cabled=False, lcd_glyphs=blank,
                                   lcd_k={"tone_ch1": True})
    nodes = {n["identity"]: n for n in machine.build_graph()["nodes"]}
    assert lcd_digits.frequency_state(440.0) == ("0044000", False)
    assert lcd_digits.frequency_state(1234.0) == ("0000123", True)
    keys = lcd_digits.frequency_keys("tone_ch1", 1234.0)
    assert [keys[f"tone_ch1/lcd_digit_{slot}"] for slot in range(7)] == [0, 0, 0, 0, 1, 2, 3]
    assert keys["tone_ch1/lcd_k"] == 1
    assert "tone_ch1/tone-generator.readout_unit_k_stem" in nodes
    assert "tone_ch2/tone-generator.readout_unit_k_stem" not in nodes
    assert "tone_ch1/tone-generator.readout_unit_H_bar" in nodes

    glyphs = {"tone_ch1": "8    88", "tone_ch2": " " * 7}
    nodes = {n["identity"]: n for n in
             crt_bench.whole_bench(cabled=False, lcd_glyphs=glyphs).build_graph()["nodes"]}
    large = nodes["tone_ch1/tone-generator.readout_digit_0_a"]["body_half_extent_m"]
    small = nodes["tone_ch1/tone-generator.readout_digit_5_a"]["body_half_extent_m"]
    assert large[0] > small[0] and large[1] > small[1]
    assert not any(".readout_digit_1_" in name for name in nodes)


def test_each_rack_knob_covers_its_visual_extent_with_a_real_pointer():
    machine = crt_bench.whole_bench(cabled=False)
    controls = knob_extents(machine)
    assert len(controls) == sum(n.get("part_role") == "control-knob"
                                for n in machine.build_graph()["nodes"])
    wave = next(c for c in controls if c["id"] == "tone_ch1/tone-generator.knob_wave")
    assert (wave["min_deg"], wave["max_deg"], len(wave["positions"])) == (-60.0, 60.0, 5)
    free = next(c for c in controls if c["id"] == "tone_ch1/tone-generator.knob_fine")
    assert (free["min_deg"], free["max_deg"]) == (-180.0, 180.0)
    pose_knob(machine, wave["id"], wave["max_deg"])
    nodes = {n["identity"]: n for n in machine.build_graph()["nodes"]}
    knob, pointer = nodes[wave["id"]], nodes[wave["pointer"]]
    dx = pointer["reference_position"][0] - knob["reference_position"][0]
    dy = pointer["reference_position"][1] - knob["reference_position"][1]
    assert math.isclose(math.degrees(math.atan2(dx, dy)), 60.0, abs_tol=1e-8)
    assert knob["pointer_angle_deg"] == pointer["pointer_angle_deg"] == 60.0


def test_digit_and_annunciator_sensor_windows_are_disjoint():
    prefix = "tone_ch1/tone-generator.readout"
    regions = [{"id": f"{prefix}/digit/{slot}", "box_px": [10 + 8 * slot, 10,
                17 + 8 * slot, 22]} for slot in range(7)]
    regions.append({"id": f"{prefix}/annunciator/k", "box_px": [66, 12, 72, 21]})
    page = {"crop": {"x": 0, "y": 0}, "regions": regions}
    crops = [lcd_crop(page, "tone_ch1", region["id"], 100, 40, 1)
             for region in regions]
    assert all(a["x"] + a["width"] <= b["x"]
               for a, b in zip(crops, crops[1:]))
