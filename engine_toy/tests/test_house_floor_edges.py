from collections import defaultdict

from building_parts import studio_cutaway
from house_floor_edges import jumped_guards, open_floor_edges
from house_walk import house_walk

#: the one floor edge a walker can still cross into open air, by (place, part) and edge number: the roof landing's gap
#: at its ladder. No edge joins this list.
STILL_OPEN = {("terrain", "solar/roof-weather-station.landing"): {0}}
PLANT_STAIR = {"plant_stair_bottom", "plant_stair_landing", "plant_stair_top", "plant_stair_lower", "plant_stair_upper"}


def test_no_floor_edge_opens_into_the_air_that_is_not_listed():
    walk = house_walk(studio_cutaway().document)
    found = defaultdict(set)
    for edge in open_floor_edges(walk):
        found[edge["place"], edge["part"]].add(edge["edge"])
    new = {key: edges - STILL_OPEN.get(key, set()) for key, edges in found.items()
           if edges - STILL_OPEN.get(key, set())}
    assert not new
    assert set(found) == set(STILL_OPEN)                    # an edge that is closed leaves the list
    # the lift's garden doors: boxes on poses of their own that hold a walker, never a room's floor
    lift = next(link for link in walk["connections"] if link["kind"] == "lift")["lift"]
    boxes = {box["part"]: box for box in walk["collision_boxes"]}
    assert all(boxes[leaf]["moves"] and boxes[leaf].get("walk_support", True) for leaf in lift["leaves"])
    assert not set(lift["leaves"]) & {surface["part"] for room in walk["floor_surfaces"].values() for surface in room}
    # the plant stairwell and the freight hall, whose landing sill carries its floor to the car
    assert not {place for place, _ in found} & {"freight_hall", "freight_car", *PLANT_STAIR}
    # the plant stairwell's guards hold a walker who jumps as well
    assert not {record["place"] for record in jumped_guards(walk)} & PLANT_STAIR
