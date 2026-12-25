from collections import defaultdict

from building_parts import studio_cutaway
from house_floor_edges import jumped_guards, open_floor_edges
from house_walk import house_walk

#: the floor edges a walker can still cross into open air: (place, part) and that floor's edges by number. An edge
#: leaves this list when it is closed; no edge joins it. A garden floor is listed by its zone and as terrain.
STILL_OPEN = {
    ("basement_stair", "stairwell/flight/straight-flight.tread_1"): {0},
    ("basement_stair", "stairwell/flight/straight-flight.tread_10"): {0},
    ("basement_stair", "stairwell/flight/straight-flight.tread_11"): {0},
    ("basement_stair", "stairwell/flight/straight-flight.tread_12"): {0},
    ("basement_stair", "stairwell/flight/straight-flight.tread_13"): {0},
    ("basement_stair", "stairwell/flight/straight-flight.tread_2"): {0},
    ("basement_stair", "stairwell/flight/straight-flight.tread_3"): {0},
    ("basement_stair", "stairwell/flight/straight-flight.tread_4"): {0},
    ("basement_stair", "stairwell/flight/straight-flight.tread_5"): {0},
    ("basement_stair", "stairwell/flight/straight-flight.tread_6"): {0},
    ("basement_stair", "stairwell/flight/straight-flight.tread_7"): {0},
    ("basement_stair", "stairwell/flight/straight-flight.tread_8"): {0},
    ("basement_stair", "stairwell/flight/straight-flight.tread_9"): {0},
    ("dark_studio", "dark_studio/shell/dark-studio-shell.felt_front"): {0},
    ("dark_studio", "dark_studio/shell/dark-studio-shell.felt_left"): {1},
    ("dark_studio", "dark_studio/shell/dark-studio-shell.felt_rear"): {2},
    ("dark_studio", "dark_studio/shell/dark-studio-shell.felt_right"): {3},
    ("front_path", "estate_garden/garden.service_court_walk_0"): {0, 2},
    ("front_path", "yard/garden.service_court_approach_0"): {0, 2},
    ("front_path", "yard/garden.service_court_floor_0"): {3},
    ("garage", "garage/shell/garage-shell.floor_0"): {1},
    ("garage", "garage/shell/garage-shell.floor_1"): {2},
    ("garage", "garage/shell/garage-shell.floor_2"): {0},
    ("garage", "garage/shell/garage-shell.floor_3"): {1, 2, 3},
    ("garage", "garage/shell/garage-shell.floor_4"): {0, 1, 3},
    ("garage", "garage/shell/garage-shell.floor_5"): {2},
    ("garage", "garage/shell/garage-shell.floor_6"): {0},
    ("garage", "garage/shell/garage-shell.floor_7"): {3},
    ("generator", "generator/drain_floor/generator-floor.deck_front"): {0},
    ("pond", "estate_garden/garden.pond_rim_0"): {0, 1, 3},
    ("private_garden", "freight_elevator/doors/freight-elevator-doors.landing_threshold"): {0, 1, 3},
    ("private_garden", "site/house-site.rear_plot_e_shaft_e_room_0_1_turf"): {3},
    ("private_garden", "site/house-site.rear_plot_e_shaft_n_room_0_1_turf"): {2},
    ("private_garden", "site/house-site.rear_plot_s_shaft_n_turf"): {2},
    ("private_garden", "site/house-site.rear_plot_s_shaft_w_room_0_0_turf"): {1},
    ("terrain", "site/house-site.east_pond_n_room_0_1_turf"): {2},
    ("terrain", "site/house-site.east_pond_s_room_0_0_turf"): {0},
    ("terrain", "site/house-site.east_pond_w_room_2_1_turf"): {1},
    ("terrain", "site/house-site.front_west_west_room_2_0_turf"): {0},
    ("terrain", "site/house-site.rear_plot_e_shaft_e_room_0_1_turf"): {3},
    ("terrain", "site/house-site.rear_plot_e_shaft_n_room_0_1_turf"): {2},
    ("terrain", "site/house-site.rear_plot_s_shaft_n_turf"): {2},
    ("terrain", "site/house-site.rear_plot_s_shaft_w_room_0_0_turf"): {1},
    ("terrain", "site/house-site.studio_recess_turf"): {2},
    ("terrain", "solar/roof-weather-station.landing"): {0, 1, 2, 3},
}
PLANT_STAIR = {"plant_stair_bottom", "plant_stair_landing", "plant_stair_top", "plant_stair_lower", "plant_stair_upper"}


def test_no_floor_edge_opens_into_the_air_that_is_not_listed():
    walk = house_walk(studio_cutaway().document)
    found = defaultdict(set)
    for edge in open_floor_edges(walk):
        found[edge["place"], edge["part"]].add(edge["edge"])
    new = {key: edges - STILL_OPEN.get(key, set()) for key, edges in found.items()
           if edges - STILL_OPEN.get(key, set())}
    assert not new
    # the plant stairwell and the freight hall, whose landing sill carries its floor to the car
    assert not {place for place, _ in found} & {"freight_hall", "freight_car", *PLANT_STAIR}
    # the plant stairwell's guards hold a walker who jumps as well
    assert not {record["place"] for record in jumped_guards(walk)} & PLANT_STAIR
