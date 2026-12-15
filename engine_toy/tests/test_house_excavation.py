from house_excavation import excavation_sites


def wall(name, z, forward=8):
    return {"key": name, "axis": 0, "sign": 1, "plane": 0, "low": [-.04, 0, z],
            "high": [.04, 2.45, z+2], "floor_to_grade": 3, "members": [name],
            "lawn": (0, 8, z, z+2), "forward": forward, "runtime": {"cavity": 0},
            "grade": 3, "site_regions": {}}


def test_soil_banks_grow_to_available_ground_and_stop_at_foundations():
    foundation = {"part": "adjacent foundation", "center_m": (5.35, 1, 3),
                  "half_extent_m": (.25, 1, 1), "axes": ((1, 0, 0), (0, 1, 0), (0, 0, 1))}
    layout = excavation_sites([wall("clear", 0), wall("blocked", 2), wall("shallow", 4, 1.8)],
                              {"collision_boxes": [foundation]})
    assert {site["wall"]: site["depth_cells"] for site in layout} == {
        "clear": 10, "blocked": 7, "shallow": 2,
    }


def test_growth_preserves_neighboring_core_footprints():
    facing = wall("opposite", 0)
    facing.update(sign=-1, plane=8, low=[7.96, 0, 0], high=[8.04, 2.45, 2])
    layout = excavation_sites([wall("front", 0), facing], {"collision_boxes": []})
    first, second = layout
    assert first["depth_cells"] >= 4 and second["depth_cells"] >= 4
    assert first["footprint"][1] <= second["footprint"][0]
