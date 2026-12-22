"""The CAT C18 generating plant in the plant room under the service bay.

Engine Sim's `cat-c18-industrial-diesel-500kw-three-phase` (engines.py) is
seated in its bay on a skid over a 1000 L sub-base day tank, its 500 kW
480Y/277 V four-pole head on the flywheel end and a jacket-water plate
exchanger on the front end: the plant has no radiator. Its heat goes into a
buried brine pool east of the garage, and when the pool runs warm a
thermostat starts a second exchanger loop that dumps the pool's heat into
the pond. The stack leaves the silencer under the plant room ceiling, rises
through the service hall's west end and the garage's back corner and out
through the garage roof; the garage's vehicle exhaust extraction (a ceiling
fan with a drop hose over the trench) leaves the roof beside it. Combustion
and ventilation air comes in at the far, front slope of the garage roof and
down the garage's west wall and the lab into the plant room. The head feeds
the step-up pad-mount's 480 V stub behind the garage; the diesel line from
the generator room's drums fills the day tank.
"""
import numpy as np

import connector_bin as cbin
import engine_bay
from light_table_parts import _machine
from thermal_storage import freezing_point_k

BRINE_SALT_FRAC = .20        # NaCl by mass: freezes about 12 K below water
BRINE_DENSITY = 1150.        # kg/m3 at that strength
BRINE_CP = 3300.             # J/kg K
POOL_SPAN_C = (15., 45.)     # the swing the pool is worked over
POND_ON_C, POND_OFF_C = 35., 30.

ENGINE = "cat-c18-industrial-diesel-500kw-three-phase"


def _box(identity, lo, hi, material, **attrs):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    return cbin._box(identity, (lo+hi)/2, (hi-lo)/2, np.eye(3), material, **attrs)


def roof_top(document, prefix, x, z):
    """The top surface height of a pitched roof's deck over (x, z)."""
    best = None
    for n in document["nodes"]:
        if not n["identity"].startswith(prefix) or n.get("part_role") != "roof-panel":
            continue
        c = np.asarray(n["reference_position"], float)
        ax = np.asarray(n["box_axes"], float)
        h = np.asarray(n["body_half_extent_m"], float)
        normal = ax[1] if ax[1][1] > 0 else -ax[1]
        y = c[1]+(h[1]-(x-c[0])*normal[0]-(z-c[2])*normal[2])/normal[1]
        d = np.array((x, y, z))-c
        if abs(d@ax[0]) > h[0] or abs(d@ax[2]) > h[2]*1.02:
            continue
        best = y if best is None else max(best, y)
    if best is None:
        decks = [(n["identity"], n.get("part_role"), np.round(n["reference_position"], 2).tolist(),
                  np.round(n.get("body_half_extent_m", ()), 2).tolist()) for n in document["nodes"]
                 if n["identity"].startswith(prefix) and "deck" in n["identity"]]
        raise ValueError(f"No roof deck of {prefix} over ({x:.2f}, {z:.2f}): {decks}")
    return best


def clear_top(document, x, z, reach, *, skip=()):
    """The highest wall or roof top within `reach` (horizontally) of (x, z): an exhaust leaves above it."""
    top = -1e9
    for n in document["nodes"]:
        if n.get("part_role") not in {"room-wall", "exterior-wall", "roof-panel"} or n["identity"].startswith(skip):
            continue
        c = np.asarray(n["reference_position"], float)
        ax = np.asarray(n["box_axes"], float) if n.get("box_axes") is not None else np.eye(3)
        ext = np.asarray(n["body_half_extent_m"], float)@np.abs(ax)
        gap = np.hypot(max(0., abs(x-c[0])-ext[0]), max(0., abs(z-c[2])-ext[2]))
        if gap < reach:
            top = max(top, c[1]+ext[1])
    return top


#: the generating set itself, planned until it is built (planned_machine.plan): everything on the skid. The rest of
#: the plant (the exchanger, the brine and pond loops, the exhaust and stack, the garage extraction, the air intake,
#: the 480 V feeder and the diesel line) is installed and waits for it.
SET_PARTS = ("cat-plant.day_tank", "cat-plant.tank_fill", "cat-plant.rail_l", "cat-plant.rail_r", "cat-plant.engine",
             "cat-plant.head", "cat-plant.terminal_box", "cat-plant.control_panel", "cat-plant.jacket_out",
             "cat-plant.jacket_in")


