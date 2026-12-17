"""The CAT C18 generating plant in the plant room under the service bay.

Engine Sim's `cat-c18-industrial-diesel-500kw-three-phase` (engines.py) is
seated in its bay on a skid over a 1000 L sub-base day tank, its 500 kW
480Y/277 V four-pole head on the flywheel end and a unit radiator on the
fan end. The stack leaves the silencer under the plant room ceiling, rises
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


def cat_plant(document, grade, *, backbone, fuel):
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
    # the unit radiator on the fan end, its discharge face toward the west wall
    p.append(_box("cat-plant.radiator", (27.25, floor+.42, zc-.70), (27.50, floor+1.82, zc+.70), "aluminium",
                  role="radiator", coolant="jacket water", discharge="west"))
    p.append(cbin._lathe("cat-plant.fan", (27.52, crank[1], zc), (1, 0, 0), [(0, 0), (0, .55), (.06, .55), (.06, 0)],
                         "black_matte_paint", role="radiator-fan"))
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
    g_ceiling = gy+garage["size_m"][1]
    run_y = g_ceiling-.39
    stack_top = max(roof_top(document, "garage_roof/", stack_x, stack_z)+1.20,
                    clear_top(document, stack_x, stack_z, 3.0, skip=("garage_roof/", "garage/", "cat_plant/"))+.60)
    stack = [(out[0]-.90, sil_y, out[2]), (26.95, sil_y, out[2]), (26.95, sil_y, stack_z), (rise_x, sil_y, stack_z),
             (rise_x, run_y, stack_z), (stack_x, run_y, stack_z), (stack_x, stack_top, stack_z)]
    p.append(cbin._tube("cat-plant.exhaust_stack", stack, .17, "aluminium", role="exhaust-stack",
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
              {"constraint": "duct", "transport_domain": "fluid"})]
    external = [("plant_480v", "cat_plant/cat-plant.head", "mv_backbone/plant-padmount.body", "plant-ac",
                 {"constraint": "electrical-service", "transport_domain": "electrical", "volts": 480., "phases": 3,
                  "conduit": "cat_plant/cat-plant.feeder_480v"}),
                ("plant_diesel", stub_id, "cat_plant/cat-plant.day_tank", "ultra-low-sulfur-diesel",
                 {"constraint": "fuel-line", "transport_domain": "fluid", "fluid": "ultra-low-sulfur-diesel",
                  "line": "cat_plant/cat-plant.diesel_line"})]
    record = {"schema": "estate-cat-plant-v1", "engine_id": ENGINE, "engine": "cat_plant/cat-plant.engine",
              "head": "cat_plant/cat-plant.head", "head_identity": head.identity, "rated_kw": head.rated_w/1e3,
              "day_tank": "cat_plant/cat-plant.day_tank", "day_tank_l": genset.fuel_delivery.tank_capacity_l,
              "exhaust_stack": "cat_plant/cat-plant.exhaust_stack", "air_intake": "cat_plant/cat-plant.air_intake",
              "garage_extraction": "cat_plant/cat-plant.garage_extract_fan",
              "control_panel": "cat_plant/cat-plant.control_panel",
              "stack_top_m": [stack_x, float(stack_top), stack_z], "intake_top_m": [hood_x, float(in_top), in_z],
              "lv_stub": cap_id, "fuel_stub": stub_id,
              "open": ["radiator discharge air path out of the plant room"]}
    return m, edges, external, record
