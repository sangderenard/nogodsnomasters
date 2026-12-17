"""Truck-filled fuel for the generator room: fill box, drums, pumps and lines.

A delivery truck fills gasoline and diesel at a lockable ground box in the
soil beside the street end of the driveway. Each fuel runs underground in its
own steel fill line into the generator room, through an overfill valve into a
pair of 50 US gallon drums. Each drum carries a drop-in cap pump (the same
DropInBarrelFuelPump the post's barrel system uses) with a level sender, its
hose to the fuel's supply manifold on the wall.

* gasoline: the manifold's pump pressure carries a short line up the wall,
  along the ceiling and down the west wall to a metered ball valve, a spigot
  and a hose that rests in the portable generator's tank;
* diesel: the manifold feeds a line down into the basement floor trench's
  fuel lane and along it to a capped stub where the plant room's day tank
  will take it.

Every drum vents through its own line to a cap 3.66 m above grade (NFPA 30).
"""
import numpy as np

import connector_bin as cbin
from light_table_parts import _machine, _port
from station_powerplant import (FIFTY_US_GALLONS_L, FUEL_DRUM_HEIGHT_M, FUEL_DRUM_RADIUS_M,
                                FUEL_DRUM_TARE_KG, DropInBarrelFuelPump, FuelControlUnit)

# Engine Sim's declared fuels: the genset burns pump gasoline, the plant diesel.
GASOLINE, DIESEL = "pump-gasoline-87", "ultra-low-sulfur-diesel"
CAP_INK = {GASOLINE: "cable-band-red", DIESEL: "cable-band-yellow"}   # API RP 1637 style colour codes
FILL_R = .0241    # 1-1/2 in schedule 40 steel
SUPPLY_R = .0167  # 1 in
VENT_R = .0167
FILL_DEPTH = .61


def _density(fuel):
    from engines import FUEL_DENSITY_KG_M3
    return FUEL_DENSITY_KG_M3[fuel]


