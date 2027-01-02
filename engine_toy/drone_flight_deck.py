"""Fit and inspect the drone's unpowered flight deck from individual pickups."""

import argparse
from functools import lru_cache
import json
from pathlib import Path
import pickle

from drone_carousel import Bay, QUADRANTS, build
from drone_harness_inspection import inspect
from drone_instruments import LOADS, orders
from drone_inventory import SERVICE_BAY, location, stations
from drone_looms import connect_lower
from drone_lower_harness import connect_converter_outputs, inspect_converter_outputs
from light_table_scene import Placement, compose
from studio_parts import _jsonable


CAROUSEL_DROP_M = .13121276948920112
CONVERTER_STATIONS = ((3, 6), (7, 10), (13, 14), (20, 21))


@lru_cache(maxsize=None)
def _job(root, key):
    return pickle.loads((root / f"{key}.job").read_bytes())


def _pickup(root, key, index):
    job = _job(root, key)
    workpiece = pickle.loads((root / f"{key}-{index}.pickup").read_bytes())
    return job, workpiece


def _orders():
    """Distinct bay, original pickup key and index, plus the options fitted on that board."""
    for address, (upper, motor_bay) in enumerate(stations()):
        pid = Bay("power", motor_bay.number + 1, motor_bay.seat)
        yield pid, f"pid{pid.seat}", address // 2, {"address": address, "control": location(upper)}
        yield motor_bay, f"motor{motor_bay.seat}", address // 2, {}

    yield Bay("power", SERVICE_BAY, 1), "coils", 0, {}
    yield Bay("logic", SERVICE_BAY, 1), "cpu_dock", 0, {}
    instrument_bays = orders()
    for index, item in enumerate(LOADS):
        yield instrument_bays[item], "load", index, {}
    for index, item in enumerate(tag for tag in instrument_bays if tag.startswith("SET")):
        yield instrument_bays[item], "setpoint", index, {}

    for quadrant, (pair, coil) in enumerate(CONVERTER_STATIONS):
        zone = {"quadrant": quadrant + 1}
        yield Bay("power", pair, 1), "regVCC1", quadrant, {**zone, "converter": "VCC"}
        yield Bay("power", pair, 2), "regSERVO_6V2", quadrant, {**zone, "converter": "SERVO_6V"}
        yield Bay("power", coil, 1), "regCOIL_12V1", quadrant, {**zone, "converter": "COIL_12V"}


def fit(airframe, flight, previous):
    """Install the carousel, lower-deck feedback and separately routed zone outputs."""
    if any(node.get("placement") == "carousel" for node in airframe["nodes"]):
        raise ValueError("Use the dock survey airframe without a carousel already installed")
    tiles = {deck: [_pickup(previous, deck, index) for index in range(QUADRANTS)]
             for deck in ("logic", "power")}
    cards, addresses, converters, pid_bays = {}, {}, {}, {}
    receipt = []
    for bay, key, index, options in _orders():
        if bay in cards:
            raise ValueError(f"Two pickup orders occupy {location(bay)}")
        job, workpiece = cards[bay] = _pickup(flight, key, index)
        if "address" in options:
            addresses[bay] = options["address"]
            pid_bays[options["control"]] = bay
        if "converter" in options:
            converters[bay] = options["converter"]
        receipt.append({"bay": location(bay), "order": key, "pickup": index,
                        "design": job.design.name, "revision": workpiece.fabrication_key,
                        "soldered": sorted(workpiece.soldered), **options})

    carousel = build(tiles, cards, addresses=addresses, converters=converters)
    at = (0., float(airframe["hull_height_m"]) - CAROUSEL_DROP_M, 0.)
    placed = compose((Placement("carousel", carousel, at),))
    for key in ("nodes", "edges", "actions", "work_edges", "interaction_poses", "wires", "pose_signals"):
        if key in placed:
            airframe.setdefault(key, []).extend(placed[key])
    if "transform_targets" in placed:
        airframe.setdefault("transform_targets", {}).update(placed["transform_targets"])

    lower = connect_lower(airframe, pid_bays=pid_bays)
    zone = connect_converter_outputs(airframe)
    airframe["flight_deck"] = {"origin_m": list(at), "cards": receipt,
                               "tiles": [{"deck": deck, "quadrant": index + 1,
                                          "revision": workpiece.fabrication_key}
                                         for deck, pickups in tiles.items()
                                         for index, (_, workpiece) in enumerate(pickups)],
                               "pid_bays": {control: location(bay) for control, bay in pid_bays.items()},
                               "lower_conductors": len(lower), "zone_conductors": len(zone)}
    return airframe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("airframe", type=Path)
    parser.add_argument("flight_pickups", type=Path)
    parser.add_argument("previous_pickups", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    airframe = fit(json.loads(args.airframe.read_text(encoding="utf-8")),
                   args.flight_pickups, args.previous_pickups)
    inspection = inspect(airframe)
    inspection["converter_outputs"] = inspect_converter_outputs(airframe)
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in (("airframe", airframe), ("inspection", inspection), ("pickups", airframe["flight_deck"])):
        path = args.output / f"{name}.json"
        draft = path.with_suffix(".json.part")
        with draft.open("w", encoding="utf-8") as output:
            json.dump(data, output, indent=1, default=_jsonable)
            output.write("\n")
        draft.replace(path)
    clearance = inspection["lower"]["clearance"]
    print(f"{len(airframe['flight_deck']['cards'])} verified card pickups, "
          f"{airframe['flight_deck']['lower_conductors']} fitted lower conductors, "
          f"{airframe['flight_deck']['zone_conductors']} zone conductors, "
          f"{clearance['blocked_routes']} blocked routes in the clearance screen")


if __name__ == "__main__":
    main()
