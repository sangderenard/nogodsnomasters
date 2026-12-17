"""The estate energy controller: a small wall rack in the generator room.

A 2U wall-mount rack frame holds a short-depth 2U headless server; the
smallest rack UPS (3U) sits on a shelf bracket below it. The server's RJ45
runs to the office network patch point, the house's network backbone. Data
runs bring it the recloser's interconnection relay at pole 1 (underground
beside the house primary) and the fuel control unit on the room's front
wall. The record names every critical point the strategy reads or commands
(energy_strategy.py), so the controller works from the house's own parts.
"""
import numpy as np

import connector_bin as cbin
from light_table_parts import _machine, _port

RACK_U = .04445


def energy_controller(document, grade, *, backbone, fuel, plant=None):
    rooms = document["rooms"]
    room = rooms["generator"]
    rx, _, rz = room["at_m"]
    sx, sy, sz = room["size_m"]
    wall_x = rx+sx                              # the room's east wall
    at = np.array((wall_x-.23, 1.70, rz+2.95))
    axes = ((0, 0, -1), (0, 1, 0), (-1, 0, 0))  # faces into the room (-x)
    m = _machine("energy-controller", "Estate energy controller",
                 "Wall-mount rack, headless strategy server and rack UPS on a shelf.")
    frame = cbin._box("rack.frame", at, (.2415, RACK_U+.01, .225), axes, "black_matte_paint",
                      role="wall-mount-rack", rack_units=2, width_in=19, depth_m=.45)
    server = cbin._box("server.body", at, (.2215, RACK_U-.001, .19), axes, "black_anodize",
                       role="headless-server", rack_units=2, headless=True, network="rj45",
                       service="energy-strategy", power_w=180.)
    port = at+np.array((-.19, -.02, .12))
    _port(server, "lan", "ethernet", port, (-1, 0, 0), .006, role="rj45")
    shelf = cbin._box("shelf.body", at-(0, .52, 0), (.25, .012, .24), axes, "galvanized-steel",
                      role="shelf-bracket")
    ups = cbin._box("ups.body", at-(0, .52-.012-3*RACK_U/2, 0)+(.01, 0, 0), (.2215, 3*RACK_U/2-.001, .21), axes,
                    "black_anodize", role="rack-ups", rack_units=3, rated_va=1000., runtime_min_at_180w=20.,
                    feeds="server.body")
    m.parts.extend((frame, server, shelf, ups))
    edges = []
    # RJ45 to the office patch point, alongside the coax feed's route
    hub = next(n for n in document["nodes"] if n["identity"] == "network_wiring/network-patch.body")
    hx, hy, hz = hub["reference_position"]
    lan = [port, (wall_x-.06, port[1], port[2]), (wall_x-.06, 2.70, port[2]), (wall_x-.06, 2.70, 2.31),
           (wall_x-.04, grade-.14, 2.31), (hx, grade-.14, 2.31), (hx, grade-.14, hz-.03), (hx, hy-.05, hz-.03)]
    m.parts.append(cbin._tube("lan.cable", lan, .003, "pvc-pipe-blue", role="rj45-cable", category="Cat6"))
    edges.append(("lan", "energy_controller/server.body", hub["identity"], "ethernet-frame"))
    # data from the recloser's relay control, underground beside the house primary
    relay = backbone["service_point"]["relay"]
    relay_at = np.asarray(next(n for n in document["nodes"] if n["identity"] == relay)["reference_position"])
    entry = np.array((rx-.10, grade-.55, rz+2.95))
    relay_run = [relay_at, (relay_at[0], grade-.55, relay_at[2]), (entry[0]-.5, grade-.55, entry[2]), entry,
                 (rx+.05, grade-.55, entry[2]), (rx+.05, 2.70, entry[2]), (wall_x-.06, 2.70, entry[2]),
                 (wall_x-.06, at[1]-.04, at[2]-.1)]
    m.parts.append(cbin._tube("relay.cable", relay_run, .004, "black-nylon", role="data-cable",
                              category="outdoor Cat6 in conduit"))
    edges.append(("relay", "energy_controller/server.body", relay, "ethernet-frame"))
    edges.append(("fuel_control", "energy_controller/server.body", fuel["control_unit"], "ethernet-frame"))
    edges.append(("ups_feed", "energy_controller/ups.body", "energy_controller/server.body", "branch-ac"))
    if plant:
        edges.append(("plant_control", "energy_controller/server.body", plant["control_panel"], "ethernet-frame"))
    record = {
        "schema": "estate-energy-controller-v1", "server": "energy_controller/server.body",
        # the server's front panel, where the controller's page is read
        "face": (at+(-.20, 0., 0.)).tolist(),
        # The contract's terms and the plant's registration the strategy starts from, until the city and the fuel
        # supplier send their own: utility service per kWh, diesel per litre, the city's offer (none), the drums'
        # refill mark, and the C18's litres per kWh at its economic load until the controller has measured its own.
        "contract": {"service_rate": .16, "fuel_price": 1.05, "offer_rate": 0., "offer_kw": 0., "refill_l": 300.,
                     "registered_l_per_kwh": .27},
        "strategy": {"chip": "energy_strategy:strategy", "card": "energy_strategy:strategy_card"},
        "ups": "energy_controller/ups.body", "rack": "energy_controller/rack.frame",
        "critical_points": {
            "service_switch": backbone["service_point"]["switch"],
            "revenue_meter": backbone["service_point"]["meter"],
            "recloser": backbone["service_point"]["recloser"],
            "interconnection_relay": relay,
            "house_meter": "outdoor_meter/utility-meter.base",
            "transformers": [t["part"] for t in backbone["transformers"]],
            "chip_lab_stub": backbone.get("chip_lab_stub"),
            "fuel_fill_box": fuel["fill_box"],
            "fuel_control_unit": fuel["control_unit"],
            "drums": {name: f["drums"] for name, f in fuel["fuels"].items()},
            "fuel_meters": {name: f["supply_meter"] for name, f in fuel["fuels"].items()},
            "plant_fuel_stub": fuel["plant_stub"],
            "generator_spigot": fuel["generator_spigot"],
            **({"plant_engine": plant["engine"], "plant_head": plant["head"], "plant_day_tank": plant["day_tank"],
                "plant_control_panel": plant["control_panel"], "brine_pool": plant["cooling"]["pool"],
                "pond_thermostat": plant["cooling"]["thermostat"]} if plant else {}),
        },
    }
    return m, edges, record
