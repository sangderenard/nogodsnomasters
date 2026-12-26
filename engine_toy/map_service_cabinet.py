"""A closed 20U enclosure for a map's shared equipment."""

from battery_cells import BATTERIES
from battery_harness import pack_cables
from battery_pack import battery_pack
from crt_bench import racked_bench
from light_table_parts import _box_mass, _contact, _machine
from machines import MachinePart
from modular_assembly import AssembledMachine
from rack_parts import rack_height
from ups_parts import ratings, ups


IDENTITY = "map-service-cabinet"
LABEL = "Map service cabinet"
RACK_UNITS = 20
UPS_MODEL = "ups-1000-lfp"
PACK_MODEL = "pack-51-lfp"
PACK_COUNT = 12
HALF_WIDTH = 0.30
FRONT = 0.10
REAR = -0.86
HEIGHT = rack_height(RACK_UNITS) + 0.015
SHEET = 0.002
MAP_POSITION = (-4.8, 0., 1.8)


def cabinet_shell():
    """The six opaque exterior panels, in the normal rack coordinate frame."""
    shell = _machine(IDENTITY, LABEL, "An opaque steel enclosure for map equipment.")
    z = (FRONT + REAR) / 2
    half_depth = (FRONT - REAR) / 2

    def panel(name, centre, half_extent, material="black_matte_paint"):
        part = MachinePart(f"{IDENTITY}.{name}", "structural-member", centre, half_extent,
                           mass_kg=_box_mass(tuple(2 * value for value in half_extent), 7850.0),
                           material=material, part_role="structure")
        shell.parts.append(part)
        if len(shell.parts) > 1:
            shell.lines.append(_contact(f"{IDENTITY}.mount_{name}", shell.parts[0].identity, part.identity))

    panel("base", (0, SHEET / 2, z), (HALF_WIDTH, SHEET / 2, half_depth))
    panel("top", (0, HEIGHT - SHEET / 2, z), (HALF_WIDTH, SHEET / 2, half_depth))
    for name, side in (("left", -1), ("right", 1)):
        panel(name, (side * (HALF_WIDTH - SHEET / 2), HEIGHT / 2, z),
              (SHEET / 2, HEIGHT / 2 - SHEET, half_depth))
    panel("front", (0, HEIGHT / 2, FRONT - SHEET / 2),
          (HALF_WIDTH - SHEET, HEIGHT / 2 - SHEET, SHEET / 2), "black_anodize")
    panel("rear", (0, HEIGHT / 2, REAR + SHEET / 2),
          (HALF_WIDTH - SHEET, HEIGHT / 2 - SHEET, SHEET / 2))
    return shell


def cabinet_collision():
    """The installed cabinet's box in the map's identity pose."""
    x, y, z = MAP_POSITION
    return (x, y + HEIGHT / 2, z + (FRONT + REAR) / 2), (HALF_WIDTH, HEIGHT / 2, (FRONT - REAR) / 2)


def map_service_cabinet():
    """Build the full rack, with the regular UPS, battery packs and harness behind its panels."""
    packs = [[(f"pack_{index}", battery_pack(PACK_MODEL))] for index in range(PACK_COUNT)]
    pack = BATTERIES[PACK_MODEL]
    nominal_wh = ratings(UPS_MODEL)["nominal_wh"] + PACK_COUNT * pack.nominal_v * pack.capacity_ah
    note = "An opaque map equipment rack with rack-mounted battery backup."
    rack = racked_bench(IDENTITY, LABEL, note, RACK_UNITS, [], [],
                        floor_rows=[*packs, [("ups", ups(UPS_MODEL))]],
                        extras=lambda doc: pack_cables(doc, PACK_COUNT),
                        remote_wall=True, binder=False, mau=False)
    document = rack.build_graph()
    shell = cabinet_shell().build_graph()
    document["nodes"].extend(shell["nodes"])
    document["edges"].extend(shell["edges"])
    document["setup"]["nominal_battery_wh"] = nominal_wh
    return AssembledMachine(IDENTITY, LABEL, note, document)