def cat_plant(document, grade, *, backbone, fuel, planned=True):
    from engines import get

    rooms = document["rooms"]
    room, garage = rooms["plant_room"], rooms["garage"]
    rx, ry, _ = room["at_m"]
    gx, gy, _ = garage["at_m"]
    floor = ry
    ceiling = ry+room["size_m"][1]
    genset = get(ENGINE)
    head = genset.generator_head
    m = _machine("cat-plant", "CAT C18 generating plant",
                 "500 kW 480Y/277 V three-phase plant: C18 diesel, four-pole head, sub-base day tank.")
    p = m.parts
    zc = -.15
    crank = np.array((28.55, floor+.95, zc))
    # skid: the 1000 L double-wall sub-base tank, the rails, the engine and head on isolators
    tank_lo, tank_hi = (27.15, floor, -.90), (30.75, floor+.30, .60)
    p.append(_box("cat-plant.day_tank", tank_lo, tank_hi, "black_matte_paint", role="fuel-tank",
                  fuel={"litres": genset.fuel_delivery.tank_capacity_l, "fluid": "ultra-low-sulfur-diesel",
                        "feeds": "cat-plant.engine", "double_wall": True}))
    fill = np.array((30.50, floor+.30, .45))
    p.append(cbin._lathe("cat-plant.tank_fill", fill, (0, 1, 0), [(0, 0), (0, .045), (.08, .045), (.08, 0)],
                         "brass", role="tank-fill"))
    for side in (-1, 1):
        p.append(_box(f"cat-plant.rail_{'l' if side < 0 else 'r'}", (27.15, floor+.30, zc+side*.62-.06),
                      (30.75, floor+.42, zc+side*.62+.06), "black_matte_paint", role="skid-rail"))
    # the engine itself: Engine Sim's C18, seated in its bay with the crank along x
    p.append(engine_bay.bay_part("cat-plant.engine", ENGINE, tuple(crank), half=(.83, .47, .34)))
    # the head on the flywheel end, its terminal box on top
    p.append(cbin._lathe("cat-plant.head", crank+(.80, 0, 0), (1, 0, 0),
                         [(0, 0), (0, .45), (1.20, .45), (1.20, 0)], "cable-band-yellow", role="alternator",
                         alternator={"poles": head.poles, "rated_w": head.rated_w, "volts": head.rated_line_v,
                                     "phases": head.phases, "engine": ENGINE, "head": head.identity}))
    terminal = crank+(1.40, .55, 0)
    p.append(_box("cat-plant.terminal_box", terminal-(.25, .10, .30), terminal+(.25, .10, .30), "black_matte_paint",
                  role="terminal-box", carries="480Y/277 three-phase"))
    p.append(_box("cat-plant.control_panel", crank+(2.02, -.35, -.40), crank+(2.12, .35, .40), "black_matte_paint",
                  role="control-panel", hull="control-panel", controller="generator set controller",
                  network="rj45"))
    # no radiator: the jacket water gives its heat to brine in a plate exchanger on the front end
    p.append(_box("cat-plant.jacket_exchanger", (27.20, floor+.42, zc-.40), (27.55, floor+1.42, zc+.40),
                  "stainless-steel", role="heat-exchanger", kind="gasketed plate",
                  hot_side="jacket water", cold_side="brine"))
    for k, dz in (("out", -.20), ("in", .20)):
        p.append(cbin._tube(f"cat-plant.jacket_{k}", [(27.55, crank[1], zc+dz), (27.70, crank[1], zc+dz)], .04,
                            "black-nylon", role="coolant-hose", fluid="jacket water"))
    brine = brine_cooling(p, document, floor=floor, ceiling=ceiling, grade=grade, zc=zc)
    # exhaust: turbo outlet, bellows, silencer under the ceiling, then the stack
    out = crank+(-.25, .62, -.15)
    sil_y = ceiling-.45
    p.append(cbin._tube("cat-plant.exhaust_bellows", [out, (out[0], sil_y, out[2])], .10, "steel-pipe",
                        role="exhaust-bellows"))
    p.append(cbin._lathe("cat-plant.silencer", (out[0]+.10, sil_y, out[2]), (-1, 0, 0),
                         [(0, 0), (0, .22), (1.0, .22), (1.0, 0)], "aluminium", role="exhaust-silencer",
                         grade="critical"))
    # up the hall's west end and the garage's back corner, along under the garage ceiling, then out through the
    # roof 2 m clear of the bedroom stair bay, and above that wall: a stack leaves above everything within 3 m
    rise_x, stack_x, stack_z = 27.48, 29.55, -3.05
    stack_radius=.17
    cellar=rooms["cellar"]
    cellar_rear=cellar["at_m"][2]+cellar["back_m"]
    # Offset under the cellar floor, inside the plant service cavity, so the
    # vertical run hugs the rear wall and leaves the hall's walking aisle clear.
    rise_z=cellar_rear+stack_radius+.03
    cavity_y=(ceiling+cellar["at_m"][1])*.5
    g_ceiling = gy+garage["size_m"][1]
    run_y = g_ceiling-.39
    stack_top = max(roof_top(document, "garage_roof/", stack_x, stack_z)+1.20,
                    clear_top(document, stack_x, stack_z, 3.0, skip=("garage_roof/", "garage/", "cat_plant/"))+.60)
    stack = [(out[0]-.90, sil_y, out[2]), (26.95, sil_y, out[2]), (26.95, sil_y, stack_z), (rise_x, sil_y, stack_z),
             (rise_x, cavity_y, stack_z), (rise_x, cavity_y, rise_z), (rise_x, run_y, rise_z),
             (rise_x, run_y, stack_z), (stack_x, run_y, stack_z), (stack_x, stack_top, stack_z)]
    p.append(cbin._tube("cat-plant.exhaust_stack", stack, stack_radius, "aluminium", role="exhaust-stack",
                        bore_m=.254, insulation="calcium silicate lagging", leaves="garage roof"))
    p.append(cbin._lathe("cat-plant.stack_cap", (stack_x, stack_top, stack_z), (0, 1, 0),
                         [(0, 0), (0, .19), (.04, .19), (.04, 0)], "steel-pipe", role="rain-cap"))
    # the stack above the roof is tied back to the stair bay's wall
    tie_y = (roof_top(document, "garage_roof/", stack_x, stack_z)+stack_top)/2
    p.append(cbin._tube("cat-plant.stack_tie", [(stack_x-.17, tie_y, stack_z), (27.36, tie_y, stack_z)], .02,
                        "galvanized-steel", role="stack-tie"))
    # the garage's vehicle exhaust extraction: ceiling fan, drop hose over the trench, its own roof outlet
    fan = np.array((gx+2.40, g_ceiling-.44, .16))
    p.append(_box("cat-plant.garage_extract_fan", fan-(.30, .18, .25), fan+(.30, .18, .25), "galvanized-steel",
                  role="exhaust-extraction-fan", serves="garage tailpipes", airflow_m3_s=.25))
    p.append(cbin._tube("cat-plant.garage_extract_hose", [fan-(0, .18, 0), (fan[0], gy+1.25, fan[2])], .05,
                        "black-nylon", role="extraction-hose"))
    p.append(cbin._lathe("cat-plant.tailpipe_nozzle", (fan[0], gy+1.25, fan[2]), (0, -1, 0),
                         [(0, 0), (0, .07), (.22, .09), (.22, 0)], "black-nylon", role="tailpipe-nozzle"))
    ex_x, ex_z = 28.40, -2.62
    ex_top = roof_top(document, "garage_roof/", ex_x, ex_z)+.60
    p.append(cbin._tube("cat-plant.garage_extract_duct", [fan-(.30, 0, 0), (ex_x, fan[1], fan[2]), (ex_x, fan[1], ex_z),
                        (ex_x, ex_top, ex_z)], .08, "galvanized-steel", role="extraction-duct", leaves="garage roof"))
    p.append(cbin._lathe("cat-plant.extract_cap", (ex_x, ex_top, ex_z), (0, 1, 0),
                         [(0, 0), (0, .12), (.03, .12), (.03, 0)], "galvanized-steel", role="rain-cap"))
    # combustion and ventilation air: in at the far front slope, down the garage's west wall, into the plant room
    hood_x, in_x, in_z, drop_z = 27.70, 27.45, 3.90, -1.95
    in_top = roof_top(document, "garage_roof/", hood_x, in_z)+.70
    air = [(hood_x, in_top, in_z), (hood_x, g_ceiling-.19, in_z), (in_x, g_ceiling-.19, in_z),
           (in_x, g_ceiling-.19, drop_z), (in_x, floor+2.0, drop_z)]
    p.append(cbin._tube("cat-plant.air_intake", air, .125, "galvanized-steel", role="combustion-air-duct",
                        airflow_m3_s=1.6))
    p.append(cbin._lathe("cat-plant.intake_hood", (hood_x, in_top, in_z), (0, 1, 0),
                         [(0, 0), (0, .24), (.05, .24), (.05, 0)], "galvanized-steel", role="intake-hood",
                         screened=True))
    p.append(_box("cat-plant.intake_louvre", (in_x-.16, floor+1.80, drop_z-.16), (in_x+.16, floor+2.0, drop_z+.16),
                  "galvanized-steel", role="intake-louvre"))
    # 480 V: terminal box to the step-up pad-mount's stub behind the garage
    cap_id = "mv_backbone/plant-lv-stub.cap"
    nodes = {n["identity"]: n for n in document["nodes"]}
    cap = np.asarray(nodes[cap_id]["reference_position"], float)
    # along the head's side to west of the plant stair, back under the hall, up its rear wall to the stub
    feeder = [terminal+(0, .10, 0), (terminal[0], ceiling-.25, terminal[2]), (cap[0], ceiling-.25, terminal[2]),
              (cap[0], ceiling-.25, -3.47), (cap[0], cap[1], -3.47), cap]
    p.append(cbin._tube("cat-plant.feeder_480v", feeder, .05, "pvc-pipe-grey", role="conduit",
                        cable="4 sets 500 kcmil Cu THWN-2", volts=480., amps=760.))
    # the diesel line from the generator room's drums into the day tank
    stub_id = fuel["plant_stub"]
    stub = np.asarray(nodes[stub_id]["reference_position"], float)
    line = [stub, (stub[0], ceiling-.35, stub[2]), (stub[0], ceiling-.35, 1.40), (fill[0], ceiling-.35, 1.40),
            (fill[0], floor+.45, 1.40), (fill[0], floor+.45, fill[2]), fill+(0, .08, 0)]
    p.append(cbin._tube("cat-plant.diesel_line", line, .0167, "steel-pipe", role="fuel-line",
                        fluid="ultra-low-sulfur-diesel"))
    edges = [("engine_head", "cat-plant.engine", "cat-plant.head", "shaft",
              {"constraint": "rigid-coupling", "transport_domain": "mechanical"}),
             ("day_tank", "cat-plant.day_tank", "cat-plant.engine", "ultra-low-sulfur-diesel",
              {"constraint": "fuel-line", "transport_domain": "fluid", "fluid": "ultra-low-sulfur-diesel"}),
             ("exhaust", "cat-plant.engine", "cat-plant.exhaust_stack", "exhaust-gas",
              {"constraint": "duct", "transport_domain": "fluid"}),
             ("air", "cat-plant.air_intake", "cat-plant.engine", "combustion-air",
              {"constraint": "duct", "transport_domain": "fluid"}),
             ("jacket", "cat-plant.engine", "cat-plant.jacket_exchanger", "jacket-water",
              {"constraint": "coolant-loop", "transport_domain": "fluid", "fluid": "jacket water"}),
             ("brine_out", "cat-plant.jacket_exchanger", "cat-plant.brine_pool", "brine",
              {"constraint": "pipe", "transport_domain": "fluid", "line": "cat_plant/cat-plant.brine_hot"}),
             ("brine_back", "cat-plant.brine_pool", "cat-plant.jacket_exchanger", "brine",
              {"constraint": "pipe", "transport_domain": "fluid", "line": "cat_plant/cat-plant.brine_cool",
               "pump": "cat_plant/cat-plant.brine_pump"}),
             ("pool_to_pit", "cat-plant.brine_pool", "cat-plant.pond_exchanger", "brine",
              {"constraint": "pipe", "transport_domain": "fluid", "pump": "cat_plant/cat-plant.pit_brine_pump",
               "switched_by": "cat_plant/cat-plant.pond_thermostat"}),
             ("pond_loop", "cat-plant.pond_exchanger", "estate_garden/garden.pond.water", "pond-water",
              {"constraint": "pipe", "transport_domain": "fluid", "pump": "cat_plant/cat-plant.pond_pump",
               "switched_by": "cat_plant/cat-plant.pond_thermostat"})]
    external = [("plant_480v", "cat_plant/cat-plant.head", "mv_backbone/plant-padmount.body", "plant-ac",
                 {"constraint": "electrical-service", "transport_domain": "electrical", "volts": 480., "phases": 3,
                  "conduit": "cat_plant/cat-plant.feeder_480v"}),
                ("plant_diesel", stub_id, "cat_plant/cat-plant.day_tank", "ultra-low-sulfur-diesel",
                 {"constraint": "fuel-line", "transport_domain": "fluid", "fluid": "ultra-low-sulfur-diesel",
                  "line": "cat_plant/cat-plant.diesel_line"})]
    if planned:
        # the set stands in its place as a planned machine; nothing joins it until it is built
        from planned_machine import PlannedMachine, plan
        import planned_bill

        plan(m, "cat-plant", keep={part.identity for part in p if part.identity not in SET_PARTS})
        edges = [e for e in edges if not ({e[1], e[2]} & set(SET_PARTS))]
        external = []
        site = PlannedMachine("cat_plant/cat-plant", "CAT C18 500 kW generating set", "cat_plant.cat_plant",
                              planned_bill.CAT_SET)
        return m, edges, external, {"planned": site.record(), "lv_stub": cap_id, "fuel_stub": stub_id,
                                    # where the set is built in place: the crank's middle on the floor, the headroom
                                    "build_at": [float(crank[0]), float(floor), float(zc)],
                                    "build_height": float(ceiling - floor), "crank_y": float(crank[1] - floor),
                                    "cooling": brine, "exhaust_stack": "cat_plant/cat-plant.exhaust_stack",
                                    "air_intake": "cat_plant/cat-plant.air_intake",
                                    "garage_extraction": "cat_plant/cat-plant.garage_extract_fan"}
    record = {"schema": "estate-cat-plant-v1", "engine_id": ENGINE, "engine": "cat_plant/cat-plant.engine",
              "head": "cat_plant/cat-plant.head", "head_identity": head.identity, "rated_kw": head.rated_w/1e3,
              "day_tank": "cat_plant/cat-plant.day_tank", "day_tank_l": genset.fuel_delivery.tank_capacity_l,
              "exhaust_stack": "cat_plant/cat-plant.exhaust_stack", "air_intake": "cat_plant/cat-plant.air_intake",
              "garage_extraction": "cat_plant/cat-plant.garage_extract_fan",
              "control_panel": "cat_plant/cat-plant.control_panel",
              "stack_top_m": [stack_x, float(stack_top), stack_z], "intake_top_m": [hood_x, float(in_top), in_z],
              "lv_stub": cap_id, "fuel_stub": stub_id, "cooling": brine}
    return m, edges, external, record


