from building_parts import studio_cutaway
from house_floor_edges import by_place, open_floor_edges
from house_walk import house_walk

#: places that still have a floor edge a walker can cross into open air. A place leaves this list when its edges
#: are closed; a place not on it must have none.
STILL_OPEN = {"garage", "basement_stair", "dark_studio", "generator", "front_path", "private_garden", "pond",
              "terrain"}


def test_no_new_place_has_a_floor_edge_into_open_air():
    walk = house_walk(studio_cutaway().document)
    places = by_place(open_floor_edges(walk))
    assert set(places) <= STILL_OPEN, {place: places[place] for place in set(places) - STILL_OPEN}
    # the plant stairwell and the freight hall, whose landing sill carries its floor to the car
    assert not {"freight_hall", "freight_car", "plant_stair_bottom", "plant_stair_landing", "plant_stair_top",
                "plant_stair_lower", "plant_stair_upper"} & set(places)