def fuel_service(document, grade):
    """Returns the machine, its fluid edges (name, a, b, fuel, extra) and the record."""
    from house_trenches import FLOOR_LANES, floor_service_route
    room = document["rooms"]["generator"]
    rx, _, rz = room["at_m"]
    sx, _, sz = room["size_m"]
    front = rz+sz                       # the generator room's front (street-side) wall
    drum_z = front-.53
    m = _machine("generator-room-fuel", "Generator room fuel service",
                 "Truck fill box, fill lines, drums with drop-in pumps, supply lines and vents.")
    edges, drums, pumps, meters = [], {}, {}, []

    def link(name, a, b, fuel, **extra):
        edges.append((name, "fuel/"+a, "fuel/"+b, fuel, extra))

    # --- the ground box at the street end of the driveway -----------------
    lot_front = max(r["at_m"][2]+r["size_m"][2] for r in document["rooms"].values())
    box_at = np.array((37.3, grade, min(31.8, lot_front-1.2)))
    axes = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    m.parts.append(cbin._box("fill-box.body", box_at-(0, .23, 0), (.36, .23, .26), axes, "polypropylene-black",
                             role="fuel-fill-box", in_ground=True))
    m.parts.append(cbin._box("fill-box.lid", box_at-(0, .012, 0), (.38, .012, .28), axes, "cast-iron",
                             role="fill-box-lid", lockable=True, ground_box=True, legend="FUEL FILL"))
    lines = {}
    for i, fuel in enumerate((GASOLINE, DIESEL)):
        at = box_at+(-.17+.34*i, -.18, 0)
        bucket = cbin._lathe(f"fill-box.{fuel}.spill_bucket", at-(0, .12, 0), (0, 1, 0),
                             [(0, 0), (0, .11), (.17, .13), (.17, 0)], "polypropylene-black",
                             role="spill-bucket", capacity_l=19., fuel=fuel)
        adaptor = cbin._lathe(f"fill-box.{fuel}.adaptor", at, (0, 1, 0),
                              [(0, 0), (0, .045), (.05, .045), (.05, 0)], "aluminium", role="fill-adaptor",
                              fuel=fuel, coupling="4 in cam-lock")
        cap = cbin._lathe(f"fill-box.{fuel}.cap", at+(0, .05, 0), (0, 1, 0),
                          [(0, 0), (0, .055), (.035, .055), (.035, 0)], CAP_INK[fuel], role="fill-cap",
                          fuel=fuel, lockable=True)
        _port(adaptor, "truck", "fuel-delivery", at+(0, .09, 0), (0, 1, 0), .05, role="truck-fill")
        m.parts.extend((bucket, adaptor, cap))
        lines[fuel] = at
    # --- drums, pumps, fill manifolds and overfill valves ------------------
    pair_x = {GASOLINE: (rx+1.25, rx+1.90), DIESEL: (rx+2.55, rx+3.20)}
    for fuel, xs in pair_x.items():
        cap_kg = FIFTY_US_GALLONS_L/1000.*_density(fuel)
        drums[fuel], pumps[fuel] = [], []
        for i, x in enumerate(xs):
            key = f"{fuel}.drum_{i}"
            centre = np.array((x, FUEL_DRUM_HEIGHT_M/2+.08, drum_z))
            drum = cbin._lathe(key, centre-(0, FUEL_DRUM_HEIGHT_M/2, 0), (0, 1, 0),
                               [(0, 0), (0, FUEL_DRUM_RADIUS_M-.01), (.01, FUEL_DRUM_RADIUS_M),
                                (FUEL_DRUM_HEIGHT_M-.01, FUEL_DRUM_RADIUS_M), (FUEL_DRUM_HEIGHT_M, FUEL_DRUM_RADIUS_M-.01),
                                (FUEL_DRUM_HEIGHT_M, 0)],
                               CAP_INK[fuel], role="fuel-storage-vessel", mass_kg=FUEL_DRUM_TARE_KG+cap_kg,
                               tare_mass_kg=FUEL_DRUM_TARE_KG, capacity_kg=cap_kg, fluid=fuel,
                               fluid_volume_l=FIFTY_US_GALLONS_L, initial_fill_frac=1., depletable=True,
                               accepts_drop_in_pump=True, level_sender=True, refill_below_frac=.35,
                               refill="truck")
            pump = DropInBarrelFuelPump(f"{key}.cap_pump", key, fuel)
            top = centre+(0, FUEL_DRUM_HEIGHT_M/2, 0)
            head = cbin._lathe(f"{key}.cap_pump", top+(-.09, 0, 0), (0, 1, 0),
                               [(0, 0), (0, .05), (.14, .05), (.14, 0)], "black_anodize",
                               role="drop-in-barrel-cap-fuel-pump", fuel=fuel, rated_flow_kg_s=pump.rated_flow_kg_s,
                               rated_pressure_pa=pump.rated_pressure_pa, dry_run_cutoff_frac=pump.dry_run_cutoff_frac,
                               check_valve_cracking_pa=pump.check_valve_cracking_pa,
                               auto_off=["empty", "dry-run", "FCU-disabled"])
            fill = cbin._lathe(f"{key}.fill_bung", top+(.10, 0, .08), (0, 1, 0),
                               [(0, 0), (0, .03), (.03, .03), (.03, 0)], "galvanized-steel", role="fill-bung")
            vent = cbin._lathe(f"{key}.vent_bung", top+(.10, 0, -.10), (0, 1, 0),
                               [(0, 0), (0, .02), (.03, .02), (.03, 0)], "galvanized-steel", role="vent-bung")
            m.parts.extend((drum, head, fill, vent))
            drums[fuel].append(drum.identity)
            pumps[fuel].append(pump)
            link(f"{key}.pickup", drum.identity, head.identity, fuel, pickup="drop-in-to-bottom-with-water-separator")
        # the fill manifold above the pair, an overfill valve on each drop
        mx = sum(xs)/2
        manifold = cbin._box(f"{fuel}.fill_manifold", (mx, 1.40, drum_z+.08), (.40, .03, .03), axes,
                             "galvanized-steel", role="fill-manifold", fuel=fuel)
        m.parts.append(manifold)
        for i, x in enumerate(xs):
            valve = cbin._box(f"{fuel}.drum_{i}.overfill_valve", (x+.10, 1.18, drum_z+.08), (.03, .04, .03), axes,
                              "aluminium", role="overfill-prevention-valve", closes_at_frac=.95, fuel=fuel)
            m.parts.append(valve)
            m.parts.append(cbin._tube(f"{fuel}.drum_{i}.fill_drop",
                                      [(x+.10, 1.37, drum_z+.08), (x+.10, FUEL_DRUM_HEIGHT_M+.11, drum_z+.08)],
                                      FILL_R*.7, "steel-pipe", role="fill-drop", fluid=fuel))
            link(f"{fuel}.fill_{i}", manifold.identity, f"{fuel}.drum_{i}", fuel, through=f"fuel/{valve.identity}")
        # the underground fill line from the ground box, in through the front wall
        start = lines[fuel]
        run_z = 16.0+.18*(fuel == GASOLINE)
        lab = document["rooms"].get("clinical_lab")
        if lab:
            run_z = max(run_z, lab["at_m"][2]+lab["size_m"][2]+.6+.18*(fuel == GASOLINE))
        y = grade-FILL_DEPTH
        path = [start-(0, .10, 0), (start[0], y, start[2]), (start[0], y, run_z), (mx, y, run_z),
                (mx, y, front+.05), (mx, y, drum_z+.08), (mx, 1.43, drum_z+.08)]
        fill_line = cbin._tube(f"{fuel}.fill_line", path, FILL_R, "steel-pipe", role="fuel-fill-line",
                               fluid=fuel, depth_m=FILL_DEPTH, coated="FBE + cathodic anodes",
                               length_m=float(sum(np.linalg.norm(np.diff(np.asarray(path, float), axis=0), axis=1))))
        m.parts.append(fill_line)
        link(f"{fuel}.fill_line", f"fill-box.{fuel}.adaptor", manifold.identity, fuel, line=f"fuel/{fill_line.identity}")
        # vents: up from each drum, out through the wall, up the facade
        vx = mx-.25
        vent_path = [(xs[0]+.10, FUEL_DRUM_HEIGHT_M+.11, drum_z-.10), (xs[0]+.10, 2.62, drum_z-.10),
                     (vx, 2.62, drum_z-.10), (vx, 2.62, front+.30), (vx, grade+3.66, front+.30)]
        m.parts.append(cbin._tube(f"{fuel}.vent_line", vent_path, VENT_R, "steel-pipe", role="fuel-vent-line",
                                  fluid=fuel))
        m.parts.append(cbin._lathe(f"{fuel}.vent_cap", (vx, grade+3.66, front+.30), (0, 1, 0),
                                   [(0, 0), (0, .03), (.05, .06), (.09, .03), (.09, 0)], "galvanized-steel",
                                   role="vent-cap", fuel=fuel, height_above_grade_m=3.66))
        # supply manifold on the front wall below the fill manifold, pump hoses to it
        supply = cbin._box(f"{fuel}.supply_manifold", (mx, .60, front-.06), (.30, .04, .04), axes, "galvanized-steel",
                           role="common-fuel-type-manifold", accepted_fuel=fuel, crossfeed=False)
        m.parts.append(supply)
        for i, x in enumerate(xs):
            m.parts.append(cbin._tube(f"{fuel}.drum_{i}.hose",
                                      [(x-.09, FUEL_DRUM_HEIGHT_M+.22, drum_z), (x-.09, FUEL_DRUM_HEIGHT_M+.30, drum_z+.18),
                                       (x-.05, .64, front-.10)], .0095, "black-nylon", role="pump-hose", fluid=fuel))
            link(f"{fuel}.drum_{i}.to_manifold", f"{fuel}.drum_{i}.cap_pump", supply.identity, fuel,
                 check_valve=True, controlled_by="fuel/fuel-control-unit.body")
        meter = cbin._lathe(f"{fuel}.supply_meter", (mx+.34, .60, front-.06), (1, 0, 0),
                            [(0, 0), (0, .04), (.10, .04), (.10, 0)], "aluminium", role="fuel-flow-meter",
                            fuel=fuel, units="L", pulse_per_l=100)
        m.parts.append(meter)
        meters.append(meter.identity)
    # --- gasoline: up the wall, across the ceiling, down to the spigot -----
    gx = sum(pair_x[GASOLINE])/2
    wall_x = rx+.07
    cap = next(n for n in document["nodes"] if n["identity"].endswith("generator/generator.cap"))
    cx, cy, cz = cap["reference_position"]
    spigot_at = np.array((wall_x+.08, 1.10, cz))
    riser = [(gx+.44, .60, front-.06), (gx+.44, 2.66, front-.06), (wall_x, 2.66, front-.06),
             (wall_x, 2.66, cz), (wall_x, 1.10, cz)]
    m.parts.append(cbin._tube("gasoline.riser", riser, SUPPLY_R, "steel-pipe", role="fuel-supply-line",
                              fluid=GASOLINE, pressurized_by="drop-in pumps"))
    valve = cbin._box("gasoline.spigot_valve", (wall_x+.03, 1.10, cz), (.03, .03, .03), axes, "brass",
                      role="ball-valve", fuel=GASOLINE, normally="closed", handle="quarter-turn")
    spigot = cbin._lathe("gasoline.spigot", (wall_x+.06, 1.10, cz), (1, 0, 0),
                         [(0, 0), (0, .014), (.06, .012), (.07, .016), (.07, 0)], "brass", role="spigot", fuel=GASOLINE)
    hose = cbin._tube("gasoline.hose", [spigot_at+(.05, 0, 0), spigot_at+(.30, .05, 0),
                                        (cx-.20, cy+.18, cz), (cx, cy+.06, cz)], .011, "black-nylon",
                      role="fuel-fill-hose", fluid=GASOLINE, rests_in="generator/contents/generator/generator.cap")
    m.parts.extend((valve, spigot, hose))
    link("gasoline.supply", f"{GASOLINE}.supply_manifold", "gasoline.spigot_valve", GASOLINE, line="fuel/gasoline.riser")
    edges.append(("gasoline.to_generator", "fuel/gasoline.spigot", cap["identity"], GASOLINE,
                  {"hose": "fuel/gasoline.hose", "valve": "fuel/gasoline.spigot_valve"}))
    link("gasoline.spigot", "gasoline.spigot_valve", "gasoline.spigot", GASOLINE)
    # --- diesel: down into the floor trench, along it, capped for the plant
    dx = sum(pair_x[DIESEL])/2
    lab = document["rooms"].get("clinical_lab")
    stub_x = (lab["at_m"][0]+4.70) if lab else 30.5
    lane_z = FLOOR_LANES["fuel"][0]
    stub = np.array((stub_x, -.46, lane_z))
    route = floor_service_route(document, (dx+.44, .60, front-.06), stub, "fuel")
    m.parts.append(cbin._tube("diesel.plant_line", route, SUPPLY_R, "steel-pipe", role="fuel-supply-line",
                              fluid=DIESEL, lane="fuel",
                              length_m=float(sum(np.linalg.norm(np.diff(np.asarray(route, float), axis=0), axis=1)))))
    m.parts.append(cbin._lathe("diesel.plant_stub", stub, (0, -1, 0), [(0, 0), (0, .022), (.04, .022), (.04, 0)],
                               "steel-pipe", role="pipe-cap", terminated=True, fuel=DIESEL, pending="plant room day tank"))
    link("diesel.to_plant", f"{DIESEL}.supply_manifold", "diesel.plant_stub", DIESEL, line="fuel/diesel.plant_line",
         capped=True)
    # --- the fuel control unit on the wall between the pairs ---------------
    fcu = cbin._box("fuel-control-unit.body", (rx+2.22, 1.55, front-.07), (.16, .20, .07), axes, "white-enamel",
                    role="fuel-control-unit", controls="all drop-in pumps by fuel", network="rj45",
                    reports=["drum levels", "supply meters", "overfill valves", "pump states"])
    m.parts.append(fcu)
    runtimes = {fuel: FuelControlUnit(fuel, tuple(pumps[fuel])) for fuel in pumps}
    record = {"schema": "generator-room-fuel-v1", "fill_box": "fuel/fill-box.lid",
              "fuels": {fuel: {"drums": ["fuel/"+d for d in drums[fuel]],
                               "pumps": ["fuel/"+p.identity for p in pumps[fuel]],
                               "capacity_l": FIFTY_US_GALLONS_L*len(drums[fuel]),
                               "supply_meter": f"fuel/{fuel}.supply_meter",
                               "fill_line": f"fuel/{fuel}.fill_line"} for fuel in drums},
              "generator_spigot": "fuel/gasoline.spigot", "plant_stub": "fuel/diesel.plant_stub",
              "control_unit": "fuel/fuel-control-unit.body"}
    return m, edges, record, runtimes