def brine_cooling(p, document, *, floor, ceiling, grade, zc):
    """The jacket exchanger's brine loop, the buried pool it fills, and the thermostat-switched pond loop."""
    # brine pump on the plant room floor; the cool line comes back to it, the hot line leaves the exchanger
    p.append(_box("cat-plant.brine_pump", (26.30, floor, 1.00), (26.80, floor+.50, 1.40), "cable-band-green",
                  role="pump", fluid="brine", drive="480 V motor, variable speed", flow_l_s=13.))
    run_y = ceiling-.95
    hot = [(27.375, floor+1.20, zc+.40), (27.375, floor+1.20, .90), (27.375, run_y, .90), (33.30, run_y, .90),
           (33.30, grade-.65, .90), (34.40, grade-.65, .90)]
    p.append(cbin._tube("cat-plant.brine_hot", hot, .06, "steel-pipe", role="brine-pipe", fluid="brine",
                        insulation="closed-cell foam", carries="warm brine to the pool's top"))
    cool = [(34.60, floor+3.80, 1.20), (34.60, grade-1.0, 1.20), (33.55, grade-1.0, 1.20), (33.55, run_y, 1.20),
            (26.55, run_y, 1.20), (26.55, floor+.50, 1.20)]
    p.append(cbin._tube("cat-plant.brine_cool", cool, .06, "steel-pipe", role="brine-pipe", fluid="brine",
                        insulation="closed-cell foam", carries="cool brine from the pool's bottom"))
    p.append(cbin._tube("cat-plant.brine_pump_out", [(26.80, floor+.30, 1.20), (27.375, floor+.30, 1.20),
                        (27.375, floor+.60, 1.20), (27.375, floor+.60, zc+.40)], .06, "steel-pipe",
                        role="brine-pipe", fluid="brine"))
    # the pool: a buried, lidded concrete tank 1.5 m east of the garage, worked over 15-45 C
    lo, hi = np.array((34.20, grade-2.80, -.60)), np.array((38.20, grade-.25, 2.40))
    wall = .20
    for name, a, b in (("floor", (lo[0], lo[1], lo[2]), (hi[0], lo[1]+wall, hi[2])),
                       ("west", (lo[0], lo[1], lo[2]), (lo[0]+wall, hi[1], hi[2])),
                       ("east", (hi[0]-wall, lo[1], lo[2]), (hi[0], hi[1], hi[2])),
                       ("south", (lo[0]+wall, lo[1], lo[2]), (hi[0]-wall, hi[1], lo[2]+wall)),
                       ("north", (lo[0]+wall, lo[1], hi[2]-wall), (hi[0]-wall, hi[1], hi[2]))):
        p.append(_box(f"cat-plant.brine_pool_{name}", a, b, "concrete", role="tank-wall"))
    inner_lo, inner_hi = lo+(wall, wall, wall), hi-(wall, .20, wall)
    litres = float(np.prod(inner_hi-inner_lo))*1000.
    lo_c, hi_c = POOL_SPAN_C
    p.append(_box("cat-plant.brine_pool", inner_lo, inner_hi, "water", role="thermal-store",
                  fluid="brine", salt_frac=BRINE_SALT_FRAC, litres=litres,
                  freezes_c=freezing_point_k(BRINE_SALT_FRAC)-273.15))
    p.append(_box("cat-plant.brine_pool_lid", (lo[0], hi[1]-.20, lo[2]), (hi[0], hi[1], hi[2]), "pvc-pipe-grey",
                  role="tank-lid", insulation="100 mm XPS under a concrete cap"))
    p.append(_box("cat-plant.pool_sensor", (34.70, grade-1.6, .10), (34.76, grade-.45, .16), "stainless-steel",
                  role="temperature-sensor", senses="cat-plant.brine_pool", points=3))
    # the pond loop: a valve pit east of the pool with a second exchanger, two pumps and the thermostat
    pit_lo, pit_hi = np.array((38.50, grade-1.10, .30)), np.array((39.70, grade-.04, 2.20))
    p.append(_box("cat-plant.pit_floor", pit_lo, (pit_hi[0], pit_lo[1]+.10, pit_hi[2]), "concrete", role="pit-floor"))
    p.append(_box("cat-plant.pit_cover", (pit_lo[0], grade-.04, pit_lo[2]), (pit_hi[0], grade, pit_hi[2]),
                  "galvanized-steel", role="pit-cover", hinged=True))
    p.append(_box("cat-plant.pond_exchanger", (38.75, pit_lo[1]+.10, .60), (39.10, pit_lo[1]+.80, 1.40),
                  "stainless-steel", role="heat-exchanger", kind="gasketed plate", hot_side="brine",
                  cold_side="pond water", fouling="pond water: strainer and backflush"))
    p.append(_box("cat-plant.pit_brine_pump", (39.25, pit_lo[1]+.10, .45), (39.55, pit_lo[1]+.40, .85),
                  "cable-band-green", role="pump", fluid="brine", flow_l_s=6.))
    p.append(_box("cat-plant.pond_pump", (39.25, pit_lo[1]+.10, 1.55), (39.55, pit_lo[1]+.40, 1.95),
                  "cable-band-green", role="pump", fluid="pond water", flow_l_s=6.))
    p.append(_box("cat-plant.pond_thermostat", (38.55, grade-.55, 1.80), (38.65, grade-.25, 2.10),
                  "black_matte_paint", role="controller", hull="control-panel",
                  thermostat={"senses": "cat_plant/cat-plant.pool_sensor", "on_above_c": POND_ON_C,
                              "off_below_c": POND_OFF_C,
                              "switches": ["cat_plant/cat-plant.pit_brine_pump", "cat_plant/cat-plant.pond_pump"]}))
    p.append(cbin._tube("cat-plant.pit_brine_draw", [(38.00, grade-.55, .70), (38.75, grade-.55, .70)], .04,
                        "steel-pipe", role="brine-pipe", fluid="brine", carries="the pool's warm top to the pit"))
    p.append(cbin._tube("cat-plant.pit_brine_return", [(39.40, pit_lo[1]+.40, .65), (39.40, grade-.75, .65),
                        (39.40, grade-.75, 1.20), (38.10, grade-.75, 1.20), (37.70, grade-.75, 1.20),
                        (37.70, lo[1]+.45, 1.20)], .04, "steel-pipe", role="brine-pipe", fluid="brine",
                        carries="cooled brine to the pool's bottom"))
    water = next(n for n in document["nodes"] if n["identity"] == "estate_garden/garden.pond.water")
    wy = float(np.asarray(water["reference_position"])[1])
    over = grade+.08
    p.append(cbin._tube("cat-plant.pond_suction", [(39.40, pit_lo[1]+.40, 1.75), (39.40, grade-.40, 1.75),
                        (40.90, grade-.40, 1.75), (40.90, over, 1.75), (41.60, over, 1.75), (41.60, wy-.13, 1.75)],
                        .04, "pvc-pipe-grey", role="pond-pipe", fluid="pond water"))
    p.append(cbin._lathe("cat-plant.pond_strainer", (41.60, wy-.13, 1.75), (0, -1, 0),
                         [(0, 0), (0, .08), (.06, .08), (.06, 0)], "galvanized-steel", role="strainer"))
    p.append(cbin._tube("cat-plant.pond_return", [(39.10, pit_lo[1]+.60, 1.25), (39.10, grade-.25, 1.25),
                        (39.10, grade-.25, 2.05), (40.90, grade-.25, 2.05), (40.90, over, 2.05), (41.80, over, 2.05),
                        (41.80, wy-.03, 2.05)], .04, "pvc-pipe-grey", role="pond-pipe", fluid="pond water"))
    # the pit's pumps are fed from the plant room along the brine lines
    p.append(cbin._tube("cat-plant.pit_feed", [(32.55, ceiling-.95, .65), (33.15, ceiling-.95, .65),
                        (33.15, grade-.60, .65), (33.15, grade-.60, -.85), (38.80, grade-.60, -.85),
                        (38.80, grade-.60, .30)], .03, "pvc-pipe-grey", role="conduit",
                        cable="480 V pump feed and the thermostat's data line"))
    storage_mj = litres/1000.*BRINE_DENSITY*BRINE_CP*(hi_c-lo_c)/1e6
    return {"pool": "cat_plant/cat-plant.brine_pool", "pool_litres": litres, "salt_frac": BRINE_SALT_FRAC,
            "freezes_c": freezing_point_k(BRINE_SALT_FRAC)-273.15, "span_c": list(POOL_SPAN_C),
            "storage_mj": storage_mj, "exchanger": "cat_plant/cat-plant.jacket_exchanger",
            "pond_exchanger": "cat_plant/cat-plant.pond_exchanger",
            "thermostat": "cat_plant/cat-plant.pond_thermostat", "pond_on_c": POND_ON_C, "pond_off_c": POND_OFF_C}
