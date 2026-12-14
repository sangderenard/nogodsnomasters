"""Residential service topology and slow standalone power laws."""

from pathlib import Path

UTILITY_ROOMS = {
    "photo_studio", "dark_studio", "kitchen", "living_room", "bathroom", "bedroom_west",
    "bedroom_east", "master_bedroom", "garage", "office", "vestibule", "master_bath",
}
STUDIO_ROOMS = {"photo_studio", "dark_studio"}
PANEL_LABELS = {
    "studio-panel": "Studio inset breaker panel",
    "house-branch-panel": "Generator room breaker panel",
    "utility-junction": "Generator room utility junction",
    "grotto-panel": "Chip lab panel under the grotto",
}
METER_PART = "outdoor_meter/utility-meter.base"
GENERATOR_PART = "generator/contents/generator/generator.switch"
SERVICE_PART = "electrical/service-disconnect.body"
TRANSFER_PART = "generator/contents/transfer/transfer-switch.board"
BRANCH_DEFAULTS = {"garage": 0., "clinical_lab": 0., "photo_studio": 0., "dark_studio": 0.}


def distribution(rooms):
    """Bind each room to one primary breaker, with one dedicated studio light circuit."""
    branches = []
    for key in rooms:
        if key == "clinical_lab":
            panel = "grotto-panel"
        else:
            panel = "studio-panel" if key in UTILITY_ROOMS else "house-branch-panel"
        branches.append({
            "id": f"{key}-receptacles", "room": key, "label": key.replace("_", " ").title(),
            "panel": panel, "feed": "transfer" if panel=="house-branch-panel" else "utility",
            "amps": 20. if key in {"garage","kitchen","clinical_lab","laundry"} else 15.,
            "meter_w": BRANCH_DEFAULTS.get(key, 60.), "card": f"room-power/{key}",
        })
    branches.extend((
        {"id":"exterior-receptacles","room":"exterior","label":"Outside","panel":"studio-panel",
         "feed":"utility","amps":20.,"meter_w":0.,"card":"room-power/exterior"},
        {"id":"studio-lighting","room":"","label":"Studio supplied lights","panel":"studio-panel",
         "feed":"transfer","amps":15.,"meter_w":180.,"card":""},
    ))
    return branches


def register_distribution(document, branches, positions, layouts, rated, load_supply):
    """Service ownership and source ratings shared by the model and the game."""
    nodes = {node["identity"]:node for node in document["nodes"]}
    panel_rows = []
    for panel, at in positions.items():
        part = f"electrical/{panel}.body"
        node = nodes[part]
        node["power_panel"] = panel
        half = [sum(abs(axis[i])*extent for axis,extent in zip(node["box_axes"],layouts[panel]))+.035
                for i in range(3)]
        panel_rows.append({"id":panel,"part":part,"label":PANEL_LABELS[panel],"position":list(at),
                           "half":half,"normal":node["box_axes"][2],"amps":rated[panel]})
    controls = {"meter":(METER_PART,"Utility meter",(-1,0,0)),
                "generator":(GENERATOR_PART,"Generator start selector",(0,0,1))}
    devices = [{"id":id,"part":part,"label":label,"normal":normal,
                "position":nodes[part]["reference_position"],"half":[.15,.21,.15]}
               for id,(part,label,normal) in controls.items() if part in nodes]
    if len(devices)!=len(controls):
        raise ValueError("The house power service needs its placed meter and generator switch")
    document["house_electrical"] = {
        "schema":"house-electrical-v1","panels":panel_rows,"branches":branches,
        "controls":devices,"light_branches":load_supply,
        "utility_amps":200.,"inverter_w":3000.,"battery_wh":4800.,
    }


def attach_room_loads(document, branches):
    """Give the meter nominal fixture loads and bind emitters by authored device scope."""
    by_room = {row["room"]:row for row in branches if row["room"]}
    nominal = {row["id"]:0. for row in branches}
    lights = {}
    for node in document["nodes"]:
        part = node["identity"]
        if not (node.get("studio_exposure") or node.get("emitter")):
            continue
        room = node.get("home_room") or part.split("/",1)[0]
        if room in STUDIO_ROOMS:
            circuit = "studio-lighting"
        elif room in by_room:
            circuit = by_room[room]["id"]
        else:
            continue
        scope = part.rpartition("/")[0]
        lights[scope] = circuit
        nominal[circuit] += 14. if room not in STUDIO_ROOMS else 45.
    for row in branches:
        if nominal[row["id"]]:
            row["meter_w"] = nominal[row["id"]]
    return lights


def compile_service(directory, *, solar_a=0.):
    """Compile the transfer, feeder and endpoint equations as scalar-array kernels."""
    from sympy import Eq, Max, Min, Piecewise
    from crt_law_kit import s
    from light_thermal import _compile
    from power_chain_law import PARAMS, NOMINAL_V, stage_laws

    utility = s("utility_load_w")/NOMINAL_V**2
    backup = s("load_w")/NOMINAL_V**2
    candidate = s("source_next")
    overloaded = (Eq(candidate,1) & (s("load_w")>s("gen_rated_w"))) | (
        Eq(candidate,2) & (s("load_w")>s("inverter_limit_w")))
    z = 1+s("utility_ohm")*utility
    mains = Piecewise((s("utility_v")/(z+s("utility_ohm")*backup),Eq(candidate,0)),
                     (s("utility_v")/z,s("utility_v")>105),(0,True))
    feeder = {"selected_source":Piecewise((3,overloaded),(candidate,True)),
              "mains_v":mains,"transfer_utility_v":s("utility_v")/z,"transfer_utility_ohm":s("utility_ohm")/z}
    utility_w = s("actual_utility_branch_w") + Piecewise((s("source_w"),Eq(s("source"),0)),(0,True))
    battery = s("battery_soc") + s("bank_ocv")*s("bank_a")*s("dt")/(3600*s("battery_wh"))
    meter = {"utility_w":utility_w,"utility_kwh_next":s("utility_kwh")+utility_w*s("dt")/3.6e6,
             "battery_soc_next":Min(1,Max(0,battery)),"bank_ocv_next":41.6+12.8*Min(1,Max(0,battery))}
    v = s("room_v")
    card = s("room_card") > .5
    demand = Piecewise((s("room_card_w")/Max(1,v),card & (v>=96)),
                       (0,card), (s("room_meter_w")*v/NOMINAL_V**2,True))
    room = {"room_amps":demand,"room_watts":v*demand,
            "room_trip":Piecewise((1,demand>s("room_limit_a")),(0,True))}
    defaults = {**PARAMS,"pv_available_a":solar_a,"inverter_limit_w":3000.,
                "battery_wh":4800.,"battery_soc":.75}
    directory=Path(directory)
    existing = stage_laws()
    equations = {name:existing[name] for name in ("start","transfer","supply")}
    equations.update({name:tuple(Eq(s(key),value,evaluate=False) for key,value in expressions.items())
                      for name,expressions in (("feeder",feeder),("meter",meter),("room",room))})
    result = {}
    for name, rows in equations.items():
        native = _compile(rows,f"house_power_{name}",directory)
        result[name] = {"library":native.library_path.name,"entry":native.name,
                        "inputs":{field:defaults.get(field,0.) for field in native.input_names},
                        "outputs":native.output_names}
    return result
