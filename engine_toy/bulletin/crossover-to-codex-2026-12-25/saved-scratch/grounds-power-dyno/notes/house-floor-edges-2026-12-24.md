# House floor edges still open, 2026-12-24

From `engine_toy/house_floor_edges.py` (workspace branch `claude/house-next-lay`) run on the design at workspace
`b9698e6` plus the freight hall's landing sill. A crossing is one place, every 0.25 m along an edge, where the
walker (a point with radius 0.25 m, step 0.202 m) can leave a walk floor with neither more floor beside it nor
boxes standing 0.90 m above it. "Lands on nothing" means no walk surface is below: only a box top or the world's
bottom stops the fall. Doors and the freight car are in the pose the design was made with (car down, sidewalk
doors shut flat). The plant stairwell and the freight hall have no open edge.

| Place | Surface edge | Crossings | From, to (x, y, z m) | Deepest drop m | Lands on |
|---|---|---|---|---|---|
| dark_studio | `dark-studio-shell.felt_front` edge 0 | 1 | [10.23, 3.014, -0.06] to [10.23, 3.014, -0.06] | 8.314 | nothing |
| front_path | `garden.service_court_floor_0` edge 3 | 6 | [0.686, 3.004, -0.23] to [2.071, 3.004, -0.23] | 8.304 | nothing |
| front_path | `garden.service_court_walk_0` edge 0 | 10 | [-1.95, 3.004, 4.423] to [-1.95, 3.004, 2.159] | 8.304 | nothing |
| pond | `garden.pond_rim_0` edge 0 | 8 | [41.6, 3.004, 0.005] to [41.6, 3.004, 1.895] | 8.304 | nothing |
| pond | `garden.pond_rim_0` edge 1 | 1 | [41.13, 3.004, 2.33] to [41.13, 3.004, 2.33] | 8.304 | nothing |
| pond | `garden.pond_rim_0` edge 3 | 1 | [41.13, 3.004, -0.43] to [41.13, 3.004, -0.43] | 8.304 | nothing |
| private_garden | `freight-elevator-doors.landing_threshold` edge 1 | 1 | [30.6, 3.0, -6.425] to [30.6, 3.0, -6.425] | 8.3 | nothing |
| private_garden | `freight-elevator-doors.landing_threshold` edge 3 | 1 | [27.6, 3.0, -6.425] to [27.6, 3.0, -6.425] | 8.3 | nothing |
| private_garden | `house-site.rear_plot_e_shaft_e_room_0_1_turf` edge 3 | 16 | [30.1, 2.994, -6.451] to [30.1, 2.994, -10.22] | 8.294 | a floor |
| private_garden | `house-site.rear_plot_s_shaft_w_room_0_0_turf` edge 1 | 16 | [28.1, 2.994, -10.253] to [28.1, 2.994, -6.458] | 8.294 | a floor |
| terrain | `house-site.east_pond_w_room_2_1_turf` edge 1 | 10 | [41.3, 2.994, -1.175] to [41.3, 2.994, 3.075] | 8.294 | nothing |
| terrain | `house-site.east_pond_n_room_0_1_turf` edge 2 | 17 | [45.232, 2.994, -0.93] to [41.128, 2.994, -0.93] | 8.294 | nothing |
| terrain | `house-site.east_pond_s_room_0_0_turf` edge 0 | 17 | [41.128, 2.994, 2.83] to [45.232, 2.994, 2.83] | 8.294 | nothing |
| private_garden | `freight-elevator-doors.landing_threshold` edge 0 | 9 | [28.033, 3.0, -6.85] to [30.167, 3.0, -6.85] | 7.4 | a floor |
| private_garden | `house-site.rear_plot_e_shaft_n_room_0_1_turf` edge 2 | 7 | [30.261, 2.994, -10.1] to [28.599, 2.994, -10.1] | 7.394 | a floor |
| private_garden | `house-site.rear_plot_s_shaft_n_turf` edge 2 | 2 | [28.295, 2.994, -10.1] to [27.965, 2.994, -10.1] | 7.394 | a floor |
| terrain | `roof-weather-station.landing` edge 0 | 5 | [19.593, 9.163, -6.18] to [20.617, 9.163, -6.18] | 6.169 | a floor |
| terrain | `roof-weather-station.landing` edge 1 | 7 | [21.045, 9.163, -5.743] to [21.045, 9.163, -4.097] | 6.169 | a floor |
| terrain | `roof-weather-station.landing` edge 3 | 7 | [19.165, 9.163, -4.097] to [19.165, 9.163, -5.743] | 6.169 | a floor |
| generator | `generator-floor.deck_front` edge 0 | 1 | [-1.36, 0.0, 0.394] to [-1.36, 0.0, 0.394] | 5.3 | nothing |
| dark_studio | `dark-studio-shell.felt_left` edge 1 | 1 | [10.42, 3.014, 0.164] to [10.42, 3.014, 0.164] | 3.014 | a floor |
| dark_studio | `dark-studio-shell.felt_right` edge 3 | 1 | [10.04, 3.014, 0.164] to [10.04, 3.014, 0.164] | 3.014 | a floor |
| dark_studio | `dark-studio-shell.felt_rear` edge 2 | 1 | [10.23, 3.014, 0.335] to [10.23, 3.014, 0.335] | 3.014 | a floor |
| front_path | `garden.service_court_approach_0` edge 0 | 7 | [-1.788, 3.004, 0.85] to [-0.248, 3.004, 0.85] | 3.004 | a floor |
| front_path | `garden.service_court_approach_0` edge 2 | 3 | [-0.248, 3.004, 2.37] to [-1.788, 3.004, 2.37] | 3.004 | a floor |
| front_path | `garden.service_court_walk_0` edge 2 | 10 | [-0.43, 3.004, 2.159] to [-0.43, 3.004, 4.423] | 3.004 | a floor |
| garage | `garage-shell.floor_0` edge 1 | 9 | [28.43, 3.0, -0.778] to [28.43, 3.0, 1.255] | 3.0 | a floor |
| garage | `garage-shell.floor_1` edge 2 | 4 | [29.171, 3.0, -0.64] to [28.279, 3.0, -0.64] | 3.0 | a floor |
| garage | `garage-shell.floor_2` edge 0 | 4 | [28.279, 3.0, 0.96] to [29.171, 3.0, 0.96] | 3.0 | a floor |
| garage | `garage-shell.floor_3` edge 1 | 3 | [31.03, 3.0, -0.905] to [31.03, 3.0, -0.373] | 3.0 | a floor |
| garage | `garage-shell.floor_3` edge 2 | 5 | [30.589, 3.0, 0.06] to [29.461, 3.0, 0.06] | 3.0 | a floor |
| garage | `garage-shell.floor_3` edge 3 | 3 | [29.02, 3.0, -0.373] to [29.02, 3.0, -0.905] | 3.0 | a floor |
| garage | `garage-shell.floor_4` edge 0 | 5 | [29.461, 3.0, 0.26] to [30.589, 3.0, 0.26] | 3.0 | a floor |
| garage | `garage-shell.floor_4` edge 1 | 3 | [31.03, 3.0, 0.688] to [31.03, 3.0, 1.201] | 3.0 | a floor |
| garage | `garage-shell.floor_4` edge 3 | 3 | [29.02, 3.0, 1.201] to [29.02, 3.0, 0.688] | 3.0 | a floor |
| garage | `garage-shell.floor_5` edge 2 | 4 | [31.771, 3.0, -0.64] to [30.879, 3.0, -0.64] | 3.0 | a floor |
| garage | `garage-shell.floor_6` edge 0 | 4 | [30.879, 3.0, 0.96] to [31.771, 3.0, 0.96] | 3.0 | a floor |
| garage | `garage-shell.floor_7` edge 3 | 9 | [31.62, 3.0, 1.255] to [31.62, 3.0, -0.778] | 3.0 | a floor |
| terrain | `house-site.front_west_west_room_2_0_turf` edge 0 | 13 | [-1.738, 2.994, 4.18] to [2.051, 2.994, 4.18] | 2.994 | a floor |
| terrain | `house-site.studio_recess_turf` edge 2 | 2 | [2.052, 2.994, 0.185] to [1.801, 2.994, 0.185] | 2.994 | a floor |
| terrain | `roof-weather-station.landing` edge 2 | 5 | [20.617, 9.163, -3.66] to [19.593, 9.163, -3.66] | 2.85 | a floor |
| basement_stair | `straight-flight.tread_13` edge 0 | 1 | [13.761, 2.471, 2.81] to [13.761, 2.471, 2.81] | 2.471 | a floor |
| basement_stair | `straight-flight.tread_12` edge 0 | 1 | [13.469, 2.294, 2.81] to [13.469, 2.294, 2.81] | 2.294 | a floor |
| basement_stair | `straight-flight.tread_11` edge 0 | 1 | [13.177, 2.118, 2.81] to [13.177, 2.118, 2.81] | 2.118 | a floor |
| basement_stair | `straight-flight.tread_10` edge 0 | 1 | [12.885, 1.941, 2.81] to [12.885, 1.941, 2.81] | 1.941 | a floor |
| basement_stair | `straight-flight.tread_9` edge 0 | 1 | [12.593, 1.765, 2.81] to [12.593, 1.765, 2.81] | 1.765 | a floor |
| basement_stair | `straight-flight.tread_8` edge 0 | 1 | [12.301, 1.588, 2.81] to [12.301, 1.588, 2.81] | 1.588 | a floor |
| basement_stair | `straight-flight.tread_7` edge 0 | 1 | [12.009, 1.412, 2.81] to [12.009, 1.412, 2.81] | 1.412 | a floor |
| basement_stair | `straight-flight.tread_6` edge 0 | 1 | [11.717, 1.235, 2.81] to [11.717, 1.235, 2.81] | 1.235 | a floor |
| basement_stair | `straight-flight.tread_5` edge 0 | 1 | [11.425, 1.059, 2.81] to [11.425, 1.059, 2.81] | 1.059 | a floor |
| basement_stair | `straight-flight.tread_4` edge 0 | 1 | [11.133, 0.882, 2.81] to [11.133, 0.882, 2.81] | 0.882 | a floor |
| basement_stair | `straight-flight.tread_3` edge 0 | 1 | [10.841, 0.706, 2.81] to [10.841, 0.706, 2.81] | 0.706 | a floor |
| basement_stair | `straight-flight.tread_2` edge 0 | 1 | [10.549, 0.529, 2.81] to [10.549, 0.529, 2.81] | 0.529 | a floor |
| basement_stair | `straight-flight.tread_1` edge 0 | 1 | [10.257, 0.353, 2.81] to [10.257, 0.353, 2.81] | 0.353 | a floor |
